"""Ligação do modo papel ao motor (chamado por ``crypto_trading.main``)."""
import os

from binance_trade_bot.paper import PAPER_DIR

SUPPORTED_AI_MODES = ("stub",)


class PaperSetupError(RuntimeError):
    pass


def prepare(config, logger):
    """Valida a config e aplica as substituições ANTES de montar manager/estratégia.

    - só a estratégia profit_gain (as demais dependem do user-data stream);
    - ``PAPER_AI`` precisa ser ``stub`` (Gemini real fica para o shadow-mode);
    - troca o ``MarketAnalyzer`` da profit_gain pelo stub (sem rede, sem ler chave).
    """
    if str(config.STRATEGY).lower() != "profit_gain":
        raise PaperSetupError(f"modo papel só suporta a estratégia profit_gain (configurada: {config.STRATEGY})")
    ia_mode = str(getattr(config, "PAPER_AI", "stub")).lower()
    if ia_mode not in SUPPORTED_AI_MODES:
        raise PaperSetupError(f"PAPER_AI={ia_mode} não suportado em papel (use 'stub'); nada de Gemini real aqui")

    os.makedirs(getattr(config, "STATE_DIR", "") or PAPER_DIR, exist_ok=True)

    from binance_trade_bot.paper.ai_stub import PaperStubAnalyzer

    # Injecao explicita (a estrategia e carregada por get_strategy() como um
    # modulo novo via importlib, entao patch de modulo nao a alcanca).
    config.AI_ANALYZER_FACTORY = PaperStubAnalyzer
    logger.info("📝 [PAPEL] Modo papel ATIVO: dados públicos da Binance, ordens/saldo simulados, IA stub. "
                f"Diário em {getattr(config, 'STATE_DIR', '') or PAPER_DIR}/")
    return ia_mode


def attach_journal(trader, manager, config, ia_mode):
    """Liga o diario e confere (fail-closed) que nada real foi montado."""
    from binance_trade_bot.paper.client import PaperClient
    from binance_trade_bot.paper.journal import PaperJournal

    if not getattr(getattr(trader, "ai_agent", None), "is_stub", False):
        raise PaperSetupError("a estratégia não recebeu a IA stub — abortando para não chamar o Gemini")
    if not isinstance(manager.binance_client, PaperClient) or not isinstance(trader.binance_client, PaperClient):
        raise PaperSetupError("o motor não está usando o PaperClient — abortando")

    journal = PaperJournal(manager.binance_client, base_dir=getattr(config, "STATE_DIR", "") or PAPER_DIR,
                           ia_mode=ia_mode)
    trader.journal = journal
    return journal
