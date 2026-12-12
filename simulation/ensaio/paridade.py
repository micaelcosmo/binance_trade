"""Paridade bot real × ``simulation/engine.py`` nas mesmas janelas (sem os extras do papel).

A engine roda via ``simulation.modo_queda.run_window`` (mesma carteira: 1 posição, all-in 99%, mínimo
5 USDT, veto abaixo de 5,10, taxa 0,1% + slippage 0,05%) com ``PROFIT_GAIN_ATUAL`` (Porteiro atual + gate
SMA200 do ativo) e sem modo queda, saldo inicial 11 USDT. O bot real vem dos JSON ``*_semextras`` do ensaio.

    python -m simulation.ensaio.paridade            # lê simulation/reports/ensaio-001/*_semextras.json
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import sys

from simulation.ensaio.cenarios import HISTORICAL_STARTS
from simulation.ensaio.rodar import REPORT_DIR

DAY_MS = 86_400_000
MATCH_TOLERANCE_MS = 2 * 3_600_000


def engine_window(start_text, days=25.0, initial_usdt=11.0):
    from simulation import modo_queda
    universe = modo_queda.load_universe("sim")
    prepared = modo_queda.prepare(universe, modo_queda.PROFIT_GAIN_ATUAL, modo_queda.SEM_QUEDA)
    start_ms = modo_queda.date_to_ms(start_text)
    end_ms = start_ms + int(days * DAY_MS)
    return modo_queda.run_window(prepared, start_ms, end_ms, initial_usdt=initial_usdt, keep_trades=True)


def _text(time_ms):
    return datetime.datetime.fromtimestamp(time_ms / 1000, tz=datetime.timezone.utc).strftime("%m-%d %H:%M")


def match_trades(bot_trades, engine_trades):
    """Casa trades do bot e da engine: mesma moeda e entrada a até 2 h."""
    bot_trades = [trade for trade in bot_trades if trade.get("entrada")]
    matched, bot_only, used_engine = [], [], set()
    for trade in bot_trades:
        entry_ms = trade["entrada"] * 1000
        candidate = next((index for index, engine_trade in enumerate(engine_trades)
                          if index not in used_engine and engine_trade["simbolo"] == f"{trade['moeda']}USDT"
                          and abs(engine_trade["entrada"] - entry_ms) <= MATCH_TOLERANCE_MS), None)
        if candidate is None:
            bot_only.append(trade)
        else:
            used_engine.add(candidate)
            matched.append((trade, engine_trades[candidate]))
    engine_only = [engine_trade for index, engine_trade in enumerate(engine_trades) if index not in used_engine]
    return matched, bot_only, engine_only


def compare(name, report_dir=REPORT_DIR):
    path = os.path.join(report_dir, f"{name}_semextras.json")
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as handle:
        bot_report = json.load(handle)
    engine_result = engine_window(HISTORICAL_STARTS[name], bot_report.get("dias", 25.0), bot_report["saldo_inicial"])
    bot_trades = [trade for trade in bot_report["trades_lista"] if trade.get("entrada")]
    engine_trades = engine_result["trades"]
    matched, bot_only = [], []
    used_engine = set()
    for trade in bot_trades:
        entry_ms = trade["entrada"] * 1000
        coin_symbol = f"{trade['moeda']}USDT"
        candidate = next((index for index, engine_trade in enumerate(engine_trades)
                          if index not in used_engine and engine_trade["simbolo"] == coin_symbol
                          and abs(engine_trade["entrada"] - entry_ms) <= MATCH_TOLERANCE_MS), None)
        if candidate is None:
            bot_only.append(trade)
        else:
            used_engine.add(candidate)
            matched.append((trade, engine_trades[candidate]))
    engine_only = [engine_trade for index, engine_trade in enumerate(engine_trades) if index not in used_engine]
    return {
        "janela": name, "inicio": HISTORICAL_STARTS[name],
        "bot_trades": bot_report["trades"], "bot_retorno_pct": bot_report["retorno_pct"],
        "engine_trades": engine_result["trade_count"], "engine_retorno_pct": round(engine_result["return_pct"], 2),
        "engine_final": round(engine_result["final_usdt"], 4), "bot_final": bot_report["saldo_final"],
        "casados": len(matched), "so_bot": len(bot_only), "so_engine": len(engine_only),
        "detalhe_casados": [{"moeda": bot["moeda"], "entrada_bot": _text(bot["entrada"] * 1000),
                             "entrada_engine": _text(engine["entrada"]), "motivo_bot": bot.get("motivo"),
                             "motivo_engine": engine["motivo"], "ret_bot": bot.get("pl_fill_pct"),
                             "ret_engine": engine["ret_pct"]} for bot, engine in matched],
        "detalhe_so_bot": [{"moeda": trade["moeda"], "entrada": _text(trade["entrada"] * 1000),
                            "motivo": trade.get("motivo"), "ret": trade.get("pl_fill_pct")} for trade in bot_only],
        "detalhe_so_engine": [{"moeda": trade["simbolo"][:-4], "entrada": _text(trade["entrada"]),
                               "motivo": trade["motivo"], "ret": trade["ret_pct"]} for trade in engine_only],
    }


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--saida", default=os.path.join(REPORT_DIR, "paridade.json"))
    arguments = parser.parse_args(argv)
    rows = []
    for name in HISTORICAL_STARTS:
        row = compare(name)
        if row is None:
            print(f"{name}: sem JSON do bot (_semextras)")
            continue
        rows.append(row)
        print(f"{name}: bot {row['bot_trades']} trades {row['bot_retorno_pct']:+.2f}% | engine {row['engine_trades']} "
              f"trades {row['engine_retorno_pct']:+.2f}% | casados {row['casados']} só bot {row['so_bot']} "
              f"só engine {row['so_engine']}", flush=True)
    with open(arguments.saida, "w", encoding="utf-8") as handle:
        json.dump(rows, handle, ensure_ascii=False, indent=1, default=str)
    return 0


if __name__ == "__main__":
    sys.exit(main())


def engine_all(output_path=None):
    """Engine nas 9 janelas: profit_gain atual sem modo queda (paridade, 11 USDT) e as configs congeladas
    A/B do T-139 com trava de meta de 13 USDT (``objetivo_25d.run_goal_window``)."""
    from simulation import modo_queda, objetivo_25d
    from simulation.ensaio.cenarios import FROZEN_CONFIGS, frozen_candidate
    output_path = output_path or os.path.join(REPORT_DIR, "engine_resultados.json")
    universe = modo_queda.load_universe("sim")
    baseline = modo_queda.prepare(universe, modo_queda.PROFIT_GAIN_ATUAL, modo_queda.SEM_QUEDA)
    frozen = {label: objetivo_25d.prepare_variant("sim", frozen_candidate(label)) for label in FROZEN_CONFIGS}
    results = {}
    for name, start_text in HISTORICAL_STARTS.items():
        start_ms = modo_queda.date_to_ms(start_text)
        end_ms = start_ms + 25 * DAY_MS
        base_result = modo_queda.run_window(baseline, start_ms, end_ms, initial_usdt=11.0, keep_trades=True)
        row = {"inicio": start_text, "base_final": base_result["final_usdt"], "base_trades": base_result["trade_count"],
               "base_lista": base_result["trades"]}
        base_goal = objetivo_25d.run_goal_window(baseline, start_ms, end_ms, initial_usdt=11.0)
        row["base_tocou"] = {str(goal): (None if touch is None else _text(touch[0]))
                             for goal, touch in base_goal["touches"].items()}
        for label, prepared in frozen.items():
            goal_result = objetivo_25d.run_goal_window(prepared, start_ms, end_ms, initial_usdt=11.0,
                                                       stop_at_goal=13.0, keep_trades=True)
            touch = goal_result["touches"].get(13.0)
            row[f"cfg{label}"] = {"final_com_trava": goal_result["final_usdt"], "trades": goal_result["trade_count"],
                                  "tocou13": None if touch is None else _text(touch[0]), "parou": goal_result["parou"]}
        results[name] = row
        print(name, round(row["base_final"], 3), row["base_trades"],
              {label: (round(row[f'cfg{label}']['final_com_trava'], 3), row[f'cfg{label}']['trades'],
                       row[f'cfg{label}']['tocou13']) for label in frozen}, flush=True)
    with open(output_path, "w", encoding="utf-8") as handle:
        json.dump(results, handle, ensure_ascii=False, indent=1, default=str)
    return results
