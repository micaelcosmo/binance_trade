# Modo papel (paper trading) — UNIT-013

Roda o **motor real** (`python -m binance_trade_bot`, estratégia `profit_gain`) de ponta a ponta
**sem tocar na conta**: preços e velas vêm de endpoints **públicos** da Binance, saldo e ordens
vivem numa exchange **simulada**, e a IA é um **stub determinístico** (nada de Gemini).

## Como ligar

```bash
# a partir de D:\binance_trade, com o venv 3.13
PAPER=1 PYTHONUTF8=1 D:\binance_trade_work\venv313\Scripts\python.exe -m binance_trade_bot
```

| Variável / chave | Padrão | Efeito |
|---|---|---|
| `PAPER=1` (env) | desligado | liga o modo papel. `PAPER=0` desliga mesmo com o cfg ligado (a env manda). |
| `paper_mode = true` em `[profit_gain]` do `user.cfg` | `false` | alternativa à env. |
| `PAPER_SALDO_USDT` | `11` | saldo virtual inicial em USDT (só vale ao **criar** a carteira). Com saldo pequeno valem as regras reais: entrada vetada se o USDT livre < `min_entry_balance` (5,1) e ordem recusada abaixo do notional mínimo de 5 USDT. |
| `PAPER_AI` | `stub` | única opção aceita; qualquer outro valor aborta a subida. |

Zerar o papel: pare o processo e apague `data/paper/` (carteira, diário e estado).

## O que é simulado e o que é real

- **Real (público, sem chave):** `get_klines`, `get_ticker`, `get_symbol_ticker`, `get_symbol_info`
  (cacheado), `ping` etc. O cliente da python-binance é criado com `api_key=None, api_secret=None`,
  sem ping no construtor, e o `_request` é blindado: qualquer requisição **assinada** levanta
  `PaperPrivateEndpointError` antes de sair para a rede.
- **Simulado (`PaperClient` sobre `simulation/mock_exchange.MockExchange`):** `get_account`,
  `get_asset_balance`, `create_order` / `order_market_*` (só MARKET), `get_my_trades`, `get_order`,
  `get_all_orders`, `get_open_orders` (sempre vazio), `cancel_order` (sempre "Unknown order").
  Taxa 0,1% (no ativo recebido) e slippage 0,05% contra o usuário. A resposta da ordem segue o
  formato da Binance (`executedQty`, `cummulativeQuoteQty`, `fills`), então
  `_extract_avg_fill_price` registra o preço médio simulado.
- **Bloqueado (fail-closed):** qualquer outro método privado (ex.: `get_trade_fee`, `withdraw`,
  `stream_get_listen_key`) levanta `PaperPrivateEndpointError`.
- **Desligado:** user-data stream / websocket (`NullStreamManager`); notificações apprise; leitura
  das chaves (a `Config` zera `BINANCE_API_KEY/SECRET` em papel); `MarketAnalyzer` (Gemini) — a
  estratégia recebe `PaperStubAnalyzer` via `config.AI_ANALYZER_FACTORY` e o boot aborta se não for o stub.
- **IA stub:** entrada aprova a candidata mais "esticada" (menor `ema21_1h_distance_pct`; empate →
  menor variação 24h → alfabética) com confiança **92**; Tribunal de swap sempre **HOLD**. A saída passa
  por `ai_validation.normalize_verdict`, como a do Gemini.

## Arquivos (todos em `data/paper/`, gitignored)

| Arquivo | Conteúdo |
|---|---|
| `carteira.json` | carteira virtual (saldos, ordens, trades); recarregada no reinício |
| `estado.json` | snapshot do ciclo (contrato da UNIT-013), escrita atômica |
| `eventos.jsonl` | scan, candidata, regime, ia, compra, venda, erro, inicio, fim |
| `equity.jsonl` | patrimônio a cada ciclo |
| `precos.jsonl` | preço/alvo/stop da posição a cada ciclo com posição aberta |
| `bot_status.json`, `profit_gain_state.json`, `*.flag` | estado/flags do motor em papel (o modo real continua na raiz) |
| `crypto_trading.db` | SQLite legado do motor, separado do real |

Log: `logs/paper_trading.log` (o real continua em `logs/crypto_trading.log`).

## Limitações

- Só a estratégia `profit_gain` (as outras dependem do user-data stream).
- Execução imediata ao último preço público + slippage fixo; sem livro de ofertas, sem fill parcial,
  sem LOT_SIZE/minNotional da Binance além do mínimo de 5 USDT do mock.
- O stub de IA não tem valor preditivo: serve para exercitar o pipeline, não para medir a IA.
- Os contadores de `funil`/`ciclos` são acumulados desde a criação do `estado.json`; `iniciadoEm` é o
  início do processo atual.
- As flags da UI (`force_sell.flag` etc.) só afetam o papel se criadas em `data/paper/`.
