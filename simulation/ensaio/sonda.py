"""Sonda: chama get_enriched_data do bot real no replay em minutos vizinhos (reprodução do achado 2).

    python -m simulation.ensaio.sonda t139B_h08_2026-08 LINK "2026-08-18 03:00"
"""
import json
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from simulation.ensaio.cenarios import all_scenarios
from simulation.ensaio.harness import EnsaioRun
from simulation.ensaio.mercado import date_to_ms, BAR_MS
scenario = all_scenarios()[sys.argv[1]]
run = EnsaioRun(scenario)
strategy = run.build_strategy()
coin = sys.argv[2]
bar_ms = date_to_ms(sys.argv[3])
for minute_bar, minute in [(bar_ms - BAR_MS, 15), (bar_ms - BAR_MS, 10), (bar_ms, 0), (bar_ms, 5), (bar_ms, 15)]:
    run.market.set_tick(minute_bar, minute)
    run.clock.now = minute_bar / 1000 + (1 if minute == 0 else 899 if minute == 15 else minute * 60)
    data, up = strategy.get_enriched_data(coin + "USDT")
    keys = ["current_price", "change_24h_pct", "min_24h_change_pct", "required_atr_bottom_pct", "touched_lower_band_15m",
            "touched_lower_band_1h", "volume_15m_pct", "ema21_1h_distance_pct"]
    print(run.market.current_bar_ms, minute, {key: data[key] for key in keys}, "regime", strategy._regime_allows_entry(coin + "USDT"))
run.patch.restore(); run.cleanup()
