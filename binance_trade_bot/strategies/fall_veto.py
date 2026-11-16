"""Veto de queda D1 + saída antecipada (D-021, T-134) — SÓ no modo papel.

Réplica do detector da variante D1 de ``simulation/modo_queda.py``
(``QuedaParams(breadth_ema_h=336, breadth_min_frac=0.7, hold_h=24)``):

- amplitude = fração das moedas de ``fall_veto_breadth_coins`` (padrão: as 11
  moedas de data/sim em que o limite de 70% foi calibrado; independe da
  SUPPORTED_COIN_LIST que a profit_gain opera) cujo fechamento da última vela
  de 1h FECHADA está abaixo da EMA de N h dos fechamentos de 1h. EMA igual à da simulação: ``ffill`` e depois
  ``ewm(span=N, adjust=False, min_periods=N)``;
- só vale com pelo menos ``max(3, len(lista) // 2)`` moedas com dado válido;
- dispara com amplitude ≥ limite; fica ligado enquanto houver disparo nas
  últimas ``hold + 1`` velas de 1h (``rolling(hold + 1, min_periods=max(1, (hold + 1) // 2)).max()``,
  como a simulação). Com hold = 24, apaga 25 h depois do fechamento da última
  vela de 1h que disparou.

Dados: rotas públicas ``get_klines`` (1000 velas de 1h por moeda na primeira
vez, depois só as novas), recalculado quando fecha uma vela de 1h nova. Falha
de consulta = mantém o último estado conhecido e loga; nunca levanta exceção.
"""
from __future__ import annotations

import time

import numpy
import pandas

HOUR_MS = 3_600_000
HISTORY_FETCH_LIMIT = 1000          # 1ª carga: ~41 dias de 1h por moeda (limite da Binance por chamada)
RETRY_ROUNDS_PER_HOUR = 3           # moeda sem a última vela: até 3 novas tentativas na mesma hora
MAX_HISTORY_HOURS = 3000            # memória por moeda (≈ 125 dias); o início da EMA pesa (1 − 2/337)^3000 ≈ 0


# --------------------------------------------- mesmas fórmulas da simulação
def exponential_average(close_matrix, span_hours):
    """EMA por moeda ([moeda, hora]); idêntica a ``simulation.modo_queda.exponential_average``."""
    frame = pandas.DataFrame(numpy.atleast_2d(close_matrix).T)
    return frame.ffill().ewm(span=span_hours, adjust=False, min_periods=span_hours).mean().to_numpy().T


def rolling_max_hours(values, hours):
    """Idêntica a ``simulation.modo_queda.rolling_max_hours``."""
    frame = pandas.DataFrame(numpy.atleast_2d(values).T)
    return frame.rolling(hours, min_periods=max(1, hours // 2)).max().to_numpy().T


def breadth_series(close_matrix, ema_hours, min_fraction, configured_coin_count):
    """(fração abaixo da EMA, moedas válidas, disparo) por hora — componente de amplitude da simulação."""
    close_matrix = numpy.atleast_2d(numpy.asarray(close_matrix, dtype=float))
    with numpy.errstate(invalid="ignore"):
        coin_ema = exponential_average(close_matrix, ema_hours)
        valid = numpy.isfinite(coin_ema) & numpy.isfinite(close_matrix)
        below = (close_matrix < coin_ema) & valid
        valid_count = valid.sum(axis=0)
        fraction = below.sum(axis=0) / numpy.maximum(valid_count, 1)
        component = (fraction >= min_fraction) & (valid_count >= max(3, int(configured_coin_count) // 2))
    return fraction, valid_count, component


def hold_flags(component, hold_hours):
    """Detector com espera: ligado se disparou em alguma das últimas ``hold + 1`` horas."""
    component = numpy.asarray(component, dtype=bool)
    if hold_hours > 0:
        return rolling_max_hours(component.astype(float), int(hold_hours) + 1)[0] > 0
    return component.copy()


class FallDetector:
    """Mantém o histórico de 1h das moedas e o estado do detector D1."""

    def __init__(self, client, coins, base_coin, params, logger, clock=time.time, restored_state=None):
        self.client = client
        self.coins = list(dict.fromkeys(coin for coin in coins if coin and coin != base_coin))
        self.base_coin = base_coin
        self.ema_hours = int(params.fall_veto_breadth_ema_hours)
        self.min_fraction = float(params.fall_veto_breadth_min_fraction)
        self.hold_hours = int(params.fall_veto_hold_hours)
        self.logger = logger
        self.clock = clock
        self.closes = {}                 # moeda -> {open_ms: close} (só velas fechadas)
        self.coins_with_data = set()
        self.retry_coins = set()
        self.retry_rounds_left = RETRY_ROUNDS_PER_HOUR
        self.last_closed_hour_ms = None  # abertura da última vela de 1h fechada já processada
        self._failure_logged = set()
        self.state = {"ligado": False, "fracao": None, "moedas": 0, "ativo_ate_epoch": None,
                      "atualizado_epoch": None, "hora_ms": None}
        if isinstance(restored_state, dict):   # último estado conhecido (vale até a 1ª conta nova)
            for key in self.state:
                if key in restored_state:
                    self.state[key] = restored_state[key]
            self.state["ligado"] = bool(self.state.get("ligado"))

    # ------------------------------------------------------------ estado
    def is_on(self):
        return bool(self.state.get("ligado"))

    def export_state(self):
        return dict(self.state)

    # ------------------------------------------------------------- dados
    def _log_failure(self, coin_symbol, message):
        if coin_symbol not in self._failure_logged:
            self._failure_logged.add(coin_symbol)
            self.logger.warning(f"🌧️ [MODO QUEDA] {message}")

    def _fetch_coin(self, coin_symbol, now_ms):
        known_closes = self.closes.setdefault(coin_symbol, {})
        market_symbol = f"{coin_symbol}{self.base_coin}"
        try:
            if known_closes:
                klines = self.client.get_klines(symbol=market_symbol, interval="1h",
                                                startTime=max(known_closes) + HOUR_MS, limit=HISTORY_FETCH_LIMIT)
            else:
                klines = self.client.get_klines(symbol=market_symbol, interval="1h", limit=HISTORY_FETCH_LIMIT)
            for kline in klines or []:
                if int(kline[6]) < now_ms:                  # só vela FECHADA
                    known_closes[int(kline[0])] = float(kline[4])
        except Exception as fetch_error:
            self._log_failure(coin_symbol, f"falha ao buscar velas de 1h de {market_symbol} ({fetch_error}); "
                                           f"mantendo o último estado conhecido.")
            return False
        if len(known_closes) > MAX_HISTORY_HOURS:
            for open_ms in sorted(known_closes)[:-MAX_HISTORY_HOURS]:
                del known_closes[open_ms]
        if known_closes:
            self.coins_with_data.add(coin_symbol)
            self._failure_logged.discard(coin_symbol)
        return True

    def update(self):
        """Recalcula se fechou uma vela de 1h nova (ou faltou moeda na última conta).
        Retorna True quando o estado foi recalculado. Nunca levanta exceção."""
        try:
            now_ms = int(float(self.clock()) * 1000)
            latest_closed_hour_ms = now_ms // HOUR_MS * HOUR_MS - HOUR_MS
            if latest_closed_hour_ms == self.last_closed_hour_ms:
                if not self.retry_coins or self.retry_rounds_left <= 0:
                    return False
                self.retry_rounds_left -= 1
                coins_to_fetch = sorted(self.retry_coins)
            else:
                self.retry_rounds_left = RETRY_ROUNDS_PER_HOUR
                coins_to_fetch = list(self.coins)
            fetched_any = False
            for coin_symbol in coins_to_fetch:
                fetched_any = self._fetch_coin(coin_symbol, now_ms) or fetched_any
            self.retry_coins = {coin_symbol for coin_symbol in self.coins_with_data
                                if max(self.closes[coin_symbol]) < latest_closed_hour_ms}
            if not fetched_any or not self.coins_with_data:
                self.last_closed_hour_ms = latest_closed_hour_ms   # tenta de novo na próxima hora
                return False
            self.last_closed_hour_ms = latest_closed_hour_ms
            return self._recompute(latest_closed_hour_ms, now_ms)
        except Exception as update_error:
            self.logger.error(f"🌧️ [MODO QUEDA] erro ao recalcular o detector ({update_error}); "
                              f"mantendo o último estado conhecido.")
            return False

    def _recompute(self, latest_closed_hour_ms, now_ms):
        first_open_ms = min(min(self.closes[coin_symbol]) for coin_symbol in self.coins_with_data)
        first_open_ms = max(first_open_ms, latest_closed_hour_ms - (MAX_HISTORY_HOURS - 1) * HOUR_MS)
        hour_grid = numpy.arange(first_open_ms, latest_closed_hour_ms + 1, HOUR_MS, dtype=numpy.int64)
        if len(hour_grid) == 0:
            return False
        coin_rows = sorted(self.coins_with_data)
        close_matrix = numpy.full((len(coin_rows), len(hour_grid)), numpy.nan)
        for row_index, coin_symbol in enumerate(coin_rows):
            for open_ms, close_price in self.closes[coin_symbol].items():
                column = (open_ms - first_open_ms) // HOUR_MS
                if 0 <= column < len(hour_grid):
                    close_matrix[row_index, column] = close_price
        fraction, valid_count, component = breadth_series(close_matrix, self.ema_hours, self.min_fraction,
                                                          len(self.coins))
        minimum_valid_coins = max(3, len(self.coins) // 2)
        if int(valid_count[-1]) < minimum_valid_coins:
            # dado insuficiente na última hora (falha de rede/histórico curto): não decide, mantém o estado
            self._log_failure("__amplitude__", f"só {int(valid_count[-1])} moedas com dado válido na última hora "
                                               f"(mínimo {minimum_valid_coins}); mantendo o último estado conhecido.")
            return False
        self._failure_logged.discard("__amplitude__")
        flags = hold_flags(component, self.hold_hours)
        is_on = bool(flags[-1])
        active_until_epoch = None
        if is_on:
            fired_columns = numpy.flatnonzero(component)
            last_fired_open_ms = int(hour_grid[fired_columns[-1]])
            active_until_epoch = (last_fired_open_ms + (self.hold_hours + 2) * HOUR_MS) / 1000.0
        self.state = {
            "ligado": is_on,
            "fracao": float(fraction[-1]) if int(valid_count[-1]) > 0 else None,
            "moedas": int(valid_count[-1]),
            "ativo_ate_epoch": active_until_epoch,
            "atualizado_epoch": now_ms / 1000.0,
            "hora_ms": int(latest_closed_hour_ms),
        }
        return True
