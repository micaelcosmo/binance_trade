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
| `PAPER_SALDO_USDT` | `15` | saldo virtual inicial em USDT (D-405; era 11). Só vale ao **criar** a carteira: com `data/paper/carteira.json` existente, o saldo salvo é recarregado. Com saldo pequeno valem as regras reais: entrada vetada se o USDT livre < `min_entry_balance` (5,1) e ordem recusada abaixo do notional mínimo de 5 USDT. |
| `PAPER_AI` | `stub` | única opção aceita; qualquer outro valor aborta a subida. |

Zerar o papel: pare o processo e apague `data/paper/` (carteira, diário e estado).
Recriar só a carteira (ex.: para valer o saldo padrão novo): pare o processo e apague
`data/paper/carteira.json` — na próxima subida ela é criada com `PAPER_SALDO_USDT`. O placar
(ganhos/perdas) e o registro da posição ficam em `data/paper/profit_gain_state.json`: apague-o junto
se quiser recomeçar o placar.

## O que é simulado e o que é real

- **Real (público, sem chave):** `get_klines`, `get_ticker`, `get_symbol_ticker`, `get_symbol_info`
  (cacheado), `ping` etc. O cliente da python-binance é criado com `api_key=None, api_secret=None`,
  sem ping no construtor, e o `_request` é blindado: qualquer requisição **assinada** levanta
  `PaperPrivateEndpointError` antes de sair para a rede.
- **Simulado (`PaperClient` sobre `simulation/mock_exchange.MockExchange`):** `get_account`,
  `get_asset_balance`, `create_order` / `order_market_*` (MARKET e compra LIMIT), `get_my_trades`,
  `get_order`, `get_all_orders`, `get_open_orders` (ordens limit abertas), `cancel_order` (só ordem limit
  aberta; senão "Unknown order"). Taxa 0,1% (no ativo recebido) e slippage 0,05% contra o usuário na
  ordem a mercado. A resposta da ordem segue o formato da Binance (`executedQty`,
  `cummulativeQuoteQty`, `fills`), então `_extract_avg_fill_price` registra o preço médio simulado.
- **Entrada limit (D-210, só papel, ligada por padrão):** a compra aprovada pela IA vira uma ordem
  limit `limit_entry_offset_pct` (0,6%) abaixo do preço do sinal, válida `limit_entry_validity_seconds`
  (3600 s). O USDT fica reservado (`locked`). Preenche ao preço limite (maker: sem slippage, taxa 0,1%,
  D-202) quando a **mínima de uma vela de 1m inteira dentro da validade** fica ≤ limite ou quando o
  preço atual, lido a cada consulta, está ≤ limite. Os minutos parciais da colocação e da expiração só
  contam pelo preço atual (regra conservadora). Vencida a validade sem fill, expira e devolve a reserva;
  o motor volta a procurar entradas. Enquanto pendente, nenhuma entrada nova. Mínimo de 5 USDT e
  `min_entry_balance` valem como na entrada a mercado. No modo real nada disso roda (entrada sempre a
  mercado). O Tribunal de swap continua comprando a mercado.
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
| `estado.json` | snapshot do ciclo (contrato da UNIT-013), escrita atômica; `usdt` = livre + reservado por ordem limit; `entradaLimit` = colocadas, preenchidas, expiradas, `taxaPreenchimentoPct` (preenchidas ÷ resolvidas, acumulada), `tempoMedioAteFillSeg` e a ordem `pendente` |
| `eventos.jsonl` | scan, candidata, regime, ia, compra, venda, limite, erro, inicio, fim |
| `entradas_limit.jsonl` | 1 linha por entrada limit: `colocada` (preço do sinal, limite, qtd, validade), `preenchida` (preço do fill, segundos até o fill) ou `expirada` (mínima vista na janela). Base da taxa acumulada (sobrevive a reinícios; zerar = apagar o arquivo) |
| `equity.jsonl` | patrimônio a cada ciclo |
| `precos.jsonl` | preço/alvo/stop da posição a cada ciclo com posição aberta |
| `bot_status.json`, `profit_gain_state.json`, `*.flag` | estado/flags do motor em papel (o modo real continua na raiz) |
| `crypto_trading.db` | SQLite legado do motor, separado do real |

Log: `logs/paper_trading.log` (o real continua em `logs/crypto_trading.log`).

## Limitações

- Só a estratégia `profit_gain` (as outras dependem do user-data stream).
- Execução imediata ao último preço público + slippage fixo; sem livro de ofertas, sem fill parcial,
  sem LOT_SIZE/minNotional da Binance além do mínimo de 5 USDT do mock.
- Fill da ordem limit por "tocou o limite" (mínima ≤ limite) — sem fila de prioridade no livro, então
  tende a superestimar o fill frente à corretora real; a sim-002 exigia a mínima atravessar o limite em
  0,05%. A `precoMinimoVisto` das expiradas permite reavaliar essa regra.
- O stub de IA não tem valor preditivo: serve para exercitar o pipeline, não para medir a IA.
- Os contadores de `funil`/`ciclos` valem só para o processo atual (D-502: zerados a cada subida, junto
  com `iniciadoEm`). Carteira, trades, `eventos.jsonl` e o resto do estado continuam persistidos.
- As flags da UI (`force_sell.flag` etc.) só afetam o papel se criadas em `data/paper/`.
