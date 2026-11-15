"""Candidatas nos três universos (original 11 moedas, sim2 10 moedas novas, 21 moedas) — passo 1 d, sem reajuste.

Régua de salvamento do orquestrador: ≥ 70% na validação do universo ORIGINAL com passo 1 d (as 3 defasagens
juntas, sem escolher a melhor) E ≥ 70% na validação do sim2 sem reajuste. O universo de 21 moedas é tese
nova (foi pensado depois de ver o sim2), não conta como prova.

    python -m simulation.teses_universos --rodada 31
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

import numpy
import pandas

CANDIDATES = {
    "E-vol336-mercado-1h": {"tese": "E", "timeframe": "1h", "escolha": "vol", "escolha_h": 336, "max_posicoes": 1,
                            "meta_trava_pct": 4.1, "meta_modo": "limite"},
    "E-vol336-mercado-15m": {"tese": "E", "timeframe": "15m", "escolha": "vol", "escolha_h": 336, "max_posicoes": 1,
                             "meta_trava_pct": 4.1, "meta_modo": "limite"},
    "E-vol24-limitada1-15m": {"tese": "E", "timeframe": "15m", "escolha": "vol", "escolha_h": 24, "max_posicoes": 1,
                              "meta_trava_pct": 4.1, "meta_modo": "limite", "entrada_limite_pct": 1.0, "entrada_limite_h": 24},
    "E-vol168-limitada2-1h": {"tese": "E", "timeframe": "1h", "escolha": "vol", "escolha_h": 168, "max_posicoes": 1,
                              "meta_trava_pct": 4.1, "meta_modo": "limite", "entrada_limite_pct": 2.0, "entrada_limite_h": 24},
    "E-vol6-limitada1-1h": {"tese": "E", "timeframe": "1h", "escolha": "vol", "escolha_h": 6, "max_posicoes": 1,
                            "meta_trava_pct": 4.1, "meta_modo": "limite", "entrada_limite_pct": 1.0, "entrada_limite_h": 24},
    "E-vol336-mercado-1h-CLOSE": {"tese": "E", "timeframe": "1h", "escolha": "vol", "escolha_h": 336, "max_posicoes": 1,
                                  "meta_trava_pct": 4.1, "meta_modo": "close"},
}
UNIVERSES = ["sim", "sim2", "ambos"]

# congeladas em 15/11/2026 04:39 (relatório teses-001.md), antes de ver qualquer dado do sim3
SIM3_FROZEN = {
    "E-vol168-limitada2-1h": CANDIDATES["E-vol168-limitada2-1h"],
    "E-vol336-mercado-15m": CANDIDATES["E-vol336-mercado-15m"],
    "E-vol336-mercado-1h": CANDIDATES["E-vol336-mercado-1h"],
    "cesta": {"tese": "cesta", "timeframe": "1h"},
}


def worker():
    from simulation import teses, teses_walkforward as walk
    results = {}
    candidates = SIM3_FROZEN if os.environ.get("TESES_CONGELADAS") == "sim3" else CANDIDATES
    for name, config in candidates.items():
        summary = teses.evaluate(config, step_days=1)
        step3 = teses.evaluate(config, step_days=3)
        results[name] = {key: summary.get(key) for key in (
            "calibracao_pct_lucro4", "validacao_pct_lucro4", "calibracao_media_ret", "validacao_media_ret",
            "calibracao_pior_ret", "validacao_pior_ret", "calibracao_pct_perda10", "validacao_pct_perda10",
            "validacao_pct_lucro4_desloc0", "validacao_pct_lucro4_desloc1", "validacao_pct_lucro4_desloc2",
            "calibracao_pct_sem_trade", "calibracao_trades_por_janela", "calibracao_mediana_ret_com_trade",
            "calibracao_dd_max", "calibracao_pct_dd15")}
        results[name]["descricao"] = teses.describe(config)
        results[name]["calibracao_pct_lucro4_passo3"] = step3.get("calibracao_pct_lucro4")
        results[name]["validacao_pct_lucro4_passo3"] = step3.get("validacao_pct_lucro4")
    # Tese H: 36 variantes, nota = taxa, retro 180 d, passo 1 d (matrizes do cache de cada universo)
    configs = walk.base_pool()
    matrices = [walk.window_matrix(config) for config in configs]
    starts = [pandas.Timestamp(row[1]) for row in matrices[0]]
    segments = [row[0] for row in matrices[0]]
    approved = numpy.array([[row[2] for row in matrix] for matrix in matrices], dtype=float)
    returns = numpy.array([[row[3] for row in matrix] for matrix in matrices])
    start_days = numpy.array([(start - starts[0]).days for start in starts])
    end_days = start_days + teses.WINDOW_DAYS
    chosen, chosen_returns, _used = walk.walk_forward(approved, returns, start_days, end_days, segments, 180, 1, "taxa")
    shifts = {}
    for offset in range(3):
        picked = []
        for window_position, start_day in enumerate(start_days):
            if start_day % 3 != offset or segments[window_position] != "validacao":
                continue
            history = (end_days <= start_day) & (end_days > start_day - 180)
            rates = approved[:, history].mean(axis=1) + 1e-6 * returns[:, history].mean(axis=1)
            picked.append(approved[int(numpy.argmax(rates)), window_position])
        shifts[offset] = 100 * float(numpy.mean(picked))
    results["H-36variantes-retro180d"] = {
        "calibracao_pct_lucro4": 100 * float(numpy.mean(chosen["calibracao"])),
        "validacao_pct_lucro4": 100 * float(numpy.mean(chosen["validacao"])),
        "calibracao_media_ret": float(numpy.mean(chosen_returns["calibracao"])),
        "validacao_media_ret": float(numpy.mean(chosen_returns["validacao"])),
        "calibracao_pior_ret": float(numpy.min(chosen_returns["calibracao"])),
        "validacao_pior_ret": float(numpy.min(chosen_returns["validacao"])),
        "calibracao_pct_perda10": 100 * float(numpy.mean(numpy.array(chosen_returns["calibracao"]) < -10)),
        "validacao_pct_perda10": 100 * float(numpy.mean(numpy.array(chosen_returns["validacao"]) < -10)),
        "validacao_pct_lucro4_desloc0": shifts[0], "validacao_pct_lucro4_desloc1": shifts[1], "validacao_pct_lucro4_desloc2": shifts[2],
        "calibracao_pct_sem_trade": 0.0, "calibracao_trades_por_janela": None, "calibracao_mediana_ret_com_trade": float(numpy.median(chosen_returns["calibracao"])),
        "calibracao_dd_max": None, "calibracao_pct_dd15": None,
        "descricao": "recalibração contínua: em cada ciclo usa, entre 36 variantes da Tese E, a que mais aprovou nos últimos 180 d de ciclos já encerrados",
    }
    print("JSON:" + json.dumps(results, ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rodada", type=int)
    parser.add_argument("--worker", action="store_true")
    parser.add_argument("--sim3", action="store_true", help="só as candidatas congeladas, só no sim3")
    arguments = parser.parse_args()
    if arguments.worker:
        worker()
        return
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    by_universe = {}
    universes = ["sim3"] if arguments.sim3 else UNIVERSES
    for universe in universes:
        environment = dict(os.environ, TESES_UNIVERSO=universe, PYTHONUTF8="1")
        if arguments.sim3:
            environment["TESES_CONGELADAS"] = "sim3"
        completed = subprocess.run([sys.executable, "-m", "simulation.teses_universos", "--worker"], cwd=root, env=environment,
                                   capture_output=True, text=True, encoding="utf-8")
        line = [text for text in completed.stdout.splitlines() if text.startswith("JSON:")]
        if not line:
            raise SystemExit(completed.stderr[-3000:])
        by_universe[universe] = json.loads(line[0][5:])
        print(f"universo {universe}: ok", flush=True)
    labels = {"sim": "orig", "sim2": "sim2", "ambos": "21moedas", "sim3": "sim3"}
    rows = []
    for universe, results in by_universe.items():
        for name, metrics in results.items():
            thesis = name.split("-")[0]
            rows.append({"nome": f"R{arguments.rodada}-{labels[universe]}-{name}", "tese": f"{thesis}·{labels[universe]}",
                         "descricao": metrics.pop("descricao") + f" · universo {labels[universe]} · passo 1 d (as 3 defasagens juntas)",
                         "check": "intrabar", "universo": labels[universe], **metrics})
    frame = pandas.DataFrame(rows)
    path = os.path.join(root, "simulation", "reports", f"calibracao-rodada{arguments.rodada}.csv")
    if os.path.exists(path):
        raise SystemExit(f"{path} já existe")
    frame.to_csv(path, index=False, float_format="%.4f")
    if arguments.sim3:
        for name, metrics in by_universe["sim3"].items():
            print(f"{name:28s} passo 1 d: calib {metrics['calibracao_pct_lucro4']:.1f} valid {metrics['validacao_pct_lucro4']:.1f} "
                  f"(defasagens {metrics['validacao_pct_lucro4_desloc0']:.1f}/{metrics['validacao_pct_lucro4_desloc1']:.1f}/{metrics['validacao_pct_lucro4_desloc2']:.1f}) "
                  f"· passo 3 d: {metrics['calibracao_pct_lucro4_passo3']:.1f}/{metrics['validacao_pct_lucro4_passo3']:.1f} "
                  f"· média {metrics['calibracao_media_ret']:+.2f}/{metrics['validacao_media_ret']:+.2f} · pior valid {metrics['validacao_pior_ret']:+.0f} · perda>10% valid {metrics['validacao_pct_perda10']:.0f}%")
        print("CSV:", path)
        return
    print("| Candidata | orig calib / valid (média valid) | sim2 calib / valid (média valid) | 21 moedas calib / valid (média valid) | Passa a régua (orig ≥ 70 E sim2 ≥ 70)? |")
    print("|---|---|---|---|---|")
    for name in by_universe["sim"]:
        cells = []
        for universe in UNIVERSES:
            metrics = by_universe[universe][name]
            cells.append(f"{metrics['calibracao_pct_lucro4']:.1f} / {metrics['validacao_pct_lucro4']:.1f} ({metrics['validacao_media_ret']:+.2f}%)")
        passes = by_universe["sim"][name]["validacao_pct_lucro4"] >= 70 and by_universe["sim2"][name]["validacao_pct_lucro4"] >= 70
        print(f"| {name} | " + " | ".join(cells) + f" | {'SIM' if passes else 'não'} |")
    print("CSV:", path)


if __name__ == "__main__":
    main()
