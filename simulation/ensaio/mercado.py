"""Linha do tempo do ensaio e cliente PÚBLICO de replay (sem rede).

Modelo de tempo
---------------
A linha do tempo anda em velas de 15m (``data/sim``). Dentro de cada vela o preço segue um caminho
linear por partes com 16 pontos, um por minuto (minuto 0 = abertura, 15 = fechamento):

* ordem ``pior`` (padrão): O → L (min 5) → H (min 10) → C (min 15). Para uma posição comprada é o pior
  caso: a mínima vem antes da máxima (o stop dispara antes de o trailing armar);
* ordem ``engine``: como ``simulation/engine.py`` (vela de alta O→L→H→C, de baixa O→H→L→C).

Nada de lookahead: em ``agora`` o cliente só serve velas FECHADAS (``open_time + período <= agora``) mais
a vela EM FORMAÇÃO montada apenas com o caminho já percorrido (abertura, máxima/mínima até o minuto
atual, preço atual, volume proporcional ao tempo decorrido). É o que a Binance devolve no ``get_klines``
(a última linha é a vela aberta). Toda linha servida é conferida (``lookahead_violations``).

Velas de 1h/4h/1d são agregadas das de 15m da própria linha do tempo (assim as deformações sintéticas
valem em todos os tempos gráficos); o 1d anterior ao início das velas de 15m vem do arquivo 1d.
"""
from __future__ import annotations

import numpy
import pandas

from simulation import data as sim_data

MINUTE_MS = 60_000
BAR_MS = 900_000
INTERVAL_MS = {"1m": MINUTE_MS, "15m": BAR_MS, "1h": 3_600_000, "4h": 14_400_000, "1d": 86_400_000}
AGGREGATED_INTERVALS = ("15m", "1h", "4h", "1d")
PATH_POINTS = 16                    # minutos 0..15 dentro da vela de 15m
COINS = ["ADA", "AVAX", "BNB", "BTC", "DOGE", "ETH", "LINK", "POL", "SOL", "TRUMP", "XRP"]
QUOTE = "USDT"

# Filtros de exchangeInfo (aproximação dos valores da Binance spot; tickSize, stepSize).
SYMBOL_FILTERS = {
    "BTC": ("0.01", "0.00001"), "ETH": ("0.01", "0.0001"), "BNB": ("0.01", "0.001"),
    "SOL": ("0.01", "0.001"), "XRP": ("0.0001", "0.1"), "DOGE": ("0.00001", "1"),
    "ADA": ("0.0001", "0.1"), "AVAX": ("0.01", "0.01"), "LINK": ("0.01", "0.01"),
    "POL": ("0.0001", "0.1"), "TRUMP": ("0.01", "0.001"),
}
DEFAULT_FILTERS = ("0.0001", "0.01")

COLUMNS_15M = ("open_time", "open", "high", "low", "close", "volume", "quote_volume", "trades")


class ReplayMarketError(RuntimeError):
    """Pedido que a Binance recusaria (símbolo inexistente, intervalo não suportado)."""


def _load_frame(symbol, interval):
    frame = sim_data.load(symbol, interval)
    return frame.drop_duplicates("open_time").sort_values("open_time").reset_index(drop=True)


class Timeline:
    """Velas de 15m por símbolo (arrays numpy mutáveis para as deformações) + prefixo diário."""

    def __init__(self, coins, start_ms, end_ms, history_days=50, quote=QUOTE):
        self.coins = list(coins)
        self.quote = quote
        self.start_ms = int(start_ms)
        self.end_ms = int(end_ms)
        self.bars = {}
        self.daily_prefix = {}
        load_from_ms = self.start_ms - history_days * INTERVAL_MS["1d"]
        for coin_symbol in self.coins:
            market_symbol = f"{coin_symbol}{quote}"
            frame = _load_frame(market_symbol, "15m")
            frame = frame[(frame.open_time >= load_from_ms) & (frame.open_time < self.end_ms)]
            if frame.empty:
                continue
            self.bars[market_symbol] = {
                "open_time": frame.open_time.to_numpy(dtype=numpy.int64).copy(),
                "open": frame.open.to_numpy(dtype=float).copy(),
                "high": frame.high.to_numpy(dtype=float).copy(),
                "low": frame.low.to_numpy(dtype=float).copy(),
                "close": frame.close.to_numpy(dtype=float).copy(),
                "volume": frame.volume.to_numpy(dtype=float).copy(),
                "quote_volume": frame.quote_volume.to_numpy(dtype=float).copy(),
                "trades": frame.trades.to_numpy(dtype=float).copy(),
            }
            first_day_ms = int(frame.open_time.iloc[0]) // INTERVAL_MS["1d"] * INTERVAL_MS["1d"]
            # o dia parcial do início das velas de 15m também vem do arquivo (dia inteiro)
            if int(frame.open_time.iloc[0]) % INTERVAL_MS["1d"]:
                first_day_ms += INTERVAL_MS["1d"]
            daily = _load_frame(market_symbol, "1d")
            daily = daily[daily.open_time < first_day_ms]
            self.daily_prefix[market_symbol] = {
                "open_time": daily.open_time.to_numpy(dtype=numpy.int64),
                "open": daily.open.to_numpy(dtype=float), "high": daily.high.to_numpy(dtype=float),
                "low": daily.low.to_numpy(dtype=float), "close": daily.close.to_numpy(dtype=float),
                "volume": daily.volume.to_numpy(dtype=float), "quote_volume": daily.quote_volume.to_numpy(dtype=float),
                "trades": daily.trades.to_numpy(dtype=float),
                "first_aggregated_day_ms": first_day_ms,
            }

    @property
    def symbols(self):
        return list(self.bars)

    def bar_starts(self):
        """Grade comum de 15m dentro da janela [start, end)."""
        return numpy.arange(self.start_ms, self.end_ms, BAR_MS, dtype=numpy.int64)

    # ------------------------------------------------------------ deformações
    def scale_prices(self, market_symbol, from_ms, factor_at):
        """Multiplica OHLC a partir de ``from_ms`` por ``factor_at(open_ms) / factor_at(close_ms)``.

        ``factor_at(ms)`` é um fator contínuo; a vela recebe o fator da abertura no open, o do fechamento no
        close e o extremo correspondente na máxima/mínima (vela coerente: low <= open/close <= high)."""
        bars = self.bars[market_symbol]
        selected = numpy.flatnonzero(bars["open_time"] >= from_ms)
        for bar_index in selected:
            open_ms = int(bars["open_time"][bar_index])
            open_factor = float(factor_at(open_ms))
            close_factor = float(factor_at(open_ms + BAR_MS))
            bars["open"][bar_index] *= open_factor
            bars["close"][bar_index] *= close_factor
            bars["high"][bar_index] *= max(open_factor, close_factor)
            bars["low"][bar_index] *= min(open_factor, close_factor)
            self._fix_bar(bars, bar_index)

    def compress_range(self, market_symbol, from_ms, to_ms, compression):
        """Lateral estreita: desvio log do preço em relação ao preço de ``from_ms`` multiplicado por ``compression``."""
        bars = self.bars[market_symbol]
        selected = numpy.flatnonzero((bars["open_time"] >= from_ms) & (bars["open_time"] < to_ms))
        if len(selected) == 0:
            return
        anchor_price = float(bars["open"][selected[0]])
        for column in ("open", "high", "low", "close"):
            values = bars[column][selected]
            bars[column][selected] = anchor_price * numpy.exp(compression * numpy.log(values / anchor_price))
        after = numpy.flatnonzero(bars["open_time"] >= to_ms)
        if len(after):                                  # depois da lateral, mantém a continuidade do preço
            ratio = float(bars["close"][selected[-1]]) / float(bars["open"][after[0]])
            for column in ("open", "high", "low", "close"):
                bars[column][after] *= ratio
        for bar_index in selected:
            self._fix_bar(bars, bar_index)

    def wick(self, market_symbol, at_ms, depth_pct):
        """Pavio: a vela de 15m que contém ``at_ms`` desce ``depth_pct`` abaixo da abertura e volta."""
        bars = self.bars[market_symbol]
        positions = numpy.flatnonzero(bars["open_time"] == at_ms // BAR_MS * BAR_MS)
        if len(positions) == 0:
            return
        bar_index = positions[0]
        bars["low"][bar_index] = min(bars["low"][bar_index], bars["open"][bar_index] * (1 - depth_pct / 100.0))
        bars["volume"][bar_index] *= 4.0
        bars["quote_volume"][bar_index] *= 4.0

    def drop_bars(self, market_symbol, from_ms, to_ms):
        """Velas faltando (buraco nos dados da exchange)."""
        bars = self.bars[market_symbol]
        keep = ~((bars["open_time"] >= from_ms) & (bars["open_time"] < to_ms))
        for column in COLUMNS_15M:
            bars[column] = bars[column][keep]

    @staticmethod
    def _fix_bar(bars, bar_index):
        bars["high"][bar_index] = max(bars["high"][bar_index], bars["open"][bar_index], bars["close"][bar_index])
        bars["low"][bar_index] = min(bars["low"][bar_index], bars["open"][bar_index], bars["close"][bar_index])


def path_prices(open_price, high_price, low_price, close_price, order="pior"):
    """16 preços (minuto 0..15) do caminho dentro da vela."""
    if order == "engine" and close_price < open_price:
        vertices = (open_price, high_price, low_price, close_price)
    else:
        vertices = (open_price, low_price, high_price, close_price)
    minutes = numpy.arange(PATH_POINTS, dtype=float)
    return numpy.interp(minutes, [0.0, 5.0, 10.0, 15.0], vertices)


class ReplayMarket:
    """Estado do mercado no instante simulado + agregados de 1h/4h/1d (recalculados após deformação)."""

    def __init__(self, timeline, clock, order="pior"):
        self.timeline = timeline
        self.clock = clock
        self.order = order
        self.aggregates = {}
        self.current_bar_ms = None
        self.current_minute = 0
        self.lookahead_violations = []
        self.request_count = 0
        self.rebuild()

    # -------------------------------------------------------------- agregados
    def rebuild(self, market_symbols=None):
        for market_symbol in (market_symbols or self.timeline.symbols):
            self.aggregates[market_symbol] = self._aggregate(market_symbol)
            self._index_cache_clear(market_symbol)

    def _index_cache_clear(self, market_symbol):
        self._bar_index_cache = {}

    def _aggregate(self, market_symbol):
        bars = self.timeline.bars[market_symbol]
        result = {"15m": dict(bars)}
        for interval in ("1h", "4h", "1d"):
            period_ms = INTERVAL_MS[interval]
            groups = bars["open_time"] // period_ms * period_ms
            unique_starts, first_positions = numpy.unique(groups, return_index=True)
            if len(unique_starts) == 0:
                result[interval] = {column: numpy.array([]) for column in COLUMNS_15M}
                continue
            boundaries = numpy.append(first_positions, len(groups))
            aggregated = {
                "open_time": unique_starts.astype(numpy.int64),
                "open": bars["open"][first_positions],
                "high": numpy.maximum.reduceat(bars["high"], first_positions),
                "low": numpy.minimum.reduceat(bars["low"], first_positions),
                "close": bars["close"][boundaries[1:] - 1],
                "volume": numpy.add.reduceat(bars["volume"], first_positions),
                "quote_volume": numpy.add.reduceat(bars["quote_volume"], first_positions),
                "trades": numpy.add.reduceat(bars["trades"], first_positions),
            }
            if interval == "1d":
                prefix = self.timeline.daily_prefix.get(market_symbol)
                first_full_day = prefix["first_aggregated_day_ms"] if prefix else 0
                keep = aggregated["open_time"] >= first_full_day
                aggregated = {column: values[keep] for column, values in aggregated.items()}
                if prefix is not None and len(prefix["open_time"]):
                    aggregated = {column: numpy.concatenate([prefix[column], aggregated[column]])
                                  for column in COLUMNS_15M}
            result[interval] = aggregated
        return result

    # ------------------------------------------------------------------ tempo
    def set_tick(self, bar_ms, minute):
        """Posiciona o mercado no minuto ``minute`` (0..15) da vela que abre em ``bar_ms``."""
        self.current_bar_ms = int(bar_ms)
        self.current_minute = int(minute)

    def now_ms(self):
        return int(self.clock() * 1000)

    def _bar_position(self, market_symbol, bar_ms):
        key = (market_symbol, bar_ms)
        cache = self._bar_index_cache
        if key not in cache:
            open_times = self.timeline.bars[market_symbol]["open_time"]
            position = int(numpy.searchsorted(open_times, bar_ms))
            cache[key] = position if position < len(open_times) and int(open_times[position]) == bar_ms else -1
            if len(cache) > 50_000:
                cache.clear()
        return cache[key]

    def partial_bar(self, market_symbol):
        """(o, h, l, c, fração do volume) da vela de 15m em formação, ou None se não há vela agora (buraco)."""
        if self.current_bar_ms is None:
            return None
        position = self._bar_position(market_symbol, self.current_bar_ms)
        if position < 0:
            return None
        bars = self.timeline.bars[market_symbol]
        prices = path_prices(bars["open"][position], bars["high"][position], bars["low"][position],
                             bars["close"][position], self.order)
        seen = prices[: self.current_minute + 1]
        return (float(seen[0]), float(seen.max()), float(seen.min()), float(seen[-1]),
                self.current_minute / 15.0, position)

    def price(self, market_symbol):
        """Preço atual: caminho da vela corrente; sem vela (buraco) = último fechamento conhecido."""
        partial = self.partial_bar(market_symbol)
        if partial is not None:
            return partial[3]
        bars = self.timeline.bars[market_symbol]
        position = int(numpy.searchsorted(bars["open_time"], self.current_bar_ms)) - 1
        if position < 0:
            raise ReplayMarketError(f"sem preço para {market_symbol}")
        return float(bars["close"][position])

    # ---------------------------------------------------------------- klines
    def klines(self, market_symbol, interval, limit=500, start_ms=None, end_ms=None):
        self.request_count += 1
        if market_symbol not in self.aggregates:
            raise ReplayMarketError(f"Invalid symbol {market_symbol}")
        now_ms = self.now_ms()
        if interval == "1m":
            return self._closed_15m_as_minutes(market_symbol, now_ms, start_ms, end_ms, limit)
        if interval not in AGGREGATED_INTERVALS:
            raise ReplayMarketError(f"intervalo {interval} não suportado no ensaio")
        period_ms = INTERVAL_MS[interval]
        aggregated = self.aggregates[market_symbol][interval]
        open_times = aggregated["open_time"]
        period_start = now_ms // period_ms * period_ms
        closed_count = int(numpy.searchsorted(open_times, period_start))   # open < início do período atual
        forming = self._forming_row(market_symbol, interval, period_start, now_ms)
        low_position = 0
        if start_ms is not None:
            low_position = int(numpy.searchsorted(open_times, int(start_ms)))
        high_position = closed_count
        if end_ms is not None:
            high_position = min(high_position, int(numpy.searchsorted(open_times, int(end_ms), side="right")))
        include_forming = forming is not None and (end_ms is None or period_start <= int(end_ms)) \
            and (start_ms is None or period_start >= int(start_ms))
        limit = int(limit or 500)
        if start_ms is not None:
            take_closed = min(max(0, high_position - low_position), limit)
            first_position = low_position
            include_forming = include_forming and take_closed < limit
        else:
            take_closed = min(max(0, high_position - low_position), limit - (1 if include_forming else 0))
            first_position = high_position - take_closed
        rows = []
        for position in range(first_position, first_position + take_closed):
            open_ms = int(open_times[position])
            if open_ms + period_ms > now_ms:
                self.lookahead_violations.append((now_ms, market_symbol, interval, open_ms))
            rows.append([open_ms, repr(float(aggregated["open"][position])), repr(float(aggregated["high"][position])),
                         repr(float(aggregated["low"][position])), repr(float(aggregated["close"][position])),
                         repr(float(aggregated["volume"][position])), open_ms + period_ms - 1,
                         repr(float(aggregated["quote_volume"][position])), int(aggregated["trades"][position]),
                         "0", "0", "0"])
        if include_forming:
            rows.append(forming)
        return rows

    def _forming_row(self, market_symbol, interval, period_start, now_ms):
        """Vela do período atual: velas de 15m FECHADAS do período + a de 15m em formação (caminho até agora)."""
        bars = self.timeline.bars[market_symbol]
        open_times = bars["open_time"]
        partial = self.partial_bar(market_symbol)
        current_bar_start = self.current_bar_ms
        first = int(numpy.searchsorted(open_times, period_start))
        last = int(numpy.searchsorted(open_times, current_bar_start))      # velas de 15m fechadas do período
        if interval == "1d" and period_start < self.timeline.daily_prefix.get(market_symbol, {}).get(
                "first_aggregated_day_ms", 0):
            return None
        pieces_open, pieces_high, pieces_low, pieces_close = [], [], [], []
        volume = quote_volume = trades = 0.0
        if last > first:
            pieces_open.append(float(bars["open"][first]))
            pieces_high.append(float(bars["high"][first:last].max()))
            pieces_low.append(float(bars["low"][first:last].min()))
            pieces_close.append(float(bars["close"][last - 1]))
            volume += float(bars["volume"][first:last].sum())
            quote_volume += float(bars["quote_volume"][first:last].sum())
            trades += float(bars["trades"][first:last].sum())
        if partial is not None:
            open_price, high_price, low_price, close_price, volume_fraction, position = partial
            pieces_open.append(open_price)
            pieces_high.append(high_price)
            pieces_low.append(low_price)
            pieces_close.append(close_price)
            volume += float(bars["volume"][position]) * volume_fraction
            quote_volume += float(bars["quote_volume"][position]) * volume_fraction
            trades += float(bars["trades"][position]) * volume_fraction
        if not pieces_open:
            return None
        period_ms = INTERVAL_MS[interval]
        return [int(period_start), repr(pieces_open[0]), repr(max(pieces_high)), repr(min(pieces_low)),
                repr(pieces_close[-1]), repr(volume), int(period_start) + period_ms - 1, repr(quote_volume),
                int(trades), "0", "0", "0"]

    def _closed_15m_as_minutes(self, market_symbol, now_ms, start_ms, end_ms, limit):
        """Pedido de velas de 1m (fill da compra limit do papel): servimos as velas de 15m FECHADAS que cabem
        INTEIRAS em [start, end] (conservador: o trecho parcial da validade só é visto pelo preço atual)."""
        bars = self.timeline.bars[market_symbol]
        open_times = bars["open_time"]
        start_ms = int(start_ms or 0)
        end_ms = int(end_ms if end_ms is not None else now_ms)
        first = int(numpy.searchsorted(open_times, start_ms))
        rows = []
        for position in range(first, len(open_times)):
            open_ms = int(open_times[position])
            if open_ms + BAR_MS - 1 > end_ms or open_ms + BAR_MS > now_ms or len(rows) >= int(limit or 500):
                break
            rows.append([open_ms, repr(float(bars["open"][position])), repr(float(bars["high"][position])),
                         repr(float(bars["low"][position])), repr(float(bars["close"][position])),
                         repr(float(bars["volume"][position])), open_ms + BAR_MS - 1,
                         repr(float(bars["quote_volume"][position])), int(bars["trades"][position]), "0", "0", "0"])
        return rows

    # ----------------------------------------------------------------- ticker
    def ticker_24h(self, market_symbol):
        """Ticker 24h rolante (como /api/v3/ticker/24hr) no instante atual."""
        if market_symbol not in self.aggregates:
            raise ReplayMarketError(f"Invalid symbol {market_symbol}")
        bars = self.timeline.bars[market_symbol]
        open_times = bars["open_time"]
        current_bar_start = self.current_bar_ms
        first = int(numpy.searchsorted(open_times, current_bar_start - 96 * BAR_MS))
        last = int(numpy.searchsorted(open_times, current_bar_start))
        last_price = self.price(market_symbol)
        partial = self.partial_bar(market_symbol)
        highs = [float(bars["high"][first:last].max())] if last > first else []
        lows = [float(bars["low"][first:last].min())] if last > first else []
        quote_volume = float(bars["quote_volume"][first:last].sum()) if last > first else 0.0
        volume = float(bars["volume"][first:last].sum()) if last > first else 0.0
        open_price = float(bars["open"][first]) if last > first else last_price
        if partial is not None:
            highs.append(partial[1])
            lows.append(partial[2])
            quote_volume += float(bars["quote_volume"][partial[5]]) * partial[4]
            volume += float(bars["volume"][partial[5]]) * partial[4]
        high_price = max(highs) if highs else last_price
        low_price = min(lows) if lows else last_price
        change = last_price - open_price
        change_pct = change / open_price * 100 if open_price > 0 else 0.0
        return {"symbol": market_symbol, "priceChange": repr(change), "priceChangePercent": f"{change_pct:.3f}",
                "lastPrice": repr(last_price), "openPrice": repr(open_price), "highPrice": repr(high_price),
                "lowPrice": repr(low_price), "volume": repr(volume), "quoteVolume": repr(quote_volume),
                "closeTime": self.now_ms(), "count": 0}


class FaultPlan:
    """Falhas injetadas no cliente público (determinísticas por semente)."""

    def __init__(self, error_rate=0.0, methods=("get_ticker", "get_klines", "get_symbol_ticker"), seed=7,
                 windows=()):
        self.error_rate = float(error_rate)
        self.methods = set(methods)
        self.random = numpy.random.default_rng(seed)
        self.windows = list(windows)          # [(início_ms, fim_ms)] em que TODA chamada falha
        self.injected = 0

    def maybe_fail(self, method_name, now_ms):
        if method_name not in self.methods:
            return
        in_window = any(window_start <= now_ms < window_end for window_start, window_end in self.windows)
        if in_window or (self.error_rate > 0 and self.random.random() < self.error_rate):
            self.injected += 1
            raise ConnectionError(f"[ensaio] falha injetada em {method_name} (Read timed out)")


class ReplayPublicClient:
    """Mesma interface pública da python-binance que o ``PaperClient`` delega (sem rede)."""

    def __init__(self, market, faults=None):
        self.market = market
        self.faults = faults
        self.calls = {}

    def _count(self, method_name):
        self.calls[method_name] = self.calls.get(method_name, 0) + 1
        if self.faults is not None:
            self.faults.maybe_fail(method_name, self.market.now_ms())

    def get_klines(self, symbol=None, interval=None, limit=500, startTime=None, endTime=None, **params):
        self._count("get_klines")
        return self.market.klines(str(symbol).upper(), interval, limit=limit, start_ms=startTime, end_ms=endTime)

    def get_ticker(self, symbol=None, **params):
        self._count("get_ticker")
        if symbol is None:
            return [self.market.ticker_24h(market_symbol) for market_symbol in self.market.timeline.symbols]
        return self.market.ticker_24h(str(symbol).upper())

    def get_symbol_ticker(self, symbol=None, **params):
        self._count("get_symbol_ticker")
        if symbol is None:
            return [{"symbol": market_symbol, "price": repr(self.market.price(market_symbol))}
                    for market_symbol in self.market.timeline.symbols]
        market_symbol = str(symbol).upper()
        if market_symbol not in self.market.aggregates:
            raise ReplayMarketError(f"Invalid symbol {market_symbol}")
        return {"symbol": market_symbol, "price": repr(self.market.price(market_symbol))}

    def get_symbol_info(self, symbol):
        self._count("get_symbol_info")
        market_symbol = str(symbol).upper()
        if market_symbol not in self.market.aggregates:
            return None
        tick_size, step_size = SYMBOL_FILTERS.get(market_symbol[: -len(QUOTE)], DEFAULT_FILTERS)
        return {"symbol": market_symbol, "status": "TRADING",
                "filters": [{"filterType": "PRICE_FILTER", "tickSize": tick_size},
                            {"filterType": "LOT_SIZE", "stepSize": step_size},
                            {"filterType": "NOTIONAL", "minNotional": "5.0"}]}

    def get_server_time(self):
        return {"serverTime": self.market.now_ms()}

    def ping(self):
        return {}


def date_to_ms(date_text):
    return int(pandas.Timestamp(date_text, tz="UTC").timestamp() * 1000)


def ms_to_text(time_ms, with_time=True):
    stamp = pandas.Timestamp(int(time_ms), unit="ms", tz="UTC")
    return stamp.strftime("%Y-%m-%d %H:%M") if with_time else stamp.strftime("%Y-%m-%d")

