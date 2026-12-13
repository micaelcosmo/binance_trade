"""T-142 (E11): simulador de tendência/rompimento — sem lookahead, sanidade e mecânica de execução."""
import numpy
import pytest

from simulation.pesquisa import tendencia
from simulation.pesquisa.tendencia import V, compute_signals, load_hourly, run_window

CANDIDATE_LIKE = [
    V("teste donchian 4h", donchian_bars=60, volume_mult=1.5, coin_ema_bars=120, rs_bars=42, regime="btc_ema",
      regime_ema_bars=120, exit_low_bars=30, min_atr_pct=1.0),
    V("teste squeeze 1h amplitude", tf_hours=1, entry="squeeze", donchian_bars=120, regime="breadth",
      breadth_min_frac=0.5, regime_exit=True, pick="breakout"),
    V("teste 2 slots", donchian_bars=30, slots=2, loss_lock=9.5, tighten_equity=12.5),
]


@pytest.fixture(scope="module")
def hourly():
    return load_hourly("sim")


def decision_bar_limit(cut_hour: int, tf_hours: int) -> int:
    """Velas cuja decisão (início da hora (b+1)·tf) acontece até ``cut_hour``: b < cut_hour // tf."""
    return cut_hour // tf_hours


@pytest.mark.parametrize("params", CANDIDATE_LIKE, ids=lambda params: params.name)
def test_signals_do_not_change_when_future_is_removed(hourly, params):
    full = compute_signals(hourly, params)
    total_hours = hourly.close.shape[1]
    for cut_hour in (total_hours // 3 + 7, total_hours // 2 + 1, total_hours - 500):
        truncated = compute_signals(hourly.truncated(cut_hour), params)
        bar_limit = decision_bar_limit(cut_hour, params.tf_hours)
        assert numpy.array_equal(full.entry[:, :bar_limit], truncated.entry[:, :bar_limit])
        assert numpy.array_equal(full.exit_signal[:, :bar_limit], truncated.exit_signal[:, :bar_limit])
        assert numpy.array_equal(full.regime_ok[:bar_limit], truncated.regime_ok[:bar_limit])
        numpy.testing.assert_allclose(full.atr[:, :bar_limit], truncated.atr[:, :bar_limit], equal_nan=True)
        numpy.testing.assert_allclose(full.score[:, :bar_limit], truncated.score[:, :bar_limit], equal_nan=True)


@pytest.mark.parametrize("params", CANDIDATE_LIKE, ids=lambda params: params.name)
def test_window_ignores_data_after_cut(hourly, params):
    """Embaralhar os preços DEPOIS da hora t não muda nenhum trade que terminou antes de t nem toques antes de t."""
    windows = [window for window in tendencia.build_windows("sim") if window[0] == "calibracao"][::40]
    full_signals = compute_signals(hourly, params)
    random_generator = numpy.random.default_rng(7)
    for _segment, start_ms, end_ms in windows:
        first_hour = int((start_ms - hourly.hour_open_time[0]) // tendencia.HOUR_MS)
        cut_hour = first_hour + 300
        perturbed = tendencia.HourlyData(**{key: (value.copy() if isinstance(value, numpy.ndarray) else value)
                                            for key, value in vars(hourly).items()})
        factor = random_generator.uniform(0.5, 1.5, size=perturbed.close[:, cut_hour:].shape)
        for column in ("open", "high", "low", "close"):
            getattr(perturbed, column)[:, cut_hour:] *= factor
        perturbed.volume[:, cut_hour:] *= factor[::-1]
        perturbed.btc_close[cut_hour:] *= factor[0]
        perturbed_signals = compute_signals(perturbed, params)
        original = run_window(hourly, full_signals, params, start_ms, end_ms, keep_trades=True)
        changed = run_window(perturbed, perturbed_signals, params, start_ms, end_ms, keep_trades=True)
        original_before = [trade for trade in original["trades"] if trade["saida_h"] < cut_hour]
        changed_before = [trade for trade in changed["trades"] if trade["saida_h"] < cut_hour]
        assert original_before == changed_before
        for goal in tendencia.GOALS:
            original_touch, changed_touch = original["touches"][goal], changed["touches"][goal]
            if original_touch is not None and original_touch[0] < cut_hour:
                assert changed_touch == original_touch


def test_usdt_stays_11(hourly):
    rows = tendencia.window_rows("sim", V("USDT", entry="none"), ("validacao",))
    assert all(row["final"] == 11.0 and row["dias_13"] is None for row in rows)


def test_basket_matches_e10_reference():
    summary = tendencia.summarize(tendencia.basket_rows("sim", ("validacao",)))
    assert summary["janelas"] == 171
    assert abs(summary["toca13"] - 21.6) < 0.1      # objetivo-25d-001.md, REF segurar a cesta, orig, validação


def test_hold_coin_equals_direct_calculation(hourly):
    params = V("hold BTC", entry="hold", hold_coin="BTC")
    signals = compute_signals(hourly, params)
    coin_index = hourly.symbols.index("BTCUSDT")
    for _segment, start_ms, end_ms in tendencia.build_windows("sim")[::60]:
        first = int((start_ms - hourly.hour_open_time[0]) // tendencia.HOUR_MS)
        last = int((end_ms - hourly.hour_open_time[0]) // tendencia.HOUR_MS) - 1
        expected = 11 * (1 - tendencia.ENTRY_FRACTION) + 11 * tendencia.ENTRY_FRACTION * (1 - tendencia.FEE) / (
            hourly.open[coin_index, first] * tendencia.BUY_FACTOR) * hourly.close[coin_index, last] * tendencia.SELL_FACTOR
        assert run_window(hourly, signals, params, start_ms, end_ms)["final_usdt"] == pytest.approx(expected, abs=1e-9)


def test_stop_fills_worst_case_and_beats_goal_in_same_hour():
    """Hora com mínima abaixo do stop E máxima acima da meta: O→L→H→C → sai no stop, meta não conta."""
    hour_count = 24 * 40
    open_time = numpy.arange(hour_count, dtype=numpy.int64) * tendencia.HOUR_MS
    price = numpy.full((1, hour_count), 100.0)
    high, low = price * 1.001, price * 0.999
    volume = numpy.full((1, hour_count), 10.0)
    # rompimento no fechamento da vela 4h que termina na hora 24*30 → compra na abertura da hora 24*30
    breakout_hour = 24 * 30 - 1
    price[0, breakout_hour] = 110.0
    high[0, breakout_hour] = 110.2
    price[0, breakout_hour + 1:] = 110.0
    high[0, breakout_hour + 1:] = 110.1
    low[0, breakout_hour + 1:] = 109.9
    crash_hour = breakout_hour + 5
    low[0, crash_hour] = 80.0
    high[0, crash_hour] = 200.0
    synthetic = tendencia.HourlyData("teste", ["XUSDT"], open_time, price.copy(), high, low, price.copy(), volume,
                                     price[0].copy(), int(open_time[-1] + tendencia.HOUR_MS))
    synthetic.open[0, breakout_hour + 1:] = 110.0
    params = V("sintético", donchian_bars=12, atr_bars=3)
    signals = compute_signals(synthetic, params)
    result = run_window(synthetic, signals, params, 24 * 25 * tendencia.HOUR_MS, 24 * 39 * tendencia.HOUR_MS,
                        keep_trades=True)
    assert result["trades"][0]["entrada_h"] == breakout_hour + 1
    assert result["trades"][0]["motivo"] == "STOP"
    assert result["trades"][0]["saida_h"] == crash_hour
    assert result["touches"][13.0] is None
    assert result["final_usdt"] < 11.0
