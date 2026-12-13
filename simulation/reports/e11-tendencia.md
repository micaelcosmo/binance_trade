# E11 / T-142: seguir tendência / rompimento por moeda, 11 → 13/14/15 USDT em 25 dias

Autor: ag-tendencia. Data: 13/12/2026, 02:24–02:50 (horário local, −03:00). Congelamento às 02:42:06, antes de
qualquer validação.

## Resumo

1. **Não passa no critério.** Nenhuma das 122 variantes passou, nem na calibração; o teto foi 35% de toque em 13.
   Na validação (V1+V2, 1.823 janelas), a melhor congelada ("1h d48 + amplitude 50% + chandelier 6 + trava de perda
   9,5") toca 13 / 14 / 15 em **28,6% / 15,7% / 10,9%** (EP do toque ±5,3 p.p.). Ela termina, em média, com
   **11,07 com trava em 13** (EP ±0,16), e **0,16%** das janelas ficam abaixo de 9. O critério pedia ≥ 50%, ≥ 11,5
   e ≤ 5%.
2. **A estratégia não tem vantagem.** As janelas que não tocam 13 terminam em média em 10,29. Uma estratégia sem
   vantagem nenhuma, nessas condições, tocaria 13 em (11 − 10,29)/(13 − 10,29) = **26%**. A observada toca em 28,6%.
   A vantagem por trade é de +0,27%, contra 0,30% de custo de ida e volta.
3. **O que ela entrega:** o mesmo toque em 13 de "segurar a cesta" nas mesmas janelas (27,8%), com risco muito menor.
   A cesta fica abaixo de 9 em 15,6% das janelas; a estratégia, em 0,16%. Ela fica em USDT 69% do tempo. Isso vem da
   trava de perda e do regime, não de prever a moeda. Ela só bate a meta quando o mercado sobe: no terço de janelas
   com a cesta em alta, toca 13 em 60%; com a cesta em queda, em 8%.

| Validação V1+V2 (1.823 janelas) | Toca 13 | Toca 14 | Toca 15 | Esperado com trava 13 / 14 / 15 | Final < 9 (trava 13) | Trades/janela | Tempo em USDT |
|---|---:|---:|---:|---|---:|---:|---:|
| **C: 1h d48 amp 50% chand 6 perda 9,5** (melhor) | **28,6%** ±5,3 | 15,7% | 10,9% | **11,07** ±0,16 / 11,00 / 11,01 | 0,16% | 4,0 | 69% |
| A: 4h d90 mom84 perda 9,5 | 27,5% ±5,2 | 17,7% | 11,8% | 10,98 ±0,16 / 10,97 / 10,97 | 0,05% | 3,3 | 74% |
| B: 4h d12 amp 50% ema240 perda 9,5 | 22,1% ±4,9 | 15,4% | 9,5% | 11,06 ±0,14 / 11,07 / 11,03 | 0,11% | 2,9 | 77% |
| Ref.: segurar a cesta (mesmas janelas) | 27,8% ±5,3 | 16,1% | 10,5% | 10,86 ±0,21 | 15,6% | — | 0% |
| Ref.: ficar em USDT | 0% | 0% | 0% | 11,00 | 0% | 0 | 100% |
| Ref. E10: profit_gain trail 8/2.5 + D1 (outra régua: 513 janelas) | 8,2% | 3,3% | 0,4% | 10,95 | 1,4% | — | — |

"±" é o erro-padrão por blocos independentes (janelas sem sobreposição, passo de 25 dias), descrito na seção
Validação.

## 1. Protocolo

Segui à risca o protocolo de [e11-plano.md](e11-plano.md):

- **Janelas:** 25 dias, uma por dia começando às 00:00 UTC, a partir de 15/07/2024, cada uma partindo de 11 USDT.
  Os indicadores podem usar o histórico anterior ao início da janela.
- **Calibração:** só o universo `sim`, com janelas que terminam até 30/04/2026 (630 janelas, cerca de 25
  independentes).
- **Validação (uma vez, sem reajuste):**
  - V1 = `sim` com início a partir de 01/05/2026 (171 janelas);
  - V2 = `sim2` e `sim3` inteiros (826 janelas cada: calibração, ponte e validação), mais o recorte a partir de
    01/05/2026 (171 cada).
  - O critério vale para V1+V2 = 1.823 janelas.
- **Execução:**
  - decisão na vela fechada e compra na abertura da hora seguinte;
  - velas de 4h, 12h e 1d derivadas do 1h, com blocos alinhados a 00:00 UTC e só blocos completos (o sim2 e o sim3
    não têm velas de 4h);
  - stop na hora, no pior caso O→L→H→C: se a hora passa pelo stop e pela meta, vale o stop; se a hora já abre
    abaixo do stop, vende na abertura;
  - custos: taxa de 0,1% e slippage de 0,05% por lado;
  - abre posição só com ≥ 5,10 USDT livres e usa 99% do saldo;
  - spot, sem alavancagem.
- **Trava de meta:**
  - 1 slot: toca quando a máxima da hora passa, com folga de 0,05%, o preço que leva a equity líquida à meta; vende
    em max(abertura, alvo);
  - 2 slots: equity no close ≥ meta → vende na abertura seguinte.
  - Antes do primeiro toque, as trajetórias com e sem trava são idênticas. Por isso uma rodada só mede 13, 14 e 15,
    como no E10.
- **Trava de perda (parâmetro da estratégia):** se a equity no close da hora ficar abaixo de X, vende na abertura
  seguinte e para a janela. Um gap pode levar o resultado para baixo de X.

## 2. Sanidade do simulador

Comando: `python -m simulation.pesquisa.tendencia sanidade`.

| Universo | Janelas calib / ponte / valid | Cesta toca 13 na validação (meu) | E10 | Ficar em USDT |
|---|---|---:|---:|---:|
| sim (orig) | 630 / 25 / 171 | 21,6% | 21,6% | 11,00 |
| sim2 | 630 / 25 / 171 | 35,1% | 35,1% | 11,00 |
| sim3 | 630 / 25 / 171 | 28,7% | 28,7% | 11,00 |
| 3 universos (513) | | 28,46% (14: 19,3%; 15: 12,9%; esperado 11,07) | 28,5% / 19,3% / 12,9% / 11,07 | 11,00 |

- **Segurar uma moeda pelo simulador** (compra na abertura, sem stop), comparado com a conta direta: diferença máxima
  de 0,00 USDT em BTC e SOL, 83 janelas cada.
- **Testes:** `tests/test_pesquisa_tendencia.py`, 10 testes passando.
  - **Sem lookahead (1):** cortar os dados na hora t não muda nenhum sinal decidido até t: entrada, saída, regime,
    ATR e score, em 3 configurações (4h Donchian com todos os filtros, 1h squeeze + amplitude, 2 slots).
  - **Sem lookahead (2):** embaralhar os preços e volumes depois de t não muda nenhum trade encerrado antes de t nem
    toque antes de t. O teste não é vazio: há 17, 51 e 73 trades antes do corte.
  - **Mecânica:** ficar em USDT dá 11,00; a cesta dá 21,6%; segurar uma moeda bate com a conta direta.
  - **Stop:** numa vela sintética que passa pelo stop e pela meta, a saída é no stop e a meta não conta.

## 3. Grid da calibração

122 variantes, todas em [e11-tendencia-calibracao.csv](e11-tendencia-calibracao.csv). É teste múltiplo: o EP do
toque na calibração é cerca de ±9,5 p.p., então o máximo de 122 tentativas é otimista por construção.

| Rodada | Nº | O que testou | Achado |
|---|---:|---|---|
| 1 | 35 | uma alavanca por vez sobre a base 4h Donchian 60 (10 d), stop 2 ATR, chandelier 3 ATR. Alavancas: canal 2–20 d em 4h e 1h, chandelier 2–8, stop inicial, mínima de M, volume, squeeze, EMA da moeda, força relativa, regime (BTC/amplitude), escolha da moeda, ATR% mínimo, aperto perto da meta, trava de perda, 2 slots, teto do stop | base: 30% / 11,12 / 5,9% < 9. Melhor: d90 (35%, 11,38). Squeeze (15–19%) e 2 slots (14%) pioram. A trava de perda 9,5 zera o < 9 sem custar toque |
| 2 | 30 | combinações em torno de d90 e de 1h d240 | platô de 33–35% com esperado ~11,4. d72 dá 26% e d105 dá 24%: **o pico em d90 é parcialmente ruído** |
| 3 | 25 | vizinhança de d90 (d78–d96); canais curtos com trava de perda; 1h com chandelier largo | vizinhança: 27,6 / 32,5 / 35 / 32,5%. Canal curto + regime de amplitude sobe o toque em 14/15 (23% / 14%) |
| 4 | 20 | canal curto (d6–d30) com amplitude 40/50/60%, variações de saída, filtros e 1h d48 | 26–34%, esperado até 11,47 |
| 5 | 12 | Turtle clássico em velas de 1d e 12h | pior: 16–26%, esperado 10,7–11,1 |

- **Na calibração:**
  - toque máximo em 13 de 35,1%, e 44 variantes com toque ≥ 30%;
  - esperado máximo de 11,47; nenhuma variante teve esperado ≥ 11,5;
  - **nenhuma variante passou no critério.**
- **Fronteira da calibração** (toque decrescente, só as que melhoram o esperado):

| Variante | Toca 13 | 14 | 15 | Esperado 13 | < 9 |
|---|---:|---:|---:|---:|---:|
| d90 | 35,1% | 16,2% | 5,9% | 11,38 | 2,1% |
| d90 mom84 | 35,1% | 16,0% | 8,4% | 11,42 | 2,2% |
| d90 mom84 perda 9,5 | 34,8% | 15,7% | 8,1% | 11,42 | 0% |
| d90 mom84 vol 1,5 stop 1,5 perda 9,5 | 34,1% | 16,3% | 7,6% | 11,43 | 0% |
| d90 mom84 stop 1,5 perda 9,5 | 33,0% | 15,1% | 8,1% | 11,44 | 0% |
| d12 amp 50% ema240 perda 9,5 | 31,3% | 23,3% | 16,0% | 11,47 | 0% |

## 4. Congeladas

Arquivo: [e11-tendencia-congeladas.json](e11-tendencia-congeladas.json), gravado em 2026-12-13T02:42:06-03:00.

Regras de escolha, declaradas antes de validar:

- **(A) maior toque em 13 com trava de perda:** R3 d90 mom84 perda 9,5.
- **(B) maior esperado com trava em 13:** R4 d12 amp 50% ema240 perda 9,5.
- **(C) melhor variante em velas de 1h:** R4 1h d48 amp 50% chand 6 perda 9,5. É outra escala de tempo e diversifica
  o risco de sobreajuste.

## 5. Validação (uma vez, sem reajuste)

Arquivo: [e11-tendencia-validacao.csv](e11-tendencia-validacao.csv).

| Recorte | Janelas | A: toca 13 / esp. | B: toca 13 / esp. | C: toca 13 / esp. |
|---|---:|---|---|---|
| Calibração (sim, para comparar) | 630 | 34,8% / 11,42 | 31,3% / 11,47 | 33,3% / 11,40 |
| **V1: sim a partir de 05/2026** | 171 | **11,7%** / 10,41 | 14,6% / 10,73 | 19,3% / 11,04 |
| V2: sim2 inteiro | 826 | 24,3% / 10,98 | 19,2% / 11,04 | 28,0% / 11,05 |
| V2: sim3 inteiro | 826 | 34,0% / 11,09 | 26,5% / 11,15 | 31,1% / 11,09 |
| V2: recorte a partir de 05/2026 | 342 | 52,3% / 11,63 | 35,4% / 11,31 | 31,9% / 10,95 |
| **V1+V2 (critério)** | 1.823 | **27,5%** ±5,2 / 10,98 ±0,16 | **22,1%** ±4,9 / 11,06 ±0,14 | **28,6%** ±5,3 / 11,07 ±0,16 |
| V1+V2 recorte a partir de 05/2026 | 513 | 38,8% ±10,2 / 11,23 ±0,33 | 28,5% / 11,11 | 27,7% / 10,98 |

- **Perda fora da amostra.** A calibração passa de ~34% de toque e 11,4 de esperado para ~27% e 11,0 na validação.
  No V1, com as mesmas moedas logo depois, A cai para 11,7%.
- **O 52,3% de A no recorte V2 a partir de 05/2026 não é evidência.** São 342 janelas, cerca de 14 independentes,
  com EP de ±14 p.p.; é um dos 7 recortes × 3 candidatas. No mesmo período, nas moedas do `sim` (V1), A tocou em
  11,7%.
- **Erro-padrão:** média dos 25 deslocamentos de janelas sem sobreposição (passo de 25 dias), por universo,
  combinada com pesos.

## 6. Diagnóstico

Comando: `python -m simulation.pesquisa.tendencia diagnostico`.

**Ganho por trade.** Rodada contínua, sem travas: sim a partir de 05/2026, sim2 e sim3 inteiros. Arquivo:
[e11-tendencia-trades.csv](e11-tendencia-trades.csv).

| | A (d90) | B (d12 amp) | C (1h d48 amp) |
|---|---:|---:|---:|
| trades | 168 | 248 | 333 |
| líquido médio por trade | **−1,10%** | **+0,30%** | **+0,27%** |
| mediana | −2,95% | −2,09% | −2,53% |
| acerto | 25% | 33% | 30% |
| quantis 10/50/90/99 | −7,4 / −2,9 / +5,0 / +32,6 | −7,4 / −2,1 / +9,8 / +45,2 | −6,7 / −2,5 / +9,2 / +46,7 |
| trades ≥ +18% | 5 | 15 | 17 |
| fatia do ganho que vem dos 10% melhores trades | 82% | 79% | 78% |
| duração média | 49 h | 49 h | 48 h |

- **Como os ganhos se distribuem.** O perfil é o típico de seguir tendência: 70% dos trades perdem 2–7% e poucos
  ganham +18% a +47%. O formato é o oposto do profit_gain, que ganha +1,4% em 78% dos trades e perde −5,5% no
  resto. Mesmo assim, a média fica em cerca de +0,3% por trade.
- **Por que ainda não basta.** Para +18% em ~4 trades seriam precisos cerca de +4% por trade. Com 1 slot, a janela
  só toca 13 se um dos ~4 trades dela for um dos raros que passam de +18%.

**Regimes** (V1+V2, terços pelo resultado da cesta na mesma janela). Arquivo:
[e11-tendencia-regimes.csv](e11-tendencia-regimes.csv).

| Regime da janela | Cesta termina em | A toca 13 / esp. | B toca 13 / esp. | C toca 13 / esp. | C tempo em USDT |
|---|---:|---|---|---|---:|
| queda (terço inferior) | 8,92 | 12,0% / 10,60 | 7,2% / 10,70 | 8,4% / 10,42 | 87% |
| lateral | 10,66 | 18,6% / 10,74 | 14,0% / 10,90 | 17,0% / 10,77 | 69% |
| alta (terço superior) | 13,56 | 52,0% / 11,59 | 45,1% / 11,59 | **60,4% / 12,01** | 50% |

- **Em queda, a estratégia defende:** termina em 10,4–10,7, contra 8,9 da cesta.
- **Em alta, ela captura parte do movimento,** mas nem lá chega aos critérios: esperado de 12,0, contra a cesta terminando em 13,56 sem trava.
- **No lateral ela perde.** Os rompimentos falsos custam −2 a −3% cada.

**Por que o critério é inalcançável sem previsão real.** Com trava em 13, o esperado vale p × 13 + (1 − p) × F, onde
p é a fração de janelas que tocam 13 e F é a média das janelas que não tocam.

- Sem vantagem, o esperado fica em ~11, ou seja, p = (11 − F)/(13 − F).
- Para p = 50% sem vantagem, as falhas teriam de terminar em média em 9,0. Isso contradiz P(< 9) ≤ 5%.
- Para passar (p ≥ 50%, esperado ≥ 11,5 e poucas falhas abaixo de 9), seria preciso cerca de +0,5 USDT de vantagem
  real por janela (+4,5%).
- As candidatas têm F de 10,2–10,5 e p observado de 22–29%: dentro de 1–3 p.p. do que daria uma estratégia sem
  vantagem (20–28%).
- **Conclusão:** a família seguir tendência / rompimento, nestas 31 moedas e neste período, não tem previsão. A
  trava de perda e o regime só reorganizam o risco.

## 7. Melhor candidata (C): regras exatas para o bot

Ela não passa no critério. Fica documentada para referência e para a auditoria (T-143). **Não recomendo implementar
no bot:** o ganho medido é de +0,07 USDT por janela (11,07 contra 11,00 de ficar em USDT), com EP de ±0,16, ou seja,
indistinguível de zero.

```
parâmetros: vela 1h; universo U (moedas do bot); 1 slot; meta M ∈ {13,14,15}; trava de perda 9,5
a cada fechamento de vela 1h (decisão), executando na abertura da hora seguinte:
  ATR[c]      = ATR de Wilder (56 velas 1h) da moeda c
  canal[c]    = máxima das 48 velas 1h ANTERIORES (exclui a atual)
  amplitude   = fração das moedas de U com close 1h > EMA(480 h) do próprio close
  regime_ok   = amplitude ≥ 0,5
  se equity_liquida (no close) < 9,5: vende tudo a mercado, para até o fim do ciclo
  se sem posição e regime_ok:
      disparadas = {c : close[c] > canal[c]}
      se disparadas: c* = argmax retorno de 168 h (close/close[−168] − 1) entre as disparadas
          compra 99% do USDT a mercado (abertura seguinte); preço p0
          stop = p0 − 4 × ATR[c*]
          maxima = abertura
  com posição (checado a cada hora, ordem pior caso):
      se preço ≤ stop → vende (stop-market; gap → vende na abertura)
      se equity_liquida ≥ M (ordem limit de venda no preço que dá M) → vende e para o ciclo
      no fechamento: maxima = max(maxima, máxima da hora); stop = max(stop, maxima − 6 × ATR[c*])
  (não há saída por regime nem por tempo; só stop/chandelier, meta, trava de perda e fim do ciclo)
```

**O que mudaria no núcleo**, só se um dia valer a pena:

1. **Nova estratégia** em `binance_trade_bot/strategies/` (por exemplo `trend_breakout_strategy.py`), em vez de
   parâmetros da profit_gain. Não há Porteiro, IA nem trailing percentual; a lógica é rompimento + chandelier.
2. **Dados:** velas 1h fechadas de todas as moedas, com 21 dias de histórico (EMA de 480 h) e mais 7 dias para o
   score. A amplitude pode reaproveitar o cálculo de `fall_veto.py`, que já usa EMA horária sobre
   `fall_veto_breadth_coins`, com EMA de 480 h e limiar "≥ 50% acima" em vez de "≥ 70% abaixo".
3. **Stop:** um stop que só sobe, recalculado a cada hora. Pode ser uma ordem STOP_LOSS_LIMIT na corretora
   reposicionada a cada hora, ou um stop vigiado pelo stream. Com 11 USDT, uma ordem OCO stop + limit da meta
   cobriria as duas saídas.
4. **Trava de meta e de perda por ciclo de 25 dias:** um estado persistido (início do ciclo, meta e "parado"), que o
   bot hoje não tem.
5. **Poeira:** o ensaio do E10 mostrou até 5% de poeira em 11 USDT. Vender 100% da posição exige arredondar a
   quantidade ao LOT_SIZE, e o resíduo come o ganho marginal. Isso reforça não implementar uma estratégia de
   +0,07 USDT por janela.

## 8. Arquivos e reprodução

| Arquivo | O que é |
|---|---|
| `simulation/pesquisa/__init__.py` | pacote |
| `simulation/pesquisa/tendencia.py` | simulador, métricas, calibração, congelamento, validação e diagnóstico |
| `simulation/pesquisa/tendencia_variantes.py` | as 122 variantes, por rodada |
| `tests/test_pesquisa_tendencia.py` | 10 testes: sem lookahead, sanidade e mecânica do stop |
| `simulation/reports/e11-tendencia-calibracao.csv` | todas as variantes da calibração |
| `simulation/reports/e11-tendencia-congeladas.json` | as 3 candidatas, com horário |
| `simulation/reports/e11-tendencia-validacao.csv` | os 7 recortes × 3 candidatas |
| `simulation/reports/e11-tendencia-trades.csv` | trades contínuos das candidatas |
| `simulation/reports/e11-tendencia-regimes.csv` | resultado por regime |

Para reproduzir:

```bash
export TMP=/d/binance_trade_work/tmp TEMP=/d/binance_trade_work/tmp PYTHONUTF8=1
.venv/Scripts/python -m simulation.pesquisa.tendencia sanidade
for rodada in 1 2 3 4 5; do .venv/Scripts/python -m simulation.pesquisa.tendencia calibrar --rodada $rodada; done
# congelar já feito (02:42); refazer exige --force
.venv/Scripts/python -m simulation.pesquisa.tendencia validar
.venv/Scripts/python -m simulation.pesquisa.tendencia diagnostico
/d/binance_trade_work/venv313/Scripts/python -m pytest tests/test_pesquisa_tendencia.py -q
```

O tempo total é de ~10 min com 2 processos. O cache fica em `D:\binance_trade_work\tmp\e11_tendencia\`.
