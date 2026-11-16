"""T-131 / D-210: entrada limit −0,6% válida 1 h SÓ no modo papel, medindo o fill.

Cliente papel: reserva o USDT, preenche ao preço limite quando uma vela de 1m
inteira da validade (ou o preço atual) negocia ≤ limite, expira e devolve a
reserva depois da validade. Estratégia: no papel a entrada vira limit; pendente
bloqueia nova entrada; expirou → volta a procurar; no real nada muda (mercado).
Diário: colocadas/preenchidas/expiradas e taxa de preenchimento acumulada.
Offline (ADR-0013): rede bloqueada, relógio controlado.
"""
import json
import os
import socket
import time
import types

import pytest

from binance_trade_bot.paper.ai_stub import PaperStubAnalyzer
from binance_trade_bot.paper.client import PaperClient, PaperOrderError, PaperWallet
from binance_trade_bot.paper.journal import LIMIT_LOG, PaperJournal
from binance_trade_bot.strategies.profit_gain_params import ProfitGainParams
from tests.conftest import FakeBinanceClient

MINUTE_MS = 60_000
PAPER_DIR = os.path.join("data", "paper")
_LOOPBACK = ("127.0.0.1", "::1", "localhost")


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    real_connect = socket.socket.connect

    def _guarded_connect(self, address, *args, **kwargs):
        host = address[0] if isinstance(address, tuple) else address
        if host in _LOOPBACK:
            return real_connect(self, address, *args, **kwargs)
        raise AssertionError(f"teste do modo papel tentou acessar a rede: {address}")

    monkeypatch.setattr(socket.socket, "connect", _guarded_connect)


class Clock:
    def __init__(self, start_epoch):
        self.now = float(start_epoch)

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


class LimitPublic:
    """Público falso com velas de 1m: mínima padrão por símbolo + mínimas pontuais."""

    def __init__(self, clock, prices, default_lows=None):
        self.clock = clock
        self.prices = dict(prices)
        self.default_lows = dict(default_lows or {})
        self.minute_lows = {}          # (símbolo, open_ms) -> mínima
        self.klines_error = None

    def get_symbol_ticker(self, symbol=None):
        return {"symbol": symbol, "price": str(self.prices[symbol])}

    def get_ticker(self, symbol=None):
        price = self.prices[symbol]
        return {"symbol": symbol, "lastPrice": str(price), "priceChangePercent": "-3.0",
                "openPrice": str(price), "lowPrice": str(price), "quoteVolume": "1000000"}

    def get_symbol_info(self, symbol):
        return {"symbol": symbol, "filters": [{"filterType": "PRICE_FILTER", "tickSize": "0.01"},
                                              {"filterType": "LOT_SIZE", "stepSize": "0.0001"}]}

    def get_klines(self, symbol, interval, limit=500, startTime=None, endTime=None):
        price = self.prices[symbol]
        if interval != "1m":
            return [[index, str(price), str(price), str(price), str(price), "1", index + 1, "0", 1, "0", "0", "0"]
                    for index in range(limit)]
        if self.klines_error is not None:
            raise self.klines_error
        now_ms = int(self.clock() * 1000)
        open_ms = (int(startTime) // MINUTE_MS) * MINUTE_MS
        last_ms = min(int(endTime) if endTime is not None else now_ms, now_ms)
        rows = []
        while open_ms <= last_ms and len(rows) < limit:
            low = self.minute_lows.get((symbol, open_ms), self.default_lows.get(symbol, price))
            rows.append([open_ms, str(price), str(price), str(low), str(price), "1", open_ms + MINUTE_MS - 1,
                         "0", 1, "0", "0", "0"])
            open_ms += MINUTE_MS
        return rows


def _start_epoch():
    """Meio de um minuto (xx:xx:30), para exercitar o minuto parcial da colocação."""
    return (int(time.time()) // 60) * 60 + 30.0


def _paper_client(work_dir, saldo=15.0, default_low=100.0):
    clock = Clock(_start_epoch())
    public = LimitPublic(clock, {"ETHUSDT": 100.0, "BTCUSDT": 50000.0}, {"ETHUSDT": default_low})
    wallet = PaperWallet(os.path.join(PAPER_DIR, "carteira.json"), saldo_usdt=saldo)
    return PaperClient(public, wallet, clock=clock), wallet, public, clock


def _minute_ms(epoch):
    return int(epoch * 1000) // MINUTE_MS * MINUTE_MS


# ================================================================ cliente
def test_limit_buy_reserves_quote_and_validates(work_dir):
    client, wallet, public, clock = _paper_client(work_dir)

    with pytest.raises(PaperOrderError) as small_order:
        client.create_order(symbol="ETHUSDT", side="BUY", type="LIMIT", quantity="0.0100", price="99.40")
    assert small_order.value.code == -1013                       # notional 0,99 < 5 USDT
    with pytest.raises(PaperOrderError) as missing_price:
        client.create_order(symbol="ETHUSDT", side="BUY", type="LIMIT", quantity="0.1")
    assert missing_price.value.code == -1102

    order = client.create_order(symbol="ETHUSDT", side="BUY", type="LIMIT", timeInForce="GTC",
                                quantity="0.1493", price="99.40", expireAfterSeconds=3600)
    notional = 0.1493 * 99.40
    assert order["status"] == "NEW" and order["expireTime"] == order["time"] + 3_600_000
    assert wallet.balance("USDT") == pytest.approx(15.0 - notional)
    assert float(client.get_asset_balance(asset="USDT")["locked"]) == pytest.approx(notional)
    usdt_row = next(row for row in client.get_account()["balances"] if row["asset"] == "USDT")
    assert float(usdt_row["free"]) + float(usdt_row["locked"]) == pytest.approx(15.0)
    assert [row["orderId"] for row in client.get_open_orders(symbol="ETHUSDT")] == [order["orderId"]]

    with pytest.raises(PaperOrderError) as no_balance:            # reserva não pode ser usada de novo
        client.create_order(symbol="ETHUSDT", side="BUY", type="LIMIT", quantity="0.1", price="99.40")
    assert no_balance.value.code == -2010


def test_limit_fills_when_full_minute_low_touches_limit(work_dir, make_strategy):
    client, wallet, public, clock = _paper_client(work_dir)
    order = client.create_order(symbol="ETHUSDT", side="BUY", type="LIMIT", quantity="0.1493", price="99.40")
    touch_minute_ms = _minute_ms(clock.now) + 5 * MINUTE_MS
    public.minute_lows[("ETHUSDT", touch_minute_ms)] = 99.30
    clock.advance(10 * 60)

    filled = client.get_order(symbol="ETHUSDT", orderId=order["orderId"])

    assert filled["status"] == "FILLED" and filled["updateTime"] == touch_minute_ms
    assert float(filled["fills"][0]["price"]) == pytest.approx(99.40)          # preço limite, sem slippage
    assert float(filled["executedQty"]) == pytest.approx(0.1493)
    assert wallet.balance("ETH") == pytest.approx(0.1493 * (1 - 0.001))      # taxa 0,1% (D-202)
    assert wallet.balance("USDT") == pytest.approx(15.0 - 0.1493 * 99.40)
    assert wallet.locked("USDT") == 0.0 and client.get_open_orders() == []
    trade = client.get_my_trades(symbol="ETHUSDT")[-1]
    assert trade["isBuyer"] is True and trade["isMaker"] is True and trade["time"] == touch_minute_ms
    assert make_strategy(client)._extract_avg_fill_price(filled, 0.0) == pytest.approx(99.40)


def test_touch_in_placement_minute_does_not_count(work_dir):
    client, wallet, public, clock = _paper_client(work_dir)
    order = client.create_order(symbol="ETHUSDT", side="BUY", type="LIMIT", quantity="0.1493", price="99.40")
    public.minute_lows[("ETHUSDT", _minute_ms(clock.now))] = 98.0   # mínima de ANTES da colocação
    clock.advance(2 * 60)
    assert client.get_order(symbol="ETHUSDT", orderId=order["orderId"])["status"] == "NEW"


def test_current_price_through_limit_fills_immediately(work_dir):
    client, wallet, public, clock = _paper_client(work_dir)
    order = client.create_order(symbol="ETHUSDT", side="BUY", type="LIMIT", quantity="0.1493", price="99.40")
    clock.advance(10)
    public.prices["ETHUSDT"] = 99.40                                    # tocou: ainda não (D-019)
    assert client.get_order(symbol="ETHUSDT", orderId=order["orderId"])["status"] == "NEW"
    public.prices["ETHUSDT"] = 99.35                                    # ≤ 99,40 × 0,9995 = 99,3503
    filled = client.get_order(symbol="ETHUSDT", orderId=order["orderId"])
    assert filled["status"] == "FILLED" and filled["updateTime"] == int(clock.now * 1000)
    assert float(filled["fills"][0]["price"]) == pytest.approx(99.40)


# ---------------------------------------- D-019: atravessar 0,05% (T-133)
@pytest.mark.parametrize("minute_low, expected_status", [
    (99.40, "NEW"),            # tocou exatamente o limite: não preenche
    (99.36, "NEW"),            # atravessou 0,04%: ainda não
    (99.3503, "FILLED"),       # limite × (1 − 0,0005): preenche
    (99.30, "FILLED"),         # atravessou 0,10%
])
def test_minute_low_must_cross_limit_by_five_hundredths_pct(work_dir, minute_low, expected_status):
    from binance_trade_bot.paper.client import LIMIT_FILL_THROUGH_PCT, limit_fill_trigger_price

    assert LIMIT_FILL_THROUGH_PCT == 0.05
    assert limit_fill_trigger_price(99.40) == pytest.approx(99.40 * 0.9995)
    client, wallet, public, clock = _paper_client(work_dir)
    order = client.create_order(symbol="ETHUSDT", side="BUY", type="LIMIT", quantity="0.1493", price="99.40")
    assert order["fillTriggerPrice"] == pytest.approx(99.40 * 0.9995)
    public.minute_lows[("ETHUSDT", _minute_ms(clock.now) + 2 * MINUTE_MS)] = minute_low
    clock.advance(5 * 60)

    result = client.get_order(symbol="ETHUSDT", orderId=order["orderId"])

    assert result["status"] == expected_status
    if expected_status == "FILLED":
        assert float(result["fills"][0]["price"]) == pytest.approx(99.40)    # fill no limite, não no gatilho
        assert wallet.balance("ETH") == pytest.approx(0.1493 * (1 - 0.001))  # taxa 0,1%
    else:
        assert wallet.balance("ETH") == 0.0 and wallet.locked("USDT") > 0


def test_limit_expires_without_fill_and_refunds(work_dir):
    client, wallet, public, clock = _paper_client(work_dir, default_low=99.50)
    order = client.create_order(symbol="ETHUSDT", side="BUY", type="LIMIT", quantity="0.1493", price="99.40")
    clock.advance(30 * 60)
    assert client.get_order(symbol="ETHUSDT", orderId=order["orderId"])["status"] == "NEW"
    clock.advance(31 * 60)

    expired = client.get_order(symbol="ETHUSDT", orderId=order["orderId"])

    assert expired["status"] == "EXPIRED" and expired["updateTime"] == order["expireTime"]
    assert expired["lowestPriceSeen"] == pytest.approx(99.50)
    assert wallet.balance("USDT") == pytest.approx(15.0) and wallet.locked("USDT") == 0.0
    assert wallet.balance("ETH") == 0.0 and client.get_my_trades(symbol="ETHUSDT") == []
    with open(os.path.join(PAPER_DIR, "carteira.json"), encoding="utf-8") as wallet_handle:
        saved_wallet = json.load(wallet_handle)
    assert saved_wallet["openOrders"] == [] and saved_wallet["orders"][-1]["status"] == "EXPIRED"


def test_expiry_waits_until_the_window_can_be_checked(work_dir):
    client, wallet, public, clock = _paper_client(work_dir, default_low=99.50)
    order = client.create_order(symbol="ETHUSDT", side="BUY", type="LIMIT", quantity="0.1493", price="99.40")
    public.klines_error = ConnectionError("sem velas")
    clock.advance(61 * 60)
    assert client.get_order(symbol="ETHUSDT", orderId=order["orderId"])["status"] == "NEW"
    public.klines_error = None
    assert client.get_order(symbol="ETHUSDT", orderId=order["orderId"])["status"] == "EXPIRED"


def test_cancel_open_limit_refunds_and_open_order_survives_restart(work_dir):
    client, wallet, public, clock = _paper_client(work_dir)
    first = client.create_order(symbol="ETHUSDT", side="BUY", type="LIMIT", quantity="0.0600", price="99.40")
    second = client.create_order(symbol="ETHUSDT", side="BUY", type="LIMIT", quantity="0.0600", price="99.40")

    reborn_wallet = PaperWallet(os.path.join(PAPER_DIR, "carteira.json"), saldo_usdt=15.0)
    assert len(reborn_wallet.open_orders) == 2
    assert reborn_wallet.locked("USDT") == pytest.approx(2 * 0.06 * 99.40)
    reborn_client = PaperClient(public, reborn_wallet, clock=clock)

    canceled = reborn_client.cancel_order(symbol="ETHUSDT", orderId=first["orderId"])
    assert canceled["status"] == "CANCELED"
    assert reborn_wallet.balance("USDT") == pytest.approx(15.0 - 0.06 * 99.40)
    with pytest.raises(PaperOrderError) as unknown_order:
        reborn_client.cancel_order(symbol="ETHUSDT", orderId=first["orderId"])
    assert unknown_order.value.code == -2011
    assert [row["orderId"] for row in reborn_client.get_open_orders(symbol="ETHUSDT")] == [second["orderId"]]


# ============================================================ estratégia
def _payload(coin, price):
    """Dossiê que passa no Porteiro (formato de get_enriched_data)."""
    return {
        "coin": coin, "current_price": price,
        "change_24h_pct": "-3.00%", "min_24h_change_pct": "-6.00%", "required_atr_bottom_pct": "-4.00%",
        "touched_lower_band_1h": True, "touched_lower_band_15m": False,
        "volume_15m_above_avg": True, "ema21_1h_distance_pct": "-2.50%",
        "bollinger_touch_timeframe": "1H", "suggested_atr_stop_loss": 5.0,
    }


class RecordingLogger:
    def __init__(self):
        self.warnings = []

    def info(self, message, *args, **kwargs):
        pass

    def warning(self, message, *args, **kwargs):
        self.warnings.append(str(message))

    def error(self, message, *args, **kwargs):
        pass


def _paper_strategy(make_strategy, work_dir, default_low=100.0, **param_overrides):
    client, wallet, public, clock = _paper_client(work_dir, default_low=default_low)
    config = types.SimpleNamespace(
        BRIDGE="USDT", SUPPORTED_COIN_LIST=["ETH"], STATE_DIR=PAPER_DIR, PAPER_MODE=True,
        AI_ANALYZER_FACTORY=PaperStubAnalyzer,
        PROFIT_GAIN_PARAMS=ProfitGainParams(regime_filter_sma200=False, **param_overrides))
    strategy = make_strategy(client, config=config)
    strategy.journal = PaperJournal(client, base_dir=PAPER_DIR, clock=clock)
    strategy.get_enriched_data = lambda symbol: (_payload("ETH", public.prices[symbol]), False)
    return strategy, client, wallet, public, clock


def _read_paper_state(name):
    with open(os.path.join(PAPER_DIR, name), encoding="utf-8") as state_handle:
        return json.load(state_handle)


def test_paper_entry_is_limit_and_blocks_new_entries_until_fill(make_strategy, work_dir):
    strategy, client, wallet, public, clock = _paper_strategy(make_strategy, work_dir)

    strategy.scout()                                                     # IA aprova ETH → limit

    assert wallet.orders == [] and len(wallet.open_orders) == 1           # nenhuma ordem a mercado
    pending = strategy.pending_limit_entry
    assert pending["coin"] == "ETH" and pending["limit_price"] == pytest.approx(99.40)   # 100 × (1 − 0,6%)
    assert pending["quantity"] == pytest.approx(0.1493)                  # 0,99 × 15 / 99,40 (step 0,0001)
    assert pending["expires_at"] - pending["placed_at"] == pytest.approx(3600.0)
    assert _read_paper_state("profit_gain_state.json")["pending_limit_entry"]["order_id"] == pending["order_id"]
    assert not strategy.in_operation and strategy.ai_agent.batch_calls == 1

    clock.advance(3 * 60)
    strategy.scout()                                                     # pendente: nada de IA nem 2ª ordem
    assert strategy.ai_agent.batch_calls == 1 and len(wallet.open_orders) == 1
    paper_state = _read_paper_state("estado.json")
    assert paper_state["entradaLimit"]["pendente"]["moeda"] == "ETH"
    assert paper_state["usdt"] == pytest.approx(15.0)                    # livre + reservado

    touch_minute_ms = _minute_ms(clock.now) + MINUTE_MS                  # vela ainda não checada
    public.minute_lows[("ETHUSDT", touch_minute_ms)] = 99.35
    clock.advance(2 * 60)
    strategy.scout()                                                     # preencheu → em operação

    assert strategy.in_operation and strategy.current_operation_coin == "ETH"
    assert strategy.pending_limit_entry is None
    assert strategy.active_buy_price == pytest.approx(99.40)
    assert strategy.registered_operation_coin == "ETH"
    assert [order["type"] for order in wallet.orders] == ["LIMIT"]
    paper_state = _read_paper_state("estado.json")
    assert paper_state["entradaLimit"]["preenchidas"] == 1 and paper_state["entradaLimit"]["taxaPreenchimentoPct"] == 100.0
    assert paper_state["entradaLimit"]["tempoMedioAteFillSeg"] == pytest.approx(
        touch_minute_ms / 1000.0 - pending["placed_at"], abs=0.1)        # 3,5 min
    assert paper_state["funil"]["compras"] == 1 and paper_state["posicao"]["moeda"] == "ETH"
    assert "pending_limit_entry" not in _read_paper_state("profit_gain_state.json")


def test_paper_limit_expiry_resumes_search(make_strategy, work_dir):
    strategy, client, wallet, public, clock = _paper_strategy(make_strategy, work_dir, default_low=99.80)
    strategy.scout()
    first_order_id = strategy.pending_limit_entry["order_id"]

    clock.advance(61 * 60)
    strategy.scout()                                                     # expirou → procura de novo no ciclo

    assert wallet.orders[-1]["orderId"] == first_order_id and wallet.orders[-1]["status"] == "EXPIRED"
    assert strategy.ai_agent.batch_calls == 2
    assert strategy.pending_limit_entry["order_id"] != first_order_id    # nova entrada limit
    assert not strategy.in_operation
    limit_rows = [json.loads(line) for line in open(os.path.join(PAPER_DIR, LIMIT_LOG), encoding="utf-8")]
    assert [row["evento"] for row in limit_rows] == ["colocada", "expirada", "colocada"]
    assert limit_rows[1]["precoMinimoVisto"] == pytest.approx(99.80)
    summary = _read_paper_state("estado.json")["entradaLimit"]
    assert (summary["colocadas"], summary["preenchidas"], summary["expiradas"]) == (2, 0, 1)
    assert summary["taxaPreenchimentoPct"] == 0.0


def test_paper_with_limit_disabled_buys_at_market(make_strategy, work_dir):
    strategy, client, wallet, public, clock = _paper_strategy(make_strategy, work_dir, limit_entry_enabled=False)
    strategy.scout()
    assert strategy.in_operation and strategy.pending_limit_entry is None
    assert [order["type"] for order in wallet.orders] == ["MARKET"]


# --------------------------------------------------- fail-closed no real
def _live_config(**extra):
    base = dict(BRIDGE="USDT", SUPPORTED_COIN_LIST=["ETH"], AI_ANALYZER_FACTORY=PaperStubAnalyzer,
                PROFIT_GAIN_PARAMS=ProfitGainParams(regime_filter_sma200=False, limit_entry_enabled=True))
    base.update(extra)
    return types.SimpleNamespace(**base)


@pytest.mark.parametrize("config_extra", [
    {"PROFIT_GAIN_EXPLICIT_KEYS": frozenset({"limit_entry_enabled"})},   # alguém ligou no user.cfg
    {"PAPER_MODE": True},                                                # flag sem o PaperClient
    {"PAPER_MODE": "true"},                                              # valor não booleano
])
def test_live_ignores_limit_entry_and_buys_at_market(make_strategy, exchange, config_extra):
    client = FakeBinanceClient(exchange, {"ETHUSDT": 100.0, "BTCUSDT": 50000.0})
    logger = RecordingLogger()
    strategy = make_strategy(client, config=_live_config(**config_extra), logger=logger)
    strategy.get_enriched_data = lambda symbol: (_payload("ETH", 100.0), False)

    strategy.scan_market()

    assert ("create_order", "ETHUSDT", "BUY") in client.calls            # entrada a mercado, como hoje
    assert strategy.in_operation and strategy.pending_limit_entry is None
    assert strategy._limit_entry_active() is False
    explicit = "PROFIT_GAIN_EXPLICIT_KEYS" in config_extra
    assert any("ENTRADA LIMIT" in warning for warning in logger.warnings) is explicit


def test_paper_client_without_paper_mode_flag_is_live_path(make_strategy, work_dir):
    client, wallet, public, clock = _paper_client(work_dir)
    config = types.SimpleNamespace(BRIDGE="USDT", SUPPORTED_COIN_LIST=["ETH"], STATE_DIR=PAPER_DIR,
                                   AI_ANALYZER_FACTORY=PaperStubAnalyzer,
                                   PROFIT_GAIN_PARAMS=ProfitGainParams(regime_filter_sma200=False))
    strategy = make_strategy(client, config=config)
    strategy.get_enriched_data = lambda symbol: (_payload("ETH", 100.0), False)
    strategy.scan_market()
    assert [order["type"] for order in wallet.orders] == ["MARKET"]


def test_live_never_loads_pending_limit_from_state(make_strategy, exchange):
    with open("profit_gain_state.json", "w", encoding="utf-8") as state_handle:
        json.dump({"pending_limit_entry": {"coin": "ETH", "symbol": "ETHUSDT", "order_id": 7,
                                           "limit_price": 99.4, "expires_at": time.time() + 3600}}, state_handle)
    client = FakeBinanceClient(exchange, {"ETHUSDT": 100.0, "BTCUSDT": 50000.0})
    strategy = make_strategy(client, config=_live_config())
    assert strategy.pending_limit_entry is None
    strategy._save_state()
    with open("profit_gain_state.json", encoding="utf-8") as state_handle:
        assert "pending_limit_entry" not in json.load(state_handle)


# ================================================================ diário
def test_journal_limit_counts_accumulate_across_restarts(work_dir):
    client, wallet, public, clock = _paper_client(work_dir)
    journal = PaperJournal(client, base_dir=PAPER_DIR, clock=clock)
    for order_number in range(3):
        journal.on_limit_placed("ETH", 100.0, 99.4, 0.1493, clock.now, clock.now + 3600)
    journal.on_limit_filled("ETH", 99.4, 99.4, 600.0, 0.1493)
    journal.on_limit_expired("ETH", 99.4, 99.6, "EXPIRED")

    summary = journal.write_state(None)["entradaLimit"]
    assert (summary["colocadas"], summary["preenchidas"], summary["expiradas"]) == (3, 1, 1)
    assert summary["taxaPreenchimentoPct"] == 50.0                       # preenchidas ÷ resolvidas
    assert summary["tempoMedioAteFillSeg"] == 600.0 and summary["pendente"] is None

    reborn = PaperJournal(client, base_dir=PAPER_DIR, clock=clock)       # novo processo
    assert reborn.ciclos == 0                                            # funil/ciclos zeram (D-502) ...
    assert reborn.limit_summary()["colocadas"] == 3                      # ... a taxa do limit acumula
    assert reborn.limit_summary()["taxaPreenchimentoPct"] == 50.0

    with open(os.path.join(PAPER_DIR, "eventos.jsonl"), encoding="utf-8") as events_handle:
        event_types = [json.loads(line)["tipo"] for line in events_handle]
    assert event_types.count("limite") == 5
