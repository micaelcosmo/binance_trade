"""
Camada determinística da IA (T-137): checklist fechado + regra de código.

O LLM deixa de "escolher uma moeda com X% de confiança". Ele só preenche, por
moeda do lote, um checklist fechado de critérios objetivos (enum SIM / NAO /
INCONCLUSIVO + código de motivo de uma lista fixa). Quem decide é o código:

    PERMITIR uma moeda  <=>  todos os critérios obrigatórios do modo em SIM
                             (e, na entrada, ao menos um critério de momentum em SIM)
    vencedora           =   maior pontuação fixa; empate -> ordem alfabética
    final_confidence    =   derivada da pontuação (faixa 90..100 na entrada,
                             95..100 no swap); NEGAR -> 0

Tudo aqui é puro e sem rede: entrada canônica, hash, schema de resposta,
validação estrita (fail-closed), regra de decisão e cache por hash. O
``MarketAnalyzer`` (models/ai_agent.py) só faz a chamada ao Gemini.
"""
import copy
import hashlib
import json
import math
import time

from binance_trade_bot.ai_validation import SENTINEL_ERROR, SENTINEL_HOLD, SENTINEL_NONE

# ----------------------------------------------------------------------------
# Identidade fixa e registrada (entra no hash e no audit de cada veredito).
# ----------------------------------------------------------------------------
MODEL_NAME = "gemini-2.5-flash"
PROMPT_VERSION = "checklist-v1"           # mude ao alterar texto/critérios/regra
COMPAT_PROMPT_VERSION = "legado-confianca-v1"

DECISION_MODE_DETERMINISTIC = "deterministico"
DECISION_MODE_COMPAT = "compat"
DECISION_MODES = (DECISION_MODE_DETERMINISTIC, DECISION_MODE_COMPAT)

PERMISSION_ALLOW = "PERMITIR"
PERMISSION_DENY = "NEGAR"

# Parâmetros de geração determinística (todos existem em
# google.genai.types.GenerateContentConfig nas versões 2.3.0 e 3.1.0).
DEFAULT_SEED = 42
DEFAULT_TIMEOUT_SECONDS = 60.0
DEFAULT_CACHE_TTL_SECONDS = 900.0
DEFAULT_CACHE_MAX_ENTRIES = 256
DETERMINISTIC_TEMPERATURE = 0.0
DETERMINISTIC_TOP_P = 0.0
DETERMINISTIC_TOP_K = 1
DETERMINISTIC_CANDIDATE_COUNT = 1
DETERMINISTIC_MAX_OUTPUT_TOKENS = 8192
DETERMINISTIC_THINKING_BUDGET = 0         # gemini-2.5-flash aceita 0 = thinking desligado

# ----------------------------------------------------------------------------
# Checklist fechado. A ordem desta tupla é a ordem canônica (prompt e schema).
# weight = pontos quando o status efetivo é SIM (NAO/INCONCLUSIVO = 0).
# guard_field = campo booleano do dossiê que o código confere: o SIM do modelo
# só vale se o campo confirmar (a guarda só rebaixa, nunca promove).
# ----------------------------------------------------------------------------
CRITERIA = (
    {
        "key": "fundo_em_exaustao",
        "weight": 3,
        "origin": "PASSO 1 (price action 12h)",
        "definition": (
            "Nas 12 velas de 1h (price_action_1h_last_12, da mais antiga para a mais recente), "
            "depois da queda o preço está consolidando um fundo lateral ou absorvendo a queda: "
            "a última vela NÃO fez mínima abaixo das mínimas das 2 velas anteriores, ou fechou "
            "bem acima da própria mínima. SIM = fundo lateral/absorção; NAO = ainda derretendo."
        ),
        "guard_field": None,
    },
    {
        "key": "sem_faca_caindo",
        "weight": 3,
        "origin": "REGRA 2 (não comprar faca caindo)",
        "definition": (
            "As 3 últimas velas de 1h NÃO formam uma sequência de fechamentos e mínimas cada vez "
            "mais baixos com quedas que aumentam de tamanho. SIM = a queda perdeu força; "
            "NAO = a queda continua acelerando."
        ),
        "guard_field": None,
    },
    {
        "key": "bollinger_duplo",
        "weight": 2,
        "origin": "PASSO 2 (peso do fundo no Bollinger)",
        "definition": (
            "bollinger_touch_timeframe mostra toque na banda inferior em 15m E em 1H ao mesmo tempo. "
            "SIM = \"15m + 1H\"; NAO = só um dos tempos."
        ),
        "guard_field": "bollinger_duplo",
    },
    {
        "key": "macd_1h_virando",
        "weight": 2,
        "origin": "PASSO 3 (momentum 1h)",
        "definition": "macd_1h_shifting_up é true (histograma do MACD 1h subindo).",
        "guard_field": "macd_1h_shifting_up",
    },
    {
        "key": "macd_15m_acelerando",
        "weight": 1,
        "origin": "PASSO 3 (aceleração 15m)",
        "definition": "macd_histogram_15m_positive é true (histograma do MACD 15m positivo).",
        "guard_field": "macd_histogram_15m_positive",
    },
    {
        "key": "rejeicao_de_fundo",
        "weight": 2,
        "origin": "PASSO 3 (defesa compradora)",
        "definition": "bottom_rejection_1h é true (pavio inferior da vela de 1h > 1,5x o corpo).",
        "guard_field": "bottom_rejection_1h",
    },
    {
        "key": "candle_1h_comprador",
        "weight": 1,
        "origin": "PASSO 3 (gatilho)",
        "definition": "bullish_1h_candle é true (última vela de 1h fechou acima da abertura).",
        "guard_field": "bullish_1h_candle",
    },
)
CRITERIA_KEYS = tuple(criterion["key"] for criterion in CRITERIA)
CRITERIA_WEIGHTS = {criterion["key"]: criterion["weight"] for criterion in CRITERIA}
MAX_SCORE = sum(CRITERIA_WEIGHTS.values())

STATUS_YES = "SIM"
STATUS_NO = "NAO"
STATUS_INCONCLUSIVE = "INCONCLUSIVO"
STATUS_VALUES = (STATUS_YES, STATUS_NO, STATUS_INCONCLUSIVE)

# Lista fixa de códigos de motivo (o schema só aceita estes).
REASON_CODES = (
    "CAMPO_CONFIRMA",          # o campo booleano do dossiê confirma
    "CAMPO_NEGA",              # o campo booleano do dossiê nega
    "CONSOLIDACAO_LATERAL",    # mínimas próximas, sem nova mínima
    "ABSORCAO_COM_PAVIO",      # pavio inferior longo / fechamento acima da mínima
    "MINIMAS_DESCENDENTES",    # cada vela faz mínima mais baixa
    "QUEDA_ACELERANDO",        # quedas cada vez maiores
    "QUEDA_DESACELERANDO",     # quedas cada vez menores
    "TOQUE_15M_E_1H",
    "TOQUE_UM_TEMPO",
    "SINAL_AMBIGUO",
    "DADO_AUSENTE",
)

# Regra de decisão por modo. required = todos SIM; required_any = de cada grupo,
# ao menos um SIM. confidence_floor/ceiling = faixa da final_confidence quando PERMITIR.
DECISION_RULES = {
    "batch": {
        "required": ("fundo_em_exaustao", "sem_faca_caindo"),
        "required_any": (("macd_1h_virando", "macd_15m_acelerando"),),
        "confidence_floor": 90,
        "confidence_ceiling": 100,
        "veto_coin": SENTINEL_NONE,
    },
    "swap": {
        "required": ("fundo_em_exaustao", "sem_faca_caindo", "macd_1h_virando", "bollinger_duplo"),
        "required_any": (),
        "confidence_floor": 95,
        "confidence_ceiling": 100,
        "veto_coin": SENTINEL_HOLD,
    },
}

# Códigos de motivo da decisão (registrados em reason_code / audit).
DECISION_ALLOWED = "REGRA_PERMITIU"
DECISION_NO_CANDIDATE = "NENHUMA_PASSOU_NOS_OBRIGATORIOS"
DECISION_EMPTY_BATCH = "LOTE_VAZIO"
DECISION_INVALID_RESPONSE = "RESPOSTA_FORA_DO_SCHEMA"
DECISION_TRANSPORT_ERROR = "ERRO_DE_COMUNICACAO"
DECISION_CLIENT_MISSING = "CLIENTE_AUSENTE"


def minimum_allowed_score(mode):
    """Menor pontuação possível de uma moeda PERMITIDA no modo (base da escala de confiança)."""
    rule = DECISION_RULES[mode]
    required_points = sum(CRITERIA_WEIGHTS[key] for key in rule["required"])
    group_points = sum(
        min(CRITERIA_WEIGHTS[key] for key in group if key not in rule["required"])
        for group in rule["required_any"]
        if not any(key in rule["required"] for key in group)
    )
    return required_points + group_points


# ----------------------------------------------------------------------------
# Entrada canônica
# ----------------------------------------------------------------------------
PERCENT_DECIMALS = 2
PRICE_SIGNIFICANT_DIGITS = 6

CANONICAL_BOOLEAN_FIELDS = (
    "bullish_1h_candle",
    "bottom_rejection_1h",
    "macd_1h_shifting_up",
    "macd_histogram_1h_positive",
    "macd_histogram_15m_positive",
    "bullish_15m_micro_candle",
)
CANONICAL_PERCENT_FIELDS = (
    ("volume_15m_pct", 100.0),
    ("ema21_1h_distance_pct", 0.0),
    ("change_24h_pct", 0.0),
    ("rsi_MACRO_4h", 50.0),
    ("rsi_INTER_1h", 50.0),
    ("rsi_MICRO_15m", 50.0),
)
BOLLINGER_TIMEFRAME_ORDER = ("15m", "1H")


def _to_float(raw_value, default):
    """'+1.234%' / 1.234 / '1,5' -> float; inválido/NaN/inf -> default."""
    if isinstance(raw_value, bool):
        return default
    try:
        number = float(str(raw_value).replace("%", "").replace("+", "").replace(",", ".").strip())
    except (TypeError, ValueError):
        return default
    if math.isnan(number) or math.isinf(number):
        return default
    return number


def _round_percent(raw_value, default):
    number = round(_to_float(raw_value, default), PERCENT_DECIMALS)
    return 0.0 if number == 0 else number   # evita "-0.0" mudar o hash


def _round_price(raw_value):
    number = _to_float(raw_value, 0.0)
    if number == 0:
        return 0.0
    return float(f"{number:.{PRICE_SIGNIFICANT_DIGITS}g}")


def _to_bool(raw_value):
    """Só True literal (ou string 'true'/'1') vira True; o resto é False."""
    if isinstance(raw_value, bool):
        return raw_value
    if isinstance(raw_value, (int, float)):
        return raw_value == 1
    return str(raw_value).strip().lower() in ("true", "1")


def _canonical_bollinger(raw_value):
    tokens = {token.strip() for token in str(raw_value or "").split("+")}
    upper_tokens = {token.upper() for token in tokens}
    present = [timeframe for timeframe in BOLLINGER_TIMEFRAME_ORDER if timeframe.upper() in upper_tokens]
    return " + ".join(present) if present else "Nenhuma"


def _canonical_price_action(raw_candles):
    canonical_candles = []
    for candle in raw_candles if isinstance(raw_candles, (list, tuple)) else []:
        if not isinstance(candle, dict):
            continue
        canonical_candles.append({
            "c": _round_price(candle.get("c")),
            "h": _round_price(candle.get("h")),
            "l": _round_price(candle.get("l")),
        })
    return canonical_candles


def canonicalize_asset(asset):
    """Um ativo do dossiê -> dicionário canônico (só os campos que o modelo vê)."""
    canonical = {
        "coin": str(asset.get("coin", "")).strip().upper(),
        "current_price": _round_price(asset.get("current_price")),
        "bollinger_touch_timeframe": _canonical_bollinger(asset.get("bollinger_touch_timeframe", "15m")),
        "price_action_1h_last_12": _canonical_price_action(asset.get("price_action_1h_last_12", [])),
    }
    for field_name in CANONICAL_BOOLEAN_FIELDS:
        canonical[field_name] = _to_bool(asset.get(field_name, False))
    for field_name, default_value in CANONICAL_PERCENT_FIELDS:
        canonical[field_name] = _round_percent(asset.get(field_name, default_value), default_value)
    return canonical


def canonicalize_batch(batch_data):
    """
    Lote canônico: ativos canonicalizados, ordem alfabética por moeda, sem
    duplicatas (fica a primeira na ordem canônica), sem moeda vazia.
    """
    canonical_assets = [canonicalize_asset(asset) for asset in (batch_data or []) if isinstance(asset, dict)]
    canonical_assets = [asset for asset in canonical_assets if asset["coin"]]
    canonical_assets.sort(key=lambda asset: (asset["coin"], canonical_json(asset)))
    unique_assets = []
    seen_coins = set()
    for asset in canonical_assets:
        if asset["coin"] in seen_coins:
            continue
        seen_coins.add(asset["coin"])
        unique_assets.append(asset)
    return unique_assets


def canonical_json(value):
    """JSON canônico: chaves ordenadas, separadores fixos, UTF-8 sem escape."""
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def compute_input_hash(canonical_batch, mode, decision_mode, model_name, prompt_version, generation_fingerprint):
    """sha256 da entrada canônica + modo + modelo + versão do prompt + config de geração."""
    material = canonical_json({
        "batch": canonical_batch,
        "decision_mode": decision_mode,
        "generation": generation_fingerprint,
        "mode": mode,
        "model": model_name,
        "prompt_version": prompt_version,
    })
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


# ----------------------------------------------------------------------------
# Schema de resposta e configuração de geração
# ----------------------------------------------------------------------------
def build_checklist_schema(coins):
    """Schema (formato google.genai.types.Schema) do checklist; moeda = enum do lote."""
    criterion_schema = {
        "type": "OBJECT",
        "properties": {
            "status": {"type": "STRING", "enum": list(STATUS_VALUES)},
            "motivo": {"type": "STRING", "enum": list(REASON_CODES)},
        },
        "required": ["status", "motivo"],
        "property_ordering": ["status", "motivo"],
    }
    return {
        "type": "OBJECT",
        "properties": {
            "avaliacoes": {
                "type": "ARRAY",
                "min_items": len(coins),
                "max_items": len(coins),
                "items": {
                    "type": "OBJECT",
                    "properties": {
                        "moeda": {"type": "STRING", "enum": list(coins)},
                        "criterios": {
                            "type": "OBJECT",
                            "properties": {key: copy.deepcopy(criterion_schema) for key in CRITERIA_KEYS},
                            "required": list(CRITERIA_KEYS),
                            "property_ordering": list(CRITERIA_KEYS),
                        },
                    },
                    "required": ["moeda", "criterios"],
                    "property_ordering": ["moeda", "criterios"],
                },
            },
        },
        "required": ["avaliacoes"],
        "property_ordering": ["avaliacoes"],
    }


def build_compat_schema(coins, mode):
    """Schema do modo legado: winning_coin restrito ao lote + sentinelas de veto."""
    sentinels = [SENTINEL_HOLD, SENTINEL_NONE] if mode == "swap" else [SENTINEL_NONE]
    return {
        "type": "OBJECT",
        "properties": {
            "winning_coin": {"type": "STRING", "enum": list(coins) + sentinels},
            "final_confidence": {"type": "INTEGER", "minimum": 0, "maximum": 100},
            "decision_summary": {"type": "STRING"},
        },
        "required": ["winning_coin", "final_confidence", "decision_summary"],
        "property_ordering": ["winning_coin", "final_confidence", "decision_summary"],
    }


def generation_config_kwargs(response_schema, seed=DEFAULT_SEED, timeout_seconds=DEFAULT_TIMEOUT_SECONDS):
    """kwargs de types.GenerateContentConfig (dicionário puro, inspecionável em teste)."""
    return {
        "response_mime_type": "application/json",
        "response_schema": response_schema,
        "temperature": DETERMINISTIC_TEMPERATURE,
        "top_k": DETERMINISTIC_TOP_K,   # top_p NAO e enviado: redundante com temperature 0 + top_k 1 e nunca testado na API real
        "candidate_count": DETERMINISTIC_CANDIDATE_COUNT,
        "seed": int(seed),
        "max_output_tokens": DETERMINISTIC_MAX_OUTPUT_TOKENS,
        "thinking_config": {"thinking_budget": DETERMINISTIC_THINKING_BUDGET, "include_thoughts": False},
        "http_options": {"timeout": int(float(timeout_seconds) * 1000)},
    }


def generation_fingerprint(seed):
    """Parte da config de geração que entra no hash (timeout não muda a saída)."""
    return {
        "candidate_count": DETERMINISTIC_CANDIDATE_COUNT,
        "max_output_tokens": DETERMINISTIC_MAX_OUTPUT_TOKENS,
        "seed": int(seed),
        "temperature": DETERMINISTIC_TEMPERATURE,
        "thinking_budget": DETERMINISTIC_THINKING_BUDGET,
        "top_k": DETERMINISTIC_TOP_K,
    }


# ----------------------------------------------------------------------------
# Prompt do checklist (sem timestamps, sem dados voláteis fora do lote canônico)
# ----------------------------------------------------------------------------
def build_checklist_prompt(canonical_batch, mode):
    criteria_lines = "\n".join(
        f"- {criterion['key']}: {criterion['definition']}" for criterion in CRITERIA
    )
    reason_lines = ", ".join(REASON_CODES)
    context_line = (
        "Contexto: Tribunal de swap (troca da posição atual por uma candidata)."
        if mode == "swap"
        else "Contexto: entrada (compra) de Swing Trade curto em reversão à média."
    )
    return (
        f"Versão do prompt: {PROMPT_VERSION}\n"
        "Você é um verificador técnico. NÃO escolha moeda, NÃO dê confiança, NÃO recomende compra.\n"
        "Para CADA moeda do lote, responda o checklist abaixo olhando SOMENTE os dados da própria moeda.\n"
        f"{context_line}\n"
        "Cada critério recebe status SIM, NAO ou INCONCLUSIVO e um motivo da lista fixa.\n"
        "Use INCONCLUSIVO quando os dados não permitem afirmar SIM nem NAO; use DADO_AUSENTE se faltar o dado.\n"
        "Use CAMPO_CONFIRMA / CAMPO_NEGA quando o critério é a leitura direta de um campo true/false.\n\n"
        "=== CRITÉRIOS (nesta ordem) ===\n"
        f"{criteria_lines}\n\n"
        f"=== MOTIVOS PERMITIDOS ===\n{reason_lines}\n\n"
        "Responda SOMENTE o JSON do schema, uma avaliação por moeda, na ordem do lote.\n\n"
        "=== LOTE (JSON canônico, moedas em ordem alfabética) ===\n"
        f"{canonical_json(canonical_batch)}\n"
    )


# ----------------------------------------------------------------------------
# Validação estrita da resposta (fail-closed)
# ----------------------------------------------------------------------------
class ChecklistValidationError(ValueError):
    """Resposta do modelo fora do schema; ``code`` é o motivo registrável."""

    def __init__(self, code, detail=""):
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code
        self.detail = detail


def parse_strict_json(response_text):
    """Texto -> objeto JSON. Markdown em volta, vazio ou JSON quebrado -> erro."""
    if not isinstance(response_text, str) or not response_text.strip():
        raise ChecklistValidationError("RESPOSTA_VAZIA")
    stripped_text = response_text.strip()
    if stripped_text.startswith("```") or stripped_text.endswith("```"):
        raise ChecklistValidationError("MARKDOWN_EM_VOLTA")
    try:
        return json.loads(stripped_text)
    except (TypeError, ValueError) as parse_error:
        raise ChecklistValidationError("JSON_QUEBRADO", str(parse_error)[:200])


def validate_checklist(raw_response, coins):
    """
    Valida o checklist contra o schema e o lote. Retorna
    {moeda: {criterio: {"status", "motivo"}}} ou levanta ChecklistValidationError.
    Estrito: chave extra, chave faltando, moeda fora do lote, moeda repetida,
    moeda do lote sem avaliação ou enum desconhecido -> erro.
    """
    expected_coins = list(coins)
    if not isinstance(raw_response, dict):
        raise ChecklistValidationError("RAIZ_NAO_E_OBJETO")
    if set(raw_response.keys()) != {"avaliacoes"}:
        raise ChecklistValidationError("CHAVES_RAIZ_INVALIDAS", ",".join(sorted(map(str, raw_response.keys()))))
    evaluations = raw_response["avaliacoes"]
    if not isinstance(evaluations, list):
        raise ChecklistValidationError("AVALIACOES_NAO_E_LISTA")

    checklists = {}
    for evaluation in evaluations:
        if not isinstance(evaluation, dict) or set(evaluation.keys()) != {"moeda", "criterios"}:
            raise ChecklistValidationError("AVALIACAO_MAL_FORMADA")
        coin = evaluation["moeda"]
        if not isinstance(coin, str) or coin not in expected_coins:
            raise ChecklistValidationError("MOEDA_FORA_DO_LOTE", str(coin)[:20])
        if coin in checklists:
            raise ChecklistValidationError("MOEDA_REPETIDA", coin)
        criteria_answers = evaluation["criterios"]
        if not isinstance(criteria_answers, dict) or set(criteria_answers.keys()) != set(CRITERIA_KEYS):
            raise ChecklistValidationError("CRITERIOS_INCOMPLETOS_OU_EXTRAS", coin)
        coin_checklist = {}
        for criterion_key in CRITERIA_KEYS:
            answer = criteria_answers[criterion_key]
            if not isinstance(answer, dict) or set(answer.keys()) != {"status", "motivo"}:
                raise ChecklistValidationError("CRITERIO_MAL_FORMADO", f"{coin}.{criterion_key}")
            if answer["status"] not in STATUS_VALUES:
                raise ChecklistValidationError("STATUS_DESCONHECIDO", f"{coin}.{criterion_key}")
            if answer["motivo"] not in REASON_CODES:
                raise ChecklistValidationError("MOTIVO_DESCONHECIDO", f"{coin}.{criterion_key}")
            coin_checklist[criterion_key] = {"status": answer["status"], "motivo": answer["motivo"]}
        checklists[coin] = coin_checklist

    missing_coins = [coin for coin in expected_coins if coin not in checklists]
    if missing_coins:
        raise ChecklistValidationError("MOEDA_SEM_AVALIACAO", ",".join(missing_coins))
    return checklists


# ----------------------------------------------------------------------------
# Regra de decisão (código, não modelo)
# ----------------------------------------------------------------------------
def guard_field_value(canonical_asset, guard_field):
    if guard_field == "bollinger_duplo":
        return canonical_asset.get("bollinger_touch_timeframe") == " + ".join(BOLLINGER_TIMEFRAME_ORDER)
    return bool(canonical_asset.get(guard_field, False))


def effective_statuses(coin_checklist, canonical_asset):
    """
    Status efetivo por critério + lista de rebaixamentos da guarda de coerência:
    SIM do modelo num critério com campo booleano que diz False vira NAO.
    """
    statuses = {}
    downgrades = []
    for criterion in CRITERIA:
        status = coin_checklist[criterion["key"]]["status"]
        if (status == STATUS_YES and criterion["guard_field"]
                and not guard_field_value(canonical_asset, criterion["guard_field"])):
            status = STATUS_NO
            downgrades.append(criterion["key"])
        statuses[criterion["key"]] = status
    return statuses, downgrades


def evaluate_coin(statuses, mode):
    """(permitida, pontuação, motivo_de_negação_ou_None)."""
    rule = DECISION_RULES[mode]
    score = sum(CRITERIA_WEIGHTS[key] for key, status in statuses.items() if status == STATUS_YES)
    for required_key in rule["required"]:
        if statuses[required_key] != STATUS_YES:
            return False, score, f"OBRIGATORIO_{required_key.upper()}_{statuses[required_key]}"
    for group in rule["required_any"]:
        if not any(statuses[key] == STATUS_YES for key in group):
            return False, score, "GRUPO_MOMENTUM_SEM_SIM"
    return True, score, None


def confidence_from_score(score, mode):
    """Escala inteira e fixa: piso da regra na menor pontuação permitida, teto no máximo."""
    rule = DECISION_RULES[mode]
    floor_score = minimum_allowed_score(mode)
    span = rule["confidence_ceiling"] - rule["confidence_floor"]
    if MAX_SCORE <= floor_score:
        return rule["confidence_ceiling"]
    bounded_score = max(floor_score, min(MAX_SCORE, score))
    return rule["confidence_floor"] + (span * (bounded_score - floor_score)) // (MAX_SCORE - floor_score)


def decide(checklists, canonical_batch, mode):
    """
    Aplica a regra determinística. Retorna o veredito no contrato da estratégia
    (winning_coin / final_confidence / decision_summary) + permission/reason_code
    e o detalhamento por moeda em ``audit_rows``.
    """
    rule = DECISION_RULES[mode]
    assets_by_coin = {asset["coin"]: asset for asset in canonical_batch}
    audit_rows = []
    allowed_rows = []
    for coin in sorted(checklists):
        statuses, downgrades = effective_statuses(checklists[coin], assets_by_coin.get(coin, {}))
        allowed, score, denial_reason = evaluate_coin(statuses, mode)
        row = {
            "moeda": coin,
            "permitida": allowed,
            "pontuacao": score,
            "motivo_negacao": denial_reason,
            "status_efetivo": statuses,
            "rebaixados_pela_guarda": downgrades,
            "respostas_modelo": checklists[coin],
        }
        audit_rows.append(row)
        if allowed:
            allowed_rows.append(row)

    if allowed_rows:
        allowed_rows.sort(key=lambda row: (-row["pontuacao"], row["moeda"]))
        winner = allowed_rows[0]
        confidence = confidence_from_score(winner["pontuacao"], mode)
        headline = (
            f"PERMITIR {winner['moeda']} pela regra {PROMPT_VERSION}/{mode}: obrigatórios em SIM, "
            f"pontuação {winner['pontuacao']}/{MAX_SCORE} (confiança derivada {confidence})."
        )
        return {
            "winning_coin": winner["moeda"],
            "final_confidence": int(confidence),
            "decision_summary": headline + "\n" + _rows_summary(audit_rows),
            "permission": PERMISSION_ALLOW,
            "reason_code": DECISION_ALLOWED,
            "audit_rows": audit_rows,
        }

    headline = (
        f"NEGAR pela regra {PROMPT_VERSION}/{mode}: nenhuma moeda com todos os critérios obrigatórios em SIM."
    )
    return {
        "winning_coin": rule["veto_coin"],
        "final_confidence": 0,
        "decision_summary": headline + "\n" + _rows_summary(audit_rows),
        "permission": PERMISSION_DENY,
        "reason_code": DECISION_NO_CANDIDATE,
        "audit_rows": audit_rows,
    }


def _rows_summary(audit_rows):
    lines = []
    for row in audit_rows:
        flags = " ".join(f"{key}={row['status_efetivo'][key]}" for key in CRITERIA_KEYS)
        verdict = "OK" if row["permitida"] else row["motivo_negacao"]
        guard_note = f" guarda:{','.join(row['rebaixados_pela_guarda'])}" if row["rebaixados_pela_guarda"] else ""
        lines.append(f"{row['moeda']}: {row['pontuacao']}/{MAX_SCORE} {verdict} | {flags}{guard_note}")
    return "\n".join(lines)


def fail_closed_verdict(mode, reason_code, detail="", transport_error=False):
    """
    Veredito de segurança. Erro de transporte (timeout/503/cliente) mantém o
    código atual ERROR_503 (a estratégia tenta de novo em ai_503_retry_seconds);
    resposta fora do schema vira NENHUMA/HOLD. Nos dois casos: NEGAR, confiança 0.
    """
    rule = DECISION_RULES[mode]
    coin = SENTINEL_ERROR if transport_error else rule["veto_coin"]
    summary = f"NEGAR (fail-closed): {reason_code}"
    if detail:
        summary += f" — {detail}"
    return {
        "winning_coin": coin,
        "final_confidence": 0,
        "decision_summary": summary[:4000],
        "permission": PERMISSION_DENY,
        "reason_code": reason_code,
    }


# ----------------------------------------------------------------------------
# Cache por hash (TTL configurável, relógio injetável)
# ----------------------------------------------------------------------------
class VerdictCache:
    """Mesma entrada canônica (hash) -> mesmo veredito dentro do TTL. TTL <= 0 desliga."""

    def __init__(self, ttl_seconds=DEFAULT_CACHE_TTL_SECONDS, max_entries=DEFAULT_CACHE_MAX_ENTRIES, clock=None):
        self.ttl_seconds = float(ttl_seconds)
        self.max_entries = int(max_entries)
        self.clock = clock or time.time
        self._entries = {}

    def get(self, input_hash):
        if self.ttl_seconds <= 0:
            return None
        entry = self._entries.get(input_hash)
        if entry is None:
            return None
        stored_at, verdict = entry
        if self.clock() - stored_at > self.ttl_seconds:
            del self._entries[input_hash]
            return None
        return copy.deepcopy(verdict)

    def put(self, input_hash, verdict):
        if self.ttl_seconds <= 0:
            return
        self._entries[input_hash] = (self.clock(), copy.deepcopy(verdict))
        while len(self._entries) > self.max_entries:
            oldest_hash = min(self._entries, key=lambda stored_hash: self._entries[stored_hash][0])
            del self._entries[oldest_hash]

    def __len__(self):
        return len(self._entries)


# ----------------------------------------------------------------------------
# Cliente offline para ensaio/testes (nunca usa rede)
# ----------------------------------------------------------------------------
def offline_checklist_for_asset(canonical_asset):
    """
    Preenche o checklist só com os dados (heurística simples e documentada),
    para o ensaio rodar a camada determinística sem Gemini. NÃO é a regra de
    produção: só um respondedor reprodutível que respeita o schema.
    """
    candles = canonical_asset.get("price_action_1h_last_12") or []
    answers = {}
    if len(candles) < 3:
        answers["fundo_em_exaustao"] = {"status": STATUS_INCONCLUSIVE, "motivo": "DADO_AUSENTE"}
        answers["sem_faca_caindo"] = {"status": STATUS_INCONCLUSIVE, "motivo": "DADO_AUSENTE"}
    else:
        lows = [candle["l"] for candle in candles]
        closes = [candle["c"] for candle in candles]
        no_new_low = lows[-1] >= min(lows[-3:-1])
        absorbed = closes[-1] > lows[-1] and (closes[-1] - lows[-1]) >= 0.5 * max(candles[-1]["h"] - lows[-1], 0.0)
        if no_new_low:
            answers["fundo_em_exaustao"] = {"status": STATUS_YES, "motivo": "CONSOLIDACAO_LATERAL"}
        elif absorbed:
            answers["fundo_em_exaustao"] = {"status": STATUS_YES, "motivo": "ABSORCAO_COM_PAVIO"}
        else:
            answers["fundo_em_exaustao"] = {"status": STATUS_NO, "motivo": "MINIMAS_DESCENDENTES"}
        falling_closes = closes[-1] < closes[-2] < closes[-3]
        falling_lows = lows[-1] < lows[-2] < lows[-3]
        accelerating = (closes[-2] - closes[-1]) > (closes[-3] - closes[-2])
        if falling_closes and falling_lows and accelerating:
            answers["sem_faca_caindo"] = {"status": STATUS_NO, "motivo": "QUEDA_ACELERANDO"}
        else:
            answers["sem_faca_caindo"] = {"status": STATUS_YES, "motivo": "QUEDA_DESACELERANDO"}
    for criterion in CRITERIA:
        if criterion["guard_field"] is None:
            continue
        confirmed = guard_field_value(canonical_asset, criterion["guard_field"])
        if criterion["key"] == "bollinger_duplo":
            reason = "TOQUE_15M_E_1H" if confirmed else "TOQUE_UM_TEMPO"
        else:
            reason = "CAMPO_CONFIRMA" if confirmed else "CAMPO_NEGA"
        answers[criterion["key"]] = {"status": STATUS_YES if confirmed else STATUS_NO, "motivo": reason}
    return {key: answers[key] for key in CRITERIA_KEYS}


class _OfflineResponse:
    def __init__(self, text):
        self.text = text


class _OfflineModels:
    def __init__(self, owner):
        self._owner = owner

    def generate_content(self, model, contents, config=None):
        self._owner.calls.append({"model": model, "contents": contents, "config": config})
        batch_json = contents.split("=== LOTE", 1)[1].split("\n", 1)[1].strip() if "=== LOTE" in contents else "[]"
        canonical_batch = json.loads(batch_json)
        evaluations = [
            {"moeda": asset["coin"], "criterios": offline_checklist_for_asset(asset)}
            for asset in canonical_batch
        ]
        return _OfflineResponse(json.dumps({"avaliacoes": evaluations}))


class OfflineChecklistClient:
    """
    Imita ``genai.Client`` (só ``client.models.generate_content``) respondendo o
    checklist a partir dos próprios dados do prompt. Sem rede. Para o ensaio:
        MarketAnalyzer(logger, client=OfflineChecklistClient())
    """

    def __init__(self):
        self.calls = []
        self.models = _OfflineModels(self)
