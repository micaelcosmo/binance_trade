"""Testes do simulador de rotação por momentum (E11 / T-141, simulation/pesquisa/momentum.py).

* sem lookahead: (a) os sinais na hora t são os mesmos com os dados truncados em t; (b) bagunçar TODOS os preços
  depois de um instante T não muda nenhuma decisão/ordem anterior a T;
* ficar em USDT dá 11,00; comprar e segurar bate com a conta fechada;
* stop no pior caso: numa vela que fura o stop e também passaria a meta, o stop ganha e a meta não conta.
"""
import dataclasses
import math
import os

import numpy
import pytest

from simulation.pesquisa import momentum

DATA_OK = os.path.exists(os.path.join(momentum.ROOT, "data", "sim", "BTCUSDT_1h.csv.gz"))
needs_data = pytest.mark.skipif(not DATA_OK, reason="sem data/sim")

PARAM_SETS = [
    momentum.Params(name="raw L7 breadth", lookback_days=7, regime="breadth", coin_ema_days=10, trail_atr=3.0),
    momentum.Params(name="voladj L3 btc", lookback_days=3, score_type="voladj", regime="btc", rebalance_hours=4),
    momentum.Params(name="raw L1 none 2 slots", lookback_days=1, slots=2, keep_rank=3, loss_floor=9.5,
                    trail_atr=2.0, tighten_zone=0.05, tighten_atr=1.0),
]


def nan_equal(left, right) -> bool:
    return bool(numpy.array_equal(numpy.asarray(left, dtype=float), numpy.asarray(right, dtype=float), equal_nan=True))


@pytest.fixture(scope="module")
def market():
    return momentum.load_market("sim")


@needs_data
@pytest.mark.parametrize("params", PARAM_SETS, ids=lambda params: params.name)
def test_signals_at_t_do_not_change_when_data_is_truncated_at_t(market, params):
    full = momentum.compute_signals(market, params)
    for hour_text in ("2025-03-10", "2025-11-21", "2026-06-02"):
        hour_index = int(numpy.searchsorted(market.hour_open_time, momentum.date_to_ms(hour_text))) + 13
        close_ms = int(market.hour_open_time[hour_index]) + momentum.HOUR_MS
        truncated_market = momentum.truncate_market(market, close_ms)
        assert len(truncated_market.hour_open_time) == hour_index + 1
        truncated = momentum.compute_signals(truncated_market, params)
        assert nan_equal(full.score[:, hour_index], truncated.score[:, hour_index])
        assert nan_equal(full.atr[:, hour_index], truncated.atr[:, hour_index])
        assert bool(full.regime_on[hour_index]) == bool(truncated.regime_on[hour_index])
        assert numpy.array_equal(full.coin_ok[:, hour_index], truncated.coin_ok[:, hour_index])
        assert bool(full.decision_hour[hour_index]) == bool(truncated.decision_hour[hour_index])


def scrambled_after(market, cut_ms: int, seed: int):
    """Cópia do mercado com TODOS os preços de velas que fecham depois de ``cut_ms`` multiplicados ao acaso."""
    generator = numpy.random.default_rng(seed)
    future_hours = (market.hour_open_time + momentum.HOUR_MS) > cut_ms
    factor = numpy.exp(generator.normal(0, 0.05, size=(len(market.symbols), int(future_hours.sum()))))
    arrays = {}
    for name in ("open_raw", "high_raw", "low_raw", "close_raw"):
        values = getattr(market, name).copy()
        values[:, future_hours] = values[:, future_hours] * factor
        arrays[name] = values
    candle_values = numpy.stack([arrays["high_raw"], arrays["low_raw"], arrays["open_raw"], arrays["close_raw"]])
    has_candle = numpy.isfinite(arrays["close_raw"])
    arrays["high_raw"] = numpy.where(has_candle, numpy.max(numpy.nan_to_num(candle_values, nan=-numpy.inf), axis=0),
                                     numpy.nan)
    arrays["low_raw"] = numpy.where(has_candle, numpy.min(numpy.nan_to_num(candle_values, nan=numpy.inf), axis=0),
                                    numpy.nan)
    daily_close = []
    for open_times, closes in zip(market.daily_open_time, market.daily_close):
        future_days = (open_times + momentum.DAY_MS) > cut_ms
        changed = closes.copy()
        changed[future_days] = changed[future_days] * numpy.exp(generator.normal(0, 0.1, size=int(future_days.sum())))
        daily_close.append(changed)
    btc_future = (market.btc_daily_open_time + momentum.DAY_MS) > cut_ms
    btc_daily = market.btc_daily_close.copy()
    btc_daily[btc_future] = btc_daily[btc_future] * 0.5
    btc_hourly = market.btc_hourly_close.copy()
    btc_hourly[future_hours] = btc_hourly[future_hours] * 0.5
    return dataclasses.replace(market, daily_close=daily_close, btc_daily_close=btc_daily,
                               btc_hourly_close=btc_hourly, **arrays)


@needs_data
@pytest.mark.parametrize("params", PARAM_SETS, ids=lambda params: params.name)
def test_scrambling_the_future_does_not_change_past_decisions(market, params):
    windows = [window for window in momentum.build_windows(market) if window[0] == "calibracao"]
    checked_orders = 0
    changed_outcomes = 0
    for _segment, start_ms, end_ms in windows[100::120]:
        cut_ms = start_ms + 12 * momentum.DAY_MS + 7 * momentum.HOUR_MS
        original = momentum.run_window(market, momentum.compute_signals(market, params), params, start_ms, end_ms,
                                       tighten_goal=13.0, keep_log=True)
        changed_market = scrambled_after(market, cut_ms, seed=start_ms % 1000)
        changed = momentum.run_window(changed_market, momentum.compute_signals(changed_market, params), params,
                                      start_ms, end_ms, tighten_goal=13.0, keep_log=True)
        # decisões tomadas em velas que fecham até cut_ms, e ordens executadas em velas que abrem antes de cut_ms
        def before_cut(entry):
            if entry[1] == "decisao":
                return entry[0] + momentum.HOUR_MS <= cut_ms
            return entry[0] < cut_ms
        original_before = [entry for entry in original.log if before_cut(entry)]
        changed_before = [entry for entry in changed.log if before_cut(entry)]
        assert original_before == changed_before
        checked_orders += len(original_before)
        changed_outcomes += original.log != changed.log
    # o teste não é vazio: houve ordens antes do corte e o futuro bagunçado mudou o que veio depois
    assert checked_orders > 0
    assert changed_outcomes > 0


@needs_data
def test_staying_in_usdt_gives_eleven(market):
    params = momentum.Params(name="usdt", min_momentum=1e9)
    rows = momentum.window_rows("sim", params, ("calibracao",))
    assert {row["final"] for row in rows} == {11.0}
    assert all(row["trades"] == 0 and row["dias_13"] is None for row in rows)


@needs_data
def test_buy_and_hold_matches_closed_form(market):
    params = momentum.Params(name="segura a primeira", min_momentum=-1e9, keep_rank=99, rebalance_hours=24 * 1000)
    signals = momentum.compute_signals(market, params)
    start_ms = momentum.date_to_ms("2025-02-03")
    end_ms = start_ms + 25 * momentum.DAY_MS
    result = momentum.run_window(market, signals, params, start_ms, end_ms, keep_log=True)
    start_index = int(numpy.searchsorted(market.hour_open_time, start_ms))
    end_index = int(numpy.searchsorted(market.hour_open_time, end_ms))
    scores = signals.score[:, start_index - 1]
    coin_index = int(numpy.nanargmax(scores))
    open_price = market.open_raw[coin_index, start_index]
    close_price = market.close_raw[coin_index, end_index - 1]
    budget = 11.0 * momentum.ENTRY_FRACTION
    quantity = budget / (open_price * (1 + momentum.SLIPPAGE_RATE)) * (1 - momentum.FEE_RATE)
    expected = 11.0 - budget + quantity * close_price * momentum.COST_OUT
    assert result.buy_count == 1
    assert math.isclose(result.final_usdt, expected, rel_tol=1e-12)


def synthetic_market(prices_close: numpy.ndarray, lows: numpy.ndarray, highs: numpy.ndarray):
    hour_count = len(prices_close)
    start_ms = momentum.date_to_ms("2025-01-01")
    hour_open_time = start_ms + numpy.arange(hour_count, dtype=numpy.int64) * momentum.HOUR_MS
    opens = numpy.concatenate([[prices_close[0]], prices_close[:-1]])
    day_count = hour_count // 24
    daily_open_time = start_ms + numpy.arange(day_count, dtype=numpy.int64) * momentum.DAY_MS
    daily_close = prices_close[23::24][:day_count]
    return momentum.Market("teste", ["AAAUSDT"], hour_open_time, opens[None, :], highs[None, :], lows[None, :],
                           prices_close[None, :], [daily_open_time], [daily_close], prices_close.copy(),
                           daily_open_time, daily_close)


def test_stop_wins_over_goal_in_the_same_candle():
    hour_count = 40 * 24
    hours = numpy.arange(hour_count)
    closes = 100.0 * (1 + 0.0005 * hours) * (1 + 0.01 * numpy.where(hours % 2 == 0, 1, -1))
    highs = closes * 1.005
    lows = closes * 0.995
    window_start_index = 20 * 24
    crash_index = window_start_index + 30
    highs[crash_index] = closes[crash_index] * 1.60      # passaria a meta de 13, 14 e 15
    lows[crash_index] = closes[crash_index] * 0.50       # mas antes fura o stop (pior caso O→L→H→C)
    market = synthetic_market(closes, lows, highs)
    params = momentum.Params(name="trailing", lookback_days=3, trail_atr=2.0)
    signals = momentum.compute_signals(market, params)
    start_ms = int(market.hour_open_time[window_start_index])
    result = momentum.run_window(market, signals, params, start_ms, start_ms + 5 * momentum.DAY_MS, keep_log=True)
    assert result.exit_reasons[0] == "trailing"
    assert all(touch is None for touch in result.touches.values())
    sells = [entry for entry in result.log if entry[1] == "venda"]
    assert sells[0][0] == int(market.hour_open_time[crash_index])


def test_goal_touch_sells_at_target_when_no_stop():
    hour_count = 40 * 24
    hours = numpy.arange(hour_count)
    closes = 100.0 * (1 + 0.0005 * hours) * (1 + 0.01 * numpy.where(hours % 2 == 0, 1, -1))
    highs = closes * 1.005
    lows = closes * 0.995
    window_start_index = 20 * 24
    spike_index = window_start_index + 30
    highs[spike_index] = closes[spike_index] * 1.60
    market = synthetic_market(closes, lows, highs)
    params = momentum.Params(name="sem stop", lookback_days=3)
    signals = momentum.compute_signals(market, params)
    start_ms = int(market.hour_open_time[window_start_index])
    result = momentum.run_window(market, signals, params, start_ms, start_ms + 5 * momentum.DAY_MS)
    for goal in momentum.GOALS:
        touch_time, sale = result.touches[goal]
        assert touch_time == int(market.hour_open_time[spike_index])
        assert math.isclose(sale, goal, rel_tol=1e-9)
