"""Calibrador de parafusos da profit_gain (T-075, épico E6).

Usa SÓ parâmetros existentes de ``engine.Params``, sem lógica nova. Mede a estratégia pela régua
do Micael (revisão de 12/11):

- JANELA APROVADA (10 d) = lucro ≥ 4% (régua de 12/11). Janela sem trade = reprovada. O acerto
  de compra/venda (``aprovador.decisions_verdict``) continua sendo medido, mas só como diagnóstico.
- ESTRATÉGIA BOA = ≥ 70% das janelas de VALIDAÇÃO aprovadas.

Método:

- Cada combinação roda ``engine.run`` UMA vez no período inteiro. O run global usa um saldo
  grande, porque ``equity_factor`` é invariante à escala.
- Os trades são fatiados em janelas deslizantes de 10 d com passo de 3 d. Um trade pertence à
  janela em que ENTROU.
- Retorno da janela = produto dos ``equity_factor``, partindo de 11 USDT, com o veto de saldo
  < 5,10 USDT aplicado por janela.
- Calibração = janelas que terminam até 2026-04-30. Validação = janelas que começam depois
  disso. A validação NUNCA entra na escolha.

Modos:

    python -m simulation.calibrador diagnostico --nome baseline          # trades da calibração × features
    python -m simulation.calibrador bloco --arquivo blocos/h1.json --rodada 5   # testa hipóteses nomeadas
    python -m simulation.calibrador busca --rodada 1 --quantidade 240         # busca aleatória ampla
    python -m simulation.calibrador reavaliar --rodadas 1 2 3                 # reroda o motor nos CSVs antigos
    python -m simulation.calibrador regua --rodadas 1 2 3                     # aplica a régua sem rerodar
    python -m simulation.calibrador fresco --top 10                           # prova: run novo por janela (como o aprovador)

Vencedoras (≥ 70% na validação E ≥ 50% com check="close") são salvas em
``simulation/estrategias/estrategia-NN.json``.
"""
from __future__ import annotations

import argparse
import dataclasses
import datetime
import glob
import json
import math
import multiprocessing
import os
import random
import subprocess
import sys
import time
from dataclasses import asdict, fields

import numpy
import pandas

from simulation import aprovador
from simulation import engine

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
REPORTS_DIR = os.path.join(os.path.dirname(__file__), "reports")
STRATEGIES_DIR = os.path.join(os.path.dirname(__file__), "estrategias")
DAY_MS = 86_400_000
CANDLE_MS = 15 * 60 * 1000
SIMULATION_START = "2024-07-15"
CALIBRATION_END = "2026-04-30"
WINDOW_DAYS = 10
WINDOW_STEP_DAYS = 3
INITIAL_BALANCE_USDT = 11.0
GLOBAL_RUN_BALANCE_USDT = 1_000_000.0
WINDOW_TARGET_PCT = 4.0
GOOD_STRATEGY_THRESHOLD_PCT = 70.0
LATENCY_COLLAPSE_LIMIT_PCT = 50.0   # vencedora não pode cair abaixo disto com check="close"
DRAWDOWN_LIMIT_PCT = 15.0
MAX_SAVED_STRATEGIES = 5
RANDOM_SEED = 20261112

BASELINE_PARAMS = aprovador.PRESETS["atual"]
TUNABLE_PARAM_NAMES = [field.name for field in fields(engine.Params)
                       if field.name not in ("name", "check", "fee", "slippage")]

# espaço amplo para a busca aleatória: (mínimo, máximo, passo) ou lista de opções
SEARCH_SPACE = {
    "atr_mult": (0.5, 3.0, 0.25),
    "bb_std": (1.4, 2.6, 0.1),
    "vol_min_pct": (0.0, 160.0, 10.0),
    "ema_dist_max": (-4.0, -0.25, 0.25),
    "chg24_max": (0.0, 6.0, 0.5),
    "gate_sma200": ["asset", "both"],
    "trail_act": (0.8, 4.0, 0.1),
    "trail_drop": (0.15, 1.2, 0.05),
    "stop_mult": (1.5, 6.0, 0.5),
    "stop_lo": (1.5, 6.0, 0.5),
    "stop_hi": (3.0, 12.0, 0.5),
    "max_daily_trades": [1, 2, 3, 4, 5, 6, 8],
    "daily_target_pct": [2.0, 3.0, 5.0, 8.0, 999.0],
    "veto_cooldown_bars": [1, 3, 6],
}

# espaço AMPLO (rodada 11): inclui os parafusos estruturais que já existem no engine
WIDE_SEARCH_SPACE = {
    "atr_mult": (0.5, 4.5, 0.5),
    "bb_std": (1.4, 2.6, 0.2),
    "bb_touch": [True, False],
    "vol_min_pct": [0.0, 50.0, 80.0, 120.0],
    "ema_dist_max": (-4.5, -0.5, 0.5),
    "chg24_max": [-4.5, -3.0, -1.5, 0.0, 2.5, 5.0],
    "gate_sma200": ["none", "asset", "btc", "both"],
    "gate_adx4h": [None, 25.0, 30.0, 40.0],
    "exit_mode": ["trail", "fixed"],
    "tp_pct": (3.0, 8.0, 0.5),
    "trail_act": (1.5, 8.0, 0.5),
    "trail_drop": (0.3, 3.0, 0.1),
    "stop_level": [4.0, 7.0, 10.0, 12.0, 15.0, 19.5],
    "max_hold_h": [None, 48.0, 96.0, 168.0, 240.0],
    "max_daily_trades": [1, 2, 3, 6],
    "confirm": ["none", "none", "above_ema9", "break_high"],
    "confirm_bars": [4, 8],
    "entry_type": ["market", "market", "limit"],
    "limit_offset_pct": [0.3, 0.6, 1.5, 3.0],
    "limit_bars": [4, 8, 16],
}


def wide_candidate(generator: random.Random) -> dict:
    """Sorteia no espaço amplo e traduz para campos de engine.Params (stop_level → clamp do stop e disaster)."""
    drawn = random_candidate(generator, WIDE_SEARCH_SPACE)
    stop_level = drawn.pop("stop_level")
    drawn.update(stop_lo=stop_level - 0.5, stop_hi=stop_level, btc_stop_lo=stop_level - 0.5, btc_stop_hi=stop_level,
                 stop_mult=10.0, disaster=max(15.0, stop_level + 0.5))
    if drawn["exit_mode"] == "fixed":
        drawn["trail_act"] = drawn["tp_pct"]     # o aprovador julga a compra contra o mesmo alvo
    if drawn["trail_drop"] >= drawn["trail_act"] - 0.1:
        drawn["trail_drop"] = round(max(0.3, drawn["trail_act"] / 3), 2)
    if drawn["entry_type"] == "market":
        drawn.pop("limit_offset_pct")
        drawn.pop("limit_bars")
    if drawn["confirm"] == "none":
        drawn.pop("confirm_bars")
    drawn["daily_target_pct"] = 999.0
    return drawn


FEATURES_BY_SYMBOL = None   # carregado uma vez por processo


# ---------------------------------------------------------------------------------- utilidades
def date_to_ms(date_text: str) -> int:
    parsed = datetime.datetime.strptime(date_text, "%Y-%m-%d").replace(tzinfo=datetime.timezone.utc)
    return int(parsed.timestamp() * 1000)


def track(*arguments):
    """Heartbeat no devpanel; se o lock estiver ocupado tenta de novo (não pula)."""
    for _attempt in range(4):
        try:
            completed = subprocess.run([sys.executable, os.path.join(ROOT, "devpanel", "track.py"), *arguments],
                                       cwd=ROOT, timeout=40, capture_output=True)
            if completed.returncode == 0:
                return
        except Exception:
            pass
        time.sleep(2)


def load_all_features() -> dict:
    return aprovador.load_features(aprovador.available_symbols())


def simulation_bounds(features_by_symbol: dict) -> tuple:
    first_ms = date_to_ms(SIMULATION_START)
    last_ms = min(int(features.open_time[-1]) for features in features_by_symbol.values()) + CANDLE_MS
    return first_ms, last_ms


def clean_value(value):
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return None
    if isinstance(value, (numpy.floating, numpy.integer)):
        return value.item()
    return value


def params_from_overrides(overrides: dict, name: str, check: str = "intrabar") -> engine.Params:
    cleaned = {}
    for param_name, value in overrides.items():
        if param_name not in TUNABLE_PARAM_NAMES:
            continue
        if isinstance(value, float) and math.isnan(value):
            value = None
        if param_name in ("max_daily_trades", "veto_cooldown_bars", "confirm_bars", "limit_bars") and value is not None:
            value = int(value)
        cleaned[param_name] = value
    return BASELINE_PARAMS.with_(name=name, check=check, **cleaned)


# ---------------------------------------------------------------------------------- janelas
def build_windows(first_ms: int, last_ms: int) -> list:
    calibration_end_ms = date_to_ms(CALIBRATION_END)
    windows = []
    window_start_ms = first_ms
    while window_start_ms + WINDOW_DAYS * DAY_MS <= last_ms:
        window_end_ms = window_start_ms + WINDOW_DAYS * DAY_MS
        if window_end_ms <= calibration_end_ms:
            windows.append(("calibracao", window_start_ms, window_end_ms))
        elif window_start_ms >= calibration_end_ms:
            windows.append(("validacao", window_start_ms, window_end_ms))
        window_start_ms += WINDOW_STEP_DAYS * DAY_MS
    return windows


def window_result(trades_in_window: list, evaluation_by_trade: dict) -> dict:
    allowed_trades, vetoed_count = aprovador.apply_min_balance_veto(trades_in_window, INITIAL_BALANCE_USDT)
    equity_factor_product = float(numpy.prod([trade.equity_factor for trade in allowed_trades])) if allowed_trades else 1.0
    return_pct = (equity_factor_product - 1) * 100
    drawdown_pct = engine.metrics(allowed_trades)["max_dd_pct"] if allowed_trades else 0.0
    verdict = aprovador.decisions_verdict([evaluation_by_trade[id(trade)] for trade in allowed_trades])
    buy_failed = verdict["compra"]["status"] == "REPROVADA"     # só reprova com ≥ 3 decisões
    sell_failed = verdict["venda"]["status"] == "REPROVADA"
    return {
        "return_pct": return_pct, "drawdown_pct": drawdown_pct, "trade_count": len(allowed_trades),
        "vetoed": vetoed_count, "buy_failed": buy_failed, "sell_failed": sell_failed,
        # régua de 12/11 (Micael): aprovada = lucro ≥ 4%. Acerto de compra/venda é só diagnóstico.
        "approved": return_pct >= WINDOW_TARGET_PCT,
    }


def segment_metrics(window_results: list, segment_evaluations: list) -> dict:
    if not window_results:
        return {}
    returns = numpy.array([result["return_pct"] for result in window_results])
    trade_counts = numpy.array([result["trade_count"] for result in window_results])
    returns_with_trades = returns[trade_counts > 0]
    pooled_verdict = aprovador.decisions_verdict(segment_evaluations)
    return {
        "janelas": len(window_results),
        "pct_aprovadas": 100 * numpy.mean([result["approved"] for result in window_results]),
        "pct_lucro4": 100 * numpy.mean(returns >= WINDOW_TARGET_PCT),
        "mediana_ret": float(numpy.median(returns)),
        "mediana_ret_com_trade": float(numpy.median(returns_with_trades)) if len(returns_with_trades) else None,
        "p25_ret": float(numpy.percentile(returns, 25)),
        "pct_negativas": 100 * numpy.mean(returns < 0),
        "pct_sem_trade": 100 * numpy.mean(trade_counts == 0),
        "pct_dd15": 100 * numpy.mean([result["drawdown_pct"] > DRAWDOWN_LIMIT_PCT for result in window_results]),
        "dd_max": float(max(result["drawdown_pct"] for result in window_results)),
        "pior_ret": float(returns.min()),
        "melhor_ret": float(returns.max()),
        "trades_por_janela": float(trade_counts.mean()),
        "pct_compra_reprovada": 100 * numpy.mean([result["buy_failed"] for result in window_results]),
        "pct_venda_reprovada": 100 * numpy.mean([result["sell_failed"] for result in window_results]),
        "acerto_compra": pooled_verdict["compra"]["taxaPct"],
        "acerto_venda": pooled_verdict["venda"]["taxaPct"],
    }


def run_trades(params: engine.Params, features_by_symbol: dict) -> tuple:
    first_ms, last_ms = simulation_bounds(features_by_symbol)
    trades = engine.run(params, features_by_symbol, first_ms, last_ms, initial=GLOBAL_RUN_BALANCE_USDT)
    evaluation_by_trade = {id(trade): aprovador.evaluate_trade_decisions(trade, features_by_symbol[trade.symbol], params)
                           for trade in trades}
    return trades, evaluation_by_trade


def evaluate_fresh_windows(params: engine.Params, features_by_symbol: dict) -> dict:
    """Prova no formato do aprovador: um ``engine.run`` NOVO por janela (estado zerado), saldo de
    11 USDT com o veto de 5,10 USDT, retorno = ``metrics`` dos trades permitidos. Mais lento que o
    run global fatiado, mas sem herdar posição, limite diário nem cooldown da janela anterior."""
    first_ms, last_ms = simulation_bounds(features_by_symbol)
    returns_by_segment = {"calibracao": [], "validacao": []}
    for segment, window_start_ms, window_end_ms in build_windows(first_ms, last_ms):
        window_trades = engine.run(params, features_by_symbol, window_start_ms, window_end_ms,
                                   initial=GLOBAL_RUN_BALANCE_USDT)
        allowed_trades, _vetoed = aprovador.apply_min_balance_veto(window_trades, INITIAL_BALANCE_USDT)
        return_pct = engine.metrics(allowed_trades)["ret_total_pct"] if allowed_trades else 0.0
        returns_by_segment[segment].append(return_pct)
    row = {}
    for segment, returns in returns_by_segment.items():
        values = numpy.array(returns)
        row[f"fresco_{segment}_pct_aprovadas"] = 100 * float(numpy.mean(values >= WINDOW_TARGET_PCT))
        row[f"fresco_{segment}_mediana_ret"] = float(numpy.median(values))
        row[f"fresco_{segment}_pior_ret"] = float(values.min())
        row[f"fresco_{segment}_pct_sem_trade"] = 100 * float(numpy.mean(values == 0))
    return row


def worker_fresh(job: tuple) -> dict:
    combination_name, overrides = job
    params = params_from_overrides(overrides, combination_name)
    return {"nome": combination_name, **evaluate_fresh_windows(params, FEATURES_BY_SYMBOL)}


def mark_trade_at_window_end(trade, features, window_end_ms: int, params: engine.Params, evaluation_by_trade: dict):
    """Trade que entrou na janela mas só fecha depois do fim dela: marca a mercado no fechamento
    da última vela da janela (venda a mercado com taxa + slippage), como o aprovador faz com
    FIM_DADOS. Sem isso, configurações de hold longo ganhariam o resultado futuro do trade."""
    if trade.exit_ts < window_end_ms:
        return trade
    last_candle_index = int(numpy.searchsorted(features.open_time, window_end_ms, side="left")) - 1
    exit_price = float(features.c[last_candle_index]) * (1 - params.slippage)
    net_return = exit_price * (1 - params.fee) * (1 - params.fee) / trade.entry_price - 1
    marked_trade = dataclasses.replace(trade, exit_ts=int(features.open_time[last_candle_index]), exit_price=exit_price,
                                       ret_pct=net_return * 100, equity_factor=1 + aprovador.ENTRY_FRACTION * net_return,
                                       reason="FIM_JANELA")
    evaluation_by_trade[id(marked_trade)] = evaluation_by_trade[id(trade)]
    return marked_trade


def evaluate_params(params: engine.Params, features_by_symbol: dict) -> dict:
    first_ms, last_ms = simulation_bounds(features_by_symbol)
    trades, evaluation_by_trade = run_trades(params, features_by_symbol)
    entry_times = numpy.array([trade.entry_ts for trade in trades], dtype=numpy.int64)
    results_by_segment = {"calibracao": [], "validacao": []}
    evaluations_by_segment = {"calibracao": {}, "validacao": {}}
    for segment, window_start_ms, window_end_ms in build_windows(first_ms, last_ms):
        first_index = int(numpy.searchsorted(entry_times, window_start_ms, side="left"))
        last_index = int(numpy.searchsorted(entry_times, window_end_ms, side="left"))
        trades_in_window = [mark_trade_at_window_end(trade, features_by_symbol[trade.symbol], window_end_ms, params,
                                                     evaluation_by_trade)
                            for trade in trades[first_index:last_index]]
        results_by_segment[segment].append(window_result(trades_in_window, evaluation_by_trade))
        for trade in trades_in_window:
            evaluations_by_segment[segment][id(trade)] = evaluation_by_trade[id(trade)]
    row = {"nome": params.name, "check": params.check, "trades_total": len(trades)}
    for segment in ("calibracao", "validacao"):
        metrics_for_segment = segment_metrics(results_by_segment[segment], list(evaluations_by_segment[segment].values()))
        row.update({f"{segment}_{metric_name}": value for metric_name, value in metrics_for_segment.items()})
    row["veredito"] = "BOA" if (row.get("validacao_pct_aprovadas") or 0) >= GOOD_STRATEGY_THRESHOLD_PCT else "FALHOU"
    row["score"] = selection_score(row)
    return row


def selection_score(row: dict) -> float:
    """Escolha (só calibração): % de janelas aprovadas; desempate pela mediana das janelas com
    trade; penaliza janelas com drawdown > 15%."""
    approved_pct = row.get("calibracao_pct_aprovadas") or 0.0
    median_with_trades = row.get("calibracao_mediana_ret_com_trade")
    median_with_trades = -20.0 if median_with_trades is None else median_with_trades
    return approved_pct + 0.1 * median_with_trades - 0.25 * (row.get("calibracao_pct_dd15") or 0.0)


# ---------------------------------------------------------------------------------- paralelismo
def worker_initializer():
    global FEATURES_BY_SYMBOL
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    FEATURES_BY_SYMBOL = load_all_features()


def worker_evaluate(job: tuple) -> dict:
    combination_name, overrides, check = job
    params = params_from_overrides(overrides, combination_name, check)
    row = evaluate_params(params, FEATURES_BY_SYMBOL)
    row.update({f"param_{name}": value for name, value in overrides.items()})
    return row


def run_jobs(jobs: list, label: str, processes: int, best_validation_so_far: float = None) -> list:
    rows = []
    started_at = time.time()
    last_heartbeat = 0.0
    with multiprocessing.Pool(processes, initializer=worker_initializer) as pool:
        for finished_count, row in enumerate(pool.imap_unordered(worker_evaluate, jobs), start=1):
            rows.append(row)
            if time.time() - last_heartbeat > 120 or finished_count == len(jobs):
                best_validation = max([row_item.get("validacao_pct_aprovadas") or 0 for row_item in rows]
                                      + [best_validation_so_far or 0])
                message = (f"{label} · combinação {finished_count}/{len(jobs)} · "
                           f"melhor validação até agora {best_validation:.1f}%")
                print(message, flush=True)
                track("agent", "ag-sim", "--status", "active", "--task", "T-075", "--step", message)
                last_heartbeat = time.time()
    return rows


# ---------------------------------------------------------------------------------- vencedoras
def saved_strategy_paths() -> list:
    return sorted(glob.glob(os.path.join(STRATEGIES_DIR, "estrategia-*.json")))


def save_winners(rows: list, overrides_by_name: dict, round_number: int, processes: int) -> list:
    """Combinações com ≥ 70% na validação: confere check="close" e salva as que não desabam."""
    os.makedirs(STRATEGIES_DIR, exist_ok=True)
    candidates = [row for row in rows if (row.get("validacao_pct_aprovadas") or 0) >= GOOD_STRATEGY_THRESHOLD_PCT
                  and row.get("check") == "intrabar"]
    if not candidates:
        return []
    latency_rows = run_jobs([(row["nome"] + "@close", overrides_by_name[row["nome"]], "close") for row in candidates],
                            f"rodada {round_number} latência das vencedoras", processes)
    latency_by_name = {row["nome"][:-len("@close")]: row for row in latency_rows}
    saved = []
    for row in candidates:
        latency_row = latency_by_name[row["nome"]]
        if (latency_row.get("validacao_pct_aprovadas") or 0) < LATENCY_COLLAPSE_LIMIT_PCT:
            print(f"vencedora {row['nome']} desaba com check=close "
                  f"({latency_row.get('validacao_pct_aprovadas'):.1f}%) — não salva", flush=True)
            continue
        if len(saved_strategy_paths()) >= MAX_SAVED_STRATEGIES:
            break
        strategy_number = len(saved_strategy_paths()) + 1
        strategy_name = f"estrategia-{strategy_number:02d}"
        params = params_from_overrides(overrides_by_name[row["nome"]], strategy_name)

        def segment_of(source_row, segment):
            prefix = segment + "_"
            return {key[len(prefix):]: clean_value(value) for key, value in source_row.items() if key.startswith(prefix)}

        document = {
            "nome": strategy_name, "combinacao": row["nome"], "params": asdict(params),
            "calibracao": segment_of(row, "calibracao"), "validacao": segment_of(row, "validacao"),
            "latencia_close": {"calibracao": segment_of(latency_row, "calibracao"),
                               "validacao": segment_of(latency_row, "validacao")},
            "rodada": round_number, "criadoEm": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        }
        with open(os.path.join(STRATEGIES_DIR, strategy_name + ".json"), "w", encoding="utf-8") as strategy_file:
            json.dump(document, strategy_file, indent=1, ensure_ascii=False)
        track("event", f"ESTRATÉGIA ≥70% salva: {strategy_name} ({row['nome']}) · validação "
                       f"{row['validacao_pct_aprovadas']:.1f}% · close {latency_row['validacao_pct_aprovadas']:.1f}%",
              "--who", "ag-sim")
        saved.append(strategy_name)
    return saved


def finish_round(rows: list, overrides_by_name: dict, round_number: int, processes: int, csv_name: str):
    frame = pandas.DataFrame(rows).sort_values("score", ascending=False)
    frame.to_csv(os.path.join(REPORTS_DIR, csv_name), index=False, float_format="%.4f")
    saved = save_winners(rows, overrides_by_name, round_number, processes)
    print_summary(frame)
    print("vencedoras salvas nesta rodada:", saved or "nenhuma", flush=True)


def print_summary(frame: pandas.DataFrame, limit: int = 12):
    columns = ["nome", "score", "trades_total",
               "calibracao_pct_aprovadas", "calibracao_pct_lucro4", "calibracao_mediana_ret_com_trade",
               "calibracao_pct_sem_trade", "calibracao_trades_por_janela", "calibracao_acerto_compra",
               "calibracao_acerto_venda", "calibracao_pct_dd15",
               "validacao_pct_aprovadas", "validacao_pct_lucro4", "validacao_mediana_ret_com_trade",
               "validacao_pct_sem_trade", "veredito"]
    available = [column for column in columns if column in frame.columns]
    with pandas.option_context("display.width", 320, "display.max_columns", 40):
        print(frame[available].head(limit).round(1).to_string(index=False), flush=True)


# ---------------------------------------------------------------------------------- busca aleatória
def snap(value: float, minimum: float, maximum: float, step: float) -> float:
    clipped = min(max(value, minimum), maximum)
    return round(minimum + round((clipped - minimum) / step) * step, 4)


def random_candidate(generator: random.Random, search_space: dict) -> dict:
    candidate = {}
    for name, space in search_space.items():
        if isinstance(space, list):
            candidate[name] = generator.choice(space)
        else:
            minimum, maximum, step = space
            candidate[name] = snap(generator.uniform(minimum, maximum), minimum, maximum, step)
    if "trail_drop" in candidate and "trail_act" in candidate and candidate["trail_drop"] >= candidate["trail_act"] - 0.1:
        candidate["trail_drop"] = round(max(0.15, candidate["trail_act"] - 0.3), 2)
    if "stop_hi" in candidate and "stop_lo" in candidate and candidate["stop_hi"] <= candidate["stop_lo"]:
        candidate["stop_hi"] = candidate["stop_lo"] + 1.0
    return candidate


# ---------------------------------------------------------------------------------- diagnóstico
def diagnose(params: engine.Params, features_by_symbol: dict) -> pandas.DataFrame:
    """Uma linha por trade da CALIBRAÇÃO: features do candle do sinal + desfecho."""
    calibration_end_ms = date_to_ms(CALIBRATION_END)
    trades, evaluation_by_trade = run_trades(params, features_by_symbol)
    rows = []
    for trade in trades:
        if trade.entry_ts >= calibration_end_ms:
            continue
        features = features_by_symbol[trade.symbol]
        signal_index = int(numpy.searchsorted(features.open_time, trade.signal_ts))
        entry_index = int(numpy.searchsorted(features.open_time, trade.entry_ts))
        evaluation = evaluation_by_trade[id(trade)]
        target_price = trade.entry_price * (1 + params.trail_act / 100)
        hours_to_target = None
        horizon_end = min(entry_index + 96 * 5, len(features.h))
        for candle_index in range(entry_index, horizon_end):
            if features.h[candle_index] >= target_price:
                hours_to_target = (candle_index - entry_index) / 4
                break
        signal_time = datetime.datetime.fromtimestamp(trade.signal_ts / 1000, datetime.timezone.utc)
        row = {
            "moeda": trade.symbol[:-4], "ret_pct": trade.ret_pct, "motivo": trade.reason, "stop_pct": trade.stop_pct,
            "hold_h": (trade.exit_ts - trade.entry_ts) / 3_600_000, "compra": evaluation["compra"],
            "venda": evaluation.get("venda"), "mae24": evaluation["mae24hPct"], "mfe24": evaluation["mfe24hPct"],
            "alta_depois": evaluation.get("depoisAltaPct"), "horas_ate_alvo": hours_to_target,
            "hora_utc": signal_time.hour, "dia_semana": signal_time.weekday(),
        }
        for column_name in ("chg24", "min24", "atr_pct", "ema21_dist", "vol_pct", "rsi14_1h", "rsi14_4h", "adx_4h",
                            "above_sma200", "btc_above_sma200", "rsi2_15m", "ibs_1h", "macd_up_1h"):
            row[column_name] = float(features.cols[column_name][signal_index])
        row["di_menos_domina_4h"] = float(features.cols["mdi_4h"][signal_index] > features.cols["pdi_4h"][signal_index])
        rows.append(row)
    return pandas.DataFrame(rows)


def diagnosis_report(trades_frame: pandas.DataFrame) -> str:
    lines = []
    winners = trades_frame[trades_frame.ret_pct > 0]
    losers = trades_frame[trades_frame.ret_pct <= 0]
    stop_trades = trades_frame[trades_frame.motivo.str.startswith("STOP")]
    trailing_trades = trades_frame[trades_frame.motivo == "TAKE_PROFIT"]
    lines.append(f"- Trades na calibração: {len(trades_frame)}. Ganhadores {len(winners)} "
                 f"(média {winners.ret_pct.mean():+.2f}%), perdedores {len(losers)} (média {losers.ret_pct.mean():+.2f}%).")
    lines.append(f"- Stops: {len(stop_trades)} trades, soma {stop_trades.ret_pct.sum():+.1f} p.p. contra "
                 f"{trailing_trades.ret_pct.sum():+.1f} p.p. dos trailings (soma total {trades_frame.ret_pct.sum():+.1f}).")
    lines.append(f"- Compra certa {100 * (trades_frame.compra == 'certa').mean():.0f}% · errada "
                 f"{100 * (trades_frame.compra == 'errada').mean():.0f}%. MAE 24 h mediano: certas "
                 f"{trades_frame[trades_frame.compra == 'certa'].mae24.median():+.2f}%, erradas "
                 f"{trades_frame[trades_frame.compra == 'errada'].mae24.median():+.2f}%.")
    lines.append(f"- MFE 24 h mediano dos ganhadores {winners.mfe24.median():+.2f}% · alta depois da venda no trailing "
                 f"(mediana) {trailing_trades.alta_depois.median():+.2f}% · vendas 'cedo' "
                 f"{100 * (trades_frame.venda == 'cedo').mean():.0f}% · stops 'prematuros' "
                 f"{100 * (trades_frame.venda == 'prematura').mean():.0f}%.")
    lines.append(f"- Horas até o alvo (quando bate): mediana {trades_frame.horas_ate_alvo.median():.1f} h, "
                 f"P75 {trades_frame.horas_ate_alvo.quantile(0.75):.1f} h; nunca bateu em 5 d: "
                 f"{100 * trades_frame.horas_ate_alvo.isna().mean():.0f}%.")
    lines.append("")
    lines.append("| Feature no sinal | quartil | n | % compra certa | ret médio | % stop |")
    lines.append("|---|---|---|---|---|---|")
    for column_name in ("chg24", "min24", "atr_pct", "ema21_dist", "vol_pct", "rsi14_1h", "rsi14_4h", "adx_4h",
                        "rsi2_15m", "ibs_1h"):
        valid = trades_frame.dropna(subset=[column_name])
        if len(valid) < 20:
            continue
        quartile_labels = pandas.qcut(valid[column_name], 4, duplicates="drop")
        for quartile, group in valid.groupby(quartile_labels, observed=True):
            lines.append(f"| {column_name} | {quartile} | {len(group)} | {100 * (group.compra == 'certa').mean():.0f}% | "
                         f"{group.ret_pct.mean():+.2f}% | {100 * group.motivo.str.startswith('STOP').mean():.0f}% |")
    for column_name in ("btc_above_sma200", "di_menos_domina_4h", "macd_up_1h", "dia_semana", "moeda"):
        for value, group in trades_frame.groupby(column_name):
            lines.append(f"| {column_name} | {value} | {len(group)} | {100 * (group.compra == 'certa').mean():.0f}% | "
                         f"{group.ret_pct.mean():+.2f}% | {100 * group.motivo.str.startswith('STOP').mean():.0f}% |")
    hour_bucket = (trades_frame.hora_utc // 6) * 6
    for value, group in trades_frame.groupby(hour_bucket):
        lines.append(f"| hora_utc (bloco 6 h) | {int(value)}–{int(value) + 5} | {len(group)} | "
                     f"{100 * (group.compra == 'certa').mean():.0f}% | {group.ret_pct.mean():+.2f}% | "
                     f"{100 * group.motivo.str.startswith('STOP').mean():.0f}% |")
    return "\n".join(lines)


# ---------------------------------------------------------------------------------- CLI
def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    subparsers = parser.add_subparsers(dest="modo", required=True)
    diagnosis_parser = subparsers.add_parser("diagnostico")
    diagnosis_parser.add_argument("--nome", default="baseline")
    diagnosis_parser.add_argument("--params-json", help="overrides em JSON (padrão: preset atual)")
    block_parser = subparsers.add_parser("bloco")
    block_parser.add_argument("--arquivo", required=True, help="JSON {nome: {overrides}}")
    block_parser.add_argument("--rodada", type=int, required=True)
    search_parser = subparsers.add_parser("busca")
    search_parser.add_argument("--rodada", type=int, required=True)
    search_parser.add_argument("--quantidade", type=int, default=240)
    search_parser.add_argument("--espaco", choices=["padrao", "amplo"], default="padrao")
    fresh_parser = subparsers.add_parser("fresco")
    fresh_parser.add_argument("--top", type=int, default=10)
    fresh_parser.add_argument("--processos", type=int, default=3)
    rule_parser = subparsers.add_parser("regua")
    rule_parser.add_argument("--rodadas", type=int, nargs="+", required=True)
    rescore_parser = subparsers.add_parser("reavaliar")
    rescore_parser.add_argument("--rodadas", type=int, nargs="+", required=True)
    for sub_parser in (block_parser, search_parser, rescore_parser):
        sub_parser.add_argument("--processos", type=int, default=4)
    arguments = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    os.makedirs(REPORTS_DIR, exist_ok=True)

    if arguments.modo == "diagnostico":
        overrides = json.loads(arguments.params_json) if arguments.params_json else {}
        params = params_from_overrides(overrides, arguments.nome)
        trades_frame = diagnose(params, load_all_features())
        trades_frame.to_csv(os.path.join(REPORTS_DIR, f"calibracao-diagnostico-{arguments.nome}.csv"),
                            index=False, float_format="%.4f")
        print(diagnosis_report(trades_frame))
        return 0

    if arguments.modo == "bloco":
        with open(arguments.arquivo, encoding="utf-8") as block_file:
            overrides_by_name = json.load(block_file)
        overrides_by_name = {f"R{arguments.rodada}-{name}": overrides for name, overrides in overrides_by_name.items()}
        jobs = [(name, overrides, "intrabar") for name, overrides in overrides_by_name.items()]
        rows = run_jobs(jobs, f"rodada {arguments.rodada}", arguments.processos)
        finish_round(rows, overrides_by_name, arguments.rodada, arguments.processos,
                     f"calibracao-rodada{arguments.rodada}.csv")
        return 0

    if arguments.modo == "busca":
        generator = random.Random(RANDOM_SEED + arguments.rodada)
        overrides_by_name = {f"R{arguments.rodada}-baseline_atual": {}}
        for combination_number in range(1, arguments.quantidade + 1):
            if arguments.espaco == "amplo":
                overrides_by_name[f"R{arguments.rodada}-{combination_number:04d}"] = wide_candidate(generator)
            else:
                overrides_by_name[f"R{arguments.rodada}-{combination_number:03d}"] = random_candidate(generator, SEARCH_SPACE)
        jobs = [(name, overrides, "intrabar") for name, overrides in overrides_by_name.items()]
        rows = run_jobs(jobs, f"rodada {arguments.rodada}", arguments.processos)
        finish_round(rows, overrides_by_name, arguments.rodada, arguments.processos,
                     f"calibracao-rodada{arguments.rodada}.csv")
        return 0

    if arguments.modo == "fresco":
        # top-N pela calibração FATIADA de todas as rodadas → prova com run fresco por janela;
        # a decisão (e o ranking final) usa a calibração FRESCA; a validação fresca só é reportada
        frames = [pandas.read_csv(csv_path) for csv_path in sorted(glob.glob(os.path.join(REPORTS_DIR, "calibracao-rodada*.csv")))]
        all_rows = pandas.concat(frames, ignore_index=True)
        all_rows = all_rows[all_rows["check"] == "intrabar"].sort_values("score", ascending=False)
        parameter_columns = [column for column in all_rows.columns if column.startswith("param_")]
        selected, seen_signatures = [], set()
        for _index, candidate_row in all_rows.iterrows():
            overrides = {column[len("param_"):]: clean_value(candidate_row[column]) for column in parameter_columns
                         if not pandas.isna(candidate_row[column])}
            signature = (round(candidate_row["calibracao_pct_aprovadas"], 2), round(candidate_row["validacao_pct_aprovadas"], 2),
                         int(candidate_row["trades_total"]))
            if signature in seen_signatures:      # duplicata (mesmos trades): pula
                continue
            seen_signatures.add(signature)
            selected.append((candidate_row["nome"], overrides, candidate_row))
            if len(selected) >= arguments.top:
                break
        with multiprocessing.Pool(arguments.processos, initializer=worker_initializer) as pool:
            fresh_rows = pool.map(worker_fresh, [(name, overrides) for name, overrides, _row in selected])
        sliced_by_name = {name: candidate_row for name, _overrides, candidate_row in selected}
        output_rows = []
        for fresh_row in fresh_rows:
            sliced_row = sliced_by_name[fresh_row["nome"]]
            output_rows.append({**fresh_row, "fatiado_calibracao_pct_aprovadas": sliced_row["calibracao_pct_aprovadas"],
                                "fatiado_validacao_pct_aprovadas": sliced_row["validacao_pct_aprovadas"]})
        output_frame = pandas.DataFrame(output_rows).sort_values(
            ["fresco_calibracao_pct_aprovadas", "fresco_calibracao_mediana_ret"], ascending=False)
        output_frame.to_csv(os.path.join(REPORTS_DIR, "calibracao-fresco.csv"), index=False, float_format="%.4f")
        with pandas.option_context("display.width", 300, "display.max_columns", 20):
            print(output_frame.round(1).to_string(index=False))
        return 0

    if arguments.modo == "regua":
        # régua nova sem rerodar o motor: aprovada = lucro ≥ 4% (coluna pct_lucro4 já calculada)
        for round_number in arguments.rodadas:
            csv_path = os.path.join(REPORTS_DIR, f"calibracao-rodada{round_number}.csv")
            frame = pandas.read_csv(csv_path)
            for segment in ("calibracao", "validacao"):
                frame[f"{segment}_pct_aprovadas"] = frame[f"{segment}_pct_lucro4"]
            frame["veredito"] = numpy.where(frame["validacao_pct_aprovadas"] >= GOOD_STRATEGY_THRESHOLD_PCT, "BOA", "FALHOU")
            frame["score"] = [selection_score(row) for row in frame.to_dict("records")]
            frame.sort_values("score", ascending=False).to_csv(csv_path, index=False, float_format="%.4f")
            print(f"rodada {round_number}: reescrita com a régua lucro ≥ 4% "
                  f"(máx. calibração {frame.calibracao_pct_aprovadas.max():.1f}%, "
                  f"máx. validação {frame.validacao_pct_aprovadas.max():.1f}%)", flush=True)
        return 0

    if arguments.modo == "reavaliar":
        for round_number in arguments.rodadas:
            old_frame = pandas.read_csv(os.path.join(REPORTS_DIR, f"calibracao-rodada{round_number}.csv"))
            parameter_columns = [column for column in old_frame.columns if column.startswith("param_")]
            overrides_by_name = {}
            for _index, old_row in old_frame.iterrows():
                overrides_by_name[old_row["nome"]] = {column[len("param_"):]: clean_value(old_row[column])
                                                      for column in parameter_columns if not pandas.isna(old_row[column])}
            jobs = [(name, overrides, "intrabar") for name, overrides in overrides_by_name.items()]
            rows = run_jobs(jobs, f"reavaliação rodada {round_number}", arguments.processos)
            finish_round(rows, overrides_by_name, round_number, arguments.processos,
                         f"calibracao-rodada{round_number}.csv")
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
