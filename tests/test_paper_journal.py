"""Testes do stub de IA e do diário do modo papel (T-062/T-063) — offline.

Inclui um ciclo completo da profit_gain REAL sobre o PaperClient: varredura →
Porteiro → gate SMA200 → IA stub → compra simulada → stop ATR → venda,
validando o diário contra o contrato da UNIT-013.
"""
import json
import os
import socket
import time
import types

import pytest

from binance_trade_bot.paper.ai_stub import STUB_ENTRY_CONFIDENCE, PaperStubAnalyzer, pick_most_stretched
from binance_trade_bot.paper.client import PaperClient, PaperWallet
from binance_trade_bot.paper.journal import EVENT_TYPES, PaperJournal, sell_reason_code
from tests.conftest import daily_klines

_LOOPBACK = ("127.0.0.1", "::1", "localhost")


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    real_connect = socket.socket.connect

    def _guarded_connect(self, address, *args, **kwargs):
        host = address[0] if isinstance(address, tuple) else address
        if host in _LOOPBACK:
            return real_connect(self, address, *args, **kwargs)
        raise AssertionError(f"teste do modo papel tentou acessar a rede: {address}")

    monkeypatch.setattr(socket.socket, "connect", _guarded_connect)


# ------------------------------------------------------------------ contrato
NUM = (int, float)
ESTADO_SCHEMA = {
    "modo": str, "ia": str, "iniciadoEm": str, "atualizadoEm": str, "heartbeatEpoch": float,
    "pid": int, "saldoInicialUSDT": float, "usdt": NUM, "equity": NUM, "pnlPct": NUM,
    "trades": int, "ganhos": int, "perdas": int, "ciclos": int,
    "posicao": (dict, type(None)), "ultimoScan": (dict, type(None)), "funil": dict,
    "entradaLimit": dict,                                   # D-210 (T-131)
    "vetoQueda": dict,                                      # D-021 (T-134)
}
VETO_QUEDA_SCHEMA = {"ligado": bool, "fracaoAbaixoEma": (float, int, type(None)), "moedasAvaliadas": int,
                     "limiteFracao": float, "emaHoras": int, "esperaHoras": int, "ativoAte": (str, type(None)),
                     "entradasVetadas": int, "saidasAntecipadas": int, "atualizadoEm": (str, type(None))}
ENTRADA_LIMIT_SCHEMA = {"colocadas": int, "preenchidas": int, "expiradas": int,
                        "taxaPreenchimentoPct": (float, int, type(None)),
                        "tempoMedioAteFillSeg": (float, int, type(None)), "pendente": (dict, type(None))}
POSICAO_SCHEMA = {"moeda": str, "simbolo": str, "qtd": NUM, "precoCompra": NUM, "precoAtual": NUM,
                  "alvo": NUM, "stop": NUM, "disaster": NUM, "pico": NUM, "plPct": NUM, "desdeEpoch": NUM}
SCAN_SCHEMA = {"epoch": NUM, "moedas": int, "candidatas": int, "bloqueadasRegime": int,
               "enviadasIA": int, "aprovadasIA": int, "resultado": str}
FUNIL_SCHEMA = {k: int for k in ("varridas", "candidatas", "bloqueadasRegime", "enviadasIA",
                                 "aprovadasIA", "compras", "vendas")}
EVENTO_SCHEMA = {"hora": str, "epoch": NUM, "tipo": str, "moeda": (str, type(None)),
                 "preco": (float, int, type(None)), "detalhe": str, "motivo": (str, type(None)),
                 "plPct": (float, int, type(None))}
EQUITY_SCHEMA = {"epoch": NUM, "equity": NUM, "usdt": NUM, "posicao": NUM}
PRECOS_SCHEMA = {"epoch": NUM, "moeda": str, "preco": NUM, "alvo": NUM, "stop": NUM}


def check_veto_queda(veto):
    """Contrato do bloco vetoQueda (D-021): chaves exatas; ``ligado`` é bool."""
    assert set(veto) == set(VETO_QUEDA_SCHEMA), sorted(veto)
    for key, expected_type in VETO_QUEDA_SCHEMA.items():
        assert isinstance(veto[key], expected_type), f"vetoQueda.{key}={veto[key]!r}"
        if expected_type is not bool:
            assert not isinstance(veto[key], bool), f"vetoQueda.{key}={veto[key]!r}"


def check_schema(row, schema, where):
    assert set(row) == set(schema), f"{where}: chaves {sorted(row)} != {sorted(schema)}"
    for key, typ in schema.items():
        assert isinstance(row[key], typ) and not isinstance(row[key], bool), f"{where}.{key}={row[key]!r}"


def read_jsonl(path):
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def check_estado(path):
    with open(path, encoding="utf-8") as fh:
        estado = json.load(fh)
    check_schema(estado, ESTADO_SCHEMA, "estado")
    assert estado["modo"] == "papel" and estado["ia"] == "stub"
    check_schema(estado["funil"], FUNIL_SCHEMA, "funil")
    check_schema(estado["entradaLimit"], ENTRADA_LIMIT_SCHEMA, "entradaLimit")
    check_veto_queda(estado["vetoQueda"])
    if estado["posicao"] is not None:
        check_schema(estado["posicao"], POSICAO_SCHEMA, "posicao")
    if estado["ultimoScan"] is not None:
        check_schema(estado["ultimoScan"], SCAN_SCHEMA, "ultimoScan")
    return estado


# ------------------------------------------------------------------- stub IA
def _asset(coin, ema, change="-3.00%"):
    return {"coin": coin, "current_price": 1.0, "ema21_1h_distance_pct": ema, "change_24h_pct": change}


def test_stub_picks_most_stretched_with_confidence_92():
    stub = PaperStubAnalyzer()
    verdict = stub.analyze_batch([_asset("ETH", "-1.50%"), _asset("SOL", "-4.20%"), _asset("ADA", "-2.00%")])
    assert verdict == {"winning_coin": "SOL", "final_confidence": STUB_ENTRY_CONFIDENCE,
                       "decision_summary": verdict["decision_summary"]}
    assert STUB_ENTRY_CONFIDENCE == 92
    # desempate: menor variação 24h, depois alfabética
    assert pick_most_stretched([_asset("B", "-2%", "-1%"), _asset("A", "-2%", "-5%")])["coin"] == "A"
    assert pick_most_stretched([_asset("B", "-2%", "-1%"), _asset("A", "-2%", "-1%")])["coin"] == "A"
    assert stub.analyze_batch([])["winning_coin"] == "NENHUMA"


def test_stub_swap_always_hold():
    verdict = PaperStubAnalyzer().analyze_swap([_asset("ETH", "-9%")], "SOL", -1.0, 12.0)
    assert verdict["winning_coin"] == "HOLD" and verdict["final_confidence"] == 0


def test_stub_never_touches_gemini(monkeypatch):
    from google import genai

    def _boom(*a, **k):
        raise AssertionError("Gemini não pode ser instanciado em papel")

    monkeypatch.setattr(genai, "Client", _boom)
    stub = PaperStubAnalyzer()
    assert stub.client is None
    stub.analyze_batch([_asset("ETH", "-2%")])
    stub.analyze_swap([_asset("ETH", "-2%")], "SOL", -1.0, 12.0)


def test_paper_runtime_injects_stub_into_loaded_strategy(monkeypatch, work_dir):
    """Usa o MESMO carregador do motor (get_strategy → módulo novo via importlib)."""
    from google import genai

    from binance_trade_bot.paper import runtime
    from binance_trade_bot.strategies import get_strategy

    def _boom(*a, **k):
        raise AssertionError("Gemini não pode ser instanciado em papel")

    monkeypatch.setattr(genai, "Client", _boom)
    log = types.SimpleNamespace(info=lambda *a, **k: None, warning=lambda *a, **k: None,
                                error=lambda *a, **k: None)
    config = types.SimpleNamespace(STRATEGY="profit_gain", PAPER_AI="stub", STATE_DIR=os.path.join("data", "paper"),
                                   BRIDGE="USDT", SUPPORTED_COIN_LIST=["ETH"])
    assert runtime.prepare(config, log) == "stub"
    assert config.AI_ANALYZER_FACTORY is PaperStubAnalyzer

    client = PaperClient(FakePublic({}, {}), PaperWallet(os.path.join("data", "paper", "carteira.json")))
    manager = types.SimpleNamespace(binance_client=client)
    trader = get_strategy("profit_gain")(manager, None, log, config)
    assert isinstance(trader.ai_agent, PaperStubAnalyzer)
    journal = runtime.attach_journal(trader, manager, config, "stub")
    assert trader.journal is journal

    trader.ai_agent = object()           # IA real (ou qualquer não-stub) → aborta
    with pytest.raises(runtime.PaperSetupError):
        runtime.attach_journal(trader, manager, config, "stub")
    with pytest.raises(runtime.PaperSetupError):
        runtime.prepare(types.SimpleNamespace(STRATEGY="profit_gain", PAPER_AI="gemini", STATE_DIR=""), log)
    with pytest.raises(runtime.PaperSetupError):
        runtime.prepare(types.SimpleNamespace(STRATEGY="default", PAPER_AI="stub", STATE_DIR=""), log)


def test_sell_reason_codes():
    assert sell_reason_code("TAKE_PROFIT") == "trailing"
    assert sell_reason_code("STOP_LOSS_DINAMICO") == "stop_atr"
    assert sell_reason_code("STOP_DESASTRE") == "disaster"
    assert sell_reason_code("FORCADA") == "forcada"
    assert sell_reason_code("SWAP") == "swap"


# ------------------------------------------------------------ ciclo completo
class FakePublic:
    def __init__(self, prices, daily):
        self.prices = dict(prices)
        self.daily = daily

    def get_symbol_ticker(self, symbol=None):
        if symbol is None:
            return [{"symbol": s, "price": str(p)} for s, p in self.prices.items()]
        return {"symbol": symbol, "price": str(self.prices[symbol])}

    def get_ticker(self, symbol=None):
        p = self.prices[symbol]
        return {"symbol": symbol, "lastPrice": str(p), "priceChangePercent": "-3.0",
                "openPrice": str(p), "lowPrice": str(p), "quoteVolume": "1000000"}

    def get_klines(self, symbol, interval, limit):
        if interval == "1d":
            return self.daily[symbol][-limit:]
        p = self.prices[symbol]
        return [[i, str(p), str(p), str(p), str(p), "1", i + 1, "0", 1, "0", "0", "0"] for i in range(limit)]

    def get_symbol_info(self, symbol):
        return {"symbol": symbol, "baseAssetPrecision": 8,
                "filters": [{"filterType": "PRICE_FILTER", "tickSize": "0.01"},
                            {"filterType": "LOT_SIZE", "stepSize": "0.0001"}]}


def _payload(coin, price, ema, porteiro=True):
    """Dossiê sintético no formato de get_enriched_data (passa ou não no Porteiro)."""
    return {
        "coin": coin, "current_price": price,
        "change_24h_pct": "-3.00%", "min_24h_change_pct": "-6.00%", "required_atr_bottom_pct": "-4.00%",
        "touched_lower_band_1h": porteiro, "touched_lower_band_15m": False,
        "volume_15m_above_avg": True, "ema21_1h_distance_pct": ema,
        "bollinger_touch_timeframe": "1H" if porteiro else "Nenhuma",
        "suggested_atr_stop_loss": 5.0,
    }


def test_full_cycle_writes_contract_journal(make_strategy, work_dir, monkeypatch):
    import binance_trade_bot.strategies.profit_gain_strategy as pg

    monkeypatch.setattr(pg, "MarketAnalyzer", PaperStubAnalyzer)
    now_ms = int(time.time() * 1000)
    up = daily_klines([100 + i for i in range(205)], now_ms - 1000)       # acima da SMA200
    down = daily_klines([400 - i for i in range(205)], now_ms - 1000)     # abaixo da SMA200
    prices = {"BTCUSDT": 50000.0, "ETHUSDT": 100.0, "SOLUSDT": 20.0, "ADAUSDT": 0.5}
    public = FakePublic(prices, {"ETHUSDT": up, "SOLUSDT": down, "ADAUSDT": up, "BTCUSDT": up})

    paper_dir = os.path.join("data", "paper")
    wallet = PaperWallet(os.path.join(paper_dir, "carteira.json"), saldo_usdt=1000.0)
    client = PaperClient(public, wallet)
    config = types.SimpleNamespace(BRIDGE="USDT", SUPPORTED_COIN_LIST=["BTC", "ETH", "SOL", "ADA"],
                                   STATE_DIR=paper_dir)
    strategy = make_strategy(client, config=config)
    journal = PaperJournal(client, base_dir=paper_dir, ia_mode="stub")
    strategy.journal = journal

    payloads = {"BTCUSDT": _payload("BTC", 50000.0, "+0.50%", porteiro=False),
                "ETHUSDT": _payload("ETH", 100.0, "-2.50%"),
                "SOLUSDT": _payload("SOL", 20.0, "-6.00%"),     # mais esticada, mas barrada pelo regime
                "ADAUSDT": _payload("ADA", 0.5, "-1.50%")}
    monkeypatch.setattr(strategy, "get_enriched_data", lambda symbol: (dict(payloads[symbol]), False))

    journal.start(strategy)
    strategy.scout()                                       # ciclo 1: compra ETH

    estado = check_estado(os.path.join(paper_dir, "estado.json"))
    assert estado["ultimoScan"]["moedas"] == 4
    assert estado["ultimoScan"]["candidatas"] == 3
    assert estado["ultimoScan"]["bloqueadasRegime"] == 1
    assert estado["ultimoScan"]["enviadasIA"] == 2
    assert estado["ultimoScan"]["aprovadasIA"] == 1
    assert estado["funil"]["compras"] == 1 and estado["funil"]["vendas"] == 0
    assert estado["ciclos"] == 1
    pos = estado["posicao"]
    assert pos["moeda"] == "ETH" and pos["simbolo"] == "ETHUSDT"
    assert pos["precoCompra"] == pytest.approx(100.0 * 1.0005)
    assert pos["stop"] == pytest.approx(pos["precoCompra"] * 0.95)
    assert pos["disaster"] == pytest.approx(pos["precoCompra"] * (1 - strategy.disaster_stop_pct / 100))
    assert pos["qtd"] > 0 and wallet.balance("USDT") < 20
    assert 990 < estado["equity"] < 1000

    # estado do motor em data/paper, nunca no cwd (não sobrescreve o modo real)
    assert os.path.exists(os.path.join(paper_dir, "bot_status.json"))
    assert os.path.exists(os.path.join(paper_dir, "profit_gain_state.json"))
    assert not os.path.exists("bot_status.json") and not os.path.exists("profit_gain_state.json")

    # ciclo 2: ETH cai 10% → stop ATR (5%) vende
    public.prices["ETHUSDT"] = 90.0
    strategy.scout()
    estado = check_estado(os.path.join(paper_dir, "estado.json"))
    assert estado["posicao"] is None
    assert estado["funil"]["vendas"] == 1 and estado["perdas"] == 1 and estado["trades"] == 1
    assert estado["ciclos"] == 2
    assert estado["equity"] == pytest.approx(wallet.balance("USDT") + wallet.balance("ETH") * 90.0)
    assert estado["pnlPct"] < 0

    journal.stop(strategy)

    eventos = read_jsonl(os.path.join(paper_dir, "eventos.jsonl"))
    for i, ev in enumerate(eventos):
        check_schema(ev, EVENTO_SCHEMA, f"evento[{i}]")
        assert ev["tipo"] in EVENT_TYPES and len(ev["detalhe"]) <= 200
    tipos = [e["tipo"] for e in eventos]
    assert tipos[0] == "inicio" and tipos[-1] == "fim"
    for tipo in ("scan", "candidata", "regime", "ia", "compra", "venda"):
        assert tipo in tipos, tipo
    venda = next(e for e in eventos if e["tipo"] == "venda")
    assert venda["motivo"] == "stop_atr" and venda["moeda"] == "ETH" and venda["plPct"] < -5
    assert venda["preco"] == pytest.approx(90.0 * (1 - 0.0005))
    regime = next(e for e in eventos if e["tipo"] == "regime")
    assert regime["moeda"] == "SOL"

    equity = read_jsonl(os.path.join(paper_dir, "equity.jsonl"))
    assert len(equity) == 2
    for row in equity:
        check_schema(row, EQUITY_SCHEMA, "equity")
    precos = read_jsonl(os.path.join(paper_dir, "precos.jsonl"))
    assert len(precos) == 1                                 # só o ciclo com posição aberta
    check_schema(precos[0], PRECOS_SCHEMA, "precos")
    assert precos[0]["moeda"] == "ETH"


def test_counters_reset_each_process_but_wallet_and_history_persist(work_dir):
    """D-502: funil/ciclos zerados a cada processo; carteira, trades e eventos ficam."""
    paper_dir = os.path.join("data", "paper")
    wallet_path = os.path.join(paper_dir, "carteira.json")
    wallet = PaperWallet(wallet_path, saldo_usdt=1000.0)
    client = PaperClient(FakePublic({"ETHUSDT": 100.0}, {}), wallet)
    client.create_order(symbol="ETHUSDT", side="BUY", type="MARKET", quoteOrderQty="300")
    first_journal = PaperJournal(client, base_dir=paper_dir)
    first_journal.begin_cycle()
    first_journal.on_scanned("ETH")
    first_journal.on_candidate("ETH", 1.0)
    first_journal.end_cycle(None)
    estado = check_estado(os.path.join(paper_dir, "estado.json"))
    assert estado["posicao"] is None and estado["ultimoScan"]["resultado"]
    assert estado["ciclos"] == 1 and estado["funil"]["varridas"] == 1
    events_before = read_jsonl(os.path.join(paper_dir, "eventos.jsonl"))

    reborn_wallet = PaperWallet(wallet_path, saldo_usdt=15.0)            # novo processo
    second_journal = PaperJournal(PaperClient(FakePublic({"ETHUSDT": 100.0}, {}), reborn_wallet), base_dir=paper_dir)
    assert second_journal.ciclos == 0
    assert second_journal.funil == {key: 0 for key in FUNIL_SCHEMA}
    assert second_journal.ultimo_scan == estado["ultimoScan"]          # resto do estado mantido
    assert reborn_wallet.balance("USDT") == pytest.approx(wallet.balance("USDT"))
    assert reborn_wallet.balance("ETH") == pytest.approx(wallet.balance("ETH"))
    assert len(reborn_wallet.trades) == 1
    second_journal.write_state(None)
    estado = check_estado(os.path.join(paper_dir, "estado.json"))
    assert estado["ciclos"] == 0 and estado["funil"]["varridas"] == 0
    assert read_jsonl(os.path.join(paper_dir, "eventos.jsonl")) == events_before


def test_journal_failure_never_breaks_strategy(make_strategy, work_dir):
    class Broken:
        def __getattr__(self, name):
            def _fail(*a, **k):
                raise RuntimeError("diário quebrado")
            return _fail

    from tests.conftest import FakeBinanceClient
    from simulation.mock_exchange import MockExchange

    client = FakeBinanceClient(MockExchange.with_balance(1000.0), {"BTCUSDT": 1.0, "ETHUSDT": 1.0, "SOLUSDT": 1.0})
    strategy = make_strategy(client)
    strategy.journal = Broken()
    strategy.scout()        # não levanta


# ------------------------------------------- saldo pequeno (15 USDT, D-405)
def test_default_paper_balance_is_15_usdt(monkeypatch, work_dir):
    from binance_trade_bot.config import Config
    from binance_trade_bot.paper import DEFAULT_PAPER_SALDO_USDT

    monkeypatch.setenv("PAPER", "1")
    monkeypatch.delenv("PAPER_SALDO_USDT", raising=False)
    assert DEFAULT_PAPER_SALDO_USDT == 15.0
    assert Config().PAPER_SALDO_USDT == 15.0
    assert PaperWallet(os.path.join("data", "paper", "c.json")).balance("USDT") == 15.0


def test_default_balance_only_applies_when_creating_wallet(work_dir):
    wallet_path = os.path.join("data", "paper", "carteira.json")
    old_wallet = PaperWallet(wallet_path, saldo_usdt=11.0)
    old_wallet.save()
    reloaded = PaperWallet(wallet_path)                                   # padrão novo (15) ignorado
    assert reloaded.loaded_from_disk and reloaded.balance("USDT") == 11.0 and reloaded.saldo_inicial == 11.0


def test_15_usdt_entry_respects_live_rules(make_strategy, work_dir):
    strategy, wallet = _small_balance_strategy(make_strategy, 15.0)
    assert strategy.execute_real_trade("ETH", 100.0, 5.0) is True     # 0,99 × 15 = 14,85 ≥ notional 5
    assert wallet.balance("USDT") == pytest.approx(15.0 - 14.85)
    assert wallet.balance("ETH") > 0


def _small_balance_strategy(make_strategy, usdt):
    paper_dir = os.path.join("data", "paper")
    wallet = PaperWallet(os.path.join(paper_dir, "carteira.json"), saldo_usdt=usdt)
    public = FakePublic({"BTCUSDT": 50000.0, "ETHUSDT": 100.0}, {})
    client = PaperClient(public, wallet)
    config = types.SimpleNamespace(BRIDGE="USDT", SUPPORTED_COIN_LIST=["BTC", "ETH"], STATE_DIR=paper_dir)
    return make_strategy(client, config=config), wallet


def test_11_usdt_entry_respects_live_rules(make_strategy, work_dir):
    strategy, wallet = _small_balance_strategy(make_strategy, 11.0)
    assert strategy.execute_real_trade("ETH", 100.0, 5.0) is True     # 0,99 × 11 = 10,89 ≥ notional 5
    assert wallet.balance("USDT") == pytest.approx(11.0 - 10.89)
    assert wallet.balance("ETH") > 0


def test_balance_below_min_entry_is_vetoed(make_strategy, work_dir):
    strategy, wallet = _small_balance_strategy(make_strategy, 5.0)     # < min_entry_balance 5,1
    assert strategy.execute_real_trade("ETH", 100.0, 5.0) is False
    assert wallet.orders == [] and wallet.balance("USDT") == 5.0
