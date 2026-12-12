import configparser
import json
import os

from google import genai
from google.genai import types

from binance_trade_bot.ai_validation import SENTINEL_ERROR, SENTINEL_HOLD, SENTINEL_NONE, normalize_verdict
from binance_trade_bot.models import decision_gate as gate

AI_GATE_SECTION = "ai_gate"


def _read_ai_gate_settings(config_path, logger):
    """Lê a seção [ai_gate] do user.cfg (opcional). Qualquer falha -> {} (padrões)."""
    settings = {}
    try:
        if not config_path or not os.path.exists(config_path):
            return settings
        config_parser = configparser.ConfigParser()
        config_parser.read(config_path)
        if not config_parser.has_section(AI_GATE_SECTION):
            return settings
        for option_name in ("decision_mode", "seed", "cache_ttl_seconds", "request_timeout_seconds"):
            if config_parser.has_option(AI_GATE_SECTION, option_name):
                settings[option_name] = config_parser.get(AI_GATE_SECTION, option_name).strip()
    except Exception as settings_error:
        logger.warning(f"Aviso: seção [{AI_GATE_SECTION}] ilegível no user.cfg, usando padrões: {settings_error}")
    return settings


class MarketAnalyzer:
    """
    Comitê de Risco e Previsão Quantitativa Institucional.
    Atua APÓS o motor matemático ter filtrado as condições absolutas.

    T-137: por padrão (decision_mode="deterministico") o Gemini só preenche um
    checklist fechado por moeda e o código decide (models/decision_gate.py).
    decision_mode="compat" mantém o pedido antigo (modelo escolhe moeda e
    confiança), também com configuração de geração determinística.

    Injeção para testes/ensaio (sem rede, sem ler user.cfg):
        MarketAnalyzer(logger, client=cliente_falso, decision_mode="compat", clock=relogio)
    """

    def __init__(self, logger, client=None, decision_mode=None, seed=None, cache_ttl_seconds=None,
                 request_timeout_seconds=None, clock=None, config_path="user.cfg"):
        self.logger = logger
        file_settings = {}

        if client is not None:
            # Cliente injetado: nada de chave, nada de user.cfg.
            self.client = client
        else:
            self.client = self._build_real_client(config_path)
            file_settings = _read_ai_gate_settings(config_path, logger)

        def pick(explicit_value, option_name, default_value, converter):
            raw_value = explicit_value if explicit_value is not None else file_settings.get(option_name, default_value)
            try:
                return converter(raw_value)
            except (TypeError, ValueError):
                self.logger.warning(f"[IA] {option_name}={raw_value!r} inválido; usando {default_value!r}.")
                return converter(default_value)

        self.decision_mode = pick(decision_mode, "decision_mode", gate.DECISION_MODE_DETERMINISTIC,
                                  lambda value: str(value).strip().lower())
        if self.decision_mode not in gate.DECISION_MODES:
            self.logger.warning(f"[IA] decision_mode={self.decision_mode!r} desconhecido; usando "
                                f"{gate.DECISION_MODE_DETERMINISTIC!r}.")
            self.decision_mode = gate.DECISION_MODE_DETERMINISTIC
        self.seed = pick(seed, "seed", gate.DEFAULT_SEED, int)
        self.request_timeout_seconds = pick(request_timeout_seconds, "request_timeout_seconds",
                                            gate.DEFAULT_TIMEOUT_SECONDS, float)
        cache_ttl = pick(cache_ttl_seconds, "cache_ttl_seconds", gate.DEFAULT_CACHE_TTL_SECONDS, float)
        self.model_name = gate.MODEL_NAME
        self.cache = gate.VerdictCache(ttl_seconds=cache_ttl, clock=clock)
        self.model_calls = 0

    def _build_real_client(self, config_path):
        # 1. Tenta pegar a chave diretamente da variável de ambiente do OS
        api_key = os.getenv("GOOGLE_API_KEY")

        # 2. Se não achou no OS, tenta ler direto do arquivo user.cfg como plano B
        if not api_key:
            try:
                config_parser = configparser.ConfigParser()
                if config_path and os.path.exists(config_path):
                    config_parser.read(config_path)
                    # Lê a chave ignorando se é maiúscula ou minúscula no arquivo
                    if config_parser.has_option("binance_user_config", "google_api_key"):
                        api_key = config_parser.get("binance_user_config", "google_api_key")
                    elif config_parser.has_option("binance_user_config", "GOOGLE_API_KEY"):
                        api_key = config_parser.get("binance_user_config", "GOOGLE_API_KEY")
            except Exception as cfg_error:
                self.logger.warning(f"Aviso: Não foi possível ler user.cfg para extrair GOOGLE_API_KEY: {cfg_error}")

        try:
            if api_key and api_key.strip():
                real_client = genai.Client(api_key=api_key.strip())
                self.logger.info("✅ Cérebro da IA (Gemini) conectado e armado para análise gráfica.")
                return real_client
            self.logger.warning("⚠️ GOOGLE_API_KEY ausente (Nem no OS, nem no user.cfg). Motor de IA operará em modo cego.")
            return None
        except Exception as init_error:
            self.logger.error(f"Erro Crítico ao inicializar Google GenAI Client: {init_error}")
            return None

    def _clean_payload_for_ai(self, batch_data):
        """ Higieniza o Dossiê para economizar tokens e focar a IA apenas em métricas preditivas """
        clean_batch = []
        for asset in batch_data:
            clean_asset = {
                "coin": asset["coin"],
                "current_price": asset["current_price"],
                "bollinger_touch_timeframe": asset.get("bollinger_touch_timeframe", "15m"),
                "volume_15m_pct": asset.get("volume_15m_pct", 100.0),
                "ema21_1h_distance_pct": asset.get("ema21_1h_distance_pct", "0%"),
                "change_24h_pct": asset.get("change_24h_pct", "0%"),
                "price_action_1h_last_12": asset.get("price_action_1h_last_12", []),
                "bullish_1h_candle": asset.get("bullish_1h_candle", False),
                "bottom_rejection_1h": asset.get("bottom_rejection_1h", False),
                "macd_1h_shifting_up": asset.get("macd_1h_shifting_up", False),
                "macd_histogram_1h_positive": asset.get("macd_histogram_1h_positive", False),
                "macd_histogram_15m_positive": asset.get("macd_histogram_15m_positive", False),
                "bullish_15m_micro_candle": asset.get("bullish_15m_micro_candle", False),
                "rsi_MACRO_4h": asset.get("rsi_MACRO_4h", 50.0),
                "rsi_INTER_1h": asset.get("rsi_INTER_1h", 50.0),
                "rsi_MICRO_15m": asset.get("rsi_MICRO_15m", 50.0)
            }
            clean_batch.append(clean_asset)
        return clean_batch

    # ------------------------------------------------------------------ API pública
    def analyze_batch(self, batch_data):
        return self._analyze(batch_data, mode="batch", swap_context=None)

    def analyze_swap(self, batch_data, current_coin, drop_pct, locked_hours):
        swap_context = {
            "current_coin": str(current_coin),
            "drop_pct": round(float(drop_pct), 2),
            "locked_hours": round(float(locked_hours), 1),
        }
        return self._analyze(batch_data, mode="swap", swap_context=swap_context)

    # ------------------------------------------------------------------ montagem
    def prepare_request(self, batch_data, mode, swap_context=None):
        """
        Tudo que vai para o modelo, sem chamar nada: lote canônico, prompt,
        schema, kwargs da config de geração e hash. Útil para teste e ensaio.
        """
        canonical_batch = gate.canonicalize_batch(batch_data)
        coins = [asset["coin"] for asset in canonical_batch]
        if self.decision_mode == gate.DECISION_MODE_COMPAT:
            prompt_version = gate.COMPAT_PROMPT_VERSION
            prompt = self._compat_prompt(canonical_batch, mode, swap_context)
            response_schema = gate.build_compat_schema(coins, mode)
            hashed_context = swap_context if mode == "swap" else None
        else:
            prompt_version = gate.PROMPT_VERSION
            prompt = gate.build_checklist_prompt(canonical_batch, mode)
            response_schema = gate.build_checklist_schema(coins)
            hashed_context = None   # o checklist não usa a posição atual: fora do prompt e do hash
        input_hash = gate.compute_input_hash(
            {"assets": canonical_batch, "swap_context": hashed_context},
            mode, self.decision_mode, self.model_name, prompt_version, gate.generation_fingerprint(self.seed),
        )
        return {
            "canonical_batch": canonical_batch,
            "coins": coins,
            "prompt": prompt,
            "prompt_version": prompt_version,
            "response_schema": response_schema,
            "config_kwargs": gate.generation_config_kwargs(response_schema, self.seed, self.request_timeout_seconds),
            "input_hash": input_hash,
        }

    def _build_sdk_config(self, config_kwargs):
        sdk_kwargs = dict(config_kwargs)
        sdk_kwargs["response_schema"] = types.Schema.model_validate(config_kwargs["response_schema"])
        return types.GenerateContentConfig(**sdk_kwargs)

    # ------------------------------------------------------------------ núcleo
    def _analyze(self, batch_data, mode, swap_context):
        if not self.client:
            verdict = gate.fail_closed_verdict(mode, gate.DECISION_CLIENT_MISSING, "API Client not initialized.",
                                               transport_error=True)
            return self._finish(verdict, None, mode, cache_hit=False)

        request = self.prepare_request(batch_data, mode, swap_context)
        if not request["coins"]:
            verdict = gate.fail_closed_verdict(mode, gate.DECISION_EMPTY_BATCH)
            return self._finish(verdict, request, mode, cache_hit=False)

        cached_verdict = self.cache.get(request["input_hash"])
        if cached_verdict is not None:
            return self._finish(cached_verdict, request, mode, cache_hit=True)

        try:
            self.model_calls += 1
            response = self.client.models.generate_content(
                model=self.model_name,
                contents=request["prompt"],
                config=self._build_sdk_config(request["config_kwargs"]),
            )
            response_text = response.text
        except Exception as call_error:
            label = "Erro na IA Swap" if mode == "swap" else "Erro na IA"
            self.logger.error(f"{label}: {call_error}")
            verdict = gate.fail_closed_verdict(mode, gate.DECISION_TRANSPORT_ERROR,
                                               f"Falha de comunicacao com API: {call_error}", transport_error=True)
            return self._finish(verdict, request, mode, cache_hit=False)

        if self.decision_mode == gate.DECISION_MODE_COMPAT:
            verdict, cacheable = self._compat_verdict(response_text, request, mode)
        else:
            verdict, cacheable = self._deterministic_verdict(response_text, request, mode)

        if cacheable:
            self.cache.put(request["input_hash"], verdict)
        return self._finish(verdict, request, mode, cache_hit=False)

    def _deterministic_verdict(self, response_text, request, mode):
        try:
            raw_response = gate.parse_strict_json(response_text)
            checklists = gate.validate_checklist(raw_response, request["coins"])
        except gate.ChecklistValidationError as validation_error:
            self.logger.warning(f"[IA] resposta fora do schema ({mode}): {validation_error}")
            verdict = gate.fail_closed_verdict(mode, gate.DECISION_INVALID_RESPONSE, str(validation_error))
            return verdict, False
        decision = gate.decide(checklists, request["canonical_batch"], mode)
        audit_rows = decision.pop("audit_rows")
        decision["audit"] = {"rows": audit_rows}
        return decision, True

    def _compat_verdict(self, response_text, request, mode):
        try:
            raw_response = json.loads(response_text)
        except Exception as parse_error:
            # comportamento legado: JSON quebrado -> ERROR_503
            self.logger.error(f"Erro na IA: {parse_error}")
            verdict = gate.fail_closed_verdict(mode, gate.DECISION_INVALID_RESPONSE,
                                               f"Falha de comunicacao com API: {parse_error}", transport_error=True)
            return verdict, False
        verdict = normalize_verdict(raw_response, request["coins"], mode=mode, audit=self.logger.warning)
        floor = gate.DECISION_RULES[mode]["confidence_floor"]
        allowed = (verdict["winning_coin"] not in (SENTINEL_NONE, SENTINEL_HOLD, SENTINEL_ERROR)
                   and verdict["final_confidence"] >= floor)
        verdict["permission"] = gate.PERMISSION_ALLOW if allowed else gate.PERMISSION_DENY
        verdict["reason_code"] = "COMPAT_CONFIANCA_DO_MODELO"
        return verdict, verdict["winning_coin"] != SENTINEL_ERROR

    def _finish(self, verdict, request, mode, cache_hit):
        audit = dict(verdict.get("audit") or {})
        audit.update({
            "mode": mode,
            "decision_mode": self.decision_mode,
            "model": self.model_name,
            "prompt_version": request["prompt_version"] if request else None,
            "input_hash": request["input_hash"] if request else None,
            "seed": self.seed,
            "cache_hit": cache_hit,
        })
        verdict["audit"] = audit
        short_hash = (audit["input_hash"] or "-")[:12]
        self.logger.info(f"[IA] {mode}/{self.decision_mode} hash={short_hash} cache={'sim' if cache_hit else 'nao'} "
                         f"-> {verdict.get('permission')} {verdict['winning_coin']} ({verdict['final_confidence']}) "
                         f"motivo={verdict.get('reason_code')}")
        return verdict

    # ------------------------------------------------------------------ prompts legados (modo compat)
    def _compat_prompt(self, canonical_batch, mode, swap_context):
        batch_json = json.dumps(canonical_batch, indent=2, sort_keys=True, ensure_ascii=False)
        if mode == "swap":
            return self._compat_swap_prompt(batch_json, swap_context["current_coin"], swap_context["drop_pct"],
                                            swap_context["locked_hours"])
        return self._compat_batch_prompt(batch_json)

    @staticmethod
    def _compat_batch_prompt(batch_json):
        return f"""
        Você é um Analista Quantitativo Institucional Sênior avaliando um lote de criptomoedas para Swing Trade curto.
        As moedas deste JSON já passaram por um rigoroso filtro algorítmico.
        Assuma como FATO que TODAS as moedas apresentadas possuem liquidez suficiente (Volume), queda esticada (EMA) e toque extremo em fundo (Bollinger).

        === REGRAS INQUEBRÁVEIS ===
        REGRA 1: PROIBIÇÃO DE VETO MATEMÁTICO: Não rejeite moedas alegando regras matemáticas primárias (ex: falta de liquidez ou distância de EMA). Seu foco é a Previsão Analítica (Predictive Analytics).
        REGRA 2: FOCO NA REVERSÃO: Você busca uma estrutura com "Exaustão Vendedora" confirmada e iminente repique de alta para atingir +2.00% em 14h. Não compre facas caindo sem freio.
        REGRA 3: EXIGÊNCIA DE CONFIANÇA: Para aprovar uma compra, a "final_confidence" DEVE ser maior ou igual a 90. Se o risco for alto demais, o vencedor DEVE ser "NENHUMA".

        === PASSOS DE EXECUÇÃO ===
        PASSO 1: CONTEXTO MACRO (Price Action 12h)
        Analise o array `price_action_1h_last_12`. A moeda está consolidando um fundo lateral após a queda, ou os candles continuam derretendo agressivamente? Priorize a absorção de queda.

        PASSO 2: O PESO DO FUNDO (Bollinger Context)
        Avalie o `bollinger_touch_timeframe`. Se a moeda furou as bandas de "15m + 1H" simultaneamente, a probabilidade de um repique violento é exponencialmente maior do que apenas "15m".

        PASSO 3: MOMENTUM E GATILHO (MACD e Absorção)
        Verifique a confluência de momentum: O MACD de 1H está virando para cima (`macd_1h_shifting_up`)? O MACD 15m está apontando aceleração (`macd_histogram_15m_positive`)? Há defesa compradora (`bottom_rejection_1h`)?

        PASSO 4: VEREDITO
        Cruze as informações dos Passos 1, 2 e 3. Escolha a única moeda com a estrutura mais explosiva para o repique, ou declare "NENHUMA".

        Retorne ESTRITAMENTE o formato JSON nativo, sem marcações markdown de bloco de código:
        {{
            "winning_coin": "TICKER_AQUI",
            "final_confidence": 0 a 100,
            "decision_summary": "Seu parecer analítico justificando a previsão através do Price Action, Momentum e Contexto de Fundo."
        }}

        DADOS DO LOTE (Higienizado e Pré-Filtrado):
        {batch_json}
        """

    @staticmethod
    def _compat_swap_prompt(batch_json, current_coin, drop_pct, locked_hours):
        return f"""
        Você é o Tribunal de Risco Institucional avaliando um SWAP de Reversão de Média.
        A operação atual ({current_coin}) está presa em carteira há {locked_hours:.1f}h acumulando um rebaixamento de {drop_pct:.2f}%.
        As moedas candidatas no JSON já foram validadas pelo motor matemático e possuem liquidez, extensão e toque no fundo do Bollinger adequados.

        === REGRAS DO TRIBUNAL ===
        REGRA 1: MIGRAÇÃO DE EXTREMO RISCO: Você só deve aprovar a troca se a candidata tiver uma configuração de reversão inegavelmente superior à operação atual.
        REGRA 2: CONFIANÇA MÁXIMA: A "final_confidence" na candidata DEVE ser MAIOR OU IGUAL a 95 para justificar a realização do prejuízo atual de {drop_pct:.2f}%. Caso contrário, a decisão é "HOLD".

        === PASSOS DE EXECUÇÃO ===
        PASSO 1: AVALIAR ESTRUTURA MACRO: Analise o `price_action_1h_last_12` da candidata. Ela formou um fundo sólido em exaustão?
        PASSO 2: PESO DO BOLLINGER: Priorize candidatas cujo `bollinger_touch_timeframe` seja forte (ex: "15m + 1H").
        PASSO 3: MOMENTUM: Confirme se a aceleração (`macd_1h_shifting_up`, `macd_histogram_15m_positive`) suporta uma retomada rápida.

        Retorne ESTRITAMENTE o JSON nativo, sem marcações markdown:
        {{
            "winning_coin": "TICKER_OU_HOLD",
            "final_confidence": 0 a 100,
            "decision_summary": "Justificativa preditiva cruzando Price Action e Momentum para validar o swap ou manter a operação."
        }}

        DADOS DO LOTE CANDIDATO:
        {batch_json}
        """


def offline_analyzer_factory(client=None, **analyzer_options):
    """
    Fábrica para ``config.AI_ANALYZER_FACTORY`` no ensaio: MarketAnalyzer real
    (canônico + schema + regra + cache) sobre um cliente sem rede
    (padrão: gate.OfflineChecklistClient). Marca ``is_stub=True`` para o
    runtime do papel aceitar (nenhum genai.Client é criado).
    """
    def factory(logger):
        analyzer = MarketAnalyzer(logger, client=client or gate.OfflineChecklistClient(), **analyzer_options)
        analyzer.is_stub = True
        return analyzer
    return factory
