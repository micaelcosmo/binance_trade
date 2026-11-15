"""Cliente Binance do modo papel (T-061).

``PaperClient`` imita o subconjunto da ``binance.client.Client`` que o motor usa:

- métodos PÚBLICOS (klines, tickers, exchangeInfo, ping...) são delegados a um
  ``Client`` da python-binance criado SEM chaves; além disso o ``_request``
  desse cliente é blindado: qualquer requisição assinada (``signed=True``)
  levanta ``PaperPrivateEndpointError`` antes de sair para a rede;
- métodos PRIVADOS que o motor realmente chama (conta, saldo, ordens market,
  trades) são simulados sobre ``simulation.mock_exchange.MockExchange``
  (taxa 0,1%, slippage 0,05%) com respostas no formato da Binance;
- qualquer outro método privado não mapeado levanta
  ``PaperPrivateEndpointError`` na chamada (fail-closed).

A carteira virtual é persistida em ``data/paper/carteira.json`` (escrita
atômica) e recarregada no reinício.
"""
import os
import time
from datetime import datetime

from binance_trade_bot.atomic_io import atomic_write_json
from binance_trade_bot.paper import DEFAULT_PAPER_SALDO_USDT, PAPER_DIR
from simulation.mock_exchange import InsufficientBalance, MockExchange

DEFAULT_FEE_RATE = 0.001
DEFAULT_SLIPPAGE = 0.0005
MAX_ORDERS_KEPT = 200
MAX_TRADES_KEPT = 500

# Métodos públicos (sem assinatura) que podem ir à Binance real.
PUBLIC_METHODS = frozenset({
    "ping", "get_server_time", "get_system_status",
    "get_exchange_info", "get_symbol_info",
    "get_klines", "get_historical_klines", "get_historical_klines_generator",
    "get_ticker", "get_symbol_ticker", "get_all_tickers",
    "get_orderbook_ticker", "get_orderbook_tickers", "get_order_book",
    "get_avg_price", "get_recent_trades", "get_aggregate_trades",
})


class PaperPrivateEndpointError(RuntimeError):
    """Endpoint privado/assinado chamado em modo papel (bloqueado)."""


class PaperOrderError(RuntimeError):
    """Ordem recusada pela exchange simulada (mesmo papel do BinanceAPIException)."""

    def __init__(self, message, code=-2010):
        super().__init__(message)
        self.code = code
        self.message = message


class NullStreamManager:
    """Substitui o BinanceStreamManager em papel: sem websocket / user-data stream."""

    def __init__(self, *args, **kwargs):
        pass

    def acquire_order_guard(self):
        raise PaperPrivateEndpointError("modo papel: user-data stream/OrderGuard indisponível")

    def close(self):
        pass


def make_public_client(tld="com"):
    """``binance.client.Client`` SEM chaves, sem ping no construtor e com
    bloqueio de qualquer requisição assinada."""
    from binance.client import Client

    client = Client(api_key=None, api_secret=None, tld=tld, ping=False)
    guard_public_client(client)
    return client


def guard_public_client(client):
    """Blinda o ``_request`` do cliente: requisição assinada → erro, sem rede."""
    original_request = client._request

    def _guarded_request(method, uri, signed, force_params=False, **kwargs):
        if signed:
            raise PaperPrivateEndpointError(f"modo papel: requisição assinada bloqueada ({method.upper()} {uri})")
        return original_request(method, uri, signed, force_params, **kwargs)

    client._request = _guarded_request
    return client


class PaperWallet:
    """Carteira virtual (MockExchange) + livro de ordens/trades, persistida em JSON."""

    def __init__(self, path=None, saldo_usdt=DEFAULT_PAPER_SALDO_USDT, quote="USDT",
                 fee_rate=DEFAULT_FEE_RATE, slippage=DEFAULT_SLIPPAGE):
        self.path = path
        self.exchange = MockExchange.with_balance(float(saldo_usdt), quote_asset=quote,
                                                  fee_rate=fee_rate, slippage=slippage)
        self.saldo_inicial = float(saldo_usdt)
        self.next_order_id = 1
        self.orders = []
        self.trades = []
        self.criado_em = datetime.now().astimezone().isoformat(timespec="seconds")
        self.loaded_from_disk = False
        if path and os.path.exists(path):
            self._load()

    @property
    def quote(self):
        return self.exchange.quote_asset

    def _load(self):
        import json

        with open(self.path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        self.exchange.balances = {k: float(v) for k, v in (data.get("balances") or {}).items()}
        self.saldo_inicial = float(data.get("saldoInicialUSDT", self.saldo_inicial))
        self.next_order_id = int(data.get("nextOrderId", 1))
        self.orders = list(data.get("orders") or [])
        self.trades = list(data.get("trades") or [])
        self.criado_em = data.get("criadoEm", self.criado_em)
        self.loaded_from_disk = True

    def save(self):
        if not self.path:
            return
        os.makedirs(os.path.dirname(os.path.abspath(self.path)), exist_ok=True)
        atomic_write_json(self.path, {
            "versao": 1,
            "criadoEm": self.criado_em,
            "atualizadoEm": datetime.now().astimezone().isoformat(timespec="seconds"),
            "quote": self.quote,
            "feeRate": self.exchange.fee_rate,
            "slippage": self.exchange.slippage,
            "saldoInicialUSDT": self.saldo_inicial,
            "balances": self.exchange.balances,
            "nextOrderId": self.next_order_id,
            "orders": self.orders[-MAX_ORDERS_KEPT:],
            "trades": self.trades[-MAX_TRADES_KEPT:],
        }, ensure_ascii=False, indent=2)

    def balance(self, asset):
        return self.exchange.balance(asset)


def _fmt(value):
    return f"{float(value):.8f}"


class PaperClient:
    """Fachada compatível com ``binance.client.Client`` para o modo papel."""

    paper = True

    def __init__(self, public_client, wallet, clock=time.time):
        self._public = public_client
        self.wallet = wallet
        self._clock = clock
        self._symbol_info_cache = {}
        self.last_prices = {}          # símbolo -> último preço visto (para o diário)
        # Nunca há chave em papel: atributos espelhados da python-binance.
        self.API_KEY = None
        self.API_SECRET = None

    # ------------------------------------------------------------ fail-closed
    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)
        if name in PUBLIC_METHODS:
            return getattr(self._public, name)

        def _blocked(*args, **kwargs):
            raise PaperPrivateEndpointError(
                f"modo papel: endpoint '{name}' não é público nem simulado — bloqueado (fail-closed)")

        _blocked.__name__ = name
        return _blocked

    # ------------------------------------------------------- públicos (proxy)
    def get_ticker(self, **params):
        data = self._public.get_ticker(**params)
        try:
            rows = data if isinstance(data, list) else [data]
            for row in rows:
                if row and "lastPrice" in row:
                    self.last_prices[row["symbol"]] = float(row["lastPrice"])
        except Exception:
            pass
        return data

    def get_symbol_ticker(self, **params):
        data = self._public.get_symbol_ticker(**params)
        try:
            rows = data if isinstance(data, list) else [data]
            for row in rows:
                if row and "price" in row:
                    self.last_prices[row["symbol"]] = float(row["price"])
        except Exception:
            pass
        return data

    def get_klines(self, **params):
        return self._public.get_klines(**params)

    def get_symbol_info(self, symbol):
        """exchangeInfo é pesado; cacheia por símbolo durante o processo."""
        symbol = symbol.upper()
        if symbol not in self._symbol_info_cache:
            info = self._public.get_symbol_info(symbol)
            if info is None:
                return None
            self._symbol_info_cache[symbol] = info
        return self._symbol_info_cache[symbol]

    def price_of(self, symbol, refresh=False):
        """Preço atual (público). ``refresh=False`` aceita o último preço visto."""
        if not refresh and symbol in self.last_prices:
            return self.last_prices[symbol]
        return float(self.get_symbol_ticker(symbol=symbol)["price"])

    # ----------------------------------------------------- privados simulados
    def get_account(self, **params):
        return {
            "accountType": "SPOT",
            "canTrade": True,
            "canWithdraw": False,
            "canDeposit": False,
            "updateTime": int(self._clock() * 1000),
            "balances": [{"asset": asset, "free": _fmt(qty), "locked": _fmt(0)}
                         for asset, qty in self.wallet.exchange.balances.items()],
            "permissions": ["SPOT"],
            "paper": True,
        }

    def get_asset_balance(self, asset, **params):
        return {"asset": asset, "free": _fmt(self.wallet.balance(asset)), "locked": _fmt(0)}

    def get_open_orders(self, **params):
        return []   # só ordens market, executadas na hora

    def cancel_order(self, **params):
        raise PaperOrderError("Unknown order sent. (modo papel: só ordens market, nada a cancelar)", code=-2011)

    def get_order(self, symbol=None, orderId=None, **params):
        for order in reversed(self.wallet.orders):
            if int(order["orderId"]) == int(orderId) and (symbol is None or order["symbol"] == symbol):
                return dict(order)
        raise PaperOrderError("Order does not exist. (modo papel)", code=-2013)

    def get_all_orders(self, symbol=None, limit=500, **params):
        rows = [dict(o) for o in self.wallet.orders if symbol is None or o["symbol"] == symbol]
        return rows[-int(limit):]

    def get_my_trades(self, symbol=None, limit=500, **params):
        rows = [dict(t) for t in self.wallet.trades if symbol is None or t["symbol"] == symbol]
        return rows[-int(limit):]

    def order_market_buy(self, **params):
        return self.create_order(side="BUY", type="MARKET", **params)

    def order_market_sell(self, **params):
        return self.create_order(side="SELL", type="MARKET", **params)

    def order_market(self, **params):
        return self.create_order(type="MARKET", **params)

    def create_order(self, symbol, side, type, quantity=None, quoteOrderQty=None, **params):
        if str(type).upper() != "MARKET":
            raise PaperOrderError(f"modo papel: só ordens MARKET são simuladas (recebido {type})", code=-1013)
        side = str(side).upper()
        symbol = symbol.upper()
        ref_price = self.price_of(symbol, refresh=True)
        exchange = self.wallet.exchange
        now_ms = int(self._clock() * 1000)
        try:
            if side == "BUY":
                if quoteOrderQty is not None:
                    quote_qty = float(quoteOrderQty)
                elif quantity is not None:
                    quote_qty = float(quantity) * ref_price * (1.0 + exchange.slippage)
                else:
                    raise PaperOrderError("BUY sem quantity/quoteOrderQty", code=-1102)
                fill = exchange.market_buy_quote(symbol, quote_qty, ref_price, ts=now_ms)
            elif side == "SELL":
                if quantity is None:
                    raise PaperOrderError("SELL sem quantity", code=-1102)
                fill = exchange.market_sell_qty(symbol, float(quantity), ref_price, ts=now_ms)
            else:
                raise PaperOrderError(f"side inválido: {side}", code=-1102)
        except InsufficientBalance as err:
            raise PaperOrderError(f"Account has insufficient balance for requested action. ({err})", code=-2010)
        except ValueError as err:
            raise PaperOrderError(str(err), code=-1013)

        order_id = self.wallet.next_order_id
        self.wallet.next_order_id += 1
        order = {
            "symbol": symbol,
            "orderId": order_id,
            "orderListId": -1,
            "clientOrderId": f"paper_{order_id}",
            "transactTime": now_ms,
            "time": now_ms,
            "updateTime": now_ms,
            "price": _fmt(0),
            "origQty": _fmt(fill.qty),
            "executedQty": _fmt(fill.qty),
            "cummulativeQuoteQty": _fmt(fill.quote),
            "status": "FILLED",
            "timeInForce": "GTC",
            "type": "MARKET",
            "side": side,
            "fills": [{
                "price": _fmt(fill.price),
                "qty": _fmt(fill.qty),
                "commission": _fmt(fill.fee),
                "commissionAsset": fill.fee_asset,
                "tradeId": order_id,
            }],
            "paper": True,
        }
        self.wallet.orders.append(order)
        self.wallet.trades.append({
            "symbol": symbol, "id": order_id, "orderId": order_id,
            "price": _fmt(fill.price), "qty": _fmt(fill.qty), "quoteQty": _fmt(fill.quote),
            "commission": _fmt(fill.fee), "commissionAsset": fill.fee_asset,
            "time": now_ms, "isBuyer": side == "BUY", "isMaker": False, "isBestMatch": True,
        })
        self.wallet.save()
        return dict(order)


def build_paper_client(config, logger=None, public_client=None, wallet_path=None):
    """Monta o PaperClient a partir da Config (sem nunca tocar nas chaves)."""
    saldo = float(getattr(config, "PAPER_SALDO_USDT", DEFAULT_PAPER_SALDO_USDT))
    quote = getattr(getattr(config, "BRIDGE", None), "symbol", None) or getattr(config, "BRIDGE_SYMBOL", "USDT")
    state_dir = getattr(config, "STATE_DIR", "") or PAPER_DIR
    wallet_path = wallet_path or os.path.join(state_dir, "carteira.json")
    wallet = PaperWallet(wallet_path, saldo_usdt=saldo, quote=quote)
    if not wallet.loaded_from_disk:
        wallet.save()
    if public_client is None:
        public_client = make_public_client(tld=getattr(config, "BINANCE_TLD", "com") or "com")
    if logger is not None:
        origem = "recarregada de" if wallet.loaded_from_disk else "criada em"
        logger.info(f"📝 [PAPEL] Carteira virtual {origem} {wallet_path} — {quote} livre: {wallet.balance(quote):.2f} "
                    f"(inicial {wallet.saldo_inicial:.2f}). Cliente Binance SEM chaves (só endpoints públicos).")
    return PaperClient(public_client, wallet)
