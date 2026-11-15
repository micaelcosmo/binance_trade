"""Aprovador de métricas: a estratégia de compra e o analisador de venda acertam?

Roda o motor da simulação (simulation/engine.py, o mesmo das sim-001/002) numa janela histórica
de 5 h a 10 dias e julga cada decisão pelo que o preço fez DEPOIS dela:

- compra certa  = o preço bateu o alvo da estratégia (ativação do trailing) antes do stop, em 24 h;
- venda correta = stop que protegeu (o preço não voltou ao preço de compra em 24 h) ou venda no
  lucro sem perder mais de 2% de alta nas 24 h seguintes.

Cada lado é APROVADO com ≥ 60% de acerto (mínimo de 3 decisões avaliáveis); o lucro da janela é
informativo (meta de referência: 5% a cada 10 dias). A janela é "tocada" vela a vela gravando o
diário no formato do modo papel (UNIT-013) em data/aprovador/<execução>/; o painel mostra em
http://127.0.0.1:5055/aprovador.

    PYTHONUTF8=1 .venv/Scripts/python -m simulation.aprovador --janela 10d
    ... --janela 5h --fim "2026-10-20 12:00"      # fim da janela (UTC); padrão = último dado
    ... --janela 3d --params sem-regime --ritmo 0.02
    ... --atualizar                               # baixa velas públicas até agora antes
"""
from __future__ import annotations

import argparse
import dataclasses
import datetime
import glob
import json
import os
import re
import sys
import time

import numpy

from simulation import data as market_data
from simulation import engine

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUTPUT_DIR = os.path.join(ROOT, "data", "aprovador")
CANDLE_MS = 15 * 60 * 1000
CANDLES_PER_HOUR = 4
TARGET_PCT_PER_10_DAYS = 4.0   # meta do Micael (2026-11-11 23:45): ≥ 4% a cada 10 dias
MIN_WINDOW_HOURS, MAX_WINDOW_HOURS = 5, 240
MIN_ENTRY_BALANCE_USDT = 5.1     # ProfitGainParams.min_entry_balance (veto da corretora no live)
ENTRY_FRACTION = 0.99            # ProfitGainParams.entry_balance_fraction

# avaliação das decisões (pedido do Micael: testar se a compra e o analisador de venda funcionam)
EVALUATION_HORIZON_HOURS = 24    # quanto tempo olhar depois de cada decisão
RISE_AFTER_SALE_PCT = 2.0        # venda no lucro é "cedo" se o preço subiu mais que isto depois
MIN_HIT_RATE_PCT = 60.0          # acerto mínimo para aprovar compra / venda
MIN_DECISIONS = 3                # abaixo disso o lado fica INCONCLUSIVO

STRATEGIES_DIR = os.path.join(ROOT, "simulation", "estrategias")
ROUND_STEP_DAYS_DEFAULT = 2

PRESETS = {
    # o que o bot usa hoje (v3.11.0+): Porteiro atual + gate SMA200 do ativo ligado
    "atual": engine.BASELINE.with_(name="atual (live)", gate_sma200="asset"),
    "sem-regime": engine.BASELINE.with_(name="sem gate SMA200 (antes da v3.11)"),
    "sim001": engine.BASELINE.with_(name="recomendada sim-001", gate_sma200="asset", trail_drop=0.2, stop_mult=3.0),
}

def load_saved_strategies() -> dict:
    """Estratégias salvas pelo calibrador (simulation/estrategias/*.json) viram presets do aprovador."""
    saved = {}
    candidate_paths = glob.glob(os.path.join(ROOT, "simulation", "candidatas", "*.json"))
    for strategy_path in sorted(glob.glob(os.path.join(STRATEGIES_DIR, "*.json")) + candidate_paths):
        try:
            with open(strategy_path, encoding="utf-8") as strategy_file:
                strategy = json.load(strategy_file)
            preset_name = os.path.splitext(os.path.basename(strategy_path))[0]
            saved[preset_name] = engine.Params(**{**strategy["params"], "name": strategy.get("nome", preset_name)})
        except (OSError, ValueError, KeyError, TypeError) as error:
            print(f"[aviso] estratégia ignorada {strategy_path}: {error}", flush=True)
    return saved


PRESETS.update(load_saved_strategies())

EXIT_REASON_LABELS = {
    "TAKE_PROFIT": "trailing", "STOP_LOSS_DINAMICO": "stop_atr", "STOP_DESASTRE": "disaster",
    "FIM_DADOS": "fim_dos_dados", "FIM_JANELA": "fim_da_janela", "TP_ALVO": "alvo", "TIMEOUT": "timeout",
}
BUY_EVALUATION_LABELS = {
    "certa": "compra certa (alvo antes do stop)", "errada": "compra errada (stop antes do alvo)",
    "indefinida": "compra indefinida (nem alvo nem stop em 24 h)", "sem_dados": "compra sem dados suficientes",
}


# ---------------------------------------------------------------------------------- utilidades
def parse_window_hours(window_text: str) -> float:
    match = re.fullmatch(r"\s*(\d+(?:[.,]\d+)?)\s*([hd])\s*", window_text.lower())
    if not match:
        raise SystemExit("janela inválida: use 5h, 12h, 1d, 3d, 10d…")
    amount = float(match.group(1).replace(",", "."))
    hours = amount * (24 if match.group(2) == "d" else 1)
    if not MIN_WINDOW_HOURS <= hours <= MAX_WINDOW_HOURS:
        raise SystemExit(f"janela fora do intervalo: {MIN_WINDOW_HOURS} h a {MAX_WINDOW_HOURS // 24} d")
    return hours


def iso_from_ms(timestamp_ms: float) -> str:
    return datetime.datetime.fromtimestamp(timestamp_ms / 1000).astimezone().isoformat(timespec="seconds")


def now_iso() -> str:
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def available_symbols() -> list:
    suffix = "_15m.csv.gz"
    paths = glob.glob(os.path.join(market_data.DATA_DIR, "*" + suffix))
    return sorted(os.path.basename(path)[:-len(suffix)] for path in paths)


def load_features(symbols) -> dict:
    btc_daily = market_data.load("BTCUSDT", "1d")
    features_by_symbol = {}
    for symbol in symbols:
        try:
            features_by_symbol[symbol] = engine.build_features(
                symbol, market_data.load(symbol, "15m"), market_data.load(symbol, "1h"),
                market_data.load(symbol, "4h"), market_data.load(symbol, "1d"), btc_daily)
        except FileNotFoundError:
            print(f"[aviso] sem dados para {symbol}", flush=True)
    return features_by_symbol


def coin_of(symbol: str) -> str:
    return symbol[:-len("USDT")]


class Journal:
    """Grava o diário no formato da UNIT-013 (estado.json atômico + .jsonl em append)."""

    def __init__(self, folder: str):
        self.folder = folder
        os.makedirs(folder, exist_ok=True)
        for name in ("eventos", "equity", "precos"):
            open(os.path.join(folder, name + ".jsonl"), "w", encoding="utf-8").close()

    def append(self, name: str, line: dict):
        with open(os.path.join(self.folder, name + ".jsonl"), "a", encoding="utf-8") as journal_file:
            journal_file.write(json.dumps(line, ensure_ascii=False) + "\n")

    def write_state(self, state: dict):
        temporary_path = os.path.join(self.folder, "estado.json.tmp")
        with open(temporary_path, "w", encoding="utf-8") as state_file:
            json.dump(state, state_file, ensure_ascii=False, indent=1)
        for _attempt in range(20):   # Windows: o painel pode estar lendo o arquivo
            try:
                os.replace(temporary_path, os.path.join(self.folder, "estado.json"))
                return
            except PermissionError:
                time.sleep(0.05)

    def read_state(self) -> dict:
        with open(os.path.join(self.folder, "estado.json"), encoding="utf-8") as state_file:
            return json.load(state_file)


def event(timestamp_ms: int, kind: str, coin=None, price=None, detail="", reason=None, profit_pct=None, **extra) -> dict:
    return dict(hora=iso_from_ms(timestamp_ms), epoch=timestamp_ms / 1000, tipo=kind, moeda=coin, preco=price,
                detalhe=detail, motivo=reason, plPct=profit_pct, **extra)


# ---------------------------------------------------------------------------------- avaliação
def evaluate_trade_decisions(trade, features, params) -> dict:
    """Julga a compra e a venda de um trade olhando o que o preço fez DEPOIS de cada decisão.

    Compra: bateu o alvo (ativação do trailing) antes do stop em EVALUATION_HORIZON_HOURS?
    Vela com alvo e stop juntos conta como stop (conservador).
    Venda: nas EVALUATION_HORIZON_HOURS seguintes — se vendeu no lucro, o preço subiu mais
    RISE_AFTER_SALE_PCT? (= cedo); se vendeu no prejuízo, voltou ao preço de compra? (= stop prematuro).
    """
    highs, lows, open_times = features.h, features.l, features.open_time
    horizon_candles = EVALUATION_HORIZON_HOURS * CANDLES_PER_HOUR
    entry_index = int(numpy.searchsorted(open_times, trade.entry_ts))
    target_price = trade.entry_price * (1 + params.trail_act / 100)
    stop_price = trade.entry_price * (1 - trade.stop_pct / 100)

    buy_evaluation, max_rise_pct, max_drop_pct = "indefinida", 0.0, 0.0
    buy_window_end = min(entry_index + horizon_candles, len(highs))
    for candle_index in range(entry_index, buy_window_end):
        max_rise_pct = max(max_rise_pct, (highs[candle_index] / trade.entry_price - 1) * 100)
        max_drop_pct = min(max_drop_pct, (lows[candle_index] / trade.entry_price - 1) * 100)
        if buy_evaluation == "indefinida":
            if lows[candle_index] <= stop_price:
                buy_evaluation = "errada"
            elif highs[candle_index] >= target_price:
                buy_evaluation = "certa"
    if buy_evaluation == "indefinida" and buy_window_end - entry_index < horizon_candles:
        buy_evaluation = "sem_dados"

    evaluation = {
        "moeda": coin_of(trade.symbol), "entradaEpoch": trade.entry_ts / 1000, "saidaEpoch": trade.exit_ts / 1000,
        "retPct": round(trade.ret_pct, 3), "compra": buy_evaluation,
        "mfe24hPct": round(max_rise_pct, 2), "mae24hPct": round(max_drop_pct, 2),
    }
    if trade.reason in ("FIM_DADOS", "FIM_JANELA"):
        evaluation.update(venda="nao_avaliada", vendaMotivo="posição ainda aberta no fim da janela")
        return evaluation

    after_sale_start = int(numpy.searchsorted(open_times, trade.exit_ts)) + 1
    after_sale_end = min(after_sale_start + horizon_candles, len(highs))
    if after_sale_end - after_sale_start < horizon_candles:
        evaluation.update(venda="sem_dados", vendaMotivo="menos de 24 h de mercado depois da venda")
        return evaluation

    highest_after_sale = float(highs[after_sale_start:after_sale_end].max())
    lowest_after_sale = float(lows[after_sale_start:after_sale_end].min())
    rise_after_sale_pct = (highest_after_sale / trade.exit_price - 1) * 100
    drop_after_sale_pct = (lowest_after_sale / trade.exit_price - 1) * 100
    evaluation.update(depoisAltaPct=round(rise_after_sale_pct, 2), depoisQuedaPct=round(drop_after_sale_pct, 2))
    if trade.ret_pct > 0:
        if rise_after_sale_pct >= RISE_AFTER_SALE_PCT:
            evaluation.update(venda="cedo", vendaMotivo=f"vendeu no lucro e o preço subiu mais {rise_after_sale_pct:.1f}% em 24 h")
        else:
            evaluation.update(venda="boa", vendaMotivo=f"vendeu no lucro e o preço não subiu mais que {RISE_AFTER_SALE_PCT:.0f}% "
                                                         f"(máx. {rise_after_sale_pct:+.1f}%)")
    elif highest_after_sale >= trade.entry_price:
        evaluation.update(venda="prematura", vendaMotivo="stop acionado e o preço voltou ao preço de compra em 24 h")
    else:
        evaluation.update(venda="correta", vendaMotivo=f"stop protegeu: o preço não voltou à compra (mín. {drop_after_sale_pct:+.1f}% depois)")
    return evaluation


def side_verdict(correct: list, wrong: list, extra: dict) -> dict:
    decided = len(correct) + len(wrong)
    hit_rate_pct = 100 * len(correct) / decided if decided else None
    if decided < MIN_DECISIONS:
        status = "INCONCLUSIVO"
    elif hit_rate_pct >= MIN_HIT_RATE_PCT:
        status = "APROVADA"
    else:
        status = "REPROVADA"
    return {"status": status, "acertos": len(correct), "erros": len(wrong),
            "taxaPct": None if hit_rate_pct is None else round(hit_rate_pct, 1), **extra}


def decisions_verdict(evaluations: list) -> dict:
    """Vereditos separados de compra e de venda a partir das avaliações por trade."""
    buy_verdict = side_verdict(
        [item for item in evaluations if item["compra"] == "certa"],
        [item for item in evaluations if item["compra"] == "errada"],
        {"indefinidas": sum(item["compra"] in ("indefinida", "sem_dados") for item in evaluations)})
    sell_verdict = side_verdict(
        [item for item in evaluations if item.get("venda") in ("boa", "correta")],
        [item for item in evaluations if item.get("venda") in ("cedo", "prematura")],
        {"cedo": sum(item.get("venda") == "cedo" for item in evaluations),
         "prematuras": sum(item.get("venda") == "prematura" for item in evaluations),
         "naoAvaliadas": sum(item.get("venda") in ("nao_avaliada", "sem_dados") for item in evaluations)})
    return {"compra": buy_verdict, "venda": sell_verdict}


def financial_verdict(return_pct: float, trade_count: int, window_hours: float) -> tuple:
    """Meta de lucro: ≥ 4% a cada 10 dias, proporcional à janela."""
    target_pct = TARGET_PCT_PER_10_DAYS * window_hours / 240
    if trade_count == 0:
        return "INCONCLUSIVO", target_pct, "nenhum trade na janela (não operou)"
    if return_pct >= target_pct:
        return "APROVADO", target_pct, f"retorno líquido {return_pct:+.2f}% ≥ meta {target_pct:.2f}%"
    return "REPROVADO", target_pct, f"retorno líquido {return_pct:+.2f}% < meta {target_pct:.2f}%"


def overall_status(decisions: dict, financial_status: str) -> str:
    """Rodada aprovada = lucro ≥ meta (4% a cada 10 dias, proporcional à janela).

    Os acertos de compra e venda são diagnóstico (mostram onde a estratégia erra), não reprovam
    uma janela lucrativa — decisão do Micael em 2026-11-12. Janela sem trade = reprovada (não operou).
    """
    return "APROVADO" if financial_status == "APROVADO" else "REPROVADO"


def mark_open_trades_to_market(trades: list, features_by_symbol: dict, params, window_end_ms: int) -> list:
    """Trade que ainda está aberto no fim da janela vale o preço do último candle fechado da janela.

    Sem isso o resultado da janela usaria a saída que só acontece DEPOIS dela (informação do futuro).
    Vendido a mercado com taxa e slippage, igual a uma saída normal.
    """
    marked = []
    for trade in trades:
        if trade.exit_ts < window_end_ms:
            marked.append(trade)
            continue
        features = features_by_symbol[trade.symbol]
        last_index = int(numpy.searchsorted(features.open_time, window_end_ms)) - 1
        if last_index < 0 or features.open_time[last_index] < trade.entry_ts:
            marked.append(trade)
            continue
        exit_price = float(features.c[last_index]) * (1 - params.slippage)
        net_multiplier = float((1 - params.fee) ** 2 * exit_price / float(trade.entry_price))
        marked.append(dataclasses.replace(
            trade, exit_ts=int(features.open_time[last_index]), exit_price=exit_price,
            ret_pct=(net_multiplier - 1) * 100, equity_factor=(1 - ENTRY_FRACTION) + ENTRY_FRACTION * net_multiplier,
            reason="FIM_JANELA"))
    return marked


def apply_min_balance_veto(trades: list, initial_balance: float) -> tuple:
    """Com saldo pequeno vale a regra do live: abaixo de 5,10 USDT a corretora veta a entrada."""
    balance, allowed = initial_balance, []
    for trade in trades:
        if balance < MIN_ENTRY_BALANCE_USDT:
            break
        allowed.append(trade)
        balance *= trade.equity_factor
    return allowed, len(trades) - len(allowed)


# ---------------------------------------------------------------------------------- execução
def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--janela", default="10d", help="5h a 10d (ex.: 5h, 1d, 10d)")
    parser.add_argument("--fim", help="fim da janela em UTC 'AAAA-MM-DD HH:MM' (padrão: último dado disponível)")
    parser.add_argument("--params", default="atual", choices=sorted(PRESETS))
    parser.add_argument("--moedas", help="lista separada por vírgula (padrão: todas de data/sim)")
    parser.add_argument("--saldo", type=float, default=11.0, help="patrimônio inicial em USDT (padrão 11, pedido do Micael)")
    parser.add_argument("--ritmo", type=float, default=0.03, help="segundos por vela de 15 min no replay (0 = instantâneo)")
    parser.add_argument("--atualizar", action="store_true", help="baixa velas públicas até agora antes de rodar")
    parser.add_argument("--rodadas", type=int, default=1,
                        help="quantas janelas seguidas rodar, recuando --passo dias a cada rodada (dados carregados uma vez)")
    parser.add_argument("--passo", type=float, default=ROUND_STEP_DAYS_DEFAULT, help="recuo em dias entre rodadas")
    parser.add_argument("--ritmo-ultima", type=float, default=None,
                        help="ritmo só da última rodada (as anteriores rodam instantâneas); padrão = --ritmo em todas")
    arguments = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    window_hours = parse_window_hours(arguments.janela)
    params = PRESETS[arguments.params]
    if arguments.moedas:
        symbols = [name.strip().upper() for name in arguments.moedas.split(",")]
        symbols = [symbol if symbol.endswith("USDT") else symbol + "USDT" for symbol in symbols]
    else:
        symbols = available_symbols()
    if arguments.atualizar:
        print("atualizando velas públicas…", flush=True)
        tomorrow = (datetime.date.today() + datetime.timedelta(days=1)).isoformat()
        market_data.main(["--end", tomorrow])
    features_by_symbol = load_features(symbols)
    if not features_by_symbol:
        raise SystemExit("sem dados em data/sim/ (rode python -m simulation.data)")

    last_available_ms = min(int(features.open_time[-1]) for features in features_by_symbol.values()) + CANDLE_MS
    if arguments.fim:
        requested_end = datetime.datetime.strptime(arguments.fim, "%Y-%m-%d %H:%M").replace(tzinfo=datetime.timezone.utc)
        latest_end_ms = min(int(requested_end.timestamp() * 1000), last_available_ms)
    else:
        latest_end_ms = last_available_ms
    latest_end_ms -= latest_end_ms % CANDLE_MS
    step_ms = int(arguments.passo * 24 * 3600 * 1000)
    window_ends = [latest_end_ms - round_number * step_ms for round_number in range(max(1, arguments.rodadas))]
    window_ends.reverse()   # roda do mais antigo para o mais recente: a última na tela é a mais atual

    approved_rounds = decided_rounds = 0
    rounds_started_at = now_iso()

    def write_rounds_progress(done_rounds: int, running: bool):
        progress = dict(params=arguments.params, janela=arguments.janela, total=len(window_ends), feitas=done_rounds,
                        aprovadas=approved_rounds, decididas=decided_rounds, emAndamento=running,
                        iniciadoEm=rounds_started_at, atualizadoEm=now_iso(), regua=70)
        temporary_path = os.path.join(OUTPUT_DIR, "rodadas.json.tmp")
        os.makedirs(OUTPUT_DIR, exist_ok=True)
        with open(temporary_path, "w", encoding="utf-8") as progress_file:
            json.dump(progress, progress_file, ensure_ascii=False)
        os.replace(temporary_path, os.path.join(OUTPUT_DIR, "rodadas.json"))

    write_rounds_progress(0, True)
    for round_number, window_end_ms in enumerate(window_ends, start=1):
        is_last_round = round_number == len(window_ends)
        pace = arguments.ritmo if (arguments.ritmo_ultima is None or is_last_round) else 0.0
        if is_last_round and arguments.ritmo_ultima is not None:
            pace = arguments.ritmo_ultima
        status = run_window(arguments, params, window_hours, window_end_ms, features_by_symbol, pace,
                            round_label=f"{round_number}/{len(window_ends)}",
                            show_on_screen=pace > 0 or is_last_round)
        if status != "INCONCLUSIVO":
            decided_rounds += 1
            approved_rounds += status == "APROVADO"
        write_rounds_progress(round_number, round_number < len(window_ends))
    if len(window_ends) > 1:
        rate = 100 * approved_rounds / decided_rounds if decided_rounds else 0.0
        print(f"RODADAS {arguments.params} · janela {arguments.janela}: {approved_rounds}/{decided_rounds} aprovadas ({rate:.0f}%) "
              f"· {len(window_ends) - decided_rounds} inconclusivas · régua ≥ 70%")
    return 0


def run_window(arguments, params, window_hours, window_end_ms, features_by_symbol, pace, round_label="1/1",
               show_on_screen=True) -> str:
    """Roda, toca e julga uma janela; grava a execução no histórico. Devolve o status da rodada."""
    window_start_ms = window_end_ms - int(window_hours * 3600 * 1000)
    run_id = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")[:-3] + f"-{arguments.janela}-{arguments.params}"
    journal = Journal(os.path.join(OUTPUT_DIR, run_id))

    # 1) roda a estratégia na janela (resultado exato) e avalia cada decisão
    all_trades = engine.run(params, features_by_symbol, window_start_ms, window_end_ms, initial=arguments.saldo)
    all_trades = mark_open_trades_to_market(all_trades, features_by_symbol, params, window_end_ms)
    trades, vetoed_entries = apply_min_balance_veto(all_trades, arguments.saldo)
    metrics = engine.metrics(trades)
    evaluation_by_trade = {id(trade): evaluate_trade_decisions(trade, features_by_symbol[trade.symbol], params) for trade in trades}

    # 2) toca a janela vela a vela gravando o diário
    replay_arguments = argparse.Namespace(**{**vars(arguments), "ritmo": pace})
    replay_window(replay_arguments, params, window_hours, window_start_ms, window_end_ms, run_id, journal,
                  features_by_symbol, trades, evaluation_by_trade,
                  on_first_state=(lambda: point_screen_to(run_id)) if show_on_screen else None)

    # 3) veredito
    return_pct = metrics["ret_total_pct"]
    financial_status, target_pct, financial_reason = financial_verdict(return_pct, metrics["n"], window_hours)
    evaluations = [evaluation_by_trade[id(trade)] for trade in trades]
    decisions = decisions_verdict(evaluations)
    status = overall_status(decisions, financial_status)

    def summary(side: dict) -> str:
        decided = side["acertos"] + side["erros"]
        rate = f" ({side['taxaPct']:.0f}%)" if side["taxaPct"] is not None else ""
        return f"{side['acertos']}/{decided}{rate}"

    reason = (f"{financial_reason} · compra {decisions['compra']['status'].lower()} {summary(decisions['compra'])} · "
              f"venda {decisions['venda']['status'].lower()} {summary(decisions['venda'])}")
    if vetoed_entries:
        reason += f" · saldo abaixo de {MIN_ENTRY_BALANCE_USDT} USDT: {vetoed_entries} entrada(s) vetada(s), o bot parou de operar"
    clean_metrics = {name: (None if isinstance(value, float) and not numpy.isfinite(value) else value) for name, value in metrics.items()}
    result = dict(
        status=status, motivo=reason, decisoes=decisions, meta=round(target_pct, 3), retornoPct=round(return_pct, 3),
        financeiro=dict(status=financial_status, motivo=financial_reason), metricas=clean_metrics, entradasVetadas=vetoed_entries,
        criterios=dict(horizonteH=EVALUATION_HORIZON_HOURS, altaDepoisPct=RISE_AFTER_SALE_PCT, taxaMinPct=MIN_HIT_RATE_PCT,
                       minDecisoes=MIN_DECISIONS, alvoPct=params.trail_act, metaPor10dPct=TARGET_PCT_PER_10_DAYS),
        rodada=round_label,
    )
    journal.append("eventos", event(window_end_ms, "fim", detail=f"{status} · {reason}", profit_pct=round(return_pct, 2)))
    final_state = journal.read_state()
    result["duracaoRealS"] = final_state.get("duracaoRealS")
    final_state.update(concluido=True, veredito=result, equity=arguments.saldo * (1 + return_pct / 100), pnlPct=return_pct,
                       atualizadoEm=now_iso(), heartbeatEpoch=time.time(), trades=metrics["n"], posicao=None,
                       avaliacoes=evaluations, decisoes=decisions)
    journal.write_state(final_state)
    if not show_on_screen:
        point_screen_to(run_id)   # rodada instantânea: a tela mostra a rodada já concluída (sem piscar)
    with open(os.path.join(OUTPUT_DIR, "historico.jsonl"), "a", encoding="utf-8") as history_file:
        history_file.write(json.dumps(dict(
            execucao=run_id, quando=now_iso(), janela=arguments.janela, params=arguments.params,
            inicioJanela=iso_from_ms(window_start_ms), fimJanela=iso_from_ms(window_end_ms),
            moedas=len(features_by_symbol), **result), ensure_ascii=False) + "\n")
    print(f"[{round_label}] {status}: {reason} · {metrics['n']} trades · drawdown {metrics['max_dd_pct']:.2f}% · {run_id}", flush=True)
    return status


def point_screen_to(run_id: str):
    """A tela /aprovador passa a mostrar esta execução (só depois que ela já tem estado gravado)."""
    temporary_path = os.path.join(OUTPUT_DIR, "atual.txt.tmp")
    with open(temporary_path, "w", encoding="utf-8") as current_run_file:
        current_run_file.write(run_id)
    os.replace(temporary_path, os.path.join(OUTPUT_DIR, "atual.txt"))


def replay_window(arguments, params, window_hours, window_start_ms, window_end_ms, run_id, journal,
                  features_by_symbol, trades, evaluation_by_trade, on_first_state=None):
    """Percorre a janela vela a vela e grava eventos, patrimônio, preços e estado (contrato UNIT-013)."""
    candle_times = numpy.arange(window_start_ms, window_end_ms, CANDLE_MS)
    candidates_mask = {symbol: engine.entry_mask(features, params.with_(gate_sma200="none"))
                       for symbol, features in features_by_symbol.items()}
    after_regime_mask = {symbol: engine.entry_mask(features, params) for symbol, features in features_by_symbol.items()}
    candle_index_by_time = {
        symbol: {int(open_time): position for position, open_time in enumerate(features.open_time)
                 if window_start_ms - CANDLE_MS <= open_time < window_end_ms + CANDLE_MS}
        for symbol, features in features_by_symbol.items()
    }

    def close_price(symbol, timestamp_ms):
        position = candle_index_by_time[symbol].get(int(timestamp_ms))
        return float(features_by_symbol[symbol].c[position]) if position is not None else None

    trade_by_entry_time = {trade.entry_ts: trade for trade in trades}
    trade_by_exit_time = {trade.exit_ts: trade for trade in trades}
    funnel = dict(varridas=0, candidatas=0, bloqueadasRegime=0, enviadasIA=0, aprovadasIA=0, compras=0, vendas=0)
    free_usdt, open_trade, equity_at_entry = arguments.saldo, None, arguments.saldo
    wins = losses = 0
    closed_evaluations = []
    started_at = time.time()
    coins = [coin_of(symbol) for symbol in features_by_symbol]
    base_state = dict(
        modo="aprovador", ia="oráculo da simulação (aprova tudo)", iniciadoEm=now_iso(), pid=os.getpid(),
        saldoInicialUSDT=arguments.saldo, execucao=run_id, params=arguments.params, paramsNome=params.name,
        janela=arguments.janela, janelaHoras=window_hours, inicioJanela=iso_from_ms(window_start_ms),
        fimJanela=iso_from_ms(window_end_ms), moedas=coins, velasTotal=len(candle_times))
    journal.append("eventos", event(window_start_ms, "inicio",
                                    detail=f"aprovador · janela {arguments.janela} · {len(coins)} moedas · params {arguments.params}"))

    for candle_number, candle_time in enumerate(candle_times, start=1):
        candle_time = int(candle_time)
        candidates = [symbol for symbol in features_by_symbol
                      if (position := candle_index_by_time[symbol].get(candle_time)) is not None and candidates_mask[symbol][position]]
        passed_regime = [symbol for symbol in candidates if after_regime_mask[symbol][candle_index_by_time[symbol][candle_time]]]
        funnel["varridas"] += len(features_by_symbol)
        funnel["candidatas"] += len(candidates)
        funnel["bloqueadasRegime"] += len(candidates) - len(passed_regime)
        cycle_result = "MERCADO VETADO: Filtro Matemático (Sem Agulhada)" if not candidates else None
        for symbol in candidates:
            journal.append("eventos", event(candle_time, "candidata", coin_of(symbol), close_price(symbol, candle_time),
                                            "passou no Porteiro (queda ≥ ATR, Bollinger, volume, EMA)"))
            if symbol not in passed_regime:
                journal.append("eventos", event(candle_time, "regime", coin_of(symbol), close_price(symbol, candle_time),
                                                "abaixo da SMA200 diária: compra bloqueada"))
                cycle_result = f"REGIME: {coin_of(symbol)} bloqueada"
        if passed_regime and open_trade is None:
            funnel["enviadasIA"] += len(passed_regime)

        entering_trade = trade_by_entry_time.get(candle_time)
        if entering_trade and open_trade is None:   # entrada na abertura da vela seguinte ao sinal
            funnel["aprovadasIA"] += 1
            funnel["compras"] += 1
            open_trade, equity_at_entry = entering_trade, free_usdt
            free_usdt *= 1 - ENTRY_FRACTION
            coin = coin_of(entering_trade.symbol)
            journal.append("eventos", event(candle_time, "ia", coin, entering_trade.entry_price, "oráculo aprovou (maior score do ciclo)"))
            journal.append("eventos", event(candle_time, "compra", coin, entering_trade.entry_price,
                                            f"market all-in (stop {entering_trade.stop_pct:.1f}%)"))
            cycle_result = f"COMPRA APROVADA: {coin}"

        position_state, position_value = None, 0.0
        if open_trade is not None:
            coin = coin_of(open_trade.symbol)
            current_price = close_price(open_trade.symbol, candle_time) or open_trade.entry_price
            target_price = open_trade.entry_price * (1 + params.trail_act / 100)
            stop_price = open_trade.entry_price * (1 - open_trade.stop_pct / 100)
            position_value = equity_at_entry * ENTRY_FRACTION * current_price / open_trade.entry_price
            journal.append("precos", dict(epoch=candle_time / 1000, moeda=coin, preco=current_price, alvo=target_price, stop=stop_price))
            position_state = dict(
                moeda=coin, simbolo=open_trade.symbol, qtd=equity_at_entry * ENTRY_FRACTION / open_trade.entry_price,
                precoCompra=open_trade.entry_price, precoAtual=current_price, alvo=target_price, stop=stop_price,
                disaster=open_trade.entry_price * (1 - params.disaster / 100), pico=None,
                plPct=(current_price / open_trade.entry_price - 1) * 100, desdeEpoch=open_trade.entry_ts / 1000)
            if trade_by_exit_time.get(candle_time) is open_trade:
                free_usdt = equity_at_entry * open_trade.equity_factor
                funnel["vendas"] += 1
                wins += int(open_trade.ret_pct > 0)
                losses += int(open_trade.ret_pct <= 0)
                exit_reason = EXIT_REASON_LABELS.get(open_trade.reason, open_trade.reason.lower())
                evaluation = evaluation_by_trade[id(open_trade)]
                closed_evaluations.append(evaluation)
                journal.append("eventos", event(
                    candle_time, "venda", coin, open_trade.exit_price,
                    f"saída por {exit_reason} · {BUY_EVALUATION_LABELS[evaluation['compra']]} · "
                    f"venda {evaluation['venda']}: {evaluation.get('vendaMotivo', '')}",
                    reason=exit_reason, profit_pct=round(open_trade.ret_pct, 2),
                    avaliacaoCompra=evaluation["compra"], avaliacaoVenda=evaluation["venda"]))
                cycle_result = f"VENDA {coin} ({exit_reason}) {open_trade.ret_pct:+.2f}%"
                open_trade, position_state, position_value = None, None, 0.0

        if cycle_result is None:
            cycle_result = "em posição" if open_trade else "candidatas sem entrada (cooldown/limite diário)"
        journal.append("eventos", event(candle_time, "scan", detail=f"varredura de {len(coins)} moedas"))
        equity = free_usdt + position_value
        journal.append("equity", dict(epoch=candle_time / 1000, equity=equity, usdt=free_usdt, posicao=position_value))
        journal.write_state({
            **base_state, "atualizadoEm": now_iso(), "heartbeatEpoch": time.time(), "relogioSimulado": iso_from_ms(candle_time),
            "velaAtual": candle_number, "usdt": free_usdt, "equity": equity, "pnlPct": (equity / arguments.saldo - 1) * 100,
            "trades": wins + losses, "ganhos": wins, "perdas": losses, "ciclos": candle_number, "posicao": position_state,
            "ultimoScan": dict(epoch=candle_time / 1000, moedas=len(coins), candidatas=len(candidates),
                               bloqueadasRegime=len(candidates) - len(passed_regime),
                               enviadasIA=len(passed_regime) if open_trade is None or entering_trade else 0,
                               aprovadasIA=1 if entering_trade else 0, resultado=cycle_result),
            "funil": funnel, "avaliacoes": closed_evaluations, "decisoes": decisions_verdict(closed_evaluations),
            "concluido": False, "duracaoRealS": round(time.time() - started_at, 1),
        })
        if on_first_state is not None and candle_number == 1:
            on_first_state()
        if arguments.ritmo > 0:
            time.sleep(arguments.ritmo)


if __name__ == "__main__":
    sys.exit(main())
