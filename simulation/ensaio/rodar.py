"""CLI do ensaio do bot real.

    python -m simulation.ensaio.rodar --listar
    python -m simulation.ensaio.rodar --cenario h07_2026-05 s01_crash30_posicao
    python -m simulation.ensaio.rodar --grupo historico --processos 4
    python -m simulation.ensaio.rodar --todos --processos 4
    python -m simulation.ensaio.rodar --cenario h03_2025-02 --dias 3 --auditoria   # confere o pré-filtro

Grupos: historico (extras ligados, IA stub), semextras, iadet (IA determinística do ag-llm), sintetico.
Saída: um JSON por cenário em ``simulation/reports/ensaio-001/`` e uma linha-resumo no terminal.
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import multiprocessing
import os
import sys
import time

REPORT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "reports", "ensaio-001")


def _scenario_by_name(name, days=None, audit=False):
    from simulation.ensaio.cenarios import all_scenarios
    scenarios = all_scenarios()
    if name not in scenarios:
        raise SystemExit(f"cenário desconhecido: {name} (use --listar)")
    scenario = scenarios[name]
    if days is not None:
        scenario = dataclasses.replace(scenario, days=float(days))
    if audit:
        scenario = dataclasses.replace(scenario, audit_prefilter=True, name=scenario.name + "_auditoria")
    return scenario


def run_one(job):
    name, days, audit, output_dir = job
    from simulation.ensaio.harness import run_scenario
    scenario = _scenario_by_name(name, days, audit)
    try:
        report = run_scenario(scenario)
    except Exception as harness_error:   # erro do HARNESS (não do bot): registra e segue
        import traceback
        report = {"cenario": scenario.name, "erro_harness": repr(harness_error), "traceback": traceback.format_exc()}
    os.makedirs(output_dir, exist_ok=True)
    with open(os.path.join(output_dir, f"{scenario.name}.json"), "w", encoding="utf-8") as handle:
        json.dump(report, handle, ensure_ascii=False, indent=1, default=str)
    return report


def summary_line(report):
    if "erro_harness" in report:
        return f"{report['cenario']:<34} ERRO DO HARNESS: {report['erro_harness']}"
    touched = " ".join(f"{int(float(target))}:{'sim' if value else 'não'}" for target, value in report["tocou"].items())
    return (f"{report['cenario']:<34} final {report['saldo_final']:>7.2f} ({report['retorno_pct']:+6.2f}%) "
            f"trades {report['trades']:>2} DD {report['drawdown_max_pct']:5.2f}% USDT {report['pct_tempo_usdt']:5.1f}% "
            f"{touched} violações {len(report['violacoes'])} {report['segundos']:.0f}s")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Ensaio do bot real (profit_gain) sobre linha do tempo")
    parser.add_argument("--cenario", nargs="*", default=[])
    parser.add_argument("--grupo", nargs="*", default=[], choices=["historico", "semextras", "iadet", "sintetico", "t139"])
    parser.add_argument("--todos", action="store_true")
    parser.add_argument("--listar", action="store_true")
    parser.add_argument("--dias", type=float, default=None, help="encurta/alonga a janela (teste rápido)")
    parser.add_argument("--auditoria", action="store_true", help="minera todas as moedas e confere o pré-filtro")
    parser.add_argument("--processos", type=int, default=1)
    parser.add_argument("--saida", default=REPORT_DIR)
    arguments = parser.parse_args(argv)

    from simulation.ensaio.cenarios import all_scenarios
    scenarios = all_scenarios()
    if arguments.listar:
        for name, scenario in scenarios.items():
            print(f"{name:<34} {scenario.start} {scenario.days:>4.0f} d  {scenario.description}")
        return 0
    names = list(arguments.cenario)
    for group in arguments.grupo:
        for name in scenarios:
            is_historical = name.startswith("h")
            if (group == "historico" and is_historical and "_semextras" not in name and "_iadet" not in name) \
                    or (group == "semextras" and name.endswith("_semextras")) \
                    or (group == "iadet" and name.endswith("_iadet")) \
                    or (group == "sintetico" and name.startswith("s"))                     or (group == "t139" and name.startswith("t139")):
                names.append(name)
    if arguments.todos:
        names = list(scenarios)
    if not names:
        parser.error("nada para rodar (use --cenario, --grupo, --todos ou --listar)")
    jobs = [(name, arguments.dias, arguments.auditoria, arguments.saida) for name in dict.fromkeys(names)]
    started = time.perf_counter()
    if arguments.processos > 1 and len(jobs) > 1:
        with multiprocessing.get_context("spawn").Pool(arguments.processos) as pool:
            for report in pool.imap_unordered(run_one, jobs):
                print(summary_line(report), flush=True)
    else:
        for job in jobs:
            print(summary_line(run_one(job)), flush=True)
    print(f"total {time.perf_counter() - started:.0f}s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
