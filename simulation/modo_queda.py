"""Modo queda da profit_gain (UNIT-014, T-132): detector rápido de queda + saída antecipada + ficar em USDT.

A profit_gain roda como no ``engine.py`` (Porteiro, oráculo mock que aprova tudo, saídas ATR/trailing, limites
diários, entrada all-in 99%, gate SMA200 diário do ativo). O modo queda acrescenta:

* um **detector** calculado no fechamento de cada vela de 15m com velas de 1h FECHADAS (BTC abaixo da EMA,
  BTC longe da máxima de N dias, amplitude = fração das moedas abaixo da EMA, ativo longe da máxima);
* **veto de entrada** enquanto o detector está ligado e **saída antecipada** (venda na abertura da vela de
  15m seguinte) quando ele liga com posição aberta; depois fica em USDT até o detector apagar (``hold_h``).

Harness (régua do Micael, D-018 / D-405): cada janela de 10 d começa do zero com 15 USDT; ordem mínima 5 USDT;
veto de entrada abaixo de 5,10 USDT; taxa 0,1% + slippage 0,05% por lado; posição aberta é marcada a mercado no
close da última vela da janela. Ciclos seguidos de 10 d (início deslocado 0/3/6 d) carregam o saldo.

    python -m simulation.modo_queda conferir                 # runner == engine.run com o modo queda desligado
    python -m simulation.modo_queda diagnostico              # trades da calibração × estado do detector (orig)
    python -m simulation.modo_queda calibrar --rodada 1      # variantes de VARIANTES_RODADA[1], só calibração
    python -m simulation.modo_queda congelar --rodadas 1 2 --nomes A B   # grava a lista congelada (antes da validação)
    python -m simulation.modo_queda validar                  # congeladas + referências nos 3 universos
"""
from __future__ import annotations

import argparse
import datetime
import json
import multiprocessing
import os
import pickle
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, replace
from typing import Optional

import numpy
import pandas

from simulation import engine
from simulation.mock_exchange import InsufficientBalance, MockExchange

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
REPORTS_DIR = os.path.join(os.path.dirname(__file__), "reports")
STRATEGIES_DIR = os.path.join(os.path.dirname(__file__), "estrategias")
CACHE_DIR = os.path.join("D:" + os.sep, "binance_trade_work", "tmp", "queda")
FROZEN_PATH = os.path.join(REPORTS_DIR, "tese-queda-001-congeladas.json")

UNIVERSES = {
    "sim": ["ADA", "AVAX", "BNB", "BTC", "DOGE", "ETH", "LINK", "POL", "SOL", "TRUMP", "XRP"],
    "sim2": ["LTC", "DOT", "NEAR", "ATOM", "UNI", "FIL", "APT", "ARB", "OP", "INJ"],
    "sim3": ["SUI", "AAVE", "BCH", "ETC", "HBAR", "TRX", "XLM", "PEPE", "WLD", "TIA"],
}
UNIVERSE_LABELS = {"sim": "orig", "sim2": "sim2", "sim3": "sim3"}

HOUR_MS = 3_600_000
DAY_MS = 86_400_000
BAR_MS = 900_000
SIMULATION_START = "2024-07-15"
CALIBRATION_END = "2026-04-30"
WINDOW_DAYS = 10
WINDOW_STEP_DAYS = 1
CYCLE_OFFSETS_DAYS = (0, 3, 6)
INITIAL_BALANCE_USDT = 15.0
TARGET_RETURN_PCT = 3.0
GOOD_STRATEGY_THRESHOLD_PCT = 70.0
MIN_FREE_TO_OPEN_USDT = 5.10
ENTRY_FRACTION = 0.99

# profit_gain como está no bot hoje (v3.11+): Porteiro atual + gate SMA200 diário do ativo (D-407)
PROFIT_GAIN_ATUAL = engine.BASELINE.with_(name="profit_gain atual", gate_sma200="asset")


# ===================================================================================== detector
@dataclass(frozen=True)
class QuedaParams:
    """Detector de queda. Componente com ``None`` fica desligado; todos desligados = profit_gain atual."""
    name: str = "sem modo queda"
    btc_ema_h: Optional[int] = None            # queda se close 1h do BTC < EMA(N h) × (1 − margem%)
    btc_ema_margin_pct: float = 0.0
    btc_drawdown_days: Optional[float] = None  # queda se BTC ≥ X% abaixo da máxima (1h) dos últimos N dias
    btc_drawdown_pct: float = 8.0
    breadth_ema_h: Optional[int] = None        # queda se ≥ fração das moedas do universo com close < EMA(N h)
    breadth_min_frac: float = 0.7
    asset_ema_h: Optional[int] = None          # queda do ativo: close 1h < EMA(N h) × (1 − margem%)
    asset_ema_margin_pct: float = 0.0
    asset_drawdown_days: Optional[float] = None  # queda do ativo: ≥ X% abaixo da máxima de N dias
    asset_drawdown_pct: float = 12.0
    combine: str = "any"                       # any (OU) | all (E) entre os componentes ligados
    hold_h: float = 0.0                        # o sinal só apaga depois de N h sem disparar (espera o regime virar)
    block_entries: bool = True                 # não entra com o detector ligado
    early_exit: bool = True                    # vende a posição quando o detector liga
    exit_detector: Optional[dict] = None       # detector PRÓPRIO da saída antecipada (campos de QuedaParams);
                                               # None = a saída usa o mesmo detector da entrada

    def with_(self, **changes) -> "QuedaParams":
        return replace(self, **changes)

    @property
    def enabled(self) -> bool:
        return any(value is not None for value in (self.btc_ema_h, self.btc_drawdown_days, self.breadth_ema_h,
                                                    self.asset_ema_h, self.asset_drawdown_days))

    @property
    def active(self) -> bool:
        return self.enabled or bool(self.exit_detector)


SEM_QUEDA = QuedaParams()


# ======================================================================================== dados
def candle_path(universe: str, coin: str, timeframe: str) -> str:
    return os.path.join(ROOT, "data", universe, f"{coin}USDT_{timeframe}.csv.gz")


def read_candles(universe: str, coin: str, timeframe: str) -> pandas.DataFrame:
    frame = pandas.read_csv(candle_path(universe, coin, timeframe))
    return frame.sort_values("open_time").drop_duplicates("open_time").reset_index(drop=True)


def resample_hourly(hourly: pandas.DataFrame, hours: int) -> pandas.DataFrame:
    """Agrega velas de 1h em velas de N h alinhadas a 00:00 UTC; só blocos completos (vela fechada)."""
    bucket_ms = hours * HOUR_MS
    grouped = hourly.assign(bucket=hourly["open_time"] // bucket_ms * bucket_ms).groupby("bucket")
    aggregated = grouped.agg(open=("open", "first"), high=("high", "max"), low=("low", "min"),
                             close=("close", "last"), volume=("volume", "sum"), count=("open", "size"))
    aggregated = aggregated[aggregated["count"] == hours].drop(columns="count")
    return aggregated.reset_index().rename(columns={"bucket": "open_time"})


@dataclass
class Universe:
    name: str
    symbols: list                 # ["ADAUSDT", ...]
    features: dict                # símbolo → engine.Features
    hour_open_time: numpy.ndarray  # grade comum de 1h
    hourly_close: numpy.ndarray   # [moeda, hora] (NaN = sem dado)
    hourly_high: numpy.ndarray
    btc_close: numpy.ndarray      # [hora] BTC (de data/sim em todos os universos: é o termômetro do mercado)
    btc_high: numpy.ndarray


def build_universe(universe: str) -> Universe:
    coins = UNIVERSES[universe]
    btc_daily = read_candles("sim", "BTC", "1d")
    btc_hourly = read_candles("sim", "BTC", "1h")
    features = {}
    hourly_frames = {}
    for coin in coins:
        hourly = read_candles(universe, coin, "1h")
        four_hour_path = candle_path(universe, coin, "4h")
        four_hour = read_candles(universe, coin, "4h") if os.path.exists(four_hour_path) else resample_hourly(hourly, 4)
        features[f"{coin}USDT"] = engine.build_features(f"{coin}USDT", read_candles(universe, coin, "15m"), hourly,
                                                        four_hour, read_candles(universe, coin, "1d"), btc_daily)
        hourly_frames[coin] = hourly
    first_ms = min(int(frame.open_time.iloc[0]) for frame in hourly_frames.values())
    last_ms = max(int(frame.open_time.iloc[-1]) for frame in hourly_frames.values())
    hour_open_time = numpy.arange(first_ms, last_ms + 1, HOUR_MS, dtype=numpy.int64)
    hourly_close = numpy.full((len(coins), len(hour_open_time)), numpy.nan)
    hourly_high = numpy.full_like(hourly_close, numpy.nan)
    for coin_index, coin in enumerate(coins):
        frame = hourly_frames[coin]
        positions = ((frame.open_time.to_numpy() - first_ms) // HOUR_MS).astype(int)
        hourly_close[coin_index, positions] = frame["close"].to_numpy(dtype=float)
        hourly_high[coin_index, positions] = frame["high"].to_numpy(dtype=float)
    btc_close = numpy.full(len(hour_open_time), numpy.nan)
    btc_high = numpy.full(len(hour_open_time), numpy.nan)
    btc_positions = (btc_hourly.open_time.to_numpy() - first_ms) // HOUR_MS
    inside = (btc_positions >= 0) & (btc_positions < len(hour_open_time))
    btc_close[btc_positions[inside].astype(int)] = btc_hourly["close"].to_numpy(dtype=float)[inside]
    btc_high[btc_positions[inside].astype(int)] = btc_hourly["high"].to_numpy(dtype=float)[inside]
    return Universe(universe, [f"{coin}USDT" for coin in coins], features, hour_open_time, hourly_close, hourly_high,
                    btc_close, btc_high)


LOADED_UNIVERSES = {}


def load_universe(universe: str) -> Universe:
    if universe not in LOADED_UNIVERSES:
        os.makedirs(CACHE_DIR, exist_ok=True)
        cache_path = os.path.join(CACHE_DIR, f"universo_{universe}.pkl")
        if os.path.exists(cache_path):
            with open(cache_path, "rb") as handle:
                LOADED_UNIVERSES[universe] = Universe(**pickle.load(handle))
        else:
            built = build_universe(universe)
            with open(cache_path, "wb") as handle:   # dict (não a classe) para o cache valer rodando como __main__ ou import
                pickle.dump(dict(vars(built)), handle, protocol=pickle.HIGHEST_PROTOCOL)
            LOADED_UNIVERSES[universe] = built
    return LOADED_UNIVERSES[universe]


# ============================================================================ detector (cálculo)
def exponential_average(values: numpy.ndarray, span_hours: int) -> numpy.ndarray:
    frame = pandas.DataFrame(numpy.atleast_2d(values).T)
    return frame.ffill().ewm(span=span_hours, adjust=False, min_periods=span_hours).mean().to_numpy().T


def rolling_max_hours(values: numpy.ndarray, hours: int) -> numpy.ndarray:
    frame = pandas.DataFrame(numpy.atleast_2d(values).T)
    return frame.rolling(hours, min_periods=max(1, hours // 2)).max().to_numpy().T


def filled(values: numpy.ndarray) -> numpy.ndarray:
    return pandas.DataFrame(numpy.atleast_2d(values).T).ffill().to_numpy().T


def hourly_components(universe: Universe, queda: QuedaParams) -> tuple:
    """(lista de componentes de mercado [hora], lista de componentes por ativo [moeda, hora]); True = queda."""
    market_components, asset_components = [], []
    coin_count = len(universe.symbols)
    with numpy.errstate(invalid="ignore"):
        btc_close = filled(universe.btc_close)[0]
        if queda.btc_ema_h is not None:
            btc_ema = exponential_average(universe.btc_close, queda.btc_ema_h)[0]
            market_components.append(btc_close < btc_ema * (1 - queda.btc_ema_margin_pct / 100))
        if queda.btc_drawdown_days is not None:
            btc_peak = rolling_max_hours(universe.btc_high, int(queda.btc_drawdown_days * 24))[0]
            market_components.append(btc_close <= btc_peak * (1 - queda.btc_drawdown_pct / 100))
        if queda.breadth_ema_h is not None:
            coin_ema = exponential_average(universe.hourly_close, queda.breadth_ema_h)
            valid = numpy.isfinite(coin_ema) & numpy.isfinite(universe.hourly_close)
            below = (universe.hourly_close < coin_ema) & valid
            fraction = below.sum(axis=0) / numpy.maximum(valid.sum(axis=0), 1)
            market_components.append((fraction >= queda.breadth_min_frac) & (valid.sum(axis=0) >= max(3, coin_count // 2)))
        coin_close = filled(universe.hourly_close)
        if queda.asset_ema_h is not None:
            coin_ema = exponential_average(universe.hourly_close, queda.asset_ema_h)
            asset_components.append(coin_close < coin_ema * (1 - queda.asset_ema_margin_pct / 100))
        if queda.asset_drawdown_days is not None:
            coin_peak = rolling_max_hours(universe.hourly_high, int(queda.asset_drawdown_days * 24))
            asset_components.append(coin_close <= coin_peak * (1 - queda.asset_drawdown_pct / 100))
    return market_components, asset_components


def detector_flags(universe: Universe, queda: QuedaParams) -> dict:
    """Símbolo → máscara booleana alinhada às velas de 15m do símbolo (True = modo queda ligado)."""
    if not queda.enabled:
        return {symbol: None for symbol in universe.symbols}
    market_components, asset_components = hourly_components(universe, queda)
    coin_count, hour_count = len(universe.symbols), len(universe.hour_open_time)
    components = [numpy.broadcast_to(component, (coin_count, hour_count)) for component in market_components]
    components += asset_components
    if queda.combine == "all":
        combined = numpy.logical_and.reduce(components)
    elif queda.combine == "any":
        combined = numpy.logical_or.reduce(components)
    else:
        raise ValueError(queda.combine)
    if queda.hold_h > 0:
        combined = rolling_max_hours(combined.astype(float), int(queda.hold_h) + 1) > 0
    hour_close_time = universe.hour_open_time + HOUR_MS
    flags = {}
    for coin_index, symbol in enumerate(universe.symbols):
        features = universe.features[symbol]
        decision_time = features.open_time + BAR_MS
        hour_index = numpy.searchsorted(hour_close_time, decision_time, side="right") - 1
        aligned = numpy.zeros(len(decision_time), dtype=bool)
        valid = hour_index >= 0
        aligned[valid] = combined[coin_index, hour_index[valid]]
        flags[symbol] = aligned
    return flags


# ============================================================================== preparação
@dataclass
class Prepared:
    params: engine.Params
    queda: QuedaParams
    universe: Universe
    symbols: list
    grid: numpy.ndarray
    candidates: numpy.ndarray     # [moeda, vela da grade]
    scores: numpy.ndarray
    local_index: numpy.ndarray
    any_candidate: numpy.ndarray
    day_of: numpy.ndarray
    stops: dict
    exit_flags: dict


def prepare(universe: Universe, params: engine.Params, queda: QuedaParams) -> Prepared:
    symbols = list(universe.symbols)
    flags = detector_flags(universe, queda)
    if queda.exit_detector:
        exit_source = detector_flags(universe, QuedaParams(**{**queda.exit_detector, "exit_detector": None}))
    else:
        exit_source = flags
    grid = numpy.unique(numpy.concatenate([universe.features[symbol].open_time for symbol in symbols]))
    grid_length = len(grid)
    candidates = numpy.zeros((len(symbols), grid_length), bool)
    scores = numpy.full((len(symbols), grid_length), -numpy.inf)
    local_index = numpy.full((len(symbols), grid_length), -1, numpy.int64)
    stops, exit_flags = {}, {}
    for symbol_position, symbol in enumerate(symbols):
        features = universe.features[symbol]
        mask = engine.entry_mask(features, params)
        if flags[symbol] is not None and queda.block_entries:
            mask = mask & ~flags[symbol]
        positions = numpy.searchsorted(grid, features.open_time)
        candidates[symbol_position, positions] = mask
        scores[symbol_position, positions] = engine.oracle_score(features, params)
        local_index[symbol_position, positions] = numpy.arange(len(features.open_time))
        stops[symbol] = engine.stop_pct(features, params)
        exit_flags[symbol] = exit_source[symbol] if (exit_source[symbol] is not None and queda.early_exit) else None
    any_candidate = numpy.flatnonzero(candidates.any(axis=0))
    day_of = (grid + BAR_MS + engine.DAY_OFFSET_MS) // DAY_MS
    return Prepared(params, queda, universe, symbols, grid, candidates, scores, local_index, any_candidate, day_of,
                    stops, exit_flags)


# ================================================================================ janela
def run_window(prepared: Prepared, start_ms: int, end_ms: int, initial_usdt: float = INITIAL_BALANCE_USDT,
               min_free_to_open: Optional[float] = MIN_FREE_TO_OPEN_USDT, keep_trades: bool = False) -> dict:
    """Uma janela do zero: mesma lógica de carteira do ``engine.run`` (uma posição por vez, all-in 99%, maior score,
    limites diários), com fim de janela marcado a mercado, ordem mínima de 5 USDT e veto de saldo baixo."""
    params = prepared.params
    grid = prepared.grid
    grid_low = int(numpy.searchsorted(grid, start_ms))
    grid_high = int(numpy.searchsorted(grid, end_ms))
    exchange = MockExchange.with_balance(initial_usdt, fee_rate=params.fee, slippage=params.slippage)
    sell_factor = (1 - params.slippage) * (1 - params.fee)
    trades = []
    fees_usdt = 0.0
    held_ms = 0
    early_exits = 0
    equity, peak_equity, max_drawdown = initial_usdt, initial_usdt, 0.0
    current_day, day_trades, day_pct = None, 0, 0.0
    cursor = grid_low
    blocked = False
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
        best_score = prepared.scores[best_row, grid_index]
        if params.score_min is not None and best_score < params.score_min:
            cursor = grid_index + max(1, params.veto_cooldown_bars)
            continue
        symbol = prepared.symbols[best_row]
        features = prepared.universe.features[symbol]
        signal_bar = int(prepared.local_index[best_row, grid_index])
        last_bar = int(numpy.searchsorted(features.open_time, end_ms)) - 1
        if signal_bar + 1 > last_bar:      # entrada cairia fora da janela
            cursor = grid_index + 1
            continue
        free_usdt = exchange.balance(exchange.quote_asset)
        if min_free_to_open is not None and free_usdt < min_free_to_open:
            blocked = True
            break
        stop_level = float(prepared.stops[symbol][signal_bar])
        legs, adverse_pct = engine.simulate_position(features, signal_bar, stop_level, params, last_bar=last_bar,
                                                     exit_flags=prepared.exit_flags[symbol])
        buy = exchange.buy_all_in(symbol, features.o[signal_bar + 1], int(features.open_time[signal_bar + 1]),
                                  fraction=ENTRY_FRACTION, reason="ENTRADA")
        fees_usdt += buy.fee * buy.price
        base_asset = symbol[: -len(exchange.quote_asset)]
        quantity = exchange.balance(base_asset)
        proceeds = 0.0
        exit_bar, reason = legs[-1][1], legs[-1][3]
        for leg_number, (fraction, leg_bar, leg_price, leg_reason) in enumerate(legs):
            leg_quantity = exchange.balance(base_asset) if leg_number == len(legs) - 1 else quantity * fraction
            if leg_reason == "FIM_JANELA":
                # marcação a mercado no close da última vela (taxa + slippage de saída; sem checar ordem mínima)
                gross = leg_quantity * leg_price * (1 - params.slippage)
                fees_usdt += gross * params.fee
                exchange.balances[base_asset] -= leg_quantity
                exchange.balances[exchange.quote_asset] += leg_quantity * leg_price * sell_factor
                proceeds += leg_quantity * leg_price * sell_factor
                continue
            try:
                sell = exchange.market_sell_qty(symbol, leg_quantity, leg_price, int(features.open_time[leg_bar]),
                                                reason=leg_reason)
                fees_usdt += sell.fee
                proceeds += sell.quote - sell.fee
            except InsufficientBalance:
                # posição < 5 USDT não pode ser vendida: fica presa até o fim da janela (marcada a mercado)
                final_price = features.c[last_bar]
                fees_usdt += leg_quantity * final_price * (1 - params.slippage) * params.fee
                exchange.balances[base_asset] -= leg_quantity
                exchange.balances[exchange.quote_asset] += leg_quantity * final_price * sell_factor
                proceeds += leg_quantity * final_price * sell_factor
                exit_bar, reason = last_bar, "PRESA"
                break
        net_pct = (proceeds / buy.quote - 1) * 100
        exit_price = sum(fraction * price for fraction, _bar, price, _why in legs) / sum(fraction for fraction, *_rest in legs)
        gross_pct = (exit_price - features.c[signal_bar]) / features.c[signal_bar] * 100
        entry_time = int(features.open_time[signal_bar + 1])
        exit_time = int(features.open_time[exit_bar]) + (BAR_MS if reason in ("FIM_JANELA", "PRESA") else 0)
        held_ms += max(0, exit_time - entry_time)
        early_exits += reason == "SAIDA_QUEDA"
        trough = equity * (1 + ENTRY_FRACTION * adverse_pct / 100)
        max_drawdown = max(max_drawdown, 1 - trough / peak_equity)
        equity = exchange.balance(exchange.quote_asset)
        peak_equity = max(peak_equity, equity)
        max_drawdown = max(max_drawdown, 1 - equity / peak_equity)
        if keep_trades:
            trades.append({"simbolo": symbol, "sinal": int(features.open_time[signal_bar]), "entrada": entry_time,
                           "saida": exit_time, "ret_pct": net_pct, "bruto_pct": gross_pct, "motivo": reason,
                           "mae_pct": adverse_pct, "stop_pct": stop_level, "sinal_indice": signal_bar,
                           "saida_indice": int(exit_bar)})
        else:
            trades.append(net_pct)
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
    window_ms = max(1, end_ms - start_ms)
    return {
        "final_usdt": final_usdt,
        "return_pct": (final_usdt / initial_usdt - 1) * 100,
        "trade_count": len(trades),
        "fees_usdt": fees_usdt,
        "pct_tempo_usdt": 100 * (1 - min(held_ms, window_ms) / window_ms),
        "saidas_queda": early_exits,
        "drawdown_pct": 100 * max_drawdown,
        "bloqueada": blocked or (min_free_to_open is not None and final_usdt < min_free_to_open),
        "trades": trades,
    }


# ============================================================================= janelas e ciclos
def date_to_ms(date_text: str) -> int:
    parsed = datetime.datetime.strptime(date_text[:10], "%Y-%m-%d").replace(tzinfo=datetime.timezone.utc)
    return int(parsed.timestamp() * 1000)


def ms_to_text(time_ms: int) -> str:
    return datetime.datetime.fromtimestamp(time_ms / 1000, tz=datetime.timezone.utc).strftime("%Y-%m-%d")


def data_end_ms(universe: Universe) -> int:
    return int(min(features.open_time[-1] for features in universe.features.values()) + BAR_MS)


def build_windows(universe: Universe, step_days: int = WINDOW_STEP_DAYS) -> list:
    """Calibração = janelas que terminam ≤ 2026-04-30; validação = começam ≥ 2026-04-30 (cortes do calibrador)."""
    calibration_end = date_to_ms(CALIBRATION_END)
    last_ms = data_end_ms(universe)
    windows = []
    window_start = date_to_ms(SIMULATION_START)
    while window_start + WINDOW_DAYS * DAY_MS <= last_ms:
        window_end = window_start + WINDOW_DAYS * DAY_MS
        if window_end <= calibration_end:
            windows.append(("calibracao", window_start, window_end))
        elif window_start >= calibration_end:
            windows.append(("validacao", window_start, window_end))
        window_start += step_days * DAY_MS
    return windows


def segment_bounds(universe: Universe) -> dict:
    return {"calibracao": (date_to_ms(SIMULATION_START), date_to_ms(CALIBRATION_END)),
            "validacao": (date_to_ms(CALIBRATION_END), data_end_ms(universe))}


def basket_window(universe: Universe, start_ms: int, end_ms: int, fee: float = 0.001, slippage: float = 0.0005) -> float:
    """Segurar a cesta igual-ponderada: compra no open da 1ª vela de 15m, vende no close da última (teórica:
    ignora a ordem mínima, que com 15 USDT em 10–11 moedas não deixaria montar a cesta)."""
    returns = []
    for features in universe.features.values():
        first = int(numpy.searchsorted(features.open_time, start_ms))
        last = int(numpy.searchsorted(features.open_time, end_ms)) - 1
        if first >= len(features.open_time) or last <= first or features.open_time[first] != start_ms:
            continue
        buy_price = features.o[first] * (1 + slippage)
        sell_value = features.c[last] * (1 - slippage) * (1 - fee)
        returns.append(sell_value * (1 - fee) / buy_price - 1)
    return 100 * float(numpy.mean(returns)) if returns else 0.0


def window_metrics(results: list) -> dict:
    if not results:
        return {}
    returns = numpy.array([result["return_pct"] for result in results])
    trades = numpy.array([result["trade_count"] for result in results])
    metrics = {
        "janelas": len(results),
        "pct_lucro3": 100 * float(numpy.mean(returns >= TARGET_RETURN_PCT)),
        "media_ret": float(numpy.mean(returns)),
        "mediana_ret": float(numpy.median(returns)),
        "pct_negativas": 100 * float(numpy.mean(returns < 0)),
        "pct_perda10": 100 * float(numpy.mean(returns < -10)),
        "pior_ret": float(returns.min()),
        "melhor_ret": float(returns.max()),
        "trades_por_janela": float(numpy.mean(trades)),
        "pct_sem_trade": 100 * float(numpy.mean(trades == 0)),
        "pct_tempo_usdt": float(numpy.mean([result.get("pct_tempo_usdt", 100.0) for result in results])),
        "taxas_usdt_por_janela": float(numpy.mean([result.get("fees_usdt", 0.0) for result in results])),
        "saidas_queda_por_janela": float(numpy.mean([result.get("saidas_queda", 0) for result in results])),
        "dd_medio": float(numpy.mean([result.get("drawdown_pct", 0.0) for result in results])),
    }
    metrics["passa_regua_c"] = bool(metrics["pct_lucro3"] >= GOOD_STRATEGY_THRESHOLD_PCT and metrics["media_ret"] > 0)
    return metrics


def run_cycles(window_runner, bounds: tuple, offset_days: int, initial_usdt: float = INITIAL_BALANCE_USDT) -> dict:
    """Ciclos de 10 d seguidos carregando o saldo. ``window_runner(start, end, saldo)`` → dict de ``run_window``."""
    segment_start, segment_end = bounds
    cycle_start = segment_start + offset_days * DAY_MS
    balance, peak, max_drawdown = initial_usdt, initial_usdt, 0.0
    cycles, wins, blocked_after = 0, 0, None
    returns = []
    while cycle_start + WINDOW_DAYS * DAY_MS <= segment_end:
        cycle_end = cycle_start + WINDOW_DAYS * DAY_MS
        cycles += 1
        if balance < MIN_FREE_TO_OPEN_USDT:
            if blocked_after is None:
                blocked_after = cycles - 1
            returns.append(0.0)
            cycle_start = cycle_end
            continue
        result = window_runner(cycle_start, cycle_end, balance)
        # queda do pico: o drawdown intra-ciclo é medido sobre o saldo de início do ciclo
        intra_trough = balance * (1 - result.get("drawdown_pct", 0.0) / 100)
        max_drawdown = max(max_drawdown, 1 - intra_trough / peak)
        balance = result["final_usdt"]
        peak = max(peak, balance)
        max_drawdown = max(max_drawdown, 1 - balance / peak)
        returns.append(result["return_pct"])
        wins += result["return_pct"] >= TARGET_RETURN_PCT
        cycle_start = cycle_end
    return {"saldo_final": balance, "ciclos": cycles, "ciclos_ate_bloquear": blocked_after,
            "dd_max": 100 * max_drawdown, "pct_ciclos_lucro3": 100 * wins / max(cycles, 1),
            "media_ret_ciclo": float(numpy.mean(returns)) if returns else 0.0}


def cycle_summary(per_offset: dict) -> dict:
    finals = [result["saldo_final"] for result in per_offset.values()]
    blocked = [result["ciclos_ate_bloquear"] for result in per_offset.values()]
    return {
        "saldos_finais": finals,
        "saldo_mediano": float(numpy.median(finals)),
        "saldo_min": float(min(finals)),
        "saldo_max": float(max(finals)),
        "quantidade": [result["ciclos"] for result in per_offset.values()],
        "bloqueou_apos": blocked,
        "dd_max": float(max(result["dd_max"] for result in per_offset.values())),
        "pct_ciclos_lucro3": float(numpy.mean([result["pct_ciclos_lucro3"] for result in per_offset.values()])),
        "passa_regua_ciclos": bool(all(final > INITIAL_BALANCE_USDT for final in finals)),
    }


def evaluate(universe_name: str, params: engine.Params, queda: QuedaParams, segments=("calibracao",),
             keep_windows: bool = False) -> dict:
    universe = load_universe(universe_name)
    prepared = prepare(universe, params, queda)
    summary = {"universo": UNIVERSE_LABELS[universe_name], "params": params.name, "queda": queda.name}
    bounds = segment_bounds(universe)
    for segment in segments:
        results, rows = [], []
        for window_segment, start_ms, end_ms in build_windows(universe):
            if window_segment != segment:
                continue
            result = run_window(prepared, start_ms, end_ms)
            results.append(result)
            if keep_windows:
                rows.append({"inicio": ms_to_text(start_ms), **{key: value for key, value in result.items() if key != "trades"}})
        for metric, value in window_metrics(results).items():
            summary[f"{segment}_{metric}"] = value
        cycles = {offset: run_cycles(lambda start, end, balance: run_window(prepared, start, end, balance),
                                     bounds[segment], offset) for offset in CYCLE_OFFSETS_DAYS}
        for metric, value in cycle_summary(cycles).items():
            summary[f"{segment}_ciclos_{metric}"] = value
        if keep_windows:
            summary[f"{segment}_janelas_detalhe"] = rows
    return summary


def evaluate_references(universe_name: str, segments=("calibracao",)) -> dict:
    """Segurar a cesta e ficar em USDT (a profit_gain atual entra como variante 'sem modo queda')."""
    universe = load_universe(universe_name)
    bounds = segment_bounds(universe)
    output = {}
    for segment in segments:
        basket_results = []
        for window_segment, start_ms, end_ms in build_windows(universe):
            if window_segment != segment:
                continue
            basket_return = basket_window(universe, start_ms, end_ms)
            basket_results.append({"return_pct": basket_return, "trade_count": 1, "pct_tempo_usdt": 0.0,
                                   "fees_usdt": INITIAL_BALANCE_USDT * 0.002, "drawdown_pct": 0.0})
        basket = {f"{segment}_{metric}": value for metric, value in window_metrics(basket_results).items()}

        def basket_runner(start_ms, end_ms, balance):
            cycle_return = basket_window(universe, start_ms, end_ms)
            return {"final_usdt": balance * (1 + cycle_return / 100), "return_pct": cycle_return, "drawdown_pct": 0.0}

        cycles = {offset: run_cycles(basket_runner, bounds[segment], offset) for offset in CYCLE_OFFSETS_DAYS}
        basket.update({f"{segment}_ciclos_{metric}": value for metric, value in cycle_summary(cycles).items()})
        output.setdefault("cesta", {}).update(basket)
        usdt_results = [{"return_pct": 0.0, "trade_count": 0, "pct_tempo_usdt": 100.0, "fees_usdt": 0.0}
                        for _index in basket_results]
        usdt = {f"{segment}_{metric}": value for metric, value in window_metrics(usdt_results).items()}
        usdt_cycles = {offset: run_cycles(lambda start, end, balance: {"final_usdt": balance, "return_pct": 0.0},
                                          bounds[segment], offset) for offset in CYCLE_OFFSETS_DAYS}
        usdt.update({f"{segment}_ciclos_{metric}": value for metric, value in cycle_summary(usdt_cycles).items()})
        output.setdefault("usdt", {}).update(usdt)
    for name in output:
        output[name].update({"universo": UNIVERSE_LABELS[universe_name], "params": name, "queda": "—"})
    return output


# ======================================================================================== utilidades
def track(*arguments):
    try:
        subprocess.run([sys.executable, os.path.join(ROOT, "devpanel", "track.py"), *arguments], cwd=ROOT, timeout=40,
                       capture_output=True)
    except Exception:
        pass


def evaluate_job(job: tuple) -> dict:
    universe_name, params_dict, queda_dict, segments = job
    params = engine.Params(**params_dict)
    queda = QuedaParams(**queda_dict)
    started = time.time()
    summary = evaluate(universe_name, params, queda, segments)
    summary["segundos"] = round(time.time() - started, 1)
    summary["queda_params"] = queda_dict
    summary["profit_gain_params"] = {key: value for key, value in params_dict.items()
                                     if value != getattr(engine.BASELINE, key)}
    return summary


def run_jobs(jobs: list, processes: int = 4) -> list:
    for universe_name in sorted({job[0] for job in jobs}):
        load_universe(universe_name)    # monta o cache antes de abrir os processos
    if processes <= 1 or len(jobs) == 1:
        return [evaluate_job(job) for job in jobs]
    with multiprocessing.get_context("spawn").Pool(processes) as pool:
        return pool.map(evaluate_job, jobs, chunksize=1)


def number(value, digits=1, signed=False):
    if value is None or (isinstance(value, float) and not numpy.isfinite(value)):
        return "—"
    return f"{value:+.{digits}f}" if signed else f"{value:.{digits}f}"


def table_rows(summaries: list, segment: str) -> list:
    header = ("| Variante | Universo | +3% (% jan.) | Média/jan. | Mediana | Perda > 10% | Trades/jan. | Tempo em USDT | "
              "Taxas/jan. (USDT) | Saídas queda/jan. | Régua C | Ciclos: saldo final 0/3/6 d (USDT) | Bloqueou após | "
              "DD máx. | Ciclos +3% | Régua ciclos |")
    lines = [header, "|" + "---|" * 16]
    for summary in summaries:
        prefix = f"{segment}_"
        if f"{prefix}pct_lucro3" not in summary:
            continue
        finals = " / ".join(f"{final:.2f}" for final in summary[f"{prefix}ciclos_saldos_finais"])
        blocked = list(summary[f"{prefix}ciclos_bloqueou_apos"])
        blocked_text = "não" if all(value is None for value in blocked) else " / ".join("—" if value is None else str(value) for value in blocked)
        name = summary["params"] if summary["queda"] in ("—", SEM_QUEDA.name) else summary["queda"]
        if summary["queda"] == SEM_QUEDA.name:
            name = "REF profit_gain atual (sem modo queda)"
        elif summary["queda"] == "—":
            name = {"cesta": "REF segurar a cesta", "usdt": "REF ficar em USDT"}[summary["params"]]
        lines.append(
            f"| {name} | {summary['universo']} | {number(summary[prefix + 'pct_lucro3'])}% | "
            f"{number(summary[prefix + 'media_ret'], 2, True)}% | {number(summary[prefix + 'mediana_ret'], 2, True)}% | "
            f"{number(summary[prefix + 'pct_perda10'])}% | {number(summary[prefix + 'trades_por_janela'], 2)} | "
            f"{number(summary[prefix + 'pct_tempo_usdt'])}% | {number(summary[prefix + 'taxas_usdt_por_janela'], 3)} | "
            f"{number(summary[prefix + 'saidas_queda_por_janela'], 2)} | {'PASSA' if summary[prefix + 'passa_regua_c'] else 'não'} | "
            f"{finals} | {blocked_text} | {number(summary[prefix + 'ciclos_dd_max'])}% | "
            f"{number(summary[prefix + 'ciclos_pct_ciclos_lucro3'])}% | {'PASSA' if summary[prefix + 'ciclos_passa_regua_ciclos'] else 'não'} |")
    return lines


# ============================================================================== variantes
def base_variants() -> dict:
    return {SEM_QUEDA.name: SEM_QUEDA}


def load_round_variants(round_number: int) -> dict:
    from simulation import modo_queda_variantes
    variants = modo_queda_variantes.VARIANTES_RODADA[round_number]
    return {variant.name: variant for variant in variants}


# ======================================================================================== modos
def mode_check(arguments):
    """Com o modo queda desligado e janela = período inteiro (saldo grande, sem veto), o runner tem de reproduzir
    os trades do ``engine.run`` (só o último pode diferir: aqui ele fecha no fim da janela)."""
    universe = load_universe("sim")
    start_ms, end_ms = date_to_ms(SIMULATION_START), date_to_ms(CALIBRATION_END)
    for params in (PROFIT_GAIN_ATUAL, engine.BASELINE, PROFIT_GAIN_ATUAL.with_(check="close")):
        reference = engine.run(params, universe.features, start_ms, end_ms, initial=1_000_000.0)
        prepared = prepare(universe, params, SEM_QUEDA)
        mine = run_window(prepared, start_ms, end_ms, initial_usdt=1_000_000.0, min_free_to_open=None, keep_trades=True)
        compared = min(len(reference), len(mine["trades"])) - 1
        mismatches = 0
        for reference_trade, my_trade in zip(reference[:compared], mine["trades"][:compared]):
            same = (reference_trade.symbol == my_trade["simbolo"] and reference_trade.entry_ts == my_trade["entrada"]
                    and abs(reference_trade.ret_pct - my_trade["ret_pct"]) < 1e-9 and reference_trade.reason == my_trade["motivo"])
            mismatches += not same
        print(f"{params.name:28s} engine.run {len(reference)} trades · runner {len(mine['trades'])} · "
              f"divergências nos {compared} primeiros: {mismatches}", flush=True)
        if mismatches:
            raise SystemExit("runner diverge do engine.run")


def mode_diagnose(arguments):
    """Trades da profit_gain atual na CALIBRAÇÃO (orig, run contínuo) × estado de cada componente do detector."""
    universe = load_universe(arguments.universo)
    start_ms, end_ms = date_to_ms(SIMULATION_START), date_to_ms(CALIBRATION_END)
    prepared = prepare(universe, PROFIT_GAIN_ATUAL, SEM_QUEDA)
    trades = run_window(prepared, start_ms, end_ms, initial_usdt=1_000_000.0, min_free_to_open=None, keep_trades=True)["trades"]
    frame = pandas.DataFrame(trades)
    hour_close_time = universe.hour_open_time + HOUR_MS
    signal_hours = numpy.searchsorted(hour_close_time, frame["sinal"].to_numpy() + BAR_MS, side="right") - 1
    coin_rows = numpy.array([universe.symbols.index(symbol) for symbol in frame["simbolo"]])
    columns = {}
    with numpy.errstate(invalid="ignore", divide="ignore"):
        btc_close = filled(universe.btc_close)[0]
        for span in (24, 72, 168, 336):
            btc_ema = exponential_average(universe.btc_close, span)[0]
            columns[f"btc_dist_ema{span}h"] = (btc_close / btc_ema - 1)[signal_hours] * 100
            coin_ema = exponential_average(universe.hourly_close, span)
            valid = numpy.isfinite(coin_ema) & numpy.isfinite(universe.hourly_close)
            fraction = ((universe.hourly_close < coin_ema) & valid).sum(axis=0) / numpy.maximum(valid.sum(axis=0), 1)
            columns[f"amplitude_abaixo_ema{span}h"] = fraction[signal_hours]
            columns[f"ativo_dist_ema{span}h"] = (filled(universe.hourly_close) / coin_ema - 1)[coin_rows, signal_hours] * 100
        for days in (3, 7, 14, 30):
            btc_peak = rolling_max_hours(universe.btc_high, days * 24)[0]
            columns[f"btc_queda_max{days}d"] = (1 - btc_close / btc_peak)[signal_hours] * 100
            coin_peak = rolling_max_hours(universe.hourly_high, days * 24)
            columns[f"ativo_queda_max{days}d"] = (1 - filled(universe.hourly_close) / coin_peak)[coin_rows, signal_hours] * 100
    for name, values in columns.items():
        frame[name] = values
    output_path = os.path.join(REPORTS_DIR, f"tese-queda-001-diagnostico-{UNIVERSE_LABELS[arguments.universo]}.csv")
    frame.to_csv(output_path, index=False, float_format="%.4f")
    print(f"{len(frame)} trades na calibração; média líquida {frame.ret_pct.mean():+.3f}%/trade; "
          f"acerto {100 * (frame.ret_pct > 0).mean():.1f}%; motivos {frame.motivo.value_counts().to_dict()}")
    print("\nQuartis de cada componente → média líquida por trade (%) e nº de trades (Q1 = menor valor)")
    for name in columns:
        quartiles = pandas.qcut(frame[name], 4, duplicates="drop")
        grouped = frame.groupby(quartiles, observed=True)["ret_pct"].agg(["mean", "count"])
        cells = " · ".join(f"{interval}: {row['mean']:+.2f} ({int(row['count'])})" for interval, row in grouped.iterrows())
        print(f"{name:26s} {cells}")
    print("CSV:", output_path)


def mode_calibrate(arguments):
    variants = {**base_variants(), **load_round_variants(arguments.rodada)}
    track("agent", "ag-estrategista", "--status", "active", "--task", "T-132", "--step",
          f"rodada {arguments.rodada}: {len(variants)} variantes do modo queda na calibração ({arguments.universo})")
    params = PROFIT_GAIN_ATUAL
    jobs = [(arguments.universo, asdict(params), asdict(variant), ("calibracao",)) for variant in variants.values()]
    summaries = run_jobs(jobs, arguments.processos)
    references = evaluate_references(arguments.universo, ("calibracao",))
    output_path = os.path.join(REPORTS_DIR, f"tese-queda-001-rodada{arguments.rodada}-{UNIVERSE_LABELS[arguments.universo]}.csv")
    rows = []
    for summary in summaries + list(references.values()):
        rows.append({key: (json.dumps(value, ensure_ascii=False) if isinstance(value, (dict, list)) else value)
                     for key, value in summary.items()})
    pandas.DataFrame(rows).to_csv(output_path, index=False, float_format="%.4f")
    ordered = sorted(summaries, key=lambda summary: -numpy.median(summary["calibracao_ciclos_saldos_finais"]))
    for line in table_rows(ordered + list(references.values()), "calibracao"):
        print(line)
    print("CSV:", output_path)


def mode_freeze(arguments):
    if os.path.exists(FROZEN_PATH) and not arguments.sobrescrever:
        raise SystemExit(f"{FROZEN_PATH} já existe (lista congelada não se reescreve)")
    chosen = {}
    for round_number in arguments.rodadas:
        for name, variant in load_round_variants(round_number).items():
            if name in arguments.nomes:
                chosen[name] = asdict(variant)
    missing = set(arguments.nomes) - set(chosen)
    if missing:
        raise SystemExit(f"não encontradas: {missing}")
    document = {"congeladoEm": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
                "regra": "escolhidas só pela calibração do universo original, antes de rodar qualquer janela de validação",
                "profit_gain_params": {key: value for key, value in asdict(PROFIT_GAIN_ATUAL).items()
                                       if value != getattr(engine.BASELINE, key)},
                "justificativa": arguments.justificativa,
                "candidatas": chosen}
    with open(FROZEN_PATH, "w", encoding="utf-8") as handle:
        json.dump(document, handle, ensure_ascii=False, indent=2)
    print("congeladas:", list(chosen), "→", FROZEN_PATH)


def mode_validate(arguments):
    with open(FROZEN_PATH, encoding="utf-8") as handle:
        frozen = json.load(handle)
    variants = {SEM_QUEDA.name: asdict(SEM_QUEDA), **frozen["candidatas"]}
    track("agent", "ag-estrategista", "--status", "active", "--task", "T-132", "--step",
          f"validação: {len(variants) - 1} congeladas × 3 universos")
    jobs = [(universe_name, asdict(PROFIT_GAIN_ATUAL), variant, ("calibracao", "validacao"))
            for universe_name in arguments.universos for variant in variants.values()]
    summaries = run_jobs(jobs, arguments.processos)
    references = []
    for universe_name in arguments.universos:
        references.extend(evaluate_references(universe_name, ("calibracao", "validacao")).values())
    output_path = os.path.join(REPORTS_DIR, "tese-queda-001-validacao.csv")
    rows = [{key: (json.dumps(value, ensure_ascii=False) if isinstance(value, (dict, list)) else value)
             for key, value in summary.items()} for summary in summaries + references]
    pandas.DataFrame(rows).to_csv(output_path, index=False, float_format="%.4f")
    with open(os.path.join(CACHE_DIR, "validacao.pkl"), "wb") as handle:
        pickle.dump(summaries + references, handle)
    for segment in ("calibracao", "validacao"):
        print(f"\n### {segment}")
        for universe_name in arguments.universos:
            label = UNIVERSE_LABELS[universe_name]
            selected = [summary for summary in summaries + references if summary["universo"] == label]
            for line in table_rows(selected, segment):
                print(line)
    print("CSV:", output_path)


def frozen_variants() -> dict:
    with open(FROZEN_PATH, encoding="utf-8") as handle:
        frozen = json.load(handle)
    return {SEM_QUEDA.name: SEM_QUEDA, **{name: QuedaParams(**values) for name, values in frozen["candidatas"].items()}}


def mode_extras(arguments):
    """Números de apoio do relatório (depois da validação): incerteza, ciclos no período inteiro, concentração por
    moeda, estresse de execução e a distribuição de janelas de 30 d da profit_gain atual."""
    variants = frozen_variants()
    focus = [name for name in variants if name.startswith(("sem modo", "D1", "R2h", "R2i"))]
    print("## Incerteza: média por janela ± 2 erros-padrão usando só janelas que não se sobrepõem (passo 10 d)")
    for universe_name in UNIVERSES:
        universe = load_universe(universe_name)
        for name in focus:
            prepared = prepare(universe, PROFIT_GAIN_ATUAL, variants[name])
            cells = []
            for segment in ("calibracao", "validacao"):
                returns = [run_window(prepared, start_ms, end_ms)["return_pct"]
                           for window_segment, start_ms, end_ms in build_windows(universe, step_days=WINDOW_DAYS)
                           if window_segment == segment]
                error = numpy.std(returns, ddof=1) / numpy.sqrt(len(returns))
                cells.append(f"{segment} {numpy.mean(returns):+.2f}% ± {2 * error:.2f} (n={len(returns)})")
            print(f"{UNIVERSE_LABELS[universe_name]:5s} {name[:48]:48s} " + " · ".join(cells))
    print("\n## Ciclos no período inteiro (15/07/2024 → 12/11/2026, 15 USDT, sem recomeçar na validação)")
    for universe_name in UNIVERSES:
        universe = load_universe(universe_name)
        bounds = (date_to_ms(SIMULATION_START), data_end_ms(universe))
        for name in focus:
            prepared = prepare(universe, PROFIT_GAIN_ATUAL, variants[name])
            per_offset = {offset: run_cycles(lambda start, end, balance: run_window(prepared, start, end, balance), bounds, offset)
                          for offset in CYCLE_OFFSETS_DAYS}
            summary = cycle_summary(per_offset)
            print(f"{UNIVERSE_LABELS[universe_name]:5s} {name[:48]:48s} saldo final {' / '.join(f'{final:.2f}' for final in summary['saldos_finais'])} "
                  f"· DD máx {summary['dd_max']:.1f}% · ciclos +3% {summary['pct_ciclos_lucro3']:.1f}% · {summary['quantidade'][0]} ciclos")

        def basket_runner(start_ms, end_ms, balance):
            cycle_return = basket_window(universe, start_ms, end_ms)
            return {"final_usdt": balance * (1 + cycle_return / 100), "return_pct": cycle_return, "drawdown_pct": 0.0}
        basket = cycle_summary({offset: run_cycles(basket_runner, bounds, offset) for offset in CYCLE_OFFSETS_DAYS})
        print(f"{UNIVERSE_LABELS[universe_name]:5s} {'REF segurar a cesta':48s} saldo final {' / '.join(f'{final:.2f}' for final in basket['saldos_finais'])}")
    print("\n## Concentração por moeda (orig, run contínuo, soma dos retornos líquidos por trade em %)")
    universe = load_universe("sim")
    for name in focus:
        prepared = prepare(universe, PROFIT_GAIN_ATUAL, variants[name])
        for segment, (start_ms, end_ms) in segment_bounds(universe).items():
            trades = pandas.DataFrame(run_window(prepared, start_ms, end_ms, initial_usdt=1_000_000.0, min_free_to_open=None,
                                                 keep_trades=True)["trades"])
            by_coin = trades.groupby("simbolo")["ret_pct"].sum().sort_values(ascending=False)
            top = " · ".join(f"{symbol[:-4]} {value:+.1f}" for symbol, value in by_coin.items())
            print(f"{name[:40]:40s} {segment:10s} {len(trades)} trades, soma {trades.ret_pct.sum():+.1f}: {top}")
    print("\n## Estresse de execução (orig): slippage 0,1%/lado e checagem só no fechamento da vela (latência do scout)")
    for label, params in (("slippage 0,1%", PROFIT_GAIN_ATUAL.with_(slippage=0.001)),
                          ("check=close", PROFIT_GAIN_ATUAL.with_(check="close"))):
        for name in focus:
            summary = evaluate("sim", params, variants[name], ("calibracao", "validacao"))
            print(f"{label:14s} {name[:48]:48s} calib média {summary['calibracao_media_ret']:+.2f}% ciclos "
                  f"{' / '.join(f'{final:.2f}' for final in summary['calibracao_ciclos_saldos_finais'])} · valid média "
                  f"{summary['validacao_media_ret']:+.2f}% ciclos {' / '.join(f'{final:.2f}' for final in summary['validacao_ciclos_saldos_finais'])}")
    print("\n## Janelas de 30 d da profit_gain atual (orig, passo 1 d, 15 USDT): o '+17% em 30 dias' é frequente?")
    prepared = prepare(universe, PROFIT_GAIN_ATUAL, SEM_QUEDA)
    start_ms, last_ms = date_to_ms(SIMULATION_START), data_end_ms(universe)
    returns = []
    while start_ms + 30 * DAY_MS <= last_ms:
        returns.append(run_window(prepared, start_ms, start_ms + 30 * DAY_MS)["return_pct"])
        start_ms += DAY_MS
    returns = numpy.array(returns)
    print(f"{len(returns)} janelas: mediana {numpy.median(returns):+.1f}% · melhor {returns.max():+.1f}% · ≥ +17% em "
          f"{100 * numpy.mean(returns >= 17):.1f}% · ≥ +10% em {100 * numpy.mean(returns >= 10):.1f}% · negativas {100 * numpy.mean(returns < 0):.0f}%")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    subparsers = parser.add_subparsers(dest="modo", required=True)
    subparsers.add_parser("conferir")
    diagnose_parser = subparsers.add_parser("diagnostico")
    diagnose_parser.add_argument("--universo", default="sim", choices=list(UNIVERSES))
    calibrate_parser = subparsers.add_parser("calibrar")
    calibrate_parser.add_argument("--rodada", type=int, required=True)
    calibrate_parser.add_argument("--universo", default="sim", choices=list(UNIVERSES))
    calibrate_parser.add_argument("--processos", type=int, default=4)
    freeze_parser = subparsers.add_parser("congelar")
    freeze_parser.add_argument("--rodadas", type=int, nargs="+", required=True)
    freeze_parser.add_argument("--nomes", nargs="+", required=True)
    freeze_parser.add_argument("--justificativa", default="")
    freeze_parser.add_argument("--sobrescrever", action="store_true")
    validate_parser = subparsers.add_parser("validar")
    validate_parser.add_argument("--universos", nargs="+", default=list(UNIVERSES), choices=list(UNIVERSES))
    validate_parser.add_argument("--processos", type=int, default=4)
    subparsers.add_parser("extras")
    arguments = parser.parse_args()
    {"conferir": mode_check, "diagnostico": mode_diagnose, "calibrar": mode_calibrate, "congelar": mode_freeze,
     "validar": mode_validate, "extras": mode_extras}[arguments.modo](arguments)


if __name__ == "__main__":
    main()
