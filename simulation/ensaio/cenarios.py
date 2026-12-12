"""Cenários do ensaio: janelas históricas de 25 dias e sintéticos adversariais."""
from __future__ import annotations

import dataclasses
import math
import types

from simulation.ensaio.harness import Scenario
from simulation.ensaio.mercado import BAR_MS

DAY_MS = 86_400_000

# Janelas históricas de 25 d (início UTC). Regime classificado no relatório pelo retorno da cesta.
HISTORICAL_STARTS = {
    "h01_2024-08": "2024-08-01",
    "h02_2024-11": "2024-11-05",
    "h03_2025-02": "2025-02-01",
    "h04_2025-04": "2025-04-20",
    "h05_2025-10": "2025-10-01",
    "h06_2026-02": "2026-02-01",
    "h07_2026-05": "2026-05-05",
    "h08_2026-08": "2026-08-01",
    "h09_2026-10": "2026-10-15",
}

SYNTHETIC_BASE_START = "2025-04-20"     # janela real (recuperação) em que o bot opera; deformada abaixo


def historical(name, extras=True, ia="stub"):
    suffix = ("" if extras else "_semextras") + ("" if ia == "stub" else "_iadet")
    return Scenario(name=name + suffix, start=HISTORICAL_STARTS[name], days=25.0, kind="historico",
                    extras=extras, ia=ia,
                    description=f"histórico 25 d desde {HISTORICAL_STARTS[name]}"
                                f"{'' if extras else ', sem veto D1/limit'}{'' if ia == 'stub' else ', IA determinística'}")


# ----------------------------------------------------------------------------- deformações
def _ramp(start_ms, segments):
    """Fator contínuo: lista de (duração_ms, fator_final), começando em 1 em ``start_ms``."""
    def factor_at(moment_ms):
        if moment_ms <= start_ms:
            return 1.0
        elapsed = moment_ms - start_ms
        current = 1.0
        for duration_ms, target in segments:
            if elapsed <= duration_ms:
                return current + (target - current) * elapsed / duration_ms
            elapsed -= duration_ms
            current = target
        return current
    return factor_at


def _next_bar_ms(run):
    return (int(run.clock() * 1000) // BAR_MS + 1) * BAR_MS


def crash_on_position(run, coin_symbol):
    start_ms = _next_bar_ms(run)
    factor_at = _ramp(start_ms, [(2 * DAY_MS, 0.70)])
    for market_symbol in run.timeline.symbols:
        run.timeline.scale_prices(market_symbol, start_ms, factor_at)
    run.synthetic_note = f"crash −30% em 2 d começando {start_ms} com {coin_symbol} na carteira"


def pump_and_dump(run):
    start_ms = run.start_ms + 3 * DAY_MS
    factor_at = _ramp(start_ms, [(DAY_MS, 1.25), (DAY_MS, 1.25 * 0.65)])
    for market_symbol in run.timeline.symbols:
        run.timeline.scale_prices(market_symbol, start_ms, factor_at)


def narrow_range(run):
    for market_symbol in run.timeline.symbols:
        run.timeline.compress_range(market_symbol, run.start_ms - 3 * DAY_MS, run.end_ms, 0.12)


def wick_on_position(run, coin_symbol):
    at_ms = _next_bar_ms(run)
    for market_symbol in run.timeline.symbols:
        run.timeline.wick(market_symbol, at_ms, 12.0)


def slow_bleed(run):
    start_ms = run.start_ms
    def factor_at(moment_ms):
        days = max(0.0, (moment_ms - start_ms) / DAY_MS)
        return math.exp(math.log(0.99) * days)
    for market_symbol in run.timeline.symbols:
        run.timeline.scale_prices(market_symbol, start_ms, factor_at)


def gap_on_position(run, coin_symbol):
    start_ms = _next_bar_ms(run) + BAR_MS
    for market_symbol in run.timeline.symbols:
        run.timeline.drop_bars(market_symbol, start_ms, start_ms + 2 * 3_600_000)


def reject_every_other(run, attempt):
    """Corretora recusa a 1ª tentativa de cada ordem (alterna)."""
    run.reject_toggle = not getattr(run, "reject_toggle", False)
    return run.reject_toggle


# ------------------------------------------------------------------------ IA devolvendo lixo
GARBAGE_REPLIES = (
    '{"winning_coin": "BTC", "final_confidence": 95',                                   # JSON quebrado
    '```json\n{"winning_coin": "PEPE", "final_confidence": 99, "decision_summary": "x"}\n```',  # fora do lote
    '{"winning_coin": "ETH", "final_confidence": "noventa e cinco", "decision_summary": "y"}',  # confiança em texto
    '**Recomendação:** comprar SOL agora, confiança 97%.',                              # markdown sem JSON
    '[]',
    '{"winning_coin": null, "final_confidence": 100}',
    '',
)


class GarbageModels:
    def __init__(self):
        self.calls = 0

    def generate_content(self, model=None, contents=None, config=None, **kwargs):
        reply = GARBAGE_REPLIES[self.calls % len(GARBAGE_REPLIES)]
        self.calls += 1
        return types.SimpleNamespace(text=reply)


class GarbageClient:
    def __init__(self):
        self.models = GarbageModels()


def synthetic_scenarios():
    base = dict(start=SYNTHETIC_BASE_START, kind="sintetico")
    return {
        "s01_crash30_posicao": Scenario(name="s01_crash30_posicao", days=10, on_first_position=crash_on_position,
                                        description="crash −30% em 2 d logo depois da 1ª entrada (todas as moedas)",
                                        **base),
        "s02_pump_dump": Scenario(name="s02_pump_dump", days=10, deform=pump_and_dump,
                                  description="+25% em 1 d e −35% em 1 d a partir do dia 3 (todas as moedas)", **base),
        "s03_lateral_estreita": Scenario(name="s03_lateral_estreita", days=25, deform=narrow_range,
                                         description="25 d com o desvio do preço comprimido a 12% (lateral estreita)",
                                         **base),
        "s04_pavio_12": Scenario(name="s04_pavio_12", days=8, on_first_position=wick_on_position,
                                 description="pavio de −12% numa vela de 15m logo após a 1ª entrada, e volta", **base),
        "s05_sangria": Scenario(name="s05_sangria", days=25, deform=slow_bleed,
                                description="sangria lenta −1%/dia em todas as moedas por 25 d", **base),
        "s06_buraco_ticker": Scenario(name="s06_buraco_ticker", days=8, on_first_position=gap_on_position,
                                      fault_error_rate=0.05,
                                      description="buraco de 2 h nas velas após a 1ª entrada + 5% das chamadas "
                                                  "públicas lançando ConnectionError", **base),
        "s07_ordem_recusada": Scenario(name="s07_ordem_recusada", days=8, reject_orders=reject_every_other,
                                       description="corretora recusa uma em cada duas ordens", **base),
        "s08_reinicio": Scenario(name="s08_reinicio", days=10, restart_after_hours=1.0, max_restarts=3,
                                 description="processo reiniciado 1 h depois de cada entrada (até 3x), Strategy "
                                             "recriada do profit_gain_state.json", **base),
        "s09_ia_lixo_det": Scenario(name="s09_ia_lixo_det", days=8, ia="lixo_deterministico",
                                    description="IA (ag-llm, modo determinístico) com cliente devolvendo lixo", **base),
        "s10_ia_lixo_compat": Scenario(name="s10_ia_lixo_compat", days=8, ia="lixo_compat",
                                       description="IA (ag-llm, modo compat) com cliente devolvendo lixo", **base),
    }


def all_scenarios():
    scenarios = {}
    for name in HISTORICAL_STARTS:
        for extras, ia in ((True, "stub"), (False, "stub"), (True, "deterministica")):
            scenario = historical(name, extras=extras, ia=ia)
            scenarios[scenario.name] = scenario
    scenarios.update(synthetic_scenarios())
    scenarios.update(frozen_scenarios())
    return scenarios


def with_days(scenario, days):
    return dataclasses.replace(scenario, days=float(days))


# ------------------------------------------------- T-139: configs congeladas do ag-estrategista
FROZEN_PATH = "simulation/reports/objetivo-25d-congeladas.json"
FROZEN_CONFIGS = {"A": "trail 8/2.5 D1", "B": "trail 20/6 D1"}
FROZEN_WINDOWS = ("h07_2026-05", "h08_2026-08", "h09_2026-10", "h03_2025-02", "h05_2025-10",
                  "h01_2024-08", "h02_2024-11", "h04_2025-04", "h06_2026-02")


def frozen_candidate(label):
    import json
    import os
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    with open(os.path.join(root, FROZEN_PATH), encoding="utf-8") as handle:
        frozen = json.load(handle)
    return frozen["candidatas"][FROZEN_CONFIGS[label]]


def frozen_scenarios():
    scenarios = {}
    for label in FROZEN_CONFIGS:
        candidate = frozen_candidate(label)
        for window in FROZEN_WINDOWS:
            name = f"t139{label}_{window}"
            scenarios[name] = Scenario(
                name=name, start=HISTORICAL_STARTS[window], days=25.0, kind="t139",
                params_cfg=dict(candidate["user_cfg_profit_gain"]), goal_lock=13.0,
                coins=tuple(candidate.get("supported_coin_list") or ()) or Scenario.__dataclass_fields__["coins"].default,
                description=f"T-139 config {label} ({FROZEN_CONFIGS[label]}), trava de meta 13 USDT externa")
    return scenarios
