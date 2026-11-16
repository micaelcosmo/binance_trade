"""T-129 / D-403: no cooldown da IA (fora de operação) a mineração de klines
roda só 1 a cada ``cooldown_mining_every_n_scouts`` scouts.

- fora do cooldown minera todo scout (e a IA segue o fluxo normal);
- com posição aberta minera todo scout (nada muda);
- com bridge < min_position_value minera (recuperação de estado inalterada);
- ciclo sem mineração nunca chama a IA nem vira veto do Porteiro;
- hot/cold e dossiê da UI mantidos nos ciclos pulados e atualizados nos minerados.
"""
import json
import os
import time
import types

import pytest

from binance_trade_bot.paper.client import PaperClient, PaperWallet
from binance_trade_bot.paper.journal import PaperJournal
from binance_trade_bot.strategies.profit_gain_params import ProfitGainParams
from tests.conftest import FakeBinanceClient

PRICES = {"BTCUSDT": 50000.0, "ETHUSDT": 100.0, "SOLUSDT": 20.0}


def _config(**overrides):
    return types.SimpleNamespace(BRIDGE="USDT", SUPPORTED_COIN_LIST=["BTC", "ETH", "SOL"],
                                 PROFIT_GAIN_PARAMS=ProfitGainParams(**overrides))


def _instrument(strategy):
    """Conta as chamadas de mineração; dossiê que não passa no Porteiro (nunca chega à IA)."""
    mined_symbols = []

    def fake_enriched_data(symbol):
        mined_symbols.append(symbol)
        return {"coin": symbol.replace("USDT", ""), "current_price": 1.0, "change_24h_pct": "+0.00%"}, True

    strategy.get_enriched_data = fake_enriched_data
    return mined_symbols


@pytest.fixture
def client(exchange):
    return FakeBinanceClient(exchange, PRICES)


def test_cooldown_mines_only_every_n_scouts(make_strategy, client):
    strategy = make_strategy(client, config=_config())
    mined_symbols = _instrument(strategy)
    strategy.ai_cooldown_until = time.time() + 3600
    strategy.hot_cache, strategy.last_dossier = ["linha antiga"], [{"coin": "OLD"}]

    mined_per_scout = []
    for scout_number in range(1, 21):
        before = len(mined_symbols)
        strategy.scan_market()
        mined_per_scout.append(len(mined_symbols) - before)
        if scout_number < 10:
            assert strategy.hot_cache == ["linha antiga"]          # UI mantida nos ciclos pulados
            assert strategy.last_dossier == [{"coin": "OLD"}]

    assert [scout for scout, mined in enumerate(mined_per_scout, start=1) if mined] == [10, 20]
    assert len(mined_symbols) == 2 * 3                              # 3 moedas × 2 scouts minerados (era 20 × 3)
    assert strategy.hot_cache != ["linha antiga"]                   # atualizada no scout minerado
    assert {item["coin"] for item in strategy.last_dossier} == {"BTC", "ETH", "SOL"}
    assert strategy.ai_agent.batch_calls == []


def test_outside_cooldown_mines_every_scout(make_strategy, client):
    strategy = make_strategy(client, config=_config())
    mined_symbols = _instrument(strategy)
    for scout_number in range(5):
        strategy.ai_cooldown_until = 0.0
        strategy.scan_market()
    assert len(mined_symbols) == 5 * 3


def test_every_n_one_keeps_old_behavior(make_strategy, client):
    strategy = make_strategy(client, config=_config(cooldown_mining_every_n_scouts=1))
    mined_symbols = _instrument(strategy)
    strategy.ai_cooldown_until = time.time() + 3600
    for scout_number in range(4):
        strategy.scan_market()
    assert len(mined_symbols) == 4 * 3


def test_open_position_always_mines(make_strategy, client):
    strategy = make_strategy(client, config=_config())
    mined_symbols = _instrument(strategy)
    client.exchange.balances["ETH"] = 1.0
    strategy.in_operation, strategy.current_operation_coin = True, "ETH"
    strategy.active_buy_price, strategy.active_dynamic_stop_loss = 100.0, 5.0
    strategy.operation_start_time, strategy.last_switch_time = 1.0, 9e18
    strategy.ai_cooldown_until = time.time() + 3600
    for scout_number in range(3):
        strategy.scan_market()
    assert strategy.in_operation
    assert len(mined_symbols) == 3 * 3


def test_low_bridge_balance_mines_so_recovery_is_unchanged(make_strategy, client):
    client.exchange.balances["USDT"] = 1.0
    strategy = make_strategy(client, config=_config())
    mined_symbols = _instrument(strategy)
    strategy.ai_cooldown_until = time.time() + 3600
    for scout_number in range(3):
        strategy.scan_market()
    assert len(mined_symbols) == 3 * 3


def test_skipped_cycle_never_reaches_ai_even_if_cooldown_ended(make_strategy, client):
    strategy = make_strategy(client, config=_config())
    mined_symbols = _instrument(strategy)
    strategy._should_mine_this_cycle = lambda balances_dict: False   # cooldown venceu no meio do ciclo
    strategy.ai_cooldown_until = 0.0
    strategy.last_dossier = [{"coin": "OLD"}]

    strategy.scan_market()

    assert mined_symbols == []
    assert strategy.ai_agent.batch_calls == []
    assert strategy.ai_cooldown_until == 0.0                         # nenhum "veto do Porteiro" falso
    assert strategy.last_dossier == [{"coin": "OLD"}]


def test_paper_journal_marks_skipped_cycle_and_keeps_radar(make_strategy, work_dir):
    paper_dir = os.path.join("data", "paper")

    class _Public:
        def get_symbol_ticker(self, symbol=None):
            return {"symbol": symbol, "price": "1.0"}

        def get_ticker(self, symbol=None):
            return {"symbol": symbol, "lastPrice": "1.0", "priceChangePercent": "0.0"}

    paper_client = PaperClient(_Public(), PaperWallet(os.path.join(paper_dir, "carteira.json"), saldo_usdt=15.0))
    strategy = make_strategy(paper_client, config=types.SimpleNamespace(
        BRIDGE="USDT", SUPPORTED_COIN_LIST=["ETH"], STATE_DIR=paper_dir,
        PROFIT_GAIN_PARAMS=ProfitGainParams(cooldown_mining_every_n_scouts=3)))
    strategy.journal = PaperJournal(paper_client, base_dir=paper_dir)
    _instrument(strategy)

    strategy.ai_cooldown_until = 0.0
    strategy.scout()                                                  # minera: radar com ETH
    radar_path = os.path.join(paper_dir, "radar.json")
    with open(radar_path, encoding="utf-8") as radar_handle:
        first_radar = json.load(radar_handle)
    assert [row["moeda"] for row in first_radar["moedas"]] == ["ETH"]

    strategy.ai_cooldown_until = time.time() + 3600
    strategy.scout()                                                  # pulado
    with open(os.path.join(paper_dir, "estado.json"), encoding="utf-8") as state_handle:
        paper_state = json.load(state_handle)
    assert "varredura pulada 1/3" in paper_state["ultimoScan"]["resultado"]
    assert paper_state["ultimoScan"]["moedas"] == 0
    with open(radar_path, encoding="utf-8") as radar_handle:
        assert json.load(radar_handle) == first_radar                 # radar anterior mantido
