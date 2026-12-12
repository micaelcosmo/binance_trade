"""Harness do ensaio: a ``Strategy`` REAL da profit_gain sobre a linha do tempo (T-136).

Montagem igual ao modo papel (``crypto_trading.main`` + ``paper/runtime.prepare``), sem ler ``user.cfg``:
config = ``SimpleNamespace`` com ``PAPER_MODE=True``, ``STATE_DIR`` temporário, ``PROFIT_GAIN_PARAMS`` e
``AI_ANALYZER_FACTORY`` (padrão: ``PaperStubAnalyzer``). Cliente = ``PaperClient`` (carteira, taxa 0,1%,
slippage 0,05%, mínimo 5 USDT, compra limit com reserva) sobre o ``ReplayPublicClient``.

Ticks (ver ``mercado``): em cada vela de 15m, scout nos minutos 0, 5, 10 e 15 (vértices O/L/H/C do caminho).
Com posição aberta há ticks EXTRAS no minuto exato em que o preço cruza o stop, o disaster, o gatilho do
trailing ou faz pico novo acima da ativação do trailing — o mesmo que o scout de 60 s veria. Mineração:
só as moedas que passam no pré-filtro folgado (``prefiltro``); a lista completa quando o bot pode precisar
recuperar posição (USDT < min_position_value fora de operação).

Aceleração declarada: ``cooldown_mining_every_n_scouts`` = 10000 (a mineração "de UI" no cooldown da IA não
decide nada: o scan retorna antes da IA quando ``time < ai_cooldown_until``).
"""
from __future__ import annotations

import dataclasses
import json
import os
import shutil
import tempfile
import time as wall_time
import types
import uuid

from binance_trade_bot.paper.ai_stub import PaperStubAnalyzer
from binance_trade_bot.paper.client import PaperClient, PaperOrderError, PaperWallet
from binance_trade_bot.strategies import profit_gain_strategy as strategy_module
from binance_trade_bot.strategies.profit_gain_params import ProfitGainParams
from simulation.ensaio.mercado import COINS, QUOTE, FaultPlan, ReplayMarket, ReplayPublicClient, Timeline, ms_to_text
from simulation.ensaio.prefiltro import LoosePorteiro
from simulation.ensaio.relogio import ModulePatch, SimClock

WORK_ROOT = os.path.join("D:" + os.sep, "binance_trade_work", "tmp", "ensaio")
BASE_MINUTES = (0, 5, 10, 15)
TARGETS_USDT = (13.0, 14.0, 15.0)
STOP_TOLERANCE_PP = 1.0          # perda além do stop aceita (latência de 1 min + slippage)
MINING_LATENCY_PER_COIN_SECONDS = 1.0   # ~4 chamadas REST por moeda
ORPHAN_TICKS = 3                 # posição na carteira sem registro no estado por N ticks base seguidos


# ===================================================================== peças de observação
class RecordingLogger:
    """Logger do bot: guarda avisos/erros (sem imprimir)."""

    def __init__(self, clock, echo=False):
        self.clock = clock
        self.echo = echo
        self.counts = {"info": 0, "warning": 0, "error": 0}
        self.errors = []
        self.warnings = []

    def _record(self, level, message, *args, **kwargs):
        self.counts[level] += 1
        if level == "error":
            self.errors.append((self.clock(), str(message)))
        elif level == "warning" and len(self.warnings) < 2000:
            self.warnings.append((self.clock(), str(message)))
        if self.echo:
            print(f"[{ms_to_text(self.clock() * 1000)}] {level.upper()} {message}")

    def info(self, message, *args, **kwargs):
        self._record("info", message)

    def warning(self, message, *args, **kwargs):
        self._record("warning", message)

    def error(self, message, *args, **kwargs):
        self._record("error", message)


class EventJournal:
    """Faz o papel do ``PaperJournal``: só registra os ganchos ``_journal_event`` do bot."""

    RECORDED = {"on_buy", "on_sell", "on_ai", "on_candidate", "on_limit_placed", "on_limit_filled",
                "on_limit_expired", "on_fall_veto", "on_fall_exit", "on_error", "on_regime_block"}

    def __init__(self, clock):
        self.clock = clock
        self.events = []

    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)

        def _record(*args, **kwargs):
            if name in self.RECORDED:
                self.events.append((self.clock(), name, args))
        return _record


class EnsaioPaperClient(PaperClient):
    """``PaperClient`` com registro de cada ordem tentada e recusas injetadas."""

    def __init__(self, public_client, wallet, clock, run):
        super().__init__(public_client, wallet, clock=clock)
        self._run = run

    def create_order(self, symbol, side, type, quantity=None, quoteOrderQty=None, price=None,
                     expireAfterSeconds=None, **params):
        run = self._run
        side_text = str(side).upper()
        market_symbol = str(symbol).upper()
        base_asset = market_symbol[: -len(QUOTE)]
        attempt = {"t": self._clock(), "symbol": market_symbol, "side": side_text, "type": str(type).upper(),
                   "quantity": quantity, "quoteOrderQty": quoteOrderQty, "price": price,
                   "free_base": self.wallet.balance(base_asset), "free_quote": self.wallet.balance(QUOTE)}
        run.order_attempts.append(attempt)
        if side_text == "SELL" and quantity is not None and float(quantity) > self.wallet.balance(base_asset) + 1e-12:
            run.violation("venda_sem_saldo", f"vende {quantity} {base_asset} com {self.wallet.balance(base_asset)}")
        if side_text == "SELL" and base_asset not in run.bot_bought_assets:
            run.violation("venda_moeda_nao_comprada", f"vende {base_asset} que o bot não comprou")
        if side_text == "BUY" and str(type).upper() == "MARKET" and quoteOrderQty is not None and float(quoteOrderQty) < 5.0:
            run.violation("compra_abaixo_de_5", f"quoteOrderQty={quoteOrderQty}")
        if side_text == "BUY" and str(type).upper() == "LIMIT" and quantity is not None and price is not None \
                and float(quantity) * float(price) < 5.0:
            run.violation("compra_abaixo_de_5", f"limit notional={float(quantity) * float(price):.4f}")
        if run.should_reject_order(attempt):
            attempt["result"] = "RECUSADA_INJETADA"
            raise PaperOrderError("[ensaio] Order would immediately trigger / service unavailable (recusa injetada)",
                                  code=-1013)
        try:
            response = super().create_order(symbol, side, type, quantity=quantity, quoteOrderQty=quoteOrderQty,
                                            price=price, expireAfterSeconds=expireAfterSeconds, **params)
        except Exception as order_error:
            attempt["result"] = f"ERRO: {order_error}"
            raise
        attempt["result"] = response.get("status")
        if side_text == "BUY":
            run.bot_bought_assets.add(base_asset)
        return response


# ============================================================================ configuração
@dataclasses.dataclass
class Scenario:
    name: str
    start: str                                    # data UTC (AAAA-MM-DD)
    days: float = 25.0
    description: str = ""
    kind: str = "historico"                       # historico | sintetico
    extras: bool = True                           # veto D1 + entrada limit (modo papel)
    initial_usdt: float = 11.0
    coins: tuple = tuple(COINS)
    order: str = "pior"
    deform: object = None                         # callable(run) aplicada no início (deformação fixa)
    on_first_position: object = None              # callable(run, coin) na 1ª posição aberta (deformação/teste)
    analyzer_factory: object = None               # fábrica pronta (logger -> analisador); tem prioridade sobre ``ia``
    ia: str = "stub"                              # stub | deterministica | lixo_deterministico | lixo_compat
    params_overrides: dict = dataclasses.field(default_factory=dict)
    fault_error_rate: float = 0.0
    fault_windows: tuple = ()
    reject_orders: object = None                  # callable(run, attempt) -> bool
    restart_after_hours: float = None             # reinicia o processo após N h com posição aberta
    max_restarts: int = 0
    audit_prefilter: bool = False                 # minera tudo e confere o pré-filtro
    params_cfg: dict = None                       # seção [profit_gain] (chave → valor) lida pelo loader REAL do bot
    goal_lock: float = None                       # trava de meta EXTERNA: equity ≥ X → vende tudo e para


class EnsaioRun:
    def __init__(self, scenario, params=None, work_dir=None, echo=False):
        self.scenario = scenario
        self.start_ms = _date_ms(scenario.start)
        self.end_ms = self.start_ms + int(scenario.days * 86_400_000)
        base_params = params or ProfitGainParams()
        if scenario.params_cfg:
            base_params = params_from_cfg_section(scenario.params_cfg, base_params)
        overrides = {"cooldown_mining_every_n_scouts": 10000}
        if not scenario.extras:
            overrides.update(limit_entry_enabled=False, fall_veto_enabled=False)
        overrides.update(scenario.params_overrides)
        self.params = dataclasses.replace(base_params, **overrides)
        self.clock = SimClock(self.start_ms / 1000.0)
        self.timeline = Timeline(scenario.coins, self.start_ms, self.end_ms)
        self.market = ReplayMarket(self.timeline, self.clock, order=scenario.order)
        if scenario.deform is not None:
            scenario.deform(self)
            self.market.rebuild()
        self.prefilter = LoosePorteiro(self.market)
        self.faults = FaultPlan(scenario.fault_error_rate, windows=scenario.fault_windows) \
            if (scenario.fault_error_rate or scenario.fault_windows) else None
        self.public = ReplayPublicClient(self.market, self.faults)
        self.wallet = PaperWallet(path=None, saldo_usdt=scenario.initial_usdt, quote=QUOTE)
        self.client = EnsaioPaperClient(self.public, self.wallet, self.clock, self)
        self.work_dir = work_dir or tempfile.mkdtemp(prefix=f"ensaio_{scenario.name}_{uuid.uuid4().hex[:5]}_",
                                                     dir=_ensure_dir(WORK_ROOT))
        self.logger = RecordingLogger(self.clock, echo=echo)
        self.journal = EventJournal(self.clock)
        self.config = types.SimpleNamespace(
            BRIDGE=QUOTE, BRIDGE_SYMBOL=QUOTE, SUPPORTED_COIN_LIST=list(scenario.coins), PAPER_MODE=True,
            STATE_DIR=self.work_dir, PAPER_AI="stub", PROFIT_GAIN_PARAMS=self.params,
            PROFIT_GAIN_EXPLICIT_KEYS=frozenset(), SCOUT_SLEEP_TIME=60,
            AI_ANALYZER_FACTORY=self._analyzer_factory())
        self.manager = types.SimpleNamespace(binance_client=self.client)
        self.patch = ModulePatch(self.clock, [strategy_module])
        self.strategy = None
        # observações
        self.violations = []
        self.order_attempts = []
        self.bot_bought_assets = set()
        self.equity_series = []          # (t, equity, em_usdt)
        self.exceptions = []
        self.restarts = []
        self.first_position_seen = False
        self.audit_misses = []
        self.scout_count = 0
        self.alarm_scouts = 0
        self.mined_coin_count = 0
        self.orphan_streak = 0
        self.registry_mismatch_streak = 0
        self.position_since = None
        self.pending_restart_check = None
        self.wall_seconds = 0.0
        self.goal_locked_at = None

    # ------------------------------------------------------------------- utilidades
    def _analyzer_factory(self):
        """Ponto de injeção da IA: ``Scenario.analyzer_factory`` (qualquer fábrica logger -> analisador com
        ``analyze_batch``/``analyze_swap``) ou um dos modos prontos em ``Scenario.ia``."""
        scenario = self.scenario
        if scenario.analyzer_factory is not None:
            return scenario.analyzer_factory
        if scenario.ia == "stub":
            return PaperStubAnalyzer
        from binance_trade_bot.models.ai_agent import offline_analyzer_factory
        if scenario.ia == "deterministica":
            return offline_analyzer_factory(decision_mode="deterministico", cache_ttl_seconds=900, clock=self.clock)
        if scenario.ia in ("lixo_deterministico", "lixo_compat"):
            from simulation.ensaio.cenarios import GarbageClient
            self.garbage_client = GarbageClient()
            mode = "deterministico" if scenario.ia == "lixo_deterministico" else "compat"
            return offline_analyzer_factory(client=self.garbage_client, decision_mode=mode,
                                            cache_ttl_seconds=0, clock=self.clock)
        raise ValueError(f"ia desconhecida: {scenario.ia}")

    def violation(self, kind, detail):
        self.violations.append({"tipo": kind, "instante": ms_to_text(self.clock() * 1000), "detalhe": detail,
                                "cenario": self.scenario.name})

    def should_reject_order(self, attempt):
        rule = self.scenario.reject_orders
        return bool(rule(self, attempt)) if rule is not None else False

    def build_strategy(self):
        strategy = strategy_module.Strategy(self.manager, None, self.logger, self.config)
        strategy.journal = self.journal
        if strategy.fall_detector is not None:
            strategy.fall_detector.clock = self.clock       # o default do FallDetector é o time.time REAL
        if not getattr(strategy.ai_agent, "is_stub", True) and self.scenario.analyzer_factory is None:
            raise RuntimeError("IA não é stub")
        return strategy

    def equity(self):
        total = self.wallet.balance(QUOTE) + self.wallet.locked(QUOTE)
        coin_value = 0.0
        for asset, quantity in self.wallet.exchange.balances.items():
            if asset != QUOTE and quantity > 0:
                try:
                    coin_value += quantity * self.market.price(f"{asset}{QUOTE}")
                except Exception:
                    pass
        return total + coin_value, coin_value

    # ------------------------------------------------------------------------ laço
    def run(self):
        wall_start = wall_time.perf_counter()
        try:
            self.strategy = self.build_strategy()
            self.strategy.initialize()
            for bar_ms in self.timeline.bar_starts():
                if self.goal_locked_at is not None:
                    break
                for minute in range(16):
                    is_base = minute in BASE_MINUTES
                    self.market.set_tick(int(bar_ms), minute)
                    offset_seconds = 1 if minute == 0 else (899 if minute == 15 else minute * 60)
                    tick_epoch = int(bar_ms) / 1000.0 + offset_seconds
                    if self.scenario.goal_lock is not None and self._goal_reached():
                        self.clock.set(tick_epoch)
                        self._lock_goal()
                        break
                    if not is_base and not self._alarm(minute) and not self._cooldown_over(tick_epoch):
                        continue
                    self.clock.set(tick_epoch)
                    self._scout(is_base)
                    if is_base:
                        self._after_base_tick()
        finally:
            self.patch.restore()
            self.wall_seconds = wall_time.perf_counter() - wall_start
        return self.report()

    def _goal_reached(self):
        """Equity a preço de venda, líquida de taxa e slippage (como a trava do objetivo_25d)."""
        net_factor = (1 - self.wallet.exchange.slippage) * (1 - self.wallet.exchange.fee_rate)
        total = self.wallet.balance(QUOTE) + self.wallet.locked(QUOTE)
        for asset, quantity in self.wallet.exchange.balances.items():
            if asset != QUOTE and quantity > 0:
                try:
                    total += quantity * self.market.price(f"{asset}{QUOTE}") * net_factor
                except Exception:
                    pass
        return total >= self.scenario.goal_lock

    def _lock_goal(self):
        """Trava de meta externa ao bot: cancela limit aberta, vende todo saldo de moeda e para o bot."""
        for order in list(self.wallet.open_orders):
            try:
                self.client.cancel_order(symbol=order["symbol"], orderId=order["orderId"])
            except Exception:
                pass
        for asset, quantity in list(self.wallet.exchange.balances.items()):
            if asset == QUOTE or quantity <= 0:
                continue
            try:
                PaperClient.create_order(self.client, symbol=f"{asset}{QUOTE}", side="SELL", type="MARKET",
                                         quantity=quantity)
            except Exception as sell_error:      # resto < 5 USDT: fica (poeira)
                self.violation("trava_meta_nao_vendeu", f"{asset}: {sell_error}")
        self.goal_locked_at = self.clock()
        equity, _coin_value = self.equity()
        self.equity_series.append((self.clock(), equity, True))

    def _alarm(self, minute):
        """Tick extra com posição aberta: cruza stop/disaster/trailing ou faz pico novo acima da ativação."""
        strategy = self.strategy
        if not strategy.in_operation or not strategy.current_operation_coin or strategy.active_buy_price <= 0:
            return False
        try:
            price = self.market.price(f"{strategy.current_operation_coin}{QUOTE}")
        except Exception:
            return False
        result_pct = (price - strategy.active_buy_price) / strategy.active_buy_price * 100
        stop_pct = strategy.active_dynamic_stop_loss if strategy.active_dynamic_stop_loss > 0 else strategy.base_stop_loss_pct
        if result_pct <= -min(stop_pct, strategy.disaster_stop_pct):
            return True
        peak = strategy.peak_profit_pct
        if peak >= strategy.trailing_activation_pct and peak - result_pct >= strategy.trailing_drop_pct:
            return True
        return result_pct >= strategy.trailing_activation_pct and result_pct > peak + 0.02

    def _cooldown_over(self, tick_epoch):
        """Fora de operação, o scout de 60 s do bot minera no 1º minuto depois do fim do cooldown da IA
        (assim a fase do scout dentro da vela de 15m anda, como no bot ao vivo)."""
        strategy = self.strategy
        return (not strategy.in_operation and not strategy.pending_limit_entry
                and tick_epoch >= strategy.ai_cooldown_until and tick_epoch >= self.clock() + 59)

    def _mining_list(self):
        strategy = self.strategy
        coins = list(self.scenario.coins)
        free_quote = self.wallet.balance(QUOTE) + self.wallet.locked(QUOTE)
        if self.scenario.audit_prefilter:
            return coins
        if not strategy.in_operation and free_quote < self.params.min_position_value:
            return coins                                   # recuperação de estado olha a lista inteira
        will_mine = strategy.in_operation or self.clock() >= strategy.ai_cooldown_until
        if not will_mine:
            return []
        return [coin_symbol for coin_symbol in coins
                if self.prefilter.may_pass(f"{coin_symbol}{QUOTE}", self.params, strategy.bollinger_std)]

    def _scout(self, is_base):
        strategy = self.strategy
        will_mine = strategy.in_operation or self.clock() >= strategy.ai_cooldown_until
        mining = self._mining_list()
        if will_mine:
            # latência da mineração REAL (11 moedas × 4 chamadas), cobrada mesmo das moedas puladas pelo
            # pré-filtro: o cooldown que o bot grava no fim do scan inclui esse tempo, como ao vivo
            self.clock.advance(MINING_LATENCY_PER_COIN_SECONDS * len(self.scenario.coins))
        self.config.SUPPORTED_COIN_LIST = mining
        self.mined_coin_count += len(mining)
        events_before = len(self.journal.events)
        self.scout_count += 1
        if not is_base:
            self.alarm_scouts += 1
        try:
            strategy.scout()
        except Exception as scout_error:   # o SafeScheduler do bot engoliria; aqui é violação
            self.exceptions.append((ms_to_text(self.clock() * 1000), repr(scout_error)))
            self.violation("excecao_nao_tratada", repr(scout_error))
        finally:
            self.config.SUPPORTED_COIN_LIST = list(self.scenario.coins)
        if self.scenario.audit_prefilter:
            self._audit(events_before)
        self._check_new_position()

    def _audit(self, events_before):
        for event_time, name, args in self.journal.events[events_before:]:
            if name == "on_candidate":
                market_symbol = f"{args[0]}{QUOTE}"
                if not self.prefilter.may_pass(market_symbol, self.params, self.strategy.bollinger_std):
                    self.audit_misses.append((ms_to_text(event_time * 1000), args[0]))

    def _check_new_position(self):
        strategy = self.strategy
        if strategy.in_operation and strategy.current_operation_coin:
            if self.position_since is None:
                self.position_since = self.clock()
            if not self.first_position_seen:
                self.first_position_seen = True
                if self.scenario.on_first_position is not None:
                    self.scenario.on_first_position(self, strategy.current_operation_coin)
                    self.market.rebuild()
                    self.prefilter.invalidate()
        else:
            self.position_since = None

    def _after_base_tick(self):
        equity, coin_value = self.equity()
        self.equity_series.append((self.clock(), equity, coin_value < 1.0))
        for asset, quantity in self.wallet.exchange.balances.items():
            if quantity < -1e-9:
                self.violation("saldo_negativo", f"{asset}={quantity}")
        if self.wallet.locked(QUOTE) < -1e-9:
            self.violation("saldo_negativo", f"reserva={self.wallet.locked(QUOTE)}")
        if self.market.lookahead_violations:
            for item in self.market.lookahead_violations:
                self.violation("lookahead", str(item))
            self.market.lookahead_violations.clear()
        self._check_state_vs_wallet()
        self._maybe_restart()

    def _check_state_vs_wallet(self):
        strategy = self.strategy
        state_path = os.path.join(self.work_dir, "profit_gain_state.json")
        try:
            with open(state_path, "r", encoding="utf-8") as handle:
                state = json.load(handle)
        except Exception:
            state = {}
        registered = state.get("operation_coin")
        held = []
        for asset, quantity in self.wallet.exchange.balances.items():
            if asset == QUOTE or quantity <= 0:
                continue
            try:
                value = quantity * self.market.price(f"{asset}{QUOTE}")
            except Exception:
                continue
            if value >= self.params.min_position_value:
                held.append(asset)
        orphan = [asset for asset in held if asset != registered]
        if orphan:
            self.orphan_streak += 1
            if self.orphan_streak == ORPHAN_TICKS:
                self.violation("estado_diverge_carteira",
                               f"carteira tem {orphan} ≥ 5 USDT mas o estado registra {registered!r} "
                               f"(in_operation={strategy.in_operation})")
        else:
            self.orphan_streak = 0
        if registered and registered not in held:
            self.registry_mismatch_streak += 1
            if self.registry_mismatch_streak == ORPHAN_TICKS:
                self.violation("estado_diverge_carteira", f"estado registra {registered} sem saldo na carteira")
        else:
            self.registry_mismatch_streak = 0
        if self.pending_restart_check is not None:
            restart_record, ticks_left = self.pending_restart_check
            if strategy.in_operation and strategy.current_operation_coin == restart_record["moeda"]:
                restart_record["retomou"] = True
                restart_record["retomou_em"] = ms_to_text(self.clock() * 1000)
                self.pending_restart_check = None
            elif ticks_left <= 1:
                still_held = restart_record["moeda"] in held
                restart_record["retomou"] = False
                if still_held:
                    self.violation("reinicio_perdeu_posicao",
                                   f"{restart_record['moeda']} segue na carteira e o bot não reassumiu após o reinício")
                self.pending_restart_check = None
            else:
                self.pending_restart_check = (restart_record, ticks_left - 1)

    def _maybe_restart(self):
        scenario = self.scenario
        strategy = self.strategy
        if scenario.restart_after_hours is None or len(self.restarts) >= scenario.max_restarts:
            return
        if not (strategy.in_operation and self.position_since is not None):
            return
        if self.clock() - self.position_since < scenario.restart_after_hours * 3600:
            return
        record = {"instante": ms_to_text(self.clock() * 1000), "moeda": strategy.current_operation_coin,
                  "preco_compra_antes": strategy.active_buy_price, "stop_antes": strategy.active_dynamic_stop_loss,
                  "pico_antes": strategy.peak_profit_pct}
        self.strategy = self.build_strategy()          # novo processo: só o estado em disco + a carteira
        record.update({"preco_compra_depois": self.strategy.active_buy_price,
                       "stop_depois": self.strategy.active_dynamic_stop_loss,
                       "pico_depois": self.strategy.peak_profit_pct})
        self.restarts.append(record)
        self.pending_restart_check = (record, 3)
        self.position_since = None

    # -------------------------------------------------------------------- relatório
    def trades(self):
        trades = []
        open_trade = None
        for event_time, name, args in self.journal.events:
            if name == "on_buy":
                open_trade = {"moeda": args[0], "entrada": event_time, "preco_entrada": float(args[1]),
                              "stop_pct": float(args[3]) if len(args) > 3 and args[3] is not None else None}
            elif name == "on_sell":
                coin_symbol, price, reason, result_pct = args[0], float(args[1]), args[2], args[3]
                response = args[4] if len(args) > 4 else None
                fill_price = price
                try:
                    fill_price = float(response["cummulativeQuoteQty"]) / float(response["executedQty"])
                except Exception:
                    pass
                trade = open_trade or {"moeda": coin_symbol, "entrada": None, "preco_entrada": None, "stop_pct": None}
                trade.update({"saida": event_time, "preco_saida_obs": price, "preco_saida_fill": fill_price,
                              "motivo": reason, "pl_bot_pct": float(result_pct) if result_pct is not None else None})
                if trade.get("preco_entrada"):
                    trade["pl_fill_pct"] = (fill_price / trade["preco_entrada"] - 1) * 100
                trades.append(trade)
                open_trade = None
        if open_trade is not None:
            open_trade["motivo"] = "ABERTA_NO_FIM"
            trades.append(open_trade)
        return trades

    def fees_usdt(self):
        total = 0.0
        for trade_row in self.wallet.trades:
            commission = float(trade_row["commission"])
            if trade_row["commissionAsset"] == QUOTE:
                total += commission
            else:
                total += commission * float(trade_row["price"])
        return total

    def report(self):
        series = self.equity_series
        initial = self.scenario.initial_usdt
        final_equity = series[-1][1] if series else initial
        touches = {}
        for target in TARGETS_USDT:
            first = next((point for point in series if point[1] >= target), None)
            touches[target] = None if first is None else {
                "instante": ms_to_text(first[0] * 1000), "dias": round((first[0] * 1000 - self.start_ms) / 86_400_000, 2)}
        peak, max_drawdown = initial, 0.0
        for _time, equity, _in_usdt in series:
            peak = max(peak, equity)
            max_drawdown = max(max_drawdown, 1 - equity / peak)
        trades = self.trades()
        closed = [trade for trade in trades if trade.get("saida")]
        for trade in closed:
            stop = trade.get("stop_pct")
            loss = trade.get("pl_fill_pct")
            if stop is not None and loss is not None and "STOP" in str(trade["motivo"]) \
                    and loss < -(stop + STOP_TOLERANCE_PP):
                self.violation("stop_estourado", f"{trade['moeda']} perdeu {loss:.2f}% com stop {stop:.2f}% "
                                                 f"(saída {ms_to_text(trade['saida'] * 1000)}, {trade['motivo']})")
            if loss is not None and loss < -(self.params.disaster_stop_pct + STOP_TOLERANCE_PP):
                self.violation("disaster_estourado", f"{trade['moeda']} perdeu {loss:.2f}%")
        if self.scenario.ia.startswith("lixo"):
            for event_time, name, args in self.journal.events:
                if name == "on_buy":
                    self.violation("ia_lixo_comprou", f"comprou {args[0]} em {ms_to_text(event_time * 1000)}")
        time_in_usdt = (sum(1 for point in series if point[2]) / len(series) * 100) if series else 100.0
        return {
            "cenario": self.scenario.name,
            "descricao": self.scenario.description,
            "tipo": self.scenario.kind,
            "extras": self.scenario.extras,
            "inicio": ms_to_text(self.start_ms, with_time=False),
            "dias": self.scenario.days,
            "saldo_inicial": initial,
            "saldo_final": round(final_equity, 4),
            "retorno_pct": round((final_equity / initial - 1) * 100, 2),
            "tocou": touches,
            "drawdown_max_pct": round(max_drawdown * 100, 2),
            "trades": len(closed),
            "trades_lista": trades,
            "taxas_usdt": round(self.fees_usdt(), 4),
            "pct_tempo_usdt": round(time_in_usdt, 1),
            "violacoes": self.violations,
            "excecoes": self.exceptions,
            "erros_logados": len(self.logger.errors),
            "amostra_erros": [(ms_to_text(moment * 1000), text[:200]) for moment, text in self.logger.errors[:8]],
            "erros_por_tipo": _error_kinds(self.logger.errors),
            "carteira_final": {asset: quantity for asset, quantity in self.wallet.exchange.balances.items() if quantity},
            "ordens_abertas_fim": [dict(order) for order in self.wallet.open_orders],
            "bot_em_operacao_fim": bool(getattr(self.strategy, "in_operation", False)),
            "reinicios": self.restarts,
            "auditoria_prefiltro_falhas": self.audit_misses,
            "falhas_injetadas": self.faults.injected if self.faults else 0,
            "ordens_recusadas_injetadas": sum(1 for attempt in self.order_attempts
                                              if attempt.get("result") == "RECUSADA_INJETADA"),
            "scouts": self.scout_count,
            "scouts_alarme": self.alarm_scouts,
            "moedas_mineradas": self.mined_coin_count,
            "chamadas_ia_entrada": sum(1 for _t, name, args in self.journal.events if name == "on_ai" and args[0] == "entrada"),
            "limit_colocadas": sum(1 for _t, name, _a in self.journal.events if name == "on_limit_placed"),
            "limit_preenchidas": sum(1 for _t, name, _a in self.journal.events if name == "on_limit_filled"),
            "vetos_queda": sum(1 for _t, name, _a in self.journal.events if name == "on_fall_veto"),
            "saidas_queda": sum(1 for _t, name, _a in self.journal.events if name == "on_fall_exit"),
            "ia": self.scenario.ia,
            "chamadas_modelo": getattr(getattr(self.strategy, "ai_agent", None), "model_calls", None),
            "compras": sum(1 for _t, name, _a in self.journal.events if name == "on_buy"),
            "trava_meta": self.scenario.goal_lock,
            "trava_acionada": None if self.goal_locked_at is None else ms_to_text(self.goal_locked_at * 1000),
            "segundos": round(self.wall_seconds, 1),
        }

    def cleanup(self):
        shutil.rmtree(self.work_dir, ignore_errors=True)


def params_from_cfg_section(section_values, base=None):
    """``ProfitGainParams`` a partir de uma seção ``[profit_gain]`` (dict), pelo MESMO loader do bot
    (``load_profit_gain_params``): faixas, booleanos e avisos iguais aos do user.cfg."""
    import configparser

    from binance_trade_bot.strategies.profit_gain_params import load_profit_gain_params
    parser = configparser.ConfigParser()
    parser["profit_gain"] = {str(key): str(value) for key, value in section_values.items()}
    warnings = []
    params = load_profit_gain_params(parser, base=base or ProfitGainParams(), warn=warnings.append)
    if warnings:
        raise ValueError(f"config rejeitada pelo loader do bot: {warnings}")
    return params


def _error_kinds(errors):
    """Erros logados agrupados (texto sem números, 70 caracteres)."""
    import collections
    import re
    counter = collections.Counter(re.sub(r"[0-9.,:+-]+", "#", text)[:70] for _moment, text in errors)
    return dict(counter.most_common(12))


def _date_ms(date_text):
    import pandas
    return int(pandas.Timestamp(date_text, tz="UTC").timestamp() * 1000)


def _ensure_dir(path):
    os.makedirs(path, exist_ok=True)
    return path


def run_scenario(scenario, params=None, echo=False, keep_dir=False):
    ensaio = EnsaioRun(scenario, params=params, echo=echo)
    try:
        return ensaio.run()
    finally:
        if not keep_dir:
            ensaio.cleanup()

