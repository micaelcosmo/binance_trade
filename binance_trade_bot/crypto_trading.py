#!python3
import time
import asyncio
import sys

# Força o Windows a usar o SelectorEventLoop e UTF-8.
if sys.platform == 'win32':
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    # reconfigure() em vez de detach(): mesmo efeito (stdout/stderr em UTF-8),
    # mas sem destacar o buffer subjacente — o que quebrava streams substituídos
    # (captura do pytest, pipes de subprocess). Ignorado com segurança quando o
    # stream não suporta reconfigure (ex.: objeto de captura de teste).
    for _stream in (sys.stdout, sys.stderr):
        try:
            _stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass

from .config import Config
from .database import Database
from .logger import Logger
from .scheduler import SafeScheduler
from .strategies import get_strategy

def main():
    config = Config()
    paper_mode = bool(getattr(config, "PAPER_MODE", False))

    # Papel: log separado e sem notificacoes (apprise) para nao poluir o canal real.
    logger = Logger("paper_trading", enable_notifications=False) if paper_mode else Logger()
    logger.info("=============================================")
    logger.info("☕ Aguarde... Inicializando os componentes do Bot")
    logger.info("=============================================")

    paper_ia_mode = None
    if paper_mode:
        from .paper import runtime as paper_runtime

        try:
            paper_ia_mode = paper_runtime.prepare(config, logger)
        except paper_runtime.PaperSetupError as setup_error:
            logger.error(f"🛑 [PAPEL] {setup_error}")
            return

    # =====================================================================
    # 🛑 CIRURGIA V3 (CONDICIONAL) 🛑
    # Mata o WebSocket enganando o próprio motor do bot, mas SÓ para a 
    # profit_gain. Se voltar para a default, o WebSocket volta à vida.
    # =====================================================================
    if config.STRATEGY.lower() == 'profit_gain':
        from . import binance_api_manager
        class FakeStreamManager:
            def __init__(self, *args, **kwargs): pass
            def close(self): pass
        # Injeta a classe falsa diretamente no import do motor principal!
        binance_api_manager.BinanceStreamManager = FakeStreamManager

    # Importa o manager APÓS o patch ter sido aplicado (se for o caso)
    from .binance_api_manager import BinanceAPIManager
    
    logger.info("🔗 Estabelecendo conexão segura com a Binance API...")
    
    db = Database(logger, config, uri="sqlite:///data/paper/crypto_trading.db") if paper_mode else Database(logger, config)
    
    manager = BinanceAPIManager(config, db, logger, config.TESTNET)
    
    try:
        _ = manager.get_account()
    except Exception as e:
        logger.error("🛑 Erro crítico de conexão API. Verifique suas chaves.")
        logger.error(e)
        return
        
    strategy = get_strategy(config.STRATEGY)
    if strategy is None:
        logger.error("Invalid strategy name")
        return
        
    logger.info(f"✅ Estratégia selecionada: {config.STRATEGY}")
    trader = strategy(manager, db, logger, config)
    journal = None
    if paper_mode:
        try:
            journal = paper_runtime.attach_journal(trader, manager, config, paper_ia_mode)
        except paper_runtime.PaperSetupError as setup_error:
            logger.error(f"🛑 [PAPEL] {setup_error}")
            return
    
    logger.info("Database checked. Bot structure ready.")

    db.create_database()
    db.set_coins(config.SUPPORTED_COIN_LIST)
    if not paper_mode:  # papel nao consome arquivos de migracao do modo real
        db.migrate_old_state()

    trader.initialize()
    if journal is not None:
        journal.start(trader)

    logger.info(f"⏳ Bot pronto. A primeira análise ocorrerá em {config.SCOUT_SLEEP_TIME} segundos.")

    schedule = SafeScheduler(logger)
    schedule.every(config.SCOUT_SLEEP_TIME).seconds.do(trader.scout).tag("scouting")
    schedule.every(1).minutes.do(trader.update_values).tag("updating value history")
    schedule.every(1).minutes.do(db.prune_scout_history).tag("pruning scout history")
    schedule.every(1).hours.do(db.prune_value_history).tag("pruning value history")
    
    try:
        while True:
            schedule.run_pending()
            time.sleep(1)
    finally:
        if journal is not None:
            try:
                journal.stop(trader)
            except Exception:
                pass
        try:
            manager.stream_manager.close()
        except:
            pass