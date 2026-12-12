"""
T-137: camada determinística da IA (checklist + regra de código).

Tudo offline: cliente Gemini falso, nenhuma chave, nenhum user.cfg lido
(com cliente injetado o MarketAnalyzer não toca em arquivo).
"""
import json
import random
import types

import pytest

from binance_trade_bot.ai_validation import SENTINEL_ERROR, SENTINEL_HOLD, SENTINEL_NONE
from binance_trade_bot.models import decision_gate as gate
from binance_trade_bot.models.ai_agent import MarketAnalyzer, offline_analyzer_factory
from binance_trade_bot.strategies.profit_gain_params import ProfitGainParams


# ---------------------------------------------------------------- utilidades
class RecordingLogger:
    def __init__(self):
        self.messages = []

    def info(self, message, *args, **kwargs):
        self.messages.append(("info", message))

    def warning(self, message, *args, **kwargs):
        self.messages.append(("warning", message))

    def error(self, message, *args, **kwargs):
        self.messages.append(("error", message))


class FakeResponse:
    def __init__(self, text):
        self.text = text


class FakeModels:
    def __init__(self, owner):
        self.owner = owner

    def generate_content(self, model, contents, config=None):
        self.owner.calls.append({"model": model, "contents": contents, "config": config})
        next_reply = self.owner.replies[min(len(self.owner.calls), len(self.owner.replies)) - 1]
        if isinstance(next_reply, Exception):
            raise next_reply
        if callable(next_reply):
            return FakeResponse(next_reply(contents))
        return FakeResponse(next_reply)


class FakeGeminiClient:
    """Imita genai.Client: client.models.generate_content(...). Respostas roteirizadas."""

    def __init__(self, *replies):
        self.replies = list(replies) or [""]
        self.calls = []
        self.models = FakeModels(self)


class FakeClock:
    def __init__(self, now=1_000.0):
        self.now = now

    def __call__(self):
        return self.now


def candles_bottoming():
    """12 velas: queda e depois fundo lateral (última sem nova mínima)."""
    falling = [{"h": 10.5 - step * 0.1, "l": 10.0 - step * 0.1, "c": 10.2 - step * 0.1} for step in range(10)]
    return falling + [{"h": 9.2, "l": 8.9, "c": 9.1}, {"h": 9.3, "l": 9.0, "c": 9.25}]


def make_asset(coin, **overrides):
    asset = {
        "coin": coin,
        "current_price": 9.25,
        "bollinger_touch_timeframe": "15m + 1H",
        "volume_15m_pct": 180.123,
        "ema21_1h_distance_pct": "-2.50%",
        "change_24h_pct": "-3.21%",
        "price_action_1h_last_12": candles_bottoming(),
        "bullish_1h_candle": True,
        "bottom_rejection_1h": True,
        "macd_1h_shifting_up": True,
        "macd_histogram_1h_positive": False,
        "macd_histogram_15m_positive": True,
        "bullish_15m_micro_candle": True,
        "rsi_MACRO_4h": 35.5,
        "rsi_INTER_1h": 28.12,
        "rsi_MICRO_15m": 22.0,
        # campos que NÃO vão ao modelo (não podem mexer no hash)
        "suggested_atr_stop_loss": 5.5,
        "volume_24h_usdt": 123456.78,
        "min_24h_change_pct": "-4.00%",
    }
    asset.update(overrides)
    return asset


BATCH = [make_asset("SOL"), make_asset("ADA"), make_asset("LINK")]


def answer(status="SIM", reason="CAMPO_CONFIRMA"):
    return {"status": status, "motivo": reason}


def full_checklist(overrides=None):
    checklist = {key: answer() for key in gate.CRITERIA_KEYS}
    checklist.update(overrides or {})
    return checklist


def checklist_reply(per_coin):
    """per_coin: {moeda: overrides} -> texto JSON do checklist."""
    return json.dumps({"avaliacoes": [
        {"moeda": coin, "criterios": full_checklist(overrides)} for coin, overrides in per_coin.items()
    ]})


def make_analyzer(*replies, **options):
    client = FakeGeminiClient(*replies)
    analyzer = MarketAnalyzer(RecordingLogger(), client=client, **options)
    return analyzer, client


# ---------------------------------------------------------------- 1. config enviada
def test_config_sent_is_deterministic_with_enum_schema():
    analyzer, client = make_analyzer(checklist_reply({"ADA": {}, "LINK": {}, "SOL": {}}))
    analyzer.analyze_batch(BATCH)

    sent = client.calls[0]
    config = sent["config"]
    assert sent["model"] == gate.MODEL_NAME == "gemini-2.5-flash"
    assert config.temperature == 0
    assert config.top_k == 1
    assert config.top_p is None   # redundante e nao testado na API real: nao e enviado
    assert config.candidate_count == 1
    assert config.seed == gate.DEFAULT_SEED
    assert config.max_output_tokens == gate.DETERMINISTIC_MAX_OUTPUT_TOKENS
    assert config.thinking_config.thinking_budget == 0
    assert config.thinking_config.include_thoughts is False
    assert config.http_options.timeout == int(gate.DEFAULT_TIMEOUT_SECONDS * 1000)
    assert config.response_mime_type == "application/json"
    item_schema = config.response_schema.properties["avaliacoes"].items
    assert item_schema.properties["moeda"].enum == ["ADA", "LINK", "SOL"]
    criteria_schema = item_schema.properties["criterios"]
    assert criteria_schema.required == list(gate.CRITERIA_KEYS)
    assert criteria_schema.properties["fundo_em_exaustao"].properties["status"].enum == ["SIM", "NAO", "INCONCLUSIVO"]


def test_seed_is_configurable_and_recorded():
    analyzer, client = make_analyzer(checklist_reply({"ADA": {}, "LINK": {}, "SOL": {}}), seed=7)
    verdict = analyzer.analyze_batch(BATCH)
    assert client.calls[0]["config"].seed == 7
    assert verdict["audit"]["seed"] == 7
    assert verdict["audit"]["model"] == gate.MODEL_NAME
    assert verdict["audit"]["prompt_version"] == gate.PROMPT_VERSION


def test_compat_schema_restricts_coin_to_batch_plus_sentinels():
    analyzer, client = make_analyzer(json.dumps({"winning_coin": "HOLD", "final_confidence": 0,
                                                 "decision_summary": "x"}), decision_mode="compat")
    analyzer.analyze_swap(BATCH, "BTC", -1.234, 11.26)
    config = client.calls[0]["config"]
    assert config.temperature == 0 and config.seed == gate.DEFAULT_SEED
    assert config.response_schema.properties["winning_coin"].enum == ["ADA", "LINK", "SOL", "HOLD", "NENHUMA"]


# ---------------------------------------------------------------- 2. entrada canônica
def shuffled_keys(asset, random_generator):
    keys = list(asset.keys())
    random_generator.shuffle(keys)
    return {key: asset[key] for key in keys}


def test_permuting_coins_and_keys_gives_same_prompt_and_hash():
    analyzer, _client = make_analyzer("")
    reference = analyzer.prepare_request(BATCH, "batch")
    random_generator = random.Random(1234)
    for _round in range(20):
        permuted = [shuffled_keys(asset, random_generator) for asset in BATCH]
        random_generator.shuffle(permuted)
        request = analyzer.prepare_request(permuted, "batch")
        assert request["prompt"] == reference["prompt"]
        assert request["input_hash"] == reference["input_hash"]
    assert reference["coins"] == ["ADA", "LINK", "SOL"]


def test_noise_below_precision_and_extra_fields_do_not_change_hash():
    analyzer, _client = make_analyzer("")
    reference = analyzer.prepare_request(BATCH, "batch")["input_hash"]
    noisy = [make_asset(asset["coin"], current_price=9.2500001, rsi_INTER_1h=28.1249,
                        ema21_1h_distance_pct=-2.5, timestamp="2026-12-12T17:00:00",
                        suggested_atr_stop_loss=9.9, bollinger_touch_timeframe="1H + 15m")
             for asset in BATCH]
    assert analyzer.prepare_request(noisy, "batch")["input_hash"] == reference
    assert "2026-12-12" not in analyzer.prepare_request(noisy, "batch")["prompt"]


def test_hash_changes_with_seed_mode_and_relevant_data():
    analyzer, _client = make_analyzer("")
    base = analyzer.prepare_request(BATCH, "batch")["input_hash"]
    assert analyzer.prepare_request(BATCH, "swap")["input_hash"] != base
    other_seed, _client = make_analyzer("", seed=43)
    assert other_seed.prepare_request(BATCH, "batch")["input_hash"] != base
    compat, _client = make_analyzer("", decision_mode="compat")
    assert compat.prepare_request(BATCH, "batch")["input_hash"] != base
    changed = [make_asset("SOL", macd_1h_shifting_up=False), make_asset("ADA"), make_asset("LINK")]
    assert analyzer.prepare_request(changed, "batch")["input_hash"] != base


def test_swap_context_stays_out_of_deterministic_prompt():
    analyzer, _client = make_analyzer("")
    request_one = analyzer.prepare_request(BATCH, "swap", {"current_coin": "BTC", "drop_pct": -1.0, "locked_hours": 10.0})
    request_two = analyzer.prepare_request(BATCH, "swap", {"current_coin": "ETH", "drop_pct": -2.0, "locked_hours": 20.0})
    assert request_one["input_hash"] == request_two["input_hash"]
    assert "BTC" not in request_one["prompt"]


# ---------------------------------------------------------------- 3. regra de decisão
def test_same_checklist_gives_same_decision():
    reply = checklist_reply({"ADA": {}, "LINK": {"macd_1h_virando": answer("NAO", "CAMPO_NEGA")}, "SOL": {}})
    first, _client = make_analyzer(reply)
    second, _client = make_analyzer(reply)
    verdict_one = first.analyze_batch(BATCH)
    verdict_two = second.analyze_batch(list(reversed(BATCH)))
    for key in ("winning_coin", "final_confidence", "decision_summary", "permission", "reason_code"):
        assert verdict_one[key] == verdict_two[key]


def test_tie_breaks_by_score_then_alphabetical():
    reply = checklist_reply({"ADA": {}, "LINK": {}, "SOL": {}})
    analyzer, _client = make_analyzer(reply)
    verdict = analyzer.analyze_batch(BATCH)
    assert verdict["winning_coin"] == "ADA"          # empate 14/14 -> alfabética
    assert verdict["permission"] == gate.PERMISSION_ALLOW
    assert verdict["final_confidence"] == 100

    reply = checklist_reply({"ADA": {"candle_1h_comprador": answer("NAO", "CAMPO_NEGA")}, "LINK": {}, "SOL": {}})
    analyzer, _client = make_analyzer(reply)
    assert analyzer.analyze_batch(BATCH)["winning_coin"] == "LINK"   # maior pontuação vence


def test_required_inconclusive_denies():
    reply = checklist_reply({coin: {"fundo_em_exaustao": answer("INCONCLUSIVO", "SINAL_AMBIGUO")}
                             for coin in ("ADA", "LINK", "SOL")})
    analyzer, _client = make_analyzer(reply)
    verdict = analyzer.analyze_batch(BATCH)
    assert verdict["winning_coin"] == SENTINEL_NONE
    assert verdict["final_confidence"] == 0
    assert verdict["permission"] == gate.PERMISSION_DENY
    assert verdict["reason_code"] == gate.DECISION_NO_CANDIDATE
    assert verdict["audit"]["rows"][0]["motivo_negacao"] == "OBRIGATORIO_FUNDO_EM_EXAUSTAO_INCONCLUSIVO"


def test_momentum_group_needs_one_yes():
    no_momentum = {"macd_1h_virando": answer("NAO", "CAMPO_NEGA"), "macd_15m_acelerando": answer("NAO", "CAMPO_NEGA")}
    reply = checklist_reply({"ADA": no_momentum, "LINK": no_momentum, "SOL": no_momentum})
    analyzer, _client = make_analyzer(reply)
    verdict = analyzer.analyze_batch(BATCH)
    assert verdict["winning_coin"] == SENTINEL_NONE
    assert verdict["audit"]["rows"][0]["motivo_negacao"] == "GRUPO_MOMENTUM_SEM_SIM"


def test_guard_downgrades_yes_contradicted_by_field():
    batch = [make_asset("ADA", macd_1h_shifting_up=False, macd_histogram_15m_positive=False)]
    analyzer, _client = make_analyzer(checklist_reply({"ADA": {}}))   # modelo diz SIM em tudo
    verdict = analyzer.analyze_batch(batch)
    assert verdict["winning_coin"] == SENTINEL_NONE
    row = verdict["audit"]["rows"][0]
    assert set(row["rebaixados_pela_guarda"]) == {"macd_1h_virando", "macd_15m_acelerando"}


def test_confidence_is_derived_from_score_and_meets_strategy_thresholds():
    params = ProfitGainParams()
    assert gate.confidence_from_score(gate.minimum_allowed_score("batch"), "batch") == 90
    assert gate.confidence_from_score(gate.MAX_SCORE, "batch") == 100
    assert gate.confidence_from_score(gate.minimum_allowed_score("swap"), "swap") == 95
    for score in range(gate.minimum_allowed_score("batch"), gate.MAX_SCORE + 1):
        assert gate.confidence_from_score(score, "batch") >= params.ai_min_confidence_entry
    for score in range(gate.minimum_allowed_score("swap"), gate.MAX_SCORE + 1):
        assert gate.confidence_from_score(score, "swap") >= params.ai_min_confidence_swap


def test_swap_rule_is_stricter_than_entry():
    # passa na entrada (fundo+faca+macd15m) mas não no swap (sem macd 1h nem bollinger duplo)
    batch = [make_asset("ADA", macd_1h_shifting_up=False, bollinger_touch_timeframe="15m")]
    reply = checklist_reply({"ADA": {"macd_1h_virando": answer("NAO", "CAMPO_NEGA"),
                                     "bollinger_duplo": answer("NAO", "TOQUE_UM_TEMPO")}})
    entry, _client = make_analyzer(reply)
    entry_verdict = entry.analyze_batch(batch)
    assert entry_verdict["permission"] == gate.PERMISSION_ALLOW and entry_verdict["final_confidence"] >= 90
    swap, _client = make_analyzer(reply)
    swap_verdict = swap.analyze_swap(batch, "BTC", -1.0, 12.0)
    assert swap_verdict["winning_coin"] == SENTINEL_HOLD
    assert swap_verdict["final_confidence"] == 0

    swap_ok, _client = make_analyzer(checklist_reply({"ADA": {}}))
    approved = swap_ok.analyze_swap([make_asset("ADA")], "BTC", -1.0, 12.0)
    assert approved["winning_coin"] == "ADA" and approved["final_confidence"] >= 95


# ---------------------------------------------------------------- 4. fail-closed
GOOD_REPLY = checklist_reply({"ADA": {}, "LINK": {}, "SOL": {}})


@pytest.mark.parametrize("bad_reply, expected_fragment", [
    ("isto não é json", "JSON_QUEBRADO"),
    ("", "RESPOSTA_VAZIA"),
    (None, "RESPOSTA_VAZIA"),
    ("```json\n" + GOOD_REPLY + "\n```", "MARKDOWN_EM_VOLTA"),
    ("[]", "RAIZ_NAO_E_OBJETO"),
    (json.dumps({"avaliacoes": [], "winning_coin": "ADA"}), "CHAVES_RAIZ_INVALIDAS"),
    (checklist_reply({"ADA": {}, "LINK": {}, "DOGE": {}}), "MOEDA_FORA_DO_LOTE"),
    (checklist_reply({"ADA": {}, "LINK": {}}), "MOEDA_SEM_AVALIACAO"),
    (json.dumps({"avaliacoes": [{"moeda": "ADA", "criterios": full_checklist()}] * 2}), "MOEDA_REPETIDA"),
    (checklist_reply({"ADA": {"fundo_em_exaustao": answer("TALVEZ")}, "LINK": {}, "SOL": {}}), "STATUS_DESCONHECIDO"),
    (checklist_reply({"ADA": {"fundo_em_exaustao": answer("SIM", "ACHO_QUE_SIM")}, "LINK": {}, "SOL": {}}),
     "MOTIVO_DESCONHECIDO"),
    (checklist_reply({"ADA": {"criterio_inventado": answer()}, "LINK": {}, "SOL": {}}),
     "CRITERIOS_INCOMPLETOS_OU_EXTRAS"),
    (json.dumps({"avaliacoes": [{"moeda": "ADA"}]}), "AVALIACAO_MAL_FORMADA"),
])
def test_malformed_responses_fail_closed(bad_reply, expected_fragment):
    analyzer, _client = make_analyzer(bad_reply)
    verdict = analyzer.analyze_batch(BATCH)
    assert verdict["winning_coin"] == SENTINEL_NONE
    assert verdict["final_confidence"] == 0
    assert verdict["permission"] == gate.PERMISSION_DENY
    assert verdict["reason_code"] == gate.DECISION_INVALID_RESPONSE
    assert expected_fragment in verdict["decision_summary"]
    assert any(level == "warning" and expected_fragment in message for level, message in analyzer.logger.messages)


def test_malformed_swap_response_holds():
    analyzer, _client = make_analyzer("lixo")
    verdict = analyzer.analyze_swap(BATCH, "BTC", -1.0, 12.0)
    assert verdict["winning_coin"] == SENTINEL_HOLD
    assert verdict["final_confidence"] == 0


@pytest.mark.parametrize("failure", [TimeoutError("read timeout"), RuntimeError("503 UNAVAILABLE overloaded")])
def test_transport_failures_keep_error_503(failure):
    analyzer, _client = make_analyzer(failure)
    for verdict in (analyzer.analyze_batch(BATCH), analyzer.analyze_swap(BATCH, "BTC", -1.0, 12.0)):
        assert verdict["winning_coin"] == SENTINEL_ERROR
        assert verdict["final_confidence"] == 0
        assert verdict["permission"] == gate.PERMISSION_DENY
        assert verdict["reason_code"] == gate.DECISION_TRANSPORT_ERROR


def test_missing_client_is_error_503_without_reading_files(monkeypatch):
    analyzer = MarketAnalyzer(RecordingLogger(), client=FakeGeminiClient(""))
    analyzer.client = None
    verdict = analyzer.analyze_batch(BATCH)
    assert verdict["winning_coin"] == SENTINEL_ERROR and verdict["final_confidence"] == 0


def test_empty_batch_denies_without_calling_model():
    analyzer, client = make_analyzer(GOOD_REPLY)
    verdict = analyzer.analyze_batch([])
    assert verdict["winning_coin"] == SENTINEL_NONE and client.calls == []
    assert verdict["reason_code"] == gate.DECISION_EMPTY_BATCH


# ---------------------------------------------------------------- 5. cache
def test_cache_returns_same_verdict_without_new_call():
    clock = FakeClock()
    analyzer, client = make_analyzer(GOOD_REPLY, cache_ttl_seconds=600, clock=clock)
    first = analyzer.analyze_batch(BATCH)
    clock.now += 599
    second = analyzer.analyze_batch(list(reversed(BATCH)))
    assert len(client.calls) == 1
    assert second["audit"]["cache_hit"] is True and first["audit"]["cache_hit"] is False
    assert second["winning_coin"] == first["winning_coin"]
    assert second["decision_summary"] == first["decision_summary"]


def test_cache_expires_after_ttl_and_can_be_disabled():
    clock = FakeClock()
    analyzer, client = make_analyzer(GOOD_REPLY, cache_ttl_seconds=600, clock=clock)
    analyzer.analyze_batch(BATCH)
    clock.now += 601
    analyzer.analyze_batch(BATCH)
    assert len(client.calls) == 2

    disabled, disabled_client = make_analyzer(GOOD_REPLY, cache_ttl_seconds=0)
    disabled.analyze_batch(BATCH)
    disabled.analyze_batch(BATCH)
    assert len(disabled_client.calls) == 2


def test_cache_does_not_store_failures():
    analyzer, client = make_analyzer("lixo", TimeoutError("t"), GOOD_REPLY)
    assert analyzer.analyze_batch(BATCH)["permission"] == gate.PERMISSION_DENY
    assert analyzer.analyze_batch(BATCH)["winning_coin"] == SENTINEL_ERROR
    assert analyzer.analyze_batch(BATCH)["winning_coin"] == "ADA"
    assert analyzer.analyze_batch(BATCH)["audit"]["cache_hit"] is True
    assert len(client.calls) == 3


def test_cache_returns_isolated_copies():
    analyzer, _client = make_analyzer(GOOD_REPLY)
    first = analyzer.analyze_batch(BATCH)
    first["winning_coin"] = "ALTERADO"
    first["audit"]["rows"].clear()
    second = analyzer.analyze_batch(BATCH)
    assert second["winning_coin"] == "ADA" and second["audit"]["rows"]


# ---------------------------------------------------------------- 6. modo compat
def test_compat_mode_keeps_legacy_contract():
    reply = json.dumps({"winning_coin": "solusdt", "final_confidence": "93", "decision_summary": "parecer"})
    analyzer, client = make_analyzer(reply, decision_mode="compat")
    verdict = analyzer.analyze_batch(BATCH)
    assert verdict["winning_coin"] == "SOL"
    assert verdict["final_confidence"] == 93
    assert verdict["decision_summary"] == "parecer"
    assert verdict["permission"] == gate.PERMISSION_ALLOW
    assert verdict["audit"]["prompt_version"] == gate.COMPAT_PROMPT_VERSION
    assert "PASSO 4: VEREDITO" in client.calls[0]["contents"]


def test_compat_mode_broken_json_is_error_503_like_before():
    analyzer, _client = make_analyzer("```json {} ```", decision_mode="compat")
    verdict = analyzer.analyze_batch(BATCH)
    assert verdict["winning_coin"] == SENTINEL_ERROR and verdict["final_confidence"] == 0


def test_compat_swap_hallucination_holds():
    reply = json.dumps({"winning_coin": "DOGE", "final_confidence": 99, "decision_summary": "x"})
    analyzer, _client = make_analyzer(reply, decision_mode="compat")
    verdict = analyzer.analyze_swap(BATCH, "BTC", -1.0, 12.0)
    assert verdict["winning_coin"] == SENTINEL_HOLD and verdict["final_confidence"] == 0


def test_unknown_decision_mode_falls_back_to_deterministic():
    analyzer, _client = make_analyzer(GOOD_REPLY, decision_mode="aleatorio")
    assert analyzer.decision_mode == gate.DECISION_MODE_DETERMINISTIC


# ---------------------------------------------------------------- 7. contrato com a estratégia
@pytest.mark.parametrize("decision_mode", [gate.DECISION_MODE_DETERMINISTIC, gate.DECISION_MODE_COMPAT])
@pytest.mark.parametrize("reply", [
    GOOD_REPLY,
    checklist_reply({coin: {"sem_faca_caindo": answer("NAO", "QUEDA_ACELERANDO")} for coin in ("ADA", "LINK", "SOL")}),
    json.dumps({"winning_coin": "LINK", "final_confidence": 91, "decision_summary": "ok"}),
    "lixo",
    TimeoutError("t"),
])
def test_output_contract_matches_strategy(decision_mode, reply):
    params = ProfitGainParams()
    for mode in ("batch", "swap"):
        analyzer, _client = make_analyzer(reply, decision_mode=decision_mode)
        verdict = (analyzer.analyze_batch(BATCH) if mode == "batch"
                   else analyzer.analyze_swap(BATCH, "BTC", -1.0, 12.0))
        assert isinstance(verdict["winning_coin"], str)
        assert isinstance(verdict["final_confidence"], int) and 0 <= verdict["final_confidence"] <= 100
        assert isinstance(verdict["decision_summary"], str) and verdict["decision_summary"].splitlines()[0]
        assert verdict["winning_coin"] in {"ADA", "LINK", "SOL", SENTINEL_NONE, SENTINEL_HOLD, SENTINEL_ERROR}
        sentinel = verdict["winning_coin"] in {SENTINEL_NONE, SENTINEL_HOLD, SENTINEL_ERROR}
        if sentinel:
            assert verdict["final_confidence"] == 0
        if decision_mode == gate.DECISION_MODE_DETERMINISTIC:
            threshold = params.ai_min_confidence_swap if mode == "swap" else params.ai_min_confidence_entry
            # a estratégia compra sse (não-sentinela e confiança >= limiar) <=> PERMITIR
            strategy_buys = not sentinel and verdict["final_confidence"] >= threshold
            assert strategy_buys == (verdict["permission"] == gate.PERMISSION_ALLOW)


def test_offline_factory_plugs_into_strategy_config(make_strategy, exchange):
    from tests.conftest import FakeBinanceClient
    config = types.SimpleNamespace(BRIDGE="USDT", SUPPORTED_COIN_LIST=["BTC", "ETH"],
                                   AI_ANALYZER_FACTORY=offline_analyzer_factory(cache_ttl_seconds=0))
    strategy = make_strategy(FakeBinanceClient(exchange, {"BTCUSDT": 1.0, "ETHUSDT": 1.0}), config=config)
    assert isinstance(strategy.ai_agent, MarketAnalyzer)
    assert strategy.ai_agent.is_stub is True
    verdict = strategy.ai_agent.analyze_batch([make_asset("ADA")])
    assert verdict["winning_coin"] == "ADA" and verdict["final_confidence"] >= 90


# ---------------------------------------------------------------- 8. bônus: 100 variações equivalentes
def equivalent_text_variants(base_reply, count):
    """Mesmo conteúdo, texto diferente: ordem de chaves/moedas, indentação, espaços."""
    payload = json.loads(base_reply)
    random_generator = random.Random(2026)
    variants = []
    for variant_index in range(count):
        evaluations = list(payload["avaliacoes"])
        random_generator.shuffle(evaluations)
        reshuffled = []
        for evaluation in evaluations:
            criteria_items = list(evaluation["criterios"].items())
            random_generator.shuffle(criteria_items)
            criteria = {key: dict(reversed(list(value.items()))) if variant_index % 2 else value
                        for key, value in criteria_items}
            item = {"criterios": criteria, "moeda": evaluation["moeda"]} if variant_index % 3 else \
                {"moeda": evaluation["moeda"], "criterios": criteria}
            reshuffled.append(item)
        indent = [None, 0, 2, 4][variant_index % 4]
        text = json.dumps({"avaliacoes": reshuffled}, indent=indent, ensure_ascii=bool(variant_index % 2))
        variants.append(("\n " * (variant_index % 3)) + text + ("  \n" * (variant_index % 2)))
    return variants


def test_hundred_equivalent_variations_yield_identical_decisions():
    base_reply = checklist_reply({
        "ADA": {"candle_1h_comprador": answer("NAO", "CAMPO_NEGA")},
        "LINK": {"fundo_em_exaustao": answer("INCONCLUSIVO", "SINAL_AMBIGUO")},
        "SOL": {"rejeicao_de_fundo": answer("NAO", "CAMPO_NEGA")},
    })
    variants = equivalent_text_variants(base_reply, 100)
    assert len(set(variants)) > 50          # textos realmente diferentes
    decisions = set()
    for variant in variants:
        analyzer, _client = make_analyzer(variant, cache_ttl_seconds=0)
        verdict = analyzer.analyze_batch(BATCH)
        decisions.add((verdict["winning_coin"], verdict["final_confidence"], verdict["permission"],
                       verdict["decision_summary"]))
    assert len(decisions) == 1
    winner, confidence, permission, _summary = decisions.pop()
    assert (winner, permission) == ("ADA", gate.PERMISSION_ALLOW)   # ADA 13/14 > SOL 12/14; LINK negada
    assert confidence == gate.confidence_from_score(13, "batch")


# ---------------------------------------------------------------- 9. cliente offline do ensaio
def test_offline_client_answers_schema_and_is_reproducible():
    factory = offline_analyzer_factory(cache_ttl_seconds=0)
    falling_knife = [{"h": 10.0 - step * 0.2, "l": 9.8 - step * 0.2 - step * 0.01 * step,
                      "c": 9.85 - step * 0.2 - step * 0.01 * step} for step in range(12)]
    batch = [make_asset("ADA", price_action_1h_last_12=falling_knife), make_asset("SOL")]
    verdicts = [factory(RecordingLogger()).analyze_batch(batch) for _repeat in range(5)]
    assert {verdict["winning_coin"] for verdict in verdicts} == {"SOL"}
    ada_row = next(row for row in verdicts[0]["audit"]["rows"] if row["moeda"] == "ADA")
    assert ada_row["permitida"] is False
