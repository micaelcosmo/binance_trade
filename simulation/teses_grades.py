"""Grades de teses por rodada (T-100+). Cada função devolve a lista de configs de uma rodada."""
from __future__ import annotations

from simulation.teses import grid


def grade_A():
    """Rodada 13 (T-101): rotação de momentum."""
    configs = []
    for regime, cash_when_bad in [(None, False), ("btc_ema_d50", True), ("btc_ema_d200", True), ("btc_ema_d20", False)]:
        configs += grid({"tese": "A", "timeframe": "1h", "rotacao": True, "regime": regime, "caixa_no_ruim": cash_when_bad},
                        janela_h=[24, 72, 168, 336],
                        rebalanceia_h=[4, 24, 72],
                        max_posicoes=[1, 2],
                        mantem_rank=[2, 4],
                        ajuste_vol=[True, False],
                        momentum_min=[None, 0.0])
    for config in configs:
        if config["mantem_rank"] < config["max_posicoes"]:
            config["mantem_rank"] = config["max_posicoes"]
    unique = {tuple(sorted((key, str(value)) for key, value in config.items())): config for config in configs}
    return list(unique.values())


def grade_B():
    """Rodada 14 (T-102): reversão à média com até 2 posições (velas de 1 h)."""
    configs = []
    exits = [
        {"alvo_pct": 1.5, "hold_h": 24}, {"alvo_pct": 3.0, "hold_h": 48}, {"alvo_pct": 5.0, "hold_h": 120},
        {"alvo_pct": 3.0, "stop_pct": 8.0, "hold_h": 72}, {"alvo_pct": 5.0, "stop_pct": 10.0, "hold_h": 168},
        {"alvo_pct": 8.0, "hold_h": 168}, {"sai_na_media": True, "hold_h": 72},
        {"sai_na_media": True, "alvo_pct": 4.0, "hold_h": 120},
    ]
    triggers = []
    for media_h in [24, 72, 168]:
        for z_value in [2.0, 2.5, 3.0]:
            triggers.append({"gatilho": "zscore", "media_h": media_h, "z": z_value})
    for rsi_length in [2, 4]:
        for rsi_max in [5.0, 12.0]:
            triggers.append({"gatilho": "rsi", "rsi_n": rsi_length, "rsi_max": rsi_max, "rsi_saida": 55})
    for fall_hours in [24, 72]:
        for fall_pct in [5.0, 9.0, 14.0]:
            triggers.append({"gatilho": "queda", "queda_h": fall_hours, "queda_pct": fall_pct})
    for trigger in triggers:
        for exit_rule in exits:
            if exit_rule.get("sai_na_media") and trigger["gatilho"] == "queda":
                continue
            for max_positions in [1, 2]:
                config = {"tese": "B", "timeframe": "1h", "max_posicoes": max_positions, "espera_reentrada_h": 4}
                config.update(trigger)
                config.update(exit_rule)
                configs.append(config)
    return configs


def grade_C():
    """Rodada 15 (T-103): rompimento / seguir tendência (velas de 1 h)."""
    configs = []
    exits = [
        {"trail_ativa_pct": 0.0, "trail_recuo_pct": 4.0}, {"trail_ativa_pct": 0.0, "trail_recuo_pct": 8.0},
        {"trail_ativa_pct": 3.0, "trail_recuo_pct": 2.0, "stop_pct": 5.0},
        {"trail_ativa_pct": 5.0, "trail_recuo_pct": 3.0, "stop_pct": 8.0},
        {"alvo_pct": 5.0, "stop_pct": 5.0}, {"alvo_pct": 8.0, "stop_pct": 8.0},
        {"saida_canal": 0.5, "stop_pct": 8.0}, {"saida_canal": 0.25},
    ]
    for channel_hours in [24, 72, 168, 336]:
        for exit_rule in exits:
            for filter_rule in [{}, {"acima_ema_h": 200}, {"regime": "btc_ema_d50"}]:
                for max_positions in [1, 2]:
                    config = {"tese": "C", "timeframe": "1h", "canal_h": channel_hours, "max_posicoes": max_positions,
                              "espera_reentrada_h": 12}
                    rule = dict(exit_rule)
                    if "saida_canal" in rule:
                        rule["saida_canal_h"] = max(12, int(channel_hours * rule.pop("saida_canal")))
                    config.update(rule)
                    config.update(filter_rule)
                    configs.append(config)
    return configs


def grade_E():
    """Rodada 16: ciclo com meta (vende tudo ao bater +X% no ciclo de 10 d e para)."""
    configs = []
    choices = [{"escolha": "vol", "escolha_h": 72}, {"escolha": "vol", "escolha_h": 336},
               {"escolha": "momentum", "escolha_h": 72}, {"escolha": "momentum", "escolha_h": 336},
               {"escolha": "sobrevendida", "escolha_h": 72}, {"escolha": "sobrevendida", "escolha_h": 24}]
    entries = [{}, {"queda_pct": 4.0, "queda_h": 24}, {"queda_pct": 8.0, "queda_h": 72}]
    structures = [{"max_posicoes": 1}, {"max_posicoes": 2},
                  {"max_posicoes": 2, "escada_queda_pct": 6.0}, {"max_posicoes": 2, "escada_queda_pct": 12.0}]
    for choice in choices:
        for entry in entries:
            for structure in structures:
                for lock_pct in [4.2, 4.5, 6.0]:
                    for stop_pct in [None, 15.0]:
                        config = {"tese": "E", "timeframe": "1h", "meta_trava_pct": lock_pct, "stop_pct": stop_pct}
                        config.update(choice)
                        config.update(entry)
                        config.update(structure)
                        configs.append(config)
    return configs


def grade_E2():
    """Rodada 17: ciclo com meta × entrada na esticada (z-score) × escada × stop com nova chance."""
    configs = []
    choices = [{"escolha": "vol", "escolha_h": 24}, {"escolha": "vol", "escolha_h": 168},
               {"escolha": "vol", "escolha_h": 336}, {"escolha": "sobrevendida", "escolha_h": 72}]
    entries = [{}, {"z_entrada": 2.0, "z_media_h": 72}, {"z_entrada": 2.5, "z_media_h": 72},
               {"z_entrada": 2.0, "z_media_h": 24}, {"z_entrada": 2.5, "z_media_h": 72, "ordem": "z"},
               {"acima_ema_h": 200}, {"acima_ema_d": 20}]
    structures = [{"max_posicoes": 1}, {"max_posicoes": 2, "escada_queda_pct": 4.0},
                  {"max_posicoes": 2, "escada_queda_pct": 8.0},
                  {"max_posicoes": 1, "stop_pct": 6.0, "espera_reentrada_h": 12},
                  {"max_posicoes": 1, "stop_pct": 10.0, "espera_reentrada_h": 12}]
    for choice in choices:
        for entry in entries:
            for structure in structures:
                for lock_pct in [4.1, 4.5]:
                    config = {"tese": "E", "timeframe": "1h", "meta_trava_pct": lock_pct}
                    config.update(choice)
                    config.update(entry)
                    config.update(structure)
                    configs.append(config)
    return configs


TOP_E_CONFIGS = [
    {"tese": "E", "timeframe": "1h", "escolha": "vol", "escolha_h": 336, "max_posicoes": 1, "meta_trava_pct": 4.1},
    {"tese": "E", "timeframe": "1h", "escolha": "vol", "escolha_h": 336, "max_posicoes": 1, "meta_trava_pct": 4.2},
    {"tese": "E", "timeframe": "1h", "escolha": "vol", "escolha_h": 24, "max_posicoes": 1, "meta_trava_pct": 4.1},
    {"tese": "E", "timeframe": "1h", "escolha": "vol", "escolha_h": 168, "max_posicoes": 1, "meta_trava_pct": 4.1},
    {"tese": "E", "timeframe": "1h", "escolha": "vol", "escolha_h": 24, "max_posicoes": 2, "escada_queda_pct": 4.0, "meta_trava_pct": 4.1},
    {"tese": "E", "timeframe": "1h", "escolha": "vol", "escolha_h": 336, "max_posicoes": 2, "escada_queda_pct": 4.0, "meta_trava_pct": 4.1},
    {"tese": "E", "timeframe": "1h", "escolha": "vol", "escolha_h": 24, "max_posicoes": 1, "stop_pct": 10.0, "espera_reentrada_h": 12, "meta_trava_pct": 4.1},
]


def grade_E_refuta():
    """Rodada 18: refutação da execução da meta (limite fora da vela da compra × close × open seguinte) + cesta."""
    configs = [{"tese": "cesta", "timeframe": "1h"}]
    for base in TOP_E_CONFIGS:
        for mode in ["limite", "close", "abertura"]:
            config = dict(base)
            config["meta_modo"] = mode
            configs.append(config)
        config = dict(base)                    # a mesma lógica em velas de 15 min (meta checada 4× por hora)
        config["timeframe"] = "15m"
        config["meta_modo"] = "close"
        configs.append(config)
    return configs


def grade_E3():
    """Rodada 19: ciclo com meta × escolha menos arriscada × defesa (troca condicional, rotação por volatilidade, liquidez)."""
    configs = []
    choices = [{"escolha": "vol", "escolha_h": 24}, {"escolha": "vol", "escolha_h": 336},
               {"escolha": "vol_rank", "rank": 2, "escolha_h": 336}, {"escolha": "vol_rank", "rank": 3, "escolha_h": 336},
               {"escolha": "sobrevendida", "escolha_h": 72},
               {"escolha": "capitulacao", "atr_mult": 3.0, "ema_dist_pct": 2.5},
               {"escolha": "capitulacao", "atr_mult": 2.0, "ema_dist_pct": 1.5}]
    structures = [{"max_posicoes": 1}, {"max_posicoes": 2, "escada_queda_pct": 4.0},
                  {"max_posicoes": 2, "escada_queda_pct": 6.0},
                  {"max_posicoes": 1, "rotacao": True, "rebalanceia_h": 24, "mantem_rank": 2},
                  {"max_posicoes": 1, "troca_h": 120, "troca_perda_pct": 5.0, "espera_reentrada_h": 240},
                  {"max_posicoes": 2}]
    for choice in choices:
        for structure in structures:
            if structure.get("rotacao") and choice["escolha"] == "capitulacao":
                continue
            for liquidity in [None, 6]:
                config = {"tese": "E", "timeframe": "1h", "meta_trava_pct": 4.1, "meta_modo": "limite", "liquidez_top": liquidity}
                config.update(choice)
                config.update(structure)
                configs.append(config)
    return configs


def grade_E4():
    """Rodada 20: ciclo com meta × velas de 15 min × escada (níveis e tamanho) × confirmação por rompimento × meta 4,05%."""
    configs = []
    choices = [{"escolha": "vol", "escolha_h": 24}, {"escolha": "vol", "escolha_h": 336}]
    structures = [{"max_posicoes": 1}]
    for ladder_drop in [2.0, 3.0, 4.0, 6.0]:
        for first_share in [0.5, 0.536]:
            structures.append({"max_posicoes": 2, "escada_queda_pct": ladder_drop, "escada_primeira": first_share})
    for structure in structures:
        for choice in choices:
            for timeframe in ["1h", "15m"]:
                for lock_pct in [4.05, 4.1]:
                    config = {"tese": "E", "timeframe": timeframe, "meta_trava_pct": lock_pct, "meta_modo": "limite"}
                    config.update(choice)
                    config.update(structure)
                    configs.append(config)
    for choice in choices:
        for breakout_hours in [12, 24, 72]:
            config = {"tese": "E", "timeframe": "1h", "meta_trava_pct": 4.1, "meta_modo": "limite", "max_posicoes": 1,
                      "rompe_h": breakout_hours}
            config.update(choice)
            configs.append(config)
    return configs


def grade_E5():
    """Rodada 21: ciclo com meta × volatilidade de curtíssimo prazo × rotação para a moeda que está se mexendo × 15 min."""
    configs = []
    for timeframe in ["1h", "15m"]:
        for vol_hours in [6, 12, 24, 72, 336]:
            rotations = [{}]
            for rebalance_hours in [6, 12, 24]:
                for keep_rank in [2, 3]:
                    rotations.append({"rotacao": True, "rebalanceia_h": rebalance_hours, "mantem_rank": keep_rank})
            for rotation in rotations:
                config = {"tese": "E", "timeframe": timeframe, "escolha": "vol", "escolha_h": vol_hours, "max_posicoes": 1,
                          "meta_trava_pct": 4.1, "meta_modo": "limite"}
                config.update(rotation)
                configs.append(config)
    return configs


def _top_configs(round_number: int, count: int) -> list:
    import json as json_module
    import math as math_module
    import pandas as pandas_module
    from simulation.teses import REPORTS_DIR
    import os as os_module
    frame = pandas_module.read_csv(os_module.path.join(REPORTS_DIR, f"calibracao-rodada{round_number}.csv"))
    configs = []
    for _row_index, row in frame.head(count).iterrows():
        config = {}
        for column in frame.columns:
            if not column.startswith("param_"):
                continue
            value = row[column]
            if isinstance(value, float) and math_module.isnan(value):
                continue
            if hasattr(value, "item"):
                value = value.item()
            if isinstance(value, float) and value.is_integer() and column not in ("param_alvo_pct", "param_stop_pct", "param_z"):
                value = int(value)
            if isinstance(value, str) and value.startswith(("[", "{")):
                value = json_module.loads(value)
            config[column[len("param_"):]] = value
        configs.append(config)
    return configs


def grade_meta_sobre_ABC():
    """Rodada 22: meta de ciclo (+4,1%, ordem limitada) por cima das 8 melhores de A, B e C (combina o que funcionou)."""
    configs = []
    for round_number in (13, 14, 15):
        for base in _top_configs(round_number, 8):
            for lock_pct in [None, 4.1]:
                config = dict(base)
                config.pop("_passo", None)
                config["meta_trava_pct"] = lock_pct
                config["meta_modo"] = "limite"
                if lock_pct is not None and config.get("max_posicoes", 2) == 2:
                    configs.append(dict(config, max_posicoes=1))
                configs.append(config)
    return configs


def grade_E6():
    """Rodada 25 (passo 1 d): Tese D2 — a MOEDA decide a entrada: compra limitada (desconto) só se a moeda escolhida
    está abaixo da EMA diária; senão a mercado. Escolha pela calibração de passo 1 d (as 3 defasagens juntas)."""
    configs = [{"tese": "E", "timeframe": "1h", "escolha": "vol", "escolha_h": 336, "max_posicoes": 1, "meta_trava_pct": 4.1,
                "meta_modo": "limite"},
               {"tese": "E", "timeframe": "1h", "escolha": "vol", "escolha_h": 24, "max_posicoes": 1, "meta_trava_pct": 4.1,
                "meta_modo": "limite"}]
    for vol_hours in [24, 168, 336]:
        for limit_pct in [1.0, 2.0, 3.0]:
            for limit_hours in [24, 48]:
                for condition in [None, 20, 50]:
                    configs.append({"tese": "E", "timeframe": "1h", "escolha": "vol", "escolha_h": vol_hours, "max_posicoes": 1,
                                    "meta_trava_pct": 4.1, "meta_modo": "limite", "entrada_limite_pct": limit_pct,
                                    "entrada_limite_h": limit_hours, "limite_so_em_queda_d": condition})
    return configs


def grade_E_busca():
    """Rodada 26 (passo 1 d): busca aleatória ampla no espaço da Tese E (testa se o platô de ~74% / ~67% é real)."""
    import random as random_module
    generator = random_module.Random(20261115)
    configs = []
    seen = set()
    while len(configs) < 160:
        config = {"tese": "E", "timeframe": "1h", "meta_modo": "limite",
                  "meta_trava_pct": generator.choice([4.05, 4.1, 4.2]),
                  "escolha": generator.choice(["vol", "vol", "vol", "vol_rank", "sobrevendida", "momentum"]),
                  "escolha_h": generator.choice([6, 24, 72, 168, 336, 720])}
        if config["escolha"] == "vol_rank":
            config["rank"] = generator.choice([2, 3])
        structure = generator.choice(["1", "1", "escada", "troca", "rotacao"])
        config["max_posicoes"] = 1
        if structure == "escada":
            config.update(max_posicoes=2, escada_queda_pct=generator.choice([3.0, 4.0, 6.0, 8.0]),
                          escada_primeira=generator.choice([0.5, 0.536]))
        elif structure == "troca":
            config.update(troca_h=generator.choice([72, 120, 168]), troca_perda_pct=generator.choice([3.0, 5.0, 8.0]),
                          espera_reentrada_h=240)
        elif structure == "rotacao":
            config.update(rotacao=True, rebalanceia_h=generator.choice([6, 12, 24]), mantem_rank=generator.choice([2, 3]))
        if generator.random() < 0.5 and structure != "rotacao":
            config.update(entrada_limite_pct=generator.choice([0.5, 1.0, 2.0, 3.0]), entrada_limite_h=generator.choice([12, 24, 48]))
            if generator.random() < 0.5:
                config["limite_so_em_queda_d"] = generator.choice([20, 50])
        if generator.random() < 0.2:
            config["stop_pct"] = generator.choice([10.0, 15.0, 20.0])
            config["espera_reentrada_h"] = 12
        if generator.random() < 0.15:
            config["liquidez_top"] = generator.choice([6, 8])
        key = tuple(sorted((name, str(value)) for name, value in config.items()))
        if key in seen:
            continue
        seen.add(key)
        configs.append(config)
    return configs


def grade_media():
    """Rodadas 35–37 (passo 1 d, nos 3 universos): manter ≥ 70% e levar a média por janela a > 0.
    Filtros contra o topo de pump / tendência / queda forte, troca de moeda no dia 7–9 se estiver perdendo, entrada com desconto."""
    configs = []
    filters = [{}, {"sem_pump_h": 24, "sem_pump_pct": 5.0}, {"sem_pump_h": 72, "sem_pump_pct": 10.0},
               {"acima_ema_d": 20}, {"exclui_queda_30d_pct": 25}, {"escolha": "vol_rank", "rank": 2}]
    structures = [{}, {"troca_h": 168, "troca_perda_pct": 5.0, "espera_reentrada_h": 240},
                  {"troca_h": 192, "troca_perda_pct": 10.0, "espera_reentrada_h": 240},
                  {"troca_h": 216, "troca_perda_pct": 5.0, "espera_reentrada_h": 240}]
    entries = [{}, {"entrada_limite_pct": 2.0, "entrada_limite_h": 24}]
    for vol_hours in [168, 336]:
        for filter_rule in filters:
            for structure in structures:
                for entry in entries:
                    config = {"tese": "E", "timeframe": "1h", "escolha": "vol", "escolha_h": vol_hours, "max_posicoes": 1,
                              "meta_trava_pct": 4.1, "meta_modo": "limite"}
                    config.update(filter_rule)
                    config.update(structure)
                    config.update(entry)
                    configs.append(config)
    return configs


def grade_fronteira():
    """Rodadas 38–40 (passo 1 d, 3 universos): fronteira taxa × média — regras de escolha diferentes de 'mais volátil'."""
    configs = []
    choices = [{"escolha": "vol", "escolha_h": 336}, {"escolha": "vol_rank", "rank": 3, "escolha_h": 336},
               {"escolha": "vol_rank", "rank": 5, "escolha_h": 336}, {"escolha": "sobrevendida", "escolha_h": 72},
               {"escolha": "sobrevendida", "escolha_h": 168}, {"escolha": "momentum", "escolha_h": 24},
               {"escolha": "momentum", "escolha_h": 168}, {"escolha": "momentum", "escolha_h": 720},
               {"escolha": "capitulacao", "atr_mult": 3.0, "ema_dist_pct": 2.5}]
    for choice in choices:
        for lock_pct in [4.1, 6.0, None]:
            for entry in [{}, {"entrada_limite_pct": 2.0, "entrada_limite_h": 24}]:
                config = {"tese": "E", "timeframe": "1h", "max_posicoes": 1, "meta_modo": "limite", "meta_trava_pct": lock_pct}
                if lock_pct is None:
                    config["hold_h"] = 240     # sem meta: segura até o fim (referência de média)
                config.update(choice)
                config.update(entry)
                configs.append(config)
    return configs


def grade_mista():
    """Rodadas 41–43 (passo 1 d, 3 universos): escolha mista volatilidade + tendência (para tirar o viés de 'mais volátil rende menos')."""
    configs = []
    for trend_hours in [168, 720]:
        for weight in [0.25, 0.5, 1.0]:
            for entry in [{}, {"entrada_limite_pct": 2.0, "entrada_limite_h": 24}]:
                config = {"tese": "E", "timeframe": "1h", "escolha": "mista", "escolha_h": 336, "tendencia_h": trend_hours,
                          "peso_tendencia": weight, "max_posicoes": 1, "meta_trava_pct": 4.1, "meta_modo": "limite"}
                config.update(entry)
                configs.append(config)
    return configs


def grade_defesa_cesta():
    """Rodadas 44–46 (passo 1 d, 3 universos): defesa contra queda contínua usando o índice da própria cesta (vale em qualquer universo)."""
    configs = []
    base = {"tese": "E", "timeframe": "1h", "escolha": "vol", "escolha_h": 336, "max_posicoes": 1, "meta_trava_pct": 4.1, "meta_modo": "limite"}
    for days in [10, 20, 50]:
        configs.append(dict(base, caixa_baixa_cesta_d=days))
        for limit_pct in [2.0, 4.0]:
            configs.append(dict(base, limite_baixa_cesta_d=days, entrada_limite_pct=limit_pct, entrada_limite_h=48))
        configs.append(dict(base, limite_baixa_cesta_d=days, entrada_limite_pct=3.0, entrada_limite_h=48, max_posicoes=2, escada_queda_pct=6.0))
    configs.append(dict(base))
    return configs


def grade_defesa_cesta2():
    """Rodadas 47–49 (passo 1 d, 3 universos): vizinhança da defesa 'desconto só quando a cesta está em baixa' — escolha pela calibração."""
    configs = []
    for vol_hours in [168, 336]:
        for days in [10, 15, 20, 30]:
            for limit_pct in [1.0, 2.0, 3.0]:
                for limit_hours in [24, 48, 72]:
                    configs.append({"tese": "E", "timeframe": "1h", "escolha": "vol", "escolha_h": vol_hours, "max_posicoes": 1,
                                    "meta_trava_pct": 4.1, "meta_modo": "limite", "limite_baixa_cesta_d": days,
                                    "entrada_limite_pct": limit_pct, "entrada_limite_h": limit_hours})
    return configs


def grade_rede():
    """Rodadas 50–52 (passo 1 d, 3 universos): 'rede' — depois de uma queda funda, vende no repique e troca de moeda."""
    configs = [{"tese": "E", "timeframe": "1h", "escolha": "vol", "escolha_h": 336, "max_posicoes": 1, "meta_trava_pct": 4.1, "meta_modo": "limite"}]
    for drop_pct, exit_pct in [(8.0, 4.0), (10.0, 5.0), (12.0, 6.0), (15.0, 8.0), (10.0, 2.0), (15.0, 5.0)]:
        configs.append(dict(configs[0], rede_queda_pct=drop_pct, rede_saida_pct=exit_pct, espera_reentrada_h=240))
    return configs


def grade_par():
    """Rodadas 53–55 (passo 1 d, 3 universos): 2 posições de 5,5 USDT em moedas pouco correlacionadas + meta de ciclo."""
    base = {"tese": "E", "timeframe": "1h", "escolha": "vol", "escolha_h": 336, "meta_trava_pct": 4.1, "meta_modo": "limite"}
    configs = [dict(base, max_posicoes=1), dict(base, max_posicoes=2)]
    for correlation in [0.8, 0.6, 0.4]:
        configs.append(dict(base, max_posicoes=2, par_correlacao_max=correlation))
    return configs


def grade_combo():
    """Rodadas 56–58 (passo 1 d, 3 universos): combina as peças que melhoraram a calibração (defesa pela cesta + rede de resgate)."""
    configs = []
    for vol_hours in [168, 336]:
        for defense in [{}, {"limite_baixa_cesta_d": 20, "entrada_limite_pct": 2.0, "entrada_limite_h": 48},
                        {"limite_baixa_cesta_d": 30, "entrada_limite_pct": 2.0, "entrada_limite_h": 24}]:
            for net in [{}, {"rede_queda_pct": 15.0, "rede_saida_pct": 8.0, "espera_reentrada_h": 240}]:
                config = {"tese": "E", "timeframe": "1h", "escolha": "vol", "escolha_h": vol_hours, "max_posicoes": 1,
                          "meta_trava_pct": 4.1, "meta_modo": "limite"}
                config.update(defense)
                config.update(net)
                configs.append(config)
    return configs


def grade_E_busca2():
    """Rodadas 63–65 (passo 1 d, 3 universos): busca aleatória GRANDE com todas as peças novas (300 configs, semente nova)."""
    import random as random_module
    generator = random_module.Random(20261115 + 2)
    configs = []
    seen = set()
    while len(configs) < 300:
        config = {"tese": "E", "timeframe": "1h", "meta_modo": "limite", "meta_trava_pct": generator.choice([4.05, 4.1]),
                  "escolha": generator.choice(["vol", "vol", "vol", "vol_rank", "mista", "sobrevendida"]),
                  "escolha_h": generator.choice([24, 72, 168, 336, 720]), "max_posicoes": 1}
        if config["escolha"] == "vol_rank":
            config["rank"] = generator.choice([2, 3])
        if config["escolha"] == "mista":
            config.update(tendencia_h=generator.choice([168, 720]), peso_tendencia=generator.choice([0.25, 0.5, 1.0]))
        if generator.random() < 0.5:
            config.update(entrada_limite_pct=generator.choice([1.0, 2.0, 3.0]), entrada_limite_h=generator.choice([24, 48]))
            if generator.random() < 0.6:
                config["limite_baixa_cesta_d"] = generator.choice([10, 20, 30, 50])
        if generator.random() < 0.25:
            config.update(max_posicoes=2, escada_queda_pct=generator.choice([3.0, 4.0, 6.0]))
            if generator.random() < 0.5:
                config["escada_baixa_cesta_d"] = generator.choice([20, 30, 50])
        if generator.random() < 0.25:
            config.update(rede_queda_pct=generator.choice([10.0, 15.0, 20.0]), rede_saida_pct=generator.choice([4.0, 8.0]), espera_reentrada_h=240)
        if generator.random() < 0.2:
            config.update(sem_pump_h=generator.choice([24, 72]), sem_pump_pct=generator.choice([5.0, 10.0]))
        if generator.random() < 0.15:
            config.update(troca_h=generator.choice([168, 192]), troca_perda_pct=generator.choice([5.0, 10.0]), espera_reentrada_h=240)
        key = tuple(sorted((name, str(value)) for name, value in config.items()))
        if key in seen:
            continue
        seen.add(key)
        configs.append(config)
    return configs
