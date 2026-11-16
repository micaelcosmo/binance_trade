"""Variantes do modo queda testadas na calibração (T-132). Cada rodada nasce de um diagnóstico (ver tese-queda-001.md).

Todas rodam por cima da profit_gain atual (gate SMA200 diário do ativo ligado, D-407). Calibração só no universo original.
"""
from simulation.modo_queda import QuedaParams

# Rodada 1 — diagnóstico dos 397 trades da calibração (orig): só as medidas LENTAS de mercado separam um pouco os
# trades (BTC abaixo da EMA de 336 h, ≥ 70% das moedas abaixo da EMA de 336 h: ~1 erro-padrão). Queda funda do
# PRÓPRIO ativo é entrada MELHOR (ativo 10% abaixo da máxima de 7 d: +0,13%/trade, stops 17%), então veto por
# queda do ativo só entra como teste da hipótese. Para a saída antecipada, os melhores no diagnóstico foram
# amplitude 336 h ≥ 0,9, BTC < EMA 72 h e ativo 10% abaixo da máxima de 7 d.
RODADA_1 = [
    # A — mercado lento, veta entrada e sai quando liga
    QuedaParams(name="A1 BTC<EMA336h", btc_ema_h=336),
    QuedaParams(name="A2 amplitude336h>=70%", breadth_ema_h=336, breadth_min_frac=0.7),
    QuedaParams(name="A3 BTC<EMA336h OU amplitude336h>=70%", btc_ema_h=336, breadth_ema_h=336, breadth_min_frac=0.7),
    QuedaParams(name="A4 BTC<EMA336h E amplitude336h>=70%", btc_ema_h=336, breadth_ema_h=336, breadth_min_frac=0.7,
                combine="all"),
    QuedaParams(name="A5 BTC<EMA168h", btc_ema_h=168),
    QuedaParams(name="A6 amplitude168h>=70%", breadth_ema_h=168, breadth_min_frac=0.7),
    # B — separa o efeito do veto de entrada e o da saída antecipada
    QuedaParams(name="B1 amplitude336h>=70% só veta entrada", breadth_ema_h=336, breadth_min_frac=0.7, early_exit=False),
    QuedaParams(name="B2 BTC<EMA336h só veta entrada", btc_ema_h=336, early_exit=False),
    QuedaParams(name="B3 só saída: amplitude336h>=90%", early_exit=True, block_entries=False,
                exit_detector={"breadth_ema_h": 336, "breadth_min_frac": 0.9}),
    QuedaParams(name="B4 só saída: BTC<EMA72h", block_entries=False, exit_detector={"btc_ema_h": 72}),
    QuedaParams(name="B5 só saída: ativo 10% abaixo da máx. 7d", block_entries=False,
                exit_detector={"asset_drawdown_days": 7, "asset_drawdown_pct": 10.0}),
    # C — veto lento na entrada + saída rápida
    QuedaParams(name="C1 veto amplitude336h>=70% + saída BTC<EMA72h", breadth_ema_h=336, breadth_min_frac=0.7,
                exit_detector={"btc_ema_h": 72}),
    QuedaParams(name="C2 veto BTC<EMA336h + saída amplitude336h>=90%", btc_ema_h=336,
                exit_detector={"breadth_ema_h": 336, "breadth_min_frac": 0.9}),
    # D — esperar o regime virar (o sinal só apaga depois de N h sem disparar)
    QuedaParams(name="D1 amplitude336h>=70% espera 24h", breadth_ema_h=336, breadth_min_frac=0.7, hold_h=24),
    QuedaParams(name="D2 amplitude336h>=70% espera 72h", breadth_ema_h=336, breadth_min_frac=0.7, hold_h=72),
    QuedaParams(name="D3 BTC<EMA336h espera 72h", btc_ema_h=336, hold_h=72),
    # E — hipóteses do Micael: queda do próprio ativo e queda rápida do BTC
    QuedaParams(name="E1 ativo<EMA336h-3%", asset_ema_h=336, asset_ema_margin_pct=3.0),
    QuedaParams(name="E2 ativo 15% abaixo da máx. 14d", asset_drawdown_days=14, asset_drawdown_pct=15.0),
    QuedaParams(name="E3 BTC 5% abaixo da máx. 3d espera 24h", btc_drawdown_days=3, btc_drawdown_pct=5.0, hold_h=24),
]

# Rodada 2 — diagnóstico da rodada 1: (a) quase todo o ganho vem de VETAR entradas no mercado fraco (os trades
# vetados têm edge bruto ≈ 0 e só pagam taxa); (b) a saída antecipada sozinha piora (vende e recompra: 10–14
# trades/janela); (c) detectores rápidos (72–168 h, 3 d) pioram; (d) a espera de 24 h depois do sinal apagar foi
# a maior melhora (A2 +0,01% → D1 +0,48%/janela), mas 72 h volta a +0,10%. Esta rodada mede se isso é um platô
# (vizinhos de espera, limiar e EMA) ou um pico isolado, e separa o efeito da saída com a espera.
RODADA_2 = [
    QuedaParams(name="R2a amplitude336h>=70% espera 12h", breadth_ema_h=336, breadth_min_frac=0.7, hold_h=12),
    QuedaParams(name="R2b amplitude336h>=70% espera 48h", breadth_ema_h=336, breadth_min_frac=0.7, hold_h=48),
    QuedaParams(name="R2c amplitude336h>=70% espera 24h só veta entrada", breadth_ema_h=336, breadth_min_frac=0.7,
                hold_h=24, early_exit=False),
    QuedaParams(name="R2d amplitude336h>=60% espera 24h", breadth_ema_h=336, breadth_min_frac=0.6, hold_h=24),
    QuedaParams(name="R2e amplitude336h>=80% espera 24h", breadth_ema_h=336, breadth_min_frac=0.8, hold_h=24),
    QuedaParams(name="R2f amplitude240h>=70% espera 24h", breadth_ema_h=240, breadth_min_frac=0.7, hold_h=24),
    QuedaParams(name="R2g amplitude504h>=70% espera 24h", breadth_ema_h=504, breadth_min_frac=0.7, hold_h=24),
    QuedaParams(name="R2h BTC<EMA336h E amplitude336h>=70% espera 24h", btc_ema_h=336, breadth_ema_h=336,
                breadth_min_frac=0.7, combine="all", hold_h=24),
    QuedaParams(name="R2i veto BTC<EMA336h espera 24h + saída amplitude336h>=90%", btc_ema_h=336, hold_h=24,
                exit_detector={"breadth_ema_h": 336, "breadth_min_frac": 0.9}),
]

VARIANTES_RODADA = {1: RODADA_1, 2: RODADA_2}
