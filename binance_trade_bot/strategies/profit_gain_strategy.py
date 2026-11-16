import json
import math
import os
import subprocess
import time
from datetime import datetime, timedelta

import pandas
import pandas_ta
from binance.enums import *

from binance_trade_bot.atomic_io import atomic_write_json
from binance_trade_bot.models.ai_agent import MarketAnalyzer
from binance_trade_bot.strategies.fall_veto import FallDetector
from binance_trade_bot.strategies.profit_gain_params import ProfitGainParams, parse_coin_list, resolve_params


class Strategy:
    """
    Motor quantitativo principal. Realiza o mapeamento de mercado, calculo de indicadores tecnicos,
    gerenciamento de estado das operacoes e integracao com a IA para tomada de decisao.
    """

    def __init__(self, binance_manager, database_connection, system_logger, system_configuration):
        self.binance_manager = binance_manager
        self.database_connection = database_connection
        self.system_logger = system_logger
        self.system_configuration = system_configuration
        self.binance_client = binance_manager.binance_client
        # UNIT-013: diretorio dos arquivos de estado/flags ("" = cwd, padrao
        # inalterado; modo papel = data/paper) e diario opcional (None fora do papel).
        self.state_dir = getattr(system_configuration, "STATE_DIR", "") or ""
        self.journal = None
        
        bridge_attribute = getattr(self.system_configuration, 'BRIDGE', 'USDT')
        self.base_coin = getattr(bridge_attribute, 'symbol', bridge_attribute)
        
        # UNIT-013: o modo papel injeta o stub via config (AI_ANALYZER_FACTORY);
        # sem ele, o Comite de IA real (Gemini) como sempre.
        analyzer_factory = getattr(self.system_configuration, "AI_ANALYZER_FACTORY", None) or MarketAnalyzer
        self.ai_agent = analyzer_factory(self.system_logger)
        self.last_ai_verdict = "Aguardando lote de dados..."
        self.ai_cooldown_until = 0.0
        # T-041: todos os limiares de decisao/risco vem de ProfitGainParams
        # (defaults = valores historicos; override via [profit_gain] no user.cfg).
        try:
            self.params = resolve_params(self.system_configuration, warn=self.system_logger.warning)
        except Exception as config_error:
            self.system_logger.error(f"Erro na conversao do user.cfg: {config_error}. Assumindo padroes estritos.")
            self.params = ProfitGainParams()

        self.motor_cooldown_minutes = self.params.motor_cooldown_minutes_default
        self.bollinger_std = self.params.bollinger_std_default

        self.daily_profit_target_pct = float(self.params.daily_profit_target_pct)
        self.max_daily_trades = int(self.params.max_daily_trades)
        self.base_stop_loss_pct = float(self.params.base_stop_loss_pct)
        self.disaster_stop_pct = float(self.params.disaster_stop_pct)
        self.trailing_activation_pct = float(self.params.trailing_activation_pct)
        self.trailing_drop_pct = float(self.params.trailing_drop_pct)
        self.golden_rule_cooldown_seconds = self.params.golden_rule_cooldown_seconds

        # T-040: cache do gate de regime SMA200 diário (simbolo -> dict) e
        # controle de log 1x/dia por (simbolo, motivo).
        self._daily_regime_cache = {}
        self._regime_log_days = {}

        self.active_dynamic_stop_loss = 0.0
        self.active_monitor_drop_pct = 0.0 
        
        self.current_date = datetime.now().strftime("%Y-%m-%d")
        self.daily_profit_pct = 0.0
        self.daily_trades = 0
        self.daily_history = []
        self.full_ai_report = "Aguardando primeira analise detalhada da IA..."
        
        self.operation_start_time = 0.0
        self.last_switch_time = 0.0
        self.active_altcoin_quantity = 0.0  
        self.active_buy_price = 0.0
        self.peak_profit_pct = 0.0   
        self.trades_won = 0           
        self.trades_lost = 0          
        # D-401: moeda/quantidade da operacao do bot, persistidas no estado. A
        # recuperacao so assume a moeda registrada; sem registro (estado ausente
        # ou antigo) cai no fallback "compra recente via get_my_trades".
        self.registered_operation_coin = None
        self.registered_operation_quantity = 0.0
        self.operation_registry_known = False
        self.legacy_state_buy_price = 0.0     # active_buy_price do estado antigo (confirma o fallback)
        self._legacy_recovery_rejected_coins = set()
        self._recovery_ignored_logged_coins = set()
        # D-403: scouts seguidos sem mineracao durante o cooldown da IA.
        self.cooldown_scouts_without_mining = 0
        # D-210: entrada limit pendente (so modo papel; sempre None no real).
        self.pending_limit_entry = None
        # D-021: detector de queda D1 (so modo papel; sempre None no real).
        self.fall_detector = None
        self._restored_fall_veto_state = None
        self._fall_veto_counted_hours = set()
        self._load_state() 
        self._warn_limit_entry_outside_paper()
        if self._fall_veto_active():
            # universo da amplitude = fall_veto_breadth_coins (11 moedas da sim), nao a SUPPORTED_COIN_LIST
            self.fall_detector = FallDetector(self.binance_client, parse_coin_list(self.params.fall_veto_breadth_coins),
                                              self.base_coin, self.params, self.system_logger,
                                              restored_state=self._restored_fall_veto_state)
        
        self.active_current_price = 0.0
        self.active_target_price = 0.0
        self.chart_data_cache = []
        self.last_dossier = []
        self.operation_time_string = "0h 0m"
        
        self.in_operation = False
        self.current_operation_coin = None
        self.hot_cache = []
        self.cold_cache = []
        
        self.system_status_ui = ""
        self.last_heartbeat_ts = 0.0
        self.current_coin_change_pct = 0.0

    def _get_current_version(self):
        try:
            version = subprocess.check_output(
                ["git", "describe", "--tags", "--abbrev=0"], 
                stderr=subprocess.STDOUT, 
                text=True
            ).strip()
            return version
        except Exception:
            return "v3.6.5"

    def _state_path(self, file_name):
        return os.path.join(self.state_dir, file_name) if self.state_dir else file_name

    def _journal_event(self, method_name, *args, **kwargs):
        """Gancho do diario do modo papel; nunca interfere na decisao."""
        if self.journal is None:
            return
        try:
            getattr(self.journal, method_name)(*args, **kwargs)
        except Exception as journal_error:
            self.system_logger.warning(f"[PAPEL] Falha no diário ({method_name}): {journal_error}")

    def _load_state(self):
        if os.path.exists(self._state_path("profit_gain_state.json")):
            try:
                with open(self._state_path("profit_gain_state.json"), "r") as file_handler:
                    state_data = json.load(file_handler)
                    self.operation_start_time = state_data.get("operation_start_time", 0.0)
                    self.last_switch_time = state_data.get("last_switch_time", 0.0)
                    self.active_altcoin_quantity = state_data.get("active_altcoin_quantity", 0.0)
                    self.trades_won = state_data.get("trades_won", 0)
                    self.trades_lost = state_data.get("trades_lost", 0)
                    self.active_buy_price = state_data.get("active_buy_price", 0.0)
                    self.peak_profit_pct = state_data.get("peak_profit_pct", 0.0)
                    self.active_dynamic_stop_loss = state_data.get("active_dynamic_stop_loss", 0.0)
                    self.motor_cooldown_minutes = state_data.get("motor_cooldown_minutes", self.params.motor_cooldown_minutes_default)
                    self.bollinger_std = state_data.get("bollinger_std", self.params.bollinger_std_default)
                    # D-401: chave presente = estado novo (registro confiavel, mesmo que vazio).
                    if "operation_coin" in state_data:
                        self.operation_registry_known = True
                        self.registered_operation_coin = state_data.get("operation_coin") or None
                        self.registered_operation_quantity = float(state_data.get("operation_quantity", 0.0) or 0.0)
                    else:
                        self.legacy_state_buy_price = float(state_data.get("active_buy_price", 0.0) or 0.0)
                    # D-210: ordem limit pendente so e recarregada no modo papel (fail-closed no real).
                    if self._is_paper_mode():
                        self.pending_limit_entry = state_data.get("pending_limit_entry") or None
                        # D-021: ultimo estado conhecido do detector (vale ate a 1a conta nova)
                        self._restored_fall_veto_state = state_data.get("fall_veto_state")
                    
                    saved_date = state_data.get("current_date", "")
                    if saved_date == datetime.now().strftime("%Y-%m-%d"):
                        self.current_date = saved_date
                        self.daily_profit_pct = state_data.get("daily_profit_pct", 0.0)
                        self.daily_trades = state_data.get("daily_trades", 0)
                        self.daily_history = state_data.get("daily_history", [])
                        self.full_ai_report = state_data.get("full_ai_report", "Aguardando primeira analise detalhada da IA...")
                        self.max_daily_trades = state_data.get("max_daily_trades", self.max_daily_trades)
            except Exception:
                pass

    def _save_state(self):
        try:
            state_payload = {
                "operation_start_time": self.operation_start_time,
                "last_switch_time": self.last_switch_time,
                "active_altcoin_quantity": self.active_altcoin_quantity,
                "trades_won": self.trades_won,
                "trades_lost": self.trades_lost,
                "active_buy_price": self.active_buy_price,
                "peak_profit_pct": self.peak_profit_pct,
                "active_dynamic_stop_loss": self.active_dynamic_stop_loss,
                "current_date": self.current_date,
                "daily_profit_pct": self.daily_profit_pct,
                "daily_trades": self.daily_trades,
                "daily_history": self.daily_history,
                "full_ai_report": self.full_ai_report,
                "max_daily_trades": self.max_daily_trades,
                "motor_cooldown_minutes": self.motor_cooldown_minutes,
                "bollinger_std": self.bollinger_std
            }
            # D-401: o registro so e gravado depois de conhecido (estado novo ou
            # operacao aberta/fechada pelo bot); estado antigo continua sem a chave
            # ate la, para o fallback por get_my_trades valer apos um reinicio.
            if self.operation_registry_known:
                state_payload["operation_coin"] = self.registered_operation_coin
                state_payload["operation_quantity"] = self.registered_operation_quantity
            if self.pending_limit_entry:
                state_payload["pending_limit_entry"] = self.pending_limit_entry
            if self.fall_detector is not None:
                state_payload["fall_veto_state"] = self.fall_detector.export_state()
            atomic_write_json(self._state_path("profit_gain_state.json"), state_payload)
        except Exception as write_error:
            self.system_logger.error(f"Erro ao salvar estado local: {write_error}")

    def _register_operation(self, coin_symbol, coin_quantity):
        """D-401: registra a moeda/quantidade que o bot opera (persistida no proximo _save_state)."""
        self.registered_operation_coin = coin_symbol
        self.registered_operation_quantity = float(coin_quantity or 0.0)
        self.operation_registry_known = True

    def _clear_operation_registry(self):
        """D-401: operacao encerrada; nenhum saldo da carteira pertence mais ao bot."""
        self.registered_operation_coin = None
        self.registered_operation_quantity = 0.0
        self.operation_registry_known = True

    def _is_paper_mode(self):
        """Modo papel exige as DUAS marcas: Config.PAPER_MODE e o PaperClient.
        Qualquer duvida = modo real (fail-closed)."""
        return (getattr(self.system_configuration, "PAPER_MODE", False) is True
                and getattr(self.binance_client, "paper", False) is True)

    def _limit_entry_active(self):
        """D-210: entrada limit so no modo papel. No real, sempre False."""
        return bool(self.params.limit_entry_enabled) and self._is_paper_mode()

    def _warn_limit_entry_outside_paper(self):
        """Aviso unico se alguem ligou explicitamente a entrada limit ou o veto de queda fora do papel."""
        explicit_keys = getattr(self.system_configuration, "PROFIT_GAIN_EXPLICIT_KEYS", None) or ()
        if (not self._is_paper_mode() and self.params.limit_entry_enabled
                and "limit_entry_enabled" in explicit_keys):
            self.system_logger.warning(
                "⚠️ [ENTRADA LIMIT] limit_entry_enabled=true é só para o modo papel (D-210). "
                "No modo real o parâmetro é ignorado: a entrada continua a mercado.")
        if (not self._is_paper_mode() and self.params.fall_veto_enabled
                and "fall_veto_enabled" in explicit_keys):
            self.system_logger.warning(
                "⚠️ [MODO QUEDA] fall_veto_enabled=true é só para o modo papel (D-021). "
                "No modo real o parâmetro é ignorado: sem veto de queda nem saída antecipada.")

    def _fall_veto_active(self):
        """D-021: veto de queda D1 so no modo papel. No real, sempre False."""
        return bool(self.params.fall_veto_enabled) and self._is_paper_mode()

    def _fall_veto_on(self):
        """Detector ligado agora (sempre False no real: o detector nem existe)."""
        return self.fall_detector is not None and self._fall_veto_active() and self.fall_detector.is_on()

    def _fall_veto_fraction_text(self):
        fraction = (self.fall_detector.state.get("fracao") if self.fall_detector is not None else None)
        return f"{float(fraction) * 100:.0f}%" if fraction is not None else "n/d"

    def _check_daily_reset(self):
        today_date = datetime.now().strftime("%Y-%m-%d")
        if self.current_date != today_date:
            self.current_date = today_date
            self.daily_profit_pct = 0.0
            self.daily_trades = 0
            self.daily_history = []
            self.full_ai_report = "Aguardando primeira analise do novo dia..."
            self.max_daily_trades = int(self.params.max_daily_trades)
                
            if not self.in_operation:
                self.system_logger.info("🌅 NOVO DIA: Metas, Historico e Limites foram zerados.")
            self._save_state()

    def _check_ui_flags(self):
        if os.path.exists(self._state_path("cooldown.flag")):
            try:
                with open(self._state_path("cooldown.flag"), "r") as f:
                    new_cd = int(f.read().strip())
                self.motor_cooldown_minutes = new_cd
                self.system_logger.info(f"⏱️ [UI OVERRIDE] Intervalo de scan do motor alterado para {new_cd} minutos.")
                self._save_state()
                os.remove(self._state_path("cooldown.flag"))
            except Exception:
                pass

        if os.path.exists(self._state_path("bb_std.flag")):
            try:
                with open(self._state_path("bb_std.flag"), "r") as f:
                    new_std = float(f.read().strip())
                self.bollinger_std = new_std
                self.system_logger.info(f"📏 [UI OVERRIDE] Desvio Padrão de Bollinger ajustado para {new_std}.")
                self._save_state()
                os.remove(self._state_path("bb_std.flag"))
            except Exception:
                pass

        if os.path.exists(self._state_path("reset_trades.flag")):
            self.trades_won = 0
            self.trades_lost = 0
            self.daily_profit_pct = 0.0
            self.daily_trades = 0
            self.daily_history = []
            self.full_ai_report = "Placar zerado. Aguardando nova analise..."
            self.max_daily_trades = int(self.params.max_daily_trades)
                
            self._save_state()
            try:
                os.remove(self._state_path("reset_trades.flag"))
                self.system_logger.info("♻️ Placar sincronizado com zero no motor!")
            except Exception:
                pass
                
        if os.path.exists(self._state_path("add_trade.flag")):
            self.max_daily_trades += 1
            self.ai_cooldown_until = time.time() + self.params.ui_override_cooldown_seconds
            self.system_logger.warning(f"🟢 [UI OVERRIDE] Limite de trades aumentado para {self.max_daily_trades}! Proxima analise forcada para daqui a 60s.")
            self._save_state()
            try:
                os.remove(self._state_path("add_trade.flag"))
            except Exception:
                pass
                
        if os.path.exists(self._state_path("force_sell.flag")):
            try:
                os.remove(self._state_path("force_sell.flag"))
                self._execute_forced_sell()
            except Exception as flag_error:
                self.system_logger.error(f"Erro ao acionar flag de venda: {flag_error}")

    def _execute_forced_sell(self):
        if not self.in_operation or not self.current_operation_coin:
            self.system_logger.warning("⚠️ Botao de Venda pressionado, mas o bot nao possui operacao ativa para fechar.")
            return

        market_symbol = f"{self.current_operation_coin}{self.base_coin}"
        self.system_logger.warning(f"🚨 INTERVENCAO MANUAL: Venda forcada acionada para {market_symbol}!")

        try:
            ticker_info = self.binance_client.get_symbol_ticker(symbol=market_symbol)
            current_close_price = float(ticker_info['price'])
            
            drop_percentage = ((current_close_price - self.active_buy_price) / self.active_buy_price) * 100
            
            self._unlock_balance(market_symbol)
            free_balance = self._get_balance(self.current_operation_coin, free_only=True)
            ignore_tick, step_size_val = self.get_precision_filters(market_symbol)
            
            forced_sell_response = self.binance_client.create_order(
                symbol=market_symbol,
                side=SIDE_SELL,
                type=ORDER_TYPE_MARKET,
                quantity=self.format_decimal(free_balance, step_size_val)
            )
            self._journal_event("on_sell", self.current_operation_coin, current_close_price, "FORCADA",
                                drop_percentage, forced_sell_response)
            
            if drop_percentage > 0:
                self.trades_won += 1
                log_reason = f"VENDA_MANUAL (GAIN: {drop_percentage:+.2f}%)"
            else:
                self.trades_lost += 1
                log_reason = f"VENDA_MANUAL (LOSS: {drop_percentage:+.2f}%)"
                
            self.daily_profit_pct += drop_percentage
            self.daily_trades += 1
            
            self.daily_history.append({
                "time": datetime.now().strftime("%H:%M:%S"),
                "coin": self.current_operation_coin,
                "result": f"{drop_percentage:+.2f}%",
                "reason": log_reason
            })
            
            self.system_logger.info(f"✅ Venda Forcada concluida com sucesso! P/L da operacao: {drop_percentage:+.2f}%")
            self.system_logger.info(f"⏱️ Motor em cooldown de {self.params.ui_override_cooldown_seconds:.0f} segundos antes de retomar as analises.")
            
            self.in_operation = False
            self.current_operation_coin = None
            self.active_monitor_drop_pct = 0.0
            self.active_buy_price = 0.0
            self.active_current_price = 0.0
            self.active_target_price = 0.0
            self.active_altcoin_quantity = 0.0
            self.peak_profit_pct = 0.0
            self.chart_data_cache = []
            self.active_dynamic_stop_loss = 0.0
            self.current_coin_change_pct = 0.0
            self._clear_operation_registry()
            
            self.ai_cooldown_until = time.time() + self.params.ui_override_cooldown_seconds
            self._save_state()
            self._write_json_ui()

        except Exception as sell_error:
            self.system_logger.error(f"❌ ERRO CRITICO na Venda Manual: {sell_error}")

    def initialize(self):
        current_version = self._get_current_version()
        self.system_logger.info(f"🚀 Inicializando Profit Gain {current_version.upper()}")
        self._write_json_ui()

    def scout(self):
        self._check_ui_flags()
        self._check_daily_reset()
        
        self.system_status_ui = ""
        self._journal_event("begin_cycle")
        try:
            self.scan_market()
            self._write_json_ui()
        except Exception as scan_error:
            self._journal_event("on_error", f"Exceção no ciclo de scan: {scan_error}")
            raise
        finally:
            self._journal_event("end_cycle", self)

    def update_values(self):
        self._check_ui_flags()
        self._check_daily_reset()
        
        self.last_heartbeat_ts = time.time() 
        self._write_json_ui()

    def _unlock_balance(self, target_symbol):
        try:
            open_orders_list = self.binance_client.get_open_orders(symbol=target_symbol)
            for order_info in open_orders_list:
                self.system_logger.info(f"🚜 Trator: Cancelando ordem ({order_info['orderId']})...")
                self.binance_client.cancel_order(symbol=target_symbol, orderId=order_info['orderId'])
                time.sleep(0.5) 
        except Exception as unlock_error:
            self.system_logger.error(f"Erro ao limpar ordens travadas: {unlock_error}")

    def _get_balance(self, asset_symbol, free_only=False):
        try:
            balance_data = self.binance_client.get_asset_balance(asset=asset_symbol)
            if free_only:
                return float(balance_data['free'])
            return float(balance_data['free']) + float(balance_data['locked'])
        except Exception as fetch_error:
            self.system_logger.error(f"⚠️ Timeout de rede ao buscar saldo de {asset_symbol}: {fetch_error}")
            return -1.0

    def _retrieve_real_buy_data(self, market_symbol):
        try:
            recent_trades = self.binance_client.get_my_trades(symbol=market_symbol, limit=5)
            if recent_trades:
                last_trade = recent_trades[-1]
                if last_trade['isBuyer']:
                    real_price = float(last_trade['price'])
                    real_timestamp = int(last_trade['time']) / 1000.0
                    return real_price, real_timestamp
        except Exception as history_error:
            self.system_logger.error(f"Erro ao buscar historico: {history_error}")
        return 0.0, 0.0

    # D-401 fallback B: o ultimo trade do par e uma COMPRA e (a) foi feita ha no
    # maximo 72 h ou (b) tem o mesmo preco (±0,5%) do active_buy_price que o estado
    # antigo guardou (a versao antiga zera esse campo ao fechar a operacao, entao
    # preco igual = compra do proprio bot). So vale sem registro no estado.
    LEGACY_RECOVERY_MAX_BUY_AGE_SECONDS = 72 * 3600
    LEGACY_RECOVERY_PRICE_TOLERANCE = 0.005

    def _wallet_positions(self, balances_dict, first_coin=None):
        """Moedas da carteira com valor >= min_position_value, como (moeda, qtd, valor).

        Ordem do scan antigo (BTC primeiro, depois a lista suportada); ``first_coin``
        (a moeda registrada) entra na frente mesmo fora da lista. Falha de preco
        de uma moeda = moeda ignorada neste ciclo.
        """
        coin_scan_order = []
        for check_coin in ([first_coin] if first_coin else []) + ["BTC"] + list(self.system_configuration.SUPPORTED_COIN_LIST):
            if check_coin and check_coin != self.base_coin and check_coin not in coin_scan_order:
                coin_scan_order.append(check_coin)
        wallet_positions = []
        for check_coin in coin_scan_order:
            coin_quantity = balances_dict.get(check_coin, 0.0)
            if coin_quantity <= 0:
                continue
            try:
                ticker_data = self.binance_client.get_symbol_ticker(symbol=f"{check_coin}{self.base_coin}")
                converted_value = coin_quantity * float(ticker_data['price'])
            except Exception:
                continue
            if converted_value >= self.params.min_position_value:
                wallet_positions.append((check_coin, coin_quantity, converted_value))
        return wallet_positions

    def _has_recent_buy(self, coin_symbol):
        """True/False se o historico confirma (ou nao) a compra do bot; None se a consulta falhou.

        Degrada com seguranca: cliente sem ``get_my_trades`` (ou que bloqueia o
        endpoint), resposta vazia ou em formato inesperado = nao confirma.
        """
        try:
            recent_trades = self.binance_client.get_my_trades(symbol=f"{coin_symbol}{self.base_coin}", limit=5)
        except Exception as history_error:
            self.system_logger.warning(f"⚠️ Recuperação de Estado: histórico de {coin_symbol} indisponível ({history_error}).")
            return None
        try:
            if not isinstance(recent_trades, (list, tuple)) or not recent_trades:
                return False
            last_trade = recent_trades[-1]
            if not last_trade.get('isBuyer'):
                return False
            trade_age_seconds = time.time() - int(last_trade['time']) / 1000.0
            if 0 <= trade_age_seconds <= self.LEGACY_RECOVERY_MAX_BUY_AGE_SECONDS:
                return True
            legacy_buy_price = float(self.legacy_state_buy_price or 0.0)
            trade_price = float(last_trade.get('price', 0) or 0)
            return (legacy_buy_price > 0 and trade_price > 0
                    and abs(trade_price - legacy_buy_price) <= legacy_buy_price * self.LEGACY_RECOVERY_PRICE_TOLERANCE)
        except Exception:
            return False

    def _recover_operation_from_wallet(self, balances_dict):
        """Recuperacao de estado com USDT < min_position_value (D-401).

        - Estado com registro (``operation_coin``): so assume a moeda registrada,
          se ainda houver saldo dela; sem saldo, encerra o registro.
        - Estado ausente/antigo (sem a chave): so assume moeda cuja compra e
          confirmada por ``get_my_trades`` (fallback B: compra <= 72 h ou ao preco
          do active_buy_price antigo); nada confirmado = nada assumido.
        Demais saldos ficam intocados e sao logados (uma vez por moeda por processo).
        """
        registered_coin = self.registered_operation_coin if self.operation_registry_known else None
        wallet_positions = self._wallet_positions(balances_dict, first_coin=registered_coin)
        assumed_position = None
        recovery_source = ""

        if self.operation_registry_known:
            if registered_coin:
                assumed_position = next((position for position in wallet_positions if position[0] == registered_coin), None)
                recovery_source = "moeda registrada no estado"
                if assumed_position is None:
                    self.system_logger.info(f"🔄 Recuperação de Estado: {registered_coin} estava registrada, mas sem saldo "
                                            f"relevante na carteira. Operação considerada encerrada.")
                    self._clear_operation_registry()
                    self._save_state()
        else:
            for coin_symbol, coin_quantity, converted_value in wallet_positions:
                if coin_symbol in self._legacy_recovery_rejected_coins:
                    continue
                recent_buy_confirmed = self._has_recent_buy(coin_symbol)
                if recent_buy_confirmed:
                    assumed_position = (coin_symbol, coin_quantity, converted_value)
                    recovery_source = "estado sem registro; compra do bot confirmada no histórico"
                    break
                if recent_buy_confirmed is False:
                    self._legacy_recovery_rejected_coins.add(coin_symbol)

        for coin_symbol, coin_quantity, converted_value in wallet_positions:
            if assumed_position and coin_symbol == assumed_position[0]:
                continue
            if coin_symbol not in self._recovery_ignored_logged_coins:
                self._recovery_ignored_logged_coins.add(coin_symbol)
                self.system_logger.info(f"🔒 Recuperação de Estado: saldo de {coin_symbol} ({coin_quantity:.8g} ≈ "
                                        f"{converted_value:.2f} {self.base_coin}) não é operação do bot. Mantido intocado.")

        if assumed_position is None:
            return False

        coin_symbol, coin_quantity, converted_value = assumed_position
        if self.registered_operation_quantity > 0 and abs(coin_quantity - self.registered_operation_quantity) > self.registered_operation_quantity * 0.01:
            self.system_logger.info(f"🔄 Recuperação de Estado: saldo atual de {coin_symbol} ({coin_quantity:.8g}) difere da "
                                    f"quantidade registrada ({self.registered_operation_quantity:.8g}).")
        self.system_logger.info(f"🔄 Recuperação de Estado: Assumindo controle de {coin_symbol} ({recovery_source}).")
        self.in_operation = True
        self.current_operation_coin = coin_symbol
        self.active_altcoin_quantity = coin_quantity
        if getattr(self, 'operation_start_time', 0.0) == 0.0:
            self.operation_start_time = time.time()
            self.last_switch_time = time.time()
        self._register_operation(coin_symbol, coin_quantity)
        self._save_state()
        return True

    def get_precision_filters(self, target_symbol):
        try:
            symbol_info = self.binance_client.get_symbol_info(target_symbol)
            tick_size_val, step_size_val = 0.00000001, 0.00000001
            for filter_item in symbol_info['filters']:
                if filter_item['filterType'] == 'PRICE_FILTER': tick_size_val = float(filter_item['tickSize'])
                if filter_item['filterType'] == 'LOT_SIZE': step_size_val = float(filter_item['stepSize'])
            return tick_size_val, step_size_val
        except Exception:
            return 0.0001, 0.0001

    def format_decimal(self, raw_value, step_size_val):
        precision_lvl = max(0, int(round(-math.log10(float(step_size_val)))))
        precision_factor = 10 ** precision_lvl
        truncated_val = math.floor(float(raw_value) * precision_factor) / precision_factor
        if precision_lvl == 0: return str(int(truncated_val))
        return f"{truncated_val:.{precision_lvl}f}"

    def get_enriched_data(self, target_symbol):
        """ Extrai metricas quantitativas avancadas (Contexto 12h e Bandas de Bollinger). """
        try:
            klines_4h = self.binance_client.get_klines(symbol=target_symbol, interval='4h', limit=30)
            df_4h = pandas.DataFrame(klines_4h, columns=['timestamp', 'open', 'high', 'low', 'close', 'vol', 'close_time', 'qav', 'trades', 'tbbav', 'tbqav', 'ignore'])
            for col in ['close']: df_4h[col] = pandas.to_numeric(df_4h[col])
            df_4h.ta.rsi(length=14, append=True)
            
            klines_1h = self.binance_client.get_klines(symbol=target_symbol, interval='1h', limit=60)
            df_1h = pandas.DataFrame(klines_1h, columns=['timestamp', 'open', 'high', 'low', 'close', 'vol', 'close_time', 'qav', 'trades', 'tbbav', 'tbqav', 'ignore'])
            for col in ['open', 'high', 'low', 'close', 'vol']: df_1h[col] = pandas.to_numeric(df_1h[col])
            df_1h.ta.ema(length=21, append=True)
            df_1h.ta.ema(length=9, append=True) 
            df_1h.ta.macd(fast=12, slow=26, signal=9, append=True) 
            df_1h.ta.rsi(length=14, append=True)
            df_1h.ta.atr(length=14, append=True) 
            df_1h.ta.bbands(length=20, std=self.bollinger_std, append=True) 
            
            klines_15m = self.binance_client.get_klines(symbol=target_symbol, interval='15m', limit=60)
            df_15m = pandas.DataFrame(klines_15m, columns=['timestamp', 'open', 'high', 'low', 'close', 'vol', 'close_time', 'qav', 'trades', 'tbbav', 'tbqav', 'ignore'])
            for col in ['open', 'high', 'low', 'close', 'vol']: df_15m[col] = pandas.to_numeric(df_15m[col])
            df_15m.ta.macd(fast=12, slow=26, signal=9, append=True)
            df_15m.ta.rsi(length=14, append=True)
            df_15m.ta.bbands(length=20, std=self.bollinger_std, append=True) 
            
            last_row_4h = df_4h.iloc[-1]
            last_row_1h = df_1h.iloc[-1]
            last_row_15m = df_15m.iloc[-1]
            
            current_price = float(last_row_1h['close'])
            
            open_1h = float(last_row_1h['open'])
            close_1h = float(last_row_1h['close'])
            low_1h = float(last_row_1h['low'])
            
            bullish_1h_candle = close_1h > open_1h
            body_1h = abs(close_1h - open_1h)
            bottom_wick_1h = min(open_1h, close_1h) - low_1h
            bottom_rejection_1h = bool(bottom_wick_1h > (body_1h * 1.5))
            
            rsi_4h = float(last_row_4h.get('RSI_14', 50.0))
            rsi_1h = float(last_row_1h.get('RSI_14', 50.0))
            rsi_1h_prev = float(df_1h.iloc[-2].get('RSI_14', 50.0))
            rsi_1h_slope_val = rsi_1h - rsi_1h_prev
            rsi_15m = float(last_row_15m.get('RSI_14', 50.0))
            
            if pandas.isna(rsi_4h): rsi_4h = 50.0
            if pandas.isna(rsi_1h): rsi_1h = 50.0
            if pandas.isna(rsi_15m): rsi_15m = 50.0
            
            macd_hist_1h_current = float(last_row_1h.get('MACDh_12_26_9', 0.0))
            macd_hist_1h_prev = float(df_1h.iloc[-2].get('MACDh_12_26_9', 0.0))
            macd_1h_shifting_up = bool(macd_hist_1h_current > macd_hist_1h_prev)
            macd_histogram_1h_positive = bool(macd_hist_1h_current > 0)

            macd_hist_15m = float(last_row_15m.get('MACDh_12_26_9', 0.0))
            macd_histogram_15m_positive = bool(macd_hist_15m > 0)
            
            ema9_1h = float(last_row_1h.get('EMA_9', 0.0))
            ema21_1h = float(last_row_1h.get('EMA_21', 0.0))
            atr_1h = float(last_row_1h.get('ATRr_14', 0.0))
            
            bullish_15m_micro_candle = bool(last_row_15m['close'] > last_row_15m['open'])
            
            bbl_1h_col = next((c for c in df_1h.columns if c.startswith('BBL_')), 'BBL')
            bbl_15m_col = next((c for c in df_15m.columns if c.startswith('BBL_')), 'BBL')
            
            lowest_1h_val = float('inf')
            bbl_1h_target = 0.0
            touched_lower_band_1h = False
            for _, row in df_1h.tail(2).iterrows():
                l_val = float(row['low'])
                b_val = float(row.get(bbl_1h_col, 0.0))
                if l_val < lowest_1h_val: lowest_1h_val = l_val
                if b_val > 0: bbl_1h_target = b_val
                if l_val <= b_val and b_val > 0:
                    touched_lower_band_1h = True
                    
            lowest_15m_val = float('inf')
            bbl_15m_target = 0.0
            touched_lower_band_15m = False
            for _, row in df_15m.tail(3).iterrows():
                l_val = float(row['low'])
                b_val = float(row.get(bbl_15m_col, 0.0))
                if l_val < lowest_15m_val: lowest_15m_val = l_val
                if b_val > 0: bbl_15m_target = b_val
                if l_val <= b_val and b_val > 0:
                    touched_lower_band_15m = True
            
            try:
                avg_vol_10_candles = df_15m['vol'].tail(11).head(10).mean()
                current_vol_candle = df_15m['vol'].iloc[-1]
                vol_pct = (current_vol_candle / avg_vol_10_candles) * 100 if avg_vol_10_candles > 0 else 0.0
                volume_15m_above_avg = bool(vol_pct >= self.params.volume_15m_min_pct)
            except Exception:
                volume_15m_above_avg = False
                vol_pct = 0.0

            ema21_1h_distance_pct = ((current_price - ema21_1h) / ema21_1h) * 100 if ema21_1h > 0 else 0.0
            price_vs_ema9_1h_pct = ((current_price - ema9_1h) / ema9_1h) * 100 if ema9_1h > 0 else 0.0
            
            price_action_1h_last_12 = [
                {"h": float(df_1h.iloc[-i]['high']), "l": float(df_1h.iloc[-i]['low']), "c": float(df_1h.iloc[-i]['close'])}
                for i in range(12, 0, -1)
            ]

            current_atr_pct = (atr_1h / current_price) * 100 if current_price > 0 else 0.0
            required_atr_bottom_pct = -(current_atr_pct * self.params.atr_bottom_multiplier)
            
            try:
                ticker_data = self.binance_client.get_ticker(symbol=target_symbol)
                change_24h_pct = float(ticker_data['priceChangePercent'])
                open_price_val = float(ticker_data['openPrice'])
                low_price_val = float(ticker_data['lowPrice'])
                min_24h_change_pct = ((low_price_val - open_price_val) / open_price_val) * 100 if open_price_val > 0 else 0.0
                volume_24h_usdt = float(ticker_data.get('quoteVolume', 0.0)) 
            except Exception:
                change_24h_pct = 0.0
                min_24h_change_pct = 0.0
                volume_24h_usdt = 0.0

            dynamic_stop_val = current_atr_pct * self.params.atr_stop_multiplier
            if "BTC" in target_symbol:
                dynamic_stop_val = max(self.params.btc_stop_min_pct, min(dynamic_stop_val, self.params.btc_stop_max_pct))
            else:
                dynamic_stop_val = max(self.params.alt_stop_min_pct, min(dynamic_stop_val, self.base_stop_loss_pct))
            
            band_touches = []
            if touched_lower_band_15m: band_touches.append("15m")
            if touched_lower_band_1h: band_touches.append("1H")
            bollinger_context = " + ".join(band_touches) if band_touches else "Nenhuma"

            ai_payload_dict = {
                "coin": target_symbol.replace(self.base_coin, ""),
                "current_price": current_price,
                "bollinger_touch_timeframe": bollinger_context,
                "bullish_1h_candle": bullish_1h_candle,
                "bottom_rejection_1h": bottom_rejection_1h,
                "price_action_1h_last_12": price_action_1h_last_12, 
                "macd_1h_shifting_up": macd_1h_shifting_up, 
                "macd_histogram_1h_positive": macd_histogram_1h_positive, 
                "touched_lower_band_1h": touched_lower_band_1h,
                "touched_lower_band_15m": touched_lower_band_15m,
                "bbl_1h_target": bbl_1h_target,
                "lowest_1h_val": lowest_1h_val,
                "bbl_15m_target": bbl_15m_target,
                "lowest_15m_val": lowest_15m_val,
                "rsi_1h_slope": round(rsi_1h_slope_val, 2), 
                "rsi_MACRO_4h": round(rsi_4h, 2),
                "rsi_INTER_1h": round(rsi_1h, 2),
                "rsi_MICRO_15m": round(rsi_15m, 2), 
                "macd_histogram_15m_positive": macd_histogram_15m_positive,
                "change_24h_pct": f"{change_24h_pct:+.2f}%",
                "min_24h_change_pct": f"{min_24h_change_pct:+.2f}%",
                "required_atr_bottom_pct": f"{required_atr_bottom_pct:+.2f}%",
                "bullish_15m_micro_candle": bullish_15m_micro_candle,
                "volume_24h_usdt": round(volume_24h_usdt, 2),
                "volume_15m_above_avg": volume_15m_above_avg,
                "volume_15m_pct": round(vol_pct, 2),
                "ema21_1h_distance_pct": f"{ema21_1h_distance_pct:+.2f}%",
                "price_vs_ema9_1h_pct": f"{price_vs_ema9_1h_pct:+.2f}%", 
                "suggested_atr_stop_loss": round(dynamic_stop_val, 2)
            }
            
            is_uptrend = current_price > ema21_1h
            return ai_payload_dict, is_uptrend
        except Exception as fetch_error:
            error_string = str(fetch_error)
            if "Connection" in error_string or "10054" in error_string or "NameResolution" in error_string or "Timeout" in error_string:
                raise ConnectionError(f"Network Drop: {error_string}")
            self.system_logger.error(f"Erro na extração de métricas de {target_symbol}: {fetch_error}")
            return None, False

    REGIME_ERROR_RETRY_SECONDS = 900      # erro de rede: tenta de novo em 15 min (fail-closed ate la)
    DAY_MS = 86_400_000

    def _daily_regime(self, market_symbol, now=None):
        """Regime diario do ativo: ultima vela 1d FECHADA vs SMA(regime_sma_period) diaria.

        Mesmo calculo do gate ``sma200=asset`` da sim-001 (simulation/engine.py):
        SMA sobre os fechamentos das velas fechadas, incluindo a ultima.
        Cache em memoria por simbolo ate a proxima virada de dia UTC (no maximo
        24h → 1 chamada/dia/moeda); erro de rede fica em cache so 15 min.
        Retorna dict: ok (dados validos), above, distance_pct, reason.
        """
        now = time.time() if now is None else float(now)
        cached = self._daily_regime_cache.get(market_symbol)
        if cached and now < cached["expires_at"]:
            return cached

        period = int(self.params.regime_sma_period)
        now_ms = int(now * 1000)
        next_utc_day = (now_ms // self.DAY_MS + 1) * self.DAY_MS / 1000.0
        regime = {"ok": False, "above": None, "distance_pct": None, "reason": "",
                  "expires_at": min(now + 86400.0, next_utc_day + 60.0)}
        try:
            klines_1d = self.binance_client.get_klines(symbol=market_symbol, interval='1d', limit=period + 5)
            closed_closes = [float(k[4]) for k in (klines_1d or []) if int(k[6]) < now_ms]
            if len(closed_closes) < period:
                regime["reason"] = f"histórico diário insuficiente ({len(closed_closes)}/{period} velas fechadas)"
            else:
                sma_value = sum(closed_closes[-period:]) / period
                last_close = closed_closes[-1]
                if sma_value <= 0:
                    regime["reason"] = "SMA diária inválida"
                else:
                    regime.update(ok=True, above=bool(last_close > sma_value),
                                  distance_pct=round((last_close - sma_value) / sma_value * 100, 2))
        except Exception as fetch_error:
            regime["reason"] = f"erro ao buscar klines 1d: {fetch_error}"
            regime["expires_at"] = now + self.REGIME_ERROR_RETRY_SECONDS

        self._daily_regime_cache[market_symbol] = regime
        return regime

    def _log_regime_once(self, market_symbol, kind, message):
        today = datetime.now().strftime("%Y-%m-%d")
        if self._regime_log_days.get((market_symbol, kind)) != today:
            self._regime_log_days[(market_symbol, kind)] = today
            self.system_logger.info(message)

    def _regime_allows_entry(self, market_symbol, asset_payload=None):
        """Gate de regime (T-040). True = pode comprar. Fail-closed sem dados.

        Se ``asset_payload`` for passado, anota above_sma200_daily e
        sma200_daily_distance_pct (aparecem no dossie; o prompt da IA usa
        lista branca de campos e nao muda).
        """
        if not self.params.regime_filter_sma200:
            return True
        regime = self._daily_regime(market_symbol)
        if asset_payload is not None:
            asset_payload["above_sma200_daily"] = regime["above"]
            asset_payload["sma200_daily_distance_pct"] = regime["distance_pct"]
        period = int(self.params.regime_sma_period)
        if not regime["ok"]:
            self._log_regime_once(market_symbol, "fail_closed",
                                  f"🧭 [REGIME] {market_symbol} bloqueada (fail-closed): {regime['reason']}.")
            return False
        if not regime["above"]:
            self._log_regime_once(market_symbol, "below",
                                  f"🧭 [REGIME] {market_symbol} abaixo da SMA{period} diária ({regime['distance_pct']:+.2f}%): compra bloqueada.")
            return False
        return True

    def execute_real_trade(self, coin_symbol, target_price, calculated_atr_stop):
        market_symbol = f"{coin_symbol}{self.base_coin}"
        available_base_balance = self._get_balance(self.base_coin)
        
        if available_base_balance < self.params.min_entry_balance:
            self.system_logger.warning(f"⚠️ VETO DA CORRETORA: A IA aprovou {coin_symbol}, mas seu saldo livre de {self.base_coin} é ${available_base_balance:.2f} (Mínimo Binance: $5.10).")
            return False

        try:
            self.system_logger.info(f"🚀 ENTRADA REAL: Comprando {market_symbol} a mercado...")
            ignore_tick, step_size_val = self.get_precision_filters(market_symbol)
            
            buy_qty_usdt = available_base_balance * self.params.entry_balance_fraction
            quote_qty_str = self.format_decimal(buy_qty_usdt, 0.01) 
            
            buy_order_response = self.binance_client.create_order(symbol=market_symbol, side=SIDE_BUY, type=ORDER_TYPE_MARKET, quoteOrderQty=quote_qty_str)
            time.sleep(2)

            # T-041 (UNIT-006 item 3): preco de compra = preco medio EXECUTADO do fill
            # (fallback: preco observado no scan, se a resposta nao trouxer o fill).
            executed_buy_price = self._extract_avg_fill_price(buy_order_response, target_price)
            
            purchased_coin_balance = self._get_balance(coin_symbol)
            sell_qty_str = self.format_decimal(purchased_coin_balance, step_size_val)
            
            if float(sell_qty_str) == 0: return True

            self.system_logger.info(f"✅ Compra confirmada! Armando Trailing Stop invisível (+{self.trailing_activation_pct:.2f}%) | Stop Tolerante: -{calculated_atr_stop:.2f}%")
            
            self.operation_start_time = time.time()
            self.active_altcoin_quantity = float(sell_qty_str)
            self._register_operation(coin_symbol, self.active_altcoin_quantity)
            self.active_buy_price = executed_buy_price
            self.peak_profit_pct = 0.0
            self.active_target_price = executed_buy_price * (1 + (self.trailing_activation_pct / 100))
            self.active_dynamic_stop_loss = float(calculated_atr_stop)
            self.last_switch_time = time.time()
            self.current_coin_change_pct = 0.0
            self._save_state()
            
            self.active_current_price = executed_buy_price
            self.operation_time_string = "0h 0m"
            self._journal_event("on_buy", coin_symbol, executed_buy_price, self.active_altcoin_quantity, calculated_atr_stop)
            self._write_json_ui() 
            
            return True

        except Exception as execution_error:
            self.system_logger.error(f"❌ ERRO CRÍTICO no roteamento de ordem: {execution_error}")
            return False

    def _extract_avg_fill_price(self, order_response, fallback_price):
        """Preco medio executado de uma ordem MARKET da Binance.

        Ordem de preferencia: cummulativeQuoteQty / executedQty; media ponderada
        de ``fills`` (price × qty); por fim ``fallback_price`` (preco observado).
        Nunca levanta excecao.
        """
        try:
            if isinstance(order_response, dict):
                executed_qty = float(order_response.get('executedQty', 0) or 0)
                quote_qty = float(order_response.get('cummulativeQuoteQty', 0) or 0)
                if executed_qty > 0 and quote_qty > 0:
                    return quote_qty / executed_qty

                fills_list = order_response.get('fills') or []
                total_qty = sum(float(fill.get('qty', 0) or 0) for fill in fills_list)
                total_quote = sum(float(fill.get('price', 0) or 0) * float(fill.get('qty', 0) or 0) for fill in fills_list)
                if total_qty > 0 and total_quote > 0:
                    return total_quote / total_qty
        except Exception as parse_error:
            self.system_logger.warning(f"⚠️ Nao foi possivel ler o fill da ordem ({parse_error}). Usando preco observado.")
        self.system_logger.warning("⚠️ Resposta da ordem sem fill; preco de compra = preco observado no scan.")
        return float(fallback_price)

    def _print_ai_verdict(self, text_summary):
        lines = str(text_summary).split('\n')
        if not lines: return
        self.system_logger.info(f"🧠 Parecer da IA    : {lines[0].strip()}")
        for line in lines[1:]:
            if line.strip():
                self.system_logger.info(f"                      {line.strip()}")

    def _evaluate_open_position(self, market_symbol):
        """Atualiza preco/P-L da posicao aberta e aplica as regras de saida
        (disaster stop, stop ATR dinamico, trailing). Se alguma disparar, vende a
        mercado e zera o estado da operacao.

        T-041 (UNIT-006 item 2): chamado ANTES da mineracao pesada do mercado no
        scan_market, para o stop nao esperar a varredura de klines de todas as
        moedas; e chamado de novo depois dela (preco mais fresco + Tribunal).

        Retorna dict com ``status``: "abort" (falha de rede no saldo),
        "closed" (posicao sumiu da carteira), "sold" (saida executada) ou
        "hold" (segue posicionado; inclui drop_percentage, cooldown_remaining_sec
        e locked_time_hours para o Tribunal). Excecoes sobem para o chamador.
        """
        ticker_data = self.binance_client.get_ticker(symbol=market_symbol)
        self.active_current_price = float(ticker_data['lastPrice'])
        self.current_coin_change_pct = float(ticker_data['priceChangePercent'])

        operated_coin_balance = self._get_balance(self.current_operation_coin)

        if operated_coin_balance < 0:
            return {"status": "abort"}

        if (operated_coin_balance * self.active_current_price) < self.params.min_position_value:
            self.system_logger.info(f"✅ Saldo insuficiente em {self.current_operation_coin}. Operação categorizada como finalizada.")
            self.in_operation = False
            self.current_operation_coin = None
            self.active_monitor_drop_pct, self.active_buy_price, self.active_current_price, self.active_target_price, self.active_altcoin_quantity, self.peak_profit_pct = 0.0, 0.0, 0.0, 0.0, 0.0, 0.0
            self.chart_data_cache = []
            self.active_dynamic_stop_loss = 0.0
            self.current_coin_change_pct = 0.0
            self._clear_operation_registry()
            self._save_state()
            return {"status": "closed"}

        if self.active_buy_price <= 0:
            real_price, real_timestamp = self._retrieve_real_buy_data(market_symbol)
            if real_price > 0:
                self.active_buy_price = real_price
                if getattr(self, 'operation_start_time', 0) <= 0:
                    self.operation_start_time = real_timestamp
                    self.last_switch_time = time.time()
            else:
                self.active_buy_price = self.active_current_price
            self._save_state()

        drop_percentage = ((self.active_current_price - self.active_buy_price) / self.active_buy_price) * 100
        self.active_monitor_drop_pct = drop_percentage

        if drop_percentage > self.peak_profit_pct:
            self.peak_profit_pct = drop_percentage
            self._save_state()

        if self.peak_profit_pct >= self.trailing_activation_pct:
            trigger_sell_pct = self.peak_profit_pct - self.trailing_drop_pct
            self.active_target_price = self.active_buy_price * (1 + (trigger_sell_pct / 100))
        else:
            self.active_target_price = self.active_buy_price * (1 + (self.trailing_activation_pct / 100))

        active_seconds_op = time.time() - self.operation_start_time
        active_hours = int(active_seconds_op // 3600)
        active_minutes = int((active_seconds_op % 3600) // 60)
        locked_time_hours = active_seconds_op / 3600.0

        seconds_since_switch = time.time() - self.last_switch_time
        cooldown_remaining_sec = self.golden_rule_cooldown_seconds - seconds_since_switch
        cooldown_status_str = f" (Tribunal: {int(cooldown_remaining_sec//3600)}h {int((cooldown_remaining_sec%3600)//60)}m)" if cooldown_remaining_sec > 0 else " (Tribunal: Pronta)"
        self.operation_time_string = f"{active_hours}h {active_minutes}m{cooldown_status_str}"

        self.system_status_ui = f"Em Operação ({self.current_operation_coin})"

        is_selling_now = False
        executed_sell_reason = ""

        current_sl_limit = self.active_dynamic_stop_loss if self.active_dynamic_stop_loss > 0 else self.base_stop_loss_pct

        if drop_percentage <= -self.disaster_stop_pct:
            is_selling_now = True
            executed_sell_reason = "STOP_DESASTRE"
            self.system_logger.warning(f"🚨 DESASTRE ABSOLUTO ACIONADO! Moeda perdeu {self.disaster_stop_pct}% de valor em carteira. Cortando risco sistêmico.")
        elif drop_percentage <= -current_sl_limit:
            is_selling_now = True
            executed_sell_reason = "STOP_LOSS_DINAMICO"
            self.system_logger.warning(f"🚨 STOP LOSS DINÂMICO ACIONADO para {self.current_operation_coin}! Queda de {drop_percentage:.2f}%")

        elif self.peak_profit_pct >= self.trailing_activation_pct and (self.peak_profit_pct - drop_percentage) >= self.trailing_drop_pct:
            is_selling_now = True
            executed_sell_reason = "TAKE_PROFIT"
            self.system_logger.info(f"✅ TAKE PROFIT TRAILING ACIONADO para {self.current_operation_coin}! Pico: {self.peak_profit_pct:.2f}% | Fechado em: {drop_percentage:.2f}%")

        if is_selling_now:
            self._unlock_balance(market_symbol) 
            available_free_balance = self._get_balance(self.current_operation_coin, free_only=True)
            ignore_tick, step_size_val = self.get_precision_filters(market_symbol)

            rule_sell_response = self.binance_client.create_order(symbol=market_symbol, side=SIDE_SELL, type=ORDER_TYPE_MARKET, quantity=self.format_decimal(available_free_balance, step_size_val))
            self._journal_event("on_sell", self.current_operation_coin, self.active_current_price, executed_sell_reason,
                                drop_percentage, rule_sell_response)

            if "STOP" in executed_sell_reason: 
                self.trades_lost += 1
            else: 
                self.trades_won += 1

            self.daily_profit_pct += drop_percentage
            self.daily_trades += 1

            self.daily_history.append({
                "time": datetime.now().strftime("%H:%M:%S"),
                "coin": self.current_operation_coin,
                "result": f"{drop_percentage:+.2f}%",
                "reason": executed_sell_reason
            })

            self.in_operation = False
            self.current_operation_coin = None
            self.active_monitor_drop_pct, self.active_buy_price, self.active_current_price, self.active_target_price, self.active_altcoin_quantity, self.peak_profit_pct = 0.0, 0.0, 0.0, 0.0, 0.0, 0.0
            self.chart_data_cache = []
            self.active_dynamic_stop_loss = 0.0
            self.current_coin_change_pct = 0.0
            self._clear_operation_registry()
            self._save_state()
            return {"status": "sold"}

        return {
            "status": "hold",
            "drop_percentage": drop_percentage,
            "cooldown_remaining_sec": cooldown_remaining_sec,
            "locked_time_hours": locked_time_hours,
        }

    def _should_mine_this_cycle(self, balances_dict):
        """D-403: decide se este scout roda a mineracao pesada de klines.

        Sempre minera com posicao aberta, fora do cooldown da IA e quando pode
        haver recuperacao de estado (bridge < min_position_value), para Tribunal e
        recuperacao nao mudarem. No cooldown, minera 1 a cada N scouts (hot/cold e
        dossie da UI atualizados nesses ciclos); N = 1 equivale ao comportamento antigo.
        """
        if (self.in_operation or time.time() >= self.ai_cooldown_until
                or balances_dict.get(self.base_coin, 0.0) < self.params.min_position_value):
            self.cooldown_scouts_without_mining = 0
            return True
        self.cooldown_scouts_without_mining += 1
        if self.cooldown_scouts_without_mining >= max(1, int(self.params.cooldown_mining_every_n_scouts)):
            self.cooldown_scouts_without_mining = 0
            return True
        return False

    # ------------------------------------------- D-210: entrada limit (so papel)
    LIMIT_ENTRY_STALE_GRACE_SECONDS = 300   # ordem vencida sem confirmacao: desiste apos 5 min

    def place_limit_entry(self, coin_symbol, signal_price, calculated_atr_stop):
        """Coloca a compra limit ``limit_entry_offset_pct`` abaixo do preco do sinal,
        valida por ``limit_entry_validity_seconds``. So e chamada no modo papel.

        Mesmas regras de saldo da entrada a mercado (min_entry_balance e fracao do
        saldo); o cliente papel recusa notional < 5 USDT. Retorna True se colocou.
        """
        if not self._limit_entry_active():   # defesa extra: nunca no modo real
            return False
        market_symbol = f"{coin_symbol}{self.base_coin}"
        available_base_balance = self._get_balance(self.base_coin, free_only=True)
        if available_base_balance < self.params.min_entry_balance:
            self.system_logger.warning(f"⚠️ VETO DA CORRETORA: A IA aprovou {coin_symbol}, mas seu saldo livre de {self.base_coin} é ${available_base_balance:.2f} (Mínimo Binance: $5.10).")
            return False

        try:
            tick_size_val, step_size_val = self.get_precision_filters(market_symbol)
            offset_pct = float(self.params.limit_entry_offset_pct)
            validity_seconds = float(self.params.limit_entry_validity_seconds)
            limit_price_str = self.format_decimal(float(signal_price) * (1 - offset_pct / 100), tick_size_val)
            limit_price = float(limit_price_str)
            if limit_price <= 0:
                self.system_logger.error(f"❌ [PAPEL] Preço limit inválido para {market_symbol} (sinal {signal_price}).")
                return False
            quote_budget = available_base_balance * self.params.entry_balance_fraction
            quantity_str = self.format_decimal(quote_budget / limit_price, step_size_val)

            self.system_logger.info(f"📌 [PAPEL] ENTRADA LIMIT: {market_symbol} {quantity_str} @ {limit_price_str} "
                                    f"(-{offset_pct:.2f}% do sinal {float(signal_price):.8g}, válida {validity_seconds / 60:.0f} min)")
            order_response = self.binance_client.create_order(
                symbol=market_symbol, side=SIDE_BUY, type=ORDER_TYPE_LIMIT, timeInForce=TIME_IN_FORCE_GTC,
                quantity=quantity_str, price=limit_price_str, expireAfterSeconds=validity_seconds)
        except Exception as order_error:
            self.system_logger.error(f"❌ [PAPEL] Ordem limit recusada para {market_symbol}: {order_error}")
            return False

        order_response = order_response if isinstance(order_response, dict) else {}
        placed_at = float(order_response.get("time", 0) or 0) / 1000.0 or time.time()
        expires_at = float(order_response.get("expireTime", 0) or 0) / 1000.0 or (placed_at + validity_seconds)
        self.pending_limit_entry = {
            "coin": coin_symbol,
            "symbol": market_symbol,
            "order_id": order_response.get("orderId"),
            "signal_price": float(signal_price),
            "limit_price": limit_price,
            "quantity": float(quantity_str),
            "stop_atr": float(calculated_atr_stop),
            "placed_at": placed_at,
            "expires_at": expires_at,
        }
        self._save_state()
        self._journal_event("on_limit_placed", coin_symbol, float(signal_price), limit_price,
                            float(quantity_str), placed_at, expires_at)
        self.system_status_ui = f"Ordem limit pendente em {coin_symbol}"
        return True

    def _process_pending_limit_entry(self):
        """Consulta a ordem limit pendente: preenchida → abre a operacao; expirada
        ou cancelada → limpa e volta a procurar; aberta → segue esperando.

        Retorna "filled", "expired" ou "pending". Falha de consulta = "pending".
        """
        pending_entry = self.pending_limit_entry
        if not pending_entry:
            return None
        if not self._is_paper_mode():   # estado de papel nunca vale no real
            self.pending_limit_entry = None
            return "expired"
        expires_at = float(pending_entry.get("expires_at", 0.0) or 0.0)
        try:
            order_info = self.binance_client.get_order(symbol=pending_entry["symbol"], orderId=pending_entry["order_id"])
            order_status = str(order_info.get("status", "")).upper()
        except Exception as query_error:
            self.system_logger.error(f"[PAPEL] Falha ao consultar a ordem limit de {pending_entry.get('symbol')}: {query_error}")
            order_info, order_status = {}, "UNKNOWN"

        if order_status == "FILLED":
            self._finalize_limit_entry(pending_entry, order_info)
            return "filled"
        if order_status in ("EXPIRED", "CANCELED", "REJECTED"):
            self.system_logger.info(f"⌛ [PAPEL] Ordem limit de {pending_entry['coin']} @ {float(pending_entry['limit_price']):.8g} "
                                    f"{order_status.lower()} sem preenchimento. Voltando a procurar entradas.")
            self._journal_event("on_limit_expired", pending_entry["coin"], pending_entry["limit_price"],
                                order_info.get("lowestPriceSeen"), order_status)
            self.pending_limit_entry = None
            self._save_state()
            return "expired"
        if time.time() >= expires_at:
            # validade vencida e a exchange ainda diz aberta (ou nao respondeu): cancela;
            # o proximo ciclo confirma. Depois da carencia, desiste da ordem.
            try:
                self.binance_client.cancel_order(symbol=pending_entry["symbol"], orderId=pending_entry["order_id"])
            except Exception as cancel_error:
                self.system_logger.error(f"[PAPEL] Falha ao cancelar a ordem limit vencida: {cancel_error}")
            if time.time() >= expires_at + self.LIMIT_ENTRY_STALE_GRACE_SECONDS:
                self.system_logger.warning(f"⌛ [PAPEL] Ordem limit de {pending_entry['coin']} sem confirmação "
                                           f"{self.LIMIT_ENTRY_STALE_GRACE_SECONDS / 60:.0f} min após a validade: descartada.")
                self._journal_event("on_limit_expired", pending_entry["coin"], pending_entry["limit_price"],
                                    None, order_status or "UNKNOWN")
                self.pending_limit_entry = None
                self._save_state()
                return "expired"
        return "pending"

    def _finalize_limit_entry(self, pending_entry, order_info):
        """Ordem limit preenchida: mesmo pos-compra da entrada a mercado."""
        coin_symbol = pending_entry["coin"]
        market_symbol = pending_entry["symbol"]
        executed_buy_price = self._extract_avg_fill_price(order_info, pending_entry["limit_price"])
        fill_epoch = float(order_info.get("updateTime", 0) or 0) / 1000.0 or time.time()
        seconds_to_fill = max(0.0, fill_epoch - float(pending_entry.get("placed_at", fill_epoch)))
        self.pending_limit_entry = None

        ignore_tick, step_size_val = self.get_precision_filters(market_symbol)
        purchased_coin_balance = self._get_balance(coin_symbol)
        sell_qty_str = self.format_decimal(max(purchased_coin_balance, 0.0), step_size_val)
        calculated_atr_stop = float(pending_entry.get("stop_atr", 0.0))
        self._journal_event("on_limit_filled", coin_symbol, pending_entry["limit_price"], executed_buy_price,
                            seconds_to_fill, float(sell_qty_str))

        self.system_logger.info(f"✅ [PAPEL] Ordem limit de {coin_symbol} preenchida @ {executed_buy_price:.8g} em "
                                f"{seconds_to_fill / 60:.1f} min. Armando Trailing Stop invisível (+{self.trailing_activation_pct:.2f}%) | Stop Tolerante: -{calculated_atr_stop:.2f}%")
        self.in_operation = True
        self.current_operation_coin = coin_symbol
        self.operation_start_time = time.time()
        self.active_altcoin_quantity = float(sell_qty_str)
        self._register_operation(coin_symbol, self.active_altcoin_quantity)
        self.active_buy_price = executed_buy_price
        self.peak_profit_pct = 0.0
        self.active_target_price = executed_buy_price * (1 + (self.trailing_activation_pct / 100))
        self.active_dynamic_stop_loss = calculated_atr_stop
        self.last_switch_time = time.time()
        self.current_coin_change_pct = 0.0
        self.active_current_price = executed_buy_price
        self.operation_time_string = "0h 0m"
        self._save_state()
        self._journal_event("on_buy", coin_symbol, executed_buy_price, self.active_altcoin_quantity, calculated_atr_stop)

    # ------------------------------------- D-021: veto de queda D1 (so papel)
    def _register_fall_entry_veto(self, ai_batch_payload, dossier_cache):
        """Detector ligado com candidatas: nao chama a IA e registra o veto
        (o diario conta no maximo 1 veto por vela de 1h do detector)."""
        detector_state = self.fall_detector.state if self.fall_detector is not None else {}
        candidate_coins = [asset.get("coin") for asset in ai_batch_payload]
        fraction_text = self._fall_veto_fraction_text()
        minimum_text = f"{float(self.params.fall_veto_breadth_min_fraction) * 100:.0f}%"
        self.last_dossier = dossier_cache
        self.last_ai_verdict = f"🌧️ MODO QUEDA: entrada vetada (amplitude {fraction_text} ≥ {minimum_text})"
        self.system_status_ui = "Modo queda: entradas vetadas"
        self.full_ai_report = (f"[{datetime.now().strftime('%H:%M:%S')}]\n\n🌧️ VETADO PELO MODO QUEDA (D1)\n\n"
                               f"{fraction_text} das moedas abaixo da EMA de {int(self.params.fall_veto_breadth_ema_hours)}h "
                               f"(limite {minimum_text}). Candidatas não enviadas à IA: {', '.join(map(str, candidate_coins))}.")
        hour_key = detector_state.get("hora_ms")
        if hour_key not in self._fall_veto_counted_hours:
            self._fall_veto_counted_hours.add(hour_key)
            self.system_logger.info(f"🌧️ [MODO QUEDA] Entrada vetada: amplitude {fraction_text} ≥ {minimum_text}. "
                                    f"Candidatas: {', '.join(map(str, candidate_coins))}.")
        self._journal_event("on_fall_veto", candidate_coins, detector_state.get("fracao"), hour_key,
                            detector_state.get("ativo_ate_epoch"))

    def _cancel_pending_limit_for_fall_veto(self):
        """Ordem limit ainda aberta quando o detector liga: cancela (nao vira entrada nova)."""
        pending_entry = self.pending_limit_entry
        if not pending_entry:
            return
        self.system_logger.info(f"🌧️ [MODO QUEDA] Cancelando a ordem limit pendente de {pending_entry.get('coin')} "
                                f"(amplitude {self._fall_veto_fraction_text()}).")
        try:
            self.binance_client.cancel_order(symbol=pending_entry["symbol"], orderId=pending_entry["order_id"])
        except Exception as cancel_error:
            self.system_logger.error(f"[PAPEL] Falha ao cancelar a ordem limit no modo queda: {cancel_error}")
        if self._process_pending_limit_entry() == "expired":
            detector_state = self.fall_detector.state if self.fall_detector is not None else {}
            self._journal_event("on_fall_veto", [pending_entry.get("coin")], detector_state.get("fracao"),
                                detector_state.get("hora_ms"), detector_state.get("ativo_ate_epoch"))

    def _execute_fall_exit(self):
        """Saida antecipada: vende a mercado a posicao aberta com o detector ligado.
        Retorna True se vendeu; falha = loga e o ciclo segue normal (stops continuam valendo)."""
        coin_symbol = self.current_operation_coin
        market_symbol = f"{coin_symbol}{self.base_coin}"
        fraction_text = self._fall_veto_fraction_text()
        try:
            ticker_info = self.binance_client.get_symbol_ticker(symbol=market_symbol)
            current_close_price = float(ticker_info['price'])
            self._unlock_balance(market_symbol)
            free_balance = self._get_balance(coin_symbol, free_only=True)
            if free_balance * current_close_price < self.params.min_position_value:
                return False                     # posicao sumiu/pequena: o fluxo normal encerra
            ignore_tick, step_size_val = self.get_precision_filters(market_symbol)
            exit_response = self.binance_client.create_order(
                symbol=market_symbol, side=SIDE_SELL, type=ORDER_TYPE_MARKET,
                quantity=self.format_decimal(free_balance, step_size_val))
        except Exception as exit_error:
            self.system_logger.error(f"❌ [MODO QUEDA] Falha na saída antecipada de {market_symbol}: {exit_error}")
            return False

        executed_price = self._extract_avg_fill_price(exit_response, current_close_price)
        reference_buy_price = self.active_buy_price if self.active_buy_price > 0 else current_close_price
        result_pct = ((current_close_price - reference_buy_price) / reference_buy_price) * 100
        self.system_logger.warning(f"🌧️ MODO QUEDA: saída antecipada de {coin_symbol} a mercado "
                                   f"(amplitude {fraction_text} das moedas abaixo da EMA de "
                                   f"{int(self.params.fall_veto_breadth_ema_hours)}h). P/L da operação: {result_pct:+.2f}%")
        self._journal_event("on_sell", coin_symbol, current_close_price, "SAIDA_QUEDA", result_pct, exit_response)
        self._journal_event("on_fall_exit", coin_symbol, executed_price, result_pct,
                            self.fall_detector.state.get("fracao") if self.fall_detector is not None else None)

        if result_pct > 0:
            self.trades_won += 1
        else:
            self.trades_lost += 1
        self.daily_profit_pct += result_pct
        self.daily_trades += 1
        self.daily_history.append({
            "time": datetime.now().strftime("%H:%M:%S"),
            "coin": coin_symbol,
            "result": f"{result_pct:+.2f}%",
            "reason": "SAIDA_QUEDA"
        })
        self.in_operation = False
        self.current_operation_coin = None
        self.active_monitor_drop_pct, self.active_buy_price, self.active_current_price, self.active_target_price, self.active_altcoin_quantity, self.peak_profit_pct = 0.0, 0.0, 0.0, 0.0, 0.0, 0.0
        self.chart_data_cache = []
        self.active_dynamic_stop_loss = 0.0
        self.current_coin_change_pct = 0.0
        self.system_status_ui = "Modo queda: posição vendida, em USDT"
        self._clear_operation_registry()
        self._save_state()
        return True

    def scan_market(self):
        # D-021 (so papel): o detector de queda e recalculado a cada vela de 1h
        # nova, antes de tudo e independente da mineracao espacada (D-403).
        if self.fall_detector is not None:
            if self.fall_detector.update():
                self._save_state()
        fall_veto_on = self._fall_veto_on()

        # D-210 (so papel): resolve a entrada limit pendente antes de tudo. Se
        # preencheu, o ciclo segue ja em operacao (stops avaliados abaixo).
        if self.pending_limit_entry and not self.in_operation:
            limit_status = self._process_pending_limit_entry()
            if limit_status == "pending" and fall_veto_on:
                self._cancel_pending_limit_for_fall_veto()

        # D-021 (so papel): detector ligado com posicao aberta = saida antecipada a mercado.
        if fall_veto_on and self.params.fall_veto_early_exit and self.in_operation and self.current_operation_coin:
            if self._execute_fall_exit():
                return

        if not self.in_operation:
            if self.daily_profit_pct >= self.daily_profit_target_pct or self.daily_trades >= self.max_daily_trades:
                time_now = datetime.now()
                tomorrow_date = time_now + timedelta(days=1)
                midnight_time = datetime(tomorrow_date.year, tomorrow_date.month, tomorrow_date.day, 0, 0, 0)
                seconds_to_midnight = (midnight_time - time_now).total_seconds()
                
                self.system_logger.warning(f"🏆 META BATIDA OU LIMITE DE TRADES! Lucro: +{self.daily_profit_pct:.2f}% | Trades: {self.daily_trades}/{self.max_daily_trades}")
                self.system_logger.info("💤 Sistema entrando em hibernação institucional até a meia-noite.")
                self.ai_cooldown_until = time.time() + seconds_to_midnight
                return

        # T-041 (UNIT-006 item 2): com posicao aberta, avalia stops/trailing ANTES
        # da mineracao pesada (klines de todas as moedas). Se a posicao foi
        # encerrada (venda, saldo sumiu ou falha de saldo), encerra o ciclo aqui.
        if self.in_operation and self.current_operation_coin:
            try:
                pre_check = self._evaluate_open_position(f"{self.current_operation_coin}{self.base_coin}")
                if pre_check["status"] != "hold":
                    return
            except Exception as precheck_error:
                self.system_logger.error(f"Exceção no pré-check de saída (segue para a varredura): {precheck_error}")

        temp_hot_list = []
        temp_cold_list = []
        ai_batch_payload = []
        dossier_cache = []
        
        try:
            account_data = self.binance_client.get_account()
            balances_dict = {balance_info['asset']: float(balance_info['free']) + float(balance_info['locked']) for balance_info in account_data['balances']}
        except Exception:
            balances_dict = {}

        self.system_status_ui = "Minerando métricas do mercado..."

        # D-403: no cooldown da IA e fora de operacao, minera so 1 a cada N scouts.
        mine_this_cycle = self._should_mine_this_cycle(balances_dict)
        if not mine_this_cycle:
            self._journal_event("on_mining_skipped", self.cooldown_scouts_without_mining,
                                int(self.params.cooldown_mining_every_n_scouts))
        coins_to_mine = self.system_configuration.SUPPORTED_COIN_LIST if mine_this_cycle else []

        for check_coin in coins_to_mine:
            if check_coin == self.base_coin: continue
            
            market_symbol = f"{check_coin}{self.base_coin}"
            
            try:
                enriched_data, is_uptrend = self.get_enriched_data(market_symbol)
            except ConnectionError:
                self.system_status_ui = "⚠️ Conexão instável. Ignorando ativo na iteração..."
                continue 
                
            if enriched_data:
                self._journal_event("on_scanned", check_coin)
                aligned_coin_str = f"{check_coin: <7}"
                ui_line_text = f"💼 {aligned_coin_str}: ${enriched_data['current_price']:.4f} ({enriched_data['change_24h_pct']})"
                
                if is_uptrend: temp_hot_list.append(ui_line_text)
                else: temp_cold_list.append(ui_line_text)

                try:
                    cur_change_flt = float(str(enriched_data.get('change_24h_pct', '0')).replace('%', '').replace('+', ''))
                    min_change_flt = float(str(enriched_data.get('min_24h_change_pct', '0')).replace('%', '').replace('+', ''))
                    req_bottom_flt = float(str(enriched_data.get('required_atr_bottom_pct', '0')).replace('%', '').replace('+', ''))
                    
                    bollinger_ok = enriched_data.get('touched_lower_band_1h', False) or enriched_data.get('touched_lower_band_15m', False)
                    vol_ok = enriched_data.get('volume_15m_above_avg', False)
                    
                    ema_str = str(enriched_data.get('ema21_1h_distance_pct', '0%')).replace('%', '').replace('+', '')
                    try:
                        ema_flt = float(ema_str)
                    except Exception:
                        ema_flt = 0.0
                    ema_ok = bool(ema_flt < self.params.ema21_max_distance_pct)
                    # modo papel: radar dos critérios do Porteiro (só registra; não altera nenhuma decisão)
                    self._journal_event("on_coin_checked", check_coin, {
                        "preco": enriched_data.get("current_price"),
                        "variacao24hPct": cur_change_flt,
                        "quedaMin24hPct": min_change_flt,
                        "quedaExigidaPct": req_bottom_flt,
                        "quedaOk": bool(min_change_flt <= req_bottom_flt),
                        "faixaOk": bool(-self.disaster_stop_pct <= cur_change_flt <= self.params.change_24h_max_pct),
                        "bollingerOk": bool(bollinger_ok),
                        "bollingerTf": enriched_data.get("bollinger_touch_timeframe"),
                        "volumePct": enriched_data.get("volume_15m_pct"),
                        "volumeOk": bool(vol_ok),
                        "emaDistPct": ema_flt,
                        "emaOk": ema_ok,
                        "regimeOk": None,
                    })
                    
                    if min_change_flt <= req_bottom_flt and -self.disaster_stop_pct <= cur_change_flt <= self.params.change_24h_max_pct:
                        dossier_cache.append(enriched_data)
                        # T-040: gate de regime SMA200 diario antes da IA (economiza tokens)
                        porteiro_ok = bollinger_ok and vol_ok and ema_ok
                        if porteiro_ok:
                            self._journal_event("on_candidate", check_coin, enriched_data.get("current_price"),
                                                f"24h {enriched_data.get('change_24h_pct')} | EMA21 {enriched_data.get('ema21_1h_distance_pct')} | BB {enriched_data.get('bollinger_touch_timeframe')}")
                        regime_allowed = porteiro_ok and self._regime_allows_entry(market_symbol, enriched_data)
                        if porteiro_ok:
                            self._journal_event("on_regime_checked", check_coin, regime_allowed,
                                                enriched_data.get("sma200_daily_distance_pct"))
                        if regime_allowed:
                            ai_batch_payload.append(enriched_data)
                        elif porteiro_ok:
                            self._journal_event("on_regime_block", check_coin, enriched_data.get("current_price"),
                                                f"SMA{int(self.params.regime_sma_period)} diária: dist {enriched_data.get('sma200_daily_distance_pct')}%")
                except Exception:
                    pass

        if mine_this_cycle:
            self.hot_cache = sorted(temp_hot_list)
            self.cold_cache = sorted(temp_cold_list)
        
        if not self.in_operation and dossier_cache:
            self.last_dossier = dossier_cache

        if not self.in_operation:
            self.active_current_price, self.active_target_price = 0.0, 0.0
            self.chart_data_cache = []
            self.operation_time_string = "0h 0m"
            base_coin_balance = balances_dict.get(self.base_coin, 0.0)
            
            if base_coin_balance < self.params.min_position_value:
                self._recover_operation_from_wallet(balances_dict)

        if self.in_operation:
            market_symbol = f"{self.current_operation_coin}{self.base_coin}"
            
            try:
                std_str = f"{self.bollinger_std:.1f}"
                klines_hist = self.binance_client.get_klines(symbol=market_symbol, interval='15m', limit=50)
                df_chart = pandas.DataFrame(klines_hist, columns=['timestamp', 'open', 'high', 'low', 'close', 'vol', 'close_time', 'qav', 'trades', 'tbbav', 'tbqav', 'ignore'])
                for col in ['open', 'high', 'low', 'close']: df_chart[col] = pandas.to_numeric(df_chart[col])
                df_chart.ta.bbands(length=20, std=self.bollinger_std, append=True)
                
                bbu_col = next((c for c in df_chart.columns if c.startswith('BBU_')), 'BBU')
                bbm_col = next((c for c in df_chart.columns if c.startswith('BBM_')), 'BBM')
                bbl_col = next((c for c in df_chart.columns if c.startswith('BBL_')), 'BBL')
                
                df_last_30 = df_chart.tail(30)
                new_cache = []
                for _, row in df_last_30.iterrows():
                    new_cache.append({
                        "o": float(row['open']),
                        "h": float(row['high']),
                        "l": float(row['low']),
                        "c": float(row['close']),
                        "bbu": float(row.get(bbu_col, row['high'])),
                        "bbm": float(row.get(bbm_col, row['close'])),
                        "bbl": float(row.get(bbl_col, row['low']))
                    })
                self.chart_data_cache = new_cache
            except Exception: 
                pass

            try:
                position_check = self._evaluate_open_position(market_symbol)
                if position_check["status"] != "hold":
                    return
                drop_percentage = position_check["drop_percentage"]
                cooldown_remaining_sec = position_check["cooldown_remaining_sec"]
                locked_time_hours = position_check["locked_time_hours"]

                if drop_percentage < self.params.swap_loss_min_pct and cooldown_remaining_sec <= 0:
                    if drop_percentage < self.params.swap_loss_max_pct:
                        self.last_switch_time = time.time()
                        self._save_state()
                    else:
                        if locked_time_hours >= self.params.swap_min_hold_hours:
                            swap_payload = []
                            # D-021 (so papel): modo queda ligado = nenhuma entrada nova, nem por swap
                            for asset in ([] if fall_veto_on else ai_batch_payload):
                                if asset['coin'] != self.current_operation_coin:
                                    try:
                                        cur_change_str = str(asset.get('change_24h_pct', '0')).replace('%', '').replace('+', '')
                                        min_change_str = str(asset.get('min_24h_change_pct', '0')).replace('%', '').replace('+', '')
                                        req_bottom_str = str(asset.get('required_atr_bottom_pct', '0')).replace('%', '').replace('+', '')
                                            
                                        if float(min_change_str) <= float(req_bottom_str) and float(cur_change_str) <= self.params.swap_change_24h_max_pct:
                                            bollinger_ok = asset.get('touched_lower_band_1h', False) or asset.get('touched_lower_band_15m', False)
                                            vol_ok = asset.get('volume_15m_above_avg', False)
                                            ema_str = str(asset.get('ema21_1h_distance_pct', '0%')).replace('%', '').replace('+', '')
                                            try: ema_flt = float(ema_str)
                                            except Exception: ema_flt = 0.0
                                            ema_ok = bool(ema_flt < self.params.ema21_max_distance_pct)
                                                
                                            # T-040: gate de regime tambem no Tribunal (cache → sem chamada extra)
                                            if bollinger_ok and vol_ok and ema_ok and self._regime_allows_entry(f"{asset['coin']}{self.base_coin}"):
                                                swap_payload.append(asset)
                                    except Exception: pass
                                
                            if len(swap_payload) >= self.params.swap_min_candidates:
                                self.system_status_ui = "⏳ Convocando TRIBUNAL DE SWAP..."
                                swap_analysis = self.ai_agent.analyze_swap(swap_payload, self.current_operation_coin, drop_percentage, locked_time_hours)
                                winning_swap_coin = swap_analysis.get("winning_coin", "HOLD")
                                    
                                if winning_swap_coin == "ERROR_503":
                                    self.system_status_ui = "⚠️ IA sobrecarregada. Nova tentativa em 5 min."
                                    self.last_switch_time = time.time() - self.golden_rule_cooldown_seconds + self.params.ai_503_retry_seconds
                                    return
                                        
                                ai_confidence = swap_analysis.get("final_confidence", 0)
                                swap_decision_desc = swap_analysis.get("decision_summary", "Decisão mantida em HOLD.")
                                self._journal_event("on_ai", "swap", [a["coin"] for a in swap_payload], winning_swap_coin, ai_confidence,
                                                    swap_decision_desc,
                                                    winning_swap_coin not in ["HOLD", "NENHUMA"] and ai_confidence >= self.params.ai_min_confidence_swap)
                                    
                                if winning_swap_coin not in ["HOLD", "NENHUMA"] and ai_confidence >= self.params.ai_min_confidence_swap:
                                    chosen_asset = next((item for item in swap_payload if item['coin'] == winning_swap_coin), None)
                                    if chosen_asset:
                                        target_swap_price = chosen_asset['current_price']
                                        target_swap_stop_atr = chosen_asset['suggested_atr_stop_loss']
                                            
                                        self.system_logger.warning(f"👑 TRIBUNAL APROVOU SWAP! Assumindo prejuízo para migrar com {ai_confidence}% de chance para {winning_swap_coin}.")
                                            
                                        swap_coins_str = ", ".join([asset['coin'] for asset in swap_payload])
                                        self.full_ai_report = f"[{datetime.now().strftime('%H:%M:%S')}]\n\n📦 Lote Avaliado pelo Tribunal: {swap_coins_str}\n\n⚖️ TRIBUNAL DE SWAP APROVADO\n🏆 Vencedora: {winning_swap_coin} ({ai_confidence}%)\n\n🧠 Parecer:\n{swap_decision_desc}"
                                        self._print_ai_verdict(swap_decision_desc)
                                            
                                        self._unlock_balance(market_symbol) 
                                        available_free_balance = self._get_balance(self.current_operation_coin, free_only=True)
                                        ignore_tick, step_size_val = self.get_precision_filters(market_symbol)
                                            
                                        swap_sell_response = self.binance_client.create_order(symbol=market_symbol, side=SIDE_SELL, type=ORDER_TYPE_MARKET, quantity=self.format_decimal(available_free_balance, step_size_val))
                                        self._journal_event("on_sell", self.current_operation_coin, self.active_current_price, "SWAP",
                                                            drop_percentage, swap_sell_response)
                                        time.sleep(2)
                                            
                                        self.trades_lost += 1 
                                        self.daily_profit_pct += drop_percentage 
                                        self.daily_trades += 1
                                            
                                        self.daily_history.append({
                                            "time": datetime.now().strftime("%H:%M:%S"),
                                            "coin": self.current_operation_coin,
                                            "result": f"{drop_percentage:+.2f}%",
                                            "reason": "SWAP_IA_95%"
                                        })
                                            
                                        self.last_switch_time = time.time()
                                        self.in_operation = False 
                                        self._clear_operation_registry()
                                        self._save_state()
                                            
                                        if target_swap_price > 0 and self.execute_real_trade(winning_swap_coin, target_swap_price, target_swap_stop_atr):
                                            self.in_operation = True
                                            self.current_operation_coin = winning_swap_coin
                                    return
                                else:
                                    self.system_logger.info(f"🛡️ TRIBUNAL ORDENOU HOLD. Critérios rigorosos de confiança (95%+) não atingidos.")
                                    swap_coins_str = ", ".join([asset['coin'] for asset in swap_payload])
                                    self.full_ai_report = f"[{datetime.now().strftime('%H:%M:%S')}]\n\n📦 Lote Avaliado pelo Tribunal: {swap_coins_str}\n\n🛡️ TRIBUNAL DE SWAP RECUSADO (HOLD)\n⚖️ Veredito: Nenhuma moeda com 95%+ de chance detectada. Segurando {self.current_operation_coin}.\n\n🧠 Parecer:\n{swap_decision_desc}"
                                    self._print_ai_verdict(swap_decision_desc)
                                    self.last_switch_time = time.time() 
                                    self._save_state()
                            else:
                                self.last_switch_time = time.time() 

            except Exception as monitoring_error:
                self.system_logger.error(f"Exceção capturada no monitoramento dinâmico: {monitoring_error}")

        else:
            # D-210 (so papel): com ordem limit pendente, nenhuma entrada nova.
            if self.pending_limit_entry:
                minutes_left = max(0.0, (float(self.pending_limit_entry.get("expires_at", 0.0)) - time.time()) / 60.0)
                self.system_status_ui = f"Ordem limit pendente em {self.pending_limit_entry.get('coin')} ({minutes_left:.0f} min restantes)"
                return

            current_time = time.time()
            # D-403: ciclo sem mineracao nunca chega a IA (nem vira veto do Porteiro),
            # mesmo que o cooldown tenha acabado entre a decisao e este ponto.
            if current_time < self.ai_cooldown_until or not mine_this_cycle:
                self.system_status_ui = "Aguardando próxima análise..."
                return

            # D-021 (so papel): modo queda ligado = nao chama a IA nem abre entrada.
            if ai_batch_payload and fall_veto_on:
                self._register_fall_entry_veto(ai_batch_payload, dossier_cache)
                return

            if ai_batch_payload:
                self.system_status_ui = "Aguardando veredito da IA..."
                self.system_logger.info(f"🟢 Submetendo Dossiê com {len(ai_batch_payload)} ativos ao Comitê de IA...")
                ai_agent_analysis = self.ai_agent.analyze_batch(ai_batch_payload)
                
                ai_winning_coin = ai_agent_analysis.get("winning_coin", "NENHUMA")
                
                if ai_winning_coin == "ERROR_503":
                    self.system_status_ui = "⚠️ IA sobrecarregada. Nova tentativa em 5 min."
                    self.ai_cooldown_until = time.time() + self.params.ai_503_retry_seconds
                    return
                    
                ai_final_confidence = ai_agent_analysis.get("final_confidence", 0)
                ai_decision_summary = ai_agent_analysis.get("decision_summary", "Sem motivo específico.")
                self._journal_event("on_ai", "entrada", [a["coin"] for a in ai_batch_payload], ai_winning_coin, ai_final_confidence,
                                    ai_decision_summary,
                                    ai_winning_coin != "NENHUMA" and ai_final_confidence >= self.params.ai_min_confidence_entry)

                self.system_logger.info("================ RELATÓRIO DA HORA ===================")
                self.system_logger.info(f"📋 Ativos Analisados : {len(ai_batch_payload)} moedas")
                self.system_logger.info(f"🏆 Vencedor Avaliado: {ai_winning_coin} (Confiança: {ai_final_confidence}%)")
                self._print_ai_verdict(ai_decision_summary)
                self.system_logger.info("======================================================")

                analyzed_coins_str = ", ".join([asset['coin'] for asset in ai_batch_payload])
                self.full_ai_report = f"[{datetime.now().strftime('%H:%M:%S')}]\n\n📦 Lote Submetido à IA: {analyzed_coins_str}\n\n🏆 Vencedora Avaliada: {ai_winning_coin} ({ai_final_confidence}%)\n\n🧠 Parecer Detalhado Institucional:\n{ai_decision_summary}"
                
                self.last_dossier = dossier_cache

                if ai_winning_coin != "NENHUMA" and ai_final_confidence >= self.params.ai_min_confidence_entry:
                    self.last_ai_verdict = f"✅ COMPRA {ai_winning_coin} ({ai_final_confidence}%): {ai_decision_summary.splitlines()[0]}"
                    
                    chosen_asset = next((item for item in ai_batch_payload if item['coin'] == ai_winning_coin), None)
                    if chosen_asset:
                        target_price = chosen_asset['current_price']
                        target_stop_atr = chosen_asset['suggested_atr_stop_loss']
                        
                        if self._limit_entry_active():
                            # D-210: so no modo papel (no real _limit_entry_active() e sempre False)
                            self.place_limit_entry(ai_winning_coin, target_price, target_stop_atr)
                        else:
                            trade_executed = self.execute_real_trade(ai_winning_coin, target_price, target_stop_atr)
                            if trade_executed:
                                self.in_operation = True
                                self.current_operation_coin = ai_winning_coin
                else:
                    first_line_reason = ai_decision_summary.split('\n')[0] if ai_decision_summary else "Veto de entrada."
                    self.last_ai_verdict = f"🛑 MERCADO VETADO: {first_line_reason}"
                    self.ai_cooldown_until = time.time() + self.golden_rule_cooldown_seconds
                    
            else:
                self.system_logger.info("🛑 [FILTRO PRÉVIO] Nenhum ativo atendeu aos critérios matemáticos mínimos (Queda ATR + Bollinger Inferior).")
                self.system_logger.info("================ RELATÓRIO DA HORA ===================")
                self.system_logger.info(f"📋 Ativos Analisados : {len(self.last_dossier)} moedas (Dossiê retido)")
                self.system_logger.info("🏆 Vencedor Avaliado: NENHUMA (Retido no Motor)")
                self.system_logger.info("🧠 Parecer do Motor : Nenhuma moeda cumpriu o filtro de exaustão estatística.")
                self.system_logger.info("======================================================")

                self.full_ai_report = f"[{datetime.now().strftime('%H:%M:%S')}]\n\n🛑 VETADO PELO MOTOR PYTHON\n\nNenhum ativo do mercado tocou na banda inferior de Bollinger (15m ou 1H) neste ciclo. Dossiê retido na camada matemática para economizar recursos da API."
                
                self.last_dossier = dossier_cache
                
                self.last_ai_verdict = "🛑 MERCADO VETADO: Filtro Matemático (Sem Agulhada)."
                self.system_status_ui = "Aguardando próxima análise..."
                self.ai_cooldown_until = time.time() + (self.motor_cooldown_minutes * 60)

    def _write_json_ui(self):
        try:
            btc_ticker_data = self.binance_client.get_ticker(symbol=f"BTC{self.base_coin}")
            btc_price_val = float(btc_ticker_data['lastPrice'])
            btc_change_val = float(btc_ticker_data['priceChangePercent'])
        except Exception:
            btc_price_val, btc_change_val = 0.0, 0.0
            
        target_text = f" | 📅 Diário: {self.daily_profit_pct:+.2f}% ({self.daily_trades}/{self.max_daily_trades} Trades)"
        
        status_text = self.system_status_ui if self.system_status_ui else "Processando métricas..."
        
        if self.in_operation:
            display_current_sl = self.active_dynamic_stop_loss if self.active_dynamic_stop_loss > 0 else self.base_stop_loss_pct
            if self.peak_profit_pct >= self.trailing_activation_pct:
                centered_detail = f"[⏳] Duração: {self.operation_time_string} | 🚀 TRAILING ATIVO! Pico: {self.peak_profit_pct:.2f}% | Trava: {self.peak_profit_pct - self.trailing_drop_pct:.2f}%{target_text}"
            else:
                centered_detail = f"[⏳] Duração: {self.operation_time_string} | [🎯] Gatilho Trailing: {self.trailing_activation_pct:.2f}% | [🛑] SL: -{display_current_sl:.2f}% (Var: {self.active_monitor_drop_pct:+.2f}%){target_text}"
        else:
            if self.daily_profit_pct >= self.daily_profit_target_pct or self.daily_trades >= self.max_daily_trades:
                centered_detail = f"💤 HIBERNAÇÃO ATIVA: Metas ou limites atingidos. Retorno à meia-noite.{target_text}"
                status_text = "Hibernação Institucional"
            else:
                centered_detail = f"🧠 ÚLTIMO VEREDITO: {self.last_ai_verdict}{target_text}"
            
        state_data_payload = {
            "coin": self.current_operation_coin if self.in_operation else self.base_coin,
            "status": status_text,
            "cooldown_until": self.ai_cooldown_until,
            "last_heartbeat_ts": self.last_heartbeat_ts,
            "current_coin_change": self.current_coin_change_pct,
            "btc_price": btc_price_val,
            "btc_change": btc_change_val,
            "buy_price": self.active_buy_price,
            "current_price": self.active_current_price,
            "target_price": self.active_target_price,
            "active_qty": self.active_altcoin_quantity,          
            "buy_time": self.operation_start_time,         
            "chart_data": self.chart_data_cache,
            "trades_won": self.trades_won,     
            "trades_lost": self.trades_lost,   
            "current_detail": centered_detail,
            "hot_cache": self.hot_cache,
            "cold_cache": self.cold_cache,
            "daily_trades": self.daily_trades,
            "max_daily_trades": self.max_daily_trades,
            "full_ai_report": self.full_ai_report,
            "daily_history": self.daily_history,
            "last_dossier": self.last_dossier,
            "motor_cooldown_minutes": self.motor_cooldown_minutes,
            "bollinger_std": self.bollinger_std
        }

        try:
            atomic_write_json(self._state_path("bot_status.json"), state_data_payload, ensure_ascii=False, indent=2)
        except Exception:
            pass