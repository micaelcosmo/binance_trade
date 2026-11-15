"""Stub determinístico do Comitê de IA para o modo papel (T-062).

Substitui ``models.ai_agent.MarketAnalyzer`` (Gemini) SEM nenhuma rede.

Critério (documentado e simples):
- Entrada (``analyze_batch``): aprova a candidata mais "esticada" para baixo —
  menor ``ema21_1h_distance_pct`` (mais abaixo da EMA21 de 1h); empate →
  menor ``change_24h_pct``; empate → ordem alfabética. Confiança fixa 92
  (≥ ``ai_min_confidence_entry`` padrão 90). Lote vazio → NENHUMA.
- Tribunal de swap (``analyze_swap``): sempre HOLD (confiança 0).

A saída passa por ``ai_validation.normalize_verdict`` — mesmo contrato que o
motor recebe do Gemini.
"""
from binance_trade_bot.ai_validation import normalize_verdict

STUB_ENTRY_CONFIDENCE = 92


def _pct(value):
    try:
        return float(str(value).replace("%", "").replace("+", "").strip())
    except (TypeError, ValueError):
        return 0.0


def pick_most_stretched(batch_data):
    """Moeda escolhida pelo stub (ou None para lote vazio)."""
    if not batch_data:
        return None
    ranked = sorted(
        batch_data,
        key=lambda a: (_pct(a.get("ema21_1h_distance_pct", 0)), _pct(a.get("change_24h_pct", 0)), str(a.get("coin", ""))),
    )
    return ranked[0]


class PaperStubAnalyzer:
    """Mesma interface do MarketAnalyzer; nunca chama a rede."""

    is_stub = True

    def __init__(self, logger=None):
        self.logger = logger
        self.client = None          # não há cliente Gemini em papel
        self.batch_calls = 0
        self.swap_calls = 0
        if logger is not None:
            logger.info("🤖 [PAPEL] IA em modo STUB determinístico (sem Gemini, sem rede).")

    def _audit(self, message):
        if self.logger is not None:
            self.logger.warning(f"[PAPEL][IA stub] {message}")

    def analyze_batch(self, batch_data):
        self.batch_calls += 1
        coins = [a.get("coin") for a in (batch_data or [])]
        chosen = pick_most_stretched(batch_data)
        if chosen is None:
            raw = {"winning_coin": "NENHUMA", "final_confidence": 0,
                   "decision_summary": "[STUB] Lote vazio — nenhuma candidata."}
        else:
            raw = {
                "winning_coin": chosen.get("coin"),
                "final_confidence": STUB_ENTRY_CONFIDENCE,
                "decision_summary": (
                    f"[STUB] Aprovada a candidata mais esticada: {chosen.get('coin')} "
                    f"(EMA21 1h {chosen.get('ema21_1h_distance_pct')}, 24h {chosen.get('change_24h_pct')}). "
                    f"Lote: {', '.join(str(c) for c in coins)}."
                ),
            }
        return normalize_verdict(raw, coins, mode="batch", audit=self._audit)

    def analyze_swap(self, batch_data, current_coin=None, drop_pct=0.0, locked_hours=0.0):
        self.swap_calls += 1
        coins = [a.get("coin") for a in (batch_data or [])]
        raw = {"winning_coin": "HOLD", "final_confidence": 0,
               "decision_summary": f"[STUB] Tribunal sempre mantém a posição ({current_coin}) no modo papel."}
        return normalize_verdict(raw, coins, mode="swap", audit=self._audit)
