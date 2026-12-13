"""E11 / T-142 — seguir tendência / rompimento por moeda: simulador próprio, calibração, congelamento e validação.

Hipótese: entrar quando uma moeda rompe para cima com força (Donchian / squeeze, com confirmação opcional por volume,
força relativa e regime) e sair só quando a tendência quebra (chandelier por ATR, mínima de M períodos), ficando em
USDT quando o mercado está fraco. Meta: 11 USDT → 13 / 14 / 15 em até 25 dias.

Execução (protocolo E11):
* grade de 1h comum, alinhada a 00:00 UTC; velas de decisão de ``tf_hours`` (1h ou 4h) derivadas SEMPRE do 1h
  (só blocos completos); a vela ``b`` fecha no início da hora ``(b + 1) × tf``;
* decisão na vela FECHADA, execução na abertura da hora seguinte (+slippage 0,05%, taxa 0,1% por lado);
* stop intravela no pior caso O→L→H→C (na mesma hora o stop vence a meta); gap abaixo do stop sai na abertura;
* trava de meta (1 slot): a máxima da hora passa o preço que leva a equity líquida à meta com folga de 0,05% →
  vende em max(abertura, preço-alvo). Com 2 slots a meta é checada no close da hora e vendida na abertura seguinte;
* ordem mínima 5 USDT (abre só com ≥ 5,10 livres por slot), spot, sem alavancagem/short.

    python -m simulation.pesquisa.tendencia sanidade
    python -m simulation.pesquisa.tendencia calibrar --rodada 1
    python -m simulation.pesquisa.tendencia congelar --nomes A B C --justificativa "..."
    python -m simulation.pesquisa.tendencia validar
"""
from __future__ import annotations

import argparse
import datetime
import json
import multiprocessing
import os
import pickle
import time
import warnings
from dataclasses import asdict, dataclass, field, replace
from typing import Optional

import numpy
import pandas

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
REPORTS_DIR = os.path.join(ROOT, "simulation", "reports")
CACHE_DIR = os.path.join("D:" + os.sep, "binance_trade_work", "tmp", "e11_tendencia")
FROZEN_PATH = os.path.join(REPORTS_DIR, "e11-tendencia-congeladas.json")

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
CALIBRATION_END = "2026-04-30"       # janelas de calibração TERMINAM até aqui
VALIDATION_START = "2026-05-01"      # janelas de validação COMEÇAM a partir daqui
TOUCH_THROUGH = 0.0005
FEE = 0.001
SLIPPAGE = 0.0005
BUY_FACTOR = 1 + SLIPPAGE                      # preço de compra = abertura × (1 + slippage)
SELL_FACTOR = (1 - SLIPPAGE) * (1 - FEE)       # USDT líquido por unidade vendida = preço × fator
MIN_FREE_TO_OPEN = 5.10
ENTRY_FRACTION = 0.99


def date_to_ms(date_text: str) -> int:
    parsed = datetime.datetime.strptime(date_text[:10], "%Y-%m-%d").replace(tzinfo=datetime.timezone.utc)
    return int(parsed.timestamp() * 1000)


def ms_to_text(time_ms: int) -> str:
    return datetime.datetime.fromtimestamp(time_ms / 1000, tz=datetime.timezone.utc).strftime("%Y-%m-%d")


# ======================================================================================== dados
@dataclass
class HourlyData:
    universe_name: str
    symbols: list
    hour_open_time: numpy.ndarray     # [hora] int64, começa em 00:00 UTC
    open: numpy.ndarray               # [moeda, hora] (NaN = sem dado)
    high: numpy.ndarray
    low: numpy.ndarray
    close: numpy.ndarray
    volume: numpy.ndarray
    btc_close: numpy.ndarray          # [hora] BTC de data/sim (termômetro do mercado em todos os universos)
    data_end_ms: int                  # fim comum dos dados (mín. sobre as moedas do último open + 1h)

    def truncated(self, hour_count: int) -> "HourlyData":
        """Cópia só com as primeiras ``hour_count`` horas (teste de lookahead)."""
        return replace(self, hour_open_time=self.hour_open_time[:hour_count], open=self.open[:, :hour_count],
                       high=self.high[:, :hour_count], low=self.low[:, :hour_count],
                       close=self.close[:, :hour_count], volume=self.volume[:, :hour_count],
                       btc_close=self.btc_close[:hour_count])


def read_hourly(universe_name: str, coin: str) -> pandas.DataFrame:
    path = os.path.join(ROOT, "data", universe_name, f"{coin}USDT_1h.csv.gz")
    frame = pandas.read_csv(path, usecols=["open_time", "open", "high", "low", "close", "volume"])
    return frame.sort_values("open_time").drop_duplicates("open_time").reset_index(drop=True)


def build_hourly(universe_name: str) -> HourlyData:
    coins = UNIVERSES[universe_name]
    frames = {coin: read_hourly(universe_name, coin) for coin in coins}
    btc_frame = read_hourly("sim", "BTC")
    first_ms = min(int(frame.open_time.iloc[0]) for frame in frames.values())
    first_ms = first_ms // DAY_MS * DAY_MS
    last_ms = max(int(frame.open_time.iloc[-1]) for frame in frames.values())
    hour_open_time = numpy.arange(first_ms, last_ms + 1, HOUR_MS, dtype=numpy.int64)
    shape = (len(coins), len(hour_open_time))
    arrays = {column: numpy.full(shape, numpy.nan) for column in ("open", "high", "low", "close", "volume")}
    for coin_index, coin in enumerate(coins):
        frame = frames[coin]
        positions = ((frame.open_time.to_numpy() - first_ms) // HOUR_MS).astype(int)
        for column in arrays:
            arrays[column][coin_index, positions] = frame[column].to_numpy(dtype=float)
    btc_close = numpy.full(len(hour_open_time), numpy.nan)
    btc_positions = (btc_frame.open_time.to_numpy() - first_ms) // HOUR_MS
    inside = (btc_positions >= 0) & (btc_positions < len(hour_open_time))
    btc_close[btc_positions[inside].astype(int)] = btc_frame["close"].to_numpy(dtype=float)[inside]
    data_end = int(min(int(frame.open_time.iloc[-1]) for frame in frames.values()) + HOUR_MS)
    return HourlyData(universe_name, [f"{coin}USDT" for coin in coins], hour_open_time, arrays["open"],
                      arrays["high"], arrays["low"], arrays["close"], arrays["volume"], btc_close, data_end)


LOADED = {}


def load_hourly(universe_name: str) -> HourlyData:
    if universe_name not in LOADED:
        os.makedirs(CACHE_DIR, exist_ok=True)
        cache_path = os.path.join(CACHE_DIR, f"horario_{universe_name}.pkl")
        if os.path.exists(cache_path):
            with open(cache_path, "rb") as handle:
                LOADED[universe_name] = HourlyData(**pickle.load(handle))
        else:
            built = build_hourly(universe_name)
            with open(cache_path, "wb") as handle:
                pickle.dump(dict(vars(built)), handle, protocol=pickle.HIGHEST_PROTOCOL)
            LOADED[universe_name] = built
    return LOADED[universe_name]


def resample_bars(hourly: HourlyData, tf_hours: int) -> dict:
    """Velas de ``tf_hours`` a partir do 1h, alinhadas a 00:00 UTC. Bloco incompleto (alguma hora sem dado ou bloco
    final cortado) vira NaN: só vela fechada e completa conta."""
    bar_count = hourly.close.shape[1] // tf_hours
    usable = bar_count * tf_hours
    coin_count = hourly.close.shape[0]

    def blocks(values):
        return values[:, :usable].reshape(coin_count, bar_count, tf_hours)

    open_blocks, high_blocks, low_blocks = blocks(hourly.open), blocks(hourly.high), blocks(hourly.low)
    close_blocks, volume_blocks = blocks(hourly.close), blocks(hourly.volume)
    complete = numpy.isfinite(close_blocks).all(axis=2)
    with numpy.errstate(all="ignore"), warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        bars = {"open": open_blocks[:, :, 0].copy(), "high": numpy.nanmax(high_blocks, axis=2),
                "low": numpy.nanmin(low_blocks, axis=2), "close": close_blocks[:, :, -1].copy(),
                "volume": numpy.nansum(volume_blocks, axis=2)}
    for column in bars:
        bars[column] = numpy.where(complete, bars[column], numpy.nan)
    btc_blocks = hourly.btc_close[:usable].reshape(bar_count, tf_hours)
    bars["btc_close"] = numpy.where(numpy.isfinite(btc_blocks).all(axis=1), btc_blocks[:, -1], numpy.nan)
    bars["tf_hours"] = tf_hours
    return bars


# =================================================================================== parâmetros
@dataclass(frozen=True)
class TrendParams:
    name: str = "base"
    tf_hours: int = 4                       # vela de decisão (1 ou 4)
    entry: str = "donchian"                 # donchian | squeeze | none | hold
    donchian_bars: int = 60                 # rompimento: close > máxima das N velas anteriores
    volume_mult: float = 0.0                # 0 = sem filtro; senão volume da vela ≥ mult × média de volume_bars
    volume_bars: int = 20
    squeeze_bars: int = 20                  # Bollinger(20, 2): largura
    squeeze_lookback: int = 120             # largura no quantil ≤ q das últimas L velas ...
    squeeze_quantile: float = 0.2
    squeeze_recent: int = 6                 # ... em alguma das últimas R velas antes do rompimento
    coin_ema_bars: Optional[int] = None     # filtro da moeda: close > EMA(N)
    rs_bars: Optional[int] = None           # força relativa: retorno de R velas da moeda > o do BTC
    regime: Optional[str] = None            # None | btc_ema | breadth
    regime_ema_bars: int = 120
    breadth_min_frac: float = 0.5
    regime_exit: bool = False               # vende quando o regime desliga
    pick: str = "momentum"                  # momentum (retorno de pick_bars) | breakout (distância em ATR)
    pick_bars: int = 42
    atr_bars: int = 14
    initial_stop_atr: float = 2.0
    initial_stop_cap_pct: Optional[float] = None   # stop inicial no máximo X% abaixo da entrada
    chandelier_atr: float = 3.0             # stop = máxima desde a entrada − k × ATR (só sobe)
    exit_low_bars: Optional[int] = None     # sai se close < mínima das M velas anteriores
    tighten_equity: Optional[float] = None  # equity ≥ X → chandelier passa a tighten_atr
    tighten_atr: float = 1.5
    min_atr_pct: float = 0.0                # só entra se ATR/close ≥ X%
    loss_lock: Optional[float] = None       # equity < X no close → vende e para a janela
    slots: int = 1
    hold_coin: Optional[str] = None         # entry="hold": compra esta moeda no início e segura (sanidade)

    def with_(self, **changes) -> "TrendParams":
        return replace(self, **changes)


# =================================================================================== indicadores
def rolling_previous_max(values: numpy.ndarray, bars: int) -> numpy.ndarray:
    frame = pandas.DataFrame(values.T)
    return frame.rolling(bars, min_periods=bars).max().shift(1).to_numpy().T


def rolling_previous_min(values: numpy.ndarray, bars: int) -> numpy.ndarray:
    frame = pandas.DataFrame(values.T)
    return frame.rolling(bars, min_periods=bars).min().shift(1).to_numpy().T


def exponential_average_rows(values: numpy.ndarray, span: int) -> numpy.ndarray:
    frame = pandas.DataFrame(values.T)
    return frame.ewm(span=span, adjust=False, min_periods=span, ignore_na=True).mean().to_numpy().T


def wilder_atr(bars: dict, length: int) -> numpy.ndarray:
    previous_close = numpy.concatenate([numpy.full((bars["close"].shape[0], 1), numpy.nan), bars["close"][:, :-1]],
                                       axis=1)
    with numpy.errstate(all="ignore"):
        true_range = numpy.fmax(bars["high"] - bars["low"],
                                numpy.fmax(numpy.abs(bars["high"] - previous_close),
                                           numpy.abs(bars["low"] - previous_close)))
    true_range = numpy.where(numpy.isfinite(bars["close"]), true_range, numpy.nan)
    frame = pandas.DataFrame(true_range.T)
    return frame.ewm(alpha=1 / length, adjust=False, min_periods=length, ignore_na=True).mean().to_numpy().T


@dataclass
class Signals:
    tf_hours: int
    entry: numpy.ndarray        # [moeda, vela] bool: decisão de compra no fechamento da vela
    score: numpy.ndarray        # [moeda, vela] para escolher entre as que dispararam
    exit_signal: numpy.ndarray  # [moeda, vela] bool: quebra de tendência (mínima de M)
    regime_ok: numpy.ndarray    # [vela] bool
    atr: numpy.ndarray          # [moeda, vela]
    any_entry_hours: numpy.ndarray   # horas (índice da grade 1h) em que há alguma entrada possível


def compute_signals(hourly: HourlyData, params: TrendParams) -> Signals:
    """Tudo na vela ``b`` usa só velas ≤ b (fechadas). A decisão vale no início da hora ``(b + 1) × tf``."""
    bars = resample_bars(hourly, params.tf_hours)
    close = bars["close"]
    atr = wilder_atr(bars, params.atr_bars)
    coin_count, bar_count = close.shape
    with numpy.errstate(all="ignore"):
        if params.entry in ("donchian", "squeeze"):
            channel_high = rolling_previous_max(bars["high"], params.donchian_bars)
            entry = close > channel_high
            if params.entry == "squeeze":
                frame = pandas.DataFrame(close.T)
                middle = frame.rolling(params.squeeze_bars, min_periods=params.squeeze_bars).mean()
                deviation = frame.rolling(params.squeeze_bars, min_periods=params.squeeze_bars).std(ddof=0)
                width = (4 * deviation / middle)
                width_quantile = width.rolling(params.squeeze_lookback, min_periods=params.squeeze_lookback).quantile(
                    params.squeeze_quantile)
                squeezed = (width <= width_quantile).astype(float)
                recently_squeezed = squeezed.shift(1).rolling(params.squeeze_recent, min_periods=1).max() > 0
                upper_band = (middle + 2 * deviation).to_numpy().T
                entry = recently_squeezed.to_numpy().T & (close > upper_band) & (close > channel_high)
            breakout_score = (close - channel_high) / atr
        else:
            entry = numpy.zeros((coin_count, bar_count), dtype=bool)
            breakout_score = numpy.zeros((coin_count, bar_count))
        if params.volume_mult > 0:
            average_volume = pandas.DataFrame(bars["volume"].T).rolling(
                params.volume_bars, min_periods=params.volume_bars).mean().shift(1).to_numpy().T
            entry = entry & (bars["volume"] >= params.volume_mult * average_volume)
        if params.coin_ema_bars:
            entry = entry & (close > exponential_average_rows(close, params.coin_ema_bars))
        if params.rs_bars:
            coin_return = close / numpy.roll(close, params.rs_bars, axis=1)
            btc_return = bars["btc_close"] / numpy.roll(bars["btc_close"], params.rs_bars)
            coin_return[:, :params.rs_bars] = numpy.nan
            entry = entry & (coin_return > btc_return[None, :])
        if params.min_atr_pct > 0:
            entry = entry & (100 * atr / close >= params.min_atr_pct)
        if params.pick == "momentum":
            shifted = numpy.roll(close, params.pick_bars, axis=1)
            shifted[:, :params.pick_bars] = numpy.nan
            score = close / shifted - 1
        else:
            score = breakout_score
        if params.regime == "btc_ema":
            btc_ema = exponential_average_rows(bars["btc_close"][None, :], params.regime_ema_bars)[0]
            regime_ok = bars["btc_close"] > btc_ema
        elif params.regime == "breadth":
            coin_ema = exponential_average_rows(close, params.regime_ema_bars)
            valid = numpy.isfinite(coin_ema) & numpy.isfinite(close)
            above = ((close > coin_ema) & valid).sum(axis=0)
            regime_ok = (valid.sum(axis=0) > 0) & (above >= params.breadth_min_frac * numpy.maximum(valid.sum(axis=0), 1))
        else:
            regime_ok = numpy.ones(bar_count, dtype=bool)
        if params.exit_low_bars:
            exit_signal = close < rolling_previous_min(bars["low"], params.exit_low_bars)
        else:
            exit_signal = numpy.zeros((coin_count, bar_count), dtype=bool)
    entry = entry & numpy.isfinite(atr) & numpy.isfinite(close) & regime_ok[None, :]
    score = numpy.where(numpy.isfinite(score), score, -numpy.inf)
    entry_bars = numpy.flatnonzero(entry.any(axis=0))
    any_entry_hours = (entry_bars + 1) * params.tf_hours
    return Signals(params.tf_hours, entry, score, exit_signal, regime_ok, atr, any_entry_hours.astype(numpy.int64))


# ==================================================================================== janela
def liquidation(usdt: float, positions: list, prices: numpy.ndarray) -> float:
    total = usdt
    for position in positions:
        price = prices[position["coin"]]
        if not numpy.isfinite(price):
            price = position["last_price"]
        total += position["quantity"] * price * SELL_FACTOR
    return total


def run_window(hourly: HourlyData, signals: Signals, params: TrendParams, start_ms: int, end_ms: int,
               goals: tuple = GOALS, keep_trades: bool = False) -> dict:
    """Uma janela de ``start_ms`` a ``end_ms`` partindo de 11 USDT. Registra o primeiro toque de cada meta
    (valor realizado se vendesse ali) e o saldo no fim (marcado a mercado no close da última hora, líquido)."""
    tf_hours = signals.tf_hours
    first_hour = int((start_ms - hourly.hour_open_time[0]) // HOUR_MS)
    end_hour = int((end_ms - hourly.hour_open_time[0]) // HOUR_MS)     # exclusivo
    open_prices, high_prices, low_prices, close_prices = hourly.open, hourly.high, hourly.low, hourly.close
    usdt = INITIAL_USDT
    positions = []
    trades = []
    touches = {goal: None for goal in goals}
    stopped_reason = None
    minimum_equity = INITIAL_USDT
    hours_flat = 0
    last_close_equity = INITIAL_USDT
    hour = first_hour

    def close_position(position, price, hour_index, reason):
        nonlocal usdt
        proceeds = position["quantity"] * price * SELL_FACTOR
        usdt += proceeds
        if keep_trades:
            trades.append({"moeda": hourly.symbols[position["coin"]], "entrada_h": position["entry_hour"],
                           "saida_h": hour_index, "preco_entrada": position["entry_price"], "preco_saida": price,
                           "pct_liquido": 100 * (proceeds / position["cost"] - 1), "motivo": reason,
                           "horas": hour_index - position["entry_hour"]})
        else:
            trades.append(None)

    def record_after_sale(hour_index):
        if not positions:
            for goal in goals:
                if touches[goal] is None and usdt >= goal:
                    touches[goal] = (hour_index, usdt)

    if params.entry == "hold":
        coin_index = hourly.symbols.index(f"{params.hold_coin}USDT")
        price = open_prices[coin_index, first_hour] * BUY_FACTOR
        spend = usdt * ENTRY_FRACTION
        positions.append({"coin": coin_index, "quantity": spend * (1 - FEE) / price, "entry_price": price,
                          "cost": spend, "stop": -numpy.inf, "highest": price, "entry_hour": first_hour,
                          "last_price": price})
        usdt -= spend

    while hour < end_hour:
        if not positions and stopped_reason is None and params.entry not in ("none", "hold"):
            # parado em USDT: equity constante; pula até a próxima hora com sinal de entrada
            next_position = int(numpy.searchsorted(signals.any_entry_hours, hour))
            if next_position >= len(signals.any_entry_hours):
                hours_flat += end_hour - hour
                break
            next_hour = int(signals.any_entry_hours[next_position])
            if next_hour >= end_hour:
                hours_flat += end_hour - hour
                break
            hours_flat += next_hour - hour
            hour = next_hour
        elif stopped_reason is not None or (not positions and params.entry == "none"):
            hours_flat += end_hour - hour
            break

        # ---- início da hora: decisões com dados até o close da hora anterior, execução na abertura desta hora
        hour_open = open_prices[:, hour]
        if positions:
            if params.loss_lock is not None and last_close_equity < params.loss_lock:
                for position in list(positions):
                    price = hour_open[position["coin"]]
                    price = position["last_price"] if not numpy.isfinite(price) else price
                    close_position(position, price, hour, "TRAVA_PERDA")
                    positions.remove(position)
                stopped_reason = "TRAVA_PERDA"
                continue
            if params.slots > 1:
                untouched = [goal for goal in goals if touches[goal] is None and last_close_equity >= goal]
                if untouched:
                    realized = liquidation(usdt, positions, hour_open)
                    for goal in untouched:
                        touches[goal] = (hour, realized)
        is_decision_hour = hour % tf_hours == 0
        bar_index = hour // tf_hours - 1
        if is_decision_hour and bar_index >= 0 and params.entry not in ("none", "hold"):
            for position in list(positions):
                coin_index = position["coin"]
                regime_off = params.regime_exit and not signals.regime_ok[bar_index]
                if (signals.exit_signal[coin_index, bar_index] or regime_off) and numpy.isfinite(hour_open[coin_index]):
                    close_position(position, hour_open[coin_index], hour, "REGIME" if regime_off else "MINIMA")
                    positions.remove(position)
                    record_after_sale(hour)
            free_slots = params.slots - len(positions)
            if free_slots > 0:
                candidates = numpy.flatnonzero(signals.entry[:, bar_index] & numpy.isfinite(hour_open))
                held = {position["coin"] for position in positions}
                candidates = [coin_index for coin_index in candidates if coin_index not in held]
                candidates.sort(key=lambda coin_index: -signals.score[coin_index, bar_index])
                for coin_index in candidates[:free_slots]:
                    if params.slots > 1 and not positions and usdt / params.slots >= MIN_FREE_TO_OPEN:
                        spend = usdt * ENTRY_FRACTION / params.slots
                    else:
                        spend = usdt * ENTRY_FRACTION
                    if usdt < MIN_FREE_TO_OPEN:
                        break
                    price = hour_open[coin_index] * BUY_FACTOR
                    atr_value = signals.atr[coin_index, bar_index]
                    stop = price - params.initial_stop_atr * atr_value
                    if params.initial_stop_cap_pct is not None:
                        stop = max(stop, price * (1 - params.initial_stop_cap_pct / 100))
                    positions.append({"coin": coin_index, "quantity": spend * (1 - FEE) / price,
                                      "entry_price": price, "cost": spend, "stop": stop,
                                      "highest": hour_open[coin_index], "entry_hour": hour, "last_price": price})
                    usdt -= spend

        # ---- dentro da hora: O → L → H → C
        sold_this_hour = False
        for position in list(positions):
            coin_index = position["coin"]
            low_value = low_prices[coin_index, hour]
            if not numpy.isfinite(low_value):
                continue
            if hour_open[coin_index] <= position["stop"]:
                close_position(position, hour_open[coin_index], hour, "STOP")
                positions.remove(position)
                sold_this_hour = True
            elif low_value <= position["stop"]:
                close_position(position, position["stop"], hour, "STOP")
                positions.remove(position)
                sold_this_hour = True
        if sold_this_hour:
            record_after_sale(hour)
        if params.slots == 1 and positions:
            position = positions[0]
            coin_index = position["coin"]
            high_value = high_prices[coin_index, hour]
            if numpy.isfinite(high_value):
                for goal in goals:
                    if touches[goal] is not None:
                        continue
                    target_price = (goal - usdt) / (position["quantity"] * SELL_FACTOR)
                    if high_value >= target_price * (1 + TOUCH_THROUGH):
                        fill_price = max(hour_open[coin_index], target_price)
                        touches[goal] = (hour, usdt + position["quantity"] * fill_price * SELL_FACTOR)

        # ---- fim da hora: marca a mercado, atualiza chandelier (vale a partir da próxima hora)
        hour_close = close_prices[:, hour]
        for position in positions:
            coin_index = position["coin"]
            if numpy.isfinite(hour_close[coin_index]):
                position["last_price"] = hour_close[coin_index]
                position["highest"] = max(position["highest"], high_prices[coin_index, hour])
        last_close_equity = liquidation(usdt, positions, hour_close)
        minimum_equity = min(minimum_equity, last_close_equity)
        if not positions:
            hours_flat += 1
        if params.entry not in ("none", "hold"):
            next_bar = (hour + 1) // tf_hours - 1
            multiplier = params.chandelier_atr
            if params.tighten_equity is not None and last_close_equity >= params.tighten_equity:
                multiplier = params.tighten_atr
            for position in positions:
                atr_value = signals.atr[position["coin"], next_bar] if next_bar >= 0 else numpy.nan
                if numpy.isfinite(atr_value):
                    position["stop"] = max(position["stop"], position["highest"] - multiplier * atr_value)
        hour += 1

    final_usdt = liquidation(usdt, positions, close_prices[:, end_hour - 1]) if positions else usdt
    return {"final_usdt": final_usdt, "touches": touches, "trade_count": len(trades), "parou": stopped_reason,
            "min_equity": minimum_equity, "trades": trades,
            "pct_usdt": 100 * hours_flat / max(end_hour - first_hour, 1)}


# ==================================================================================== janelas
def build_windows(universe_name: str) -> list:
    hourly = load_hourly(universe_name)
    calibration_end, validation_start = date_to_ms(CALIBRATION_END), date_to_ms(VALIDATION_START)
    windows = []
    window_start = date_to_ms(SIMULATION_START)
    while window_start + WINDOW_DAYS * DAY_MS <= hourly.data_end_ms:
        window_end = window_start + WINDOW_DAYS * DAY_MS
        if window_end <= calibration_end:
            windows.append(("calibracao", window_start, window_end))
        elif window_start >= validation_start:
            windows.append(("validacao", window_start, window_end))
        else:
            windows.append(("ponte", window_start, window_end))     # nem calibração nem V1 (só V2 "inteiro")
        window_start += DAY_MS
    return windows


def window_rows(universe_name: str, params: TrendParams, segments=("calibracao",), keep_trades: bool = False) -> list:
    hourly = load_hourly(universe_name)
    signals = compute_signals(hourly, params)
    rows = []
    for segment, start_ms, end_ms in build_windows(universe_name):
        if segment not in segments:
            continue
        result = run_window(hourly, signals, params, start_ms, end_ms, keep_trades=keep_trades)
        row = {"universo": universe_name, "segmento": segment, "inicio": ms_to_text(start_ms),
               "final": result["final_usdt"], "trades": result["trade_count"], "min_equity": result["min_equity"],
               "parou": result["parou"], "pct_usdt": result["pct_usdt"]}
        first_hour = int((start_ms - hourly.hour_open_time[0]) // HOUR_MS)
        for goal, touch in result["touches"].items():
            row[f"dias_{goal:g}"] = None if touch is None else (touch[0] - first_hour + 1) / 24
            row[f"venda_{goal:g}"] = None if touch is None else touch[1]
        if keep_trades:
            row["lista_trades"] = result["trades"]
        rows.append(row)
    return rows


def basket_rows(universe_name: str, segments=("validacao",)) -> list:
    """Segurar a cesta igual-ponderada (teórica), como no E10: compra no close da hora anterior ao início."""
    hourly = load_hourly(universe_name)
    closes = pandas.DataFrame(hourly.close.T).ffill().to_numpy().T
    rows = []
    for segment, start_ms, end_ms in build_windows(universe_name):
        if segment not in segments:
            continue
        first = int((start_ms - hourly.hour_open_time[0]) // HOUR_MS) - 1
        last = int((end_ms - hourly.hour_open_time[0]) // HOUR_MS) - 1
        base = closes[:, first]
        valid = numpy.isfinite(base)
        path = numpy.nanmean(closes[valid, first + 1:last + 1] / base[valid, None], axis=0)
        equity = INITIAL_USDT / ((1 + SLIPPAGE) * (1 + FEE)) * path * SELL_FACTOR
        row = {"universo": universe_name, "segmento": segment, "inicio": ms_to_text(start_ms),
               "final": float(equity[-1]), "trades": 1, "min_equity": float(numpy.min(equity)), "parou": None,
               "pct_usdt": 0.0}
        for goal in GOALS:
            hit = numpy.flatnonzero(equity >= goal)
            row[f"dias_{goal:g}"] = None if not len(hit) else (int(hit[0]) + 1) / 24
            row[f"venda_{goal:g}"] = None if not len(hit) else float(equity[hit[0]])
        rows.append(row)
    return rows


# ==================================================================================== métricas
def summarize(rows: list) -> dict:
    frame = pandas.DataFrame(rows)
    finals = frame["final"].to_numpy(dtype=float)
    summary = {"janelas": len(frame), "final_medio": float(finals.mean()), "final_mediano": float(numpy.median(finals)),
               "pct_final_abaixo9": 100 * float(numpy.mean(finals < 9)),
               "pct_final_abaixo11": 100 * float(numpy.mean(finals < 11)), "final_pior": float(finals.min()),
               "trades_por_janela": float(frame["trades"].mean()), "pct_tempo_usdt": float(frame["pct_usdt"].mean()),
               "min_equity_p10": float(numpy.percentile(frame["min_equity"], 10))}
    for goal in GOALS:
        key = f"{goal:g}"
        success = frame[f"dias_{key}"].notna().to_numpy()
        locked = numpy.where(success, frame[f"venda_{key}"].fillna(0).to_numpy(dtype=float), finals)
        summary[f"toca{key}"] = 100 * float(success.mean())
        summary[f"dias{key}_mediana"] = float(frame[f"dias_{key}"].dropna().median()) if success.any() else None
        summary[f"esperado{key}"] = float(locked.mean())
        summary[f"mediana{key}"] = float(numpy.median(locked))
        summary[f"abaixo9_trava{key}"] = 100 * float(numpy.mean(locked < 9))
        summary[f"abaixo11_trava{key}"] = 100 * float(numpy.mean(locked < 11))
    return summary


def independent_error(rows: list, goal: float) -> tuple:
    """Erro-padrão (toque %, esperado com trava) só com janelas que não se sobrepõem (passo 25 d), média dos 25
    deslocamentos; feito por universo e combinado (variâncias somam com pesos)."""
    frame = pandas.DataFrame(rows)
    key = f"{goal:g}"
    universe_groups = list(frame.groupby("universo")) if "universo" in frame else [("x", frame)]
    total = len(frame)
    touch_variance, expected_variance = 0.0, 0.0
    for _universe, group in universe_groups:
        group = group.reset_index(drop=True)
        estimates = []
        for offset in range(WINDOW_DAYS):
            subset = group.iloc[offset::WINDOW_DAYS]
            if len(subset) < 2:
                continue
            success = subset[f"dias_{key}"].notna().to_numpy()
            locked = numpy.where(success, subset[f"venda_{key}"].fillna(0).to_numpy(dtype=float),
                                 subset["final"].to_numpy(dtype=float))
            estimates.append((len(subset), success.std(ddof=1), locked.std(ddof=1)))
        if not estimates:
            continue
        count = numpy.mean([estimate[0] for estimate in estimates])
        weight = len(group) / total
        touch_variance += weight ** 2 * (numpy.mean([estimate[1] for estimate in estimates]) ** 2) / count
        expected_variance += weight ** 2 * (numpy.mean([estimate[2] for estimate in estimates]) ** 2) / count
    return 100 * float(numpy.sqrt(touch_variance)), float(numpy.sqrt(expected_variance))


def passes_criterion(summary: dict) -> bool:
    return summary["toca13"] >= 50 and summary["esperado13"] >= 11.5 and summary["abaixo9_trava13"] <= 5


# =================================================================================== variantes
def V(name: str, **changes) -> TrendParams:
    return TrendParams(name=name, **changes)


def load_round(round_number: int) -> list:
    from simulation.pesquisa import tendencia_variantes
    return tendencia_variantes.RODADAS[round_number]


def all_variants() -> dict:
    from simulation.pesquisa import tendencia_variantes
    return {params.name: params for round_list in tendencia_variantes.RODADAS.values() for params in round_list}


def variant_job(job: tuple) -> dict:
    universe_name, params, segments = job
    started = time.time()
    rows = window_rows(universe_name, params, segments)
    return {"params": params, "universo": universe_name, "rows": rows, "segundos": time.time() - started}


def run_jobs(jobs: list, processes: int = 2) -> list:
    if processes <= 1 or len(jobs) == 1:
        return [variant_job(job) for job in jobs]
    with multiprocessing.Pool(processes) as pool:
        return pool.map(variant_job, jobs, chunksize=1)


def summary_line(params: TrendParams, rows: list) -> dict:
    summary = summarize(rows)
    touch_error, expected_error = independent_error(rows, 13.0)
    line = {"variante": params.name}
    line.update({key: (round(value, 4) if isinstance(value, float) else value) for key, value in summary.items()})
    line["ep_toca13"] = round(touch_error, 2)
    line["ep_esperado13"] = round(expected_error, 3)
    line["passa_criterio"] = passes_criterion(summary)
    line["parametros"] = json.dumps({key: value for key, value in asdict(params).items() if key != "name"
                                     and value != getattr(TrendParams(), key)}, ensure_ascii=False)
    return line


# ======================================================================================= modos
def mode_sanity(arguments):
    lines = []
    for universe_name in ("sim", "sim2", "sim3"):
        windows = build_windows(universe_name)
        counts = {segment: sum(1 for window in windows if window[0] == segment) for segment in
                  ("calibracao", "ponte", "validacao")}
        basket = summarize(basket_rows(universe_name, ("validacao",)))
        usdt = summarize(window_rows(universe_name, V("USDT", entry="none"), ("validacao",)))
        lines.append({"universo": universe_name, **counts, "cesta_toca13": round(basket["toca13"], 1),
                      "cesta_esperado13": round(basket["esperado13"], 3), "usdt_final_medio": usdt["final_medio"],
                      "usdt_toca13": usdt["toca13"]})
        print(lines[-1], flush=True)
    all_basket = []
    for universe_name in ("sim", "sim2", "sim3"):
        all_basket += basket_rows(universe_name, ("validacao",))
    pooled = summarize(all_basket)
    print({"cesta_validacao_3_universos_toca13": round(pooled["toca13"], 2), "toca14": round(pooled["toca14"], 2),
           "toca15": round(pooled["toca15"], 2), "esperado13": round(pooled["esperado13"], 3)})
    # segurar uma moeda pelo simulador (entrada na abertura, sem stop) × cálculo direto do close
    hourly = load_hourly("sim")
    for coin in ("BTC", "SOL"):
        params = V(f"hold {coin}", entry="hold", hold_coin=coin)
        signals = compute_signals(hourly, params)
        differences = []
        closes = hourly.close[hourly.symbols.index(f"{coin}USDT")]
        opens = hourly.open[hourly.symbols.index(f"{coin}USDT")]
        for segment, start_ms, end_ms in build_windows("sim")[::10]:
            first = int((start_ms - hourly.hour_open_time[0]) // HOUR_MS)
            last = int((end_ms - hourly.hour_open_time[0]) // HOUR_MS) - 1
            if not (numpy.isfinite(opens[first]) and numpy.isfinite(closes[last])):
                continue
            simulated = run_window(hourly, signals, params, start_ms, end_ms)["final_usdt"]
            direct = 11 * (1 - ENTRY_FRACTION) + 11 * ENTRY_FRACTION * (1 - FEE) / (opens[first] * BUY_FACTOR) \
                * closes[last] * SELL_FACTOR
            differences.append(abs(simulated - direct))
        print({"hold": coin, "janelas": len(differences), "diferenca_max_usdt": float(numpy.max(differences))})


def mode_calibrate(arguments):
    variants = load_round(arguments.rodada)
    jobs = [("sim", params, ("calibracao",)) for params in variants]
    started = time.time()
    results = run_jobs(jobs, arguments.processos)
    lines = [summary_line(result["params"], result["rows"]) for result in results]
    output = os.path.join(REPORTS_DIR, "e11-tendencia-calibracao.csv")
    frame = pandas.DataFrame(lines)
    frame.insert(0, "rodada", arguments.rodada)
    if os.path.exists(output):
        previous = pandas.read_csv(output)
        previous = previous[~previous["variante"].isin(frame["variante"])]
        frame = pandas.concat([previous, frame], ignore_index=True)
    frame.to_csv(output, index=False)
    columns = ["variante", "toca13", "toca14", "toca15", "esperado13", "esperado15", "abaixo9_trava13", "pct_final_abaixo9",
               "trades_por_janela", "pct_tempo_usdt", "ep_toca13"]
    shown = pandas.DataFrame(lines)[columns].sort_values("toca13", ascending=False)
    with pandas.option_context("display.width", 250, "display.max_columns", 30, "display.max_rows", 300):
        print(shown.to_string(index=False))
    print(f"{len(lines)} variantes em {time.time() - started:.0f}s; CSV: {output}")


def mode_freeze(arguments):
    if os.path.exists(FROZEN_PATH) and not arguments.force:
        raise SystemExit("já congelado: " + FROZEN_PATH)
    variants = all_variants()
    frozen = {"congelado_em": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
              "justificativa": arguments.justificativa, "candidatas": []}
    for name in arguments.nomes:
        frozen["candidatas"].append(asdict(variants[name]))
    calibration = pandas.read_csv(os.path.join(REPORTS_DIR, "e11-tendencia-calibracao.csv"))
    frozen["variantes_testadas_na_calibracao"] = int(len(calibration))
    with open(FROZEN_PATH, "w", encoding="utf-8") as handle:
        json.dump(frozen, handle, ensure_ascii=False, indent=2)
    print(json.dumps(frozen, ensure_ascii=False, indent=2))


def frozen_params() -> list:
    with open(FROZEN_PATH, encoding="utf-8") as handle:
        frozen = json.load(handle)
    return [TrendParams(**candidate) for candidate in frozen["candidatas"]]


def mode_validate(arguments):
    candidates = frozen_params()
    segments_v2 = ("calibracao", "ponte", "validacao")
    jobs = []
    for params in candidates:
        jobs.append(("sim", params, ("validacao",)))
        jobs.append(("sim2", params, segments_v2))
        jobs.append(("sim3", params, segments_v2))
    results = run_jobs(jobs, arguments.processos)
    os.makedirs(CACHE_DIR, exist_ok=True)
    with open(os.path.join(CACHE_DIR, "validacao_rows.pkl"), "wb") as handle:
        pickle.dump(results, handle)
    lines = []
    for params in candidates:
        rows_by_universe = {result["universo"]: result["rows"] for result in results if result["params"].name == params.name}
        v1 = rows_by_universe["sim"]
        v2 = rows_by_universe["sim2"] + rows_by_universe["sim3"]
        v2_recent = [row for row in v2 if row["segmento"] == "validacao"]
        cuts = {"V1 sim ≥2026-05": v1, "V2 sim2+sim3 inteiro": v2, "V2 recorte ≥2026-05": v2_recent,
                "V1+V2 (sim≥05 + sim2/sim3 inteiros)": v1 + v2, "V1+V2 recorte ≥2026-05": v1 + v2_recent,
                "sim2 inteiro": rows_by_universe["sim2"], "sim3 inteiro": rows_by_universe["sim3"]}
        for cut_name, rows in cuts.items():
            line = {"recorte": cut_name, **summary_line(params, rows)}
            lines.append(line)
    output = os.path.join(REPORTS_DIR, "e11-tendencia-validacao.csv")
    pandas.DataFrame(lines).to_csv(output, index=False)
    columns = ["recorte", "variante", "janelas", "toca13", "toca14", "toca15", "esperado13", "esperado14", "esperado15",
               "abaixo9_trava13", "pct_final_abaixo9", "ep_toca13", "ep_esperado13", "trades_por_janela",
               "pct_tempo_usdt", "passa_criterio"]
    with pandas.option_context("display.width", 300, "display.max_columns", 30):
        print(pandas.DataFrame(lines)[columns].to_string(index=False))
    print("CSV:", output)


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
    freeze.add_argument("--force", action="store_true")
    validate = subparsers.add_parser("validar")
    validate.add_argument("--processos", type=int, default=2)
    subparsers.add_parser("diagnostico")
    arguments = parser.parse_args()
    {"sanidade": mode_sanity, "calibrar": mode_calibrate, "congelar": mode_freeze, "validar": mode_validate,
     "diagnostico": mode_diagnose}[
        arguments.modo](arguments)



# ================================================================================ diagnóstico
def continuous_trades(universe_name: str, params: TrendParams, start_text: str) -> list:
    """Uma rodada contínua (sem trava de perda nem de meta) do início dado até o fim dos dados: estatística por
    trade sem repetir o mesmo trade em janelas sobrepostas."""
    hourly = load_hourly(universe_name)
    params = params.with_(loss_lock=None)
    signals = compute_signals(hourly, params)
    result = run_window(hourly, signals, params, date_to_ms(start_text), hourly.data_end_ms, goals=(), keep_trades=True)
    for trade in result["trades"]:
        trade["universo"] = universe_name
        trade["variante"] = params.name
    return result["trades"]


def mode_diagnose(arguments):
    candidates = frozen_params()
    cuts = {"V1": [("sim", ("validacao",))], "V2": [("sim2", ("calibracao", "ponte", "validacao")),
                                                    ("sim3", ("calibracao", "ponte", "validacao"))]}
    # referências nas MESMAS janelas da validação
    basket = []
    for cut_name, parts in cuts.items():
        for universe_name, segments in parts:
            basket += basket_rows(universe_name, segments)
    reference = summarize(basket)
    touch_error, expected_error = independent_error(basket, 13.0)
    print("cesta V1+V2:", {key: round(reference[key], 3) for key in ("janelas", "toca13", "toca14", "toca15",
                                                                    "esperado13", "abaixo9_trava13", "pct_final_abaixo9")},
          "ep", round(touch_error, 2), round(expected_error, 3))
    basket_by_start = {(row["universo"], row["inicio"]): row["final"] for row in basket}
    all_trades = []
    regime_lines = []
    for params in candidates:
        rows = []
        for parts in cuts.values():
            for universe_name, segments in parts:
                rows += window_rows(universe_name, params, segments)
        finals = numpy.array([row["final"] for row in rows])
        locked = numpy.array([row["venda_13"] if row["dias_13"] is not None else row["final"] for row in rows])
        touched = numpy.array([row["dias_13"] is not None for row in rows])
        failed_mean = float(finals[~touched].mean())
        print(f"\n== {params.name}: falhas (não tocou 13) terminam em média {failed_mean:.3f}; "
              f"sem vantagem (martingale) o toque seria (11 − F)/(13 − F) = {100 * (11 - failed_mean) / (13 - failed_mean):.1f}%"
              f" contra {100 * touched.mean():.1f}% observado; dias até tocar 13 (mediana) "
              f"{numpy.median([row['dias_13'] for row in rows if row['dias_13'] is not None]):.1f}")
        basket_finals = numpy.array([basket_by_start[(row["universo"], row["inicio"])] for row in rows])
        terciles = numpy.percentile(basket_finals, [33.33, 66.67])
        for label, mask in (("cesta em queda (terço inferior)", basket_finals <= terciles[0]),
                            ("cesta lateral (terço do meio)", (basket_finals > terciles[0]) & (basket_finals <= terciles[1])),
                            ("cesta em alta (terço superior)", basket_finals > terciles[1])):
            line = {"variante": params.name, "regime": label, "janelas": int(mask.sum()),
                    "cesta_final_medio": round(float(basket_finals[mask].mean()), 3),
                    "toca13": round(100 * float(touched[mask].mean()), 1),
                    "esperado13": round(float(locked[mask].mean()), 3),
                    "pct_tempo_usdt": round(float(numpy.mean([row["pct_usdt"] for row, flag in zip(rows, mask) if flag])), 1)}
            regime_lines.append(line)
            print(line)
        for universe_name, start_text in (("sim", VALIDATION_START), ("sim2", SIMULATION_START), ("sim3", SIMULATION_START)):
            all_trades += continuous_trades(universe_name, params, start_text)
    trades = pandas.DataFrame(all_trades)
    trades.to_csv(os.path.join(REPORTS_DIR, "e11-tendencia-trades.csv"), index=False)
    pandas.DataFrame(regime_lines).to_csv(os.path.join(REPORTS_DIR, "e11-tendencia-regimes.csv"), index=False)
    for name, group in trades.groupby("variante"):
        print(f"\n== trades contínuos V1+V2: {name}: {len(group)} trades, média {group.pct_liquido.mean():+.2f}%, "
              f"mediana {group.pct_liquido.median():+.2f}%, acerto {100 * (group.pct_liquido > 0).mean():.0f}%, "
              f"horas médias {group.horas.mean():.0f}")
        print("   quantis do líquido por trade (10/25/50/75/90/95/99):",
              [round(value, 1) for value in group.pct_liquido.quantile([.1, .25, .5, .75, .9, .95, .99])])
        winners = group.pct_liquido[group.pct_liquido > 0].sort_values(ascending=False)
        top_share = winners.head(max(1, len(group) // 10)).sum() / group.pct_liquido[group.pct_liquido > 0].sum()
        print(f"   10% melhores trades = {100 * top_share:.0f}% do ganho bruto positivo; trades ≥ +18%: "
              f"{int((group.pct_liquido >= 18).sum())}")
        print(group.groupby("motivo").pct_liquido.agg(["count", "mean"]).round(2).to_string())
    # fronteira toque × risco na calibração (todas as variantes)
    calibration = pandas.read_csv(os.path.join(REPORTS_DIR, "e11-tendencia-calibracao.csv"))
    calibration = calibration.sort_values("toca13", ascending=False)
    frontier, best_expected = [], -1.0
    for _index, row in calibration.iterrows():
        if row["esperado13"] > best_expected:
            frontier.append(row)
            best_expected = row["esperado13"]
    print("\nfronteira (calibração): toque 13 decrescente, só as que melhoram o esperado")
    print(pandas.DataFrame(frontier)[["variante", "toca13", "toca14", "toca15", "esperado13", "abaixo9_trava13",
                                      "pct_final_abaixo9"]].to_string(index=False))


if __name__ == "__main__":
    main()
