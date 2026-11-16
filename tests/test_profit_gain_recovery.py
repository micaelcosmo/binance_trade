"""T-129 / D-401: recuperação de estado só assume a moeda que o bot opera.

- estado com ``operation_coin`` registrada: só essa moeda é assumida;
- estado antigo/ausente: fallback por ``get_my_trades`` (compra recente);
- nada confirmado: nada assumido; saldos alheios intocados e logados;
- funciona sobre o PaperClient (que implementa ``get_my_trades``) e degrada
  sem exceção quando o histórico é bloqueado.
"""
import json
import os
import time
import types

import pytest

from binance_trade_bot.paper.client import PaperClient, PaperPrivateEndpointError, PaperWallet
from tests.conftest import FakeBinanceClient

STATE_FILE = "profit_gain_state.json"
PRICES = {"BTCUSDT": 50000.0, "ETHUSDT": 100.0, "SOLUSDT": 20.0}


class HistoryClient(FakeBinanceClient):
    """FakeBinanceClient com histórico de trades configurável por símbolo."""

    def __init__(self, exchange, prices, trades_by_symbol=None, history_error=None):
        super().__init__(exchange, prices)
        self.trades_by_symbol = trades_by_symbol or {}
        self.history_error = history_error
        self.history_calls = []

    def get_my_trades(self, symbol, limit=5):
        self.history_calls.append(symbol)
        if self.history_error is not None:
            raise self.history_error
        return list(self.trades_by_symbol.get(symbol, []))[-limit:]


class RecordingLogger:
    def __init__(self):
        self.messages = []

    def info(self, message, *args, **kwargs):
        self.messages.append(("info", str(message)))

    def warning(self, message, *args, **kwargs):
        self.messages.append(("warning", str(message)))

    def error(self, message, *args, **kwargs):
        self.messages.append(("error", str(message)))

    def text(self):
        return "\n".join(message for _, message in self.messages)


def _trade(is_buyer, hours_ago):
    return {"isBuyer": is_buyer, "price": "100.0", "qty": "1.0",
            "time": int((time.time() - hours_ago * 3600) * 1000)}


def _write_state(extra=None):
    state_data = {"operation_start_time": 0.0, "last_switch_time": 0.0, "active_altcoin_quantity": 0.0,
                  "trades_won": 0, "trades_lost": 0, "active_buy_price": 0.0}
    state_data.update(extra or {})
    with open(STATE_FILE, "w", encoding="utf-8") as state_handle:
        json.dump(state_data, state_handle)


def _read_state():
    with open(STATE_FILE, encoding="utf-8") as state_handle:
        return json.load(state_handle)


def _wallet_with_alien_and_bot_coins(exchange):
    """USDT < $5, BTC (≈ $50, vem primeiro na ordem antiga) e ETH (≈ $100)."""
    exchange.balances["USDT"] = 1.0
    exchange.balances["BTC"] = 0.001
    exchange.balances["ETH"] = 1.0


def _scan(strategy):
    strategy.get_enriched_data = lambda symbol: (None, False)   # sem mineração real
    strategy.scan_market()


def _sells(client):
    return [call for call in client.calls if call[0] == "create_order" and call[2] == "SELL"]


# ------------------------------------------------- A: moeda registrada
def test_registered_coin_is_the_only_one_assumed(make_strategy, exchange):
    _wallet_with_alien_and_bot_coins(exchange)
    _write_state({"operation_coin": "ETH", "operation_quantity": 1.0, "active_buy_price": 100.0})
    client = HistoryClient(exchange, PRICES)
    logger = RecordingLogger()
    strategy = make_strategy(client, logger=logger)

    _scan(strategy)

    assert strategy.in_operation and strategy.current_operation_coin == "ETH"
    assert strategy.active_altcoin_quantity == pytest.approx(1.0)
    assert client.history_calls == []                      # registro confiável: sem fallback
    assert _read_state()["operation_coin"] == "ETH"
    assert "BTC" in logger.text() and "intocado" in logger.text()
    assert _sells(client) == []
    assert exchange.balance("BTC") == pytest.approx(0.001)


def test_registered_coin_without_balance_closes_registry_and_assumes_nothing(make_strategy, exchange):
    exchange.balances.update({"USDT": 1.0, "BTC": 0.001})
    _write_state({"operation_coin": "ETH", "operation_quantity": 1.0})
    client = HistoryClient(exchange, PRICES, {"BTCUSDT": [_trade(True, 1)]})
    logger = RecordingLogger()
    strategy = make_strategy(client, logger=logger)

    _scan(strategy)

    assert not strategy.in_operation and strategy.current_operation_coin is None
    assert _read_state()["operation_coin"] is None
    assert client.history_calls == []                      # nem a compra "recente" de BTC é consultada
    assert "BTC" in logger.text()


def test_known_empty_registry_never_assumes_alien_coin(make_strategy, exchange):
    """Estado novo dizendo 'sem operação': nem compra recente (manual) faz assumir."""
    exchange.balances.update({"USDT": 1.0, "BTC": 0.001})
    _write_state({"operation_coin": None, "operation_quantity": 0.0})
    client = HistoryClient(exchange, PRICES, {"BTCUSDT": [_trade(True, 1)]})
    strategy = make_strategy(client, logger=RecordingLogger())

    _scan(strategy)

    assert not strategy.in_operation
    assert client.history_calls == []


# --------------------------------------- B: fallback (estado antigo/ausente)
def test_legacy_state_assumes_coin_with_recent_buy_only(make_strategy, exchange):
    _wallet_with_alien_and_bot_coins(exchange)
    _write_state()                                         # estado antigo: sem operation_coin
    client = HistoryClient(exchange, PRICES, {"BTCUSDT": [], "ETHUSDT": [_trade(True, 2)]})
    logger = RecordingLogger()
    strategy = make_strategy(client, logger=logger)
    assert strategy.operation_registry_known is False

    _scan(strategy)

    assert strategy.in_operation and strategy.current_operation_coin == "ETH"
    assert client.history_calls[:2] == ["BTCUSDT", "ETHUSDT"]
    assert _read_state()["operation_coin"] == "ETH"        # passa a ter registro
    assert "BTC" in logger.text() and "intocado" in logger.text()


@pytest.mark.parametrize("trades", [
    [],                                   # nenhum trade do par
    [_trade(True, 100)],                  # compra antiga (> 72 h)
    [_trade(True, 1), _trade(False, 0.5)],  # último trade é venda
])
def test_legacy_state_without_confirmation_assumes_nothing(make_strategy, exchange, trades):
    _wallet_with_alien_and_bot_coins(exchange)
    _write_state()
    client = HistoryClient(exchange, PRICES, {"BTCUSDT": trades, "ETHUSDT": trades})
    logger = RecordingLogger()
    strategy = make_strategy(client, logger=logger)

    _scan(strategy)

    assert not strategy.in_operation and strategy.current_operation_coin is None
    assert "operation_coin" not in _read_state()           # segue "antigo": fallback vale após reinício
    assert "BTC" in logger.text() and "ETH" in logger.text()
    assert _sells(client) == []

    _scan(strategy)                                        # recusa fica em cache no processo
    assert client.history_calls.count("ETHUSDT") == 1


@pytest.mark.parametrize("legacy_buy_price, expected_coin", [
    (100.2, "ETH"),      # preço do trade (100,0) a 0,2% do active_buy_price antigo → compra do bot
    (103.0, None),       # 3% de diferença → não confirma
    (0.0, None),         # estado antigo sem operação aberta
])
def test_legacy_old_buy_confirmed_by_legacy_buy_price(make_strategy, exchange, legacy_buy_price, expected_coin):
    """Caso real do papel: estado antigo com posição aberta comprada há ~94 h (> 72 h)."""
    _wallet_with_alien_and_bot_coins(exchange)
    _write_state({"active_buy_price": legacy_buy_price, "active_altcoin_quantity": 1.0})
    client = HistoryClient(exchange, PRICES, {"BTCUSDT": [], "ETHUSDT": [_trade(True, 94)]})
    strategy = make_strategy(client, logger=RecordingLogger())

    _scan(strategy)

    assert strategy.current_operation_coin == expected_coin
    assert strategy.in_operation is (expected_coin is not None)


def test_missing_state_and_history_error_degrades_safely(make_strategy, exchange):
    _wallet_with_alien_and_bot_coins(exchange)
    assert not os.path.exists(STATE_FILE)
    client = HistoryClient(exchange, PRICES, history_error=RuntimeError("endpoint bloqueado"))
    strategy = make_strategy(client, logger=RecordingLogger())

    _scan(strategy)                                        # não levanta

    assert not strategy.in_operation
    _scan(strategy)                                        # erro não vira recusa: tenta de novo
    assert client.history_calls.count("ETHUSDT") == 2


def test_legacy_state_saved_before_resolution_keeps_fallback(make_strategy, exchange):
    _write_state()
    strategy = make_strategy(HistoryClient(exchange, PRICES), logger=RecordingLogger())
    strategy._save_state()                                 # ex.: virada de dia antes da recuperação
    assert "operation_coin" not in _read_state()


# ---------------------------------------------------- ciclo de vida do registro
def test_buy_registers_and_sell_clears_operation(make_strategy, exchange):
    exchange.balances["USDT"] = 100.0
    client = HistoryClient(exchange, {"ETHUSDT": 100.0, "BTCUSDT": 50000.0})
    strategy = make_strategy(client, logger=RecordingLogger())

    assert strategy.execute_real_trade("ETH", 100.0, 5.0) is True
    state_data = _read_state()
    assert state_data["operation_coin"] == "ETH"
    assert state_data["operation_quantity"] == pytest.approx(exchange.balance("ETH"), rel=1e-5)

    strategy.in_operation, strategy.current_operation_coin = True, "ETH"
    client.prices["ETHUSDT"] = 90.0                        # -10%: stop ATR de 5% vende
    assert strategy._evaluate_open_position("ETHUSDT")["status"] == "sold"
    assert _read_state()["operation_coin"] is None


def test_restart_after_buy_recovers_registered_coin(make_strategy, exchange):
    exchange.balances["USDT"] = 100.0                      # all-in deixa ~$1 < min_position_value
    client = HistoryClient(exchange, {"ETHUSDT": 100.0, "BTCUSDT": 50000.0, "SOLUSDT": 20.0})
    first_process = make_strategy(client, logger=RecordingLogger())
    assert first_process.execute_real_trade("ETH", 100.0, 5.0) is True
    exchange.balances["SOL"] = 10.0                        # moeda alheia comprada à mão depois

    second_process = make_strategy(client, logger=RecordingLogger())
    _scan(second_process)

    assert second_process.in_operation and second_process.current_operation_coin == "ETH"
    assert exchange.balance("SOL") == 10.0


# ----------------------------------------------------------------- papel
class _PaperPublic:
    def __init__(self, prices):
        self.prices = dict(prices)

    def get_symbol_ticker(self, symbol=None):
        return {"symbol": symbol, "price": str(self.prices[symbol])}

    def get_ticker(self, symbol=None):
        price = self.prices[symbol]
        return {"symbol": symbol, "lastPrice": str(price), "priceChangePercent": "0.0",
                "openPrice": str(price), "lowPrice": str(price), "quoteVolume": "1000000"}

    def get_symbol_info(self, symbol):
        return {"symbol": symbol, "filters": [{"filterType": "PRICE_FILTER", "tickSize": "0.01"},
                                              {"filterType": "LOT_SIZE", "stepSize": "0.0001"}]}


def _paper_strategy(make_strategy, work_dir):
    paper_dir = os.path.join("data", "paper")
    wallet = PaperWallet(os.path.join(paper_dir, "carteira.json"), saldo_usdt=15.0)
    client = PaperClient(_PaperPublic({"BTCUSDT": 50000.0, "ETHUSDT": 100.0}), wallet)
    config = types.SimpleNamespace(BRIDGE="USDT", SUPPORTED_COIN_LIST=["BTC", "ETH"], STATE_DIR=paper_dir)
    return client, wallet, config


def test_paper_client_history_confirms_fallback(make_strategy, work_dir):
    client, wallet, config = _paper_strategy(make_strategy, work_dir)
    client.create_order(symbol="ETHUSDT", side="BUY", type="MARKET", quoteOrderQty="14.85")
    wallet.exchange.balances["BTC"] = 0.001                # alheia, sem trade no papel
    assert wallet.balance("USDT") < 5

    strategy = make_strategy(client, config=config, logger=RecordingLogger())   # sem estado: fallback B
    _scan(strategy)

    assert strategy.in_operation and strategy.current_operation_coin == "ETH"


def test_paper_history_blocked_assumes_nothing(make_strategy, work_dir, monkeypatch):
    client, wallet, config = _paper_strategy(make_strategy, work_dir)
    client.create_order(symbol="ETHUSDT", side="BUY", type="MARKET", quoteOrderQty="14.85")

    def _blocked(**kwargs):
        raise PaperPrivateEndpointError("get_my_trades bloqueado")

    monkeypatch.setattr(client, "get_my_trades", _blocked)
    strategy = make_strategy(client, config=config, logger=RecordingLogger())
    _scan(strategy)                                        # não levanta

    assert not strategy.in_operation
