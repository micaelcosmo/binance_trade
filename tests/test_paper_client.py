"""Testes do cliente do modo papel (T-061/T-063) — offline (ADR-0013).

Rede bloqueada por fixture: qualquer socket.connect falha o teste.
"""
import json
import math
import os
import socket
import types

import pytest

from binance_trade_bot.paper import resolve_paper_flag
from binance_trade_bot.paper import client as paper_client
from binance_trade_bot.paper.client import (
    NullStreamManager, PaperClient, PaperOrderError, PaperPrivateEndpointError, PaperWallet,
)


_LOOPBACK = ("127.0.0.1", "::1", "localhost")


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """Bloqueia qualquer conexão fora do loopback (o asyncio do Windows usa
    socketpair em 127.0.0.1 internamente; isso não é rede)."""
    real_connect = socket.socket.connect

    def _guarded_connect(self, address, *args, **kwargs):
        host = address[0] if isinstance(address, tuple) else address
        if host in _LOOPBACK:
            return real_connect(self, address, *args, **kwargs)
        raise AssertionError(f"teste do modo papel tentou acessar a rede: {address}")

    def _blocked(address, *args, **kwargs):
        raise AssertionError(f"teste do modo papel tentou acessar a rede: {address}")

    monkeypatch.setattr(socket.socket, "connect", _guarded_connect)
    monkeypatch.setattr(socket, "create_connection", _blocked)


class FakePublic:
    """Cliente público falso (formato python-binance)."""

    def __init__(self, prices):
        self.prices = dict(prices)
        self.calls = []

    def ping(self):
        return {}

    def get_symbol_ticker(self, symbol=None):
        self.calls.append(("get_symbol_ticker", symbol))
        if symbol is None:
            return [{"symbol": s, "price": str(p)} for s, p in self.prices.items()]
        return {"symbol": symbol, "price": str(self.prices[symbol])}

    def get_ticker(self, symbol=None):
        self.calls.append(("get_ticker", symbol))
        p = self.prices[symbol]
        return {"symbol": symbol, "lastPrice": str(p), "priceChangePercent": "0.0",
                "openPrice": str(p), "lowPrice": str(p), "quoteVolume": "1000000"}

    def get_klines(self, symbol, interval, limit):
        self.calls.append(("get_klines", symbol, interval))
        p = self.prices[symbol]
        return [[i, str(p), str(p), str(p), str(p), "1", i + 1, "0", 1, "0", "0", "0"] for i in range(limit)]

    def get_symbol_info(self, symbol):
        self.calls.append(("get_symbol_info", symbol))
        return {"symbol": symbol, "baseAssetPrecision": 8,
                "filters": [{"filterType": "PRICE_FILTER", "tickSize": "0.01"},
                            {"filterType": "LOT_SIZE", "stepSize": "0.0001"}]}


@pytest.fixture
def wallet_path(work_dir):
    return os.path.join(work_dir, "data", "paper", "carteira.json")


@pytest.fixture
def paper(wallet_path):
    wallet = PaperWallet(wallet_path, saldo_usdt=1000.0)
    return PaperClient(FakePublic({"ETHUSDT": 100.0, "BTCUSDT": 50000.0}), wallet)


# ------------------------------------------------------------ sem chaves
def test_public_client_is_created_without_keys(monkeypatch):
    import binance.client

    created = {}
    real_init = binance.client.Client.__init__

    def spy_init(self, api_key=None, api_secret=None, *args, **kwargs):
        created.update(api_key=api_key, api_secret=api_secret, ping=kwargs.get("ping"))
        real_init(self, api_key, api_secret, *args, **kwargs)

    monkeypatch.setattr(binance.client.Client, "__init__", spy_init)
    client = paper_client.make_public_client()
    assert created == {"api_key": None, "api_secret": None, "ping": False}
    assert not client.API_KEY and not client.API_SECRET
    assert "X-MBX-APIKEY" not in client.session.headers


def test_signed_request_is_blocked_before_network():
    client = paper_client.make_public_client()
    with pytest.raises(PaperPrivateEndpointError):
        client.get_account()          # endpoint assinado: bloqueado antes do socket
    with pytest.raises(PaperPrivateEndpointError):
        client.create_order(symbol="ETHUSDT", side="BUY", type="MARKET", quantity="1")


def test_build_paper_client_ignores_config_keys(monkeypatch, work_dir):
    seen = {}

    def fake_public(tld="com"):
        seen["tld"] = tld
        return FakePublic({"ETHUSDT": 100.0})

    monkeypatch.setattr(paper_client, "make_public_client", fake_public)
    config = types.SimpleNamespace(BINANCE_API_KEY="NAO-USAR", BINANCE_API_SECRET_KEY="NAO-USAR",
                                   BINANCE_TLD="com", BRIDGE_SYMBOL="USDT", PAPER_SALDO_USDT=250.0,
                                   STATE_DIR=os.path.join("data", "paper"))
    client = paper_client.build_paper_client(config)
    assert isinstance(client, PaperClient)
    assert client.API_KEY is None and client.API_SECRET is None
    assert client.wallet.balance("USDT") == 250.0
    assert os.path.exists(os.path.join("data", "paper", "carteira.json"))


# ------------------------------------------------------------ fail-closed
@pytest.mark.parametrize("name", ["get_trade_fee", "get_bnb_burn_spot_margin", "withdraw",
                                  "stream_get_listen_key", "get_deposit_address", "order_limit_buy"])
def test_unmapped_private_endpoint_raises(paper, name):
    with pytest.raises(PaperPrivateEndpointError):
        getattr(paper, name)(symbol="ETHUSDT")


def test_private_attribute_lookup_is_attribute_error(paper):
    with pytest.raises(AttributeError):
        paper._qualquer_coisa
    assert getattr(paper, "__deepcopy__", None) is None


def test_public_methods_are_delegated(paper):
    assert paper.get_symbol_ticker(symbol="ETHUSDT")["price"] == "100.0"
    assert paper.get_ticker(symbol="ETHUSDT")["lastPrice"] == "100.0"
    assert len(paper.get_klines(symbol="ETHUSDT", interval="1h", limit=5)) == 5
    assert paper.ping() == {}
    paper.get_symbol_info("ETHUSDT")
    paper.get_symbol_info("ETHUSDT")
    assert sum(1 for c in paper._public.calls if c[0] == "get_symbol_info") == 1   # cache


def test_only_market_and_limit_buy_are_simulated(paper):
    """T-131: compra LIMIT passou a ser simulada; venda limit e outros tipos seguem recusados."""
    with pytest.raises(PaperOrderError):
        paper.create_order(symbol="ETHUSDT", side="SELL", type="LIMIT", quantity="1", price="90")
    with pytest.raises(PaperOrderError):
        paper.create_order(symbol="ETHUSDT", side="BUY", type="STOP_LOSS_LIMIT", quantity="1", price="90")
    order = paper.create_order(symbol="ETHUSDT", side="BUY", type="LIMIT", quantity="1", price="90")
    assert order["status"] == "NEW" and order["type"] == "LIMIT"


def test_stream_manager_is_inert():
    sm = NullStreamManager(None, None)
    sm.close()
    with pytest.raises(PaperPrivateEndpointError):
        sm.acquire_order_guard()


# ---------------------------------------------------------------- ordens
def test_market_buy_returns_binance_fill_and_moves_wallet(paper, make_strategy):
    resp = paper.create_order(symbol="ETHUSDT", side="BUY", type="MARKET", quoteOrderQty="500.00")
    for key in ("symbol", "orderId", "transactTime", "executedQty", "cummulativeQuoteQty", "status", "side", "fills"):
        assert key in resp
    assert resp["status"] == "FILLED" and resp["side"] == "BUY" and resp["type"] == "MARKET"
    fill = resp["fills"][0]
    assert set(fill) >= {"price", "qty", "commission", "commissionAsset"}

    expected_price = 100.0 * (1 + 0.0005)                     # slippage contra o usuário
    strategy = make_strategy(paper)
    assert strategy._extract_avg_fill_price(resp, 0.0) == pytest.approx(expected_price)

    gross_qty = 500.0 / expected_price
    assert paper.wallet.balance("USDT") == pytest.approx(500.0)
    assert paper.wallet.balance("ETH") == pytest.approx(gross_qty * (1 - 0.001))   # taxa 0,1% na base
    assert float(paper.get_asset_balance(asset="ETH")["free"]) == pytest.approx(gross_qty * 0.999, rel=1e-6)
    account_assets = {b["asset"] for b in paper.get_account()["balances"]}
    assert {"USDT", "ETH"} <= account_assets

    trades = paper.get_my_trades(symbol="ETHUSDT", limit=5)
    assert trades[-1]["isBuyer"] is True and float(trades[-1]["price"]) == pytest.approx(expected_price)
    assert paper.get_order(symbol="ETHUSDT", orderId=resp["orderId"])["status"] == "FILLED"


def test_market_sell_and_insufficient_balance(paper):
    paper.create_order(symbol="ETHUSDT", side="BUY", type="MARKET", quoteOrderQty="200")
    qty = paper.wallet.balance("ETH")
    paper._public.prices["ETHUSDT"] = 110.0
    resp = paper.order_market_sell(symbol="ETHUSDT", quantity=f"{math.floor(qty * 1e8) / 1e8:.8f}")
    assert resp["side"] == "SELL"
    assert float(resp["fills"][0]["price"]) == pytest.approx(110.0 * (1 - 0.0005))
    assert paper.wallet.balance("ETH") == pytest.approx(0.0, abs=1e-7)
    assert paper.wallet.balance("USDT") > 800.0

    with pytest.raises(PaperOrderError) as err:
        paper.create_order(symbol="ETHUSDT", side="SELL", type="MARKET", quantity="5")
    assert err.value.code == -2010
    with pytest.raises(PaperOrderError):
        paper.create_order(symbol="ETHUSDT", side="BUY", type="MARKET", quoteOrderQty="99999")


def test_open_orders_and_cancel(paper):
    assert paper.get_open_orders(symbol="ETHUSDT") == []
    with pytest.raises(PaperOrderError):
        paper.cancel_order(symbol="ETHUSDT", orderId=1)


# ----------------------------------------------------------- persistência
def test_wallet_persists_between_restarts(paper, wallet_path):
    paper.create_order(symbol="ETHUSDT", side="BUY", type="MARKET", quoteOrderQty="300")
    with open(wallet_path, encoding="utf-8") as fh:
        data = json.load(fh)
    assert data["saldoInicialUSDT"] == 1000.0 and "ETH" in data["balances"]

    reborn = PaperWallet(wallet_path, saldo_usdt=5.0)        # saldo novo é ignorado: carteira existe
    assert reborn.loaded_from_disk
    assert reborn.balance("USDT") == pytest.approx(paper.wallet.balance("USDT"))
    assert reborn.balance("ETH") == pytest.approx(paper.wallet.balance("ETH"))
    assert reborn.saldo_inicial == 1000.0
    assert reborn.next_order_id == paper.wallet.next_order_id
    client2 = PaperClient(FakePublic({"ETHUSDT": 100.0}), reborn)
    assert client2.get_my_trades(symbol="ETHUSDT")[-1]["isBuyer"] is True


# ------------------------------------------------------------- ativação
@pytest.mark.parametrize("env,cfg,expected", [
    ("1", "", True), ("true", "false", True), ("0", "true", False), (None, "true", True),
    (None, "", False), ("", "yes", True), (None, None, False),
])
def test_resolve_paper_flag(env, cfg, expected):
    assert resolve_paper_flag(env, cfg) is expected


def test_config_paper_env_drops_keys(monkeypatch, work_dir):
    from binance_trade_bot.config import Config

    monkeypatch.setenv("PAPER", "1")
    monkeypatch.setenv("API_KEY", "NAO-USAR")
    monkeypatch.setenv("API_SECRET_KEY", "NAO-USAR")
    monkeypatch.setenv("PAPER_SALDO_USDT", "321")
    monkeypatch.delenv("PAPER_AI", raising=False)
    cfg = Config()
    assert cfg.PAPER_MODE is True
    assert cfg.BINANCE_API_KEY == "" and cfg.BINANCE_API_SECRET_KEY == ""
    assert cfg.STATE_DIR == os.path.join("data", "paper")
    assert cfg.PAPER_SALDO_USDT == 321.0 and cfg.PAPER_AI == "stub"


def test_config_paper_mode_from_cfg_section(monkeypatch, work_dir, capsys):
    from binance_trade_bot.config import Config

    monkeypatch.delenv("PAPER", raising=False)
    with open("user.cfg", "w", encoding="utf-8") as fh:   # cfg sintético no diretório temporário
        fh.write("[binance_user_config]\nbridge=USDT\n\n[profit_gain]\npaper_mode = true\n")
    cfg = Config()
    assert cfg.PAPER_MODE is True
    assert "desconhecida" not in capsys.readouterr().out
    monkeypatch.setenv("PAPER", "0")
    assert Config().PAPER_MODE is False
    assert Config().STATE_DIR == ""


def test_config_default_is_not_paper(monkeypatch, work_dir):
    from binance_trade_bot.config import Config

    monkeypatch.delenv("PAPER", raising=False)
    cfg = Config()
    assert cfg.PAPER_MODE is False and cfg.STATE_DIR == ""


def test_manager_uses_paper_client_and_no_stream(monkeypatch, work_dir):
    from binance_trade_bot import binance_api_manager

    monkeypatch.setattr(paper_client, "make_public_client", lambda tld="com": FakePublic({"ETHUSDT": 100.0}))

    def _no_real_client(*a, **k):
        raise AssertionError("Client real não pode ser criado em papel")

    monkeypatch.setattr(binance_api_manager, "Client", _no_real_client)
    config = types.SimpleNamespace(PAPER_MODE=True, BINANCE_API_KEY="", BINANCE_API_SECRET_KEY="",
                                   BINANCE_TLD="com", BRIDGE_SYMBOL="USDT", PAPER_SALDO_USDT=1000.0,
                                   STATE_DIR=os.path.join("data", "paper"))
    logger = types.SimpleNamespace(info=lambda *a, **k: None, warning=lambda *a, **k: None,
                                   error=lambda *a, **k: None, debug=lambda *a, **k: None)
    manager = binance_api_manager.BinanceAPIManager(config, None, logger)
    assert isinstance(manager.binance_client, PaperClient)
    assert isinstance(manager.stream_manager, NullStreamManager)
    assert manager.get_account()["paper"] is True
