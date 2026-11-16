"""Diário do modo papel em ``data/paper/`` (T-062) — contrato da UNIT-013.

- ``estado.json``   reescrito (atômico) a cada ciclo de scout;
- ``eventos.jsonl`` 1 linha por evento (scan|candidata|regime|ia|compra|venda|limite|erro|inicio|fim);
- ``equity.jsonl``  1 linha por ciclo;
- ``precos.jsonl``  1 linha por ciclo com posição aberta;
- ``entradas_limit.jsonl`` 1 linha por entrada limit colocada/preenchida/expirada
  (D-210). A taxa de preenchimento do ``estado.json`` é ACUMULADA a partir
  deste arquivo (sobrevive a reinícios; zerar = apagar o arquivo);
- ``veto_queda.jsonl`` 1 linha por entrada vetada / saída antecipada do modo
  queda D1 (D-021). ``vetoQueda.entradasVetadas`` e ``saidasAntecipadas`` são
  ACUMULADOS a partir dele (sobrevivem a reinícios).

A estratégia chama os ganchos ``on_*`` (via ``Strategy._journal_event``, que
engole qualquer exceção do diário — o diário nunca derruba o motor). Os
contadores do ``funil`` e do ``ciclos`` valem só para o processo atual
(D-502: zerados a cada início); do ``estado.json`` anterior só o ``ultimoScan``
é recarregado. Carteira, trades e eventos continuam persistidos.
"""
import json
import os
import time
from datetime import datetime

from binance_trade_bot.atomic_io import atomic_write_json
from binance_trade_bot.paper import PAPER_DIR

EVENT_TYPES = ("scan", "candidata", "regime", "ia", "compra", "venda", "limite", "veto_queda", "saida_queda",
               "erro", "inicio", "fim")
LIMIT_LOG = "entradas_limit.jsonl"
FALL_VETO_LOG = "veto_queda.jsonl"
# rótulo do evento de ordem limit encerrada sem fill (status da exchange → português)
LIMIT_STATUS_LABELS = {"EXPIRED": "expirou", "CANCELED": "cancelada", "REJECTED": "recusada"}
SELL_REASONS = {
    "TAKE_PROFIT": "trailing",
    "STOP_LOSS_DINAMICO": "stop_atr",
    "STOP_DESASTRE": "disaster",
    "VENDA_MANUAL": "forcada",
    "FORCADA": "forcada",
    "SWAP": "swap",
    "SAIDA_QUEDA": "saida_queda",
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
        self.limit_stats = {"colocadas": 0, "preenchidas": 0, "expiradas": 0, "somaSegundosAteFill": 0.0}
        self.fall_veto_stats = {"entradasVetadas": 0, "saidasAntecipadas": 0}
        self.last_vetoed_hour_ms = None
        os.makedirs(base_dir, exist_ok=True)
        self._restore_last_scan()
        self._restore_limit_stats()
        self._restore_fall_veto_stats()

    # ----------------------------------------------------------- arquivos
    def _path(self, name):
        return os.path.join(self.base_dir, name)

    def _append(self, name, row):
        with open(self._path(name), "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")

    def _restore_last_scan(self):
        """D-502: funil/ciclos começam em zero a cada processo; só o resumo do
        último scan do processo anterior é mantido até o primeiro ciclo novo."""
        path = self._path("estado.json")
        if not os.path.exists(path):
            return
        try:
            with open(path, "r", encoding="utf-8") as state_handle:
                previous_state = json.load(state_handle)
            self.ultimo_scan = previous_state.get("ultimoScan")
        except Exception:
            pass   # estado corrompido: segue sem o último scan

    def _restore_limit_stats(self):
        """D-210: taxa de preenchimento acumulada entre processos (relida do log)."""
        path = self._path(LIMIT_LOG)
        if not os.path.exists(path):
            return
        with open(path, "r", encoding="utf-8", errors="replace") as limit_handle:
            for line in limit_handle:
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                self._count_limit_row(row)

    def _restore_fall_veto_stats(self):
        """D-021: entradas vetadas e saídas antecipadas acumuladas entre processos."""
        path = self._path(FALL_VETO_LOG)
        if not os.path.exists(path):
            return
        with open(path, "r", encoding="utf-8", errors="replace") as veto_handle:
            for line in veto_handle:
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(row, dict):
                    continue
                if row.get("evento") == "entrada_vetada":
                    self.fall_veto_stats["entradasVetadas"] += 1
                    self.last_vetoed_hour_ms = row.get("horaDetectorMs")
                elif row.get("evento") == "saida_antecipada":
                    self.fall_veto_stats["saidasAntecipadas"] += 1

    def _count_limit_row(self, row):
        outcome = row.get("evento") if isinstance(row, dict) else None
        if outcome == "colocada":
            self.limit_stats["colocadas"] += 1
        elif outcome == "preenchida":
            self.limit_stats["preenchidas"] += 1
            self.limit_stats["somaSegundosAteFill"] += float(_num(row.get("segundosAteFill")) or 0.0)
        elif outcome == "expirada":
            self.limit_stats["expiradas"] += 1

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

    def on_mining_skipped(self, scouts_without_mining, every_n_scouts):
        """D-403: ciclo no cooldown da IA sem varredura (o radar anterior é mantido)."""
        if self._cycle is None:
            self.begin_cycle()
        self._cycle["mineracaoPulada"] = True
        self._set_result(f"AGUARDANDO COOLDOWN DA IA (varredura pulada {scouts_without_mining}/{every_n_scouts})")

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

    # ------------------------------------------------ entrada limit (D-210)
    def _limit_row(self, outcome, coin, **fields):
        now = float(self._clock())
        row = {"hora": _iso(now), "epoch": now, "evento": outcome, "moeda": coin}
        row.update({key: (_num(value) if key != "status" else value) for key, value in fields.items()})
        self._append(LIMIT_LOG, row)
        self._count_limit_row(row)
        return row

    def on_limit_placed(self, coin, signal_price, limit_price, quantity, placed_epoch, expires_epoch):
        self._limit_row("colocada", coin, precoSinal=signal_price, precoLimite=limit_price, qtd=quantity,
                        colocadaEpoch=placed_epoch, expiraEpoch=expires_epoch)
        validity_minutes = (float(expires_epoch) - float(placed_epoch)) / 60.0
        self.event("limite", moeda=coin, preco=limit_price,
                   detalhe=(f"Ordem limit colocada: {quantity} {coin} @ {float(limit_price):.8g} "
                            f"(sinal {float(signal_price):.8g}, válida {validity_minutes:.0f} min)"))
        self._set_result(f"ORDEM LIMIT COLOCADA: {coin}")

    def on_limit_filled(self, coin, limit_price, fill_price, seconds_to_fill, quantity):
        self._limit_row("preenchida", coin, precoLimite=limit_price, precoFill=fill_price,
                        segundosAteFill=seconds_to_fill, qtd=quantity)
        self.event("limite", moeda=coin, preco=fill_price,
                   detalhe=f"Ordem limit preenchida @ {float(fill_price):.8g} em {float(seconds_to_fill) / 60:.1f} min")

    def on_limit_expired(self, coin, limit_price, lowest_seen=None, final_status="EXPIRED"):
        self._limit_row("expirada", coin, precoLimite=limit_price, precoMinimoVisto=lowest_seen,
                        status=str(final_status or "EXPIRED"))
        lowest_text = f"; mínima vista {float(lowest_seen):.8g}" if _num(lowest_seen) is not None else ""
        status_label = LIMIT_STATUS_LABELS.get(str(final_status or "").upper(), "sem confirmação")
        self.event("limite", moeda=coin, preco=limit_price,
                   detalhe=f"Ordem limit {status_label} sem fill{lowest_text}")
        self._set_result(f"ORDEM LIMIT EXPIRADA: {coin}")

    def limit_summary(self, strategy=None):
        """Bloco ``entradaLimit`` do estado: contagens acumuladas e a ordem pendente."""
        filled = self.limit_stats["preenchidas"]
        resolved = filled + self.limit_stats["expiradas"]
        pending_entry = getattr(strategy, "pending_limit_entry", None) if strategy is not None else None
        pending_summary = None
        if isinstance(pending_entry, dict):
            pending_summary = {
                "moeda": pending_entry.get("coin"),
                "precoSinal": _num(pending_entry.get("signal_price")),
                "precoLimite": _num(pending_entry.get("limit_price")),
                "qtd": _num(pending_entry.get("quantity")),
                "colocadaEpoch": _num(pending_entry.get("placed_at")),
                "expiraEpoch": _num(pending_entry.get("expires_at")),
                "bloqueadoUSDT": round(float(self.client.wallet.locked(self.quote)), 8),
            }
        return {
            "colocadas": self.limit_stats["colocadas"],
            "preenchidas": filled,
            "expiradas": self.limit_stats["expiradas"],
            "taxaPreenchimentoPct": round(filled / resolved * 100.0, 2) if resolved else None,
            "tempoMedioAteFillSeg": round(self.limit_stats["somaSegundosAteFill"] / filled, 1) if filled else None,
            "pendente": pending_summary,
        }

    # ------------------------------------------------ modo queda D1 (D-021)
    def on_fall_veto(self, coins, fraction, hour_ms=None, active_until_epoch=None):
        """Entrada vetada pelo detector; conta no máximo 1 por vela de 1h do detector."""
        fraction_text = f"{float(fraction) * 100:.1f}%" if _num(fraction) is not None else "n/d"
        self._set_result(f"MODO QUEDA: entrada vetada (amplitude {fraction_text})")
        if hour_ms is not None and hour_ms == self.last_vetoed_hour_ms:
            return False
        self.last_vetoed_hour_ms = hour_ms
        self.fall_veto_stats["entradasVetadas"] += 1
        now = float(self._clock())
        coin_list = [str(coin) for coin in (coins or []) if coin]
        self._append(FALL_VETO_LOG, {"hora": _iso(now), "epoch": now, "evento": "entrada_vetada",
                                     "moedas": coin_list, "fracaoAbaixoEma": _num(fraction),
                                     "horaDetectorMs": hour_ms, "ativoAteEpoch": _num(active_until_epoch)})
        self.event("veto_queda", moeda=coin_list[0] if coin_list else None,
                   detalhe=f"Entrada vetada (modo queda): amplitude {fraction_text} abaixo da EMA; "
                           f"candidatas {','.join(coin_list)}")
        return True

    def on_fall_exit(self, coin, price, pl_pct, fraction=None):
        """Saída antecipada a mercado com o detector ligado."""
        fraction_text = f"{float(fraction) * 100:.1f}%" if _num(fraction) is not None else "n/d"
        self.fall_veto_stats["saidasAntecipadas"] += 1
        now = float(self._clock())
        self._append(FALL_VETO_LOG, {"hora": _iso(now), "epoch": now, "evento": "saida_antecipada", "moeda": coin,
                                     "preco": _num(price), "plPct": _num(pl_pct), "fracaoAbaixoEma": _num(fraction)})
        self.event("saida_queda", moeda=coin, preco=price, pl_pct=pl_pct,
                   detalhe=f"Saída antecipada (modo queda): {coin} P/L {float(pl_pct):+.2f}% | amplitude {fraction_text}")
        self._set_result(f"MODO QUEDA: saída antecipada de {coin} ({float(pl_pct):+.2f}%)")

    def fall_veto_summary(self, strategy=None):
        """Bloco ``vetoQueda`` do estado (contrato D-021 lido pelo painel)."""
        params = getattr(strategy, "params", None) if strategy is not None else None
        if params is None:
            from binance_trade_bot.strategies.profit_gain_params import ProfitGainParams
            params = ProfitGainParams()
        detector = getattr(strategy, "fall_detector", None) if strategy is not None else None
        detector_state = detector.export_state() if detector is not None else {}
        is_on = bool(detector_state.get("ligado")) and detector is not None
        active_until_epoch = _num(detector_state.get("ativo_ate_epoch"))
        updated_epoch = _num(detector_state.get("atualizado_epoch"))
        fraction = _num(detector_state.get("fracao"))
        return {
            "ligado": is_on,
            "fracaoAbaixoEma": round(fraction, 4) if fraction is not None else None,
            "moedasAvaliadas": int(detector_state.get("moedas") or 0),
            "limiteFracao": float(params.fall_veto_breadth_min_fraction),
            "emaHoras": int(params.fall_veto_breadth_ema_hours),
            "esperaHoras": int(params.fall_veto_hold_hours),
            "ativoAte": _iso(active_until_epoch) if (is_on and active_until_epoch is not None) else None,
            "entradasVetadas": int(self.fall_veto_stats["entradasVetadas"]),
            "saidasAntecipadas": int(self.fall_veto_stats["saidasAntecipadas"]),
            "atualizadoEm": _iso(updated_epoch) if updated_epoch is not None else None,
        }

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
        if not cycle.get("mineracaoPulada"):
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
        pending_entry = getattr(strategy, "pending_limit_entry", None)
        if isinstance(pending_entry, dict):
            return f"ORDEM LIMIT PENDENTE: {pending_entry.get('coin')} @ {float(pending_entry.get('limit_price') or 0):.8g}"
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
        # USDT livre + reservado por ordem limit aberta (D-210): a reserva continua sendo USDT
        usdt = float(wallet.balance(self.quote)) + float(wallet.locked(self.quote))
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
            "entradaLimit": self.limit_summary(strategy),
            "vetoQueda": self.fall_veto_summary(strategy),
        }

    def write_state(self, strategy=None, now=None):
        state = self.snapshot(strategy, now=now)
        atomic_write_json(self._path("estado.json"), state, ensure_ascii=False, indent=2)
        return state
