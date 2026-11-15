"""Motor de teses (T-100, épico E7): lógicas NOVAS de compra/venda, provadas janela a janela.

Régua do Micael (não mudar):

- Janela = 10 dias. Cada janela roda DO ZERO com 11 USDT (run novo por janela, igual ao aprovador).
- Janela aprovada = patrimônio final ≥ 11 × 1,04. Posição aberta no fim é marcada a mercado no
  fechamento da última vela da janela, já com taxa e slippage de saída. Janela sem trade = reprovada.
- Estratégia boa = ≥ 70% das janelas de VALIDAÇÃO aprovadas.
- Janelas deslizantes de 10 d com passo de 3 d (``--passo`` muda). Mesmos cortes do calibrador:
  SIMULATION_START = 2024-07-15; calibração = janelas que terminam até 2026-04-30; validação =
  janelas que começam depois disso (só reportada, nunca escolhe parâmetro).

Realidade:

- Spot, só compra, sem alavancagem. Ordem mínima de 5 USDT (compra E venda: posição que vale
  menos que 5 USDT não consegue ser vendida e fica presa até voltar). Saldo livre < 5,10 USDT não
  abre posição. Com 11 USDT cabem no máximo 2 posições (~5,5 cada).
- Taxa 0,1% por lado + slippage 0,05% por lado.
- Sinal só com velas FECHADAS; ordem a mercado no OPEN da vela seguinte. Stop/alvo/trailing dentro
  da vela de forma conservadora: se a mesma vela bateria stop e alvo, vale o stop; o trailing usa o
  pico até a vela anterior.

Teses implementadas (``config["tese"]``): A rotação de momentum · B reversão à média · C rompimento ·
E ciclo com meta (vende tudo ao bater +X% no ciclo e para; escolha da moeda, escada, compra limitada, defesa
pela cesta, rede, troca) · F impulso · G grade de 2 fatias (``simulate_grid_window``) · cesta (sanidade).
A Tese H (recalibração contínua) está em ``simulation/teses_walkforward.py``; as provas por universo em
``simulation/teses_universos.py``.

Variáveis de ambiente: ``TESES_UNIVERSO`` = sim (padrão, 11 moedas) | sim2 | sim3 | ambos (21) | todos (31);
``TESES_DESLOCA_H`` = horas de deslocamento do início das janelas (padrão 0 = 00:00 UTC).

Modos:

    python -m simulation.teses sanidade                       # segurar moeda/cesta (deve dar ~27–38% / ~32%)
    python -m simulation.teses rodada --rodada 13 --grade A    # roda uma grade de teses e grava o CSV
    python -m simulation.teses janela --config '{...}' --inicio 2025-03-01   # diário de uma janela (conferência)
"""
from __future__ import annotations

import argparse
import csv
import datetime
import itertools
import json
import math
import multiprocessing
import os
import random
import subprocess
import sys
import time

import numpy
import pandas

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
REPORTS_DIR = os.path.join(os.path.dirname(__file__), "reports")
STRATEGIES_DIR = os.path.join(os.path.dirname(__file__), "estrategias")
CACHE_DIR = os.path.join("D:" + os.sep, "binance_trade_work", "tmp")

# universo de moedas: padrão = data/sim (11 moedas). TESES_UNIVERSO=sim2 usa data/sim2 (10 moedas que não estão
# no conjunto original; prova fora da amostra pedida pelo orquestrador). Sem BTC no sim2: regimes por BTC ficam indisponíveis.
UNIVERSE = os.environ.get("TESES_UNIVERSO", "sim")
UNIVERSES = {
    "sim": ["ADA", "AVAX", "BNB", "BTC", "DOGE", "ETH", "LINK", "POL", "SOL", "TRUMP", "XRP"],
    "sim2": ["LTC", "DOT", "NEAR", "ATOM", "UNI", "FIL", "APT", "ARB", "OP", "INJ"],
}
UNIVERSES["ambos"] = UNIVERSES["sim"] + UNIVERSES["sim2"]     # 21 moedas (data/sim + data/sim2)
UNIVERSES["sim3"] = ["SUI", "AAVE", "BCH", "ETC", "HBAR", "TRX", "XLM", "PEPE", "WLD", "TIA"]   # 3º universo (prova congelada)
UNIVERSES["todos"] = UNIVERSES["sim"] + UNIVERSES["sim2"] + UNIVERSES["sim3"]                       # 31 moedas (estudo, não é prova)
SYMBOLS = UNIVERSES[UNIVERSE]
DATA_DIR = os.path.join(ROOT, "data", UNIVERSE if UNIVERSE not in ("ambos", "todos") else "sim")


UNIVERSE_LABELS = {"sim": "orig", "sim2": "sim2", "ambos": "21moedas", "sim3": "sim3", "todos": "31moedas"}


def universe_label() -> str:
    """Rótulo do universo que vai no nome e na tese das rodadas (o painel mostra para o Micael)."""
    return UNIVERSE_LABELS[UNIVERSE]


def universe_text() -> str:
    texts = {"sim": "original (11 moedas de data/sim)", "sim2": "novo (10 moedas de data/sim2, nunca vistas)",
             "ambos": "21 moedas (data/sim + data/sim2; tese nova, não é prova)",
             "sim3": "3º universo (10 moedas de data/sim3, nunca vistas; candidatas congeladas)",
             "todos": "31 moedas (data/sim + sim2 + sim3; estudo de tamanho do universo, não é prova)"}
    return texts[UNIVERSE]


def candle_file(symbol: str, timeframe: str) -> str:
    """Procura o CSV em data/sim e depois em data/sim2 (o universo 'ambos' junta os dois)."""
    folders = [DATA_DIR] if UNIVERSE not in ("ambos", "todos") else [os.path.join(ROOT, "data", folder) for folder in ("sim", "sim2", "sim3")]
    for folder in folders:
        candidate = os.path.join(folder, f"{symbol}USDT_{timeframe}.csv.gz")
        if os.path.exists(candidate):
            return candidate
    raise FileNotFoundError(f"{symbol} {timeframe}")
BTC_INDEX = SYMBOLS.index("BTC") if "BTC" in SYMBOLS else None
TIMEFRAME_MS = {"15m": 900_000, "1h": 3_600_000, "4h": 14_400_000, "1d": 86_400_000}
DAY_MS = 86_400_000

SIMULATION_START = "2024-07-15"
CALIBRATION_END = "2026-04-30"
WINDOW_DAYS = 10
WINDOW_STEP_DAYS = 3
INITIAL_BALANCE_USDT = 11.0
TARGET_RETURN_PCT = 4.0
GOOD_STRATEGY_THRESHOLD_PCT = 70.0
DRAWDOWN_LIMIT_PCT = 15.0
CALIBRATION_BLOCKS = 4
FEE_RATE = 0.001
SLIPPAGE_RATE = 0.0005
MIN_ORDER_USDT = 5.0
MIN_FREE_TO_OPEN_USDT = 5.10
SELL_FACTOR = (1 - SLIPPAGE_RATE) * (1 - FEE_RATE)


# ------------------------------------------------------------------------------------- dados
class Market:
    """Velas de todas as moedas numa grade comum de tempo ([moeda, vela]); NaN = sem dado."""

    def __init__(self, timeframe: str):
        self.timeframe = timeframe
        self.bar_ms = TIMEFRAME_MS[timeframe]
        cache_path = os.path.join(CACHE_DIR, f"teses_market_{UNIVERSE}_{timeframe}.npz" if UNIVERSE != "sim" else f"teses_market_{timeframe}.npz")
        if os.path.exists(cache_path):
            stored = numpy.load(cache_path)
            for name in ("open_time", "open", "high", "low", "close", "quote_volume"):
                setattr(self, name, stored[name])
        else:
            self._build_from_csv()
            os.makedirs(CACHE_DIR, exist_ok=True)
            numpy.savez(cache_path, open_time=self.open_time, open=self.open, high=self.high, low=self.low,
                        close=self.close, quote_volume=self.quote_volume)
        self.available = numpy.isfinite(self.close)
        # close preenchido para frente (só para indicadores; nunca para executar ordem)
        self.close_filled = pandas.DataFrame(self.close.T).ffill().to_numpy().T
        self.close_time = self.open_time + self.bar_ms
        self.indicator_cache = {}

    def _build_from_csv(self):
        frames = {}
        for symbol in SYMBOLS:
            frames[symbol] = pandas.read_csv(candle_file(symbol, self.timeframe))
        first_ms = min(int(frame.open_time.iloc[0]) for frame in frames.values())
        last_ms = max(int(frame.open_time.iloc[-1]) for frame in frames.values())
        self.open_time = numpy.arange(first_ms, last_ms + 1, self.bar_ms, dtype=numpy.int64)
        bar_count = len(self.open_time)
        shape = (len(SYMBOLS), bar_count)
        for name in ("open", "high", "low", "close", "quote_volume"):
            setattr(self, name, numpy.full(shape, numpy.nan))
        for symbol_index, symbol in enumerate(SYMBOLS):
            frame = frames[symbol]
            positions = ((frame.open_time.to_numpy() - first_ms) // self.bar_ms).astype(int)
            for name in ("open", "high", "low", "close", "quote_volume"):
                getattr(self, name)[symbol_index, positions] = frame[name].to_numpy(dtype=float)

    def index_of(self, time_ms: int) -> int:
        return int(numpy.searchsorted(self.open_time, time_ms))

    def cached(self, key, builder):
        if key not in self.indicator_cache:
            self.indicator_cache[key] = builder()
        return self.indicator_cache[key]


class DailyMarket:
    """Velas diárias alinhadas à grade base: valor de um dia só vale depois que ele FECHA."""

    def __init__(self, base: Market):
        daily = Market("1d")
        self.close = daily.close_filled
        self.high = daily.high
        self.low = daily.low
        self.open = daily.open
        # índice da última vela diária fechada até o fechamento de cada vela base
        position = numpy.searchsorted(daily.close_time, base.close_time, side="right") - 1
        self.index_for_bar = position

    def align(self, daily_values: numpy.ndarray) -> numpy.ndarray:
        aligned = numpy.full((daily_values.shape[0], len(self.index_for_bar)), numpy.nan)
        valid = self.index_for_bar >= 0
        aligned[:, valid] = daily_values[:, self.index_for_bar[valid]]
        return aligned


MARKETS = {}


def get_market(timeframe: str) -> Market:
    if timeframe not in MARKETS:
        market = Market(timeframe)
        market.daily = DailyMarket(market)
        MARKETS[timeframe] = market
    return MARKETS[timeframe]


# -------------------------------------------------------------------------------- indicadores
def frame_of(values: numpy.ndarray) -> pandas.DataFrame:
    return pandas.DataFrame(values.T)


def rolling_mean(values, length):
    return frame_of(values).rolling(length, min_periods=length).mean().to_numpy().T


def rolling_std(values, length):
    return frame_of(values).rolling(length, min_periods=length).std().to_numpy().T


def rolling_max(values, length):
    return frame_of(values).rolling(length, min_periods=length).max().to_numpy().T


def rolling_min(values, length):
    return frame_of(values).rolling(length, min_periods=length).min().to_numpy().T


def exponential_average(values, span):
    return frame_of(values).ewm(span=span, adjust=False, min_periods=span).mean().to_numpy().T


def shifted(values, bars):
    result = numpy.full_like(values, numpy.nan)
    if bars > 0:
        result[:, bars:] = values[:, :-bars]
    else:
        result[:] = values
    return result


def relative_strength_index(close, length):
    change = numpy.diff(close, axis=1, prepend=numpy.nan)
    gains = numpy.where(change > 0, change, 0.0)
    losses = numpy.where(change < 0, -change, 0.0)
    gains[numpy.isnan(change)] = numpy.nan
    losses[numpy.isnan(change)] = numpy.nan
    average_gain = frame_of(gains).ewm(alpha=1 / length, adjust=False, min_periods=length).mean().to_numpy().T
    average_loss = frame_of(losses).ewm(alpha=1 / length, adjust=False, min_periods=length).mean().to_numpy().T
    with numpy.errstate(divide="ignore", invalid="ignore"):
        strength = average_gain / average_loss
        index_value = 100 - 100 / (1 + strength)
    index_value[(average_loss == 0) & (average_gain > 0)] = 100.0
    return index_value


def log_returns(close):
    with numpy.errstate(divide="ignore", invalid="ignore"):
        return numpy.diff(numpy.log(close), axis=1, prepend=numpy.nan)


def indicator(market: Market, name: str, *arguments):
    """Indicadores com cache por processo (a grade inteira é calculada uma vez)."""
    key = (name, *arguments)

    def build():
        close = market.close_filled
        if name == "ret":                       # retorno de N velas
            (bars,) = arguments
            return close / shifted(close, bars) - 1
        if name == "vol":                       # desvio dos retornos log de 1 vela em N velas
            (bars,) = arguments
            return rolling_std(log_returns(close), bars)
        if name == "ema":
            (span,) = arguments
            return exponential_average(close, span)
        if name == "sma":
            (length,) = arguments
            return rolling_mean(close, length)
        if name == "std":
            (length,) = arguments
            return rolling_std(close, length)
        if name == "zscore":
            (length,) = arguments
            return (close - indicator(market, "sma", length)) / indicator(market, "std", length)
        if name == "rsi":
            (length,) = arguments
            return relative_strength_index(close, length)
        if name == "highest":                   # máxima das N velas ANTERIORES (sem a atual)
            (bars,) = arguments
            return shifted(rolling_max(numpy.where(numpy.isfinite(market.high), market.high, close), bars), 1)
        if name == "lowest":
            (bars,) = arguments
            return shifted(rolling_min(numpy.where(numpy.isfinite(market.low), market.low, close), bars), 1)
        if name == "daily_ema":                 # EMA diária, alinhada (só vale depois do fechamento)
            (span,) = arguments
            return market.daily.align(exponential_average(market.daily.close, span))
        if name == "daily_close":
            return market.daily.align(market.daily.close)
        if name == "daily_range":               # amplitude (máx - mín) da última vela diária fechada
            return market.daily.align(market.daily.high - market.daily.low)
        if name == "daily_ret":                 # retorno de N dias (velas diárias fechadas)
            (days,) = arguments
            daily_close = market.daily.close
            return market.daily.align(daily_close / shifted(daily_close, days) - 1)
        if name == "drawdown_from_high":        # distância da máxima de N velas (incluindo a atual)
            (bars,) = arguments
            high_values = numpy.where(numpy.isfinite(market.high), market.high, close)
            return close / rolling_max(high_values, bars) - 1
        if name == "atr_pct":                   # ATR de Wilder (N velas) em % do close
            (bars,) = arguments
            previous_close = shifted(close, 1)
            high_values = numpy.where(numpy.isfinite(market.high), market.high, close)
            low_values = numpy.where(numpy.isfinite(market.low), market.low, close)
            true_range = numpy.fmax(high_values - low_values,
                                    numpy.fmax(numpy.abs(high_values - previous_close), numpy.abs(low_values - previous_close)))
            average = frame_of(true_range).ewm(alpha=1 / bars, adjust=False, min_periods=bars).mean().to_numpy().T
            return average / close
        if name == "min_drop":                  # (mínima das últimas N velas, incluindo a atual) / close de N velas atrás − 1
            (bars,) = arguments
            low_values = numpy.where(numpy.isfinite(market.low), market.low, close)
            return rolling_min(low_values, bars) / shifted(close, bars) - 1
        if name == "quote_volume_sum":
            (bars,) = arguments
            return rolling_sum(numpy.nan_to_num(market.quote_volume), bars)
        if name == "vwap_dist":                 # distância do VWAP móvel de N velas (volume em USDT / preço)
            (bars,) = arguments
            quote_volume = numpy.nan_to_num(market.quote_volume)
            with numpy.errstate(divide="ignore", invalid="ignore"):
                base_volume = numpy.where(close > 0, quote_volume / close, 0.0)
                volume_weighted_price = rolling_sum(quote_volume, bars) / rolling_sum(base_volume, bars)
            return close / volume_weighted_price - 1
        raise KeyError(name)

    return market.cached(key, build)


def rolling_sum(values, length):
    return frame_of(values).rolling(length, min_periods=length).sum().to_numpy().T


# ------------------------------------------------------------------------------------ janelas
def date_to_ms(date_text: str) -> int:
    parsed = datetime.datetime.strptime(date_text[:10], "%Y-%m-%d").replace(tzinfo=datetime.timezone.utc)
    return int(parsed.timestamp() * 1000)


def ms_to_text(time_ms: int) -> str:
    return datetime.datetime.fromtimestamp(time_ms / 1000, tz=datetime.timezone.utc).strftime("%Y-%m-%d %H:%M")


def build_windows(last_ms: int, step_days: int = WINDOW_STEP_DAYS) -> list:
    """Mesmos cortes do calibrador: calibração termina até 30/04/2026; validação começa depois."""
    calibration_end_ms = date_to_ms(CALIBRATION_END)
    windows = []
    window_start_ms = date_to_ms(SIMULATION_START)
    while window_start_ms + WINDOW_DAYS * DAY_MS <= last_ms:
        window_end_ms = window_start_ms + WINDOW_DAYS * DAY_MS
        if window_end_ms <= calibration_end_ms:
            windows.append(("calibracao", window_start_ms, window_end_ms))
        elif window_start_ms >= calibration_end_ms:
            windows.append(("validacao", window_start_ms, window_end_ms))
        window_start_ms += step_days * DAY_MS
    return windows


def data_last_ms() -> int:
    market = get_market("1h")
    # a última vela COMUM a todas as moedas (fechada)
    last_per_symbol = [market.open_time[numpy.where(market.available[symbol_index])[0][-1]] for symbol_index in range(len(SYMBOLS))]
    return int(min(last_per_symbol) + market.bar_ms)


# ------------------------------------------------------------------------------------- sinais
def build_signals(market: Market, config: dict) -> dict:
    """Traduz a tese em matrizes [moeda, vela] calculadas só com velas fechadas.

    entry_score: maior = melhor candidato; NaN = não entra.
    exit_signal: True = sai na abertura da próxima vela.
    market_ok:   [vela] False = não abre posição nova (e, se config['caixa_no_ruim'], vende tudo).
    """
    thesis = config["tese"]
    close = market.close_filled
    bars_per_hour = 3_600_000 // market.bar_ms if market.bar_ms <= 3_600_000 else 1
    exit_signal = None
    market_ok = None

    def hours(value):
        return max(1, int(round(value * bars_per_hour)))

    if thesis == "cesta" or thesis == "moeda":
        entry_score = numpy.where(market.available, 1.0, numpy.nan)
    elif thesis == "A":   # rotação de momentum ajustado por volatilidade
        lookback = hours(config["janela_h"])
        momentum = indicator(market, "ret", lookback)
        volatility = indicator(market, "vol", lookback) * math.sqrt(lookback)
        if config.get("ajuste_vol", True):
            entry_score = momentum / volatility
        else:
            entry_score = momentum.copy()
        minimum = config.get("momentum_min", 0.0)
        if minimum is not None:
            entry_score = numpy.where(momentum > minimum / 100, entry_score, numpy.nan)
        if config.get("acima_ema_h"):
            ema = indicator(market, "ema", hours(config["acima_ema_h"]))
            entry_score = numpy.where(close > ema, entry_score, numpy.nan)
    elif thesis == "B":   # reversão à média: compra a esticada para baixo
        kind = config["gatilho"]
        if kind == "zscore":
            zscore = indicator(market, "zscore", hours(config["media_h"]))
            entry_score = numpy.where(zscore <= -config["z"], -zscore, numpy.nan)
            if config.get("sai_na_media"):
                exit_signal = zscore >= config.get("z_saida", 0.0)
        elif kind == "rsi":
            rsi = indicator(market, "rsi", config["rsi_n"])
            entry_score = numpy.where(rsi <= config["rsi_max"], 100 - rsi, numpy.nan)
            if config.get("sai_na_media"):
                exit_signal = rsi >= config.get("rsi_saida", 60)
        elif kind == "queda":   # queda desde a máxima de N horas
            fall = indicator(market, "drawdown_from_high", hours(config["queda_h"]))
            entry_score = numpy.where(fall <= -config["queda_pct"] / 100, -fall, numpy.nan)
        elif kind == "vwap":
            distance = indicator(market, "vwap_dist", hours(config["media_h"]))
            entry_score = numpy.where(distance <= -config["dist_pct"] / 100, -distance, numpy.nan)
        else:
            raise KeyError(kind)
        if config.get("filtro_tendencia_d"):   # só compra queda de moeda em tendência diária de alta
            daily_ema = indicator(market, "daily_ema", config["filtro_tendencia_d"])
            entry_score = numpy.where(indicator(market, "daily_close") > daily_ema, entry_score, numpy.nan)
    elif thesis == "C":   # rompimento da máxima de N horas
        lookback = hours(config["canal_h"])
        highest = indicator(market, "highest", lookback)
        breakout = close / highest - 1
        entry_score = numpy.where(breakout > config.get("folga_pct", 0.0) / 100, breakout, numpy.nan)
        if config.get("score") == "momentum":
            momentum = indicator(market, "ret", lookback)
            entry_score = numpy.where(numpy.isfinite(entry_score), momentum, numpy.nan)
        if config.get("saida_canal_h"):
            lowest = indicator(market, "lowest", hours(config["saida_canal_h"]))
            exit_signal = close < lowest
        if config.get("acima_ema_h"):
            ema = indicator(market, "ema", hours(config["acima_ema_h"]))
            entry_score = numpy.where(close > ema, entry_score, numpy.nan)
    elif thesis == "E":   # meta de ciclo: entra já (ou na queda) nas moedas mais voláteis
        kind = config.get("escolha", "vol")
        lookback = hours(config.get("escolha_h", 72))
        if kind == "vol":
            entry_score = indicator(market, "vol", lookback).copy()
        elif kind == "momentum":
            entry_score = indicator(market, "ret", lookback).copy()
        elif kind == "sobrevendida":
            entry_score = -indicator(market, "ret", lookback)
        elif kind == "vol_rank":               # a k-ésima mais volátil (volatilidade moderada)
            volatility = numpy.where(market.available, indicator(market, "vol", lookback), numpy.nan)
            order = numpy.argsort(-numpy.where(numpy.isfinite(volatility), volatility, -numpy.inf), axis=0)
            rank = numpy.empty_like(order)
            numpy.put_along_axis(rank, order, numpy.arange(order.shape[0])[:, None].repeat(order.shape[1], axis=1), axis=0)
            wanted_rank = config.get("rank", 2) - 1
            entry_score = numpy.where(rank >= wanted_rank, -(rank - wanted_rank).astype(float), numpy.nan)
            entry_score = numpy.where(numpy.isfinite(volatility), entry_score, numpy.nan)
        elif kind == "forca_relativa":         # par BTC↔alt: a alt mais forte contra o BTC em N h; se nenhuma passar da folga, BTC
            relative = indicator(market, "ret", lookback) - indicator(market, "ret", lookback)[BTC_INDEX][None, :]
            entry_score = numpy.where(relative >= config.get("folga_rel_pct", 2.0) / 100, relative, numpy.nan)
            entry_score[BTC_INDEX] = config.get("folga_rel_pct", 2.0) / 100 - 1e-9     # BTC entra só se nenhuma alt passar da folga
        elif kind == "mista":                  # volatilidade + tendência: posto(vol de N h) + peso × posto(retorno de M h)
            volatility = numpy.where(market.available, indicator(market, "vol", lookback), numpy.nan)
            trend = numpy.where(market.available, indicator(market, "ret", hours(config.get("tendencia_h", 720))), numpy.nan)
            volatility_rank = pandas.DataFrame(volatility.T).rank(axis=1, pct=True).to_numpy().T
            trend_rank = pandas.DataFrame(trend.T).rank(axis=1, pct=True).to_numpy().T
            entry_score = volatility_rank + config.get("peso_tendencia", 0.5) * numpy.nan_to_num(trend_rank, nan=0.0)
            entry_score = numpy.where(numpy.isfinite(volatility), entry_score, numpy.nan)
        elif kind == "capitulacao":            # gatilho da profit_gain: queda de 24 h ≥ k × ATR e longe da EMA21
            atr_value = indicator(market, "atr_pct", 14)
            drop = indicator(market, "min_drop", 24)
            distance = market.close_filled / indicator(market, "ema", 21) - 1
            signal = (drop <= -config.get("atr_mult", 3.0) * atr_value) & (distance < -config.get("ema_dist_pct", 2.5) / 100)
            entry_score = numpy.where(signal, -drop / atr_value, numpy.nan)
        elif kind == "fixa":
            entry_score = numpy.full_like(close, numpy.nan)
            for symbol in config["moedas"]:
                entry_score[SYMBOLS.index(symbol)] = 1.0
        else:
            raise KeyError(kind)
        if config.get("queda_pct"):
            fall = indicator(market, "drawdown_from_high", hours(config.get("queda_h", 24)))
            entry_score = numpy.where(fall <= -config["queda_pct"] / 100, entry_score, numpy.nan)
        if config.get("z_entrada"):            # só entra numa esticada para baixo (z-score da média de N h)
            zscore = indicator(market, "zscore", hours(config.get("z_media_h", 72)))
            entry_score = numpy.where(zscore <= -config["z_entrada"], entry_score, numpy.nan)
            if config.get("ordem") == "z":
                entry_score = numpy.where(numpy.isfinite(entry_score), -zscore, numpy.nan)
        if config.get("acima_ema_h"):
            ema = indicator(market, "ema", hours(config["acima_ema_h"]))
            entry_score = numpy.where(close > ema, entry_score, numpy.nan)
        if config.get("acima_ema_d"):
            daily_ema = indicator(market, "daily_ema", config["acima_ema_d"])
            entry_score = numpy.where(indicator(market, "daily_close") > daily_ema, entry_score, numpy.nan)
        if config.get("regime_entrada"):       # Tese D: em baixa (BTC < EMA diária) só entra na capitulação
            btc_close = indicator(market, "daily_close")[BTC_INDEX]
            span = int(config["regime_entrada"].split("btc_ema_d")[1])
            good_regime = numpy.where(numpy.isfinite(btc_close), btc_close > indicator(market, "daily_ema", span)[BTC_INDEX], False)
            kind_bad = config.get("gatilho_baixa", "z")
            if kind_bad == "z":
                zscore = indicator(market, "zscore", hours(config.get("z_media_h", 72)))
                bad_ok = zscore <= -config.get("z_baixa", 2.5)
            elif kind_bad == "capitulacao":
                atr_value = indicator(market, "atr_pct", 14)
                drop = indicator(market, "min_drop", 24)
                distance = market.close_filled / indicator(market, "ema", 21) - 1
                bad_ok = (drop <= -config.get("atr_mult", 3.0) * atr_value) & (distance < -config.get("ema_dist_pct", 2.5) / 100)
            elif kind_bad == "btc_queda":       # o mercado inteiro capitulou: BTC caiu ≥ X% em 24 h
                btc_drop = indicator(market, "min_drop", 24)[BTC_INDEX]
                bad_ok = numpy.repeat((btc_drop <= -config.get("btc_queda_pct", 4.0) / 100)[None, :], len(SYMBOLS), axis=0)
            elif kind_bad == "nunca":
                bad_ok = numpy.zeros_like(close, dtype=bool)
            else:
                raise KeyError(kind_bad)
            entry_score = numpy.where(good_regime[None, :] | bad_ok, entry_score, numpy.nan)
        if config.get("sem_pump_h"):           # não compra no topo de um pump (retorno das últimas N h ≤ +X%)
            recent = indicator(market, "ret", hours(config["sem_pump_h"]))
            entry_score = numpy.where(recent <= config.get("sem_pump_pct", 10.0) / 100, entry_score, numpy.nan)
        if config.get("sem_queda_agora_h"):    # só compra se a moeda não está caindo forte AGORA (retorno das últimas N h ≥ −X%)
            recent = indicator(market, "ret", hours(config["sem_queda_agora_h"]))
            entry_score = numpy.where(recent >= -config.get("sem_queda_agora_pct", 2.0) / 100, entry_score, numpy.nan)
        if config.get("exclui_queda_30d_pct"):  # tira as moedas em sangria (queda forte em 30 d)
            month_return = indicator(market, "ret", hours(720))
            entry_score = numpy.where(month_return > -config["exclui_queda_30d_pct"] / 100, entry_score, numpy.nan)
        if config.get("rompe_h"):              # só entra quando a moeda rompe a máxima das últimas N h (confirmação)
            highest = indicator(market, "highest", hours(config["rompe_h"]))
            entry_score = numpy.where(close > highest, entry_score, numpy.nan)
        if config.get("liquidez_top"):         # só as N moedas com mais volume em USDT nos últimos 7 d
            liquidity = numpy.where(market.available, indicator(market, "quote_volume_sum", hours(168)), -numpy.inf)
            threshold = -numpy.sort(-liquidity, axis=0)[config["liquidez_top"] - 1]
            entry_score = numpy.where(liquidity >= threshold, entry_score, numpy.nan)
        entry_score = numpy.where(market.available, entry_score, numpy.nan)
    elif thesis == "G":   # grade: a moeda é a mais volátil de N h no início do ciclo
        entry_score = indicator(market, "vol", hours(config.get("escolha_h", 336))).copy()
    elif thesis == "F":   # impulso: compra a moeda que está disparando (decil de cima de retorno curto / RSI)
        lookback = hours(config.get("impulso_h", 24))
        momentum = indicator(market, "ret", lookback)
        entry_score = numpy.where(momentum >= config.get("impulso_pct", 4.7) / 100, momentum, numpy.nan)
        if config.get("rsi_min"):
            rsi = indicator(market, "rsi", 14)
            entry_score = numpy.where(rsi >= config["rsi_min"], entry_score, numpy.nan)
        if config.get("impulso_max_pct"):     # evita comprar o topo de um pump gigante
            entry_score = numpy.where(momentum <= config["impulso_max_pct"] / 100, entry_score, numpy.nan)
        if config.get("ordem") == "vol":
            volatility = indicator(market, "vol", hours(24))
            entry_score = numpy.where(numpy.isfinite(entry_score), volatility, numpy.nan)
        if config.get("sai_sem_impulso_pct") is not None:   # sai quando o retorno curto perde força
            exit_signal = momentum < config["sai_sem_impulso_pct"] / 100
    else:
        raise KeyError(thesis)

    def regime_signal(regime_name):
        btc_close = indicator(market, "daily_close")[BTC_INDEX]
        if regime_name.startswith("btc_ema_d"):
            span = int(regime_name.split("btc_ema_d")[1])
            signal = btc_close > indicator(market, "daily_ema", span)[BTC_INDEX]
        elif regime_name.startswith("btc_ret_d"):
            days = int(regime_name.split("btc_ret_d")[1])
            signal = indicator(market, "daily_ret", days)[BTC_INDEX] > 0
        else:
            raise KeyError(regime_name)
        return numpy.where(numpy.isfinite(btc_close), signal, False)

    if config.get("regime"):
        market_ok = regime_signal(config["regime"])
    switch_ok = regime_signal(config["regime_escada"]) if config.get("regime_escada") else None

    entry_score = numpy.where(market.available, entry_score, numpy.nan)
    def basket_regime(days):
        """Índice da cesta do universo (média dos retornos log de 1 h) acima da sua EMA de N dias (em velas de 1 h)."""
        returns_now = log_returns(market.close_filled)
        average = numpy.nanmean(numpy.where(market.available, returns_now, numpy.nan), axis=0)
        index_level = numpy.nancumsum(numpy.nan_to_num(average))
        span = max(2, int(days * 24 * 3_600_000 / market.bar_ms))
        index_average = pandas.Series(index_level).ewm(span=span, adjust=False, min_periods=span).mean().to_numpy()
        return index_level > index_average

    if config.get("escada_baixa_cesta_d"):       # escada só quando a cesta está em baixa; em alta compra 100% sem escada
        switch_ok = basket_regime(config["escada_baixa_cesta_d"])
    if config.get("caixa_baixa_cesta_d"):        # não compra quando a cesta do universo está abaixo da sua EMA de N d
        good = basket_regime(config["caixa_baixa_cesta_d"])
        market_ok = good if market_ok is None else (market_ok & good)
    basket_crash = None
    if config.get("abandona_queda_cesta_pct"):   # a cesta caiu X% em N h: abandona o ciclo (vende tudo e para)
        returns_now = log_returns(market.close_filled)
        average = numpy.nan_to_num(numpy.nanmean(numpy.where(market.available, returns_now, numpy.nan), axis=0))
        bars = max(1, int(config.get("abandona_janela_h", 24) * 3_600_000 / market.bar_ms))
        window_sum = pandas.Series(average).rolling(bars, min_periods=bars).sum().to_numpy()
        basket_crash = window_sum <= numpy.log(1 - config["abandona_queda_cesta_pct"] / 100)
    limit_only_falling = None
    if config.get("limite_baixa_cesta_d"):       # só espera desconto (compra limitada) quando a cesta está em baixa
        bad = ~basket_regime(config["limite_baixa_cesta_d"])
        limit_only_falling = numpy.repeat(bad[None, :], len(SYMBOLS), axis=0)
    if config.get("limite_so_em_queda_d"):
        daily_ema = indicator(market, "daily_ema", config["limite_so_em_queda_d"])
        limit_only_falling = indicator(market, "daily_close") < daily_ema
    return {"entry_score": entry_score, "exit_signal": exit_signal, "market_ok": market_ok, "switch_ok": switch_ok,
            "limit_only_falling": limit_only_falling, "basket_crash": basket_crash}


# ------------------------------------------------------------------------------------- motor
class Position:
    __slots__ = ("symbol_index", "quantity", "cost_usdt", "entry_price", "entry_bar", "peak_price", "tranches", "ladder",
                 "trough_price", "net_armed_bar")

    def __init__(self, symbol_index, quantity, cost_usdt, entry_price, entry_bar):
        self.symbol_index = symbol_index
        self.quantity = quantity
        self.cost_usdt = cost_usdt
        self.entry_price = entry_price      # preço médio executado (com slippage)
        self.entry_bar = entry_bar
        self.peak_price = entry_price
        self.tranches = 1
        self.ladder = True
        self.trough_price = entry_price
        self.net_armed_bar = None   # "rede": vela em que a queda funda armou a venda de resgate


def simulate_window(market: Market, signals: dict, config: dict, start_index: int, end_index: int,
                    journal: list | None = None) -> dict:
    """Uma janela do zero com 11 USDT. Velas [start_index, end_index); marca no close da última."""
    open_prices, high_prices, low_prices, close_prices = market.open, market.high, market.low, market.close
    entry_score = signals["entry_score"]
    exit_signal = signals["exit_signal"]
    market_ok = signals["market_ok"]
    switch_ok = signals.get("switch_ok")    # regime_escada: True (alta) = all-in sem escada; False (baixa) = escada
    max_positions = config.get("max_posicoes", 2)
    target_pct = config.get("alvo_pct")
    stop_pct = config.get("stop_pct")
    trail_activation = config.get("trail_ativa_pct")
    trail_drop = config.get("trail_recuo_pct")
    max_hold_bars = config.get("hold_h")
    if max_hold_bars:
        max_hold_bars = int(round(max_hold_bars * 3_600_000 / market.bar_ms))
    rotation = config.get("rotacao", False)
    rebalance_bars = max(1, int(round(config.get("rebalanceia_h", 24) * 3_600_000 / market.bar_ms)))
    keep_rank = config.get("mantem_rank", max_positions)
    lock_pct = config.get("meta_trava_pct")
    # execução da meta: "limite" = ordem limitada intrabar (nunca na vela da compra; com taxa+slippage);
    # "close" = vende no close da vela em que o patrimônio marcado no close ≥ meta;
    # "abertura" = vê no close e vende no open da vela seguinte
    lock_mode = config.get("meta_modo", "limite")
    run_floor_pct = config.get("meta_piso_pct", 4.05)
    lock_through_pct = config.get("meta_travessia_pct", 0.0)   # o high precisa passar do preço da meta por esta folga
    run_trail_pct = config.get("meta_recuo_pct", 3.0)
    protected_floor_price = None
    ladder_drop = config.get("escada_queda_pct")
    cash_when_bad = config.get("caixa_no_ruim", False)
    hold_basket = config["tese"] == "cesta"
    hold_one = config.get("moeda_fixa")
    reentry_cooldown = config.get("espera_reentrada_h", 0)
    reentry_cooldown_bars = int(round(reentry_cooldown * 3_600_000 / market.bar_ms)) if reentry_cooldown else 0
    entry_once = config.get("entra_uma_vez", False)
    entry_limit_pct = config.get("entrada_limite_pct")
    entry_limit_bars = int(round(config.get("entrada_limite_h", 12) * 3_600_000 / market.bar_ms))
    resting_order = None        # compra limitada parada no livro: [símbolo, preço, vela de expiração]
    limit_only_falling = signals.get("limit_only_falling")
    basket_crash = signals.get("basket_crash")
    switch_bars = int(round(config["troca_h"] * 3_600_000 / market.bar_ms)) if config.get("troca_h") else None
    second_after_drop = config.get("segunda_apos_queda_pct")     # escada em OUTRA moeda: 2ª compra quando a 1ª cai X%
    pair_max_correlation = config.get("par_correlacao_max")      # 2ª moeda com correlação (14 d, 1 h) ≤ isto com a 1ª
    log_returns_all = log_returns(market.close_filled) if pair_max_correlation is not None else None
    net_drop_pct = config.get("rede_queda_pct")
    net_exit_pct = config.get("rede_saida_pct", 0.0)
    switch_loss = config.get("troca_perda_pct", 0.0)

    cash = INITIAL_BALANCE_USDT
    positions: list[Position] = []
    pending_exits = set()       # símbolos a vender na abertura da próxima vela
    pending_entries = []        # símbolos a comprar na abertura da próxima vela
    pending_sell_all = False
    locked = False
    entries = 0
    exits_by_reason = {}
    last_exit_bar = {}
    peak_equity = INITIAL_BALANCE_USDT
    max_drawdown = 0.0
    entered_once = False

    def log(bar_index, text):
        if journal is not None:
            journal.append(f"{ms_to_text(int(market.open_time[bar_index]))} {text}")

    def sell(position, price, bar_index, reason):
        nonlocal cash
        if position.quantity * price < MIN_ORDER_USDT and reason != "fim":
            return False            # ordem < 5 USDT: a corretora recusa; a posição fica
        proceeds = position.quantity * price * SELL_FACTOR
        cash += proceeds
        exits_by_reason[reason] = exits_by_reason.get(reason, 0) + 1
        last_exit_bar[position.symbol_index] = bar_index
        log(bar_index, f"VENDE {SYMBOLS[position.symbol_index]} a {price:.6g} ({reason}) → {proceeds:.4f} USDT; caixa {cash:.4f}")
        return True

    def open_new_position(symbol_index, price, bar_index, free_slots):
        nonlocal entered_once
        notional = cash / free_slots
        if notional < MIN_FREE_TO_OPEN_USDT:
            notional = cash
        use_ladder = bool(ladder_drop) and not (switch_ok is not None and switch_ok[bar_index - 1])
        if ladder_drop and not use_ladder:
            notional = cash                     # regime de alta: all-in, sem escada
        elif (ladder_drop or second_after_drop is not None) and free_slots == max_positions and max_positions == 2:
            # 1ª compra da escada; a 2ª usa o resto (precisa sobrar ≥ 5,10 USDT)
            notional = max(MIN_ORDER_USDT, min(cash - MIN_FREE_TO_OPEN_USDT, cash * config.get("escada_primeira", 0.5)))
        opened = buy(symbol_index, notional, price, bar_index)
        opened.ladder = use_ladder
        entered_once = True

    def buy(symbol_index, notional, price, bar_index, merge_into=None):
        nonlocal cash, entries
        execution_price = price * (1 + SLIPPAGE_RATE)
        quantity = notional * (1 - FEE_RATE) / execution_price
        cash -= notional
        entries += 1
        if merge_into is not None:
            merge_into.quantity += quantity
            merge_into.cost_usdt += notional
            merge_into.entry_price = merge_into.cost_usdt * (1 - FEE_RATE) / merge_into.quantity
            merge_into.tranches += 1
            log(bar_index, f"COMPRA+ {SYMBOLS[symbol_index]} {notional:.4f} USDT a {execution_price:.6g}; médio {merge_into.entry_price:.6g}")
            return merge_into
        position = Position(symbol_index, quantity, notional, execution_price, bar_index)
        positions.append(position)
        log(bar_index, f"COMPRA {SYMBOLS[symbol_index]} {notional:.4f} USDT a {execution_price:.6g}; caixa {cash:.4f}")
        return position

    equity = cash
    for bar_index in range(start_index - 1, end_index):
        pre_window = bar_index == start_index - 1   # só decide (com a vela que fechou no início da janela)
        if pre_window:
            pass
        # 1) abertura: executa o que foi decidido no fechamento da vela anterior
        if not pre_window and (pending_sell_all or pending_exits):
            for position in list(positions):
                if pending_sell_all or position.symbol_index in pending_exits:
                    price = open_prices[position.symbol_index, bar_index]
                    if numpy.isfinite(price) and sell(position, price, bar_index, "trava" if pending_sell_all and locked else "sinal"):
                        positions.remove(position)
            pending_exits = set()
            pending_sell_all = False
        if not pre_window and pending_entries:
            for symbol_index in pending_entries:
                price = open_prices[symbol_index, bar_index]
                if not numpy.isfinite(price):
                    continue
                if hold_basket:
                    continue
                held = next((position for position in positions if position.symbol_index == symbol_index), None)
                if held is not None:
                    continue
                free_slots = max_positions - len(positions)
                if free_slots <= 0 or cash < MIN_FREE_TO_OPEN_USDT:
                    break
                open_new_position(symbol_index, price, bar_index, free_slots)
            pending_entries = []
        if hold_basket and bar_index == start_index:
            symbols_now = [symbol_index for symbol_index in range(len(SYMBOLS))
                           if numpy.isfinite(open_prices[symbol_index, bar_index])]
            if hold_one is not None:
                symbols_now = [SYMBOLS.index(hold_one)] if SYMBOLS.index(hold_one) in symbols_now else []
            if symbols_now:
                share = cash / len(symbols_now)   # cesta teórica (ignora a ordem mínima; só sanidade)
                for symbol_index in symbols_now:
                    buy(symbol_index, share, open_prices[symbol_index, bar_index], bar_index)

        # 2) dentro da vela: compra limitada de entrada, escada, stop, alvo, trailing
        if resting_order is not None and not pre_window:
            symbol_index, limit_price, expires_bar = resting_order
            low = low_prices[symbol_index, bar_index]
            if locked or positions:
                resting_order = None
            elif numpy.isfinite(low) and low <= limit_price and cash >= MIN_FREE_TO_OPEN_USDT:
                open_new_position(symbol_index, min(open_prices[symbol_index, bar_index], limit_price), bar_index,
                                  max_positions - len(positions))
                resting_order = None
            elif bar_index >= expires_bar:
                resting_order = None
                pending_entries = [symbol_index]      # não encheu: compra a mercado no open seguinte
        for position in ([] if pre_window else list(positions)):
            symbol_index = position.symbol_index
            low = low_prices[symbol_index, bar_index]
            high = high_prices[symbol_index, bar_index]
            bar_open = open_prices[symbol_index, bar_index]
            if not numpy.isfinite(low):
                continue
            ladder_filled = False
            if ladder_drop and position.ladder and position.tranches == 1 and cash >= MIN_FREE_TO_OPEN_USDT and not locked:
                ladder_price = position.entry_price * (1 - ladder_drop / 100)
                if low <= ladder_price:
                    fill_price = min(bar_open, ladder_price)
                    buy(symbol_index, cash, fill_price, bar_index, merge_into=position)
                    ladder_filled = True
            if net_drop_pct and position.net_armed_bar is not None and bar_index > position.net_armed_bar                     and high >= position.entry_price * (1 - net_exit_pct / 100):
                # rede: depois de uma queda funda, vende no repique até −R% e troca de moeda
                if sell(position, position.entry_price * (1 - net_exit_pct / 100), bar_index, "rede"):
                    positions.remove(position)
                    continue
            stop_price = position.entry_price * (1 - stop_pct / 100) if stop_pct else None
            if trail_drop and position.peak_price >= position.entry_price * (1 + (trail_activation or 0) / 100):
                trail_price = position.peak_price * (1 - trail_drop / 100)
                stop_price = trail_price if stop_price is None else max(stop_price, trail_price)
            target_price = position.entry_price * (1 + target_pct / 100) if target_pct else None
            sold = False
            if stop_price is not None and low <= stop_price:
                sold = sell(position, min(bar_open, stop_price), bar_index, "stop" if not trail_drop or stop_price < position.entry_price else "trailing")
            elif target_price is not None and high >= target_price:
                sold = sell(position, target_price, bar_index, "alvo")
            elif lock_pct is not None and lock_mode == "corre" and not locked and len(positions) == 1 and numpy.isfinite(high):
                # meta que deixa correr: ao tocar a meta, liga um piso (patrimônio ≥ 11 × (1 + piso)) e um
                # trailing a partir do pico; o piso só vale a partir da vela SEGUINTE à que tocou a meta
                if protected_floor_price is not None:
                    run_stop = max(protected_floor_price, position.peak_price * (1 - run_trail_pct / 100))
                    if low <= run_stop:
                        sold = sell(position, min(bar_open, run_stop), bar_index, "meta")
                        if sold:
                            locked = True
                elif position.entry_bar != bar_index and not ladder_filled:
                    needed_proceeds = INITIAL_BALANCE_USDT * (1 + lock_pct / 100) - cash
                    activation_price = needed_proceeds / (position.quantity * SELL_FACTOR)
                    if high >= activation_price:
                        floor_proceeds = INITIAL_BALANCE_USDT * (1 + run_floor_pct / 100) - cash
                        protected_floor_price = floor_proceeds / (position.quantity * SELL_FACTOR)
                        log(bar_index, f"META tocada: piso em {protected_floor_price:.6g}, trailing {run_trail_pct:g}% do pico")
            elif (lock_pct is not None and lock_mode == "limite" and not locked and len(positions) == 1
                  and not ladder_filled and position.entry_bar != bar_index and numpy.isfinite(high)):
                # meta do ciclo como ordem limitada: preço em que o patrimônio líquido bate a meta
                needed_proceeds = INITIAL_BALANCE_USDT * (1 + lock_pct / 100) - cash
                lock_price = needed_proceeds / (position.quantity * SELL_FACTOR)
                if lock_price > 0 and high >= lock_price * (1 + lock_through_pct / 100) and position.quantity * lock_price >= MIN_ORDER_USDT:
                    sold = sell(position, max(lock_price, 0.0), bar_index, "meta")
                    if sold:
                        locked = True
            if sold:
                positions.remove(position)
            elif numpy.isfinite(high):
                position.peak_price = max(position.peak_price, high)
                position.trough_price = min(position.trough_price, low)
                if net_drop_pct and position.net_armed_bar is None and position.trough_price <= position.entry_price * (1 - net_drop_pct / 100):
                    position.net_armed_bar = bar_index

        # 3) fechamento: patrimônio, fim da janela, decisões para a próxima abertura
        equity = cash
        for position in positions:
            price = close_prices[position.symbol_index, bar_index]
            if not numpy.isfinite(price):
                price = market.close_filled[position.symbol_index, bar_index]
            equity += position.quantity * price * SELL_FACTOR
        if not pre_window:
            peak_equity = max(peak_equity, equity)
            max_drawdown = max(max_drawdown, 1 - equity / peak_equity)
        if bar_index == end_index - 1:
            for position in positions:
                exits_by_reason["fim"] = exits_by_reason.get("fim", 0) + 1
            log(bar_index, f"FIM patrimônio {equity:.4f} USDT ({100 * (equity / INITIAL_BALANCE_USDT - 1):+.2f}%), {len(positions)} posição(ões) marcadas a mercado")
            break
        if locked or hold_basket:
            continue
        if lock_pct is not None and lock_mode != "corre" and positions and equity >= INITIAL_BALANCE_USDT * (1 + lock_pct / 100):
            locked = True
            if lock_mode == "close":
                log(bar_index, f"TRAVA: patrimônio no close {equity:.4f} ≥ meta; vende tudo no close")
                for position in list(positions):
                    price = close_prices[position.symbol_index, bar_index]
                    if numpy.isfinite(price) and sell(position, price, bar_index, "meta"):
                        positions.remove(position)
            else:
                pending_sell_all = True
                log(bar_index, f"TRAVA: patrimônio {equity:.4f} ≥ meta; vende tudo na próxima abertura")
            continue
        if basket_crash is not None and positions and bool(basket_crash[bar_index]):
            locked = True                 # abandona o ciclo: protege o capital (a janela fica reprovada)
            pending_sell_all = True
            log(bar_index, "ABANDONA: a cesta despencou; vende tudo no open seguinte e para")
            continue
        regime_ok = True if market_ok is None else bool(market_ok[bar_index])
        if not regime_ok and cash_when_bad and positions:
            pending_sell_all = True
            continue
        held_symbols = {position.symbol_index for position in positions}
        if exit_signal is not None:
            for position in positions:
                if exit_signal[position.symbol_index, bar_index]:
                    pending_exits.add(position.symbol_index)
        if max_hold_bars:
            for position in positions:
                if bar_index - position.entry_bar + 1 >= max_hold_bars:
                    pending_exits.add(position.symbol_index)
        if switch_bars:
            for position in positions:
                price = close_prices[position.symbol_index, bar_index]
                if (bar_index - position.entry_bar + 1 >= switch_bars and numpy.isfinite(price)
                        and price / position.entry_price - 1 <= -switch_loss / 100):
                    pending_exits.add(position.symbol_index)
        scores = entry_score[:, bar_index]
        if rotation:
            if (bar_index + 1) % rebalance_bars != 0 and not pre_window:
                continue
            finite = numpy.isfinite(scores)
            ranking = [int(symbol_index) for symbol_index in numpy.argsort(-numpy.where(finite, scores, -numpy.inf)) if finite[symbol_index]]
            rank_of = {symbol_index: rank for rank, symbol_index in enumerate(ranking)}
            for position in positions:
                if rank_of.get(position.symbol_index, 999) >= keep_rank or not regime_ok:
                    pending_exits.add(position.symbol_index)
            if not regime_ok:
                continue
            staying = [symbol_index for symbol_index in held_symbols if symbol_index not in pending_exits]
            wanted = [symbol_index for symbol_index in ranking if symbol_index not in staying][: max_positions - len(staying)]
            pending_entries = wanted
            continue
        if not regime_ok:
            continue
        if entry_once and entered_once:
            continue
        free_slots = max_positions - len(positions) + len(pending_exits)
        if ladder_drop:
            free_slots = 1 if not positions else 0
        if second_after_drop is not None and not positions:
            free_slots = min(free_slots, 1)       # começa com UMA moeda (50% do saldo)
        if second_after_drop is not None and positions:
            # 2ª posição (em OUTRA moeda) só depois que a 1ª caiu X% desde a compra
            first = positions[0]
            first_close = close_prices[first.symbol_index, bar_index]
            if not (len(positions) == 1 and numpy.isfinite(first_close) and first_close / first.entry_price - 1 <= -second_after_drop / 100):
                free_slots = 0
        if free_slots <= 0:
            continue
        finite = numpy.isfinite(scores)
        if not finite.any():
            continue
        order = numpy.argsort(-numpy.where(finite, scores, -numpy.inf))
        chosen = []
        for symbol_index in order:
            symbol_index = int(symbol_index)
            if not finite[symbol_index]:
                break
            if symbol_index in held_symbols or symbol_index in pending_exits:
                continue
            if reentry_cooldown_bars and bar_index - last_exit_bar.get(symbol_index, -10**9) < reentry_cooldown_bars:
                continue
            if pair_max_correlation is not None:
                partners = chosen + [position.symbol_index for position in positions]
                if partners and bar_index >= 336:
                    window_returns = log_returns_all[:, bar_index - 335:bar_index + 1]
                    too_close = False
                    for partner in partners:
                        pair = window_returns[[partner, symbol_index]]
                        valid = numpy.isfinite(pair).all(axis=0)
                        if valid.sum() > 100 and numpy.corrcoef(pair[:, valid])[0, 1] > pair_max_correlation:
                            too_close = True
                            break
                    if too_close:
                        continue
            chosen.append(symbol_index)
            if len(chosen) >= free_slots:
                break
        use_limit = bool(entry_limit_pct)
        if use_limit and limit_only_falling is not None and chosen:
            use_limit = bool(limit_only_falling[chosen[0], bar_index])   # só espera o desconto se a moeda está caindo
        if use_limit and not positions and chosen and resting_order is None:
            reference = close_prices[chosen[0], bar_index]
            if numpy.isfinite(reference):
                resting_order = [chosen[0], reference * (1 - entry_limit_pct / 100), bar_index + entry_limit_bars]
            continue
        if resting_order is not None:
            continue
        pending_entries = chosen

    final_equity = equity
    return {
        "return_pct": 100 * (final_equity / INITIAL_BALANCE_USDT - 1),
        "trade_count": entries,
        "drawdown_pct": 100 * max_drawdown,
        "approved": entries > 0 and final_equity >= INITIAL_BALANCE_USDT * (1 + TARGET_RETURN_PCT / 100),
        "exits": exits_by_reason,
        "open_at_end": len(positions),
        "locked": locked,
    }


def simulate_grid_window(market: Market, signals: dict, config: dict, start_index: int, end_index: int,
                         journal: list | None = None) -> dict:
    """Tese G — grade simples com 2 ordens de ~5,5 USDT numa moeda (a mais volátil no início do ciclo).

    Níveis R × (1 + g)^k. Uma fatia comprada no nível k vende no nível k+1; depois de vender, a ordem de
    compra dela volta para o nível k. Começa com a fatia 1 comprada a mercado e a fatia 2 com compra
    limitada um nível abaixo. Ordens limitadas dentro da vela; a fatia que encheu nesta vela não faz a
    operação oposta na mesma vela. Se as duas ficam em caixa por ``grade_recentra_h`` (o preço fugiu para
    cima), recentra comprando a mercado. Meta de ciclo opcional (vende tudo no open seguinte ao close ≥ meta).
    """
    open_prices, high_prices, low_prices, close_prices = market.open, market.high, market.low, market.close
    spacing = config.get("grade_pct", 2.0) / 100
    recenter_bars = int(round(config.get("grade_recentra_h", 24) * 3_600_000 / market.bar_ms))
    band_stop_levels = config.get("grade_stop_niveis")
    lock_pct = config.get("meta_trava_pct")
    entry_score = signals["entry_score"]
    decision_index = start_index - 1
    scores = entry_score[:, decision_index]
    if not numpy.isfinite(scores).any():
        return {"return_pct": 0.0, "trade_count": 0, "drawdown_pct": 0.0, "approved": False, "exits": {},
                "open_at_end": 0, "locked": False}
    symbol_index = int(numpy.nanargmax(scores))

    def log(bar_index, message):
        if journal is not None:
            journal.append(f"{ms_to_text(int(market.open_time[bar_index]))} {message}")

    # fatia: dict(cash, quantity, level, state "holding"/"waiting", filled_bar)
    first_open = open_prices[symbol_index, start_index]
    reference = first_open
    tranches = [{"cash": INITIAL_BALANCE_USDT / 2, "quantity": 0.0, "level": 0, "state": "waiting", "filled_bar": -1},
                {"cash": INITIAL_BALANCE_USDT / 2, "quantity": 0.0, "level": -1, "state": "waiting", "filled_bar": -1}]
    entries = 0
    exits = {}
    locked = False
    pending_sell_all = False
    peak_equity = INITIAL_BALANCE_USDT
    max_drawdown = 0.0
    idle_since = None

    def level_price(level):
        return reference * (1 + spacing) ** level

    def buy_tranche(tranche, price, bar_index):
        nonlocal entries
        if tranche["cash"] < MIN_ORDER_USDT:
            return False
        execution_price = price * (1 + SLIPPAGE_RATE)
        tranche["quantity"] = tranche["cash"] * (1 - FEE_RATE) / execution_price
        log(bar_index, f"COMPRA fatia nível {tranche['level']} {tranche['cash']:.4f} USDT a {execution_price:.6g}")
        tranche["cash"] = 0.0
        tranche["state"] = "holding"
        tranche["filled_bar"] = bar_index
        entries += 1
        return True

    def sell_tranche(tranche, price, bar_index, reason):
        if tranche["quantity"] * price < MIN_ORDER_USDT and reason != "fim":
            return False
        tranche["cash"] = tranche["quantity"] * price * SELL_FACTOR
        log(bar_index, f"VENDE fatia a {price:.6g} ({reason}) → {tranche['cash']:.4f}")
        tranche["quantity"] = 0.0
        tranche["state"] = "waiting"
        tranche["filled_bar"] = bar_index
        exits[reason] = exits.get(reason, 0) + 1
        return True

    equity = INITIAL_BALANCE_USDT
    for bar_index in range(start_index, end_index):
        bar_open = open_prices[symbol_index, bar_index]
        low = low_prices[symbol_index, bar_index]
        high = high_prices[symbol_index, bar_index]
        if not numpy.isfinite(bar_open):
            continue
        if bar_index == start_index:
            buy_tranche(tranches[0], bar_open, bar_index)
        if pending_sell_all:
            for tranche in tranches:
                if tranche["state"] == "holding":
                    sell_tranche(tranche, bar_open, bar_index, "meta")
            pending_sell_all = False
        if not locked:
            for tranche in tranches:
                if tranche["filled_bar"] == bar_index:
                    continue
                if tranche["state"] == "waiting":
                    buy_level = level_price(tranche["level"])
                    if low <= buy_level and tranche["cash"] >= MIN_ORDER_USDT:
                        buy_tranche(tranche, min(bar_open, buy_level), bar_index)
                else:
                    sell_level = level_price(tranche["level"] + 1)
                    stop_level = level_price(tranche["level"] - band_stop_levels) if band_stop_levels else None
                    if stop_level is not None and low <= stop_level:
                        if sell_tranche(tranche, min(bar_open, stop_level), bar_index, "stop"):
                            tranche["level"] -= band_stop_levels
                    elif high >= sell_level:
                        sell_tranche(tranche, sell_level, bar_index, "alvo")
            # recentra se as duas estão em caixa há muito tempo (preço fugiu para cima)
            if all(tranche["state"] == "waiting" for tranche in tranches):
                idle_since = bar_index if idle_since is None else idle_since
                if bar_index - idle_since >= recenter_bars:
                    reference = close_prices[symbol_index, bar_index]
                    tranches[0]["level"], tranches[1]["level"] = 0, -1
                    tranches[0]["state"] = "recentra"
                    idle_since = None
            else:
                idle_since = None
        close_price = close_prices[symbol_index, bar_index]
        if not numpy.isfinite(close_price):
            close_price = market.close_filled[symbol_index, bar_index]
        equity = sum(tranche["cash"] + tranche["quantity"] * close_price * SELL_FACTOR for tranche in tranches)
        peak_equity = max(peak_equity, equity)
        max_drawdown = max(max_drawdown, 1 - equity / peak_equity)
        if bar_index == end_index - 1:
            break
        if not locked and lock_pct is not None and equity >= INITIAL_BALANCE_USDT * (1 + lock_pct / 100):
            locked = True
            pending_sell_all = True
        for tranche in tranches:
            if tranche["state"] == "recentra":
                tranche["state"] = "waiting"
                tranche["level"] = 0
                # compra a mercado no open seguinte: nível 0 = close atual; a ordem limitada no nível 0 enche no open
                tranche["filled_bar"] = bar_index
    open_count = sum(1 for tranche in tranches if tranche["state"] == "holding")
    if open_count:
        exits["fim"] = exits.get("fim", 0) + open_count
    log(end_index - 1, f"FIM patrimônio {equity:.4f}")
    return {"return_pct": 100 * (equity / INITIAL_BALANCE_USDT - 1), "trade_count": entries,
            "drawdown_pct": 100 * max_drawdown,
            "approved": entries > 0 and equity >= INITIAL_BALANCE_USDT * (1 + TARGET_RETURN_PCT / 100),
            "exits": exits, "open_at_end": open_count, "locked": locked}


# ------------------------------------------------------------------------------------- métricas
def segment_metrics(results: list) -> dict:
    if not results:
        return {}
    returns = numpy.array([result["return_pct"] for result in results])
    trades = numpy.array([result["trade_count"] for result in results])
    drawdowns = numpy.array([result["drawdown_pct"] for result in results])
    with_trade = returns[trades > 0]
    return {
        "janelas": len(results),
        "pct_lucro4": 100 * numpy.mean([result["approved"] for result in results]),
        "pct_sem_trade": 100 * numpy.mean(trades == 0),
        "trades_por_janela": float(numpy.mean(trades)),
        "mediana_ret_com_trade": float(numpy.median(with_trade)) if len(with_trade) else 0.0,
        "mediana_ret": float(numpy.median(returns)),
        "media_ret": float(numpy.mean(returns)),
        "pct_negativas": 100 * float(numpy.mean(returns < 0)),
        "pct_perda10": 100 * float(numpy.mean(returns < -10)),
        "media_ret_reprovadas": float(numpy.mean([result["return_pct"] for result in results if not result["approved"]]))
        if any(not result["approved"] for result in results) else 0.0,
        "pior_ret": float(returns.min()),
        "melhor_ret": float(returns.max()),
        "dd_max": float(drawdowns.max()),
        "pct_dd15": 100 * float(numpy.mean(drawdowns > DRAWDOWN_LIMIT_PCT)),
        "pct_aberta_no_fim": 100 * float(numpy.mean([result["open_at_end"] > 0 for result in results])),
        "pct_travadas": 100 * float(numpy.mean([result["locked"] for result in results])),
    }


WINDOW_CACHE = {}


WINDOW_OFFSET_HOURS = int(os.environ.get("TESES_DESLOCA_H", "0"))   # prova: janelas começando N horas depois de 00:00 UTC


def windows_for(market: Market, step_days: int) -> list:
    key = (market.timeframe, step_days)
    if key not in WINDOW_CACHE:
        listed = []
        offset_ms = WINDOW_OFFSET_HOURS * 3_600_000
        for segment, start_ms, end_ms in build_windows(data_last_ms() - offset_ms, step_days):
            start_ms, end_ms = start_ms + offset_ms, end_ms + offset_ms
            listed.append((segment, start_ms, market.index_of(start_ms), market.index_of(end_ms)))
        WINDOW_CACHE[key] = listed
    return WINDOW_CACHE[key]


def evaluate(config: dict, step_days: int = WINDOW_STEP_DAYS, keep_windows: bool = False) -> dict:
    market = get_market(config.get("timeframe", "1h"))
    signals = build_signals(market, config)
    by_segment = {"calibracao": [], "validacao": []}
    by_offset = {}               # com passo 1 d: janelas de passo 3 d deslocadas em +0/+1/+2 d
    window_rows = []
    first_start_ms = date_to_ms(SIMULATION_START)
    for segment, start_ms, start_index, end_index in windows_for(market, step_days):
        simulator = simulate_grid_window if config["tese"] == "G" else simulate_window
        result = simulator(market, signals, config, start_index, end_index)
        by_segment[segment].append(result)
        offset = ((start_ms - first_start_ms) // DAY_MS) % 3
        by_offset.setdefault((segment, offset), []).append(result["approved"])
        if keep_windows:
            window_rows.append({"segmento": segment, "inicio": ms_to_text(start_ms), **result})
    summary = {"config": config}
    for segment, results in by_segment.items():
        for metric, value in segment_metrics(results).items():
            summary[f"{segment}_{metric}"] = value
    if step_days == 1:
        for (segment, offset), approvals in by_offset.items():
            summary[f"{segment}_pct_lucro4_desloc{offset}"] = 100 * float(numpy.mean(approvals))
        summary["validacao_pior_desloc"] = min(summary[f"validacao_pct_lucro4_desloc{offset}"] for offset in range(3))
        summary["calibracao_pior_desloc"] = min(summary[f"calibracao_pct_lucro4_desloc{offset}"] for offset in range(3))
    # robustez DENTRO da calibração: 4 blocos cronológicos (~5 meses cada); a escolha robusta usa o pior bloco
    calibration_results = by_segment["calibracao"]
    if calibration_results:
        blocks = numpy.array_split(numpy.arange(len(calibration_results)), CALIBRATION_BLOCKS)
        block_rates = [100 * float(numpy.mean([calibration_results[position]["approved"] for position in block]))
                       for block in blocks if len(block)]
        for block_number, rate in enumerate(block_rates, start=1):
            summary[f"calibracao_pct_bloco{block_number}"] = rate
        summary["calibracao_pior_bloco"] = min(block_rates)
    if keep_windows:
        summary["windows"] = window_rows
    return summary


def evaluate_safely(config: dict) -> dict:
    try:
        return evaluate(config, config.get("_passo", WINDOW_STEP_DAYS))
    except Exception as error:   # uma config ruim não derruba a rodada
        return {"config": config, "erro": repr(error)}


# ----------------------------------------------------------------------------- descrição (PT)
def describe(config: dict) -> str:
    parts = []
    thesis = config["tese"]
    timeframe = config.get("timeframe", "1h")
    if thesis == "A":
        parts.append(f"rotação a cada {config.get('rebalanceia_h', 24):g} h")
        parts.append(f"segura as {config.get('max_posicoes', 2)} mais fortes de {config['janela_h']:g} h"
                     + (" (retorno/volatilidade)" if config.get("ajuste_vol", True) else " (retorno puro)"))
        if config.get("mantem_rank", config.get("max_posicoes", 2)) > config.get("max_posicoes", 2):
            parts.append(f"só troca se cair abaixo do {config['mantem_rank']}º lugar")
        if config.get("momentum_min") is not None:
            parts.append(f"só moeda com retorno > {config['momentum_min']:g}%")
        if config.get("acima_ema_h"):
            parts.append(f"só acima da EMA de {config['acima_ema_h']:g} h")
    elif thesis == "B":
        kind = config["gatilho"]
        if kind == "zscore":
            parts.append(f"compra z-score ≤ −{config['z']:g} da média de {config['media_h']:g} h")
        elif kind == "rsi":
            parts.append(f"compra RSI({config['rsi_n']}) ≤ {config['rsi_max']:g} em velas de {timeframe}")
        elif kind == "queda":
            parts.append(f"compra queda ≥ {config['queda_pct']:g}% da máxima de {config['queda_h']:g} h")
        elif kind == "vwap":
            parts.append(f"compra {config['dist_pct']:g}% abaixo do VWAP de {config['media_h']:g} h")
        parts.append(f"até {config.get('max_posicoes', 2)} moedas ao mesmo tempo (a mais esticada primeiro)")
        if config.get("sai_na_media"):
            parts.append("sai quando volta à média")
        if config.get("filtro_tendencia_d"):
            parts.append(f"só moeda acima da EMA{config['filtro_tendencia_d']} diária")
    elif thesis == "C":
        parts.append(f"compra rompimento da máxima de {config['canal_h']:g} h" +
                     (f" (+{config['folga_pct']:g}%)" if config.get("folga_pct") else ""))
        if config.get("saida_canal_h"):
            parts.append(f"sai ao perder a mínima de {config['saida_canal_h']:g} h")
        if config.get("acima_ema_h"):
            parts.append(f"só acima da EMA de {config['acima_ema_h']:g} h")
        parts.append(f"até {config.get('max_posicoes', 2)} posições")
    elif thesis == "E":
        kind = config.get("escolha", "vol")
        names = {"vol": "as mais voláteis", "momentum": "as mais fortes", "sobrevendida": "as que mais caíram",
                 "fixa": "/".join(config.get("moedas", [])),
                 "vol_rank": f"a {config.get('rank', 2)}ª mais volátil (volatilidade moderada)",
                 "forca_relativa": f"a alt mais forte contra o BTC (folga {config.get('folga_rel_pct', 2.0):g}%; senão BTC)",
                 "mista": f"a melhor em posto de volatilidade + {config.get('peso_tendencia', 0.5):g} × posto de retorno de {config.get('tendencia_h', 720):g} h",
                 "capitulacao": f"capitulação (queda 24 h ≥ {config.get('atr_mult', 3.0):g}×ATR e {config.get('ema_dist_pct', 2.5):g}% abaixo da EMA21 1 h)"}
        parts.append(f"ciclo com meta: compra {names[kind]}" + (f" de {config.get('escolha_h', 72):g} h" if kind in ("vol", "momentum", "sobrevendida", "vol_rank", "mista", "forca_relativa") else ""))
        if config.get("liquidez_top"):
            parts.append(f"só entre as {config['liquidez_top']} moedas de maior volume em 7 d")
        if config.get("regime_entrada"):
            kind_bad = config.get("gatilho_baixa", "z")
            texts = {"z": f"z-score ≤ −{config.get('z_baixa', 2.5):g} da média de {config.get('z_media_h', 72):g} h",
                     "capitulacao": f"capitulação (queda 24 h ≥ {config.get('atr_mult', 3.0):g}×ATR e {config.get('ema_dist_pct', 2.5):g}% abaixo da EMA21)",
                     "btc_queda": f"BTC caiu ≥ {config.get('btc_queda_pct', 4.0):g}% em 24 h",
                     "nunca": "nunca (fica em caixa)"}
            parts.append(f"se BTC < EMA{config['regime_entrada'].split('btc_ema_d')[1]} diária só compra com {texts[kind_bad]}")
        if config.get("rompe_h"):
            parts.append(f"só compra quando romper a máxima de {config['rompe_h']:g} h")
        if config.get("queda_pct"):
            parts.append(f"só depois de queda ≥ {config['queda_pct']:g}% da máxima de {config.get('queda_h', 24):g} h")
        if config.get("z_entrada"):
            parts.append(f"só entra com z-score ≤ −{config['z_entrada']:g} da média de {config.get('z_media_h', 72):g} h"
                         + (" (a mais esticada primeiro)" if config.get("ordem") == "z" else ""))
        if config.get("acima_ema_h"):
            parts.append(f"só moeda acima da EMA de {config['acima_ema_h']:g} h")
        if config.get("acima_ema_d"):
            parts.append(f"só moeda acima da EMA{config['acima_ema_d']} diária")
        parts.append(f"{config.get('max_posicoes', 2)} posição(ões)")
    elif thesis == "G":
        parts.append(f"grade de 2 fatias (~5,5 USDT) na mais volátil de {config.get('escolha_h', 336):g} h · degrau de {config.get('grade_pct', 2.0):g}%"
                     f" · recentra se ficar {config.get('grade_recentra_h', 24):g} h em caixa"
                     + (f" · stop da fatia {config['grade_stop_niveis']} degraus abaixo" if config.get("grade_stop_niveis") else ""))
    elif thesis == "F":
        parts.append(f"impulso: compra a moeda que subiu ≥ {config.get('impulso_pct', 4.7):g}% em {config.get('impulso_h', 24):g} h"
                     + (f" e RSI14 ≥ {config['rsi_min']:g}" if config.get("rsi_min") else "")
                     + (f" (até {config['impulso_max_pct']:g}%)" if config.get("impulso_max_pct") else "")
                     + (" (a mais volátil primeiro)" if config.get("ordem") == "vol" else " (a mais forte primeiro)"))
        if config.get("sai_sem_impulso_pct") is not None:
            parts.append(f"sai quando o retorno de {config.get('impulso_h', 24):g} h cai abaixo de {config['sai_sem_impulso_pct']:g}%")
        parts.append(f"{config.get('max_posicoes', 2)} posição(ões)")
    elif thesis in ("cesta", "moeda"):
        parts.append("segura a cesta inteira (sanidade, ignora ordem mínima)" if not config.get("moeda_fixa")
                     else f"segura {config['moeda_fixa']} 10 dias (sanidade)")
    if config.get("rotacao") and thesis != "A":
        parts.append(f"a cada {config.get('rebalanceia_h', 24):g} h troca para a 1ª do ranking se a atual cair do {config.get('mantem_rank', 1)}º lugar")
    if config.get("escada_queda_pct"):
        first_share = config.get("escada_primeira", 0.5)
        parts.append(f"escada: 1ª compra {100 * first_share:.0f}% do saldo, 2ª compra (resto) se cair {config['escada_queda_pct']:g}%"
                     + (f" — só quando BTC < EMA{config['regime_escada'].split('btc_ema_d')[1]} diária; em alta compra 100% sem escada"
                        if config.get("regime_escada", "").startswith("btc_ema_d") else ""))
    if config.get("alvo_pct"):
        parts.append(f"alvo +{config['alvo_pct']:g}%")
    if config.get("trail_recuo_pct"):
        parts.append(f"trailing {config['trail_recuo_pct']:g}% depois de +{config.get('trail_ativa_pct', 0):g}%")
    if config.get("stop_pct"):
        parts.append(f"stop −{config['stop_pct']:g}%")
    else:
        if thesis not in ("cesta", "moeda"):
            parts.append("sem stop")
    if config.get("hold_h"):
        parts.append(f"sai por tempo em {config['hold_h']:g} h")
    if config.get("entrada_limite_pct"):
        parts.append(f"entra com compra limitada {config['entrada_limite_pct']:g}% abaixo do último close (válida {config.get('entrada_limite_h', 12):g} h; senão compra a mercado)"
                     + (f" — só se a moeda está abaixo da EMA{config['limite_so_em_queda_d']} diária" if config.get("limite_so_em_queda_d") else ""))
    if config.get("escada_baixa_cesta_d"):
        parts.append(f"escada só quando a cesta do universo está abaixo da EMA de {config['escada_baixa_cesta_d']:g} d (em alta, 100% sem escada)")
    if config.get("abandona_queda_cesta_pct"):
        parts.append(f"abandona o ciclo (vende tudo e para) se a cesta cair {config['abandona_queda_cesta_pct']:g}% em {config.get('abandona_janela_h', 24):g} h")
    if config.get("caixa_baixa_cesta_d"):
        parts.append(f"não compra quando a cesta do universo está abaixo da sua EMA de {config['caixa_baixa_cesta_d']:g} d")
    if config.get("limite_baixa_cesta_d"):
        parts.append(f"desconto na compra só quando a cesta do universo está abaixo da EMA de {config['limite_baixa_cesta_d']:g} d")
    if config.get("sem_pump_h"):
        parts.append(f"não compra moeda que subiu mais de {config.get('sem_pump_pct', 10.0):g}% nas últimas {config['sem_pump_h']:g} h (topo de pump)")
    if config.get("sem_queda_agora_h"):
        parts.append(f"só compra se a moeda não caiu mais de {config.get('sem_queda_agora_pct', 2.0):g}% nas últimas {config['sem_queda_agora_h']:g} h")
    if config.get("exclui_queda_30d_pct"):
        parts.append(f"ignora moeda que caiu mais de {config['exclui_queda_30d_pct']:g}% em 30 d")
    if config.get("segunda_apos_queda_pct") is not None:
        parts.append(f"escada em outra moeda: 1ª compra 50%; se ela cair {config['segunda_apos_queda_pct']:g}%, compra a mais volátil seguinte com o resto")
    if config.get("par_correlacao_max") is not None:
        parts.append(f"a 2ª moeda precisa ter correlação ≤ {config['par_correlacao_max']:g} com a 1ª (retornos de 1 h, 14 d)")
    if config.get("rede_queda_pct"):
        parts.append(f"rede: se cair {config['rede_queda_pct']:g}%, vende no repique a −{config.get('rede_saida_pct', 0):g}% e troca de moeda")
    if config.get("troca_h"):
        parts.append(f"troca de moeda se após {config['troca_h']:g} h estiver ≤ −{config.get('troca_perda_pct', 0):g}%")
    if config.get("espera_reentrada_h"):
        parts.append(f"espera {config['espera_reentrada_h']:g} h para recomprar a mesma moeda")
    if config.get("regime"):
        regime = config["regime"]
        if regime.startswith("btc_ema_d"):
            text = f"BTC < EMA{regime.split('btc_ema_d')[1]} diária"
        else:
            text = f"BTC negativo em {regime.split('btc_ret_d')[1]} d"
        parts.append(("caixa (vende tudo) se " if config.get("caixa_no_ruim") else "não compra se ") + text)
    if config.get("meta_trava_pct"):
        if config.get("meta_modo") == "corre":
            parts.append(f"META que deixa correr: ao chegar a +{config['meta_trava_pct']:g}% no ciclo liga piso de +{config.get('meta_piso_pct', 4.05):g}% "
                         f"e trailing de {config.get('meta_recuo_pct', 3.0):g}% do pico (a partir da vela seguinte); saiu, para até o fim dos 10 d")
        else:
            mode_text = {"limite": "ordem limitada, nunca na vela da compra", "close": "vende no close da vela",
                         "abertura": "vende no open da vela seguinte"}[config.get("meta_modo", "limite")]
            parts.append(f"META: ao chegar a +{config['meta_trava_pct']:g}% no ciclo vende tudo ({mode_text}) e para até o fim dos 10 d")
    parts.append(f"velas de {timeframe}")
    return " · ".join(parts)


# ------------------------------------------------------------------------------------- tracker
def track(*arguments):
    for _attempt in range(5):
        try:
            completed = subprocess.run([sys.executable, os.path.join(ROOT, "devpanel", "track.py"), *arguments],
                                       cwd=ROOT, timeout=40, capture_output=True)
            if completed.returncode == 0:
                return
        except Exception:
            pass
        time.sleep(2)


# ------------------------------------------------------------------------------------- rodadas
REQUIRED_COLUMNS = ["nome", "tese", "descricao", "calibracao_pct_lucro4", "validacao_pct_lucro4",
                    "calibracao_pct_sem_trade", "calibracao_trades_por_janela", "calibracao_mediana_ret_com_trade",
                    "calibracao_pior_ret", "calibracao_dd_max", "calibracao_pct_dd15", "check"]


def risk_text(summary: dict) -> str:
    """Risco em português claro (calibração), para o painel."""
    def number(value, digits):
        return f"{value:+.{digits}f}".replace(".", ",").replace("-", "−")
    return (f" · RISCO calibração: média {number(summary.get('calibracao_media_ret', 0), 1)}%/janela"
            f" · pior {number(summary.get('calibracao_pior_ret', 0), 0)}%"
            f" · perda > 10% em {summary.get('calibracao_pct_perda10', 0):.0f}% das janelas"
            f" · reprovadas {number(summary.get('calibracao_media_ret_reprovadas', 0), 1)}% em média"
            f" · validação: média {number(summary.get('validacao_media_ret', 0), 1)}%/janela, pior {number(summary.get('validacao_pior_ret', 0), 0)}%")


def score_for_choice(summary: dict) -> float:
    """Só calibração: % aprovadas, desempate pela mediana com trade e pela fatia com DD > 15%."""
    return (summary.get("calibracao_pct_lucro4", 0) + 0.1 * summary.get("calibracao_mediana_ret_com_trade", 0)
            - 0.05 * summary.get("calibracao_pct_dd15", 0))


def write_round(round_number: int, summaries: list, names: list) -> str:
    path = os.path.join(REPORTS_DIR, f"calibracao-rodada{round_number}.csv")
    if os.path.exists(path):
        raise SystemExit(f"{path} já existe; não sobrescrevo (use outro número de rodada)")
    metric_names = sorted({key for summary in summaries for key in summary
                           if key.startswith(("calibracao_", "validacao_")) and key not in REQUIRED_COLUMNS})
    param_names = sorted({key for summary in summaries for key in summary["config"] if not key.startswith("_")})
    header = REQUIRED_COLUMNS + ["score_calibracao", "universo"] + metric_names + [f"param_{name}" for name in param_names]
    rows = []
    for name, summary in zip(names, summaries):
        config = summary["config"]
        row = {"nome": name.replace(f"R{round_number}-", f"R{round_number}-{universe_label()}-", 1),
               "tese": f"{config['tese']}·{universe_label()}", "universo": universe_label(),
               "descricao": describe(config) + risk_text(summary) + f" · universo {universe_text()}", "check": "intrabar",
               "score_calibracao": round(score_for_choice(summary), 4)}
        for key in REQUIRED_COLUMNS[3:-1] + metric_names:
            value = summary.get(key)
            row[key] = round(value, 4) if isinstance(value, float) else value
        for param_name in param_names:
            value = config.get(param_name)
            row[f"param_{param_name}"] = json.dumps(value, ensure_ascii=False) if isinstance(value, (list, dict)) else value
        rows.append(row)
    rows.sort(key=lambda row: -row["score_calibracao"])
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=header)
        writer.writeheader()
        writer.writerows(rows)
    return path


def run_configs(configs: list, processes: int = 4) -> list:
    started = time.time()
    if processes <= 1 or len(configs) < 4:
        summaries = [evaluate_safely(config) for config in configs]
    else:
        with multiprocessing.Pool(processes) as pool:
            summaries = pool.map(evaluate_safely, configs, chunksize=max(1, len(configs) // (processes * 4)))
    errors = [summary for summary in summaries if "erro" in summary]
    for summary in errors[:5]:
        print("ERRO", summary["erro"], summary["config"], flush=True)
    print(f"{len(configs)} configs em {time.time() - started:.1f} s ({len(errors)} com erro)", flush=True)
    return summaries


def print_table(summaries: list, names: list, top: int = 25):
    paired = sorted(zip(names, summaries), key=lambda pair: -score_for_choice(pair[1]))
    print(f"{'nome':44s} {'cal%':>6s} {'val%':>6s} {'semT':>5s} {'tr/j':>5s} {'medT':>6s} {'pior':>7s} {'dd15':>5s} {'vSem':>5s}")
    for name, summary in paired[:top]:
        if "erro" in summary:
            continue
        print(f"{name[:44]:44s} {summary['calibracao_pct_lucro4']:6.1f} {summary['validacao_pct_lucro4']:6.1f} "
              f"{summary['calibracao_pct_sem_trade']:5.1f} {summary['calibracao_trades_por_janela']:5.1f} "
              f"{summary['calibracao_mediana_ret_com_trade']:6.2f} {summary['calibracao_pior_ret']:7.1f} "
              f"{summary['calibracao_pct_dd15']:5.1f} {summary['validacao_pct_sem_trade']:5.1f}")


def grid(base: dict, **choices) -> list:
    keys = list(choices)
    configs = []
    for values in itertools.product(*(choices[key] for key in keys)):
        config = dict(base)
        config.update(dict(zip(keys, values)))
        configs.append(config)
    return configs


def config_name(config: dict, prefix: str) -> str:
    skip = {"tese", "timeframe"}
    compact = []
    for key, value in config.items():
        if key in skip or key.startswith("_") or value in (None, False):
            continue
        if isinstance(value, list):
            value = "+".join(str(item) for item in value)
        compact.append(f"{key}={value}")
    return f"{prefix}-{config['tese']}-{config.get('timeframe', '1h')}-" + ",".join(compact)


def load_grid(grid_name: str) -> list:
    from simulation import teses_grades
    return getattr(teses_grades, f"grade_{grid_name}")()


def mode_sanity(arguments):
    configs = [{"tese": "cesta", "timeframe": "1h"}]
    for symbol in SYMBOLS:
        configs.append({"tese": "cesta", "timeframe": "1h", "moeda_fixa": symbol})
    summaries = run_configs(configs, 1)
    for config, summary in zip(configs, summaries):
        label = config.get("moeda_fixa") or "CESTA"
        print(f"{label:6s} calib {summary['calibracao_pct_lucro4']:5.1f}% (n={summary['calibracao_janelas']}, sem trade "
              f"{summary['calibracao_pct_sem_trade']:4.1f}%)  valid {summary['validacao_pct_lucro4']:5.1f}% "
              f"(n={summary['validacao_janelas']})  mediana {summary['calibracao_mediana_ret']:+.2f}%")


def mode_round(arguments):
    configs = load_grid(arguments.grade)
    for config in configs:
        config["_passo"] = arguments.passo
    names = [f"R{arguments.rodada}-{index_number:03d}" for index_number in range(len(configs))]
    print(f"rodada {arguments.rodada}: grade {arguments.grade} com {len(configs)} configs", flush=True)
    summaries = run_configs(configs, arguments.processos)
    good = [(name, summary) for name, summary in zip(names, summaries) if "erro" not in summary]
    names = [name for name, _summary in good]
    summaries = [summary for _name, summary in good]
    print_table(summaries, names, arguments.top)
    path = write_round(arguments.rodada, summaries, names)
    print("CSV:", path)


def mode_window(arguments):
    config = json.loads(arguments.config)
    market = get_market(config.get("timeframe", "1h"))
    signals = build_signals(market, config)
    start_ms = date_to_ms(arguments.inicio)
    journal = []
    simulator = simulate_grid_window if config["tese"] == "G" else simulate_window
    result = simulator(market, signals, config, market.index_of(start_ms), market.index_of(start_ms + WINDOW_DAYS * DAY_MS), journal)
    print(describe(config))
    for line in journal:
        print(line)
    print(json.dumps(result, ensure_ascii=False, default=str))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="mode", required=True)
    sub.add_parser("sanidade")
    round_parser = sub.add_parser("rodada")
    round_parser.add_argument("--rodada", type=int, required=True)
    round_parser.add_argument("--grade", required=True)
    round_parser.add_argument("--passo", type=int, default=WINDOW_STEP_DAYS)
    round_parser.add_argument("--processos", type=int, default=4)
    round_parser.add_argument("--top", type=int, default=25)
    window_parser = sub.add_parser("janela")
    window_parser.add_argument("--config", required=True)
    window_parser.add_argument("--inicio", required=True)
    arguments = parser.parse_args()
    {"sanidade": mode_sanity, "rodada": mode_round, "janela": mode_window}[arguments.mode](arguments)


if __name__ == "__main__":
    main()
