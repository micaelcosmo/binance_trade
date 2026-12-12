"""Tabelas do relatório ``simulation/reports/ensaio-001.md`` a partir dos JSON de ``reports/ensaio-001/``.

    python -m simulation.ensaio.relatorio > D:/binance_trade_work/tmp/ensaio_tabelas.md
"""
from __future__ import annotations

import glob
import json
import os
import sys

from simulation.ensaio.cenarios import HISTORICAL_STARTS
from simulation.ensaio.rodar import REPORT_DIR

DAY_MS = 86_400_000


def load_reports(report_dir=REPORT_DIR):
    reports = {}
    for path in sorted(glob.glob(os.path.join(report_dir, "*.json"))):
        name = os.path.splitext(os.path.basename(path))[0]
        if name == "paridade" or name.startswith("engine_") or name.endswith("_auditoria"):
            continue
        with open(path, encoding="utf-8") as handle:
            reports[name] = json.load(handle)
    return reports


def basket_return(start_text, days=25.0):
    """Retorno médio das 11 moedas (close final / open inicial) — classifica o regime da janela."""
    from simulation import data as sim_data
    from simulation.ensaio.mercado import COINS, date_to_ms
    start_ms = date_to_ms(start_text)
    end_ms = start_ms + int(days * DAY_MS)
    returns = []
    for coin_symbol in COINS:
        frame = sim_data.load(f"{coin_symbol}USDT", "1h")
        inside = frame[(frame.open_time >= start_ms) & (frame.open_time < end_ms)]
        if len(inside):
            returns.append(float(inside.close.iloc[-1]) / float(inside.open.iloc[0]) - 1)
    return 100 * sum(returns) / len(returns) if returns else float("nan")


def regime_label(basket_pct):
    if basket_pct <= -8:
        return "queda"
    if basket_pct >= 8:
        return "alta"
    return "lateral"


def touched_text(report, target):
    touch = report["tocou"].get(str(target)) or report["tocou"].get(target)
    return f"sim (d{touch['dias']:.1f})" if touch else "não"


def main_table(reports, names):
    lines = ["| cenário | início | regime (cesta) | final USDT | retorno | 13 | 14 | 15 | DD máx | trades | taxas | % em USDT | violações | tempo |",
             "|---|---|---|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|"]
    for name in names:
        report = reports.get(name)
        if report is None:
            continue
        if "erro_harness" in report:
            lines.append(f"| {name} | erro do harness: {report['erro_harness'][:80]} |||||||||||||")
            continue
        regime = ""
        base_name = name.split("_semextras")[0].split("_iadet")[0]
        if base_name in HISTORICAL_STARTS:
            basket_pct = basket_return(HISTORICAL_STARTS[base_name])
            regime = f"{regime_label(basket_pct)} ({basket_pct:+.0f}%)"
        lines.append(f"| {name} | {report['inicio']} | {regime} | {report['saldo_final']:.2f} | {report['retorno_pct']:+.2f}% | "
                     f"{touched_text(report, 13.0)} | {touched_text(report, 14.0)} | {touched_text(report, 15.0)} | "
                     f"{report['drawdown_max_pct']:.1f}% | {report['trades']} | {report['taxas_usdt']:.3f} | "
                     f"{report['pct_tempo_usdt']:.0f}% | {len(report['violacoes'])} | {report['segundos']:.0f}s |")
    return "\n".join(lines)


def main():
    reports = load_reports()
    historical = [name for name in reports if name.startswith("h") and "_" in name
                  and not name.endswith("_semextras") and not name.endswith("_iadet")]
    print("## Históricos (extras do papel ligados, IA stub)\n")
    print(main_table(reports, historical))
    print("\n## Históricos sem extras (veto D1 e entrada limit desligados = comportamento do modo real)\n")
    print(main_table(reports, [name for name in reports if name.endswith("_semextras")]))
    print("\n## Históricos com a IA determinística do ag-llm\n")
    print(main_table(reports, [name for name in reports if name.endswith("_iadet")]))
    print("\n## Sintéticos adversariais\n")
    print(main_table(reports, [name for name in reports if name.startswith("s")]))
    engine_path = os.path.join(REPORT_DIR, "engine_resultados.json")
    engine = json.load(open(engine_path, encoding="utf-8")) if os.path.exists(engine_path) else {}
    print("\n## T-139: configs congeladas no bot real (papel, 11 USDT, trava de meta externa em 13)\n")
    print("| janela | config | bot: trava acionada em | bot saldo d25 (com trava) | bot trades | engine tocou 13 | engine saldo d25 | engine trades |")
    print("|---|---|---|---:|---:|---|---:|---:|")
    for name in sorted(name for name in reports if name.startswith("t139")):
        report = reports[name]
        label, window = name[4], name[6:]
        engine_row = engine.get(window, {}).get(f"cfg{label}", {})
        if "erro_harness" in report:
            print(f"| {window} | {label} | erro do harness ||||||")
            continue
        engine_touch = "sim" if engine_row.get("final_com_trava", 0) >= 13.0 - 1e-9 else "não"
        print(f"| {window} | {label} | {report.get('trava_acionada') or 'não tocou'} | {report['saldo_final']:.2f} | "
              f"{report['trades']} | {engine_touch} {engine_row.get('tocou13') or ''} | "
              f"{engine_row.get('final_com_trava', float('nan')):.2f} | {engine_row.get('trades', '')} |")
    print("\n## Paridade (bot real sem extras × engine, 11 USDT, 25 d)\n")
    print("| janela | bot trades | bot retorno | engine trades | engine retorno | casados (±2 h, mesma moeda) | só bot | só engine |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|")
    from simulation.ensaio.paridade import match_trades
    for name, row in engine.items():
        bot_report = reports.get(f"{name}_semextras")
        if bot_report is None or "erro_harness" in bot_report:
            continue
        matched, bot_only, engine_only = match_trades(bot_report["trades_lista"], row["base_lista"])
        print(f"| {name} | {bot_report['trades']} | {bot_report['retorno_pct']:+.2f}% | {row['base_trades']} | "
              f"{(row['base_final'] / 11.0 - 1) * 100:+.2f}% | {len(matched)} | {len(bot_only)} | {len(engine_only)} |")
    print("\n## IA: stub × determinística (ag-llm), extras ligados\n")
    print("| janela | stub: entradas / retorno | determinística: entradas / retorno / chamadas ao modelo |")
    print("|---|---|---|")
    for name in sorted(name for name in reports if name.endswith("_iadet")):
        base_name = name[: -len("_iadet")]
        stub, deterministic = reports.get(base_name), reports[name]
        if stub is None or "erro_harness" in deterministic:
            continue
        print(f"| {base_name} | {stub['compras']} / {stub['retorno_pct']:+.2f}% | {deterministic['compras']} / "
              f"{deterministic['retorno_pct']:+.2f}% / {deterministic.get('chamadas_modelo')} |")
    print("\n## Violações\n")
    for name, report in reports.items():
        for violation in report.get("violacoes", []):
            print(f"- **{name}** {violation['instante']} `{violation['tipo']}`: {violation['detalhe']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
