"""Exporta as melhores candidatas do calibrador como presets do aprovador (prova real com 11 US$).

Lê simulation/reports/calibracao-rodadaN.csv, ordena SÓ pela calibração (a validação nunca
escolhe) e grava simulation/candidatas/cand-<nome>.json no mesmo formato das estratégias salvas.

    .venv/Scripts/python -m simulation.candidatas --quantidade 2
"""
from __future__ import annotations

import argparse
import csv
import dataclasses
import datetime
import glob
import json
import os
import re
import sys

from simulation import engine

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
REPORTS_DIR = os.path.join(ROOT, "simulation", "reports")
CANDIDATES_DIR = os.path.join(ROOT, "simulation", "candidatas")


def convert_value(raw_value: str, default_value):
    """Converte o texto do CSV para o tipo do campo em engine.Params."""
    if raw_value is None or raw_value == "" or raw_value.lower() in ("nan", "none"):
        return None if default_value is None else default_value
    if isinstance(default_value, bool):
        return raw_value.strip().lower() in ("true", "1", "sim")
    if isinstance(default_value, int):
        return int(float(raw_value))
    if isinstance(default_value, float) or default_value is None:
        try:
            return float(raw_value)
        except ValueError:
            return raw_value
    return raw_value


def read_all_combinations() -> list:
    combinations = []
    for path in glob.glob(os.path.join(REPORTS_DIR, "calibracao-rodada*.csv")):
        round_number = int(re.search(r"rodada(\d+)", path).group(1))
        with open(path, encoding="utf-8") as csv_file:
            for row in csv.DictReader(csv_file):
                calibration_column = "calibracao_pct_lucro4" if "calibracao_pct_lucro4" in row else "calibracao_pct_aprovadas"
                try:
                    calibration = float(row[calibration_column])
                except (KeyError, ValueError):
                    continue
                if row.get("check", "intrabar") != "intrabar":
                    continue
                combinations.append((calibration, round_number, row))
    combinations.sort(key=lambda item: -item[0])
    return combinations


def params_from_row(row: dict, name: str) -> dict:
    defaults = engine.Params()
    params = {}
    for field in dataclasses.fields(engine.Params):
        default_value = getattr(defaults, field.name)
        raw_value = row.get("param_" + field.name)
        params[field.name] = default_value if raw_value is None else convert_value(raw_value, default_value)
    params["name"] = name
    return params


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--quantidade", type=int, default=2)
    arguments = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    os.makedirs(CANDIDATES_DIR, exist_ok=True)
    exported, seen_names = [], set()
    for calibration, round_number, row in read_all_combinations():
        name = row.get("nome") or f"R{round_number}"
        if name in seen_names:
            continue
        seen_names.add(name)
        preset_name = "cand-" + re.sub(r"[^A-Za-z0-9_-]+", "_", name)
        strategy = {
            "nome": name, "params": params_from_row(row, name), "rodada": round_number,
            "calibracao": {"pctAprovadas": calibration},
            "validacao": {"pctAprovadas": row.get("validacao_pct_lucro4") or row.get("validacao_pct_aprovadas")},
            "origem": "calibrador (top por calibração; ainda NÃO aprovada)",
            "criadoEm": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        }
        with open(os.path.join(CANDIDATES_DIR, preset_name + ".json"), "w", encoding="utf-8") as strategy_file:
            json.dump(strategy, strategy_file, ensure_ascii=False, indent=1)
        exported.append(preset_name)
        print(f"{preset_name}: calibração {calibration:.1f}% (rodada {round_number})")
        if len(exported) >= arguments.quantidade:
            break
    return 0


if __name__ == "__main__":
    sys.exit(main())
