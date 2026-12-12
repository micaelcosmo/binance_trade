"""Objetivo 25 d (T-138): transformar 11 USDT em 13 / 14 / 15+ em no máximo 25 dias, SEM mudar o núcleo.

Reaproveita o runner do ``modo_queda`` (reproduz o ``engine.run`` trade a trade: Porteiro, oráculo mock que aprova
tudo, saídas ATR/trailing, limites diários, entrada a mercado de 99% do saldo, gate SMA200 diário, detector D1) e
acrescenta só o que fica "de fora" do bot:

* **trava de meta**: ao a equity (valor de liquidação: USDT + posição × preço × (1 − slippage) × (1 − taxa)) tocar
  M, vende e fica em USDT até o fim da janela. Toque = a máxima de uma vela de 15m passa o preço que leva a equity
  a M com folga de 0,05% (como o fill conservador da limit); vende em max(abertura, preço-alvo). Na vela em que a
  saída do bot acontece, o alvo NÃO conta se a saída foi stop (stop ganha empate) — só conta se a própria saída já
  realizou ≥ M;
* **trava de perda** (opcional): se a equity cair abaixo de X, vende (em min(abertura, preço) — perda ganha
  empate da meta) e para;
* **lista de moedas** (subconjunto): as outras moedas continuam no cálculo da amplitude do D1 (como
  ``fall_veto_breadth_coins`` no bot), só deixam de ser compradas.

Métrica (régua do T-138): uma janela por dia, 25 d, começa com 11 USDT. Sucesso em M = a equity toca M em até 25 d.
(a) sem trava: o bot segue até o dia 25 (saldo marcado a mercado no close da última vela); (b) com trava de meta:
ao tocar M vende e para. Antes do primeiro toque as duas trajetórias são idênticas, por isso uma rodada só mede
as duas: (b) = valor da venda no toque, ou o saldo do dia 25 se nunca tocou.

    python -m simulation.objetivo_25d conferir                      # runner sem travas == modo_queda.run_window
    python -m simulation.objetivo_25d diagnostico                   # o que limita +18% (calibração, orig)
    python -m simulation.objetivo_25d calibrar --rodada 1           # variantes da rodada, só calibração, orig
    python -m simulation.objetivo_25d congelar --nomes A B --melhor A --justificativa "..."
    python -m simulation.objetivo_25d validar                       # congeladas + referências, 3 universos
    python -m simulation.objetivo_25d ciclos                        # ciclos de 25 d com trava (≈ 1 ano)
"""
from __future__ import annotations

import argparse
import datetime
import json
import multiprocessing
import os
import pickle
import time
from dataclasses import asdict, replace
from typing import Optional

import numpy
import pandas

from simulation import engine
from simulation import modo_queda
from simulation.mock_exchange import InsufficientBalance, MockExchange
from simulation.modo_queda import (BAR_MS, DAY_MS, ENTRY_FRACTION, HOUR_MS, PROFIT_GAIN_ATUAL, UNIVERSE_LABELS,
                                   UNIVERSES, QuedaParams, data_end_ms, date_to_ms, load_universe, ms_to_text, track)

REPORTS_DIR = modo_queda.REPORTS_DIR
CACHE_DIR = os.path.join("D:" + os.sep, "binance_trade_work", "tmp", "objetivo25")
FROZEN_PATH = os.path.join(REPORTS_DIR, "objetivo-25d-congeladas.json")

INITIAL_USDT = 11.0
WINDOW_DAYS = 25
GOALS = (13.0, 14.0, 15.0)
LOSS_LEVELS = (11.0, 9.0)
SIMULATION_START = "2024-07-15"
CALIBRATION_END = "2026-04-30"       # janelas de calibração TERMINAM até aqui
VALIDATION_START = "2026-05-01"      # janelas de validação COMEÇAM a partir daqui
TOUCH_THROUGH = 0.0005               # a máxima precisa passar o preço-alvo em 0,05%
MIN_FREE_TO_OPEN = modo_queda.MIN_FREE_TO_OPEN_USDT
D1 = {"name": "D1 amplitude336h>=70% espera 24h", "breadth_ema_h": 336, "breadth_min_frac": 0.7, "hold_h": 24,
      "block_entries": True, "early_exit": True}


# ============================================================================== variantes
def variant(name: str, params: Optional[dict] = None, queda: Optional[dict] = None, coins: Optional[list] = None,
            loss_lock: Optional[float] = None, note: str = "") -> dict:
    """``params`` = mudanças em engine.Params sobre a profit_gain atual; ``queda`` = campos de QuedaParams;
    ``coins`` = moedas compráveis (None = todas do universo); ``loss_lock`` = trava de perda em USDT (de 11)."""
    return {"name": name, "params": params or {}, "queda": queda, "coins": coins, "loss_lock": loss_lock,
            "note": note}


REFERENCE_DEFAULT = variant("REF profit_gain padrão", note="parâmetros padrão do bot (gate SMA200 do ativo), sem D1")

VARIANTES_RODADA = {
    # Rodada 1: uma alavanca por vez, guiada pelo diagnóstico (tamanho do ganho, nº de trades, stop, veto, moedas)
    1: [
        REFERENCE_DEFAULT,
        variant("D1", queda=D1, note="profit_gain padrão + veto de queda D1 (o do papel)"),
        variant("trail 3/0.8", {"trail_act": 3.0, "trail_drop": 0.8}, note="ganho maior por trade"),
        variant("trail 5/1.5", {"trail_act": 5.0, "trail_drop": 1.5}, note="ganho bem maior por trade"),
        variant("trail 8/2.5", {"trail_act": 8.0, "trail_drop": 2.5}, note="deixa correr"),
        variant("trail 5/1.5 D1", {"trail_act": 5.0, "trail_drop": 1.5}, D1),
        variant("trail 3/0.8 D1", {"trail_act": 3.0, "trail_drop": 0.8}, D1),
        variant("stop 10 (alt 7-10)", {"stop_lo": 7.0, "stop_hi": 10.0}, note="stop mais largo"),
        variant("stop 3 fixo", {"stop_lo": 3.0, "stop_hi": 3.0, "btc_stop_lo": 3.0, "btc_stop_hi": 3.0},
                note="stop curto: perdas menores, mais trades"),
        variant("6 trades/dia meta 20", {"max_daily_trades": 6, "daily_target_pct": 20.0}, note="mais trades"),
        variant("sem gate SMA200", {"gate_sma200": "none"}, note="mais trades em queda"),
        variant("altas vol (sem BTC/BNB/ETH)", coins=["ADA", "AVAX", "DOGE", "LINK", "POL", "SOL", "TRUMP", "XRP"],
                note="só moedas voláteis"),
        variant("atr_mult 1.5", {"atr_mult": 1.5}, note="Porteiro mais frouxo: mais trades"),
        variant("atr_mult 3", {"atr_mult": 3.0}, note="Porteiro mais seletivo: fundos mais fundos"),
    ],
    # Rodada 2 (depois da 1): a única alavanca que sobe a taxa de toque é deixar o ganho correr (trailing alto);
    # o D1 é o único que tira o esperado de baixo de 11. Combinações + stop curto/largo + moedas + trava de perda.
    2: [
        variant("trail 8/2.5 D1", {"trail_act": 8.0, "trail_drop": 2.5}, D1),
        variant("trail 12/4", {"trail_act": 12.0, "trail_drop": 4.0}),
        variant("trail 12/4 D1", {"trail_act": 12.0, "trail_drop": 4.0}, D1),
        variant("trail 20/6", {"trail_act": 20.0, "trail_drop": 6.0}, note="quase só stop ou fim"),
        variant("trail 8/2.5 stop 7-10", {"trail_act": 8.0, "trail_drop": 2.5, "stop_lo": 7.0, "stop_hi": 10.0}),
        variant("trail 12/4 stop 8-12", {"trail_act": 12.0, "trail_drop": 4.0, "stop_lo": 8.0, "stop_hi": 12.0}),
        variant("trail 8/2.5 stop 4 fixo", {"trail_act": 8.0, "trail_drop": 2.5, "stop_lo": 4.0, "stop_hi": 4.0,
                                            "btc_stop_lo": 4.0, "btc_stop_hi": 4.0}, note="perda curta, ganho longo"),
        variant("trail 12/4 stop 5 fixo", {"trail_act": 12.0, "trail_drop": 4.0, "stop_lo": 5.0, "stop_hi": 5.0,
                                           "btc_stop_lo": 5.0, "btc_stop_hi": 5.0}),
        variant("trail 8/2.5 altas vol", {"trail_act": 8.0, "trail_drop": 2.5},
                coins=["ADA", "AVAX", "DOGE", "LINK", "POL", "SOL", "TRUMP", "XRP"]),
        variant("trail 12/4 altas vol", {"trail_act": 12.0, "trail_drop": 4.0},
                coins=["ADA", "AVAX", "DOGE", "LINK", "POL", "SOL", "TRUMP", "XRP"]),
        variant("trail 8/2.5 sem gate D1", {"trail_act": 8.0, "trail_drop": 2.5, "gate_sma200": "none"}, D1),
        variant("trail 8/2.5 perda 9", {"trail_act": 8.0, "trail_drop": 2.5}, loss_lock=9.0),
        variant("trail 12/4 D1 perda 9", {"trail_act": 12.0, "trail_drop": 4.0}, D1, loss_lock=9.0),
        variant("trail 8/2.5 atr_mult 1.5", {"trail_act": 8.0, "trail_drop": 2.5, "atr_mult": 1.5}),
        variant("trail 5/1.5 sem gate D1", {"trail_act": 5.0, "trail_drop": 1.5, "gate_sma200": "none"}, D1),
    ],
    # Rodada 3 (última): o D1 é o que segura o esperado ≥ 11; tenta recuperar taxa de toque em cima dele
    3: [
        variant("trail 20/6 D1", {"trail_act": 20.0, "trail_drop": 6.0}, D1),
        variant("trail 8/2.5 D1 altas vol", {"trail_act": 8.0, "trail_drop": 2.5}, D1,
                coins=["ADA", "AVAX", "DOGE", "LINK", "POL", "SOL", "TRUMP", "XRP"]),
        variant("trail 12/4 D1 altas vol", {"trail_act": 12.0, "trail_drop": 4.0}, D1,
                coins=["ADA", "AVAX", "DOGE", "LINK", "POL", "SOL", "TRUMP", "XRP"]),
        variant("trail 8/2.5 D1 stop 7-10", {"trail_act": 8.0, "trail_drop": 2.5, "stop_lo": 7.0, "stop_hi": 10.0}, D1),
        variant("trail 8/2.5 D1(80%)", {"trail_act": 8.0, "trail_drop": 2.5}, {**D1, "breadth_min_frac": 0.8},
                note="veto menos frequente: mais trades"),
        variant("trail 8/2.5 D1 sem saída", {"trail_act": 8.0, "trail_drop": 2.5}, {**D1, "early_exit": False}),
        variant("trail 8/2.5 D1 atr_mult 1.5", {"trail_act": 8.0, "trail_drop": 2.5, "atr_mult": 1.5}, D1),
    ],
}


def load_round(round_number: int) -> list:
    if round_number in VARIANTES_RODADA:
        return VARIANTES_RODADA[round_number]
    from simulation import objetivo_25d_variantes
    return objetivo_25d_variantes.VARIANTES_RODADA[round_number]


# ============================================================================== preparação
def prepare_variant(universe_name: str, variant_spec: dict):
    universe = load_universe(universe_name)
    params = PROFIT_GAIN_ATUAL.with_(**variant_spec["params"])
    queda = QuedaParams(**variant_spec["queda"]) if variant_spec.get("queda") else modo_queda.SEM_QUEDA
    prepared = modo_queda.prepare(universe, params, queda)
    coins = variant_spec.get("coins")
    if coins and universe_name == "sim":     # subconjunto só no universo onde as moedas existem
        allowed = numpy.array([symbol[:-4] in coins for symbol in prepared.symbols])
        candidates = prepared.candidates & allowed[:, None]
        prepared = replace(prepared, candidates=candidates,
                           any_candidate=numpy.flatnonzero(candidates.any(axis=0)))
    return prepared


# ================================================================================= janela
def run_goal_window(prepared, start_ms: int, end_ms: int, initial_usdt: float = INITIAL_USDT,
                    goals: tuple = GOALS, loss_lock: Optional[float] = None, stop_at_goal: Optional[float] = None,
                    keep_trades: bool = False) -> dict:
    """Uma janela do zero (lógica de carteira do ``modo_queda.run_window``) que acompanha a equity marcada a
    mercado dentro de cada trade. Registra o primeiro toque de cada meta em ``goals`` (valor realizado se vendesse
    ali). ``loss_lock`` = trava de perda (vende e para); ``stop_at_goal`` = trava de meta que de fato para a janela
    (usada nos ciclos; nas janelas a trava é derivada do primeiro toque)."""
    params = prepared.params
    if params.partial_frac > 0 or params.entry_type != "market":
        raise ValueError("objetivo_25d só modela saída única e entrada a mercado (como o modo real do bot)")
    grid = prepared.grid
    grid_low = int(numpy.searchsorted(grid, start_ms))
    grid_high = int(numpy.searchsorted(grid, end_ms))
    exchange = MockExchange.with_balance(initial_usdt, fee_rate=params.fee, slippage=params.slippage)
    sell_factor = (1 - params.slippage) * (1 - params.fee)
    touches = {goal: None for goal in goals}       # meta → (ms do toque, valor realizado vendendo ali)
    trades = []
    current_day, day_trades, day_pct = None, 0, 0.0
    cursor = grid_low
    stopped_reason = None
    min_equity = initial_usdt

    def record_touch(goal_value_pairs, time_ms):
        for goal, realized in goal_value_pairs:
            if touches.get(goal) is None:
                touches[goal] = (time_ms, realized)

    while True:
        next_position = int(numpy.searchsorted(prepared.any_candidate, cursor))
        if next_position >= len(prepared.any_candidate):
            break
        grid_index = int(prepared.any_candidate[next_position])
        if grid_index >= grid_high:
            break
        day = prepared.day_of[grid_index]
        if day != current_day:
            current_day, day_trades, day_pct = day, 0, 0.0
        if day_trades >= params.max_daily_trades or day_pct >= params.daily_target_pct:
            cursor = int(numpy.searchsorted(prepared.day_of, day, side="right"))
            continue
        rows = numpy.flatnonzero(prepared.candidates[:, grid_index])
        best_row = rows[numpy.argmax(prepared.scores[rows, grid_index])]
        if params.score_min is not None and prepared.scores[best_row, grid_index] < params.score_min:
            cursor = grid_index + max(1, params.veto_cooldown_bars)
            continue
        symbol = prepared.symbols[best_row]
        features = prepared.universe.features[symbol]
        signal_bar = int(prepared.local_index[best_row, grid_index])
        last_bar = int(numpy.searchsorted(features.open_time, end_ms)) - 1
        if signal_bar + 1 > last_bar:
            cursor = grid_index + 1
            continue
        free_usdt = exchange.balance(exchange.quote_asset)
        if free_usdt < MIN_FREE_TO_OPEN:
            stopped_reason = "BLOQUEADA"
            break
        stop_level = float(prepared.stops[symbol][signal_bar])
        legs, _adverse = engine.simulate_position(features, signal_bar, stop_level, params, last_bar=last_bar,
                                                  exit_flags=prepared.exit_flags[symbol])
        entry_bar = signal_bar + 1
        buy = exchange.buy_all_in(symbol, features.o[entry_bar], int(features.open_time[entry_bar]),
                                  fraction=ENTRY_FRACTION, reason="ENTRADA")
        base_asset = symbol[: -len(exchange.quote_asset)]
        quantity = exchange.balance(base_asset)
        usdt_rest = exchange.balance(exchange.quote_asset)
        _fraction, exit_bar, exit_price, reason = legs[-1]

        def price_for(equity_value):
            return (equity_value - usdt_rest) / (quantity * sell_factor)

        def equity_at(price):
            return usdt_rest + quantity * price * sell_factor

        opens, highs, lows = features.o, features.h, features.l
        # ---- trava de perda: primeira vela (antes da saída do bot) cuja mínima cruza o preço da trava
        lock_bar, lock_price, lock_reason = None, None, None
        if loss_lock is not None:
            loss_price = price_for(loss_lock)
            hit = numpy.flatnonzero(lows[entry_bar:exit_bar] <= loss_price)
            if len(hit):
                lock_bar = entry_bar + int(hit[0])
            elif exit_price <= loss_price and reason not in ("FIM_JANELA",):
                lock_bar = exit_bar
            if lock_bar is not None:
                lock_price, lock_reason = min(opens[lock_bar], loss_price), "TRAVA_PERDA"
        # ---- trava de meta que para (ciclos): primeira vela antes da saída (e antes da trava de perda)
        if stop_at_goal is not None:
            goal_price = price_for(stop_at_goal)
            limit_bar = exit_bar if lock_bar is None else lock_bar   # perda ganha empate
            hit = numpy.flatnonzero(highs[entry_bar:limit_bar] >= goal_price * (1 + TOUCH_THROUGH))
            if len(hit):
                lock_bar = entry_bar + int(hit[0])
                lock_price, lock_reason = max(opens[lock_bar], goal_price), "TRAVA_META"
        # ---- toques das metas (medição): até a saída efetiva
        effective_exit_bar = exit_bar if lock_bar is None else lock_bar
        lowest = float(numpy.min(lows[entry_bar:effective_exit_bar + 1]))
        min_equity = min(min_equity, equity_at(lowest))
        for goal in goals:
            if touches[goal] is not None:
                continue
            goal_price = price_for(goal)
            hit = numpy.flatnonzero(highs[entry_bar:effective_exit_bar] >= goal_price * (1 + TOUCH_THROUGH))
            if len(hit):
                touch_bar = entry_bar + int(hit[0])
                touches[goal] = (int(features.open_time[touch_bar]) + BAR_MS // 2,
                                 equity_at(max(opens[touch_bar], goal_price)))
        if lock_bar is not None:
            exit_bar, exit_price, reason = lock_bar, lock_price, lock_reason
        # ---- venda
        if reason == "FIM_JANELA":
            exchange.balances[base_asset] -= quantity
            exchange.balances[exchange.quote_asset] += quantity * exit_price * sell_factor
        else:
            try:
                exchange.market_sell_qty(symbol, quantity, exit_price, int(features.open_time[exit_bar]), reason=reason)
            except InsufficientBalance:
                final_price = features.c[last_bar]
                exchange.balances[base_asset] -= quantity
                exchange.balances[exchange.quote_asset] += quantity * final_price * sell_factor
                exit_bar, reason = last_bar, "PRESA"
        equity = exchange.balance(exchange.quote_asset)
        exit_time = int(features.open_time[exit_bar]) + (BAR_MS if reason in ("FIM_JANELA", "PRESA") else 0)
        record_touch([(goal, equity) for goal in goals if equity >= goal], exit_time)
        min_equity = min(min_equity, equity)
        gross_pct = (exit_price - features.c[signal_bar]) / features.c[signal_bar] * 100
        if keep_trades:
            trades.append({"simbolo": symbol, "entrada": int(features.open_time[entry_bar]), "saida": exit_time,
                           "ret_pct": (quantity * exit_price * sell_factor / buy.quote - 1) * 100,
                           "bruto_pct": gross_pct, "motivo": reason, "stop_pct": stop_level,
                           "horas": (exit_time - int(features.open_time[entry_bar])) / HOUR_MS})
        else:
            trades.append(reason)
        if reason in ("TRAVA_PERDA", "TRAVA_META"):
            stopped_reason = reason
            break
        if stop_at_goal is not None and equity >= stop_at_goal:   # a própria venda do bot já realizou a meta
            stopped_reason = "TRAVA_META"
            break
        if loss_lock is not None and equity <= loss_lock:          # a venda do bot já levou abaixo da trava de perda
            stopped_reason = "TRAVA_PERDA"
            break
        exit_grid = int(numpy.searchsorted(grid, features.open_time[exit_bar]))
        exit_day = prepared.day_of[min(exit_grid, len(grid) - 1)]
        if exit_day != current_day:
            current_day, day_trades, day_pct = exit_day, 0, 0.0
        day_trades += 1
        day_pct += gross_pct
        cursor = exit_grid + 1
        if reason in ("FIM_JANELA", "PRESA", "FIM_DADOS"):
            break
    final_usdt = exchange.balance(exchange.quote_asset)
    return {"final_usdt": final_usdt, "touches": touches, "trade_count": len(trades), "parou": stopped_reason,
            "min_equity": min_equity, "trades": trades}


# ============================================================================== janelas
def build_windows(universe_name: str) -> list:
    universe = load_universe(universe_name)
    calibration_end, validation_start = date_to_ms(CALIBRATION_END), date_to_ms(VALIDATION_START)
    last_ms = data_end_ms(universe)
    windows = []
    window_start = date_to_ms(SIMULATION_START)
    while window_start + WINDOW_DAYS * DAY_MS <= last_ms:
        window_end = window_start + WINDOW_DAYS * DAY_MS
        if window_end <= calibration_end:
            windows.append(("calibracao", window_start, window_end))
        elif window_start >= validation_start:
            windows.append(("validacao", window_start, window_end))
        window_start += DAY_MS
    return windows


def window_rows(universe_name: str, variant_spec: dict, segments=("calibracao",)) -> list:
    prepared = prepare_variant(universe_name, variant_spec)
    rows = []
    for segment, start_ms, end_ms in build_windows(universe_name):
        if segment not in segments:
            continue
        result = run_goal_window(prepared, start_ms, end_ms, loss_lock=variant_spec.get("loss_lock"))
        row = {"segmento": segment, "inicio": ms_to_text(start_ms), "final": result["final_usdt"],
               "trades": result["trade_count"], "min_equity": result["min_equity"], "parou": result["parou"]}
        for goal, touch in result["touches"].items():
            row[f"dias_{goal:g}"] = None if touch is None else (touch[0] - start_ms) / DAY_MS
            row[f"venda_{goal:g}"] = None if touch is None else touch[1]
        rows.append(row)
    return rows


# ========================================================================== referências
def basket_rows(universe_name: str, segments=("calibracao",), coin: Optional[str] = None) -> list:
    """Segurar a cesta igual-ponderada (teórica: com 11 USDT a ordem mínima não deixa montar 10–11 posições) ou uma
    moeda. Compra no close da hora anterior ao início (+slippage, taxa), equity marcada no close de cada hora."""
    universe = load_universe(universe_name)
    closes = modo_queda.filled(universe.hourly_close)
    if coin is not None:
        closes = closes[[universe.symbols.index(f"{coin}USDT")]]
    hours = universe.hour_open_time
    cost_in = (1 + 0.0005) * (1 + 0.001)
    cost_out = (1 - 0.0005) * (1 - 0.001)
    rows = []
    for segment, start_ms, end_ms in build_windows(universe_name):
        if segment not in segments:
            continue
        first = int(numpy.searchsorted(hours, start_ms)) - 1
        last = int(numpy.searchsorted(hours, end_ms)) - 1
        base = closes[:, first]
        valid = numpy.isfinite(base)
        path = numpy.nanmean(closes[valid, first + 1:last + 1] / base[valid, None], axis=0)
        equity = INITIAL_USDT / cost_in * path * cost_out
        row = {"segmento": segment, "inicio": ms_to_text(start_ms), "final": float(equity[-1]), "trades": 1,
               "min_equity": float(numpy.min(equity)), "parou": None}
        for goal in GOALS:
            hit = numpy.flatnonzero(equity >= goal)
            row[f"dias_{goal:g}"] = None if not len(hit) else (int(hit[0]) + 1) / 24
            row[f"venda_{goal:g}"] = None if not len(hit) else float(equity[hit[0]])
        rows.append(row)
    return rows


def usdt_rows(universe_name: str, segments=("calibracao",)) -> list:
    rows = []
    for segment, start_ms, _end in build_windows(universe_name):
        if segment in segments:
            row = {"segmento": segment, "inicio": ms_to_text(start_ms), "final": INITIAL_USDT, "trades": 0,
                   "min_equity": INITIAL_USDT, "parou": None}
            row.update({f"dias_{goal:g}": None for goal in GOALS})
            row.update({f"venda_{goal:g}": None for goal in GOALS})
            rows.append(row)
    return rows


# ============================================================================== métricas
def summarize(rows: list) -> dict:
    frame = pandas.DataFrame(rows)
    finals = frame["final"].to_numpy(dtype=float)
    summary = {"janelas": len(frame), "final_medio_sem_trava": float(finals.mean()),
               "final_mediano_sem_trava": float(numpy.median(finals)), "final_p10_sem_trava": float(numpy.percentile(finals, 10)),
               "final_pior_sem_trava": float(finals.min()), "pct_abaixo11_sem_trava": 100 * float(numpy.mean(finals < 11)),
               "pct_abaixo9_sem_trava": 100 * float(numpy.mean(finals < 9)),
               "trades_por_janela": float(frame["trades"].mean()),
               "min_equity_p10": float(numpy.percentile(frame["min_equity"], 10))}
    for goal in GOALS:
        key = f"{goal:g}"
        days = frame[f"dias_{key}"]
        success = days.notna().to_numpy()
        locked = numpy.where(success, frame[f"venda_{key}"].fillna(0).to_numpy(dtype=float), finals)
        failed = finals[~success]
        summary[f"m{key}_pct_sucesso"] = 100 * float(success.mean())
        summary[f"m{key}_dias_mediana"] = float(days.dropna().median()) if success.any() else None
        summary[f"m{key}_pct_final_ge_meta_sem_trava"] = 100 * float(numpy.mean(finals >= goal))
        summary[f"m{key}_falha_mediana"] = float(numpy.median(failed)) if len(failed) else None
        summary[f"m{key}_falha_p10"] = float(numpy.percentile(failed, 10)) if len(failed) else None
        summary[f"m{key}_falha_pior"] = float(failed.min()) if len(failed) else None
        summary[f"m{key}_falha_pct_abaixo11"] = 100 * float(numpy.mean(failed < 11)) if len(failed) else None
        summary[f"m{key}_falha_pct_abaixo9"] = 100 * float(numpy.mean(failed < 9)) if len(failed) else None
        summary[f"m{key}_esperado_com_trava"] = float(locked.mean())
        summary[f"m{key}_mediana_com_trava"] = float(numpy.median(locked))
        summary[f"m{key}_pct_abaixo11_com_trava"] = 100 * float(numpy.mean(locked < 11))
    return summary


def independent_error(rows: list, goal: float) -> tuple:
    """Erro-padrão da taxa de sucesso e do esperado com trava usando só janelas que não se sobrepõem (passo 25 d)."""
    frame = pandas.DataFrame(rows)
    key = f"{goal:g}"
    results = []
    for offset in range(WINDOW_DAYS):
        subset = frame.iloc[offset::WINDOW_DAYS]
        if len(subset) < 2:
            continue
        success = subset[f"dias_{key}"].notna().to_numpy()
        locked = numpy.where(success, subset[f"venda_{key}"].fillna(0).to_numpy(dtype=float), subset["final"].to_numpy(dtype=float))
        results.append((len(subset), success.mean(), locked.mean(), success.std(ddof=1), locked.std(ddof=1)))
    count = numpy.mean([result[0] for result in results])
    return (int(round(count)), 100 * float(numpy.mean([result[3] for result in results])) / numpy.sqrt(count),
            float(numpy.mean([result[4] for result in results])) / numpy.sqrt(count))


# ================================================================================ ciclos
def run_cycle_sequence(prepared, start_ms: int, cycle_count: int, goal_ratio: Optional[float],
                       loss_ratio: Optional[float], initial_usdt: float = INITIAL_USDT) -> dict:
    balance = initial_usdt
    history = []
    for cycle_index in range(cycle_count):
        cycle_start = start_ms + cycle_index * WINDOW_DAYS * DAY_MS
        cycle_end = cycle_start + WINDOW_DAYS * DAY_MS
        if balance < MIN_FREE_TO_OPEN:
            history.append(balance)
            continue
        result = run_goal_window(prepared, cycle_start, cycle_end, initial_usdt=balance, goals=(),
                                 loss_lock=None if loss_ratio is None else balance * loss_ratio,
                                 stop_at_goal=None if goal_ratio is None else balance * goal_ratio)
        balance = result["final_usdt"]
        history.append(balance)
    return {"final": balance, "historico": history}


def basket_cycle_sequence(universe_name: str, start_ms: int, cycle_count: int, goal_ratio: Optional[float]) -> float:
    universe = load_universe(universe_name)
    closes = modo_queda.filled(universe.hourly_close)
    hours = universe.hour_open_time
    cost = (1 - 0.0005) * (1 - 0.001) / ((1 + 0.0005) * (1 + 0.001))
    balance = INITIAL_USDT
    for cycle_index in range(cycle_count):
        cycle_start = start_ms + cycle_index * WINDOW_DAYS * DAY_MS
        first = int(numpy.searchsorted(hours, cycle_start)) - 1
        last = int(numpy.searchsorted(hours, cycle_start + WINDOW_DAYS * DAY_MS)) - 1
        base = closes[:, first]
        valid = numpy.isfinite(base)
        path = numpy.nanmean(closes[valid, first + 1:last + 1] / base[valid, None], axis=0) * cost
        if goal_ratio is not None:
            hit = numpy.flatnonzero(path >= goal_ratio)
            ratio = path[hit[0]] if len(hit) else path[-1]
        else:
            ratio = path[-1]
        balance *= float(ratio)
    return balance


# ========================================================================= utilidades
def job_rows(job: tuple) -> dict:
    universe_name, variant_spec, segments = job
    started = time.time()
    if variant_spec["name"] == "REF segurar a cesta":
        rows = basket_rows(universe_name, segments)
    elif variant_spec["name"] == "REF ficar em USDT":
        rows = usdt_rows(universe_name, segments)
    else:
        rows = window_rows(universe_name, variant_spec, segments)
    return {"universo": UNIVERSE_LABELS[universe_name], "variante": variant_spec["name"], "rows": rows,
            "segundos": round(time.time() - started, 1)}


def run_jobs(jobs: list, processes: int = 4) -> list:
    for universe_name in sorted({job[0] for job in jobs}):
        load_universe(universe_name)
    if processes <= 1 or len(jobs) == 1:
        return [job_rows(job) for job in jobs]
    with multiprocessing.get_context("spawn").Pool(processes) as pool:
        return pool.map(job_rows, jobs, chunksize=1)


REFERENCE_SPECS = [variant("REF segurar a cesta"), variant("REF ficar em USDT")]


def money(value) -> str:
    return "—" if value is None or (isinstance(value, float) and not numpy.isfinite(value)) else f"{value:.2f}"


def percent(value) -> str:
    return "—" if value is None else f"{value:.1f}%"


def goal_table(results: list, segment: str) -> list:
    lines = ["| Variante | Univ. | Jan. | Trades/jan. | Meta | Sucesso | Dias (mediana) | Falhas: mediana / P10 / pior | "
             "Falhas < 11 / < 9 | Esperado c/ trava | Sem trava: médio / mediano / ≥ meta no dia 25 |",
             "|" + "---|" * 11]
    for result in results:
        rows = [row for row in result["rows"] if row["segmento"] == segment]
        if not rows:
            continue
        summary = summarize(rows)
        for goal in GOALS:
            key = f"m{goal:g}"
            lines.append(
                f"| {result['variante']} | {result['universo']} | {summary['janelas']} | {summary['trades_por_janela']:.1f} | "
                f"{goal:g} | **{percent(summary[key + '_pct_sucesso'])}** | {money(summary[key + '_dias_mediana'])} | "
                f"{money(summary[key + '_falha_mediana'])} / {money(summary[key + '_falha_p10'])} / {money(summary[key + '_falha_pior'])} | "
                f"{percent(summary[key + '_falha_pct_abaixo11'])} / {percent(summary[key + '_falha_pct_abaixo9'])} | "
                f"**{money(summary[key + '_esperado_com_trava'])}** | {money(summary['final_medio_sem_trava'])} / "
                f"{money(summary['final_mediano_sem_trava'])} / {percent(summary[key + '_pct_final_ge_meta_sem_trava'])} |")
    return lines


def compact_table(results: list, segment: str) -> list:
    lines = ["| Variante | Univ. | Trades/jan. | Toca 13 | Toca 14 | Toca 15 | Esperado c/ trava 13 / 14 / 15 | "
             "Sem trava: médio / P10 / pior | < 9 sem trava |", "|" + "---|" * 9]
    for result in results:
        rows = [row for row in result["rows"] if row["segmento"] == segment]
        if not rows:
            continue
        summary = summarize(rows)
        lines.append(
            f"| {result['variante']} | {result['universo']} | {summary['trades_por_janela']:.1f} | "
            + " | ".join(percent(summary[f'm{goal:g}_pct_sucesso']) for goal in GOALS) + " | "
            + " / ".join(money(summary[f'm{goal:g}_esperado_com_trava']) for goal in GOALS) + " | "
            f"{money(summary['final_medio_sem_trava'])} / {money(summary['final_p10_sem_trava'])} / "
            f"{money(summary['final_pior_sem_trava'])} | {percent(summary['pct_abaixo9_sem_trava'])} |")
    return lines


def save_results(results: list, name: str):
    os.makedirs(CACHE_DIR, exist_ok=True)
    with open(os.path.join(CACHE_DIR, f"{name}.pkl"), "wb") as handle:
        pickle.dump(results, handle)
    rows = []
    for result in results:
        for segment in ("calibracao", "validacao"):
            segment_rows = [row for row in result["rows"] if row["segmento"] == segment]
            if segment_rows:
                rows.append({"variante": result["variante"], "universo": result["universo"], "segmento": segment,
                             **summarize(segment_rows)})
    output_path = os.path.join(REPORTS_DIR, f"objetivo-25d-{name}.csv")
    pandas.DataFrame(rows).to_csv(output_path, index=False, float_format="%.4f")
    return output_path


# ================================================================================ modos
def mode_check(arguments):
    """Sem travas e com 15 USDT/10 d, o runner tem de dar o mesmo saldo final do ``modo_queda.run_window``."""
    for universe_name in ("sim",):
        for variant_spec in (REFERENCE_DEFAULT, variant("D1", queda=D1)):
            prepared = prepare_variant(universe_name, variant_spec)
            differences = []
            for segment, start_ms, end_ms in modo_queda.build_windows(load_universe(universe_name))[:400:7]:
                reference = modo_queda.run_window(prepared, start_ms, end_ms)["final_usdt"]
                mine = run_goal_window(prepared, start_ms, end_ms, initial_usdt=15.0, goals=())["final_usdt"]
                differences.append(abs(reference - mine))
            print(f"{variant_spec['name']:28s} {len(differences)} janelas, maior diferença {max(differences):.2e} USDT")
            if max(differences) > 1e-6:
                raise SystemExit("runner diverge do modo_queda.run_window")


def mode_diagnose(arguments):
    """Trades da profit_gain padrão na calibração (orig, run contínuo): tamanho do ganho, nº de trades, motivos."""
    universe_name = "sim"
    lines = []
    for variant_spec in (REFERENCE_DEFAULT, variant("D1", queda=D1)):
        prepared = prepare_variant(universe_name, variant_spec)
        start_ms, end_ms = date_to_ms(SIMULATION_START), date_to_ms(CALIBRATION_END)
        trades = pandas.DataFrame(run_goal_window(prepared, start_ms, end_ms, initial_usdt=1_000_000.0, goals=(),
                                                  keep_trades=True)["trades"])
        days = (end_ms - start_ms) / DAY_MS
        lines.append(f"\n### {variant_spec['name']} (calibração orig, run contínuo, {days:.0f} d)")
        lines.append(f"- trades: {len(trades)} → {len(trades) / days * WINDOW_DAYS:.1f} por 25 d; duração mediana "
                     f"{trades.horas.median():.1f} h; tempo posicionado {trades.horas.sum() / (days * 24) * 100:.0f}%")
        lines.append(f"- líquido por trade: média {trades.ret_pct.mean():+.3f}% · mediana {trades.ret_pct.median():+.3f}% · "
                     f"desvio {trades.ret_pct.std():.2f}% · acerto {100 * (trades.ret_pct > 0).mean():.1f}%")
        grouped = trades.groupby("motivo")["ret_pct"].agg(["count", "mean"])
        lines.append("- por motivo: " + " · ".join(f"{reason} {int(row['count'])} × {row['mean']:+.2f}%"
                                                   for reason, row in grouped.iterrows()))
        wins = trades.ret_pct[trades.ret_pct > 0]
        losses = trades.ret_pct[trades.ret_pct <= 0]
        lines.append(f"- ganho médio {wins.mean():+.2f}% × perda média {losses.mean():+.2f}%; custo de ida e volta ≈ 0,30%")
        per_window = len(trades) / days * WINDOW_DAYS
        lines.append(f"- para +18% em 25 d com {per_window:.0f} trades seria preciso {(1.18 ** (1 / per_window) - 1) * 100:+.2f}%/trade "
                     f"líquido em média (hoje {trades.ret_pct.mean():+.3f}%); para +36%: {(1.36 ** (1 / per_window) - 1) * 100:+.2f}%/trade")
        compounded = numpy.prod(1 + trades.ret_pct.to_numpy() / 100 * ENTRY_FRACTION)
        lines.append(f"- capital composto no período inteiro: ×{compounded:.2f}")
    # Movimento disponível: quanto as moedas sobem (máxima em 25 d vs abertura) — teto teórico de "segurar"
    universe = load_universe(universe_name)
    closes = modo_queda.filled(universe.hourly_close)
    highs = modo_queda.filled(universe.hourly_high)
    starts = [start for segment, start, _end in build_windows(universe_name) if segment == "calibracao"]
    best_gain, median_gain, basket_gain = [], [], []
    for start_ms in starts:
        first = int(numpy.searchsorted(universe.hour_open_time, start_ms))
        last = first + WINDOW_DAYS * 24
        run_up = numpy.nanmax(highs[:, first:last], axis=1) / closes[:, first - 1] - 1
        best_gain.append(numpy.nanmax(run_up))
        median_gain.append(numpy.nanmedian(run_up))
        basket_gain.append(numpy.nanmax(numpy.nanmean(closes[:, first:last] / closes[:, first - 1, None], axis=0)) - 1)
    best_gain, median_gain, basket_gain = map(numpy.array, (best_gain, median_gain, basket_gain))
    lines.append("\n### Movimento disponível em 25 d (calibração orig, máxima vs preço de início, sem custos)")
    for label, values in (("melhor moeda (sabendo o futuro)", best_gain), ("moeda mediana", median_gain),
                          ("cesta (máx. da média)", basket_gain)):
        lines.append(f"- {label}: sobe ≥ 18% em {100 * numpy.mean(values >= 0.18):.0f}% das janelas, ≥ 27% em "
                     f"{100 * numpy.mean(values >= 0.27):.0f}%, ≥ 36% em {100 * numpy.mean(values >= 0.36):.0f}%")
    text = "\n".join(lines)
    print(text)
    with open(os.path.join(CACHE_DIR, "diagnostico.md"), "w", encoding="utf-8") as handle:
        handle.write(text)


def mode_calibrate(arguments):
    variants = load_round(arguments.rodada)
    track("agent", "ag-estrategista", "--status", "active", "--task", "T-138", "--step",
          f"rodada {arguments.rodada}: {len(variants)} variantes na calibração (orig)")
    jobs = [("sim", spec, ("calibracao",)) for spec in variants]
    if arguments.rodada == 1:
        jobs += [("sim", spec, ("calibracao",)) for spec in REFERENCE_SPECS]
    results = run_jobs(jobs, arguments.processos)
    output_path = save_results(results, f"rodada{arguments.rodada}")
    for line in compact_table(results, "calibracao"):
        print(line)
    print("CSV:", output_path)


def all_variants() -> dict:
    found = {}
    for round_number in list(VARIANTES_RODADA) + list(range(2, 10)):
        try:
            for spec in load_round(round_number):
                found.setdefault(spec["name"], spec)
        except (ImportError, KeyError):
            continue
    return found


def bot_mapping(spec: dict) -> dict:
    """Chaves do bot (seção [profit_gain] do user.cfg, que vence as legadas de [binance_user_config]) para a
    variante. Só as que mudam em relação ao padrão do bot, mais as que precisam ficar explícitas."""
    params = PROFIT_GAIN_ATUAL.with_(**spec["params"])
    keys = {
        "regime_filter_sma200": "true" if params.gate_sma200 == "asset" else "false",
        "atr_bottom_multiplier": params.atr_mult, "bollinger_std_default": params.bb_std,
        "volume_15m_min_pct": params.vol_min_pct, "ema21_max_distance_pct": params.ema_dist_max,
        "change_24h_max_pct": params.chg24_max, "trailing_activation_pct": params.trail_act,
        "trailing_drop_pct": params.trail_drop, "atr_stop_multiplier": params.stop_mult,
        "alt_stop_min_pct": params.stop_lo, "base_stop_loss_pct": params.stop_hi,
        "btc_stop_min_pct": params.btc_stop_lo, "btc_stop_max_pct": params.btc_stop_hi,
        "disaster_stop_pct": params.disaster, "daily_profit_target_pct": params.daily_target_pct,
        "max_daily_trades": params.max_daily_trades, "entry_balance_fraction": ENTRY_FRACTION,
        "min_entry_balance": MIN_FREE_TO_OPEN,
        "limit_entry_enabled": "false",
    }
    if spec.get("queda"):
        queda = QuedaParams(**spec["queda"])
        keys.update({"fall_veto_enabled": "true", "fall_veto_breadth_ema_hours": queda.breadth_ema_h,
                     "fall_veto_breadth_min_fraction": queda.breadth_min_frac, "fall_veto_hold_hours": int(queda.hold_h),
                     "fall_veto_early_exit": "true" if queda.early_exit else "false",
                     "fall_veto_breadth_coins": ",".join(UNIVERSES["sim"])})
    else:
        keys["fall_veto_enabled"] = "false"
    return keys


def mode_freeze(arguments):
    if os.path.exists(FROZEN_PATH) and not arguments.sobrescrever:
        raise SystemExit(f"{FROZEN_PATH} já existe (lista congelada não se reescreve)")
    available = all_variants()
    missing = [name for name in arguments.nomes if name not in available]
    if missing:
        raise SystemExit(f"não encontradas: {missing}")
    candidates = {}
    for name in arguments.nomes:
        spec = available[name]
        params = PROFIT_GAIN_ATUAL.with_(**spec["params"])
        candidates[name] = {**spec, "engine_params": {key: value for key, value in asdict(params).items()
                                                      if value != getattr(engine.BASELINE, key)},
                            "user_cfg_profit_gain": bot_mapping(spec),
                            "supported_coin_list": spec.get("coins") or UNIVERSES["sim"]}
    document = {"congeladoEm": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
                "regra": "escolhidas só pelas janelas de calibração (terminam até 2026-04-30) do universo original, "
                         "antes de rodar qualquer janela de validação (começam a partir de 2026-05-01)",
                "melhor": arguments.melhor, "justificativa": arguments.justificativa,
                "trava_de_meta": "EXTERNA ao bot (não existe chave no user.cfg): ao a equity (USDT + posição a preço de "
                                 "venda, líquida de taxa) tocar a meta, vender tudo e parar o bot até o fim do ciclo de 25 d",
                "base_engine": "simulation.modo_queda.PROFIT_GAIN_ATUAL = engine.BASELINE com gate_sma200='asset'",
                "candidatas": candidates}
    with open(FROZEN_PATH, "w", encoding="utf-8") as handle:
        json.dump(document, handle, ensure_ascii=False, indent=2)
    print("congeladas:", list(candidates), "→", FROZEN_PATH)


def frozen_specs() -> tuple:
    with open(FROZEN_PATH, encoding="utf-8") as handle:
        frozen = json.load(handle)
    specs = [{key: value for key, value in spec.items() if key in ("name", "params", "queda", "coins", "loss_lock", "note")}
             for spec in frozen["candidatas"].values()]
    return frozen, specs


def mode_validate(arguments):
    frozen, specs = frozen_specs()
    if not any(spec["name"] == REFERENCE_DEFAULT["name"] for spec in specs):
        specs = [REFERENCE_DEFAULT] + specs
    track("agent", "ag-estrategista", "--status", "active", "--task", "T-138", "--step",
          f"validação: {len(specs)} variantes × 3 universos")
    jobs = [(universe_name, spec, ("calibracao", "validacao")) for universe_name in arguments.universos
            for spec in specs + REFERENCE_SPECS]
    results = run_jobs(jobs, arguments.processos)
    labels = "-".join(UNIVERSE_LABELS[name] for name in arguments.universos)
    run_name = "validacao" if len(arguments.universos) == len(UNIVERSES) else f"validacao-{labels}"
    output_path = save_results(results, run_name)
    for segment in ("calibracao", "validacao"):
        print(f"\n### {segment}")
        for line in compact_table(results, segment):
            print(line)
    print("CSV:", output_path)


def mode_detail(arguments):
    """Tabela completa (por meta) e incerteza de um resultado salvo."""
    results = []
    for name in arguments.nome:     # vários nomes = validação rodada por universo (memória)
        with open(os.path.join(CACHE_DIR, f"{name}.pkl"), "rb") as handle:
            results.extend(pickle.load(handle))
    for segment in arguments.segmentos:
        print(f"\n### {segment}")
        selected = [result for result in results if not arguments.variantes or result["variante"] in arguments.variantes]
        for line in goal_table(selected, segment):
            print(line)
        print("\nIncerteza (só janelas que não se sobrepõem): ± 1 erro-padrão")
        for result in selected:
            rows = [row for row in result["rows"] if row["segmento"] == segment]
            if rows:
                cells = []
                for goal in GOALS:
                    count, success_error, locked_error = independent_error(rows, goal)
                    cells.append(f"M={goal:g}: sucesso ±{success_error:.1f} p.p., esperado ±{locked_error:.2f}")
                print(f"- {result['variante']} ({result['universo']}, {count} janelas independentes): " + " · ".join(cells))


def cycles_job(job: tuple) -> dict:
    universe_name, spec, goal, starts, cycle_count = job
    if spec["name"] == "REF segurar a cesta":
        finals = [basket_cycle_sequence(universe_name, start_ms, cycle_count, None if goal is None else goal / INITIAL_USDT)
                  for start_ms in starts]
    else:
        prepared = prepare_variant(universe_name, spec)
        loss_ratio = None if spec.get("loss_lock") is None else spec["loss_lock"] / INITIAL_USDT
        finals = [run_cycle_sequence(prepared, start_ms, cycle_count, None if goal is None else goal / INITIAL_USDT,
                                     loss_ratio)["final"] for start_ms in starts]
    return {"universo": UNIVERSE_LABELS[universe_name], "variante": spec["name"], "meta": goal, "finais": finals,
            "ciclos": cycle_count}


def mode_cycles(arguments):
    frozen, specs = frozen_specs()
    specs = [spec for spec in specs if not arguments.variantes or spec["name"] in arguments.variantes]
    specs = [REFERENCE_DEFAULT] + [spec for spec in specs if spec["name"] != REFERENCE_DEFAULT["name"]]
    specs.append(variant("REF segurar a cesta"))
    track("agent", "ag-estrategista", "--status", "active", "--task", "T-138", "--step", "ciclos de 25 d com trava")
    jobs = []
    for universe_name in arguments.universos:
        universe = load_universe(universe_name)
        last_ms = data_end_ms(universe)
        if arguments.periodo == "ano":
            cycle_count = 14     # 14 × 25 d = 350 d ≈ 1 ano
            first, starts = date_to_ms(SIMULATION_START), []
            while first + cycle_count * WINDOW_DAYS * DAY_MS <= last_ms:
                starts.append(first)
                first += 5 * DAY_MS
        else:                    # só validação: 7 ciclos de 25 d a partir de 01/05/2026 (+0..20 d)
            cycle_count = 7
            starts = [date_to_ms(VALIDATION_START) + offset * DAY_MS for offset in range(0, 21, 5)
                      if date_to_ms(VALIDATION_START) + (offset + cycle_count * WINDOW_DAYS) * DAY_MS <= last_ms]
        for spec in specs:
            for goal in (None,) + GOALS:
                jobs.append((universe_name, spec, goal, starts, cycle_count))
    for universe_name in arguments.universos:
        load_universe(universe_name)
    with multiprocessing.get_context("spawn").Pool(arguments.processos) as pool:
        results = pool.map(cycles_job, jobs, chunksize=1)
    labels = "-".join(UNIVERSE_LABELS[name] for name in arguments.universos)
    with open(os.path.join(CACHE_DIR, f"ciclos_{arguments.periodo}_{labels}.pkl"), "wb") as handle:
        pickle.dump(results, handle)
    print(f"| Variante | Univ. | Trava | Ciclos × inícios | Saldo final: mediana | P10 | pior | melhor | % inícios acima de 11 |")
    print("|---|---|---|---|---|---|---|---|---|")
    for result in results:
        finals = numpy.array(result["finais"])
        lock_text = "sem trava" if result["meta"] is None else f"+{(result['meta'] / INITIAL_USDT - 1) * 100:.0f}% ({result['meta']:g})"
        print(f"| {result['variante']} | {result['universo']} | {lock_text} | {result['ciclos']} × {len(finals)} | "
              f"{numpy.median(finals):.2f} | {numpy.percentile(finals, 10):.2f} | {finals.min():.2f} | {finals.max():.2f} | "
              f"{100 * numpy.mean(finals > INITIAL_USDT):.0f}% |")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    subparsers = parser.add_subparsers(dest="modo", required=True)
    subparsers.add_parser("conferir")
    subparsers.add_parser("diagnostico")
    calibrate_parser = subparsers.add_parser("calibrar")
    calibrate_parser.add_argument("--rodada", type=int, required=True)
    calibrate_parser.add_argument("--processos", type=int, default=4)
    freeze_parser = subparsers.add_parser("congelar")
    freeze_parser.add_argument("--nomes", nargs="+", required=True)
    freeze_parser.add_argument("--melhor", required=True)
    freeze_parser.add_argument("--justificativa", default="")
    freeze_parser.add_argument("--sobrescrever", action="store_true")
    validate_parser = subparsers.add_parser("validar")
    validate_parser.add_argument("--universos", nargs="+", default=list(UNIVERSES), choices=list(UNIVERSES))
    validate_parser.add_argument("--processos", type=int, default=4)
    detail_parser = subparsers.add_parser("detalhe")
    detail_parser.add_argument("--nome", nargs="+", default=["validacao-orig", "validacao-sim2", "validacao-sim3"])
    detail_parser.add_argument("--segmentos", nargs="+", default=["validacao"])
    detail_parser.add_argument("--variantes", nargs="*", default=[])
    cycles_parser = subparsers.add_parser("ciclos")
    cycles_parser.add_argument("--periodo", choices=["ano", "validacao"], default="ano")
    cycles_parser.add_argument("--universos", nargs="+", default=list(UNIVERSES), choices=list(UNIVERSES))
    cycles_parser.add_argument("--variantes", nargs="*", default=[])
    cycles_parser.add_argument("--processos", type=int, default=4)
    arguments = parser.parse_args()
    os.makedirs(CACHE_DIR, exist_ok=True)
    {"conferir": mode_check, "diagnostico": mode_diagnose, "calibrar": mode_calibrate, "congelar": mode_freeze,
     "validar": mode_validate, "detalhe": mode_detail, "ciclos": mode_cycles}[arguments.modo](arguments)


if __name__ == "__main__":
    main()
