"""Tese H (T-109): recalibração contínua (walk-forward) entre variantes da Tese E.

Em cada janela (início t), o bot escolhe a variante com a melhor nota nas janelas que JÁ TERMINARAM
antes de t (fim ≤ t) dentro de um retrospecto de N dias. Não olha o futuro: só usa janelas encerradas
(o desempate também usa só o passado). A meta-estratégia é medida nas janelas de calibração (depois de
um aquecimento de 10 janelas encerradas) e de validação, com o mesmo motor e a mesma régua.

    python -m simulation.teses_walkforward --rodada 23 --grupo base36
    python -m simulation.teses_walkforward --rodada 24 --grupo amplo
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import multiprocessing
import os
import time

import numpy
import pandas

from simulation import teses

MATRIX_CACHE_DIR = os.path.join(teses.CACHE_DIR, "walkforward")
LOOKBACK_DAYS = [30, 60, 90, 120, 150, 180, 210, 240, 270, 300]
WARMUP_WINDOWS = 10


def base_pool() -> list:
    configs = []
    for vol_hours, structure, entry, timeframe in itertools.product(
            [24, 336],
            [{"max_posicoes": 1}, {"max_posicoes": 2, "escada_queda_pct": 4.0}, {"max_posicoes": 2, "escada_queda_pct": 6.0}],
            [{}, {"entrada_limite_pct": 1.0, "entrada_limite_h": 24}, {"entrada_limite_pct": 2.0, "entrada_limite_h": 24}],
            ["1h", "15m"]):
        config = {"tese": "E", "timeframe": timeframe, "escolha": "vol", "escolha_h": vol_hours,
                  "meta_trava_pct": 4.1, "meta_modo": "limite"}
        config.update(structure)
        config.update(entry)
        configs.append(config)
    return configs


def wide_pool() -> list:
    configs = base_pool()
    common = {"tese": "E", "timeframe": "1h", "meta_trava_pct": 4.1, "meta_modo": "limite", "max_posicoes": 1}
    for vol_hours in [6, 72, 168]:
        configs.append(dict(common, escolha="vol", escolha_h=vol_hours))
    configs.append(dict(common, escolha="vol", escolha_h=336, rotacao=True, rebalanceia_h=24, mantem_rank=3))
    configs.append(dict(common, escolha="sobrevendida", escolha_h=72))
    configs.append(dict(common, escolha="capitulacao", atr_mult=3.0, ema_dist_pct=2.5))
    configs.append(dict(common, escolha="vol_rank", rank=2, escolha_h=336))
    configs.append(dict(common, escolha="vol", escolha_h=336, regime_entrada="btc_ema_d50", gatilho_baixa="btc_queda", btc_queda_pct=3.0))
    configs.append(dict(common, escolha="vol", escolha_h=24, troca_h=120, troca_perda_pct=5.0, espera_reentrada_h=240))
    configs.append(dict(common, escolha="vol", escolha_h=336, entrada_limite_pct=3.0, entrada_limite_h=48))
    configs.append(dict(common, escolha="vol", escolha_h=24, max_posicoes=2, escada_queda_pct=4.0, regime_escada="btc_ema_d20"))
    configs.append(dict(common, escolha="vol", escolha_h=24, z_entrada=2.0, z_media_h=24))
    return configs


def base_pool_close() -> list:
    """As mesmas 36 variantes, mas a meta só vende no close da vela (versão conservadora da execução)."""
    return [dict(config, meta_modo="close") for config in base_pool()]


def choice_pool() -> list:
    """20 variantes que mudam só a REGRA DE ESCOLHA da moeda (× compra a mercado ou limitada 1%)."""
    configs = []
    choices = [("vol", 6), ("vol", 24), ("vol", 72), ("vol", 168), ("vol", 336), ("vol", 720), ("vol_rank", 336),
               ("sobrevendida", 72), ("momentum", 24), ("momentum", 336)]
    for (choice, hours_value), entry in itertools.product(choices, [{}, {"entrada_limite_pct": 1.0, "entrada_limite_h": 24}]):
        config = {"tese": "E", "timeframe": "1h", "escolha": choice, "escolha_h": hours_value, "max_posicoes": 1,
                  "meta_trava_pct": 4.1, "meta_modo": "limite"}
        if choice == "vol_rank":
            config["rank"] = 2
        config.update(entry)
        configs.append(config)
    return configs


def defense_pool() -> list:
    """As 36 da base + 8 variantes com desconto na compra quando a cesta do universo está em baixa (vale em qualquer universo)."""
    configs = base_pool()
    for vol_hours, days, limit_hours in itertools.product([168, 336], [20, 30], [24, 48]):
        configs.append({"tese": "E", "timeframe": "1h", "escolha": "vol", "escolha_h": vol_hours, "max_posicoes": 1,
                        "meta_trava_pct": 4.1, "meta_modo": "limite", "limite_baixa_cesta_d": days,
                        "entrada_limite_pct": 2.0, "entrada_limite_h": limit_hours})
    return configs


POOLS = {"base36": base_pool, "amplo": wide_pool, "base36_close": base_pool_close, "escolhas": choice_pool, "defesa44": defense_pool}


def config_key(config: dict) -> str:
    key_text = json.dumps(config, sort_keys=True) + ("" if teses.UNIVERSE == "sim" else f"|{teses.UNIVERSE}")
    return hashlib.sha1(key_text.encode()).hexdigest()[:16]


def window_matrix(config: dict) -> tuple:
    os.makedirs(MATRIX_CACHE_DIR, exist_ok=True)
    path = os.path.join(MATRIX_CACHE_DIR, config_key(config) + ".json")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as handle:
            return tuple(map(tuple, json.load(handle)))
    summary = teses.evaluate(config, step_days=1, keep_windows=True)
    rows = [(row["segmento"], row["inicio"], bool(row["approved"]), float(row["return_pct"])) for row in summary["windows"]]
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(rows, handle)
    return tuple(rows)


def walk_forward(approved, returns, start_days, end_days, segments, lookback_days, step_days, score_kind):
    chosen = {"calibracao": [], "validacao": []}
    chosen_returns = {"calibracao": [], "validacao": []}
    used = {}
    for window_position, start_day in enumerate(start_days):
        if step_days == 3 and start_day % 3 != 0:
            continue
        history = (end_days <= start_day) & (end_days > start_day - lookback_days)
        if history.sum() < WARMUP_WINDOWS:
            continue
        rates = approved[:, history].mean(axis=1)
        means = returns[:, history].mean(axis=1)
        if score_kind == "taxa":
            score = rates + 1e-6 * means          # desempate pela média do mesmo passado
        elif score_kind == "taxa+media":
            score = rates + 0.02 * means          # 1 p.p. de média por janela vale 2 p.p. de taxa
        else:
            raise KeyError(score_kind)
        best = int(numpy.argmax(score))
        used[best] = used.get(best, 0) + 1
        segment = segments[window_position]
        chosen[segment].append(approved[best, window_position])
        chosen_returns[segment].append(returns[best, window_position])
    return chosen, chosen_returns, used


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rodada", type=int, required=True)
    parser.add_argument("--grupo", default="base36", choices=sorted(POOLS))
    parser.add_argument("--processos", type=int, default=4)
    arguments = parser.parse_args()
    configs = POOLS[arguments.grupo]()
    started = time.time()
    with multiprocessing.Pool(arguments.processos) as pool:
        matrices = pool.map(window_matrix, configs, chunksize=1)
    print(f"{len(configs)} variantes × {len(matrices[0])} janelas (passo 1 d) em {time.time() - started:.0f} s", flush=True)
    starts = [pandas.Timestamp(row[1]) for row in matrices[0]]
    segments = [row[0] for row in matrices[0]]
    approved = numpy.array([[row[2] for row in matrix] for matrix in matrices], dtype=float)
    returns = numpy.array([[row[3] for row in matrix] for matrix in matrices])
    start_days = numpy.array([(start - starts[0]).days for start in starts])
    end_days = start_days + teses.WINDOW_DAYS
    calibration_mask = numpy.array([segment == "calibracao" for segment in segments])
    rows = []
    for score_kind in ["taxa", "taxa+media"]:
        for lookback_days in LOOKBACK_DAYS:
            for step_days in [1, 3]:
                chosen, chosen_returns, used = walk_forward(approved, returns, start_days, end_days, segments,
                                                            lookback_days, step_days, score_kind)
                calibration_returns = numpy.array(chosen_returns["calibracao"])
                validation_returns = numpy.array(chosen_returns["validacao"])
                score_text = "mais janelas aprovadas" if score_kind == "taxa" else "nota = % aprovadas + 2 × média por janela"
                rows.append({
                    "nome": f"R{arguments.rodada}-H-{arguments.grupo}-{score_kind}-retro{lookback_days}d-passo{step_days}",
                    "tese": "H",
                    "descricao": (f"recalibração contínua: em cada ciclo de 10 d usa, entre {len(configs)} variantes da Tese E "
                                  f"(grupo {arguments.grupo}; meta +4,1% com ordem limitada), a de {score_text} nos últimos "
                                  f"{lookback_days} d de ciclos já encerrados · janelas passo {step_days} d"),
                    "calibracao_pct_lucro4": 100 * numpy.mean(chosen["calibracao"]),
                    "validacao_pct_lucro4": 100 * numpy.mean(chosen["validacao"]),
                    "calibracao_pct_sem_trade": 0.0,
                    "calibracao_trades_por_janela": numpy.nan,
                    "calibracao_mediana_ret_com_trade": float(numpy.median(calibration_returns)),
                    "calibracao_pior_ret": float(calibration_returns.min()),
                    "calibracao_dd_max": numpy.nan, "calibracao_pct_dd15": numpy.nan, "check": "intrabar",
                    "calibracao_media_ret": float(calibration_returns.mean()),
                    "calibracao_pct_perda10": 100 * float(numpy.mean(calibration_returns < -10)),
                    "validacao_media_ret": float(validation_returns.mean()),
                    "validacao_pior_ret": float(validation_returns.min()),
                    "validacao_pct_perda10": 100 * float(numpy.mean(validation_returns < -10)),
                    "calibracao_janelas": len(calibration_returns), "validacao_janelas": len(validation_returns),
                    "validacao_aprovadas": int(numpy.sum(chosen["validacao"])),
                    "variantes_usadas": len(used), "passo_dias": step_days, "retro_dias": lookback_days,
                    "nota": score_kind, "grupo": arguments.grupo,
                })
    for variant_index, config in enumerate(configs):
        for step_days in [1, 3]:
            keep = numpy.array([step_days == 1 or day % 3 == 0 for day in start_days])
            calibration = keep & calibration_mask
            validation = keep & ~calibration_mask
            rows.append({
                "nome": f"R{arguments.rodada}-E-{arguments.grupo}-variante{variant_index:02d}-passo{step_days}", "tese": "E",
                "descricao": teses.describe(config) + f" · janelas passo {step_days} d",
                "calibracao_pct_lucro4": 100 * approved[variant_index, calibration].mean(),
                "validacao_pct_lucro4": 100 * approved[variant_index, validation].mean(),
                "calibracao_pct_sem_trade": 0.0, "calibracao_trades_por_janela": numpy.nan,
                "calibracao_mediana_ret_com_trade": float(numpy.median(returns[variant_index, calibration])),
                "calibracao_pior_ret": float(returns[variant_index, calibration].min()),
                "calibracao_dd_max": numpy.nan, "calibracao_pct_dd15": numpy.nan, "check": "intrabar",
                "calibracao_media_ret": float(returns[variant_index, calibration].mean()),
                "calibracao_pct_perda10": 100 * float(numpy.mean(returns[variant_index, calibration] < -10)),
                "validacao_media_ret": float(returns[variant_index, validation].mean()),
                "validacao_pior_ret": float(returns[variant_index, validation].min()),
                "validacao_pct_perda10": 100 * float(numpy.mean(returns[variant_index, validation] < -10)),
                "calibracao_janelas": int(calibration.sum()), "validacao_janelas": int(validation.sum()),
                "validacao_aprovadas": int(approved[variant_index, validation].sum()),
                "variantes_usadas": 1, "passo_dias": step_days, "retro_dias": numpy.nan, "nota": "", "grupo": arguments.grupo,
                "config_json": json.dumps(config, ensure_ascii=False),
            })
    frame = pandas.DataFrame(rows)
    label = teses.universe_label()
    frame["nome"] = frame["nome"].str.replace(f"R{arguments.rodada}-", f"R{arguments.rodada}-{label}-", n=1, regex=False)
    frame["tese"] = frame["tese"] + "·" + label
    frame["universo"] = label
    frame["descricao"] = frame["descricao"] + " · universo " + teses.universe_text()
    path = os.path.join(teses.REPORTS_DIR, f"calibracao-rodada{arguments.rodada}.csv")
    if os.path.exists(path):
        raise SystemExit(f"{path} já existe")
    frame.to_csv(path, index=False, float_format="%.4f")
    pandas.set_option("display.width", 250)
    meta = frame[frame.tese == "H"]
    for step_days in [3, 1]:
        print(f"--- meta-estratégia, janelas passo {step_days} d (ordenado pela calibração)")
        print(meta[meta.passo_dias == step_days].sort_values("calibracao_pct_lucro4", ascending=False)[
            ["nome", "calibracao_pct_lucro4", "validacao_pct_lucro4", "validacao_aprovadas", "validacao_janelas",
             "calibracao_media_ret", "validacao_media_ret", "variantes_usadas"]].head(8).round(1).to_string())
    variants = frame[(frame.tese == "E") & (frame.passo_dias == 3)].sort_values(["calibracao_pct_lucro4", "calibracao_media_ret"], ascending=False)
    print("--- variantes fixas (passo 3 d)")
    print(variants[["nome", "calibracao_pct_lucro4", "validacao_pct_lucro4", "calibracao_media_ret", "validacao_media_ret"]].head(6).round(1).to_string())
    print("CSV:", path)


if __name__ == "__main__":
    main()
