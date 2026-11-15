import math
import time
import traceback
from typing import Dict, Optional
import logging

# --- TURN OFF AVISO DE CPU ---
logging.getLogger("unicorn_binance_websocket_api").setLevel(logging.CRITICAL)
# -----------------------------------

from binance.client import Client
from binance.exceptions import BinanceAPIException
from cachetools import TTLCache, cached

from .binance_stream_manager import BinanceCache, BinanceOrder, BinanceStreamManager, OrderGuard
from .config import Config
from .database import Database
from .logger import Logger
from .models import Coin


class BinanceAPIManager:
    def __init__(self, config: Config, db: Database, logger: Logger, testnet=False):
        self.paper_mode = bool(getattr(config, "PAPER_MODE", False))
        if self.paper_mode:
            # UNIT-013: cliente sem chaves (publico) + exchange simulada.
            from .paper.client import build_paper_client

            self.binance_client = build_paper_client(config, logger)
        else:
            self.binance_client = Client(
                config.BINANCE_API_KEY,
                config.BINANCE_API_SECRET_KEY,
                tld=config.BINANCE_TLD,
                testnet=testnet,
            )
        self.db = db
        self.logger = logger
        self.config = config
        self.testnet = testnet

        self.cache = BinanceCache()
        self.stream_manager: Optional[BinanceStreamManager] = None
        self.setup_websockets()

    def setup_websockets(self):
        if self.paper_mode:
            # Papel: sem user-data stream/websocket (exigem chave); preco via REST.
            from .paper.client import NullStreamManager

            self.stream_manager = NullStreamManager()
            return
        self.stream_manager = BinanceStreamManager(
            self.cache,
            self.config,
            self.binance_client,
            self.logger,
        )

    @cached(cache=TTLCache(maxsize=1, ttl=43200))
    def get_trade_fees(self) -> Dict[str, float]:
        if not self.testnet:
            return {ticker["symbol"]: float(ticker["takerCommission"]) for ticker in self.binance_client.get_trade_fee()}

        exchange_info = self.binance_client.get_exchange_info()
        symbols = exchange_info["symbols"]
        return {
            symbol["symbol"]: 0.001
            for symbol in symbols
        }

    @cached(cache=TTLCache(maxsize=1, ttl=60))
    def get_using_bnb_for_fees(self):
        return self.binance_client.get_bnb_burn_spot_margin()["spotBNBBurn"]

    def get_fee(self, origin_coin: Coin, target_coin: Coin, selling: bool):
        base_fee = self.get_trade_fees()[origin_coin + target_coin]
        if not self.testnet:
            if not self.get_using_bnb_for_fees():
                return base_fee

        amount_trading = (
            self._sell_quantity(origin_symbol=origin_coin.symbol, target_symbol=target_coin.symbol)
            if selling
            else self._buy_quantity(origin_symbol=origin_coin.symbol, target_symbol=target_coin.symbol)
        )

        fee_amount = amount_trading * base_fee * 0.75
        if origin_coin.symbol == "BNB":
            fee_amount_bnb = fee_amount
        else:
            origin_price = self.get_ticker_price(origin_coin + Coin("BNB"))
            if origin_price is None:
                return base_fee
            fee_amount_bnb = fee_amount * origin_price

        bnb_balance = self.get_currency_balance("BNB")

        if bnb_balance >= fee_amount_bnb:
            return base_fee * 0.75
        return base_fee

    def get_account(self):
        return self.binance_client.get_account()

    # --- NOVO: BUSCA O 24H DE TODAS AS MOEDAS COM CACHE DE 60S ---
    @cached(cache=TTLCache(maxsize=1, ttl=60))
    def get_all_tickers_24h(self) -> Dict[str, float]:
        try:
            tickers = self.binance_client.get_ticker()
            return {t['symbol']: float(t['priceChangePercent']) for t in tickers}
        except Exception as e:
            self.logger.error(f"Erro ao buscar tickers 24h: {e}")
            return {}
    # -------------------------------------------------------------

    def get_ticker_price(self, ticker_symbol: str):
        price = self.cache.ticker_values.get(ticker_symbol, None)
        if price is None and ticker_symbol not in self.cache.non_existent_tickers:
            self.cache.ticker_values = {
                ticker["symbol"]: float(ticker["price"]) for ticker in self.binance_client.get_symbol_ticker()
            }
            self.logger.debug(f"Fetched all ticker prices: {self.cache.ticker_values}")
            price = self.cache.ticker_values.get(ticker_symbol, None)
            if price is None:
                self.logger.info(f"Ticker does not exist: {ticker_symbol} - will not be fetched from now on")
                self.cache.non_existent_tickers.add(ticker_symbol)

        return price

    def get_currency_balance(self, currency_symbol: str, force=False) -> float:
        with self.cache.open_balances() as cache_balances:
            balance = cache_balances.get(currency_symbol, None)
            if force or balance is None:
                cache_balances.clear()
                cache_balances.update(
                    {
                        currency_balance["asset"]: float(currency_balance["free"])
                        for currency_balance in self.binance_client.get_account()["balances"]
                    }
                )
                self.logger.debug(f"Fetched all balances: {cache_balances}")
                if currency_symbol not in cache_balances:
                    cache_balances[currency_symbol] = 0.0
                    return 0.0
                return cache_balances.get(currency_symbol, 0.0)

            return balance

    def retry(self, func, *args, **kwargs):
        for attempt in range(20):
            try:
                return func(*args, **kwargs)
            except Exception:
                self.logger.warning(f"Failed to Buy/Sell. Trying Again (attempt {attempt}/20)")
                if attempt == 0:
                    self.logger.warning(traceback.format_exc())
                time.sleep(1)
        return None

    def get_symbol_filter(self, origin_symbol: str, target_symbol: str, filter_type: str):
        return next(
            _filter
            for _filter in self.binance_client.get_symbol_info(origin_symbol + target_symbol)["filters"]
            if _filter["filterType"] == filter_type
        )

    @cached(cache=TTLCache(maxsize=2000, ttl=43200))
    def get_alt_tick(self, origin_symbol: str, target_symbol: str):
        step_size = self.get_symbol_filter(origin_symbol, target_symbol, "LOT_SIZE")["stepSize"]
        if step_size.find("1") == 0:
            return 1 - step_size.find(".")
        return step_size.find("1") - 1

    @cached(cache=TTLCache(maxsize=2000, ttl=43200))
    def get_min_notional(self, origin_symbol: str, target_symbol: str):
        return float(self.get_symbol_filter(origin_symbol, target_symbol, "NOTIONAL")["minNotional"])

    def _wait_for_order(
        self, order_id, origin_symbol: str, target_symbol: str
    ) -> Optional[BinanceOrder]:
        
        timeout_limit = 10 
        espera_atual = 0
        manager_instance = self  

        while True:
            order_status: BinanceOrder = self.cache.orders.get(order_id, None)
            if order_status is not None:
                print() 
                break
            
            espera_atual += 1
            if espera_atual > timeout_limit:
                print() 
                self.logger.warning(f"WebSocket ignorou a ordem {order_id}. Checando REST API...")
                
                try:
                    symbol_str = origin_symbol + target_symbol
                    fallback_order = self.binance_client.get_order(symbol=symbol_str, orderId=order_id)
                    
                    if fallback_order['status'] == 'FILLED':
                        self.logger.info(f"[OK] REST API confirmou: Ordem {order_id} executada.")
                        
                        if fallback_order['side'] == 'BUY':
                            from .models import Coin
                            self.db.set_current_coin(Coin(origin_symbol))
                        elif fallback_order['side'] == 'SELL':
                            from .models import CurrentCoin
                            with self.db.db_session() as session:
                                session.query(CurrentCoin).delete()

                        class MockOrder:
                            def __init__(self, data):
                                self.status = data.get('status')
                                self.side = data.get('side')
                                self.symbol = data.get('symbol')
                                
                                raw_price = float(data.get('price', 0.0))
                                if raw_price == 0.0:
                                    cumm_quote = float(data.get('cummulativeQuoteQty', 0.0))
                                    exec_qty = float(data.get('executedQty', 0.0))
                                    if exec_qty > 0:
                                        raw_price = cumm_quote / exec_qty
                                    else:
                                        fills = data.get('fills', [])
                                        if fills:
                                            raw_price = float(fills[0].get('price', 0.0))
                                            
                                if raw_price == 0.0:
                                    tk_price = manager_instance.get_ticker_price(self.symbol)
                                    raw_price = float(tk_price) if tk_price else 0.00000001
                                            
                                self.price = raw_price
                                self.time = data.get('time')
                                self.cumulative_quote_qty = float(data.get('cummulativeQuoteQty', 0.0))
                                
                        return MockOrder(fallback_order)
                        
                    elif fallback_order['status'] in ['NEW', 'PARTIALLY_FILLED']:
                        self.logger.info(f"Ordem {order_id} pendente. Cancelando para destravar...")
                        self.binance_client.cancel_order(symbol=symbol_str, orderId=order_id)
                except Exception as e:
                    self.logger.error(f"Erro no double-check: {e}")
                
                return None 

            print(f"\r[!] Aguardando {order_id}... [{espera_atual}/{timeout_limit}]", end="", flush=True)
            time.sleep(1) 

        self.logger.debug(f"Order created: {order_status}")

        while order_status.status != "FILLED":
            try:
                order_status = self.cache.orders.get(order_id, None)

                self.logger.debug(f"Waiting for order {order_id} to be filled")

                if self._should_cancel_order(order_status):
                    cancel_order = None
                    while cancel_order is None:
                        cancel_order = self.binance_client.cancel_order(
                            symbol=origin_symbol + target_symbol, orderId=order_id
                        )
                    self.logger.info("Order timeout, canceled...")

                    if order_status.status == "PARTIALLY_FILLED" and order_status.side == "BUY":
                        self.logger.info("Sell partially filled amount")

                        order_quantity = self._sell_quantity(origin_symbol, target_symbol)
                        partially_order = None
                        while partially_order is None:
                            partially_order = self.binance_client.order_market_sell(
                                symbol=origin_symbol + target_symbol,
                                quantity=order_quantity,
                            )

                    self.logger.info("Going back to scouting mode...")
                    return None

                if order_status.status == "CANCELED":
                    self.logger.info("Order is canceled, going back to scouting mode...")
                    return None

                time.sleep(1)
            except BinanceAPIException as e:
                self.logger.info(e)
                time.sleep(1)
            except Exception as e: 
                self.logger.info(f"Unexpected Error: {e}")
                time.sleep(1)

        self.logger.debug(f"Order filled: {order_status}")
        return order_status

    def wait_for_order(
        self, order_id, origin_symbol: str, target_symbol: str, order_guard: OrderGuard
    ) -> Optional[BinanceOrder]:
        with order_guard:
            return self._wait_for_order(order_id, origin_symbol, target_symbol)

    def _should_cancel_order(self, order_status):
        minutes = (time.time() - order_status.time / 1000) / 60
        timeout = 0

        if order_status.side == "SELL":
            timeout = float(self.config.SELL_TIMEOUT)
        else:
            timeout = float(self.config.BUY_TIMEOUT)

        if timeout and minutes > timeout and order_status.status == "NEW":
            return True

        if timeout and minutes > timeout and order_status.status == "PARTIALLY_FILLED":
            if order_status.side == "SELL":
                return True

            if order_status.side == "BUY":
                current_price = self.get_ticker_price(order_status.symbol)
                if float(current_price) * (1 - 0.001) > float(order_status.price):
                    return True

        return False

    def buy_alt(self, origin_coin: Coin, target_coin: Coin) -> BinanceOrder:
        return self.retry(self._buy_alt, origin_coin, target_coin)

    def _buy_quantity(
        self,
        origin_symbol: str,
        target_symbol: str,
        target_balance: float = None,
        from_coin_price: float = None,
    ):
        target_balance = target_balance or self.get_currency_balance(target_symbol)
        
        target_balance = target_balance * 0.985

        from_coin_price = from_coin_price or self.get_ticker_price(origin_symbol + target_symbol)

        origin_tick = self.get_alt_tick(origin_symbol, target_symbol)
        return math.floor(target_balance * 10**origin_tick / from_coin_price) / float(10**origin_tick)

    def _buy_alt(self, origin_coin: Coin, target_coin: Coin):
        trade_log = self.db.start_trade_log(origin_coin, target_coin, False)
        origin_symbol = origin_coin.symbol
        target_symbol = target_coin.symbol

        with self.cache.open_balances() as balances:
            balances.clear()

        origin_balance = self.get_currency_balance(origin_symbol)
        target_balance = self.get_currency_balance(target_symbol)
        pair_info = self.binance_client.get_symbol_info(origin_symbol + target_symbol)
        from_coin_price = self.get_ticker_price(origin_symbol + target_symbol)

        order_quantity = self._buy_quantity(origin_symbol, target_symbol, target_balance, from_coin_price)
        order_quantity_s = "{:0.0{}f}".format(order_quantity, pair_info["baseAssetPrecision"])

        self.logger.info(f"BUY QTY {order_quantity}")

        order = None
        order_guard = self.stream_manager.acquire_order_guard()
        while order is None:
            try:
                order = self.binance_client.order_market_buy(
                    symbol=origin_symbol + target_symbol,
                    quantity=order_quantity_s,
                )
                self.logger.info(order)
            except BinanceAPIException as e:
                self.logger.info(e)
                if e.code in [-1013, -2010]:
                    self.logger.warning("Binance rejeitou a quantidade. Abortando compra!")
                    return None
                time.sleep(1)
            except Exception as e:
                self.logger.warning(f"Unexpected Error: {e}")

        trade_log.set_ordered(origin_balance, target_balance, order_quantity)

        order_guard.set_order(origin_symbol, target_symbol, int(order["orderId"]))
        order = self.wait_for_order(order["orderId"], origin_symbol, target_symbol, order_guard)

        if order is None:
            return None

        self.logger.info(f"Bought {origin_symbol}")
        trade_log.set_complete(order.cumulative_quote_qty)

        if float(getattr(order, 'price', 0.0)) == 0.0:
            tk_price = self.get_ticker_price(origin_symbol + target_symbol)
            order.price = float(tk_price) if tk_price else 0.00000001

        return order

    def sell_alt(self, origin_coin: Coin, target_coin: Coin) -> BinanceOrder:
        return self.retry(self._sell_alt, origin_coin, target_coin)

    def _sell_quantity(self, origin_symbol: str, target_symbol: str, origin_balance: float = None):
        origin_balance = origin_balance or self.get_currency_balance(origin_symbol)

        origin_tick = self.get_alt_tick(origin_symbol, target_symbol)
        return math.floor(origin_balance * 10**origin_tick) / float(10**origin_tick)

    def _sell_alt(self, origin_coin: Coin, target_coin: Coin):
        trade_log = self.db.start_trade_log(origin_coin, target_coin, True)
        origin_symbol = origin_coin.symbol
        target_symbol = target_coin.symbol

        with self.cache.open_balances() as balances:
            balances.clear()

        origin_balance = self.get_currency_balance(origin_symbol)
        target_balance = self.get_currency_balance(target_symbol)

        pair_info = self.binance_client.get_symbol_info(origin_symbol + target_symbol)

        order_quantity = self._sell_quantity(origin_symbol, target_symbol, origin_balance)
        order_quantity_s = "{:0.0{}f}".format(order_quantity, pair_info["baseAssetPrecision"])
        self.logger.info(f"Selling {order_quantity} of {origin_symbol}")

        self.logger.info(f"Balance is {origin_balance}")
        order = None
        order_guard = self.stream_manager.acquire_order_guard()
        while order is None:
            try:
                order = self.binance_client.order_market_sell(
                    symbol=origin_symbol + target_symbol,
                    quantity=order_quantity_s,
                )
            except BinanceAPIException as e:
                self.logger.info(e)
                if e.code in [-1013, -2010]:
                    self.logger.warning("Binance rejeitou a quantidade. Abortando venda!")
                    return None
                time.sleep(1)
            except Exception as e:
                self.logger.warning(f"Unexpected Error: {e}")
            
        self.logger.info("order")
        self.logger.info(order)

        trade_log.set_ordered(origin_balance, target_balance, order_quantity)

        order_guard.set_order(origin_symbol, target_symbol, int(order["orderId"]))
        order = self.wait_for_order(order["orderId"], origin_symbol, target_symbol, order_guard)

        if order is None:
            return None

        new_balance = self.get_currency_balance(origin_symbol)
        while new_balance >= origin_balance:
            new_balance = self.get_currency_balance(origin_symbol, True)

        self.logger.info(f"Sold {origin_symbol}")
        trade_log.set_complete(order.cumulative_quote_qty)

        if float(getattr(order, 'price', 0.0)) == 0.0:
            tk_price = self.get_ticker_price(origin_symbol + target_symbol)
            order.price = float(tk_price) if tk_price else 0.00000001

        return order
    