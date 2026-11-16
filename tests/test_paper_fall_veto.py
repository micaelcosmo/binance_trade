"""T-134 / D-021: veto de queda D1 + saída antecipada, SÓ no modo papel.

- EMA, amplitude e espera batem com ``simulation/modo_queda.py`` (variante D1)
  num conjunto sintético, inclusive o alinhamento "última vela de 1h fechada";
- veto bloqueia a entrada (IA não é chamada), saída antecipada vende a mercado;
- contrato ``estado.json["vetoQueda"]`` (chaves exatas, camelCase);
- modo real ignora (nenhuma vela de 1h buscada, entrada a mercado como hoje);
- falha de dados mantém o último estado e não quebra o ciclo.
Offline (ADR-0013): rede bloqueada.
"""
import json
import os
import socket
import time
import types

import numpy
import pytest

from binance_trade_bot.paper.ai_stub import PaperStubAnalyzer
from binance_trade_bot.paper.client import PaperClient, PaperWallet
from binance_trade_bot.paper.journal import FALL_VETO_LOG, PaperJournal
from binance_trade_bot.strategies import fall_veto
from binance_trade_bot.strategies.fall_veto import FallDetector, breadth_series, hold_flags
from binance_trade_bot.strategies.profit_gain_params import ProfitGainParams, parse_coin_list
from simulation import modo_queda
from tests.conftest import FakeBinanceClient

HOUR_MS = 3_600_000
BAR_MS = 900_000
PAPER_DIR = os.path.join("data", "paper")
COINS = ["ETH", "SOL", "ADA", "XRP"]
# universo padrão da amplitude (D-021): as 11 moedas de data/sim, onde o limite de 70% foi calibrado
SIM_COINS = list(modo_queda.UNIVERSES["sim"])
# moedas que a profit_gain opera nos testes: ARB fica fora do universo da amplitude
OPERATED_COINS = ["ETH", "SOL", "ARB"]
D1 = modo_queda.QuedaParams(name="D1 amplitude336h>=70% espera 24h", breadth_ema_h=336, breadth_min_frac=0.7, hold_h=24)
VETO_QUEDA_KEYS = {"ligado", "fracaoAbaixoEma", "moedasAvaliadas", "limiteFracao", "emaHoras", "esperaHoras",
                   "ativoAte", "entradasVetadas", "saidasAntecipadas", "atualizadoEm"}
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


class RecordingLogger:
    def __init__(self):
        self.messages = []

    def info(self, message, *args, **kwargs):
        self.messages.append(("info", str(message)))

    def warning(self, message, *args, **kwargs):
        self.messages.append(("warning", str(message)))

    def error(self, message, *args, **kwargs):
        self.messages.append(("error", str(message)))

    def warnings(self):
        return [message for level, message in self.messages if level in ("warning", "error")]


class HourlyPublic:
    """Rotas públicas falsas: velas de 1h por símbolo ({abertura_ms: fechamento}) e preço atual."""

    def __init__(self, hourly_by_symbol, clock=time.time, prices=None):
        self.hourly = hourly_by_symbol
        self.clock = clock
        self.prices = dict(prices or {})
        self.hourly_error = None
        self.hourly_calls = []

    def _price(self, symbol):
        if symbol in self.prices:
            return self.prices[symbol]
        closes = self.hourly.get(symbol) or {0: 1.0}
        return closes[max(closes)]

    def get_symbol_ticker(self, symbol=None):
        return {"symbol": symbol, "price": str(self._price(symbol))}

    def get_ticker(self, symbol=None):
        price = self._price(symbol)
        return {"symbol": symbol, "lastPrice": str(price), "priceChangePercent": "-3.0",
                "openPrice": str(price), "lowPrice": str(price), "quoteVolume": "1000000"}

    def get_symbol_info(self, symbol):
        return {"symbol": symbol, "filters": [{"filterType": "PRICE_FILTER", "tickSize": "0.01"},
                                              {"filterType": "LOT_SIZE", "stepSize": "0.0001"}]}

    def get_klines(self, symbol, interval, limit=500, startTime=None, endTime=None):
        if interval != "1h":
            price = self._price(symbol)
            return [[index, str(price), str(price), str(price), str(price), "1", index + 1, "0", 1, "0", "0", "0"]
                    for index in range(limit)]
        self.hourly_calls.append((symbol, startTime, limit))
        if self.hourly_error is not None:
            raise self.hourly_error
        now_ms = int(float(self.clock()) * 1000)
        opens = sorted(open_ms for open_ms in self.hourly.get(symbol, {}) if open_ms <= now_ms)
        opens = [open_ms for open_ms in opens if open_ms >= startTime][:limit] if startTime is not None else opens[-limit:]
        return [[open_ms, "0", "0", "0", str(self.hourly[symbol][open_ms]), "1", open_ms + HOUR_MS - 1,
                 "0", 1, "0", "0", "0"] for open_ms in opens]


# ================================================= paridade com a simulação
def _synthetic_matrix(hour_count=900, coin_count=6, seed=21):
    """Passeio aleatório com lacunas, moeda listada tarde e uma queda ampla (horas 640–700)."""
    generator = numpy.random.default_rng(seed)
    returns = generator.normal(0.0, 0.004, size=(coin_count, hour_count))
    returns[:, 640:700] -= 0.004                      # queda ampla: maioria abaixo da EMA 336h
    returns[:, 720:820] += 0.003                      # recuperação
    close_matrix = 100.0 * numpy.exp(numpy.cumsum(returns, axis=1))
    close_matrix[2, [500, 501, 650, 651, 652]] = numpy.nan   # lacunas de dados
    close_matrix[5, :300] = numpy.nan                         # listada depois
    return close_matrix


def _sim_universe(close_matrix, first_open_ms):
    hour_count = close_matrix.shape[1]
    hour_open_time = first_open_ms + numpy.arange(hour_count, dtype=numpy.int64) * HOUR_MS
    symbols = [f"C{index}USDT" for index in range(close_matrix.shape[0])]
    bar_open_time = numpy.arange(hour_open_time[0], hour_open_time[-1] + HOUR_MS, BAR_MS, dtype=numpy.int64)
    features = {symbol: types.SimpleNamespace(open_time=bar_open_time) for symbol in symbols}
    return types.SimpleNamespace(name="sintetico", symbols=symbols, features=features, hour_open_time=hour_open_time,
                                 hourly_close=close_matrix, hourly_high=close_matrix,
                                 btc_close=numpy.ones(hour_count), btc_high=numpy.ones(hour_count))


def test_ema_and_breadth_match_simulation_formulas():
    close_matrix = _synthetic_matrix()
    numpy.testing.assert_allclose(fall_veto.exponential_average(close_matrix, 336),
                                  modo_queda.exponential_average(close_matrix, 336), equal_nan=True)
    universe = _sim_universe(close_matrix, 1_700_000_000_000 // HOUR_MS * HOUR_MS)
    market_components, asset_components = modo_queda.hourly_components(universe, D1)

    fraction, valid_count, component = breadth_series(close_matrix, 336, 0.7, close_matrix.shape[0])

    assert asset_components == [] and len(market_components) == 1
    numpy.testing.assert_array_equal(component, market_components[0])
    assert component.any() and not component.all()                    # o cenário dispara e apaga
    sim_hold = modo_queda.rolling_max_hours(market_components[0].astype(float), int(D1.hold_h) + 1)[0] > 0
    numpy.testing.assert_array_equal(hold_flags(component, 24), sim_hold)


def test_detector_matches_simulation_flags_at_each_15m_decision():
    """FallDetector alimentado vela a vela (atualização incremental) == detector_flags da simulação."""
    close_matrix = _synthetic_matrix()
    first_open_ms = 1_700_000_000_000 // HOUR_MS * HOUR_MS
    universe = _sim_universe(close_matrix, first_open_ms)
    sim_flags = modo_queda.detector_flags(universe, D1)[universe.symbols[0]]
    bar_open_time = universe.features[universe.symbols[0]].open_time

    hourly_by_symbol = {}
    for row_index, symbol in enumerate(universe.symbols):
        hourly_by_symbol[symbol] = {int(universe.hour_open_time[column]): float(close_matrix[row_index, column])
                                    for column in range(close_matrix.shape[1])
                                    if numpy.isfinite(close_matrix[row_index, column])}
    clock = Clock(0)
    detector = FallDetector(HourlyPublic(hourly_by_symbol, clock=clock), [symbol[:-4] for symbol in universe.symbols],
                            "USDT", ProfitGainParams(), RecordingLogger(), clock=clock)

    compared = mismatches = 0
    for bar_index in range(420 * 4, len(bar_open_time)):
        decision_ms = int(bar_open_time[bar_index]) + BAR_MS
        clock.now = decision_ms / 1000.0
        detector.update()
        compared += 1
        mismatches += detector.is_on() != bool(sim_flags[bar_index])
    assert compared > 1500 and mismatches == 0
    assert sim_flags[420 * 4:].any() and not sim_flags[420 * 4:].all()


def test_hold_keeps_detector_on_24h_after_last_firing():
    component = numpy.zeros(100, dtype=bool)
    component[40] = True
    flags = hold_flags(component, 24)
    assert not flags[39] and flags[40:65].all() and not flags[65]   # liga em 40, apaga em 40 + 25


def _falling_hourly(end_open_ms, coins, flat_hours=700, falling_hours=30, drop=0.15):
    hourly_by_symbol = {}
    total_hours = flat_hours + falling_hours
    for coin_symbol in coins:
        closes = [100.0] * flat_hours + list(numpy.linspace(100.0, 100.0 * (1 - drop), falling_hours))
        hourly_by_symbol[f"{coin_symbol}USDT"] = {end_open_ms - (total_hours - 1 - index) * HOUR_MS: close
                                                  for index, close in enumerate(closes)}
    return hourly_by_symbol


def _flat_hourly(end_open_ms, coins, hours=730):
    return {f"{coin_symbol}USDT": {end_open_ms - (hours - 1 - index) * HOUR_MS: 100.0 for index in range(hours)}
            for coin_symbol in coins}


def test_active_until_marks_when_the_detector_turns_off():
    last_closed_open_ms = 1_700_000_000_000 // HOUR_MS * HOUR_MS
    hourly_by_symbol = _falling_hourly(last_closed_open_ms, COINS)
    clock = Clock((last_closed_open_ms + HOUR_MS) / 1000.0 + 30)
    detector = FallDetector(HourlyPublic(hourly_by_symbol, clock=clock), COINS, "USDT", ProfitGainParams(),
                            RecordingLogger(), clock=clock)
    assert detector.update() and detector.is_on()
    assert detector.state["fracao"] == 1.0 and detector.state["moedas"] == 4
    assert detector.state["ativo_ate_epoch"] == (last_closed_open_ms + 26 * HOUR_MS) / 1000.0

    for coin_symbol in COINS:                                  # mercado se recupera: sem novo disparo
        series = hourly_by_symbol[f"{coin_symbol}USDT"]
        for hour_number in range(1, 30):
            series[last_closed_open_ms + hour_number * HOUR_MS] = 130.0
    clock.now = detector.state["ativo_ate_epoch"] - 1
    detector.update()
    assert detector.is_on()                                    # ainda dentro da espera
    clock.now = detector.state["ativo_ate_epoch"]
    detector.update()
    assert not detector.is_on()


def test_incremental_fetch_and_no_refetch_within_the_hour():
    last_closed_open_ms = 1_700_000_000_000 // HOUR_MS * HOUR_MS
    clock = Clock((last_closed_open_ms + HOUR_MS) / 1000.0 + 5)
    public = HourlyPublic(_flat_hourly(last_closed_open_ms + 5 * HOUR_MS, COINS), clock=clock)
    detector = FallDetector(public, COINS, "USDT", ProfitGainParams(), RecordingLogger(), clock=clock)

    detector.update()
    assert [call[1:] for call in public.hourly_calls] == [(None, 1000)] * 4      # 1ª carga: 1000 velas
    public.hourly_calls.clear()
    clock.now += 20 * 60
    assert detector.update() is False and public.hourly_calls == []             # mesma hora: nada
    clock.now += HOUR_MS / 1000.0
    assert detector.update() is True
    assert {call[1] for call in public.hourly_calls} == {last_closed_open_ms + HOUR_MS}   # só as novas


def test_data_failure_keeps_last_state_and_never_raises():
    last_closed_open_ms = 1_700_000_000_000 // HOUR_MS * HOUR_MS
    clock = Clock((last_closed_open_ms + HOUR_MS) / 1000.0 + 5)
    public = HourlyPublic(_falling_hourly(last_closed_open_ms, COINS), clock=clock)
    logger = RecordingLogger()
    detector = FallDetector(public, COINS, "USDT", ProfitGainParams(), logger, clock=clock)
    assert detector.update() and detector.is_on()

    public.hourly_error = ConnectionError("sem rede")
    clock.now += HOUR_MS / 1000.0
    assert detector.update() is False and detector.is_on()                       # mantém o último estado
    assert any("mantendo o último estado" in message for message in logger.warnings())

    reborn = FallDetector(public, COINS, "USDT", ProfitGainParams(), RecordingLogger(), clock=clock,
                          restored_state=detector.export_state())                # reinício sem rede
    assert reborn.update() is False and reborn.is_on()

    public.hourly_error = None                                                   # rede volta, só 1 moeda
    partial = FallDetector(HourlyPublic({"ETHUSDT": public.hourly["ETHUSDT"]}, clock=clock), COINS, "USDT",
                           ProfitGainParams(), RecordingLogger(), clock=clock, restored_state={"ligado": True})
    assert partial.update() is False and partial.is_on()                         # 1 < mínimo de 3 moedas


# =========================================================== estratégia (papel)
def _payload(coin_symbol, price):
    return {
        "coin": coin_symbol, "current_price": price,
        "change_24h_pct": "-3.00%", "min_24h_change_pct": "-6.00%", "required_atr_bottom_pct": "-4.00%",
        "touched_lower_band_1h": True, "touched_lower_band_15m": False,
        "volume_15m_above_avg": True, "ema21_1h_distance_pct": "-2.50%",
        "bollinger_touch_timeframe": "1H", "suggested_atr_stop_loss": 5.0,
    }


def _last_closed_open_ms():
    return int(time.time() * 1000) // HOUR_MS * HOUR_MS - HOUR_MS


def _paper_strategy(make_strategy, hourly_by_symbol, **param_overrides):
    public = HourlyPublic(hourly_by_symbol)
    wallet = PaperWallet(os.path.join(PAPER_DIR, "carteira.json"), saldo_usdt=15.0)
    client = PaperClient(public, wallet)
    config = types.SimpleNamespace(
        BRIDGE="USDT", SUPPORTED_COIN_LIST=["USDT"] + OPERATED_COINS, STATE_DIR=PAPER_DIR, PAPER_MODE=True,
        AI_ANALYZER_FACTORY=PaperStubAnalyzer,
        PROFIT_GAIN_PARAMS=ProfitGainParams(regime_filter_sma200=False, **param_overrides))
    logger = RecordingLogger()
    strategy = make_strategy(client, config=config, logger=logger)
    strategy.journal = PaperJournal(client, base_dir=PAPER_DIR)
    strategy.get_enriched_data = lambda symbol: ((_payload("ETH", public._price(symbol)), False)
                                                 if symbol == "ETHUSDT" else (None, False))
    return strategy, client, wallet, public, logger


def _read_paper(name):
    with open(os.path.join(PAPER_DIR, name), encoding="utf-8") as handle:
        return json.load(handle)


def _events(event_type):
    with open(os.path.join(PAPER_DIR, "eventos.jsonl"), encoding="utf-8") as handle:
        return [row for row in map(json.loads, handle) if row["tipo"] == event_type]


@pytest.mark.parametrize("falling", [False, True])
def test_veto_blocks_entry_and_ai_only_when_detector_is_on(make_strategy, work_dir, falling):
    builder = _falling_hourly if falling else _flat_hourly
    strategy, client, wallet, public, logger = _paper_strategy(make_strategy, builder(_last_closed_open_ms(), SIM_COINS))

    strategy.scout()
    strategy.scout()                                                    # 2º scout na mesma hora

    veto = _read_paper("estado.json")["vetoQueda"]
    assert set(veto) == VETO_QUEDA_KEYS                                  # contrato exato (camelCase)
    assert veto["limiteFracao"] == 0.7 and veto["emaHoras"] == 336 and veto["esperaHoras"] == 24
    assert veto["moedasAvaliadas"] == 11 and veto["atualizadoEm"] is not None
    if falling:
        assert strategy.ai_agent.batch_calls == 0                       # IA não é chamada
        assert wallet.open_orders == [] and wallet.orders == []          # nenhuma entrada
        assert veto["ligado"] is True and veto["fracaoAbaixoEma"] == 1.0
        assert veto["entradasVetadas"] == 1                              # 1 por vela de 1h do detector
        assert isinstance(veto["ativoAte"], str) and "T" in veto["ativoAte"]
        veto_events = _events("veto_queda")
        assert len(veto_events) == 1 and "100.0%" in veto_events[0]["detalhe"] and veto_events[0]["moeda"] == "ETH"
        assert "MODO QUEDA" in strategy.last_ai_verdict
    else:
        assert strategy.ai_agent.batch_calls == 1 and len(wallet.open_orders) == 1   # entrada limit normal
        assert veto["ligado"] is False and veto["fracaoAbaixoEma"] == 0.0 and veto["ativoAte"] is None
        assert veto["entradasVetadas"] == 0


def _open_eth_position(strategy, client):
    response = client.create_order(symbol="ETHUSDT", side="BUY", type="MARKET", quoteOrderQty="14.85")
    strategy.in_operation, strategy.current_operation_coin = True, "ETH"
    strategy.active_buy_price = strategy._extract_avg_fill_price(response, 0.0)
    strategy.active_dynamic_stop_loss = 5.0
    strategy.operation_start_time = strategy.last_switch_time = time.time()
    strategy._register_operation("ETH", client.wallet.balance("ETH"))


def test_early_exit_sells_open_position_at_market(make_strategy, work_dir):
    strategy, client, wallet, public, logger = _paper_strategy(
        make_strategy, _falling_hourly(_last_closed_open_ms(), SIM_COINS))
    public.prices["ETHUSDT"] = 100.0
    _open_eth_position(strategy, client)
    public.prices["ETHUSDT"] = 99.0

    strategy.scout()

    assert not strategy.in_operation and wallet.balance("ETH") < 0.0001          # sobra < 1 step do LOT_SIZE
    assert wallet.orders[-1]["side"] == "SELL" and wallet.orders[-1]["type"] == "MARKET"
    assert strategy.daily_history[-1]["reason"] == "SAIDA_QUEDA" and strategy.trades_lost == 1
    assert strategy.registered_operation_coin is None
    exit_event = _events("saida_queda")[-1]
    assert exit_event["moeda"] == "ETH" and exit_event["preco"] == pytest.approx(99.0 * (1 - 0.0005))
    assert exit_event["plPct"] == pytest.approx((99.0 / strategy_buy_price(wallet) - 1) * 100, abs=0.01)
    assert _events("venda")[-1]["motivo"] == "saida_queda"
    assert _read_paper("estado.json")["vetoQueda"]["saidasAntecipadas"] == 1
    assert any("saída antecipada" in message for message in logger.warnings())
    with open(os.path.join(PAPER_DIR, FALL_VETO_LOG), encoding="utf-8") as handle:
        assert [json.loads(line)["evento"] for line in handle] == ["saida_antecipada"]


def strategy_buy_price(wallet):
    buy_order = next(order for order in wallet.orders if order["side"] == "BUY")
    return float(buy_order["cummulativeQuoteQty"]) / float(buy_order["executedQty"])


def test_early_exit_disabled_keeps_position(make_strategy, work_dir):
    strategy, client, wallet, public, logger = _paper_strategy(
        make_strategy, _falling_hourly(_last_closed_open_ms(), SIM_COINS), fall_veto_early_exit=False)
    public.prices["ETHUSDT"] = 100.0
    _open_eth_position(strategy, client)
    strategy.scout()
    assert strategy.in_operation and wallet.balance("ETH") > 0
    assert _events("saida_queda") == []


def test_pending_limit_is_canceled_when_detector_turns_on(make_strategy, work_dir):
    last_closed_open_ms = _last_closed_open_ms()
    strategy, client, wallet, public, logger = _paper_strategy(make_strategy, _flat_hourly(last_closed_open_ms, SIM_COINS))
    public.prices["ETHUSDT"] = 100.0                                     # preço não atravessa o limite (99,40)
    strategy.scout()                                                     # detector desligado: limit colocada
    assert strategy.pending_limit_entry is not None

    public.hourly.update(_falling_hourly(last_closed_open_ms, SIM_COINS))   # mercado caiu
    strategy.fall_detector.closes, strategy.fall_detector.last_closed_hour_ms = {}, None
    strategy.scout()

    assert strategy.pending_limit_entry is None and wallet.open_orders == []
    assert wallet.orders[-1]["status"] == "CANCELED" and wallet.balance("USDT") == pytest.approx(15.0)
    assert any("cancelada sem fill" in row["detalhe"] for row in _events("limite"))
    assert _read_paper("estado.json")["vetoQueda"]["entradasVetadas"] == 1
    assert strategy.ai_agent.batch_calls == 1                           # só a do 1º scout


def test_fall_veto_counters_accumulate_across_restarts(work_dir):
    wallet = PaperWallet(os.path.join(PAPER_DIR, "carteira.json"), saldo_usdt=15.0)
    client = PaperClient(HourlyPublic({}), wallet)
    journal = PaperJournal(client, base_dir=PAPER_DIR)
    assert journal.on_fall_veto(["ETH"], 0.8, hour_ms=1000) is True
    assert journal.on_fall_veto(["ETH"], 0.8, hour_ms=1000) is False     # mesma hora: não reconta
    assert journal.on_fall_veto(["SOL"], 0.75, hour_ms=1000 + HOUR_MS) is True
    journal.on_fall_exit("ETH", 99.0, -1.2, 0.8)

    reborn = PaperJournal(client, base_dir=PAPER_DIR)
    summary = reborn.fall_veto_summary(None)
    assert set(summary) == VETO_QUEDA_KEYS
    assert (summary["entradasVetadas"], summary["saidasAntecipadas"]) == (2, 1)
    assert summary["ligado"] is False and summary["fracaoAbaixoEma"] is None and summary["ativoAte"] is None
    assert reborn.on_fall_veto(["SOL"], 0.75, hour_ms=1000 + HOUR_MS) is False   # dedupe sobrevive ao reinício


# ======================================================= fail-closed no real
@pytest.mark.parametrize("config_extra", [
    {"PROFIT_GAIN_EXPLICIT_KEYS": frozenset({"fall_veto_enabled"})},
    {"PAPER_MODE": True},                                                 # flag sem PaperClient
])
def test_live_ignores_fall_veto(make_strategy, exchange, config_extra):
    client = FakeBinanceClient(exchange, {"ETHUSDT": 100.0, "BTCUSDT": 50000.0})
    logger = RecordingLogger()
    config = types.SimpleNamespace(BRIDGE="USDT", SUPPORTED_COIN_LIST=["ETH"], AI_ANALYZER_FACTORY=PaperStubAnalyzer,
                                   PROFIT_GAIN_PARAMS=ProfitGainParams(regime_filter_sma200=False), **config_extra)
    strategy = make_strategy(client, config=config, logger=logger)
    strategy.get_enriched_data = lambda symbol: (_payload("ETH", 100.0), False)

    assert strategy.fall_detector is None and strategy._fall_veto_on() is False
    strategy.scan_market()

    assert strategy.ai_agent.batch_calls == 1                            # IA chamada como hoje
    assert ("create_order", "ETHUSDT", "BUY") in client.calls and strategy.in_operation
    assert not any(call[0] == "get_klines" and call[2] == "1h" for call in client.calls)
    explicit = "PROFIT_GAIN_EXPLICIT_KEYS" in config_extra
    assert any("MODO QUEDA" in message for message in logger.warnings()) is explicit
    strategy._save_state()
    with open("profit_gain_state.json", encoding="utf-8") as handle:
        assert "fall_veto_state" not in json.load(handle)


def test_paper_with_fall_veto_disabled_has_no_detector(make_strategy, work_dir):
    strategy, client, wallet, public, logger = _paper_strategy(
        make_strategy, _falling_hourly(_last_closed_open_ms(), SIM_COINS), fall_veto_enabled=False)
    strategy.scout()
    assert strategy.fall_detector is None and public.hourly_calls == []
    assert strategy.ai_agent.batch_calls == 1                            # entra normalmente
    assert _read_paper("estado.json")["vetoQueda"]["ligado"] is False


def test_data_failure_does_not_break_paper_cycle(make_strategy, work_dir):
    strategy, client, wallet, public, logger = _paper_strategy(make_strategy, {})
    public.hourly_error = ConnectionError("rede caiu")
    strategy.scout()                                                     # não levanta
    veto = _read_paper("estado.json")["vetoQueda"]
    assert veto["ligado"] is False and veto["atualizadoEm"] is None
    assert any("MODO QUEDA" in message for message in logger.warnings())


def test_restart_restores_last_known_detector_state(make_strategy, work_dir):
    strategy, client, wallet, public, logger = _paper_strategy(
        make_strategy, _falling_hourly(_last_closed_open_ms(), SIM_COINS))
    strategy.scout()
    assert strategy.fall_detector.is_on()
    assert _read_paper("profit_gain_state.json")["fall_veto_state"]["ligado"] is True

    reborn, reborn_client, reborn_wallet, reborn_public, reborn_logger = _paper_strategy(make_strategy, {})
    reborn_public.hourly_error = ConnectionError("sem rede no reinício")
    assert reborn.fall_detector.is_on()                                  # último estado conhecido
    reborn.scout()
    assert reborn.ai_agent.batch_calls == 0                              # segue vetando


# ============================== rótulos do evento de limit encerrada (pedido do orquestrador)
@pytest.mark.parametrize("final_status, label", [
    ("EXPIRED", "expirou"), ("CANCELED", "cancelada"), ("REJECTED", "recusada"), ("UNKNOWN", "sem confirmação"),
    (None, "sem confirmação"),
])
def test_limit_end_event_uses_portuguese_label(work_dir, final_status, label):
    client = PaperClient(HourlyPublic({}), PaperWallet(os.path.join(PAPER_DIR, "carteira.json"), saldo_usdt=15.0))
    journal = PaperJournal(client, base_dir=PAPER_DIR)
    journal.on_limit_expired("ETH", 99.4, 99.6, final_status)
    detail = _events("limite")[-1]["detalhe"]
    assert detail.startswith(f"Ordem limit {label} sem fill") and "expired" not in detail


# =========================== universo da amplitude = o da simulação (fall_veto_breadth_coins)
def _hourly_symbols(public):
    return {call[0] for call in public.hourly_calls}


def test_default_breadth_universe_is_the_simulation_universe(make_strategy, work_dir):
    assert parse_coin_list(ProfitGainParams().fall_veto_breadth_coins) == [
        "ADA", "AVAX", "BNB", "BTC", "DOGE", "ETH", "LINK", "POL", "SOL", "TRUMP", "XRP"]
    assert sorted(parse_coin_list(ProfitGainParams().fall_veto_breadth_coins)) == sorted(modo_queda.UNIVERSES["sim"])
    strategy, client, wallet, public, logger = _paper_strategy(
        make_strategy, _falling_hourly(_last_closed_open_ms(), SIM_COINS + ["ARB"]))

    strategy.scout()

    assert strategy.fall_detector.coins == SIM_COINS
    assert _hourly_symbols(public) == {f"{coin_symbol}USDT" for coin_symbol in SIM_COINS}   # ARB não é buscada
    assert strategy.system_configuration.SUPPORTED_COIN_LIST == ["USDT"] + OPERATED_COINS   # o que o bot opera não muda


def test_configured_breadth_list_is_respected(make_strategy, work_dir):
    hourly_by_symbol = {**_falling_hourly(_last_closed_open_ms(), ["ETH", "SOL", "ADA"]),
                        **_flat_hourly(_last_closed_open_ms(), [coin for coin in SIM_COINS if coin not in ("ETH", "SOL", "ADA")])}
    strategy, client, wallet, public, logger = _paper_strategy(
        make_strategy, hourly_by_symbol, fall_veto_breadth_coins="eth, SOL,ada,ETH")

    strategy.scout()

    assert strategy.fall_detector.coins == ["ETH", "SOL", "ADA"]
    assert _hourly_symbols(public) == {"ETHUSDT", "SOLUSDT", "ADAUSDT"}
    veto = _read_paper("estado.json")["vetoQueda"]
    assert veto["ligado"] is True and veto["moedasAvaliadas"] == 3 and veto["fracaoAbaixoEma"] == 1.0


def test_coins_outside_the_list_do_not_enter_the_breadth(make_strategy, work_dir):
    """ARB (operada pelo bot, fora do universo) despenca; as 11 da sim ficam estáveis → detector desligado."""
    hourly_by_symbol = {**_flat_hourly(_last_closed_open_ms(), SIM_COINS),
                        **_falling_hourly(_last_closed_open_ms(), ["ARB"], drop=0.5)}
    strategy, client, wallet, public, logger = _paper_strategy(make_strategy, hourly_by_symbol)

    strategy.scout()

    veto = _read_paper("estado.json")["vetoQueda"]
    assert veto["ligado"] is False and veto["fracaoAbaixoEma"] == 0.0 and veto["moedasAvaliadas"] == 11
    assert "ARBUSDT" not in _hourly_symbols(public)
    assert strategy.ai_agent.batch_calls == 1                           # entrada segue normal


def test_minimum_valid_coins_uses_the_list_size(make_strategy, work_dir):
    """Lista de 11: precisa de max(3, 11 // 2) = 5 moedas válidas; com 4, não decide (mantém desligado)."""
    strategy, client, wallet, public, logger = _paper_strategy(
        make_strategy, _falling_hourly(_last_closed_open_ms(), ["ETH", "SOL", "ADA", "XRP"]))
    strategy.scout()
    veto = _read_paper("estado.json")["vetoQueda"]
    assert veto["ligado"] is False and veto["atualizadoEm"] is None
    assert any("mínimo 5" in message for message in logger.warnings())
