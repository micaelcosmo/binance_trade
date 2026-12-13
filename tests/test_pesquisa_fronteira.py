"""T-145 (E11): fronteira toque × risco — sem lookahead e piso/meta respeitados."""
import numpy
import pytest

from simulation.pesquisa import fronteira, tendencia


@pytest.fixture(scope="module")
def hourly_and_inputs():
    hourly = tendencia.load_hourly("sim")
    return hourly, fronteira.RuleInputs(hourly)


def calibration_windows(step: int):
    return [window for window in tendencia.build_windows("sim") if window[0] == "calibracao"][::step]


@pytest.mark.parametrize("rule", ["vol14", "mom7", "c_piso", "mom7_reg"])
def test_future_prices_do_not_change_past_touches_or_floor(hourly_and_inputs, rule):
    """Embaralhar preços DEPOIS da hora t não muda toque/piso que aconteceram antes de t."""
    hourly, inputs = hourly_and_inputs
    random_generator = numpy.random.default_rng(11)
    for _segment, start_ms, end_ms in calibration_windows(60):
        first_hour = int((start_ms - hourly.hour_open_time[0]) // tendencia.HOUR_MS)
        cut_hour = first_hour + 250
        perturbed = tendencia.HourlyData(**{key: (value.copy() if isinstance(value, numpy.ndarray) else value)
                                            for key, value in vars(hourly).items()})
        factor = random_generator.uniform(0.5, 1.5, size=perturbed.close[:, cut_hour:].shape)
        for column in ("open", "high", "low", "close"):
            getattr(perturbed, column)[:, cut_hour:] *= factor
        perturbed.btc_close[cut_hour:] *= factor[0]
        original = fronteira.run_floor_window(hourly, inputs, rule, 9.0, start_ms, end_ms)
        changed = fronteira.run_floor_window(perturbed, fronteira.RuleInputs(perturbed), rule, 9.0, start_ms, end_ms)
        for goal in fronteira.GOALS:
            if original["touches"][goal] is not None and original["touches"][goal][0] < cut_hour:
                assert changed["touches"][goal] == original["touches"][goal]


@pytest.mark.parametrize("rule", ["vol14", "mom7", "mom7_reg"])
def test_floor_is_respected_except_gaps(rule):
    rows = fronteira.floor_rows("sim", rule, 9.5, ("calibracao",))
    floored = [row["final"] for row in rows if row["parou"] == "PISO"]
    assert floored, "deveria haver janelas que tocam o piso"
    assert max(floored) <= 9.5 + 1e-9
    assert numpy.mean(numpy.isclose(floored, 9.5)) > 0.8       # quase sempre sai exatamente no piso (gap é raro)
    assert all(row["final"] >= 9.5 - 1e-9 or row["parou"] == "PISO" for row in rows)


def test_basket_without_floor_matches_tendencia_reference():
    rows = fronteira.floor_rows("sim", "cesta", 0.0, ("validacao",))
    reference = tendencia.basket_rows("sim", ("validacao",))
    assert [row["final"] for row in rows] == pytest.approx([row["final"] for row in reference])
    assert [row["dias_13"] for row in rows] == [row["dias_13"] for row in reference]
