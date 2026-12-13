"""E11 / T-141 (ag-momentum): rotação por momentum entre moedas + filtro de regime, meta 11 → 13/14/15 em 25 dias.

Simulador próprio, em velas de 1h, independente do ``engine`` do bot:

* **Decisão em vela FECHADA, execução na abertura da próxima** (+ slippage 0,05%, taxa 0,1% por lado).
* **Stop intravela no pior caso** (ordem O→L→H→C): o stop (trailing por ATR e piso de perda da janela) é testado
  contra a abertura e a mínima ANTES de a máxima contar para a meta; se o stop dispara na vela, a meta dessa vela
  não conta (só a venda realizada ≥ M conta, como em ``objetivo_25d``).
* **Meta (trava):** toque = a máxima passa o preço que leva a equity a M com folga de 0,05%; vende em
  max(abertura, preço-alvo) e para. Antes do primeiro toque, as trajetórias com e sem trava são idênticas, então uma
  rodada sem trava mede as três metas (exceto variantes com "aperto perto da meta", que rodam uma vez por meta).
* **Equity** = USDT + posição × preço × (1 − slippage) × (1 − taxa) (valor de liquidação).
* Ordem mínima de compra 5 USDT; spot, sem alavancagem, sem short; 99% do saldo por entrada (como o bot).
* **Sem lookahead:** todo indicador em [moeda, hora] usa só velas com fechamento ≤ fechamento da hora; médias
  diárias usam só dias completos. ``tests/test_pesquisa_momentum.py`` prova truncando os dados.

Janelas e cortes iguais a ``simulation.objetivo_25d`` (1 por dia, 25 d, início 00:00 UTC desde 2024-07-15;
calibração = terminam ≤ 2026-04-30; validação = começam ≥ 2026-05-01).

    python -m simulation.pesquisa.momentum sanidade
    python -m simulation.pesquisa.momentum calibrar --rodada 1
    python -m simulation.pesquisa.momentum congelar --nomes A B C --justificativa "..."
    python -m simulation.pesquisa.momentum validar
"""
from __future__ import annotations

import argparse
import datetime
import json
import math
import multiprocessing
import os
import pickle
import time
from dataclasses import dataclass, field
from typing import Optional

import numpy
import pandas

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
REPORTS_DIR = os.path.join(ROOT, "simulation", "reports")
CACHE_DIR = os.path.join("D:" + os.sep, "binance_trade_work", "tmp", "e11_momentum")
FROZEN_PATH = os.path.join(REPORTS_DIR, "e11-momentum-congeladas.json")

UNIVERSES = {
    "sim": ["ADA", "AVAX", "BNB", "BTC", "DOGE", "ETH", "LINK", "POL", "SOL", "TRUMP", "XRP"],
    "sim2": ["LTC", "DOT", "NEAR", "ATOM", "UNI", "FIL", "APT", "ARB", "OP", "INJ"],
    "sim3": ["SUI", "AAVE", "BCH", "ETC", "HBAR", "TRX", "XLM", "PEPE", "WLD", "TIA"],
}
HOUR_MS = 3_600_000
DAY_MS = 86_400_000
INITIAL_USDT = 11.0
WINDOW_DAYS = 25
GOALS = (13.0, 14.0, 15.0)
SIMULATION_START = "2024-07-15"
CALIBRATION_END = "2026-04-30"
VALIDATION_START = "2026-05-01"
TOUCH_THROUGH = 0.0005
FEE_RATE = 0.001
SLIPPAGE_RATE = 0.0005
MIN_ORDER_USDT = 5.0
ENTRY_FRACTION = 0.99
COST_OUT = (1 - SLIPPAGE_RATE) * (1 - FEE_RATE)   # 1 unidade de preço vira isso em USDT na venda
BUY_PRICE_FACTOR = 1 + SLIPPAGE_RATE


# =============================================================================================== dados
@dataclass
class Market:
    universe_name: str
    symbols: list
    hour_open_time: numpy.ndarray     # [hora]
    open_raw: numpy.ndarray           # [moeda, hora] NaN = sem vela
    high_raw: numpy.ndarray
    low_raw: numpy.ndarray
    close_raw: numpy.ndarray
    daily_open_time: list             # por moeda: numpy [dia]
    daily_close: list                 # por moeda: numpy [dia]
    btc_hourly_close: numpy.ndarray   # [hora] BTC de data/sim (termômetro em todos os universos)
    btc_daily_open_time: numpy.ndarray
    btc_daily_close: numpy.ndarray


def read_candles(universe_name: str, coin_name: str, timeframe: str) -> pandas.DataFrame:
    path = os.path.join(ROOT, "data", universe_name, f"{coin_name}USDT_{timeframe}.csv.gz")
    frame = pandas.read_csv(path, usecols=["open_time", "open", "high", "low", "close"])
    return frame.sort_values("open_time").drop_duplicates("open_time").reset_index(drop=True)


def build_market(universe_name: str) -> Market:
    coin_names = UNIVERSES[universe_name]
    hourly_frames = {coin_name: read_candles(universe_name, coin_name, "1h") for coin_name in coin_names}
    daily_frames = {coin_name: read_candles(universe_name, coin_name, "1d") for coin_name in coin_names}
    first_ms = min(int(frame.open_time.iloc[0]) for frame in hourly_frames.values())
    last_ms = max(int(frame.open_time.iloc[-1]) for frame in hourly_frames.values())
    hour_open_time = numpy.arange(first_ms, last_ms + 1, HOUR_MS, dtype=numpy.int64)
    shape = (len(coin_names), len(hour_open_time))
    arrays = {column: numpy.full(shape, numpy.nan) for column in ("open", "high", "low", "close")}
    for coin_index, coin_name in enumerate(coin_names):
        frame = hourly_frames[coin_name]
        positions = ((frame.open_time.to_numpy() - first_ms) // HOUR_MS).astype(int)
        for column, array in arrays.items():
            array[coin_index, positions] = frame[column].to_numpy(dtype=float)
    btc_hourly = read_candles("sim", "BTC", "1h")
    btc_daily = read_candles("sim", "BTC", "1d")
    btc_hourly_close = numpy.full(len(hour_open_time), numpy.nan)
    btc_positions = (btc_hourly.open_time.to_numpy() - first_ms) // HOUR_MS
    inside = (btc_positions >= 0) & (btc_positions < len(hour_open_time))
    btc_hourly_close[btc_positions[inside].astype(int)] = btc_hourly["close"].to_numpy(dtype=float)[inside]
    return Market(universe_name, [f"{coin_name}USDT" for coin_name in coin_names], hour_open_time,
                  arrays["open"], arrays["high"], arrays["low"], arrays["close"],
                  [daily_frames[coin_name].open_time.to_numpy(dtype=numpy.int64) for coin_name in coin_names],
                  [daily_frames[coin_name]["close"].to_numpy(dtype=float) for coin_name in coin_names],
                  btc_hourly_close, btc_daily.open_time.to_numpy(dtype=numpy.int64),
                  btc_daily["close"].to_numpy(dtype=float))


LOADED_MARKETS = {}


def load_market(universe_name: str) -> Market:
    if universe_name not in LOADED_MARKETS:
        os.makedirs(CACHE_DIR, exist_ok=True)
        cache_path = os.path.join(CACHE_DIR, f"mercado_{universe_name}.pkl")
        if os.path.exists(cache_path):
            with open(cache_path, "rb") as handle:
                LOADED_MARKETS[universe_name] = Market(**pickle.load(handle))
        else:
            built = build_market(universe_name)
            with open(cache_path, "wb") as handle:
                pickle.dump(dict(vars(built)), handle, protocol=pickle.HIGHEST_PROTOCOL)
            LOADED_MARKETS[universe_name] = built
    return LOADED_MARKETS[universe_name]


def truncate_market(market: Market, last_close_ms: int) -> Market:
    """Mercado como seria visto às ``last_close_ms``: só velas 1h e 1d já FECHADAS. Usado no teste de lookahead."""
    hour_count = int(numpy.searchsorted(market.hour_open_time + HOUR_MS, last_close_ms, side="right"))
    daily_counts = [int(numpy.searchsorted(open_times + DAY_MS, last_close_ms, side="right"))
                    for open_times in market.daily_open_time]
    btc_daily_count = int(numpy.searchsorted(market.btc_daily_open_time + DAY_MS, last_close_ms, side="right"))
    return Market(market.universe_name, market.symbols, market.hour_open_time[:hour_count],
                  market.open_raw[:, :hour_count], market.high_raw[:, :hour_count], market.low_raw[:, :hour_count],
                  market.close_raw[:, :hour_count],
                  [open_times[:count] for open_times, count in zip(market.daily_open_time, daily_counts)],
                  [closes[:count] for closes, count in zip(market.daily_close, daily_counts)],
                  market.btc_hourly_close[:hour_count], market.btc_daily_open_time[:btc_daily_count],
                  market.btc_daily_close[:btc_daily_count])


def forward_filled(values: numpy.ndarray) -> numpy.ndarray:
    return pandas.DataFrame(numpy.atleast_2d(values).T).ffill().to_numpy().T


FILLED_CACHE = {}


def filled_prices(market: Market) -> dict:
    """Preços com lacunas preenchidas pelo último valor conhecido (só passado). Vela sem abertura usa o
    fechamento anterior."""
    if FILLED_CACHE.get("market") is not market:
        close_filled = forward_filled(market.close_raw)
        previous_close = numpy.full_like(close_filled, numpy.nan)
        previous_close[:, 1:] = close_filled[:, :-1]
        open_values = numpy.where(numpy.isfinite(market.open_raw), market.open_raw, previous_close)
        high_values = numpy.where(numpy.isfinite(market.high_raw), market.high_raw, close_filled)
        low_values = numpy.where(numpy.isfinite(market.low_raw), market.low_raw, close_filled)
        FILLED_CACHE.clear()
        FILLED_CACHE.update({"market": market, "prices": {"open": open_values, "high": high_values,
                                                          "low": low_values, "close": close_filled}})
    return FILLED_CACHE["prices"]


def ms_to_text(time_ms: int) -> str:
    return datetime.datetime.fromtimestamp(time_ms / 1000, tz=datetime.timezone.utc).strftime("%Y-%m-%d")


def date_to_ms(date_text: str) -> int:
    parsed = datetime.datetime.strptime(date_text[:10], "%Y-%m-%d").replace(tzinfo=datetime.timezone.utc)
    return int(parsed.timestamp() * 1000)


# ============================================================================================ variantes
@dataclass(frozen=True)
class Params:
    name: str = "base"
    lookback_days: float = 7.0          # L: retorno de L dias (L × 24 velas de 1h)
    score_type: str = "raw"             # raw = retorno; voladj = log-retorno ÷ (desvio horário × √n)
    rebalance_hours: int = 24           # H: reavalia o ranking a cada H horas (velas fechadas às 00:00 UTC + k·H)
    slots: int = 1                      # 1 = top-1; 2 = duas posições de ~5,4
    keep_rank: int = 2                  # histerese: mantém a moeda enquanto estiver entre as keep_rank primeiras
    min_momentum: float = 0.0           # só compra/segura se score > isto
    regime: str = "none"                # none | btc | breadth
    regime_days: int = 20               # EMA diária (dias completos) do regime
    breadth_min: float = 0.5            # fração mínima de moedas acima da própria EMA diária (regime breadth)
    regime_exit: bool = True            # regime desligado na decisão → vende
    coin_ema_days: int = 0              # > 0: a moeda precisa estar acima da própria EMA diária
    trail_atr: float = 0.0              # > 0: trailing = máxima desde a entrada − k × ATR diário
    atr_days: int = 14
    loss_floor: float = 0.0             # > 0: equity abaixo disto → vende tudo e para a janela
    tighten_zone: float = 0.0           # > 0: equity ≥ meta × (1 − zona) → trailing com tighten_atr
    tighten_atr: float = 1.0
    entry_fraction: float = ENTRY_FRACTION
    min_order: float = MIN_ORDER_USDT
    touch_on: str = "high"              # high (padrão) | close (só para a sanidade da cesta)
    note: str = ""

    def with_(self, **changes) -> "Params":
        values = dict(vars(self))
        values.update(changes)
        return Params(**values)


@dataclass
class Signals:
    score: numpy.ndarray        # [moeda, hora] NaN = inelegível
    coin_ok: numpy.ndarray      # [moeda, hora] bool
    regime_on: numpy.ndarray    # [hora] bool
    atr: numpy.ndarray          # [moeda, hora]
    decision_hour: numpy.ndarray  # [hora] bool


def daily_ema_at_hours(hour_open_time: numpy.ndarray, daily_open_time: numpy.ndarray, daily_close: numpy.ndarray,
                       span_days: int) -> numpy.ndarray:
    """EMA dos fechamentos diários, vista em cada hora: só dias cujo fechamento ≤ fechamento da hora."""
    ema = pandas.Series(daily_close).ewm(span=span_days, adjust=False, min_periods=span_days).mean().to_numpy()
    completed_days = numpy.searchsorted(daily_open_time + DAY_MS, hour_open_time + HOUR_MS, side="right")
    values = numpy.full(len(hour_open_time), numpy.nan)
    has_day = completed_days > 0
    values[has_day] = ema[completed_days[has_day] - 1]
    return values


def compute_signals(market: Market, params: Params) -> Signals:
    close_filled = forward_filled(market.close_raw)
    high_filled = forward_filled(market.high_raw)
    low_filled = forward_filled(market.low_raw)
    lookback_bars = int(round(params.lookback_days * 24))
    coin_count, hour_count = close_filled.shape
    past_close = numpy.full_like(close_filled, numpy.nan)
    past_close[:, lookback_bars:] = market.close_raw[:, :hour_count - lookback_bars]
    current_close = market.close_raw
    if params.score_type == "raw":
        score = current_close / past_close - 1.0
    elif params.score_type == "voladj":
        log_returns = numpy.diff(numpy.log(close_filled), axis=1, prepend=numpy.nan)
        deviation = pandas.DataFrame(log_returns.T).rolling(lookback_bars, min_periods=int(lookback_bars * 0.8)).std()
        deviation = deviation.to_numpy().T
        score = numpy.log(current_close / past_close) / (deviation * math.sqrt(lookback_bars))
    else:
        raise ValueError(params.score_type)
    high_24 = pandas.DataFrame(high_filled.T).rolling(24, min_periods=24).max().to_numpy().T
    low_24 = pandas.DataFrame(low_filled.T).rolling(24, min_periods=24).min().to_numpy().T
    atr_bars = params.atr_days * 24
    atr = pandas.DataFrame((high_24 - low_24).T).rolling(atr_bars, min_periods=atr_bars // 2).mean().to_numpy().T
    coin_ok = numpy.ones((coin_count, hour_count), dtype=bool)
    if params.coin_ema_days > 0:
        for coin_index in range(coin_count):
            ema = daily_ema_at_hours(market.hour_open_time, market.daily_open_time[coin_index],
                                     market.daily_close[coin_index], params.coin_ema_days)
            coin_ok[coin_index] = numpy.nan_to_num(current_close[coin_index] - ema, nan=-1.0) > 0
    if params.regime == "none":
        regime_on = numpy.ones(hour_count, dtype=bool)
    elif params.regime == "btc":
        btc_ema = daily_ema_at_hours(market.hour_open_time, market.btc_daily_open_time, market.btc_daily_close,
                                     params.regime_days)
        regime_on = numpy.nan_to_num(forward_filled(market.btc_hourly_close)[0] - btc_ema, nan=-1.0) > 0
    elif params.regime == "breadth":
        above = numpy.zeros(hour_count)
        counted = numpy.zeros(hour_count)
        for coin_index in range(coin_count):
            ema = daily_ema_at_hours(market.hour_open_time, market.daily_open_time[coin_index],
                                     market.daily_close[coin_index], params.regime_days)
            valid = numpy.isfinite(ema) & numpy.isfinite(current_close[coin_index])
            counted += valid
            above += valid & (numpy.nan_to_num(current_close[coin_index] - ema, nan=-1.0) > 0)
        with numpy.errstate(invalid="ignore", divide="ignore"):
            regime_on = (counted > 0) & (above / numpy.maximum(counted, 1) >= params.breadth_min)
    elif params.regime == "btc+breadth":
        regime_on = (compute_signals(market, params.with_(regime="btc")).regime_on
                     & compute_signals(market, params.with_(regime="breadth")).regime_on)
    else:
        raise ValueError(params.regime)
    close_time = market.hour_open_time + HOUR_MS
    decision_hour = (close_time % (params.rebalance_hours * HOUR_MS)) == 0
    return Signals(score, coin_ok, regime_on, atr, decision_hour)


# ============================================================================================ janela
@dataclass
class Position:
    coin_index: int
    quantity: float
    entry_cost: float
    peak: float
    stop: float = 0.0


@dataclass
class WindowResult:
    final_usdt: float
    touches: dict                 # meta → (hora_ms, valor da venda) ou None
    buy_count: int
    min_equity: float
    flat_bars: int
    total_bars: int
    trade_returns: list = field(default_factory=list)
    exit_reasons: list = field(default_factory=list)
    halted: Optional[str] = None
    log: list = field(default_factory=list)


def run_window(market: Market, signals: Signals, params: Params, start_ms: int, end_ms: int,
               tighten_goal: Optional[float] = None, keep_log: bool = False) -> WindowResult:
    """Uma janela de 25 d partindo de 11 USDT, sem trava (as travas de meta são derivadas dos toques)."""
    hour_open_time = market.hour_open_time
    start_index = int(numpy.searchsorted(hour_open_time, start_ms))
    end_index = int(numpy.searchsorted(hour_open_time, end_ms))
    first_index = start_index - 1                 # decisão no fechamento da vela anterior ao início
    filled = filled_prices(market)
    open_rows = filled["open"][:, first_index:end_index].tolist()
    high_rows = filled["high"][:, first_index:end_index].tolist()
    low_rows = filled["low"][:, first_index:end_index].tolist()
    close_rows = filled["close"][:, first_index:end_index].tolist()
    atr_rows = signals.atr[:, first_index:end_index].tolist()
    cash = INITIAL_USDT
    positions: list = []
    pending_sells: list = []
    pending_buys: list = []
    touches = {goal: None for goal in GOALS}
    trade_returns, exit_reasons, log = [], [], []
    buy_count, flat_bars = 0, 0
    min_equity = INITIAL_USDT
    halted = None
    coin_count = len(market.symbols)

    def record_touch(offset: int, value: float):
        for goal in GOALS:
            if touches[goal] is None and value >= goal:
                touches[goal] = (int(hour_open_time[first_index + offset]), value)

    def close_position(position: Position, price: float, reason: str, offset: int):
        nonlocal cash
        proceeds = position.quantity * price * COST_OUT
        cash += proceeds
        trade_returns.append(proceeds / position.entry_cost - 1.0)
        exit_reasons.append(reason)
        if keep_log:
            log.append((int(hour_open_time[first_index + offset]), "venda", market.symbols[position.coin_index],
                        price, reason))

    def decide(offset: int):
        """Decisão no fechamento da vela ``first_index + offset`` (executa na abertura da seguinte)."""
        global_index = first_index + offset
        if halted:
            return
        if not signals.decision_hour[global_index] and offset != 0:
            return
        scores = signals.score[:, global_index]
        eligible = numpy.isfinite(scores) & (scores > params.min_momentum) & signals.coin_ok[:, global_index]
        regime = bool(signals.regime_on[global_index])
        ranked = [int(coin_index) for coin_index in numpy.argsort(-numpy.where(eligible, scores, -numpy.inf))
                  if eligible[coin_index]]
        rank_of = {coin_index: rank + 1 for rank, coin_index in enumerate(ranked)}
        kept = []
        for position in positions:
            keep = position.coin_index in rank_of and rank_of[position.coin_index] <= params.keep_rank
            if not regime and params.regime_exit:
                keep = False
            if keep:
                kept.append(position.coin_index)
            else:
                pending_sells.append(position.coin_index)
        free_slots = params.slots - len(kept)
        if regime and free_slots > 0:
            for coin_index in ranked[:params.slots]:
                if free_slots == 0:
                    break
                if coin_index not in kept and coin_index not in pending_sells:
                    pending_buys.append(coin_index)
                    free_slots -= 1
        if keep_log and (pending_buys or pending_sells):
            log.append((int(hour_open_time[global_index]), "decisao", [market.symbols[coin] for coin in ranked[:3]],
                        regime, list(pending_sells), list(pending_buys)))

    decide(0)
    last_offset = end_index - first_index - 1
    for offset in range(1, last_offset + 1):
        # 1) ordens pendentes na abertura
        if pending_sells:
            for position in [position for position in positions if position.coin_index in pending_sells]:
                close_position(position, open_rows[position.coin_index][offset], "rotacao", offset)
                positions.remove(position)
            pending_sells.clear()
            equity_open = cash + sum(position.quantity * open_rows[position.coin_index][offset] * COST_OUT
                                     for position in positions)
            record_touch(offset, equity_open)
        if pending_buys and not halted:
            budget = cash * params.entry_fraction
            per_buy = budget / len(pending_buys)
            buy_list = pending_buys if per_buy >= params.min_order else pending_buys[:1]
            per_buy = budget / len(buy_list)
            if per_buy >= params.min_order:
                for coin_index in buy_list:
                    price = open_rows[coin_index][offset] * BUY_PRICE_FACTOR
                    quantity = per_buy / price * (1 - FEE_RATE)
                    cash -= per_buy
                    atr_value = atr_rows[coin_index][offset - 1]
                    position = Position(coin_index, quantity, per_buy, open_rows[coin_index][offset])
                    if params.trail_atr > 0 and atr_value == atr_value:
                        position.stop = open_rows[coin_index][offset] - params.trail_atr * atr_value
                    positions.append(position)
                    buy_count += 1
                    if keep_log:
                        log.append((int(hour_open_time[first_index + offset]), "compra", market.symbols[coin_index],
                                    price, per_buy))
        pending_buys.clear()
        # 2) stops intravela (abertura → mínima), antes da máxima
        stopped = False
        if positions:
            floor_price = None
            if params.loss_floor > 0 and len(positions) == 1:
                position = positions[0]
                floor_price = (params.loss_floor - cash) / (position.quantity * COST_OUT)
            for position in list(positions):
                stop_level = position.stop
                reason = "trailing"
                if floor_price is not None and floor_price > stop_level:
                    stop_level, reason = floor_price, "piso"
                if stop_level <= 0:
                    continue
                open_price = open_rows[position.coin_index][offset]
                low_price = low_rows[position.coin_index][offset]
                if open_price <= stop_level:
                    close_position(position, open_price, reason, offset)
                elif low_price <= stop_level:
                    close_position(position, stop_level, reason, offset)
                else:
                    continue
                positions.remove(position)
                stopped = True
                if reason == "piso":
                    halted = "piso"
            if stopped and not positions:
                record_touch(offset, cash)
        # 3) meta pela máxima (só se nenhum stop disparou nesta vela)
        if positions and not stopped:
            if len(positions) == 1:
                position = positions[0]
                open_price = open_rows[position.coin_index][offset]
                trigger_price = high_rows[position.coin_index][offset] if params.touch_on == "high" \
                    else close_rows[position.coin_index][offset]
                for goal in GOALS:
                    if touches[goal] is None:
                        needed = (goal - cash) / (position.quantity * COST_OUT)
                        if trigger_price >= needed * (1 + TOUCH_THROUGH):
                            sale = cash + position.quantity * max(open_price, needed) * COST_OUT
                            touches[goal] = (int(hour_open_time[first_index + offset]), sale)
            else:
                price_rows = high_rows if params.touch_on == "high" else close_rows
                equity_trigger = cash + sum(position.quantity * price_rows[position.coin_index][offset] * COST_OUT
                                            for position in positions)
                equity_open = cash + sum(position.quantity * open_rows[position.coin_index][offset] * COST_OUT
                                         for position in positions)
                threshold = 1 + (TOUCH_THROUGH if params.touch_on == "high" else 0.0)
                for goal in GOALS:
                    if touches[goal] is None and equity_trigger >= goal * threshold:
                        touches[goal] = (int(hour_open_time[first_index + offset]), max(goal, equity_open))
        # 4) fechamento: equity, trailing
        equity_close = cash + sum(position.quantity * close_rows[position.coin_index][offset] * COST_OUT
                                  for position in positions)
        min_equity = min(min_equity, equity_close)
        if not positions:
            flat_bars += 1
        for position in positions:
            position.peak = max(position.peak, high_rows[position.coin_index][offset])
            atr_value = atr_rows[position.coin_index][offset]
            multiplier = params.trail_atr
            if tighten_goal is not None and params.tighten_zone > 0 and \
                    equity_close >= tighten_goal * (1 - params.tighten_zone):
                multiplier = params.tighten_atr if multiplier <= 0 else min(multiplier, params.tighten_atr)
            if multiplier > 0 and atr_value == atr_value:
                position.stop = max(position.stop, position.peak - multiplier * atr_value)
        if params.loss_floor > 0 and len(positions) > 1 and equity_close < params.loss_floor and not halted:
            pending_sells.extend(position.coin_index for position in positions)
            halted = "piso"
        # 5) decisão para a próxima vela
        if offset < last_offset:
            decide(offset)
    final_usdt = cash
    for position in positions:
        final_value = position.quantity * close_rows[position.coin_index][last_offset] * COST_OUT
        final_usdt += final_value
        trade_returns.append(final_value / position.entry_cost - 1.0)
        exit_reasons.append("fim")
    return WindowResult(final_usdt, touches, buy_count, min_equity, flat_bars, last_offset, trade_returns,
                        exit_reasons, halted, log)


# ============================================================================================ janelas
def data_end_ms(market: Market) -> int:
    last_times = []
    for coin_index in range(len(market.symbols)):
        valid = numpy.flatnonzero(numpy.isfinite(market.close_raw[coin_index]))
        last_times.append(int(market.hour_open_time[valid[-1]]))
    return min(last_times) + HOUR_MS


def build_windows(market: Market) -> list:
    """Igual a ``objetivo_25d.build_windows``: (segmento, início, fim); 'meio' = janelas que cruzam o corte."""
    calibration_end, validation_start = date_to_ms(CALIBRATION_END), date_to_ms(VALIDATION_START)
    last_ms = data_end_ms(market)
    windows = []
    window_start = date_to_ms(SIMULATION_START)
    while window_start + WINDOW_DAYS * DAY_MS <= last_ms:
        window_end = window_start + WINDOW_DAYS * DAY_MS
        if window_end <= calibration_end:
            windows.append(("calibracao", window_start, window_end))
        elif window_start >= validation_start:
            windows.append(("validacao", window_start, window_end))
        else:
            windows.append(("meio", window_start, window_end))
        window_start += DAY_MS
    return windows


def window_rows(universe_name: str, params: Params, segments=("calibracao",)) -> list:
    market = load_market(universe_name)
    signals = compute_signals(market, params)
    rows = []
    for segment, start_ms, end_ms in build_windows(market):
        if segment not in segments:
            continue
        if params.tighten_zone > 0:
            per_goal = {goal: run_window(market, signals, params, start_ms, end_ms, tighten_goal=goal) for goal in GOALS}
            base = per_goal[GOALS[0]]
            touches = {goal: per_goal[goal].touches[goal] for goal in GOALS}
            finals = {goal: per_goal[goal].final_usdt for goal in GOALS}
        else:
            base = run_window(market, signals, params, start_ms, end_ms)
            touches = base.touches
            finals = {goal: base.final_usdt for goal in GOALS}
        row = {"universo": universe_name, "segmento": segment, "inicio": ms_to_text(start_ms),
               "final": base.final_usdt, "trades": base.buy_count, "min_equity": base.min_equity,
               "pct_usdt": 100.0 * base.flat_bars / base.total_bars, "parou": base.halted,
               "ret_trades": base.trade_returns, "saidas": base.exit_reasons}
        for goal in GOALS:
            key = f"{goal:g}"
            touch = touches[goal]
            row[f"dias_{key}"] = None if touch is None else (touch[0] + HOUR_MS - start_ms) / DAY_MS
            row[f"venda_{key}"] = None if touch is None else touch[1]
            row[f"travado_{key}"] = finals[goal] if touch is None else touch[1]
        rows.append(row)
    return rows


def basket_rows(universe_name: str, segments=("calibracao",)) -> list:
    """Referência "segurar a cesta" exatamente como ``objetivo_25d.basket_rows`` (sanidade)."""
    market = load_market(universe_name)
    closes = forward_filled(market.close_raw)
    hours = market.hour_open_time
    cost_in = (1 + SLIPPAGE_RATE) * (1 + FEE_RATE)
    rows = []
    for segment, start_ms, end_ms in build_windows(market):
        if segment not in segments:
            continue
        first = int(numpy.searchsorted(hours, start_ms)) - 1
        last = int(numpy.searchsorted(hours, end_ms)) - 1
        base = closes[:, first]
        valid = numpy.isfinite(base)
        path = numpy.nanmean(closes[valid, first + 1:last + 1] / base[valid, None], axis=0)
        equity = INITIAL_USDT / cost_in * path * COST_OUT
        row = {"universo": universe_name, "segmento": segment, "inicio": ms_to_text(start_ms),
               "final": float(equity[-1]), "trades": 1, "min_equity": float(numpy.min(equity)), "pct_usdt": 0.0,
               "parou": None, "ret_trades": [], "saidas": []}
        for goal in GOALS:
            key = f"{goal:g}"
            hit = numpy.flatnonzero(equity >= goal)
            row[f"dias_{key}"] = None if not len(hit) else (int(hit[0]) + 1) / 24
            row[f"venda_{key}"] = None if not len(hit) else float(equity[hit[0]])
            row[f"travado_{key}"] = float(equity[-1]) if not len(hit) else float(equity[hit[0]])
        rows.append(row)
    return rows


# ============================================================================================ métricas
def summarize(rows: list) -> dict:
    frame = pandas.DataFrame(rows)
    finals = frame["final"].to_numpy(dtype=float)
    all_returns = [trade_return for returns in frame["ret_trades"] for trade_return in returns]
    summary = {"janelas": len(frame), "final_medio_sem_trava": float(finals.mean()),
               "final_mediano_sem_trava": float(numpy.median(finals)),
               "final_p10_sem_trava": float(numpy.percentile(finals, 10)), "final_pior_sem_trava": float(finals.min()),
               "pct_abaixo9_sem_trava": 100 * float(numpy.mean(finals < 9)),
               "pct_abaixo11_sem_trava": 100 * float(numpy.mean(finals < 11)),
               "trades_por_janela": float(frame["trades"].mean()), "pct_tempo_usdt": float(frame["pct_usdt"].mean()),
               "ganho_medio_trade_pct": 100 * float(numpy.mean(all_returns)) if all_returns else 0.0,
               "acerto_trades_pct": 100 * float(numpy.mean(numpy.array(all_returns) > 0)) if all_returns else 0.0,
               "pct_parou_piso": 100 * float(numpy.mean(frame["parou"].fillna("") == "piso"))}
    for goal in GOALS:
        key = f"{goal:g}"
        success = frame[f"dias_{key}"].notna().to_numpy()
        locked = frame[f"travado_{key}"].to_numpy(dtype=float)
        summary[f"toca{key}_pct"] = 100 * float(success.mean())
        summary[f"dias{key}_mediana"] = float(frame[f"dias_{key}"].dropna().median()) if success.any() else None
        summary[f"esperado{key}"] = float(locked.mean())
        summary[f"mediana{key}"] = float(numpy.median(locked))
        summary[f"abaixo9_trava{key}_pct"] = 100 * float(numpy.mean(locked < 9))
        summary[f"abaixo11_trava{key}_pct"] = 100 * float(numpy.mean(locked < 11))
    return summary


def independent_error(rows: list, goal: float) -> tuple:
    """Erro-padrão (toque %, esperado com trava) com janelas que não se sobrepõem (passo 25 d), média dos 25
    deslocamentos — mesma conta de ``objetivo_25d.independent_error``. Com vários universos, os blocos de cada
    universo entram juntos (são moedas diferentes, mas o mesmo calendário: tratamos como independentes)."""
    frame = pandas.DataFrame(rows)
    key = f"{goal:g}"
    results = []
    for offset in range(WINDOW_DAYS):
        subset = pandas.concat([group.iloc[offset::WINDOW_DAYS] for _universe, group in
                                frame.groupby("universo", sort=False)])
        if len(subset) < 2:
            continue
        success = subset[f"dias_{key}"].notna().to_numpy()
        locked = subset[f"travado_{key}"].to_numpy(dtype=float)
        results.append((len(subset), success.std(ddof=1), locked.std(ddof=1)))
    if not results:
        return (0, float("nan"), float("nan"))
    count = numpy.mean([result[0] for result in results])
    return (int(round(count)), 100 * float(numpy.mean([result[1] for result in results])) / math.sqrt(count),
            float(numpy.mean([result[2] for result in results])) / math.sqrt(count))


# ============================================================================================ grid
BASE = Params()


def round_variants(round_number: int) -> list:
    variants = []
    if round_number == 1:
        # sinal × frequência × regime (sem trailing, top-1, histerese 2)
        for lookback_days in (1, 3, 7, 14):
            for rebalance_hours in (4, 12, 24):
                for regime in ("none", "btc", "breadth"):
                    variants.append(BASE.with_(name=f"R1 L{lookback_days} H{rebalance_hours} {regime}",
                                               lookback_days=lookback_days, rebalance_hours=rebalance_hours,
                                               regime=regime))
        for lookback_days in (3, 7, 14):
            for regime in ("none", "btc"):
                variants.append(BASE.with_(name=f"R1 L{lookback_days} H24 {regime} voladj", lookback_days=lookback_days,
                                           rebalance_hours=24, regime=regime, score_type="voladj"))
    elif round_number == 2:
        # saídas, histerese, piso e variações de regime sobre as melhores da rodada 1
        bases = {
            "L1H12": BASE.with_(lookback_days=1, rebalance_hours=12),
            "L14H4": BASE.with_(lookback_days=14, rebalance_hours=4),
            "L14H24": BASE.with_(lookback_days=14, rebalance_hours=24),
            "L1H4": BASE.with_(lookback_days=1, rebalance_hours=4),
        }
        for base_name, regime in (("L1H12", "btc"), ("L1H12", "breadth"), ("L14H4", "btc"), ("L14H4", "breadth"),
                                  ("L14H24", "breadth")):
            base = bases[base_name].with_(regime=regime)
            for trail_atr in (2.0, 3.0, 5.0):
                variants.append(base.with_(name=f"R2 {base_name} {regime} trail{trail_atr:g}", trail_atr=trail_atr))
            variants.append(base.with_(name=f"R2 {base_name} {regime} piso9.5", loss_floor=9.5))
        for base_name in ("L1H12", "L14H4"):
            for regime in ("btc", "breadth"):
                base = bases[base_name].with_(regime=regime)
                for keep_rank in (1, 3):
                    variants.append(base.with_(name=f"R2 {base_name} {regime} keep{keep_rank}", keep_rank=keep_rank))
            base = bases[base_name]
            variants.append(base.with_(name=f"R2 {base_name} none piso9.5", loss_floor=9.5))
            variants.append(base.with_(name=f"R2 {base_name} none piso9", loss_floor=9.0))
            variants.append(base.with_(name=f"R2 {base_name} none 2slots", slots=2))
            variants.append(base.with_(name=f"R2 {base_name} btc 2slots", slots=2, regime="btc"))
            variants.append(base.with_(name=f"R2 {base_name} none moeda>EMA20", coin_ema_days=20))
            variants.append(base.with_(name=f"R2 {base_name} btcEMA50", regime="btc", regime_days=50))
            variants.append(base.with_(name=f"R2 {base_name} btcEMA10", regime="btc", regime_days=10))
            variants.append(base.with_(name=f"R2 {base_name} breadth0.4", regime="breadth", breadth_min=0.4))
            variants.append(base.with_(name=f"R2 {base_name} breadth0.6", regime="breadth", breadth_min=0.6))
            variants.append(base.with_(name=f"R2 {base_name} breadthEMA50", regime="breadth", regime_days=50))
    elif round_number == 3:
        # piso combinado com os melhores regimes, aperto perto da meta, horizontes vizinhos, momentum mínimo
        l1h12 = BASE.with_(lookback_days=1, rebalance_hours=12)
        l14h4 = BASE.with_(lookback_days=14, rebalance_hours=4)
        l1h4 = BASE.with_(lookback_days=1, rebalance_hours=4)
        combos = [
            ("L1H12 breadth0.4", l1h12.with_(regime="breadth", breadth_min=0.4)),
            ("L1H4 breadth", l1h4.with_(regime="breadth")),
            ("L1H4 breadth0.4", l1h4.with_(regime="breadth", breadth_min=0.4)),
            ("L14H4 breadth0.4", l14h4.with_(regime="breadth", breadth_min=0.4)),
            ("L1H12 btc", l1h12.with_(regime="btc")),
            ("L14H4 btc", l14h4.with_(regime="btc")),
            ("L14H4 none", l14h4),
            ("L1H12 none", l1h12),
        ]
        for label, base in combos[:4]:
            variants.append(base.with_(name=f"R3 {label} piso9.5", loss_floor=9.5))
            variants.append(base.with_(name=f"R3 {label} piso9", loss_floor=9.0))
        for label, base in combos[4:6]:
            variants.append(base.with_(name=f"R3 {label} piso9", loss_floor=9.0))
        for label, base in (combos[6], combos[4], combos[0]):
            for zone, tight in ((0.05, 0.5), (0.05, 1.0), (0.10, 1.0)):
                variants.append(base.with_(name=f"R3 {label} piso9.5 aperto{zone:g}/{tight:g}", loss_floor=9.5,
                                           tighten_zone=zone, tighten_atr=tight))
        for lookback_days in (2, 10):
            for rebalance_hours in (4, 12):
                for regime in ("none", "btc"):
                    variants.append(BASE.with_(name=f"R3 L{lookback_days} H{rebalance_hours} {regime}",
                                               lookback_days=lookback_days, rebalance_hours=rebalance_hours,
                                               regime=regime))
        for label, base, minimum in (("L14H4 none", l14h4, 0.05), ("L14H4 none", l14h4, 0.10),
                                     ("L14H4 btc", l14h4.with_(regime="btc"), 0.10),
                                     ("L1H12 none", l1h12, 0.03), ("L1H12 btc", l1h12.with_(regime="btc"), 0.03)):
            variants.append(base.with_(name=f"R3 {label} mom>{minimum:g}", min_momentum=minimum))
        for label, base in (("L1H12", l1h12), ("L14H4", l14h4), ("L1H4", l1h4)):
            variants.append(base.with_(name=f"R3 {label} btc+breadth", regime="btc+breadth"))
            variants.append(base.with_(name=f"R3 {label} btc+breadth0.4", regime="btc+breadth", breadth_min=0.4))
        variants.append(combos[5][1].with_(name="R3 L14H4 btc sem saída por regime piso9.5", regime_exit=False,
                                           loss_floor=9.5))
        variants.append(combos[4][1].with_(name="R3 L1H12 btc sem saída por regime piso9.5", regime_exit=False,
                                           loss_floor=9.5))
    elif round_number == 4:
        # vizinhança da L2 H4 BTC (melhor par toque × esperado da rodada 3); última rodada (orçamento ~150)
        l2h4 = BASE.with_(lookback_days=2, rebalance_hours=4, regime="btc")
        variants += [
            l2h4.with_(name="R4 L2H4 btc piso9", loss_floor=9.0),
            l2h4.with_(name="R4 L2H4 btc piso9.5", loss_floor=9.5),
            l2h4.with_(name="R4 L2H4 btc+breadth0.4", regime="btc+breadth", breadth_min=0.4),
            l2h4.with_(name="R4 L2H4 btc+breadth0.4 piso9", regime="btc+breadth", breadth_min=0.4, loss_floor=9.0),
            l2h4.with_(name="R4 L2H4 btcEMA50", regime_days=50),
            l2h4.with_(name="R4 L2H4 btcEMA10", regime_days=10),
            l2h4.with_(name="R4 L2H4 btc sem saída por regime piso9.5", regime_exit=False, loss_floor=9.5),
            l2h4.with_(name="R4 L2H8 btc", rebalance_hours=8),
            l2h4.with_(name="R4 L2H8 btc piso9", rebalance_hours=8, loss_floor=9.0),
            l2h4.with_(name="R4 L2H4 btc keep3", keep_rank=3),
            l2h4.with_(name="R4 L2H4 btc keep1", keep_rank=1),
            l2h4.with_(name="R4 L2H4 btc mom>0.03", min_momentum=0.03),
            l2h4.with_(name="R4 L2H4 none piso9", regime="none", loss_floor=9.0),
            l2h4.with_(name="R4 L1.5H4 btc", lookback_days=1.5),
            l2h4.with_(name="R4 L2H4 btc trail3 piso9", trail_atr=3.0, loss_floor=9.0),
        ]
    return variants


def load_round(round_number: int) -> list:
    path = os.path.join(CACHE_DIR, f"rodada{round_number}.json")
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as handle:
            return [Params(**values) for values in json.load(handle)]
    return round_variants(round_number)


def save_round(round_number: int, variants: list):
    os.makedirs(CACHE_DIR, exist_ok=True)
    with open(os.path.join(CACHE_DIR, f"rodada{round_number}.json"), "w", encoding="utf-8") as handle:
        json.dump([dict(vars(params)) for params in variants], handle, ensure_ascii=False, indent=1)


def job_summary(job: tuple) -> dict:
    universe_name, params, segments = job
    rows = window_rows(universe_name, params, segments)
    summary = summarize(rows)
    count, touch_error, expected_error = independent_error(rows, 13.0)
    summary.update({"variante": params.name, "universo": universe_name, "segmentos": "+".join(segments),
                    "blocos_indep": count, "ep_toca13_pp": touch_error, "ep_esperado13": expected_error,
                    "params": json.dumps({key: value for key, value in vars(params).items()
                                          if key != "name" and value != getattr(BASE, key)}, ensure_ascii=False)})
    return {"summary": summary, "rows": rows}


def run_jobs(jobs: list, processes: int = 2) -> list:
    if processes <= 1:
        return [job_summary(job) for job in jobs]
    with multiprocessing.Pool(processes) as pool:
        return pool.map(job_summary, jobs, chunksize=1)


SUMMARY_COLUMNS = ["variante", "universo", "segmentos", "janelas", "toca13_pct", "toca14_pct", "toca15_pct",
                   "dias13_mediana", "esperado13", "esperado14", "esperado15", "mediana13", "abaixo9_trava13_pct",
                   "abaixo11_trava13_pct", "final_medio_sem_trava", "final_mediano_sem_trava", "final_p10_sem_trava",
                   "final_pior_sem_trava", "pct_abaixo9_sem_trava", "trades_por_janela", "pct_tempo_usdt",
                   "ganho_medio_trade_pct", "acerto_trades_pct", "pct_parou_piso", "blocos_indep", "ep_toca13_pp",
                   "ep_esperado13", "params"]


def write_summary_csv(summaries: list, path: str, append: bool = False):
    frame = pandas.DataFrame(summaries)[SUMMARY_COLUMNS]
    header = not (append and os.path.exists(path))
    frame.to_csv(path, mode="a" if append else "w", header=header, index=False, float_format="%.4f")


def print_table(summaries: list):
    print(f"{'variante':44s} {'jan':>4s} {'t13':>6s} {'t14':>6s} {'t15':>6s} {'esp13':>6s} {'<9tr':>5s} "
          f"{'semtr':>6s} {'<9st':>5s} {'trd':>5s} {'usdt%':>6s} {'g/trd%':>7s}")
    for summary in summaries:
        print(f"{summary['variante'][:44]:44s} {summary['janelas']:4d} {summary['toca13_pct']:6.1f} "
              f"{summary['toca14_pct']:6.1f} {summary['toca15_pct']:6.1f} {summary['esperado13']:6.2f} "
              f"{summary['abaixo9_trava13_pct']:5.1f} {summary['final_medio_sem_trava']:6.2f} "
              f"{summary['pct_abaixo9_sem_trava']:5.1f} {summary['trades_por_janela']:5.1f} "
              f"{summary['pct_tempo_usdt']:6.1f} {summary['ganho_medio_trade_pct']:7.2f}")


# ============================================================================================ modos
def mode_sanity(arguments):
    results = []
    for universe_name in ("sim", "sim2", "sim3"):
        for segment in ("calibracao", "validacao"):
            basket = summarize(basket_rows(universe_name, (segment,)))
            engine_basket = summarize(window_rows(universe_name, BASE.with_(
                name="cesta via simulador", slots=len(UNIVERSES[universe_name]), keep_rank=99, min_momentum=-1e9,
                rebalance_hours=24 * 1000, entry_fraction=1.0, min_order=0.0, touch_on="close"), (segment,)))
            engine_basket_high = summarize(window_rows(universe_name, BASE.with_(
                name="cesta via simulador (máxima)", slots=len(UNIVERSES[universe_name]), keep_rank=99,
                min_momentum=-1e9, rebalance_hours=24 * 1000, entry_fraction=1.0, min_order=0.0), (segment,)))
            usdt = summarize(window_rows(universe_name, BASE.with_(name="ficar em USDT", min_momentum=1e9), (segment,)))
            for label, summary in (("cesta (fórmula objetivo_25d)", basket), ("cesta via simulador (close)", engine_basket),
                                   ("cesta via simulador (máxima)", engine_basket_high), ("ficar em USDT", usdt)):
                summary.update({"variante": label, "universo": universe_name, "segmentos": segment,
                                "blocos_indep": 0, "ep_toca13_pp": None, "ep_esperado13": None, "params": ""})
                results.append(summary)
    print_table(results)
    write_summary_csv(results, os.path.join(REPORTS_DIR, "e11-momentum-sanidade.csv"))


def mode_calibrate(arguments):
    variants = load_round(arguments.rodada)
    save_round(arguments.rodada, variants)
    started = time.time()
    outputs = run_jobs([("sim", params, ("calibracao",)) for params in variants], arguments.processos)
    summaries = [output["summary"] for output in outputs]
    summaries.sort(key=lambda summary: -summary["toca13_pct"])
    print_table(summaries)
    for summary in summaries:
        summary["rodada"] = arguments.rodada
    write_summary_csv(summaries, os.path.join(REPORTS_DIR, f"e11-momentum-calibracao-rodada{arguments.rodada}.csv"))
    print(f"{len(variants)} variantes em {time.time() - started:.0f} s")


def all_variants() -> dict:
    variants = {}
    round_number = 1
    while os.path.exists(os.path.join(CACHE_DIR, f"rodada{round_number}.json")):
        for params in load_round(round_number):
            variants[params.name] = params
        round_number += 1
    return variants


def mode_freeze(arguments):
    if os.path.exists(FROZEN_PATH):
        raise SystemExit(f"já congelado: {FROZEN_PATH}")
    variants = all_variants()
    frozen = {"congelado_em": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
              "justificativa": arguments.justificativa, "total_variantes_calibracao": len(variants),
              "candidatas": [dict(vars(variants[name])) for name in arguments.nomes]}
    with open(FROZEN_PATH, "w", encoding="utf-8") as handle:
        json.dump(frozen, handle, ensure_ascii=False, indent=2)
    print(json.dumps(frozen, ensure_ascii=False, indent=2))


def mode_validate(arguments):
    with open(FROZEN_PATH, "r", encoding="utf-8") as handle:
        frozen = json.load(handle)
    candidates = [Params(**values) for values in frozen["candidatas"]]
    jobs = []
    for params in candidates:
        jobs.append(("sim", params, ("validacao",)))
        for universe_name in ("sim2", "sim3"):
            jobs.append((universe_name, params, ("calibracao", "meio", "validacao")))
    outputs = run_jobs(jobs, arguments.processos)
    summaries, all_rows = [], []
    for (universe_name, params, segments), output in zip(jobs, outputs):
        rows = output["rows"]
        for row in rows:
            row["variante"] = params.name
        all_rows.extend(rows)
        summaries.append(output["summary"])
        if universe_name != "sim":
            recent = [row for row in rows if row["segmento"] == "validacao"]
            summary = summarize(recent)
            count, touch_error, expected_error = independent_error(recent, 13.0)
            summary.update({"variante": params.name, "universo": universe_name, "segmentos": "validacao",
                            "blocos_indep": count, "ep_toca13_pp": touch_error, "ep_esperado13": expected_error,
                            "params": output["summary"]["params"]})
            summaries.append(summary)
    for params in candidates:
        mine = [row for row in all_rows if row["variante"] == params.name]
        for label, selected in (("V1+V2 inteiro", mine),
                                ("V1+V2 ≥ 2026-05-01", [row for row in mine if row["segmento"] == "validacao"])):
            summary = summarize(selected)
            count, touch_error, expected_error = independent_error(selected, 13.0)
            summary.update({"variante": params.name, "universo": "todos", "segmentos": label, "blocos_indep": count,
                            "ep_toca13_pp": touch_error, "ep_esperado13": expected_error, "params": ""})
            summaries.append(summary)
    print_table(summaries)
    write_summary_csv(summaries, os.path.join(REPORTS_DIR, "e11-momentum-validacao.csv"))
    frame = pandas.DataFrame(all_rows).drop(columns=["ret_trades", "saidas"])
    frame.to_csv(os.path.join(REPORTS_DIR, "e11-momentum-validacao-janelas.csv"), index=False, float_format="%.4f")


def diagnose_rows(rows: list) -> dict:
    """Por trimestre de início: janelas, toque 13, esperado c/ trava, % em USDT; e saídas (fatia, ganho médio)."""
    frame = pandas.DataFrame(rows)
    frame["trimestre"] = pandas.PeriodIndex(pandas.to_datetime(frame["inicio"]), freq="Q").astype(str)
    quarters = frame.groupby(["universo", "trimestre"]).apply(lambda group: pandas.Series({
        "janelas": len(group), "toca13_pct": 100 * group["dias_13"].notna().mean(),
        "esperado13": group["travado_13"].mean(), "sem_trava_medio": group["final"].mean(),
        "pct_usdt": group["pct_usdt"].mean(), "abaixo9_pct": 100 * (group["travado_13"] < 9).mean()}),
        include_groups=False)
    exits = pandas.DataFrame([(reason, trade_return) for reasons, returns in zip(frame["saidas"], frame["ret_trades"])
                              for reason, trade_return in zip(reasons, returns)], columns=["saida", "retorno"])
    exit_table = exits.groupby("saida")["retorno"].agg(["count", "mean", "median"]) if len(exits) else exits
    return {"trimestres": quarters, "saidas": exit_table}


def mode_detail(arguments):
    variants = all_variants()
    if os.path.exists(FROZEN_PATH):
        with open(FROZEN_PATH, "r", encoding="utf-8") as handle:
            variants.update({values["name"]: Params(**values) for values in json.load(handle)["candidatas"]})
    for name in arguments.nomes:
        rows = window_rows(arguments.universo, variants[name], tuple(arguments.segmentos))
        diagnosis = diagnose_rows(rows)
        print(f"== {name} | {arguments.universo} | {arguments.segmentos}")
        print(diagnosis["trimestres"].round(2).to_string())
        print(diagnosis["saidas"].round(4).to_string())


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    subparsers = parser.add_subparsers(dest="modo", required=True)
    subparsers.add_parser("sanidade")
    calibrate = subparsers.add_parser("calibrar")
    calibrate.add_argument("--rodada", type=int, required=True)
    calibrate.add_argument("--processos", type=int, default=2)
    freeze = subparsers.add_parser("congelar")
    freeze.add_argument("--nomes", nargs="+", required=True)
    freeze.add_argument("--justificativa", required=True)
    detail = subparsers.add_parser("detalhe")
    detail.add_argument("--nomes", nargs="+", required=True)
    detail.add_argument("--universo", default="sim")
    detail.add_argument("--segmentos", nargs="+", default=["calibracao"])
    validate = subparsers.add_parser("validar")
    validate.add_argument("--processos", type=int, default=2)
    arguments = parser.parse_args()
    {"sanidade": mode_sanity, "calibrar": mode_calibrate, "congelar": mode_freeze,
     "validar": mode_validate, "detalhe": mode_detail}[arguments.modo](arguments)


if __name__ == "__main__":
    main()
