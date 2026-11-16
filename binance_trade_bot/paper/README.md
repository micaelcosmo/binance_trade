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
  D-202) só quando o preço **atravessa** o limite em `LIMIT_FILL_THROUGH_PCT` = 0,05% (D-019, mesma
  regra da sim-002; tocar o limite não basta): a **mínima de uma vela de 1m inteira dentro da validade**
  fica ≤ limite × (1 − 0,0005) ou o preço atual, lido a cada consulta, está ≤ esse gatilho (gravado na
  ordem como `fillTriggerPrice`). Os minutos parciais da colocação e da expiração só contam pelo preço
  atual (regra conservadora). Vencida a validade sem fill, expira e devolve a reserva;
  o motor volta a procurar entradas. Enquanto pendente, nenhuma entrada nova. Mínimo de 5 USDT e
  `min_entry_balance` valem como na entrada a mercado. No modo real nada disso roda (entrada sempre a
  mercado). O Tribunal de swap continua comprando a mercado.
- **Veto de queda D1 (D-021, só papel, ligado por padrão):** réplica da variante D1 de
  `simulation/modo_queda.py` (`strategies/fall_veto.py`). Amplitude = fração das moedas de
  `fall_veto_breadth_coins` cujo fechamento da última vela de 1h **fechada** está abaixo da EMA de
  `fall_veto_breadth_ema_hours` (336) h dos fechamentos de 1h (mesma EMA da simulação: `ffill` +
  `ewm(span, adjust=False, min_periods=span)`), com pelo menos `max(3, len(lista) // 2)` moedas válidas.
  A lista padrão é o universo em que o limite de 70% foi calibrado — as 11 moedas de `data/sim`:
  `ADA,AVAX,BNB,BTC,DOGE,ETH,LINK,POL,SOL,TRUMP,XRP` — e **não** depende da `SUPPORTED_COIN_LIST`
  (as moedas que a profit_gain opera não mudam).
  Com amplitude ≥ `fall_veto_breadth_min_fraction` (0,7) o detector liga e fica ligado enquanto houver
  disparo nas últimas `fall_veto_hold_hours + 1` (25) velas de 1h: apaga 25 h depois do fechamento da
  última vela que disparou (`ativoAte`). Ligado: nenhuma entrada nova (a IA não é chamada; ordem limit
  pendente é cancelada; Tribunal sem candidatas) e, com `fall_veto_early_exit`, a posição aberta é vendida
  a mercado no scout seguinte (motivo `SAIDA_QUEDA`). Dados: 1000 velas de 1h por moeda na 1ª vez, depois
  só as novas, recalculado a cada vela de 1h fechada (independe da mineração espaçada da D-403). Falha de
  consulta mantém o último estado conhecido (também após reinício, via `profit_gain_state.json`).
  No modo real nada disso roda.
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
| `estado.json` | snapshot do ciclo (contrato da UNIT-013), escrita atômica; `usdt` = livre + reservado por ordem limit; `entradaLimit` = colocadas, preenchidas, expiradas, `taxaPreenchimentoPct` (preenchidas ÷ resolvidas, acumulada), `tempoMedioAteFillSeg` e a ordem `pendente`; `vetoQueda` = `ligado`, `fracaoAbaixoEma` (0–1), `moedasAvaliadas`, `limiteFracao`, `emaHoras`, `esperaHoras`, `ativoAte`, `entradasVetadas`, `saidasAntecipadas` (acumulados entre reinícios), `atualizadoEm` |
| `eventos.jsonl` | scan, candidata, regime, ia, compra, venda, limite, veto_queda, saida_queda, erro, inicio, fim (venda da saída antecipada: `motivo` = `saida_queda`) |
| `veto_queda.jsonl` | 1 linha por `entrada_vetada` (no máximo 1 por vela de 1h do detector, com a amplitude e as candidatas) ou `saida_antecipada` (moeda, preço, P/L %). Base dos contadores acumulados de `vetoQueda` |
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
- Fill da ordem limit sem livro de ofertas nem fila de prioridade: a exigência de atravessar o limite em
  0,05% (D-019) aproxima a fila de forma conservadora, mas não a reproduz. A `precoMinimoVisto` das
  expiradas permite reavaliar o quanto faltou.
- O stub de IA não tem valor preditivo: serve para exercitar o pipeline, não para medir a IA.
- Os contadores de `funil`/`ciclos` valem só para o processo atual (D-502: zerados a cada subida, junto
  com `iniciadoEm`). Carteira, trades, `eventos.jsonl` e o resto do estado continuam persistidos.
- As flags da UI (`force_sell.flag` etc.) só afetam o papel se criadas em `data/paper/`.
