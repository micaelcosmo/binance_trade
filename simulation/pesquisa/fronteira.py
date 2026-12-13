"""E11 / T-145 — fronteira toque × risco: "aposta com piso", exposição máxima sem tentar ter vantagem.

Para cada piso L (ao tocar L vende e para a janela) e meta G (trava), mede a chance de tocar G e compara com o
teórico de vantagem zero p = (E − L)/(G − L), E = 11. Regras de exposição (sem previsão pretendida):

* ``cesta``      — segurar a cesta igual-ponderada (teórica; meta e piso checados no close de cada hora);
* ``vol14``      — segurar a moeda de maior volatilidade (desvio dos retornos 1h dos últimos 14 d) no início;
* ``mom7``       — a moeda de maior retorno em 7 d, com rotação diária às 00:00 UTC;
* ``c_piso``     — a candidata C do T-142 (1h, rompimento de 48 h, amplitude ≥ 50% acima da EMA 480 h, escolha por
                   momentum 168 h) com o stop largo trocado pelo piso L: entra uma vez e segura até piso/meta/fim;
* ``vol14_reg``  — ``vol14`` só com o regime da C ligado (checado às 00:00 UTC); desligado = USDT;
* ``mom7_reg``   — ``mom7`` só com o regime da C ligado; desligado = USDT.

Execução como em ``tendencia``: decisão com dados até o close da hora anterior, ordem na abertura (+slippage 0,05%,
taxa 0,1%); piso e meta são preços-limite da equity líquida checados dentro da hora no pior caso O→L→H→C (piso
antes da meta); gap abaixo do piso vende na abertura.

    python -m simulation.pesquisa.fronteira calibrar
    python -m simulation.pesquisa.fronteira congelar
    python -m simulation.pesquisa.fronteira validar
"""
from __future__ import annotations

import argparse
import datetime
import json
import multiprocessing
import os
import time

import numpy
import pandas

from simulation.pesquisa import tendencia
from simulation.pesquisa.tendencia import (DAY_MS, ENTRY_FRACTION, FEE, HOUR_MS, INITIAL_USDT, MIN_FREE_TO_OPEN,
                                           BUY_FACTOR, SELL_FACTOR, TOUCH_THROUGH, build_windows, load_hourly,
                                           ms_to_text)

REPORTS_DIR = tendencia.REPORTS_DIR
FROZEN_PATH = os.path.join(REPORTS_DIR, "e11-fronteira-congeladas.json")
CALIBRATION_CSV = os.path.join(REPORTS_DIR, "e11-fronteira-calibracao.csv")
VALIDATION_CSV = os.path.join(REPORTS_DIR, "e11-fronteira-validacao.csv")
FLOORS = (10.0, 9.5, 9.0, 8.5, 8.0)
GOALS = (13.0, 14.0, 15.0)
RULES = ("cesta", "vol14", "mom7", "c_piso", "vol14_reg", "mom7_reg")
VOLATILITY_HOURS = 14 * 24
MOMENTUM_HOURS = 7 * 24
CANDIDATE_C = tendencia.TrendParams(name="C", tf_hours=1, donchian_bars=48, atr_bars=56, pick_bars=168,
                                    regime="breadth", regime_ema_bars=480, breadth_min_frac=0.5)
SELECTION_TIE_PP = 2.0


# ================================================================================ indicadores
class RuleInputs:
    """Séries por hora; o valor na posição ``h`` usa só closes até a hora ``h`` (inclusive). A decisão no início
    da hora ``h`` olha a posição ``h − 1``."""

    def __init__(self, hourly: tendencia.HourlyData):
        closes = hourly.close
        with numpy.errstate(all="ignore"):
            log_returns = numpy.diff(numpy.log(closes), axis=1, prepend=numpy.nan)
        self.volatility = pandas.DataFrame(log_returns.T).rolling(VOLATILITY_HOURS, min_periods=VOLATILITY_HOURS - 24) \
            .std().to_numpy().T
        shifted = numpy.full_like(closes, numpy.nan)
        shifted[:, MOMENTUM_HOURS:] = closes[:, :-MOMENTUM_HOURS]
        with numpy.errstate(all="ignore"):
            self.momentum = closes / shifted - 1
        self.signals_c = tendencia.compute_signals(hourly, CANDIDATE_C)   # tf 1h: vela b decide na hora b + 1

    def regime_ok(self, hour: int) -> bool:
        return hour >= 1 and bool(self.signals_c.regime_ok[hour - 1])

    def best(self, values: numpy.ndarray, hour: int, tradable: numpy.ndarray):
        column = numpy.where(tradable & numpy.isfinite(values[:, hour - 1]), values[:, hour - 1], -numpy.inf)
        best_index = int(numpy.argmax(column))
        return best_index if numpy.isfinite(column[best_index]) else None


# ==================================================================================== janela
def run_floor_window(hourly, inputs: RuleInputs, rule: str, floor: float, start_ms: int, end_ms: int,
                     goals: tuple = GOALS) -> dict:
    first_hour = int((start_ms - hourly.hour_open_time[0]) // HOUR_MS)
    end_hour = int((end_ms - hourly.hour_open_time[0]) // HOUR_MS)
    if rule == "cesta":
        return run_basket_window(hourly, floor, first_hour, end_hour, goals)
    open_prices, high_prices, low_prices, close_prices = hourly.open, hourly.high, hourly.low, hourly.close
    usdt, held_coin, quantity, last_price = INITIAL_USDT, None, 0.0, numpy.nan
    touches = {goal: None for goal in goals}
    stopped_reason, trade_count, hours_flat, entered_once = None, 0, 0, False
    minimum_equity = INITIAL_USDT

    def sell(price):
        nonlocal usdt, held_coin, quantity
        usdt += quantity * price * SELL_FACTOR
        held_coin, quantity = None, 0.0

    for hour in range(first_hour, end_hour):
        hour_open = open_prices[:, hour]
        tradable = numpy.isfinite(hour_open)
        is_midnight = int(hourly.hour_open_time[hour]) % DAY_MS == 0
        desired = held_coin
        if rule == "vol14":
            if hour == first_hour:
                desired = inputs.best(inputs.volatility, hour, tradable)
        elif rule == "mom7":
            if hour == first_hour or is_midnight:
                desired = inputs.best(inputs.momentum, hour, tradable)
        elif rule in ("vol14_reg", "mom7_reg"):
            if hour == first_hour or is_midnight:
                if not inputs.regime_ok(hour):
                    desired = None
                elif rule == "mom7_reg":
                    desired = inputs.best(inputs.momentum, hour, tradable)
                elif held_coin is None:
                    desired = inputs.best(inputs.volatility, hour, tradable)
        elif rule == "c_piso":
            if held_coin is None and not entered_once and hour >= 1:
                bar_index = hour - 1
                candidates = numpy.flatnonzero(inputs.signals_c.entry[:, bar_index] & tradable)
                if len(candidates):
                    desired = int(candidates[numpy.argmax(inputs.signals_c.score[candidates, bar_index])])
        else:
            raise ValueError(rule)
        if desired != held_coin:
            if held_coin is not None:
                sell(hour_open[held_coin] if tradable[held_coin] else last_price)
                if usdt <= floor:
                    stopped_reason = "PISO"
                    break
            if desired is not None and usdt >= MIN_FREE_TO_OPEN:
                price = hour_open[desired] * BUY_FACTOR
                spend = usdt * ENTRY_FRACTION
                quantity = spend * (1 - FEE) / price
                usdt -= spend
                held_coin, last_price, entered_once = desired, hour_open[desired], True
                trade_count += 1
        if held_coin is None:
            hours_flat += 1
            continue
        low_value, high_value = low_prices[held_coin, hour], high_prices[held_coin, hour]
        if not numpy.isfinite(low_value):
            continue
        floor_price = (floor - usdt) / (quantity * SELL_FACTOR)
        if hour_open[held_coin] <= floor_price:
            sell(hour_open[held_coin])
            stopped_reason = "PISO"
            break
        if low_value <= floor_price:
            sell(floor_price)
            stopped_reason = "PISO"
            break
        for goal in goals:
            if touches[goal] is None:
                goal_price = (goal - usdt) / (quantity * SELL_FACTOR)
                if high_value >= goal_price * (1 + TOUCH_THROUGH):
                    touches[goal] = (hour, usdt + quantity * max(hour_open[held_coin], goal_price) * SELL_FACTOR)
        last_price = close_prices[held_coin, hour]
        minimum_equity = min(minimum_equity, usdt + quantity * last_price * SELL_FACTOR)
    if held_coin is not None:
        final_price = close_prices[held_coin, end_hour - 1]
        sell(final_price if numpy.isfinite(final_price) else last_price)
    minimum_equity = min(minimum_equity, usdt)
    return {"final_usdt": usdt, "touches": touches, "trade_count": trade_count, "parou": stopped_reason,
            "min_equity": minimum_equity, "first_hour": first_hour,
            "pct_usdt": 100 * hours_flat / max(end_hour - first_hour, 1)}


BASKET_CLOSES = {}


def run_basket_window(hourly, floor: float, first_hour: int, end_hour: int, goals: tuple) -> dict:
    """Cesta teórica como no E10: compra no close da hora anterior ao início; meta e piso no close de cada hora
    (vende ao close que cruzou — pode ficar abaixo do piso, como um gap)."""
    if hourly.universe_name not in BASKET_CLOSES:
        BASKET_CLOSES[hourly.universe_name] = pandas.DataFrame(hourly.close.T).ffill().to_numpy().T
    closes = BASKET_CLOSES[hourly.universe_name]
    base = closes[:, first_hour - 1]
    valid = numpy.isfinite(base)
    path = numpy.nanmean(closes[valid, first_hour:end_hour] / base[valid, None], axis=0)
    equity = INITIAL_USDT / ((1 + tendencia.SLIPPAGE) * (1 + FEE)) * path * SELL_FACTOR
    floor_hits = numpy.flatnonzero(equity <= floor)
    stop_index = int(floor_hits[0]) if len(floor_hits) else len(equity) - 1
    touches = {}
    for goal in goals:
        hits = numpy.flatnonzero(equity[:stop_index + 1] >= goal)
        touches[goal] = None if not len(hits) else (first_hour + int(hits[0]), float(equity[hits[0]]))
    return {"final_usdt": float(equity[stop_index]), "touches": touches, "trade_count": 1,
            "parou": "PISO" if len(floor_hits) else None, "min_equity": float(equity[:stop_index + 1].min()),
            "first_hour": first_hour, "pct_usdt": 0.0}


# ==================================================================================== janelas
INPUTS = {}


def floor_rows(universe_name: str, rule: str, floor: float, segments) -> list:
    hourly = load_hourly(universe_name)
    if universe_name not in INPUTS:
        INPUTS[universe_name] = RuleInputs(hourly)
    inputs = INPUTS[universe_name]
    rows = []
    for segment, start_ms, end_ms in build_windows(universe_name):
        if segment not in segments:
            continue
        result = run_floor_window(hourly, inputs, rule, floor, start_ms, end_ms)
        row = {"universo": universe_name, "segmento": segment, "inicio": ms_to_text(start_ms),
               "final": result["final_usdt"], "trades": result["trade_count"], "min_equity": result["min_equity"],
               "parou": result["parou"], "pct_usdt": result["pct_usdt"]}
        for goal, touch in result["touches"].items():
            row[f"dias_{goal:g}"] = None if touch is None else (touch[0] - result["first_hour"] + 1) / 24
            row[f"venda_{goal:g}"] = None if touch is None else touch[1]
        rows.append(row)
    return rows


def goal_metrics(rows: list, rule: str, floor: float, goal: float) -> dict:
    frame = pandas.DataFrame(rows)
    key = f"{goal:g}"
    finals = frame["final"].to_numpy(dtype=float)
    success = frame[f"dias_{key}"].notna().to_numpy()
    locked = numpy.where(success, frame[f"venda_{key}"].fillna(0).to_numpy(dtype=float), finals)
    failed = locked[~success]
    touch_error, expected_error = tendencia.independent_error(rows, goal)
    failed_mean = float(failed.mean()) if len(failed) else float("nan")
    return {"regra": rule, "piso": floor, "meta": goal, "janelas": len(frame),
            "toque_pct": round(100 * float(success.mean()), 2), "ep_toque": round(touch_error, 2),
            "esperado": round(float(locked.mean()), 4), "ep_esperado": round(expected_error, 4),
            "vantagem_vs_11": round(float(locked.mean()) - INITIAL_USDT, 4),
            "pct_final_abaixo11": round(100 * float(numpy.mean(locked < 11)), 2),
            "pct_final_no_piso": round(100 * float(numpy.mean(locked <= floor + 0.1)), 2),
            "pior": round(float(locked.min()), 3), "falhas_media": round(failed_mean, 3),
            "p_teorico_piso": round(100 * (INITIAL_USDT - floor) / (goal - floor), 2),
            "p_teorico_falhas": round(100 * (INITIAL_USDT - failed_mean) / (goal - failed_mean), 2),
            "dias_mediana": float(frame[f"dias_{key}"].dropna().median()) if success.any() else None,
            "trades_por_janela": round(float(frame["trades"].mean()), 2),
            "pct_tempo_usdt": round(float(frame["pct_usdt"].mean()), 1)}


def job(arguments: tuple) -> tuple:
    universe_name, rule, floor, segments = arguments
    return arguments, floor_rows(universe_name, rule, floor, segments)


def run_jobs(jobs: list, processes: int) -> list:
    with multiprocessing.Pool(processes) as pool:
        return pool.map(job, jobs, chunksize=1)


# ======================================================================================= modos
def mode_calibrate(arguments):
    started = time.time()
    jobs = [("sim", rule, floor, ("calibracao",)) for rule in RULES for floor in FLOORS]
    lines = []
    for (universe_name, rule, floor, _segments), rows in run_jobs(jobs, arguments.processos):
        for goal in GOALS:
            lines.append(goal_metrics(rows, rule, floor, goal))
    frame = pandas.DataFrame(lines)
    frame.to_csv(CALIBRATION_CSV, index=False)
    with pandas.option_context("display.width", 250, "display.max_rows", 200):
        print(frame[["regra", "piso", "meta", "toque_pct", "ep_toque", "esperado", "pct_final_abaixo11",
                     "pct_final_no_piso", "pior", "p_teorico_piso", "p_teorico_falhas"]].to_string(index=False))
    print(f"{len(jobs)} rodadas em {time.time() - started:.0f}s; CSV {CALIBRATION_CSV}")


def choose_rules(calibration: pandas.DataFrame) -> dict:
    """Regra declarada: por (L, G), maior toque na calibração; empate (≤ 2 p.p. do melhor) → maior esperado."""
    chosen = {}
    for (floor, goal), group in calibration.groupby(["piso", "meta"]):
        best_touch = group["toque_pct"].max()
        tied = group[group["toque_pct"] >= best_touch - SELECTION_TIE_PP]
        winner = tied.sort_values("esperado", ascending=False).iloc[0]
        chosen[f"{floor:g}|{goal:g}"] = {"piso": float(floor), "meta": float(goal), "regra": winner["regra"],
                                          "calib_toque_pct": float(winner["toque_pct"]),
                                          "calib_esperado": float(winner["esperado"])}
    return chosen


def mode_freeze(arguments):
    if os.path.exists(FROZEN_PATH) and not arguments.force:
        raise SystemExit("já congelado: " + FROZEN_PATH)
    calibration = pandas.read_csv(CALIBRATION_CSV)
    frozen = {"congelado_em": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
              "regra_de_escolha": "por (piso L, meta G): maior toque na calibração (sim, janelas até 2026-04-30); "
                                  f"empate dentro de {SELECTION_TIE_PP:g} p.p. → maior esperado com trava",
              "regras_testadas": list(RULES), "pisos": list(FLOORS), "metas": list(GOALS),
              "combinacoes_testadas": int(len(calibration)), "escolhas": choose_rules(calibration)}
    with open(FROZEN_PATH, "w", encoding="utf-8") as handle:
        json.dump(frozen, handle, ensure_ascii=False, indent=2)
    print(json.dumps(frozen, ensure_ascii=False, indent=2))


def mode_validate(arguments):
    with open(FROZEN_PATH, encoding="utf-8") as handle:
        frozen = json.load(handle)
    pairs = sorted({(choice["regra"], choice["piso"]) for choice in frozen["escolhas"].values()})
    everything = ("calibracao", "ponte", "validacao")
    jobs = []
    for rule, floor in pairs:
        jobs += [("sim", rule, floor, ("validacao",)), ("sim2", rule, floor, everything),
                 ("sim3", rule, floor, everything)]
    results = run_jobs(jobs, arguments.processos)
    rows_by_pair = {}
    for (universe_name, rule, floor, _segments), rows in results:
        rows_by_pair.setdefault((rule, floor), []).extend(rows)
    lines = []
    for choice in frozen["escolhas"].values():
        rows = rows_by_pair[(choice["regra"], choice["piso"])]
        recent = [row for row in rows if row["segmento"] == "validacao"]
        for cut_name, cut_rows in (("V1+V2", rows), ("V1+V2 recorte >=2026-05", recent)):
            line = {"recorte": cut_name, **goal_metrics(cut_rows, choice["regra"], choice["piso"], choice["meta"]),
                    "calib_toque_pct": choice["calib_toque_pct"], "calib_esperado": choice["calib_esperado"]}
            line["acima_teorico_piso"] = line["toque_pct"] > line["p_teorico_piso"]
            line["toque_menos_teorico_em_ep"] = round((line["toque_pct"] - line["p_teorico_piso"]) / line["ep_toque"], 2) \
                if line["ep_toque"] > 0 else None
            line["vantagem_em_ep"] = round(line["vantagem_vs_11"] / line["ep_esperado"], 2) \
                if line["ep_esperado"] > 0 else None
            lines.append(line)
    frame = pandas.DataFrame(lines)
    frame.to_csv(VALIDATION_CSV, index=False)
    with pandas.option_context("display.width", 300, "display.max_rows", 200, "display.max_columns", 40):
        print(frame[["recorte", "piso", "meta", "regra", "janelas", "toque_pct", "ep_toque", "p_teorico_piso",
                     "p_teorico_falhas", "esperado", "ep_esperado", "vantagem_em_ep", "pct_final_abaixo11",
                     "pct_final_no_piso", "pior", "falhas_media", "calib_toque_pct"]].to_string(index=False))
    print("CSV:", VALIDATION_CSV)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    subparsers = parser.add_subparsers(dest="modo", required=True)
    calibrate = subparsers.add_parser("calibrar")
    calibrate.add_argument("--processos", type=int, default=2)
    freeze = subparsers.add_parser("congelar")
    freeze.add_argument("--force", action="store_true")
    validate = subparsers.add_parser("validar")
    validate.add_argument("--processos", type=int, default=2)
    arguments = parser.parse_args()
    {"calibrar": mode_calibrate, "congelar": mode_freeze, "validar": mode_validate}[arguments.modo](arguments)


if __name__ == "__main__":
    main()
