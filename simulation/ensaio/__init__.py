"""Ensaio do bot REAL (T-136): a ``Strategy`` da profit_gain rodando sobre uma linha do tempo.

Nada aqui altera o núcleo do bot (``binance_trade_bot/``). O ensaio é infraestrutura de teste:

- ``mercado``  : linha do tempo (velas de 15m do cache ``data/sim``, deformações sintéticas) e o
                 cliente PÚBLICO de replay (klines, ticker, exchangeInfo) que o ``PaperClient`` usa;
- ``relogio``  : relógio simulado e o patch de ``time``/``datetime`` no namespace do módulo da estratégia;
- ``harness``  : monta a ``Strategy`` como o modo papel, percorre os ticks, injeta falhas, checa
                 invariantes e mede o objetivo (11 → 13/14/15 USDT);
- ``cenarios`` : janelas históricas e sintéticos adversariais;
- ``paridade`` : bot real × ``simulation/engine.py`` (via ``simulation/modo_queda.run_window``);
- ``rodar``    : CLI (``python -m simulation.ensaio.rodar --cenario X`` / ``--todos``).
"""
