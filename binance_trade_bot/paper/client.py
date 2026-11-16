"""Cliente Binance do modo papel (T-061).

``PaperClient`` imita o subconjunto da ``binance.client.Client`` que o motor usa:

- métodos PÚBLICOS (klines, tickers, exchangeInfo, ping...) são delegados a um
  ``Client`` da python-binance criado SEM chaves; além disso o ``_request``
  desse cliente é blindado: qualquer requisição assinada (``signed=True``)
  levanta ``PaperPrivateEndpointError`` antes de sair para a rede;
- métodos PRIVADOS que o motor realmente chama (conta, saldo, ordens market,
  trades) são simulados sobre ``simulation.mock_exchange.MockExchange``
  (taxa 0,1%, slippage 0,05%) com respostas no formato da Binance;
- compra LIMIT (D-210, T-131): reserva o USDT, preenche ao preço limite (maker,
  sem slippage, taxa 0,1%) quando o preço público ATRAVESSA o limite em
  ``LIMIT_FILL_THROUGH_PCT`` (0,05%, D-019, igual à sim-002) dentro da validade
  (velas de 1m inteiras na janela + preço atual a cada consulta) e
  expira/cancela depois dela (padrão 1 h), devolvendo a reserva;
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
DEFAULT_LIMIT_VALIDITY_SECONDS = 3600.0
# D-019: a compra limit só preenche se o preço ATRAVESSAR o limite em 0,05%
# (mínima/preço ≤ limite × (1 − 0,05/100)); tocar o limite não basta. Mesmo
# critério conservador da sim-002 (simulation/engine.py, limit_through_pct).
LIMIT_FILL_THROUGH_PCT = 0.05
MINUTE_MS = 60_000
MAX_KLINE_PAGES = 20                 # 20 × 1000 velas de 1m ≈ 13,9 dias (validade máxima: 7 dias)
FINAL_ORDER_STATUSES = ("FILLED", "EXPIRED", "CANCELED", "REJECTED")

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
        self.open_orders = []          # ordens LIMIT abertas (USDT reservado em lockedQuote)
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
        self.open_orders = list(data.get("openOrders") or [])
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
            "openOrders": self.open_orders,
            "trades": self.trades[-MAX_TRADES_KEPT:],
        }, ensure_ascii=False, indent=2)

    def balance(self, asset):
        """Saldo LIVRE (o USDT reservado por ordens limit abertas fica fora)."""
        return self.exchange.balance(asset)

    def locked(self, asset):
        """Saldo reservado por ordens limit abertas (só a moeda de cotação)."""
        if asset != self.quote:
            return 0.0
        return sum(float(order.get("lockedQuote", 0.0) or 0.0) for order in self.open_orders)


def _fmt(value):
    return f"{float(value):.8f}"


def limit_fill_trigger_price(limit_price):
    """Preço que o mercado precisa atingir para a compra limit preencher (D-019)."""
    return float(limit_price) * (1.0 - LIMIT_FILL_THROUGH_PCT / 100.0)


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
        self.process_open_orders()
        return {
            "accountType": "SPOT",
            "canTrade": True,
            "canWithdraw": False,
            "canDeposit": False,
            "updateTime": int(self._clock() * 1000),
            "balances": [{"asset": asset, "free": _fmt(qty), "locked": _fmt(self.wallet.locked(asset))}
                         for asset, qty in self.wallet.exchange.balances.items()],
            "permissions": ["SPOT"],
            "paper": True,
        }

    def get_asset_balance(self, asset, **params):
        return {"asset": asset, "free": _fmt(self.wallet.balance(asset)), "locked": _fmt(self.wallet.locked(asset))}

    def get_open_orders(self, symbol=None, **params):
        self.process_open_orders(symbol)
        return [dict(order) for order in self.wallet.open_orders if symbol is None or order["symbol"] == symbol]

    def cancel_order(self, symbol=None, orderId=None, **params):
        self.process_open_orders(symbol)
        for order in list(self.wallet.open_orders):
            if int(order["orderId"]) == int(orderId) and (symbol is None or order["symbol"] == symbol):
                self._close_limit_order(order, "CANCELED", int(self._clock() * 1000))
                self.wallet.save()
                return dict(order)
        raise PaperOrderError("Unknown order sent. (modo papel: ordem inexistente ou já finalizada)", code=-2011)

    def get_order(self, symbol=None, orderId=None, **params):
        self.process_open_orders(symbol)
        for order in list(self.wallet.open_orders) + list(reversed(self.wallet.orders)):
            if int(order["orderId"]) == int(orderId) and (symbol is None or order["symbol"] == symbol):
                return dict(order)
        raise PaperOrderError("Order does not exist. (modo papel)", code=-2013)

    def get_all_orders(self, symbol=None, limit=500, **params):
        self.process_open_orders(symbol)
        rows = [dict(order) for order in self.wallet.orders + self.wallet.open_orders
                if symbol is None or order["symbol"] == symbol]
        rows.sort(key=lambda row: int(row["orderId"]))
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

    def create_order(self, symbol, side, type, quantity=None, quoteOrderQty=None, price=None,
                     expireAfterSeconds=None, **params):
        order_type = str(type).upper()
        if order_type == "LIMIT":
            return self._create_limit_buy(symbol, side, quantity, price, expireAfterSeconds)
        if order_type != "MARKET":
            raise PaperOrderError(f"modo papel: só ordens MARKET e compra LIMIT são simuladas (recebido {type})", code=-1013)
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

    # ----------------------------------------------- compra LIMIT (D-210)
    def _create_limit_buy(self, symbol, side, quantity, price, expire_after_seconds):
        """Coloca compra LIMIT GTC com validade (``expireAfterSeconds`` — extensão
        do papel; padrão 1 h). Reserva ``price × quantity`` do USDT livre."""
        if str(side).upper() != "BUY":
            raise PaperOrderError("modo papel: só a COMPRA limit é simulada (venda continua a mercado)", code=-1013)
        if quantity is None or price is None:
            raise PaperOrderError("LIMIT sem quantity/price", code=-1102)
        symbol = symbol.upper()
        exchange = self.wallet.exchange
        try:
            exchange._base(symbol)
            order_quantity = float(quantity)
            limit_price = float(price)
            validity_seconds = float(DEFAULT_LIMIT_VALIDITY_SECONDS if expire_after_seconds is None else expire_after_seconds)
        except (TypeError, ValueError) as parse_error:
            raise PaperOrderError(f"ordem limit inválida: {parse_error}", code=-1013)
        if order_quantity <= 0 or limit_price <= 0 or validity_seconds <= 0:
            raise PaperOrderError("ordem limit inválida: quantidade, preço e validade precisam ser > 0", code=-1013)
        notional = order_quantity * limit_price
        if notional < exchange.min_notional:
            raise PaperOrderError(f"Filter failure: NOTIONAL ({notional:.2f} < {exchange.min_notional:.2f} {self.wallet.quote})",
                                  code=-1013)
        free_quote = self.wallet.balance(self.wallet.quote)
        if notional > free_quote + 1e-9:
            raise PaperOrderError(f"Account has insufficient balance for requested action. "
                                  f"({notional:.2f} > {free_quote:.2f} {self.wallet.quote} livre)", code=-2010)

        now_ms = int(self._clock() * 1000)
        exchange.balances[self.wallet.quote] = free_quote - notional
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
            "price": _fmt(limit_price),
            "origQty": _fmt(order_quantity),
            "executedQty": _fmt(0),
            "cummulativeQuoteQty": _fmt(0),
            "status": "NEW",
            "timeInForce": "GTC",
            "type": "LIMIT",
            "side": "BUY",
            "fills": [],
            "expireTime": now_ms + int(validity_seconds * 1000),
            "lockedQuote": notional,
            "checkedUntilMs": None,
            "lowestPriceSeen": None,
            "fillTriggerPrice": limit_fill_trigger_price(limit_price),   # D-019
            "paper": True,
        }
        self.wallet.open_orders.append(order)
        self.wallet.save()
        return dict(order)

    def process_open_orders(self, symbol=None):
        """Resolve as ordens limit abertas (de ``symbol`` ou todas): preenche,
        expira ou mantém. Falha ao ler preços = ordem segue aberta (sem decidir)."""
        if not self.wallet.open_orders:
            return
        now_ms = int(self._clock() * 1000)
        changed = False
        for order in list(self.wallet.open_orders):
            if symbol is not None and order["symbol"] != symbol.upper():
                continue
            previous_checkpoint = (order.get("checkedUntilMs"), order.get("lowestPriceSeen"))
            fill_ms = self._find_limit_touch(order, now_ms)
            if fill_ms is not None:
                self._fill_limit_order(order, fill_ms)
                changed = True
            elif now_ms >= int(order["expireTime"]) and self._window_fully_checked(order):
                self._close_limit_order(order, "EXPIRED", int(order["expireTime"]))
                changed = True
            elif (order.get("checkedUntilMs"), order.get("lowestPriceSeen")) != previous_checkpoint:
                changed = True
        if changed:
            self.wallet.save()

    @staticmethod
    def _window_bounds(order):
        """Velas de 1m INTEIRAS dentro da validade: [1º minuto cheio após a colocação, fim)."""
        first_minute_ms = (int(order["time"]) + MINUTE_MS - 1) // MINUTE_MS * MINUTE_MS
        window_end_ms = int(order["expireTime"]) // MINUTE_MS * MINUTE_MS
        return first_minute_ms, window_end_ms

    def _window_fully_checked(self, order):
        first_minute_ms, window_end_ms = self._window_bounds(order)
        if window_end_ms <= first_minute_ms:
            return True
        return int(order.get("checkedUntilMs") or 0) >= window_end_ms

    def _note_low(self, order, low_price):
        lowest_seen = order.get("lowestPriceSeen")
        order["lowestPriceSeen"] = low_price if lowest_seen is None else min(float(lowest_seen), low_price)

    def _find_limit_touch(self, order, now_ms):
        """Momento (ms) em que o preço público atravessou o limite dentro da validade, ou None.

        Regra (D-019): gatilho = limite × (1 − LIMIT_FILL_THROUGH_PCT/100); mínima
        de uma vela de 1m inteira da janela ≤ gatilho (fill no início dessa vela)
        ou, enquanto válida, preço atual ≤ gatilho (fill agora). O preço do fill
        continua sendo o limite. Velas já fechadas e checadas não são buscadas de
        novo (``checkedUntilMs``).
        """
        trigger_price = limit_fill_trigger_price(float(order["price"]))
        first_minute_ms, window_end_ms = self._window_bounds(order)
        start_ms = max(first_minute_ms, int(order.get("checkedUntilMs") or 0))
        for page_number in range(MAX_KLINE_PAGES):
            if start_ms >= min(window_end_ms, now_ms):
                break
            try:
                klines = self._public.get_klines(symbol=order["symbol"], interval="1m", startTime=start_ms,
                                                 endTime=window_end_ms - 1, limit=1000)
            except Exception:
                break                                    # sem dados: decide na próxima consulta
            next_start_ms = start_ms
            for kline in klines or []:
                open_ms = int(kline[0])
                if open_ms < start_ms or open_ms + MINUTE_MS > window_end_ms:
                    continue
                low_price = float(kline[3])
                self._note_low(order, low_price)
                if low_price <= trigger_price:
                    return open_ms
                if open_ms + MINUTE_MS <= now_ms:         # vela fechada: não precisa ser relida
                    order["checkedUntilMs"] = open_ms + MINUTE_MS
                    next_start_ms = open_ms + MINUTE_MS
            if next_start_ms == start_ms or not klines or len(klines) < 1000:
                break
            start_ms = next_start_ms

        if now_ms < int(order["expireTime"]):
            try:
                current_price = float(self.price_of(order["symbol"], refresh=True))
            except Exception:
                return None
            self._note_low(order, current_price)
            if current_price <= trigger_price:
                return now_ms
        return None

    def _fill_limit_order(self, order, fill_ms):
        """Executa ao preço limite (maker): sem slippage, taxa 0,1% na moeda base."""
        exchange = self.wallet.exchange
        quote = self.wallet.quote
        notional = float(order["lockedQuote"])
        exchange.balances[quote] = exchange.balance(quote) + notional   # devolve a reserva e executa
        try:
            fill = exchange.limit_buy_quote(order["symbol"], notional, float(order["price"]), ts=fill_ms,
                                            reason="ENTRADA_LIMIT")
        except (InsufficientBalance, ValueError):
            # não deveria ocorrer (validado na colocação): reserva já devolvida, ordem morta
            self.wallet.open_orders.remove(order)
            order.update({"status": "REJECTED", "updateTime": fill_ms, "lockedQuote": 0.0})
            self.wallet.orders.append(order)
            return
        self.wallet.open_orders.remove(order)
        order.update({
            "status": "FILLED",
            "updateTime": fill_ms,
            "executedQty": _fmt(fill.qty),
            "cummulativeQuoteQty": _fmt(fill.quote),
            "lockedQuote": 0.0,
            "fills": [{
                "price": _fmt(fill.price),
                "qty": _fmt(fill.qty),
                "commission": _fmt(fill.fee),
                "commissionAsset": fill.fee_asset,
                "tradeId": order["orderId"],
            }],
        })
        self.wallet.orders.append(order)
        self.wallet.trades.append({
            "symbol": order["symbol"], "id": order["orderId"], "orderId": order["orderId"],
            "price": _fmt(fill.price), "qty": _fmt(fill.qty), "quoteQty": _fmt(fill.quote),
            "commission": _fmt(fill.fee), "commissionAsset": fill.fee_asset,
            "time": fill_ms, "isBuyer": True, "isMaker": True, "isBestMatch": True,
        })

    def _close_limit_order(self, order, final_status, update_ms):
        """Expira/cancela: devolve o USDT reservado e arquiva a ordem."""
        quote = self.wallet.quote
        self.wallet.exchange.balances[quote] = self.wallet.balance(quote) + float(order.get("lockedQuote", 0.0) or 0.0)
        self.wallet.open_orders.remove(order)
        order.update({"status": final_status, "updateTime": int(update_ms), "lockedQuote": 0.0})
        self.wallet.orders.append(order)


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
