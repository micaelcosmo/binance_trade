"""Pré-filtro FOLGADO do Porteiro: só acelera, nunca decide.

Medido em 2026-12-12: ``Strategy.get_enriched_data`` custa ~120 ms por moeda (pandas_ta + DataFrames).
Minerar as 11 moedas a cada ciclo dá ~1,3 s por scout → horas por janela de 25 dias.

Ideia: uma moeda que NÃO passa numa versão afrouxada do Porteiro também não passa no Porteiro real, então
tirá-la da lista minerada daquele scout não muda nenhuma decisão do bot (o lote da IA, o Tribunal e o veto
"nenhuma candidata" ficam idênticos). Só mudam os campos de UI (hot/cold e dossiê).

Folgas (todas para o lado de deixar passar):
- variação 24h na faixa do bot (mesmo ticker servido ao bot, margem de 0,01 p.p.);
- queda mínima 24h ≤ −0,6 × ATR%(SMA14 do TR de 1h)  (o bot exige ≤ −2 × ATR% RMA);
- distância à EMA21 de 1h < 0% (o bot exige < −1%);
- toque na Bollinger com 0,8 × o desvio do bot e desvio populacional;
- volume da vela de 15m em formação ≥ 70% da média das 10 anteriores (o bot: 80%).

O modo ``auditoria`` do harness minera TODAS as moedas e registra cada candidata do Porteiro real que o
pré-filtro teria barrado (deve ser zero).
"""
from __future__ import annotations

import numpy

from simulation.ensaio.mercado import INTERVAL_MS

HOUR_MS = INTERVAL_MS["1h"]


class LoosePorteiro:
    def __init__(self, market):
        self.market = market
        self.ema_cache = {}
        self.true_range_cache = {}

    def invalidate(self):
        self.ema_cache = {}
        self.true_range_cache = {}

    def _hourly_series(self, market_symbol):
        if market_symbol not in self.ema_cache:
            hourly = self.market.aggregates[market_symbol]["1h"]
            closes = numpy.asarray(hourly["close"], dtype=float)
            alpha = 2.0 / 22.0
            ema = numpy.empty_like(closes)
            running = closes[0] if len(closes) else 0.0
            for position, close_price in enumerate(closes):
                running = close_price if position == 0 else running + alpha * (close_price - running)
                ema[position] = running
            highs = numpy.asarray(hourly["high"], dtype=float)
            lows = numpy.asarray(hourly["low"], dtype=float)
            previous_close = numpy.concatenate([[closes[0] if len(closes) else 0.0], closes[:-1]])
            true_range = numpy.maximum(highs - lows, numpy.maximum(abs(highs - previous_close),
                                                                    abs(lows - previous_close)))
            self.ema_cache[market_symbol] = ema
            self.true_range_cache[market_symbol] = true_range
        return self.ema_cache[market_symbol], self.true_range_cache[market_symbol]

    @staticmethod
    def _touch(lows, closes, window, deviation_multiplier, rows):
        """Algum dos últimos ``rows`` com mínima ≤ média(window) − k × desvio (populacional)."""
        for offset in range(rows):
            end = len(closes) - offset
            if end < window:
                return True                       # dado curto: deixa o bot decidir
            sample = closes[end - window:end]
            lower_band = sample.mean() - deviation_multiplier * sample.std()
            if lows[end - 1] <= lower_band:
                return True
        return False

    def may_pass(self, market_symbol, params, bollinger_std):
        """True se a moeda PODE passar no Porteiro do bot neste instante (na dúvida, True)."""
        market = self.market
        try:
            partial = market.partial_bar(market_symbol)
            if partial is None:
                return True
            ticker = market.ticker_24h(market_symbol)
            price = float(ticker["lastPrice"])
            change_pct = float(ticker["priceChangePercent"])
            open_price = float(ticker["openPrice"])
            low_price = float(ticker["lowPrice"])
            minimum_change_pct = (low_price - open_price) / open_price * 100 if open_price > 0 else 0.0
            if not (-float(params.disaster_stop_pct) - 0.01 <= change_pct <= float(params.change_24h_max_pct) + 0.01):
                # o Tribunal exige variação ainda menor (swap_change_24h_max_pct), então também fica de fora
                return False

            bars = market.timeline.bars[market_symbol]
            position = partial[5]
            if position < 10:
                return True
            previous_volumes = bars["volume"][position - 10:position]
            average_volume = float(previous_volumes.mean())
            forming_volume = float(bars["volume"][position]) * partial[4]
            if average_volume > 0 and forming_volume / average_volume * 100 < float(params.volume_15m_min_pct) - 10.0:
                return False

            hourly = market.aggregates[market_symbol]["1h"]
            hour_start = market.current_bar_ms // HOUR_MS * HOUR_MS
            closed_hours = int(numpy.searchsorted(hourly["open_time"], hour_start))
            if closed_hours < 25:
                return True
            ema, true_range = self._hourly_series(market_symbol)
            previous_ema = float(ema[closed_hours - 1])
            ema_now = previous_ema + 2.0 / 22.0 * (price - previous_ema)
            if ema_now > 0 and (price - ema_now) / ema_now * 100 >= float(params.ema21_max_distance_pct) + 1.0:
                return False
            atr_pct = float(true_range[closed_hours - 14:closed_hours].mean()) / price * 100 if price > 0 else 0.0
            if minimum_change_pct > -0.6 * float(params.atr_bottom_multiplier) / 2.0 * atr_pct:
                return False

            deviation_multiplier = 0.8 * float(bollinger_std)
            # 15m: últimas 3 linhas (2 fechadas + a em formação)
            closes_15m = numpy.append(bars["close"][max(0, position - 24):position], partial[3])
            lows_15m = numpy.append(bars["low"][max(0, position - 24):position], partial[2])
            if self._touch(lows_15m, closes_15m, 20, deviation_multiplier, 3):
                return True
            # 1h: últimas 2 linhas (1 fechada + a em formação)
            forming_hour = market._forming_row(market_symbol, "1h", hour_start, market.now_ms())
            closes_1h = numpy.append(numpy.asarray(hourly["close"][max(0, closed_hours - 24):closed_hours], float),
                                     float(forming_hour[4]) if forming_hour else price)
            lows_1h = numpy.append(numpy.asarray(hourly["low"][max(0, closed_hours - 24):closed_hours], float),
                                   float(forming_hour[3]) if forming_hour else price)
            return self._touch(lows_1h, closes_1h, 20, deviation_multiplier, 2)
        except Exception:
            return True

