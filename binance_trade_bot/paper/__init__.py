"""Modo papel (paper trading) — UNIT-013.

Roda o motor real (profit_gain) com:
- preços/klines de endpoints PÚBLICOS da Binance (cliente sem chaves);
- saldo e ordens numa exchange simulada (``simulation.mock_exchange``);
- um stub determinístico no lugar do Gemini (``PAPER_AI=stub``);
- diário em ``data/paper/`` para o painel acompanhar.

Ativação: ``PAPER=1`` (env) ou ``paper_mode = true`` na seção ``[profit_gain]``.
A env tem prioridade (``PAPER=0`` desliga mesmo com o cfg ligado).
"""
import os

PAPER_DIR = os.path.join("data", "paper")
# Patrimônio inicial padrão dos testes em papel (D-405, 2026-11-15: era 11).
# Só vale ao CRIAR a carteira (data/paper/carteira.json existente é recarregada).
DEFAULT_PAPER_SALDO_USDT = 15.0
TRUTHY = {"1", "true", "yes", "sim", "on"}
FALSY = {"0", "false", "no", "nao", "não", "off"}


def resolve_paper_flag(env_value, cfg_value):
    """Decide se o modo papel está ligado. Env (se definida) > cfg > desligado."""
    env = (env_value or "").strip().lower()
    if env in TRUTHY:
        return True
    if env in FALSY:
        return False
    return (cfg_value or "").strip().lower() in TRUTHY


def paper_path(name, base_dir=PAPER_DIR):
    return os.path.join(base_dir, name)
