"""T-136: ensaio do bot real — relógio simulado, replay sem lookahead e uma rodada curta do harness.

Offline: usa só o cache data/sim (pula se não houver) e roda no diretório temporário em D:.
"""
import os

import pytest

from simulation.ensaio.relogio import ModulePatch, SimClock

DATA_FILE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "sim", "ETHUSDT_15m.csv.gz")
needs_data = pytest.mark.skipif(not os.path.exists(DATA_FILE), reason="sem o cache data/sim")


def test_relogio_patch_time_datetime_e_restore():
    import binance_trade_bot.strategies.profit_gain_strategy as strategy_module

    original_time = strategy_module.time
    clock = SimClock(1_700_000_000.0)          # 2023-11-14 22:13:20 UTC
    with ModulePatch(clock, [strategy_module]):
        assert strategy_module.time.time() == 1_700_000_000.0
        strategy_module.time.sleep(2)
        assert clock() == 1_700_000_002.0
        local_now = strategy_module.datetime.now()
        assert (local_now.hour, local_now.minute) == (19, 13)   # UTC−3
    assert strategy_module.time is original_time
    clock.set(10)                                # nunca volta
    assert clock() == 1_700_000_002.0


@needs_data
def test_klines_sem_lookahead_e_vela_em_formacao():
    from simulation.ensaio.mercado import BAR_MS, ReplayMarket, Timeline, date_to_ms

    start_ms = date_to_ms("2025-03-01")
    timeline = Timeline(["ETH"], start_ms, start_ms + 2 * 86_400_000)
    clock = SimClock(start_ms / 1000)
    market = ReplayMarket(timeline, clock)
    bar_ms = start_ms + 40 * BAR_MS
    market.set_tick(bar_ms, 5)                   # minuto 5: caminho O → L
    clock.set(bar_ms / 1000 + 300)
    now_ms = int(clock() * 1000)
    bars = timeline.bars["ETHUSDT"]
    position = int((bars["open_time"] == bar_ms).nonzero()[0][0])
    for interval, period_ms in (("15m", BAR_MS), ("1h", 3_600_000), ("4h", 14_400_000), ("1d", 86_400_000)):
        rows = market.klines("ETHUSDT", interval, limit=50)
        assert rows, interval
        for row in rows[:-1]:
            assert row[0] + period_ms <= now_ms, (interval, row[0])      # fechadas
        assert rows[-1][0] <= now_ms < rows[-1][0] + period_ms            # a última é a em formação
    forming = market.klines("ETHUSDT", "15m", limit=1)[-1]
    assert float(forming[1]) == bars["open"][position]
    assert float(forming[4]) == pytest.approx(bars["low"][position])      # no minuto 5 o preço está na mínima
    assert float(forming[2]) <= bars["high"][position]
    assert float(forming[5]) == pytest.approx(bars["volume"][position] / 3)
    # pedido de "1m" (fill da limit) só devolve velas de 15m já fechadas
    minute_rows = market.klines("ETHUSDT", "1m", limit=1000, start_ms=bar_ms - 4 * BAR_MS, end_ms=bar_ms + 4 * BAR_MS)
    assert all(row[0] + BAR_MS <= now_ms for row in minute_rows)
    assert market.lookahead_violations == []
    ticker = market.ticker_24h("ETHUSDT")
    assert float(ticker["lastPrice"]) == market.price("ETHUSDT")


@needs_data
def test_rodada_curta_do_bot_real_sem_violacoes():
    from simulation.ensaio.harness import Scenario, run_scenario

    report = run_scenario(Scenario(name="teste_curto", start="2025-04-20", days=0.5))
    assert report["excecoes"] == []
    assert [violation for violation in report["violacoes"] if violation["tipo"] != "stop_estourado"] == []
    assert report["scouts"] >= 48 * 4 * 0.5
    assert report["saldo_final"] > 0


@needs_data
def test_ia_lixo_nunca_compra():
    from simulation.ensaio.harness import Scenario, run_scenario

    report = run_scenario(Scenario(name="teste_lixo", start="2025-04-20", days=0.5, ia="lixo_compat"))
    assert report["compras"] == 0
    assert not [violation for violation in report["violacoes"] if violation["tipo"] == "ia_lixo_comprou"]
