"""Diário do modo papel em ``data/paper/`` (T-062) — contrato da UNIT-013.

- ``estado.json``   reescrito (atômico) a cada ciclo de scout;
- ``eventos.jsonl`` 1 linha por evento (scan|candidata|regime|ia|compra|venda|erro|inicio|fim);
- ``equity.jsonl``  1 linha por ciclo;
- ``precos.jsonl``  1 linha por ciclo com posição aberta.

A estratégia chama os ganchos ``on_*`` (via ``Strategy._journal_event``, que
engole qualquer exceção do diário — o diário nunca derruba o motor). Os
contadores do ``funil`` e do ``ciclos`` são acumulados e recarregados do
``estado.json`` existente no reinício (zerar = apagar ``data/paper/``).
"""
import json
import os
import time
from datetime import datetime

from binance_trade_bot.atomic_io import atomic_write_json
from binance_trade_bot.paper import PAPER_DIR

EVENT_TYPES = ("scan", "candidata", "regime", "ia", "compra", "venda", "erro", "inicio", "fim")
SELL_REASONS = {
    "TAKE_PROFIT": "trailing",
    "STOP_LOSS_DINAMICO": "stop_atr",
    "STOP_DESASTRE": "disaster",
    "VENDA_MANUAL": "forcada",
    "FORCADA": "forcada",
    "SWAP": "swap",
}
FUNIL_KEYS = ("varridas", "candidatas", "bloqueadasRegime", "enviadasIA", "aprovadasIA", "compras", "vendas")
MAX_DETAIL = 200


def _iso(epoch):
    return datetime.fromtimestamp(epoch).astimezone().isoformat(timespec="seconds")


def _num(value):
    try:
        v = float(value)
    except (TypeError, ValueError):
        return None
    return v if v == v else None   # NaN -> None


def sell_reason_code(raw_reason):
    raw = str(raw_reason or "").upper()
    for key, code in SELL_REASONS.items():
        if raw.startswith(key):
            return code
    return raw.lower() or None


class PaperJournal:
    def __init__(self, client, base_dir=PAPER_DIR, ia_mode="stub", clock=time.time, pid=None):
        self.client = client                  # PaperClient (carteira + preços)
        self.base_dir = base_dir
        self.ia_mode = ia_mode
        self._clock = clock
        self.pid = int(pid if pid is not None else os.getpid())
        self.started_epoch = float(clock())
        self.ciclos = 0
        self.funil = {k: 0 for k in FUNIL_KEYS}
        self.ultimo_scan = None
        self._cycle = None
        os.makedirs(base_dir, exist_ok=True)
        self._restore_counters()

    # ----------------------------------------------------------- arquivos
    def _path(self, name):
        return os.path.join(self.base_dir, name)

    def _append(self, name, row):
        with open(self._path(name), "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")

    def _restore_counters(self):
        path = self._path("estado.json")
        if not os.path.exists(path):
            return
        try:
            with open(path, "r", encoding="utf-8") as fh:
                prev = json.load(fh)
            self.ciclos = int(prev.get("ciclos", 0))
            for k in FUNIL_KEYS:
                self.funil[k] = int((prev.get("funil") or {}).get(k, 0))
            self.ultimo_scan = prev.get("ultimoScan")
        except Exception:
            pass   # estado corrompido: recomeça os contadores

    @property
    def quote(self):
        return self.client.wallet.quote

    # ------------------------------------------------------------ eventos
    def event(self, tipo, moeda=None, preco=None, detalhe="", motivo=None, pl_pct=None):
        if tipo not in EVENT_TYPES:
            raise ValueError(f"tipo de evento inválido: {tipo}")
        now = float(self._clock())
        self._append("eventos.jsonl", {
            "hora": _iso(now),
            "epoch": now,
            "tipo": tipo,
            "moeda": moeda,
            "preco": _num(preco),
            "detalhe": str(detalhe or "")[:MAX_DETAIL],
            "motivo": motivo,
            "plPct": None if pl_pct is None else round(float(pl_pct), 4),
        })

    def start(self, strategy=None):
        wallet = self.client.wallet
        self.event("inicio", detalhe=(f"Modo papel iniciado (pid {self.pid}, IA {self.ia_mode}, "
                                      f"{self.quote} livre {wallet.balance(self.quote):.2f})"))
        self.write_state(strategy)

    def stop(self, strategy=None):
        self.event("fim", detalhe=f"Modo papel encerrado (pid {self.pid})")
        self.write_state(strategy)

    # ------------------------------------------------------------- ciclo
    def begin_cycle(self):
        self._cycle = {"moedas": 0, "candidatas": 0, "bloqueadasRegime": 0,
                       "enviadasIA": 0, "aprovadasIA": 0, "resultado": None}
        self._radar = []

    def _bump(self, cycle_key, funil_key=None, n=1):
        if self._cycle is None:
            self.begin_cycle()
        if cycle_key:
            self._cycle[cycle_key] += n
        if funil_key:
            self.funil[funil_key] += n

    def _set_result(self, text):
        if self._cycle is None:
            self.begin_cycle()
        self._cycle["resultado"] = text

    def on_scanned(self, coin):
        self._bump("moedas", "varridas")

    def on_coin_checked(self, coin, checks):
        """Radar: critérios do Porteiro de cada moeda neste ciclo (só leitura, não decide nada)."""
        if self._cycle is None:
            self.begin_cycle()
        row = {"moeda": coin}
        row.update({key: value for key, value in (checks or {}).items()})
        self._radar.append(row)

    def on_regime_checked(self, coin, allowed, distance_pct):
        for row in getattr(self, "_radar", []):
            if row.get("moeda") == coin:
                row["regimeOk"] = bool(allowed)
                row["sma200DistPct"] = _num(distance_pct)

    def on_candidate(self, coin, price=None, detail=""):
        self._bump("candidatas", "candidatas")
        self.event("candidata", moeda=coin, preco=price, detalhe=detail or "passou no Porteiro")

    def on_regime_block(self, coin, price=None, detail=""):
        self._bump("bloqueadasRegime", "bloqueadasRegime")
        self.event("regime", moeda=coin, preco=price, detalhe=detail or "barrada pelo gate SMA200 diário")

    def on_ai(self, kind, coins, winner, confidence, summary, approved):
        self._bump("enviadasIA", "enviadasIA", n=len(coins or []))
        if approved:
            self._bump("aprovadasIA", "aprovadasIA")
        first_line = str(summary or "").split("\n")[0]
        label = "Tribunal" if kind == "swap" else "Entrada"
        self.event("ia", moeda=winner if approved else None,
                   detalhe=f"{label}: {winner} ({confidence}%) lote={','.join(map(str, coins or []))} — {first_line}")
        if kind == "swap":
            self._set_result(f"TRIBUNAL: SWAP PARA {winner}" if approved else "TRIBUNAL: HOLD")
        else:
            self._set_result(f"COMPRA APROVADA: {winner}" if approved else f"MERCADO VETADO (IA): {first_line[:80]}")

    def on_buy(self, coin, price, qty, stop_pct=None):
        self._bump(None, "compras")
        self.event("compra", moeda=coin, preco=price,
                   detalhe=f"Compra {qty} {coin} @ {float(price):.8g} (stop -{float(stop_pct or 0):.2f}%)")
        self._set_result(f"COMPRA EXECUTADA: {coin}")

    def on_sell(self, coin, price, raw_reason, pl_pct, order_response=None):
        self._bump(None, "vendas")
        fill_price = price
        try:
            qty = float(order_response.get("executedQty", 0))
            quote = float(order_response.get("cummulativeQuoteQty", 0))
            if qty > 0 and quote > 0:
                fill_price = quote / qty
        except Exception:
            pass
        motivo = sell_reason_code(raw_reason)
        self.event("venda", moeda=coin, preco=fill_price, motivo=motivo, pl_pct=pl_pct,
                   detalhe=f"Venda {coin} ({raw_reason}) P/L {float(pl_pct):+.2f}%")
        self._set_result(f"VENDA {coin}: {motivo} ({float(pl_pct):+.2f}%)")

    def on_error(self, message, coin=None):
        self.event("erro", moeda=coin, detalhe=message)

    def end_cycle(self, strategy):
        if self._cycle is None:
            self.begin_cycle()
        self.ciclos += 1
        now = float(self._clock())
        cycle = self._cycle
        resultado = cycle["resultado"] or self._fallback_result(strategy, cycle)
        self.ultimo_scan = {
            "epoch": now,
            "moedas": cycle["moedas"],
            "candidatas": cycle["candidatas"],
            "bloqueadasRegime": cycle["bloqueadasRegime"],
            "enviadasIA": cycle["enviadasIA"],
            "aprovadasIA": cycle["aprovadasIA"],
            "resultado": resultado,
        }
        self.event("scan", detalhe=(f"#{self.ciclos} varridas={cycle['moedas']} candidatas={cycle['candidatas']} "
                                    f"regime={cycle['bloqueadasRegime']} IA={cycle['enviadasIA']}/"
                                    f"{cycle['aprovadasIA']} → {resultado}"))
        state = self.write_state(strategy, now=now)
        self._write_radar(now)
        self._append("equity.jsonl", {"epoch": now, "equity": state["equity"], "usdt": state["usdt"],
                                      "posicao": round(state["equity"] - state["usdt"], 8)})
        pos = state["posicao"]
        if pos:
            self._append("precos.jsonl", {"epoch": now, "moeda": pos["moeda"], "preco": pos["precoAtual"],
                                          "alvo": pos["alvo"], "stop": pos["stop"]})
        self._cycle = None
        return state

    def _write_radar(self, now):
        rows = list(getattr(self, "_radar", []))
        criteria = ("quedaOk", "faixaOk", "bollingerOk", "volumeOk", "emaOk")
        for row in rows:
            row["criteriosOk"] = sum(1 for key in criteria if row.get(key))
        rows.sort(key=lambda row: (-row["criteriosOk"], str(row.get("moeda"))))
        payload = {"epoch": now, "hora": _iso(now), "ciclo": self.ciclos, "criterios": len(criteria), "moedas": rows}
        target_path = self._path("radar.json")
        temporary_path = target_path + ".tmp"
        with open(temporary_path, "w", encoding="utf-8") as radar_file:
            json.dump(payload, radar_file, ensure_ascii=False)
        os.replace(temporary_path, target_path)

    def _fallback_result(self, strategy, cycle):
        if strategy is None:
            return "CICLO CONCLUÍDO"
        if getattr(strategy, "in_operation", False) and getattr(strategy, "current_operation_coin", None):
            return f"EM POSIÇÃO: {strategy.current_operation_coin} ({float(getattr(strategy, 'active_monitor_drop_pct', 0.0)):+.2f}%)"
        try:
            if (strategy.daily_profit_pct >= strategy.daily_profit_target_pct
                    or strategy.daily_trades >= strategy.max_daily_trades):
                return "HIBERNAÇÃO: meta ou limite diário atingido"
        except Exception:
            pass
        if cycle["candidatas"] == 0:
            return "MERCADO VETADO: nenhuma candidata no Porteiro"
        if cycle["candidatas"] == cycle["bloqueadasRegime"]:
            return "MERCADO VETADO: candidatas barradas pelo regime SMA200"
        if time.time() < float(getattr(strategy, "ai_cooldown_until", 0.0) or 0.0):
            return "AGUARDANDO COOLDOWN DA IA"
        return "CICLO CONCLUÍDO"

    # ------------------------------------------------------------- estado
    def _price(self, coin, strategy):
        if strategy is not None and coin == getattr(strategy, "current_operation_coin", None):
            p = float(getattr(strategy, "active_current_price", 0.0) or 0.0)
            if p > 0:
                return p
        try:
            return float(self.client.price_of(f"{coin}{self.quote}"))
        except Exception:
            return 0.0

    def snapshot(self, strategy=None, now=None):
        now = float(self._clock() if now is None else now)
        wallet = self.client.wallet
        usdt = float(wallet.balance(self.quote))
        equity = usdt
        for asset, qty in wallet.exchange.balances.items():
            if asset != self.quote and qty > 0:
                equity += qty * self._price(asset, strategy)
        inicial = float(wallet.saldo_inicial)

        posicao = None
        if strategy is not None and getattr(strategy, "in_operation", False) and strategy.current_operation_coin:
            coin = strategy.current_operation_coin
            buy = float(strategy.active_buy_price or 0.0)
            stop_pct = strategy.active_dynamic_stop_loss if strategy.active_dynamic_stop_loss > 0 else strategy.base_stop_loss_pct
            posicao = {
                "moeda": coin,
                "simbolo": f"{coin}{self.quote}",
                "qtd": float(wallet.balance(coin)),
                "precoCompra": buy,
                "precoAtual": self._price(coin, strategy),
                "alvo": float(strategy.active_target_price or 0.0),
                "stop": buy * (1 - float(stop_pct) / 100.0),
                "disaster": buy * (1 - float(strategy.disaster_stop_pct) / 100.0),
                "pico": float(strategy.peak_profit_pct or 0.0),
                "plPct": float(strategy.active_monitor_drop_pct or 0.0),
                "desdeEpoch": float(strategy.operation_start_time or 0.0),
            }

        ganhos = int(getattr(strategy, "trades_won", 0) or 0) if strategy is not None else 0
        perdas = int(getattr(strategy, "trades_lost", 0) or 0) if strategy is not None else 0
        return {
            "modo": "papel",
            "ia": self.ia_mode,
            "iniciadoEm": _iso(self.started_epoch),
            "atualizadoEm": _iso(now),
            "heartbeatEpoch": now,
            "pid": self.pid,
            "saldoInicialUSDT": inicial,
            "usdt": round(usdt, 8),
            "equity": round(equity, 8),
            "pnlPct": round((equity / inicial - 1.0) * 100.0, 4) if inicial > 0 else 0.0,
            "trades": ganhos + perdas,
            "ganhos": ganhos,
            "perdas": perdas,
            "ciclos": self.ciclos,
            "posicao": posicao,
            "ultimoScan": self.ultimo_scan,
            "funil": dict(self.funil),
        }

    def write_state(self, strategy=None, now=None):
        state = self.snapshot(strategy, now=now)
        atomic_write_json(self._path("estado.json"), state, ensure_ascii=False, indent=2)
        return state
