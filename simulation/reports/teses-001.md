# teses-001: teses NOVAS de compra/venda para ≥ 4% em 10 dias (E7, T-100+)

> Relatório vivo do Estrategista (`ag-sim`), madrugada de 15/11/2026 (03:21–06:20). Rodadas 13–66, 5.779 linhas de resultado (config × universo) nos CSVs. Atualizado a cada rodada.

## Resumo para o Micael (leia isto primeiro)
- **Salvas: 4 (tese-01 a tese-04), todas "APROVADAS FORA DA AMOSTRA (2 universos novos), REPROVADAS NO UNIVERSO ORIGINAL".** Nas 11 moedas originais nenhuma chega a 70% na validação (65–68%). Em dois universos de 10 moedas nunca vistas (sim2 e sim3), rodadas sem ajuste (as do sim3 congeladas antes de ver os dados), todas passam: 75–80% na validação. Régua combinada definida pelo orquestrador.
- **A ideia que mudou o jogo foi a Tese E, "ciclo com meta":** compra tudo (11 USDT) na moeda mais volátil e deixa uma ordem LIMIT de venda no preço em que o patrimônio do ciclo chega a +4,1%; bateu, vende e fica parado até o fim dos 10 dias. Sai de ~35% (teto das teses clássicas e dos parafusos da profit_gain) para **~75% na calibração**. Na validação (maio–nov/2026, mercado em queda) dá **62–68%**.
- **Tese H (recalibração contínua):** a cada ciclo escolhe, entre 36 variantes da Tese E, a que mais acertou nos últimos 180 dias já encerrados. No original: 74% calib / 69,8% valid (passo 3 d) e 67,9% (passo 1 d). Nos universos novos: 75,4% (sim2) e 76,5% (sim3).
- **Resultado nos 3 universos (validação, passo 1 d): orig 65–68% · sim2 75–80% · sim3 75–79%.** Estudo com listas sorteadas das 31 moedas: a calibração dá ~75% em qualquer lista; a validação dá mediana ~74% e passa de 70% em ~4 de cada 5 listas de 10 moedas. O universo original ficou perto dos 10% piores (moedas grandes que oscilaram pouco em 2026).
- **Média > 0 junto com taxa ≥ 70%: não encontrei** (R35–65, 3 universos, incluindo uma busca aleatória de 300 configs: filtros anti-pump/tendência, troca no dia 7–9, rede de resgate, 2 posições pouco correlacionadas, escolha mista, par BTC↔alt, defesa pela cesta, escada só em baixa, H ampliada). A melhor média de calibração com taxa alta é −0,25%/janela. A melhor melhoria no original foi a defesa pela cesta (desconto na compra quando o índice do universo está em baixa): 65,2% → 67,9–69,0%, ainda < 70%.
- **Robustez das salvas nos universos novos:** ≥ 71% na validação mesmo vendendo a meta só no close, exigindo travessia de 0,3% ou com slippage 0,1%; o quadro não muda com janelas começando às 12:00 UTC nem com a data de corte calibração/validação (out/2025 a jul/2026). Conferida à mão e por reimplementação independente. Pior trimestre: queda contínua (no original, out–nov/2026: 39%).
- **⚠️ O NÚMERO QUE IMPORTA:** rodando ciclos de 10 d seguidos de jul/2024 a nov/2026 (84 ciclos), as 4 salvas transformam 11 USDT em **~2,6 a 6,3 USDT** (mediana), em todos os universos, mesmo acertando +4% em 71–76% dos ciclos. A régua de taxa pode ser cumprida perdendo dinheiro. Com a ordem mínima de 5 USDT, em 6–8 de cada 10 datas de início o saldo cai abaixo de 5,10 USDT e o bot trava em ~8–12 meses. Mesmo com meta de 2–3% (que passaria de 70% no original) o dinheiro não cresce.
- **ATENÇÃO, risco:** a Tese E/H não ganha dinheiro em média. Ganha +4,1% em ~3 de cada 4 ciclos e perde ~−14% no quarto (pior ciclo −35%). Média por ciclo: ≈ −0,3% na calibração e de 0 a −2% na validação, igual ou pior que segurar a cesta. A meta só muda o formato do resultado (muitos ganhos pequenos e poucas perdas grandes).
- **No universo original a calibração quase não prevê a validação** (correlação 0,12 em 300 configs; nos universos novos 0,6+). As poucas configs que passariam de 70% no original (vol de 30 d) são abaixo da média na calibração.
- **A validação tem só 20 períodos independentes de 10 dias:** intervalo de 90% de ±8 p.p. Na prática, 66% e 70% são estatisticamente a mesma coisa.
- **Teses clássicas (rotação de momentum, reversão à média, rompimento, regime, grade):** todas param em 25–37%, abaixo ou perto de segurar a cesta (31,6%). Sem a meta de ciclo, nada passa de ~37%.
- **Melhor resultado por tese** (escolhida pela calibração; passo 3 d; calib / valid; média por janela calib / valid):

| Tese | Melhor (escolhida pela calibração) | Calib. | Valid. | Média calib / valid |
|---|---|---|---|---|
| sanidade: segurar a cesta | — | 31,6% | 20,6% | −0,3% / −0,3% |
| A rotação de momentum (R13) | segura a mais forte de 14 d, troca a cada 72 h | 33,0% | 19,0% | — |
| B reversão à média (R14) | z ≤ −3 da média de 72 h, alvo 5%, 120 h | 34,9% | 33,3% | — |
| C rompimento (R15) | máxima de 72 h, trailing 2% após +3%, stop 5% | 29,8% | 27,0% | — |
| D regime (R22 + testes) | meta por cima da melhor B / entrada por regime | 67,4% | 50,8% | −0,7% / −1,2% |
| **E ciclo com meta (R16–R21)** | all-in na mais volátil de 14 d, meta +4,1% LIMIT | **75,3%** | **61,9%** | −0,3% / −2,0% |
| E (melhor variante fixa, R24) | vol 24 h, compra limitada 1% por 24 h, 15 min | 75,3% | 66,7% | 0,0% / +0,1% |
| F impulso | compra quem subiu ≥ 4,7% em 24 h + meta | 66,5% | 63,5% | −1,1% / −1,2% |
| G grade 2×5,5 USDT | degrau 2% + meta | 56,7% | 55,6% | −2,2% / −1,7% |
| **H recalibração contínua (R24)** | 36 variantes da E, retro 180 d | **74,0%** | **69,8%** | −0,2% / +0,04% |

- **Salvas (simulation/estrategias/):** tese-01 H (sim2 75,4%, sim3 76,5%, orig 67,9%) · tese-02 E vol 168 h limitada 2% (80,2 / 76,5 / 66,8%) · tese-03 E vol 336 h 15 min (75,9 / 75,4 / 66,3%) · tese-04 E vol 336 h 1 h (75,4 / 78,6 / 65,2%). Todas com ATENÇÃO de média negativa e risco por universo.
- **Próximo passo sugerido:** (1) decidir se a régua aceita uma estratégia que acerta ~2/3 dos ciclos com média ≈ 0, ou se o objetivo real é retorno médio positivo (aí a meta de ciclo não serve); (2) se for seguir com a E/H, rodar em papel (paper trading) por alguns ciclos para medir o preenchimento real da ordem LIMIT no pavio, que vale ~10 p.p. (no close cai para 52–61%).

## Régua (Micael, não mudou)
- **Janela** = 10 dias, cada uma roda **do zero com 11 USDT**. Aprovada = patrimônio final ≥ 11 × 1,04, com posição aberta no fim marcada a mercado (close da última vela da janela, já com taxa e slippage de saída). Janela sem trade = reprovada.
- **Estratégia boa** = ≥ 70% das janelas de **validação** aprovadas.
- **Janelas**: deslizantes de 10 d, **passo de 3 d** (salvo quando dito). Cortes do `calibrador.py`: início em 15/07/2024; **calibração** = janelas que terminam até 30/04/2026 (215 janelas; é onde escolho); **validação** = janelas que começam depois de 30/04/2026 (63 janelas; só reportada).

## Motor (`simulation/teses.py`, T-100)
- Run novo por janela (não é fatia de um run global como no calibrador): 11 USDT, até 2 posições (~5,5 USDT cada).
- Ordem mínima de 5 USDT na compra **e na venda** (posição que vale < 5 USDT não consegue ser vendida e fica presa); saldo livre < 5,10 USDT não abre posição.
- Taxa 0,1% + slippage 0,05% por lado.
- Sinal só com velas fechadas; ordem no open da vela seguinte. A primeira decisão usa a vela que fecha no início da janela.
- Dentro da vela: stop antes do alvo (se a vela bateria os dois, vale o stop); trailing usa o pico até a vela anterior; alvo sai exatamente no preço do alvo (mesmo que a vela abra acima).
- Indicadores diários (EMA do BTC etc.) só valem depois que o dia fecha.
- Drawdown medido nos fechamentos das velas (patrimônio líquido de saída).

**Sanidade (`python -m simulation.teses sanidade`)**: segurar a cesta inteira 10 d (teórico, ignora ordem mínima) aprova **31,6%** das janelas de calibração (base do orquestrador: 32%); segurar uma moeda dá 27–35% (TRUMP 17% porque 29% das janelas não têm dado). Validação: cesta 20,6%, moedas 16–37%. O motor bate com a base.

## Rodadas

### Rodada 13 (T-101) — Tese A: rotação de momentum (`calibracao-rodada13.csv`, 768 configs)
**Por quê:** a base mostra que escolher a moeda certa (oráculo) leva a 65%; se o momentum recente previr a moeda forte dos próximos dias, a rotação chega perto disso.

**Grade:** retorno de 24/72/168/336 h (puro ou ÷ volatilidade) · rebalanceio a cada 4/24/72 h · 1 ou 2 posições · histerese (só troca se cair do 2º/4º lugar) · só moedas com retorno > 0 ou não · regime: nenhum, caixa se BTC < EMA20/50/200 diária.

| Melhor por calibração | Calib. | Valid. | Trades/janela | Mediana c/ trade | DD > 15% |
|---|---|---|---|---|---|
| segura a 1 mais forte de 336 h (ret/vol), troca a cada 72 h se cair do 4º lugar | 33,0% | 19,0% | 1,3 | −1,5% | 37% |
| idem, troca a cada 24 h | 33,0% | 20,6% | 1,5 | −2,0% | 37% |
| segura as 2 mais fortes de 168 h, troca a cada 72 h | 32,1% | 19,0% | 3,4 | −1,1% | 36% |

**O que aprendi**
- **Refutada.** O teto (33%) é o mesmo de segurar a cesta (31,6%); a validação (15–21%) fica abaixo da cesta. Momentum de 1 a 14 dias não prevê a moeda forte dos 10 dias seguintes nestas 11 moedas.
- **O caixa custa caro:** com regime BTC (caixa abaixo da EMA), a média da grade cai de 27% para 19–23%. Janela em caixa = 0% = reprovada; o filtro só tira janelas.
- Trocar mais (4 h) não ajuda: paga taxa e entra tarde.

### Rodada 14 (T-102) — Tese B: reversão à média com até 2 posições (`calibracao-rodada14.csv`, 280 configs)
**Por quê:** o diagnóstico da profit_gain mostrou que quedas fundas acertam mais; com 2 posições e alvo curto daria para fazer muitos trades pequenos com acerto alto.

**Grade:** gatilho z-score (média de 24/72/168 h, z ≤ −2/−2,5/−3), RSI(2/4) ≤ 5/12, queda ≥ 5/9/14% da máxima de 24/72 h · saída alvo 1,5–8%, stop 8–10% ou sem stop, tempo 24–168 h, ou volta à média · 1 ou 2 posições.

| Melhor por calibração | Calib. | Valid. | Trades/janela | Mediana c/ trade | DD > 15% |
|---|---|---|---|---|---|
| z ≤ −3 da média de 72 h, 1 posição, alvo +5%, sem stop, sai em 120 h | 34,9% | 33,3% | 1,5 | +1,0% | 14% |
| z ≤ −2,5 de 72 h, alvo +5%, stop 10%, 168 h | 34,0% | 23,8% | 2,3 | −1,2% | 20% |

**O que aprendi**
- **Refutada para a régua.** Mesmo platô de ~35% da profit_gain.
- Alvo curto (1,5–3%) com muitos trades perde: o custo de 0,3% ida e volta come o alvo e as facas (−8% e pior) apagam vários acertos.
- 2 posições de 5,5 USDT não ajudam: cada acerto vale metade e a ordem mínima trava a posição que cai abaixo de 5 USDT.

### Rodada 15 (T-103) — Tese C: rompimento / tendência (`calibracao-rodada15.csv`, 192 configs)
**Grade:** rompe a máxima de 24/72/168/336 h · saída trailing 4–8%, trailing após +3/+5%, alvo 5/8% com stop, ou perde a mínima de ¼–½ do canal · filtro EMA 200 h ou BTC > EMA50 diária · 1–2 posições.

| Melhor por calibração | Calib. | Valid. | Trades/janela | DD > 15% |
|---|---|---|---|---|
| rompe máxima de 72 h, trailing 2% após +3%, stop 5%, 1 posição | 29,8% | 27,0% | 3,9 | 4,7% |

**O que aprendi**
- **Refutada.** Abaixo de segurar a cesta. O rompimento compra tarde e o trailing devolve o ganho; em 10 dias não há tendência suficiente.
- Única coisa boa: risco baixo (DD > 15% em só 5% das janelas).

### Rodada 16 (T-106) — Tese E: ciclo com meta (`calibracao-rodada16.csv`, 432 configs)
**Por quê (diagnóstico das rodadas 13–15):** nenhuma lógica de entrada/saída tem vantagem que leve o retorno FINAL de 10 d acima de +4% em mais de ~35% das janelas; o retorno final de qualquer carteira long fica centrado perto de zero. Mas a régua só olha o patrimônio no fim. Se o bot **vender tudo e parar** quando o patrimônio do ciclo tocar +4,x%, a pergunta muda de "termina acima de +4%?" para "**toca** +4,x% em algum momento dos 10 dias?". Medi antes: comprar uma moeda volátil no início e segurar toca +4,5% em 60–67% das janelas de calibração.
- É uma regra implementável (o bot já tem meta diária; aqui é uma meta de ciclo de 10 d): começa o ciclo com 11 USDT, compra, e ao bater a meta vende e fica em caixa até o fim do ciclo.

**Grade:** escolha da moeda (mais volátil de 72/336 h, mais forte, a que mais caiu) · entrada já ou depois de queda de 4/8% · 1 posição, 2 posições ou escada (2ª compra se cair 6/12%) · meta +4,2/+4,5/+6% · sem stop ou stop 15%.

| Melhor por calibração | Calib. | Valid. | Mediana c/ trade | Pior janela | DD > 15% |
|---|---|---|---|---|---|
| all-in na mais volátil de 336 h, sem stop, meta +4,2% | **74,9%** | **61,9%** | +4,2% | −35% | 21% |
| mais volátil de 72 h após queda de 4%, meta +4,2% | 74,0% | 57,1% | +4,2% | −38% | 21% |

**O que aprendi**
- **Salto de ~35% para ~75% na calibração.** A validação (bear de 2026) fica em 57–62%.
- Melhor: 1 posição all-in na moeda mais volátil (≈ "bold play": quem quer maximizar a chance de tocar uma meta aposta tudo no ativo mais volátil). 2 posições diluem a volatilidade e caem para ~53%; meta de 6% cai para ~50%.
- **As janelas reprovadas são facas:** a moeda cai logo depois da compra e não volta; mediana das reprovadas −14% (calib) e −10% (valid).

### Rodada 17 — Tese E × entrada na esticada × escada × stop com nova chance (`calibracao-rodada17.csv`, 280 configs)
- Melhor calibração: mais volátil de 336 h, meta +4,1%: **75,3% / 61,9%**. Gatilho de z-score, filtro de tendência (EMA 200 h / EMA20 d) e stop 6–10% com nova chance **não sobem** a calibração.
- Escada de 4% (5,5 USDT no início, +5,5 se cair 4%) tem a melhor validação (66–68%) mas cai na calibração (68–69%): não é selecionável pela régua de escolha.

### Rodada 18 — refutação da execução da meta + risco (pedido do orquestrador; `calibracao-rodada18.csv`)
**Execução da meta**
- `limite`: ordem limitada no preço exato em que o patrimônio líquido (com taxa e slippage) bate a meta; **nunca na vela da compra** (só a partir da vela seguinte).
- `close`: só vende no close da vela em que o patrimônio marcado no close ≥ meta. `abertura`: vê no close e vende no open seguinte (deu idêntico ao `close`, porque nas velas de 1 h da Binance o open da vela seguinte = close da anterior).

| Config (1 posição, sem stop, meta +4,1%) | limite 1 h | close 1 h | close 15 min |
|---|---|---|---|
| mais volátil de 336 h | 75,3 / 61,9 | 67,0 / 54,0 | 71,2 / 58,7 |
| mais volátil de 24 h | 73,5 / 65,1 | 63,3 / 58,7 | 70,7 / 58,7 |
| escada 4%, mais volátil de 24 h | 67,9 / 68,3 | 62,8 / 57,1 | 67,9 / 65,1 |

(calibração / validação, % de janelas aprovadas)
- A versão conservadora (close) perde 8–10 p.p. em 1 h e ~4 p.p. em 15 min: parte das metas é tocada só no pavio. A ordem limitada é o que o bot faria de verdade (ordem LIMIT de venda parada no livro), mas **o número honesto fica entre as duas**.

**Risco (o que a taxa de acerto esconde)**

| | Calib. aprovadas | Média por janela (calib / valid) | Perda > 10% (calib / valid) | Pior janela (calib / valid) | Reprovadas, média (calib) |
|---|---|---|---|---|---|
| segurar a cesta (sanidade) | 31,6% | −0,3% / −0,3% | 20% / 10% | −31% / −22% | −6% |
| E: mais volátil de 336 h, meta 4,1% (limite) | 75,3% | **−0,3% / −2,0%** | 16% / 19% | −35% / −34% | **−14%** |
| E: mais volátil de 24 h, meta 4,1% | 73,5% | −0,3% / −1,1% | 15% / 21% | −35% / −34% | −13% |
| E: escada 4% | 67,9% | −0,8% / −0,3% | 16% / 14% | −34% / −33% | −11% |

- **ATENÇÃO: média negativa.** A Tese E ganha +4,1% em ~3 de cada 4 janelas e perde ~−14% na quarta. O retorno médio por janela fica igual ao de segurar a cesta (≈ −0,3% na calibração) e **pior na validação (−1 a −2%)**. A meta não cria dinheiro: só troca a forma da distribuição (muitos ganhos pequenos, poucas perdas grandes). É o que a matemática prevê (parar ao tocar uma meta não muda a esperança de um ativo sem tendência).

**Conferência à mão (CSV bruto, sem o motor)** — E, mais volátil de 336 h, meta 4,1%, limite:
- Janela aprovada 03/05/2026: escolheu TRUMP (vol 336 h 0,98% contra 0,59% do DOGE). Compra 11 USDT no open 2,3570 → executado 2,35818 (slippage) → 4,65995 TRUMP (taxa). Preço da meta = 11 × 1,041 ÷ (4,65995 × 0,9995 × 0,999) = 2,46101. 1º high ≥ meta: vela de 05/05 08:00 (high 2,465). Final 11,4510 USDT (+4,10%). Bate com o motor.
- Janela reprovada 09/05/2026: TRUMP no open 2,479; meta 2,5884; a máxima da janela (fora a vela da compra) foi 2,584 (**faltaram 0,02%**); close final 2,076 → 9,1842 USDT (−16,5%) marcado a mercado com taxa e slippage. Bate com o motor.

### Diagnóstico 5: o que a compra tinha nas janelas perdedoras (Tese E, passo 1 d, 644 janelas de calibração)
- **Nada separa de forma monotônica.** BTC 24 h/72 h/7 d/30 d, BTC vs EMA50 diária, retorno da moeda, z-score, distância da máxima: todas as faixas ficam entre 62% e 82% aprovadas, sem tendência clara.
- Os extremos aprovam mais (moeda > 10% acima da EMA20 diária: 82%; volatilidade de 24 h no quartil mais alto: 80%); o meio ("sangria lenta", moeda levemente abaixo da EMA) aprova menos (63–64%). É a assinatura de que **o que importa é a volatilidade, não a direção**.
- Por moeda: TRUMP é a mais escolhida (149 de 644) e a pior (64%, média −3,4%); XRP/DOGE quando escolhidas aprovam 89–98%.

### Rodada 19 (T-107) — Tese E buscando média > 0 (`calibracao-rodada19.csv`, 78 configs)
**Hipóteses (do orquestrador e do diagnóstico 5):** escolher volatilidade moderada (2ª/3ª mais volátil), só entre as 6 mais líquidas (tira a TRUMP quando ela seca), gatilho de capitulação da profit_gain (queda de 24 h ≥ 2–3×ATR e 1,5–2,5% abaixo da EMA21), troca condicional (se após 5 dias está ≤ −5%, troca de moeda), rotação por volatilidade a cada 24 h, 2 posições, escada.

| Melhor por calibração | Calib. | Valid. | Média calib / valid | Pior |
|---|---|---|---|---|
| mais volátil de 336 h, rotação por vol a cada 24 h | 75,8% | 61,9% | −0,3% / −2,2% | −35% |
| mais volátil de 24 h + troca se ≤ −5% após 120 h | 75,3% | 65,1% | −0,3% / −1,4% | −39% |
| 2ª mais volátil de 336 h | 74,0% | 57,1% | −0,3% / −1,3% | −38% |
| só entre as 6 mais líquidas | 73,0% | 52,4% | −0,0% / −0,9% | −38% |
| capitulação (melhor) | 67,4% | — | +0,1% | — |

**O que aprendi**
- Nenhuma defesa sobe a validação acima de ~65% com escolha pela calibração; nenhuma leva a média para > 0 sem derrubar a taxa.
- A capitulação e "a que mais caiu" têm a melhor média (+0,1 a +0,3% na calibração), mas aprovam menos (67–71%).

### Rodada 20 — Tese E × velas de 15 min × escada (nível e tamanho) × confirmação por rompimento × meta 4,05% (`calibracao-rodada20.csv`, 78 configs)
- Teto da calibração continua **75,3%** (validação 61,9%). Meta de 4,05% em vez de 4,1%: nada muda.
- Escada (1ª compra 50–54%, 2ª se cair 2–6%) e velas de 15 min: a **validação sobe até 69,8%**, mas a calibração dessas mesmas configs cai para 64–70%. Não são escolhíveis pela calibração (a escolha honesta pega a de 75%/62%).
- Esperar rompimento da máxima de 12–72 h antes de comprar: pior (entra mais alto).

### Estudos (sem rodada): onde estaria a vantagem
**Teto da escolha de moeda (oráculo-toque):** em **95%** das janelas de calibração (94% na validação) ALGUMA moeda toca +4,1% depois da compra no início. A moeda média toca em 67% (calib) / 54% (valid). A "mais volátil" pega 75% / 62%. Ou seja, o espaço está na escolha da moeda.

**Que feature escolhe a moeda que vai tocar?** (passo 1 d, 644 janelas de calibração, 190 de validação; a moeda com o maior valor da feature no início da janela)

| Feature | Calib. | Valid. |
|---|---|---|
| maior volatilidade de alta (semi-desvio) 168 h | 74,4% | 63,6% |
| maior amplitude média (máx/mín) 168 h | 73,3% | 65,2% |
| maior volatilidade 168/336 h | 72,5–72,9% | 65–66% |
| maior ATR 14 h | 71,3% | 64,2% |
| maior retorno 24 h / RSI / z-score | 66,7–67,0% | 55–56% |
| moeda média | 66,4% | 54,3% |

- **Toda medida de volatilidade dá a mesma coisa (70–74% / 59–67%); direção (momentum, RSI, sobrevenda) é pior que volatilidade.** Não achei feature que escolha melhor que "a mais volátil".

**Alfa por decil (retorno futuro 24/72 h a partir do open seguinte):** o decil de cima de retorno 24 h, RSI14, z-score 72 h e volatilidade 24 h tem média positiva nos dois períodos (ex.: retorno 24 h no decil de cima → +0,47% / +1,56% em 72 h). Mas é média puxada por poucos pumps gigantes: a Tese F (compra quem subiu ≥ 4,7% em 24 h) deu média **negativa** (−0,6 a −1,1%/janela) e 31% de aprovação sem meta, 66,5% / 63,5% com meta.

### Rodada 21 — Tese E × volatilidade de curtíssimo prazo × rotação para a moeda que está se mexendo (`calibracao-rodada21.csv`, 70 configs)
- Melhor calibração: **76,7%** (vol de 6 h, sem rotação: valid 60,3%, média +0,45% calib / −1,05% valid; e vol 336 h com rotação a cada 24 h se cair do 3º lugar: valid 61,9%).
- Rotação a cada 6–24 h para a moeda mais volátil: +1 p.p. na calibração, nada na validação.

### Tese D (T-104) — o regime decide a entrada
- Em alta (BTC > EMA20/50/200 diária) compra já a mais volátil; em baixa só compra numa esticada (z-score ≤ −2/−2,5), na capitulação (queda 24 h ≥ 3×ATR) ou depois de o BTC cair ≥ 3% em 24 h.
- Resultado: 66–74% calib / 54–62% valid. **Refutada**: esperar em baixa tira mais janelas boas do que salva.
- Escada só em baixa (all-in sem escada em alta): 68–72% / 62–68%. Também não passa a escolha.

### Rodada 22 (T-104) — meta de ciclo por cima das 8 melhores de A, B e C (`calibracao-rodada22.csv`, 51 configs)
- Melhor: **67,4% / 50,8%** (B: queda ≥ 5% da máxima de 72 h + meta). Todas abaixo da Tese E pura: as saídas das teses (stop, tempo, trailing) tiram a posição antes de tocar a meta, e esperar o sinal deixa tempo parado.

### Testes de robustez da execução da meta (Tese E, mais volátil de 336 h)
- **Exigir que o high passe do preço da meta** (fill só com travessia de 0,05/0,1/0,3%): 74,9 / 74,9 / 74,9% calib e 61,9 / 61,9 / 60,3% valid. Robusto: não depende de o high encostar exatamente no preço.
- **"Deixa correr"** (ao tocar +4,6%, liga um piso de +4,1% e trailing de 2–5% do pico, só a partir da vela seguinte): **cai para 45–58% calib**. Muitas metas são tocadas num pavio: no open seguinte o preço já está abaixo do piso. Refutada; confirma que a ordem LIMIT parada no preço da meta é essencial.

### Tese G (T-108) — grade simples com 2 ordens de 5,5 USDT
- Moeda = a mais volátil de 336 h no início do ciclo; degraus de R × (1 + g)^k; cada fatia comprada num degrau vende no degrau de cima e volta a comprar no de baixo; recentra se as duas ficam 24 h em caixa.
- Sem meta: **19–30% calib / 14–21% valid**, média **−3 a −5% por janela** (numa tendência de baixa as duas fatias ficam presas). Com meta de +4,1%: 55–57% / 56–57%. **Refutada.**

### Tese H (T-109) — recalibração contínua (walk-forward) entre variantes da Tese E (`calibracao-rodada23.csv`, `calibracao-rodada24.csv`)
**Em português simples:** em vez de fixar UMA variante da Tese E, o bot tem um cardápio de variantes (ex.: 36 = moeda mais volátil de 24 h ou de 14 dias × 1 posição ou escada de 4%/6% × compra a mercado ou limitada 1%/2% abaixo × velas de 1 h ou 15 min, todas com meta de +4,1%). No começo de cada ciclo de 10 dias ele olha **só os ciclos que já terminaram** nos últimos N dias (ex.: 180), vê qual variante teria aprovado mais ciclos nesse passado recente (desempate pela média de retorno do mesmo passado) e usa essa variante no ciclo novo. Não olha o futuro: um ciclo só entra na conta depois de encerrado. A ideia é trocar sozinho entre o "modo alta" (compra já, all-in) e o "modo baixa" (escada / compra limitada) conforme o mercado muda.

| Meta-estratégia (passo 3 d) | Calib. | Valid. | Média calib / valid |
|---|---|---|---|
| R23: 36 variantes, retro 180 d (desempate pela melhor da calibração inteira — tem um vazamento pequeno, corrigido na R24) | 76,0% | 69,8% (44/63) | +0,2% / 0,0% |
| R24: as mesmas 36, retro 180 d, desempate só pelo passado | 74,0% | 69,8% (44/63) | −0,2% / +0,04% |
| R24: grupo amplo (48 variantes), melhor retro pela calibração (120 d) | 74,5% | 65,1% | −0,1% / −0,8% |
| melhor variante FIXA pela calibração (vol 24 h, compra limitada 1% por 24 h, velas de 15 min) | 75,3% | 66,7% | −0,0% / +0,1% |

- O grupo amplo (mais variantes) fica pior que o de 36: mais opções = escolha mais ruidosa.
- **A Tese H é a melhor até agora (≈ 70% na validação com média ≈ 0)**, mas fica a 1 janela de 70% (44 de 63 = 69,8%).

### Prova das janelas deslocadas (pedido do orquestrador; passo 3 d começando 1 e 2 dias depois — conjuntos não olhados antes)

| | +0 d (original) | +1 d | +2 d |
|---|---|---|---|
| **H, 36 variantes, retro 180 d** | 74,0 / **69,8** (44/63), média valid +0,04% | 73,2 / **67,7** (42/62), −0,14% | 70,8 / **66,1** (41/62), −1,41% |
| H, 36 variantes, retro 150 d | 72,1 / 69,8 | 72,2 / 69,4 | 71,3 / 67,7 |
| E fixa: vol 24 h, limitada 1%, 15 min | 75,3 / 66,7 | 71,2 / 69,4 | 70,2 / 66,1 |
| E fixa: vol 336 h, a mercado, 1 h | 75,3 / 61,9 | 68,8 / 66,1 | 73,5 / 67,7 |

(calibração / validação, % de janelas aprovadas)
- **Nada passa ≥ 70% de forma robusta.** A Tese H fica em 66–70% na validação conforme o dia em que as janelas começam; a média por janela vai de +0,04% a −1,4%. Por isso **não salvei nada** em `simulation/estrategias/` naquele momento (depois, pela régua combinada sim2 + sim3 do orquestrador, salvei 4: ver rodada 34).
- **Viés a declarar (orquestrador tem razão):** vi a validação de várias rodadas antes de montar o cardápio da Tese H (escada e compra limitada entraram porque melhoravam a validação). A validação original já não é "nunca vista" para a H; as janelas deslocadas são a prova mais limpa, e nelas a H dá 66–68%.
- **Universo novo de moedas (data/sim2):** ver seção "Prova do universo novo" mais abaixo.
- (histórico) **Primeira tentativa: NÃO rodado.** O download de klines públicos da Binance foi **bloqueado pela permissão do Claude Code** (o classificador negou a chamada de rede, coerente com a regra inicial "não chame APIs da Binance"). Não contornei. O script está pronto em `D:\binance_trade_work\tmp\baixa_sim2.py` (LTC, DOT, NEAR, ATOM, UNI, FIL, APT, ARB, OP, INJ; 1d/1h/15m; mesmo período) para o Micael ou o orquestrador rodarem com permissão; depois basta apontar o motor para `data/sim2`.
  O orquestrador rodou o mesmo script depois (com a permissão dele); o motor agora aceita `TESES_UNIVERSO=sim2` (lê `data/sim2`, as 10 moedas novas, sem BTC).

### Rodada 25 (T-111) — Tese D2: a MOEDA decide a entrada (`calibracao-rodada25.csv`, 56 configs, **passo 1 d**)
**Por quê:** escada e compra limitada (com desconto) ajudam em baixa e atrapalham em alta. Em vez de olhar o BTC (Tese D, refutada), olho a própria moeda escolhida: só espero o desconto (compra limitada 1–3% abaixo, válida 24/48 h) se ela está abaixo da EMA20/50 diária; senão compro a mercado.
**Escolha pela calibração de passo 1 d** (as 3 defasagens de passo 3 d juntas = medida mais estável da calibração).

| Melhor pela calibração (passo 1 d) | Calib. | Pior defasagem calib. | Valid. (passo 1 d) | Valid. +0/+1/+2 d | Média calib / valid |
|---|---|---|---|---|---|
| vol 168 h, compra limitada 2% por 24 h (sempre) | 74,1% | 73,0% | 66,8% | 61,9 / 72,6 / 66,1 | −0,4% / −0,8% |
| idem, desconto só abaixo da EMA20 diária | 74,0% | 73,0% | 67,4% | 61,9 / 71,0 / 69,4 | −0,5% / −1,0% |

- **Não passa.** O condicional "só em queda" não muda quase nada.

### Rodada 26 (T-112) — busca aleatória ampla no espaço da Tese E (`calibracao-rodada26.csv`, 160 configs, passo 1 d)
- Sorteio em todo o espaço: escolha (vol, vol moderada, sobrevendida, momentum; 6 h a 30 d), estrutura (1 posição, escada, troca condicional, rotação), compra limitada (com ou sem condição), stop 10–20%, liquidez, meta 4,05–4,2%.
- Teto da calibração **74,3%**; a escolhida pela calibração dá **61,0%** na validação. A melhor validação de toda a busca é 73,3% (não selecionável). Correlação calibração × validação entre as 160: 0,4.
- **Platô confirmado:** ~74–76% na calibração e ~61–68% na validação para o que a calibração escolhe.

### Quanto vale a diferença entre 66% e 70% na validação? (bootstrap por blocos)
As 187 janelas de validação de passo 1 d se sobrepõem: só há **20 blocos independentes de 10 dias**. Reamostrando os blocos (4.000 vezes):

| | Validação (passo 1 d) | IC 90% | P(≥ 70%) |
|---|---|---|---|
| Tese H (36 variantes, retro 180 d) | 67,9% | 59,4–76,1% | 35% |
| Tese E vol 24 h, limitada 1%, 15 min | 67,4% | 59,9–75,3% | 29% |
| Tese E vol 336 h, a mercado, 1 h | 65,2% | 56,0–74,2% | 20% |

- Com só 20 períodos independentes, **±8 p.p. é ruído**. A validação não distingue 66% de 70%; o que dá para afirmar é "≈ 2/3 das janelas, com média por janela ≈ 0 ou negativa".

### Sazonalidade por hora (estudo rápido)
- Retorno médio de 1 h por hora UTC: ±0,05% e sem padrão que se repita entre calibração e validação. Descartado (adiar a 1ª compra para "a hora mais barata" não tem base).

### Rodada 28 — Tese H com execução conservadora (`calibracao-rodada28.csv`)
- As mesmas 36 variantes, mas a meta só vende no **close** da vela (sem ordem limitada no pavio): a meta-estratégia cai para **70–71% calib / 52–61% valid** (média −0,3% / −1,3 a −2,2%). A ordem LIMIT parada no preço da meta vale ~10 p.p.; sem ela, nada da família chega perto de 70%.

### Outras tentativas rápidas (passo 1 d; calib / valid)
- Troca incondicional de moeda no dia 3 ou 5 se não bateu a meta: 71,3–71,5 / 60,4–64,2. Pior.
- "Segue o líder do dia" (a cada 24 h troca para a que mais subiu em 24 h): 67,0 / 67,9 (média −1,5% / −1,3%). Valid alta, calib baixa.
- Rotação diária para a que mais caiu em 24 h: 60,6 / 54,5. Rotação diária para a mais volátil de 24 h: 69,3 / 56,7.
- **Meta menor no começo + segunda meta (ideia do orquestrador):** não testei com código porque é dominada por construção: vender parte antes, num preço menor que o da meta, obriga o resto a ser vendido num preço MAIOR para o ciclo fechar +4,1%, e tocar um preço maior é sempre menos provável. A meta única no mínimo (+4,05–4,1%) é a que maximiza a chance de tocar.
- **Sensibilidade ao slippage** (0,05% → 0,10% → 0,20% por lado): E vol 336 h: 75,3/61,9 → 74,9/61,9 → 74,4/60,3; E vol 24 h limitada 15 min: 75,3/66,7 → 75,3/63,5 → 74,9/63,5. Robusta.

- **Não comprar enquanto a moeda está caindo forte agora** (retorno das últimas 1/4/24 h ≥ −1/−2/−5%): 71,8–72,9% calib / 63,1–65,8% valid (passo 1 d, orig). Nada muda.

### Rodada 29 (T-113) — Tese H2: walk-forward entre REGRAS DE ESCOLHA da moeda (`calibracao-rodada29.csv`, 20 variantes)
- 10 regras (mais volátil de 6 h/24 h/72 h/7 d/14 d/30 d, 2ª mais volátil, a que mais caiu em 72 h, a mais forte de 24 h/14 d) × compra a mercado ou limitada 1% por 24 h; a meta-estratégia escolhe a regra pelo passado recente.
- Meta-estratégia: **74,0% / 63,5%** (retro 150 d). Pior que a H de 36 variantes.
- Variante fixa "mais volátil de 6 h + compra limitada 1%": 75,8% / 68,3% com **média positiva (+0,3% / +0,1%)** — mas só na defasagem original; com as janelas começando 1 ou 2 dias depois dá 64,5% e 61,3%, e no passo 1 d fica 72,4% / 64,7% com média −0,2% / −0,5%. **Sorte de calendário, não vantagem.**
- **"Muitos trades pequenos" em velas de 15 min (pedido da Tese B):** z-score/RSI(2)/queda de 4 h, alvo 1–2%, saída em 4–24 h, 1–2 posições: **1–24% calib / 0–11% valid**, com 5 a 58 trades por janela e média de **−1 a −10% por janela**. O custo de 0,3% ida e volta destrói o alvo curto. Com meta de ciclo: 30–39% / 27–32%. Refutada de vez.
- **Escolher a moeda pelo "caráter" (a que mais tocou +4,1% nos ciclos de 10 d já encerrados dos últimos 30–270 d):** 65–72% calib / 50–61% valid (passo 1 d). Pior que simplesmente "a mais volátil". Refutada.

### Conferência à mão da Tese H (`D:\binance_trade_work\tmp\confere_h.py`)
- Janela 02/06/2026: havia 171 ciclos de 10 d já encerrados nos últimos 180 d (o último terminou exatamente em 02/06). A melhor do passado foi a variante 20 (mais volátil de 14 d, compra limitada 1% por 24 h, 1 h): 69,6% aprovadas, média −0,62%. Comprou TRUMP a 2,02556 (limitada, com slippage), não tocou a meta e terminou −14,31% marcada a mercado. O motor dá o mesmo −14,31%.
- Janela 06/09/2026: mesma variante (71,3% no passado). TRUMP a 2,34945 às 07:00 (a ordem limitada encheu 7 h depois do início); terminou −20,10%. Bate com a matriz.
- As duas reprovações são a mesma história de sempre: a mais volátil em 2026 é quase sempre TRUMP, e quando ela sangra o ciclo inteiro perde 14–20%.
- **Memória de ciclo** (se a moeda do ciclo que acabou de terminar não bateu a meta, evita ela no próximo; 1–2 ciclos): 71–73% calib / 61,5–62,6% valid. Não ajuda (a TRUMP volta a ser a mais volátil e a melhor aposta seguinte não é melhor).

## Prova do universo novo e universo ampliado (T-110)
**Rótulos (a partir daqui o painel mostra o universo no `nome` e na `tese`):** `orig` = as 11 moedas de `data/sim` (rodadas 13–26, 28, 29 são todas `orig`, mesmo sem o rótulo); `sim2` = 10 moedas nunca vistas (LTC DOT NEAR ATOM UNI FIL APT ARB OP INJ, `data/sim2`, baixadas pelo orquestrador); `21moedas` = as duas juntas. **O universo de 21 moedas foi pensado depois de ver o sim2: é tese nova, não é prova.**

**Pré-registro** (evento no tracker antes de rodar): H 36 variantes/retro 180 d; E vol 336 h a mercado; E vol 24 h limitada 1% 15 min; E vol 168 h limitada 2%; cesta. Depois o orquestrador pediu também a "vol 6 h + limitada 1%" (R29).

### Rodada 27 — universo novo `sim2` (`calibracao-rodada27.csv`, tese `H·sim2` / `E·sim2`), sem reajuste
- Sanidade: segurar a cesta das 10 moedas novas dá 32,1% calib / 34,9% valid (o período de validação é menos ruim nessas moedas que nas originais: 20,6%).
- As mesmas configs **generalizam**: E vol 336 h a mercado 74,6% / 77,4% / 74,2% nas 3 defasagens da validação; H 79,4% / 67,7% / 79,0%; E vol 168 h limitada 2% 82,5% / 74,2% / 83,9%.
- Execução conservadora no sim2 (meta só no close): 71,4 / 72,6 / 69,4% (1 h) e 71,4 / 74,2 / 71,0% (15 min).

### Rodada 30 — universo de 21 moedas (`calibracao-rodada30.csv`, tese `H·21moedas` / `E·21moedas`)
- Mesmo cardápio de 36 variantes da H, agora escolhendo entre 21 moedas. Exemplo: a "variante01" desta rodada (vol 24 h, 1 posição, a mercado, 15 min) dá 76,1% / 74,3% no passo 1 d, pior janela de calibração −45%. Os números não são comparáveis com o universo original: **outro universo, outra tese.**
- Com 21 moedas a escolha "mais volátil" na validação passa a ser NEAR (19 janelas), ARB (12), UNI (11), INJ (10) e só 8 vezes TRUMP. (Correção logo abaixo: não é a TRUMP que derruba o original.)
- Conferência à mão (CSV bruto de `data/sim2`): janela 18/05/2026 escolheu INJ (vol 336 h 1,327% contra 1,309% da FIL); compra no open 4,558 → 4,56028; meta 4,75914; 1º high ≥ meta às 19:00 (4,769); +4,10%. Janela 09/05/2026 escolheu FIL a 1,286; meta 1,34275; máxima 1,320; close final 0,960 → 8,1869 USDT (−25,6%). Bate com o motor.

### Rodada 31 — as candidatas nos três universos (`calibracao-rodada31.csv`; passo 1 d = as 3 defasagens juntas, sem escolher a melhor)
**Régua de salvamento do orquestrador:** ≥ 70% na validação do `orig` com passo 1 d **E** ≥ 70% na validação do `sim2` sem reajuste.

| Candidata | orig calib / valid (média valid) | sim2 calib / valid (média valid) | 21 moedas calib / valid (média valid) | Passa? |
|---|---|---|---|---|
| E vol 336 h, a mercado, 1 h | 72,6 / 65,2 (−1,31%) | 74,6 / 75,4 (−0,21%) | 74,0 / 73,8 (−0,59%) | não |
| E vol 336 h, a mercado, 15 min | 72,1 / 66,3 (−1,31%) | 76,0 / 75,9 (+0,03%) | 74,3 / 73,3 (−0,49%) | não |
| E vol 24 h, limitada 1%, 15 min | 72,2 / 67,4 (−0,52%) | 75,5 / 71,1 (−0,40%) | 77,5 / 70,6 (−0,69%) | não |
| E vol 168 h, limitada 2%, 1 h | 74,1 / 66,8 (−0,85%) | 74,4 / **80,2** (+1,11%) | 74,9 / 78,1 (+0,71%) | não |
| E vol 6 h, limitada 1%, 1 h | 72,4 / 64,7 (−0,54%) | 73,3 / 70,1 (−0,29%) | 73,3 / 69,5 (−0,43%) | não |
| E vol 336 h, meta só no close (conservadora) | 66,7 / 55,6 (−1,90%) | 68,4 / 71,1 (+0,13%) | 66,8 / 69,5 (−0,21%) | não |
| **H 36 variantes, retro 180 d** | 72,7 / **67,9** (−0,50%) | 73,8 / **75,4** (+0,46%) | 72,2 / 72,2 (−0,43%) | não |

**Leitura honesta**
- **Nenhuma passa a régua de salvamento**: no universo original a validação (passo 1 d) fica em 64,7–67,9%. **Salvas: 0 por esta régua** (depois o orquestrador definiu a régua combinada sim2 ≥ 70% E sim3 ≥ 70%; pela régua combinada foram salvas 4 na rodada 34).
- **No universo novo (sim2), todas as candidatas passam de 70%** (70,1–80,2%), sem reajuste. A tese "ciclo com meta na moeda mais volátil" não é um acidente das 11 moedas: ela se repete em moedas que nunca vi. **Correção (diagnóstico):** não é a TRUMP que derruba o original. Tirando a TRUMP das 11, a validação PIORA (vol 336 h: 61,5%; vol 168 h limitada: 56,1%). O original tem 10 moedas grandes e pouco voláteis em 2026 (BTC, ETH, BNB, XRP, ADA…); a TRUMP era a única bem volátil. O sim2 é feito de alts de beta alto (NEAR, ARB, INJ, UNI) que oscilam mais: a chance de tocar +4,1% depende da volatilidade disponível no universo.
- **Número que explica:** volatilidade de 1 h (14 d) da moeda escolhida — orig: 1,23% na calibração → **1,06% na validação** (média do universo 0,84% → 0,64%); sim2: 1,25% → **1,33%** (média 1,00% → 0,93%). Na validação o universo original simplesmente oscila menos, e tocar +4,1% depende de oscilação.
- A calibração é estável nos três universos (72–76%); a validação varia com o universo (65–80%). Isso é o tamanho da incerteza real (20 períodos independentes).
- Bootstrap por blocos no sim2 (20 blocos de 10 d): H 75,4% (IC 90% 67,6–83,0%, P(≥ 70%) = 89%); E vol 336 h 75,4% (64,9–85,6%, 82%); E vol 24 h limitada 71,1% (63,0–79,2%, 60%). No orig a H tinha P(≥ 70%) = 35%.
- **ATENÇÃO, média:** continua ≈ 0 ou negativa na maioria (−1,3% a +1,1% por janela); a melhor média é a "vol 168 h limitada 2%" no sim2 (+1,1%).
- Se o Micael/orquestrador quiser seguir com 21 moedas (tese nova `E·21moedas`), o próximo passo é prová-la num 3º universo ou em papel; não pode ser provada com os mesmos dados que a sugeriram.

## CONGELAMENTO das candidatas para a prova do 3º universo (sim3) — 15/11/2026 04:39 (horário local), ANTES de ver qualquer dado do sim3
Universo sim3 (baixado pelo orquestrador; nunca visto): SUI AAVE BCH ETC HBAR TRX XLM PEPE WLD TIA. Rodo exatamente estas configs, sem ajuste nenhum, passo 1 d (3 defasagens juntas) e também passo 3 d:
1. **H 36 variantes, nota = taxa, retro 180 d** (cardápio `base_pool` de `simulation/teses_walkforward.py`).
2. **E vol 168 h, compra limitada 2% por 24 h, 1 h** (`{"escolha": "vol", "escolha_h": 168, "entrada_limite_pct": 2.0, "entrada_limite_h": 24, "max_posicoes": 1, "meta_trava_pct": 4.1, "meta_modo": "limite"}`).
3. **E vol 336 h, a mercado, 15 min**.
4. **E vol 336 h, a mercado, 1 h** (a vencedora original da calibração, R16/R17).
5. Sanidade: segurar a cesta.
- **Não incluo** uma regra de "≥ 12 meses de listagem": o diagnóstico de hoje refutou a hipótese da TRUMP (tirando a TRUMP do universo original a validação piora de 65% para 61,5%), então essa regra não tem base.
- Critério (do orquestrador): candidata com ≥ 70% na validação do sim3 **e** ≥ 70% no sim2 pode ser salva como "aprovada fora da amostra (2 universos), reprovada no original 65–68%", com o risco escrito.

### Rodada 32 (T-114) — a mesma busca ampla da R26 no sim2 (`calibracao-rodada32.csv`, tese `E·sim2`), escolha pela calibração dos 2 universos juntos
- Junto a R26 (orig) com a R32 (sim2), config por config (a busca tem semente fixa), e escolho pela **média das duas calibrações** (ou pela pior das duas). A validação dos dois continua fora da escolha.
- Escolhida: mais volátil de 14 d entre as 8 de maior volume, rotação a cada 6 h — calib 74,3% (orig) / 76,0% (sim2); **valid 61,0% (orig) / 79,7% (sim2)**. As 5 primeiras: orig 56–66%, sim2 76–85%.
- Correlação entre a calibração conjunta e a validação: 0,37 no orig, 0,62 no sim2. **O universo original é o difícil: quase tudo passa de 74% no sim2 e quase nada passa de 68% no orig.** Escolher com mais dados de calibração não resolve.

## Se for levar a Tese E para o papel (especificação exata, sem tocar no bot ao vivo)
Ciclo de 10 dias, começando com o saldo do ciclo (11 USDT no teste):
1. **Escolha** (no início do ciclo, com velas de 1 h já fechadas): para cada moeda, desvio-padrão dos retornos log de 1 h nas últimas 336 h (14 dias). Escolhe a maior.
2. **Compra:** ordem a mercado com 100% do saldo (variante "limitada 2%": ordem LIMIT 2% abaixo do último close, válida 24 h; se não encher, compra a mercado).
3. **Meta:** logo depois da compra (a partir da vela seguinte), põe uma ordem LIMIT de venda de toda a posição no preço P = 11 × 1,041 ÷ (quantidade × 0,9995 × 0,999), que é onde o patrimônio do ciclo, já com taxa e slippage, dá +4,1%.
4. **Encheu a meta:** fica em caixa até o fim do ciclo. **Não encheu em 10 dias:** a posição continua aberta (a régua marca a mercado no fim; no bot, o ciclo seguinte decide se segura ou troca).
5. **Sem stop.** Risco: em ~1 de cada 4 ciclos a moeda cai e o ciclo termina em −10% a −35%.
6. O que medir no papel: (a) se a ordem LIMIT enche quando o preço só encosta no pavio (no teste, sem isso a taxa cai ~10 p.p.); (b) o retorno médio por ciclo (no teste ≈ 0, ou negativo no universo original).

### Rodada 33 — execução conservadora (meta só no close) no sim2 (`calibracao-rodada33.csv`, tese `H·sim2`/`E·sim2`)
- H 36 variantes (versão close), retro 180 d: **71,6% calib / 71,7% valid** (passo 1 d), média −0,6% / +0,5%. E vol 336 h close: 68,4% / 71,1%.
- No universo novo a tese segura ≥ 70% na validação até sem contar com a ordem limitada no pavio.

## Rodada 34 (T-115) — prova do 3º universo `sim3` com as candidatas CONGELADAS às 04:39 (`calibracao-rodada34.csv`, tese `·sim3`)
Universo nunca visto: SUI AAVE BCH ETC HBAR TRX XLM PEPE WLD TIA (baixado pelo orquestrador; pronto às 04:52). Rodado sem nenhum ajuste.

| Candidata (congelada) | Calib. (passo 1 d) | **Valid. (passo 1 d)** | Valid. +0/+1/+2 d | Valid. passo 3 d | Média calib / valid | Pior valid | Perda > 10% valid |
|---|---|---|---|---|---|---|---|
| H 36 variantes, retro 180 d | 76,8% | **76,5%** | 77,8 / 75,8 / 75,8 | — | −0,3% / −0,3% | −39% | 16% |
| E vol 168 h, limitada 2%, 1 h | 75,0% | **76,5%** | 81,0 / 72,6 / 75,8 | 81,0% | −0,9% / −0,5% | −42% | 19% |
| E vol 336 h, a mercado, 15 min | 74,1% | **75,4%** | 73,0 / 80,6 / 72,6 | 73,0% | −1,0% / −0,5% | −35% | 17% |
| E vol 336 h, a mercado, 1 h | 73,8% | **78,6%** | 76,2 / 82,3 / 77,4 | 76,2% | −1,2% / −0,0% | −35% | 15% |
| cesta (sanidade) | 30,2% | 26,7% | 25,4 / 27,4 / 27,4 | 25,4% | +0,3% / +0,6% | −17% | 8% |

**Refutação antes de salvar**
- Sanidade: segurar a cesta dá 30% / 27% (base de mercado normal); 0 janelas sem trade.
- **PEPE (preço ~0,00001):** só 2.030 closes distintos em 20.736 velas de 1 h porque o tick da Binance é 0,00000001 (0,04–0,4% do preço). Os "degraus" são o tick real, não perda de precisão do CSV (menor variação não nula 0,037% = 1 tick / preço máximo). Para cobrir o arredondamento do preço da meta ao tick, rodei com travessia de 0,4% (o high precisa passar 0,4% do preço da meta): E vol 336 h 77,5%, E vol 168 h limitada 75,9% na validação.
- Execução conservadora (meta só no close): E vol 336 h 73,3% (1 h) e 73,8% (15 min) na validação.
- Conferência à mão (CSV bruto): janela 03/09/2026 escolheu PEPE (vol 336 h 1,284% contra 1,273% da WLD); compra no open 3,43e-6 → 3,43171e-6; meta 3,58136e-6 (arredondada ao tick: 0,00000359); 1º high ≥ meta às 14:00 (3,76e-6); +4,10%. Bate com o motor.
- Escolhas na validação: WLD 40, TIA 16, PEPE 5, AAVE 1, XLM 1 (passo 3 d).

**Veredito pela régua combinada do orquestrador (sim2 ≥ 70% E sim3 ≥ 70% na validação, passo 1 d): as 4 candidatas passam.** Salvas em `simulation/estrategias/tese-01.json` … `tese-04.json` com o rótulo **"APROVADA FORA DA AMOSTRA (2 universos: sim2 e sim3) — REPROVADA NO UNIVERSO ORIGINAL (validação 65–68%)"**, o aviso de média negativa e as provas.

| Salva | Tese | orig valid | sim2 valid | sim3 valid | Média valid (orig / sim2 / sim3) |
|---|---|---|---|---|---|
| tese-01 | H 36 variantes, retro 180 d | 67,9% | 75,4% | 76,5% | −0,50 / +0,46 / −0,3% |
| tese-02 | E vol 168 h, limitada 2%, 1 h | 66,8% | 80,2% | 76,5% | −0,85 / +1,11 / −0,5% |
| tese-03 | E vol 336 h, a mercado, 15 min | 66,3% | 75,9% | 75,4% | −1,31 / +0,03 / −0,5% |
| tese-04 | E vol 336 h, a mercado, 1 h | 65,2% | 75,4% | 78,6% | −1,31 / −0,21 / −0,0% |

**Comparação com segurar a cesta (passo 1 d; o orquestrador pediu) — a cesta aprova muito menos janelas, mas tem média por janela MAIOR:**

| Universo | Cesta: aprovadas valid / média valid | tese-01 H | tese-02 E vol 168 h lim. | tese-03 E vol 336 h 15 min | tese-04 E vol 336 h 1 h |
|---|---|---|---|---|---|
| orig | 21,4% / −0,40% | 67,9% / −0,50% | 66,8% / −0,85% | 66,3% / −1,31% | 65,2% / −1,31% |
| sim2 | 32,6% / +1,44% | 75,4% / +0,46% | 80,2% / +1,11% | 75,9% / +0,03% | 75,4% / −0,21% |
| sim3 | 26,7% / +0,60% | 76,5% / −0,34% | 76,5% / −0,51% | 75,4% / −0,51% | 78,6% / −0,03% |

- **ATENÇÃO: média negativa — bate +4% em ~3 de 4 janelas, mas as janelas ruins apagam o ganho.** Em todos os universos a média da estratégia fica abaixo da média de segurar a cesta. Os JSON salvos trazem esse aviso, o risco nos 3 universos (média, pior janela, % com perda > 10%) e a cesta para comparação.
- Por que a média é pior que a cesta: a regra escolhe a moeda mais volátil, e as mais voláteis tendem a render menos depois (efeito conhecido de "volatilidade alta, retorno baixo"); a meta não muda a média, só a forma.

## Rodadas 35–40 (T-116) — tentativa de manter ≥ 70% e levar a média por janela a > 0 (escolha pela calibração dos 3 universos)
- **R35/36/37** (`·orig`, `·sim2`, `·sim3`; a mesma grade de 96 configs, passo 1 d): mais volátil de 7/14 d × filtro contra topo de pump (não compra quem subiu > 5% em 24 h ou > 10% em 72 h) / tendência (acima da EMA20 diária) / sangria (−25% em 30 d) / volatilidade moderada (2ª mais volátil) × troca de moeda no dia 7, 8 ou 9 se estiver ≤ −5/−10% × entrada a mercado ou limitada 2%.
  - **Nenhuma config tem média de calibração > 0 nos 3 universos** (a melhor: −0,25%/janela).
  - Escolhida pela calibração conjunta (taxa média ≥ 72% e maior média): "2ª mais volátil de 7 d + limitada 2%" → validação **orig 58,8% / sim2 77,5% / sim3 74,9%**, média −1,2 / +0,4 / −0,4%.
- **R38/39/40** (fronteira taxa × média; regras de escolha diferentes: vol moderada 3ª/5ª, a que mais caiu em 3/7 d, a mais forte de 1/7/30 d, capitulação; meta 4,1% / 6% / sem meta):
  - Também **nenhuma com média de calibração > 0** (melhor −0,26%, que aprova só 29%). A mais forte de 30 d + limitada 2% + meta: 67,6% calib / 70,6% valid (média dos 3 universos), média −0,28% / −0,05%, mas orig só 53,5%.
  - O mercado da calibração tem deriva negativa nesses universos (cesta: −0,18% orig, −1,63% sim2, +0,27% sim3 por janela). Para ter média > 0, a regra teria de bater o mercado em ~0,5 p.p. por janela, e nenhuma regra long-only testada faz isso de forma estável.
- **Conclusão:** com o que testei, **taxa ≥ 70% e média > 0 ao mesmo tempo não aparecem**. A meta de ciclo dá a taxa; a média é a do mercado menos o custo de escolher a mais volátil.

## Estudo: quanto a taxa depende da lista de moedas? (31 moedas = orig + sim2 + sim3; `D:\binance_trade_work\tmp\estudo_universo.py`)
Regra fixa (tese-04: mais volátil de 14 d, a mercado, meta +4,1% LIMIT), passo 1 d. Sorteio de sub-universos aleatórios de k moedas entre as 31 (300 sorteios por tamanho):

| Universo | Calib. | Valid. |
|---|---|---|
| orig (11) | 72,5% | **65,2%** |
| sim2 (10) | 74,5% | 75,4% |
| sim3 (10) | 73,8% | 78,6% |
| todas as 31 | 73,3% | 72,7% |
| sorteio de 5 moedas | mediana 75,0% (P10 72,0%) | mediana 73,3% (P10 62,6%, P90 80,7%); P(≥ 70%) = 70% |
| sorteio de 10 moedas | mediana 75,0% (P10 73,1%) | mediana 73,8% (P10 66,3%, P90 80,3%); **P(≥ 70%) = 81%** |
| sorteio de 15 moedas | mediana 74,7% | mediana 73,3% (P10 69,0%); P(≥ 70%) = 84% |
| sorteio de 21 moedas | mediana 74,1% | mediana 72,7% (P10 69,5%); P(≥ 70%) = 88% |

(Os números de orig/sim2/sim3 batem com o motor da rodada 31/34: conferência cruzada do rótulo de toque.)
- **A calibração é estável (~75%) em qualquer lista de moedas; a validação depende da lista.** O universo original ficou perto dos 10% piores sorteios (65,2% contra P10 de 66,3%). Numa lista típica de 10 moedas a regra dá ~74% na validação e passa de 70% em ~4 de cada 5 listas.
- Ou seja: a tese não "quebrou" no original; o original foi azarado no período de validação (moedas grandes que oscilaram pouco em 2026). Mais moedas na lista deixam a taxa menos dependente da sorte (P10 sobe de 62,6% com 5 moedas para 69,5% com 21).
- **Isso não é prova nova** (todas as moedas já foram usadas); é a medida da incerteza que vem da escolha da lista de moedas.
- **R41/42/43** (`·orig/·sim2/·sim3`): escolha mista = posto de volatilidade de 14 d + 0,25–1 × posto do retorno de 7 ou 30 d (para fugir do viés "a mais volátil rende menos"). Melhor média de calibração −0,37%; validação orig 58–64%, sim2 76–80%, sim3 75–78%. Não resolve.

## Perfil no tempo (tese-04: mais volátil de 14 d, a mercado, meta +4,1%; passo 1 d; % aprovadas e média por janela, por trimestre de início)

| Trimestre | orig | sim2 | sim3 |
|---|---|---|---|
| 2024 T3 | 74% (+0,2%) | 68% (−2,4%) | 74% (−1,4%) |
| 2024 T4 | 91% (+3,0%) | 80% (+0,5%) | 78% (+0,3%) |
| 2025 T1 | 67% (−3,3%) | 78% (−1,5%) | 72% (−2,8%) |
| 2025 T2 | 73% (−0,8%) | 80% (+1,0%) | 84% (+0,7%) |
| 2025 T3 | 76% (+0,7%) | 80% (+0,9%) | 78% (+0,8%) |
| 2025 T4 | 60% (−3,2%) | 73% (−0,7%) | 61% (−4,5%) |
| 2026 T1 | 67% (−2,4%) | 63% (−3,9%) | 68% (−2,0%) |
| 2026 T2 (validação) | 71% (+0,2%) | 76% (+0,4%) | 80% (−0,2%) |
| 2026 T3 (validação) | 72% (−0,1%) | 74% (+0,2%) | 79% (+1,2%) |
| 2026 T4 (validação, out–nov) | **39% (−6,3%)** | 73% (−1,5%) | 73% (−2,1%) |

- No universo original a validação passa de 70% em maio–setembro/2026 e **desaba em outubro–novembro/2026 (39%, média −6,3% por janela)**. Os trimestres de queda forte (2025 T1, 2025 T4, 2026 T1, 2026 T4) são onde a tese perde, em todos os universos. A tese ganha em mercado lateral/alta e perde em queda contínua: não há defesa dentro dela.

## Rodadas 44–49 (T-119) — defesa contra queda contínua pelo índice da própria cesta (vale em qualquer universo, sem BTC)
**Por quê:** o perfil trimestral mostra que a tese perde nos trimestres de queda contínua. Regra nova: calculo um índice da cesta do universo (média dos retornos de 1 h das moedas disponíveis) e, quando ele está abaixo da sua EMA de N dias, (a) não compro, ou (b) só compro com desconto (ordem limitada X% abaixo), ou (c) escada.
- **R44–46** (`·orig/·sim2/·sim3`, 13 configs): ficar em caixa em baixa destrói a taxa (40–65%). Desconto em baixa funciona melhor: "desconto 2% por 48 h quando a cesta < EMA20 d" → orig **73,2 / 69,0%** (base 72,6 / 65,2), sim2 74,1 / 77,0%, sim3 73,6 / 79,1%; média da validação orig −0,62% (base −1,31%), sim2 +0,17%. Calibração empatada com a base.
- **R47–49** (72 configs na vizinhança: EMA 10–30 d × desconto 1–3% × validade 24–72 h × vol 7/14 d; escolha pela taxa média de calibração dos 3 universos): escolhida "mais volátil de 7 d, desconto 2% por 24 h quando a cesta < EMA30 d" → calib 74,5% (média dos 3) · **validação orig 67,9% / sim2 82,4% / sim3 77,0%** · média valid −0,92 / +1,41 / −0,45%.
- **Não passa no original** (67,9%) e a média de calibração segue negativa em todos (−0,7%). Também **não salvei**: ela foi escolhida com a calibração dos 3 universos, então sim2/sim3 já não são universos "nunca vistos" para ela; a prova honesta seria um 4º universo congelado.

## CONGELAMENTO para um eventual 4º universo — 15/11/2026 05:11
Se o orquestrador baixar outro universo nunca visto (sim4), rodo sem ajuste: (1) **E-defesa-cesta**: mais volátil de 7 d, desconto 2% por 24 h só quando a cesta do universo está abaixo da EMA de 30 d, meta +4,1% LIMIT (`{"escolha": "vol", "escolha_h": 168, "entrada_limite_pct": 2.0, "entrada_limite_h": 24, "limite_baixa_cesta_d": 30, "max_posicoes": 1, "meta_trava_pct": 4.1, "meta_modo": "limite"}`); (2) as 4 salvas (tese-01..04); (3) cesta. Mesma régua (passo 1 d).

### Estudo: escolher a moeda pela probabilidade de toque de um modelo browniano (vol de 14 d + deriva estimada e encolhida)
- P(tocar +4,45% em 240 h) com σ = vol de 14 d e μ = k × (retorno de 7 ou 30 d) — k = 0 é a regra atual ("mais volátil").
- Taxa média de calibração dos 3 universos: 73,6–75,0% para todos os k; validação: orig 54,5–69,5%, sim2 74,9–86,6%, sim3 71,7–78,6%. A versão com a maior calibração (deriva de 30 d, k = 1) tem a PIOR validação no orig (57,8%). **Ruído; nenhuma melhora estável sobre "a mais volátil".**

### Rodadas 50–52 (T-121) — "rede de resgate" (ideia do orquestrador), 3 universos, passo 1 d
- Depois de a moeda cair D% desde a compra (8–15%), arma uma venda no repique a −R% (2–8%) e, se vender, compra a mais volátil seguinte (sem voltar à mesma por 10 d); a meta de +4,1% continua valendo para o patrimônio do ciclo.
- Melhor pela calibração (queda 15% → vende a −8%): calib 72,7 / 74,6 / 76,1% (orig/sim2/sim3; base 72,6 / 74,6 / 73,8%), média calib −0,46 / −0,63 / −0,65% (base −0,73 / −0,75 / −1,19%). **Validação: orig 63,1% (base 65,2%), sim2 77,5%, sim3 79,1%**; a pior janela não muda (−40%): nas janelas ruins a moeda não repica até −8%.
- Melhora pequena na calibração, nenhuma no original; a média continua negativa.

### Rodadas 53–55 (T-122) — 2 posições de 5,5 USDT em moedas pouco correlacionadas (ideia do orquestrador), 3 universos, passo 1 d
| Config | orig calib / valid (média valid) | sim2 | sim3 | pior janela calib |
|---|---|---|---|---|
| 1 posição (tese-04) | 72,6 / 65,2 (−1,31%) | 74,6 / 75,4 (−0,21%) | 73,8 / 78,6 (−0,03%) | −40% |
| 2 posições, as 2 mais voláteis | 66,0 / 46,5 (−2,50%) | 66,8 / 72,7 (+0,87%) | 67,4 / 68,4 (−0,25%) | −37% |
| 2 posições, correlação ≤ 0,6 | 61,1 / 46,0 (−2,00%) | 63,1 / 72,7 (+0,91%) | 65,9 / 66,8 (−0,50%) | −37% |
| 2 posições, correlação ≤ 0,4 | 53,6 / 45,5 (−1,47%) | 58,4 / 69,5 (+1,16%) | 60,6 / 67,9 (+0,49%) | **−25%** |
- Diversificar corta a cauda (pior janela −25% em vez de −40%) e melhora um pouco a média, mas **derruba a taxa** (cada posição precisa subir ~+8,3% para o ciclo fechar +4,1%). Refutada para a régua.

### Rodadas 56–58 (T-123) — combinação defesa pela cesta + rede (3 universos, passo 1 d)
- Escolhida pela calibração (taxa média 74,5%): a mesma "vol 7 d + desconto 2% quando a cesta < EMA30 d", sem rede → orig 67,9% / sim2 82,4% / sim3 77,0%. Somar a rede não ajuda (orig 63–68%). Platô.

### Robustez das salvas tese-02..04 (validação, passo 1 d)
| Salva | Universo | base | travessia 0,3% | meta só no close | slippage 0,1% |
|---|---|---|---|---|---|
| tese-02 E vol 168 h limitada 2% | orig / sim2 / sim3 | 66,8 / 80,2 / 76,5 | 64,7 / 78,1 / 75,9 | 57,8 / 74,3 / 72,7 | 66,3 / 80,2 / 76,5 |
| tese-03 E vol 336 h 15 min | orig / sim2 / sim3 | 66,3 / 75,9 / 75,4 | 64,2 / 73,3 / 74,3 | 60,4 / 72,2 / 73,8 | 65,8 / 75,9 / 74,9 |
| tese-04 E vol 336 h 1 h | orig / sim2 / sim3 | 65,2 / 75,4 / 78,6 | 62,6 / 73,8 / 78,1 | 55,6 / 71,1 / 73,3 | 64,7 / 75,4 / 78,1 |
- Nos dois universos novos as três ficam ≥ 71% em todos os testes de estresse (inclusive vendendo a meta só no close). No original, nenhuma.

## ⚠️ O que acontece com o dinheiro se o bot rodar ciclos seguidos (o número mais importante para o Micael)
Ciclos de 10 dias um atrás do outro (sem sobreposição), de jul/2024 a nov/2026 = **84 ciclos**, começando com 11 USDT e reinvestindo o saldo; mediana das 10 datas de início possíveis (`D:\binance_trade_work\tmp\ciclos_seguidos.py`):

| Universo | tese-04 (vol 336 h, a mercado) | tese-02 (vol 168 h, limitada 2%) | segurar a cesta |
|---|---|---|---|
| orig | 11 → **3,36 USDT** (mín 1,12; máx 8,43); 71% dos ciclos ≥ +4% | 11 → **5,32** (1,70; 21,08); 72% | 11 → 5,49 |
| sim2 | 11 → **5,48** (1,09; 11,67); 75% | 11 → **4,58** (2,00; 23,61); 76% | 11 → 2,53 |
| sim3 | 11 → **2,66** (1,47; 11,11); 75% | 11 → **3,81** (1,11; 10,23); 75% | 11 → 7,79 |

- tese-01 (H): orig 11 → 6,06 · sim2 → 6,08 · sim3 → 6,30 USDT. tese-03 (vol 336 h, 15 min): orig → 3,62 · sim2 → 4,35 · sim3 → 2,56 USDT.
- **Mesmo acertando +4% em 3 de cada 4 ciclos, o saldo encolhe para 25–50% do inicial em ~2,3 anos.** A conta: 0,75 × ln(1,041) + 0,25 × ln(1 − 0,14) ≈ −0,8% por ciclo; em 84 ciclos isso vira ~−50%, e as caudas pioram.
- **Na prática seria pior:** abaixo de 5,10 USDT o bot não consegue abrir posição (ordem mínima), então em vários caminhos ele simplesmente para.
- **Conclusão honesta:** a régua "≥ 70% das janelas com ≥ +4%" pode ser cumprida (nos universos novos) por uma estratégia que **perde dinheiro**. Antes de levar qualquer uma das salvas para o bot, o Micael precisa decidir se a régua deve incluir retorno médio/composto positivo.

### Ciclos seguidos para as variantes de defesa (84 ciclos, mediana das 10 datas de início)
| Variante | orig: taxa · 11 USDT → | sim2 | sim3 |
|---|---|---|---|
| defesa pela cesta (vol 7 d, desconto 2% se cesta < EMA30 d) | 71,6% · 4,45 | 76,8% · 7,49 | 76,0% · 4,13 |
| rede 15% → 8% | 70,6% · 4,36 | 75,2% · 5,90 | 76,8% · 4,71 |
| 2 posições, correlação ≤ 0,4 | 51,8% · 3,20 | 60,9% · 9,11 | 62,3% · 5,70 |
| stop 10% + nova chance | 67,2% · 2,41 | 77,3% · 7,37 | 75,1% · 3,31 |
| a mais forte de 30 d + desconto 2% + meta | 62,1% · 4,78 | 76,2% · 8,43 | 66,3% · 5,96 |
- **Nenhuma variante preserva os 11 USDT** em ciclos seguidos. Contexto: no período o BTC subiu 14% (64.724 → 74.015), o ETH caiu 41% e as alts caíram mais; segurar a cesta também encolhe (orig 5,49; sim2 2,53; sim3 7,79). Uma regra que só compra (long) e tem de estar comprada para aprovar a janela carrega a queda das alts.

### Fronteira taxa × dinheiro (84 ciclos seguidos, mediana das 10 datas de início)
| Estratégia | orig: taxa · 11 USDT → | sim2 | sim3 |
|---|---|---|---|
| segurar BTC (só orig) | 25,5% · 9,76 | — | — |
| segurar a cesta | 28,7% · 5,49 | · 2,53 | · 7,79 |
| E só BTC, meta 4,1% (só orig) | 50,6% · 8,79 | — | — |
| tese-04 (E vol 336 h) | 70,9% · 3,36 | 75% · 5,48 | 75% · 2,66 |
| A rotação 14 d + caixa se BTC < EMA50 (R13-339, só orig) | 22,8% · **22,52** | — | — |
| A rotação 14 d + caixa se a cesta < EMA50 d | 18,9% · **22,66** | 15,5% · 3,34 | 15,1% · 2,92 |
- **Taxa alta e dinheiro estão em lados opostos.** A única que dobrou o dinheiro (rotação de momentum com caixa em baixa) aprova ~19% das janelas, e só funcionou no universo original (nos novos encolhe para 3 USDT): sorte do período, não vantagem.
- Nada do que testei, em nenhum universo, faz as duas coisas ao mesmo tempo.
- Com as 31 moedas juntas a taxa fica igual (73–74%) e o dinheiro encolhe MAIS (tese-04: 11 → 1,93 USDT; tese-02: → 2,71; cesta → 4,95): mais moedas = moeda escolhida ainda mais volátil = deriva ainda pior. Confirma o efeito "mais volátil rende menos".

## O que aprendi (resumo final)
1. **Sem trava de meta, nenhuma lógica long-only passa de ~37%** (rotação, reversão, rompimento, regime, grade, impulso, muitos trades pequenos): o retorno de 10 d dessas moedas fica centrado perto de zero, e o custo de 0,3% ida e volta pune quem gira muito.
2. **A trava de meta muda a pergunta** de "termina acima de +4%?" para "toca +4,1% em algum momento?". Com tudo numa moeda volátil e ordem LIMIT de venda no preço da meta, a taxa sobe para ~75% (estável em qualquer lista de moedas na calibração).
3. **A validação depende da lista de moedas e do mercado**: 65–68% nas 11 originais (moedas grandes que oscilaram pouco em 2026, e crash em out–nov/2026), 75–80% em dois universos novos, mediana ~74% em listas sorteadas. Só há 20 períodos independentes de 10 dias na validação (±8 p.p.).
4. **A taxa alta não paga as contas**: a meta corta o ganho em +4,1% e deixa a perda livre (−10% a −42%). Em ciclos seguidos, 11 USDT viram 2–6 USDT em 2,3 anos. Taxa ≥ 70% e média/composto > 0 não apareceram juntos em nada que testei.
5. **Execução importa**: a ordem LIMIT parada no preço da meta vale 5–10 p.p. (muitas metas são tocadas num pavio).

## Próximo passo sugerido
1. **Rever a régua com o Micael**: incluir retorno médio por janela > 0 (ou crescimento composto em ciclos seguidos > 0) junto com a taxa; do contrário a régua premia estratégias que perdem dinheiro.
2. Se mesmo assim quiser seguir com a E/H: **papel (paper trading) por 6–10 ciclos** com ordem LIMIT real, medindo o preenchimento no pavio e o retorno por ciclo; lista de moedas ampla e volátil.
3. Para buscar lucro (não taxa): partir da fronteira — tendência com caixa em baixa ganhou no original mas não generalizou; precisa de mais dados (universos/períodos) antes de qualquer conclusão.

### Prova extra: janelas começando às 12:00 UTC em vez de 00:00 (passo 1 d; `TESES_DESLOCA_H=12`)
| Salva | orig 0 h → 12 h | sim2 0 h → 12 h | sim3 0 h → 12 h |
|---|---|---|---|
| tese-04 E vol 336 h | 65,2 → 67,7% | 75,4 → 75,8% | 78,6 → 80,1% |
| tese-02 E vol 168 h limitada 2% | 66,8 → 64,0% | 80,2 → 78,0% | 76,5 → 76,9% |
- A hora de início não muda o quadro: universos novos ≥ 75%, original 64–68%.

## Como reproduzir (comandos)
```
cd D:\binance_trade
PYTHONUTF8=1 .venv/Scripts/python -m simulation.teses sanidade                                  # cesta/moedas (universo original)
PYTHONUTF8=1 .venv/Scripts/python -m simulation.teses rodada --rodada NN --grade E --passo 1     # grade de simulation/teses_grades.py
PYTHONUTF8=1 .venv/Scripts/python -m simulation.teses janela --inicio 2026-05-03 --config '{"tese":"E","escolha":"vol","escolha_h":336,"max_posicoes":1,"meta_trava_pct":4.1}'
PYTHONUTF8=1 .venv/Scripts/python -m simulation.teses_walkforward --rodada NN --grupo base36   # Tese H
PYTHONUTF8=1 .venv/Scripts/python -m simulation.teses_universos --rodada NN                     # candidatas nos 3 universos
PYTHONUTF8=1 .venv/Scripts/python -m simulation.teses_universos --rodada NN --sim3               # congeladas no sim3
```
- Universo: variável `TESES_UNIVERSO` = `sim` (padrão, 11 originais) · `sim2` · `sim3` · `ambos` (21) · `todos` (31). Hora de início das janelas: `TESES_DESLOCA_H` (padrão 0).
- Cache de velas alinhadas e matrizes da Tese H em `D:\binance_trade_work\tmp\` (apagar para recalcular do CSV).
- Arquivos: `simulation/teses.py` (motor), `simulation/teses_grades.py` (grades), `simulation/teses_walkforward.py` (Tese H), `simulation/teses_universos.py` (provas por universo), CSVs `simulation/reports/calibracao-rodada13.csv` … `calibracao-rodada65.csv`, estratégias `simulation/estrategias/tese-01.json` … `tese-04.json`.

### Integridade dos dados (velas de 1 h × 15 min agregadas)
- TRUMP (orig), INJ (sim2), PEPE e WLD (sim3): em 15.879–20.736 velas de 1 h, máxima, mínima e fechamento batem 100% com as 4 velas de 15 min (0 diferenças). Os dados novos estão consistentes, inclusive o PEPE.

### Par BTC↔alt por força relativa (ideia da lista do orquestrador) + meta de ciclo (passo 1 d)
- Compra a alt mais forte contra o BTC em 1/3/7 d (se passar de uma folga de 2–5%); senão compra BTC; meta +4,1%.
- orig: 63–65% calib / **44–51% valid**, média valid −1,7 a −4,7%. 21 moedas: 67–73% / 60–73%. Pior que "a mais volátil": quando cai no BTC (pouca volatilidade) não toca a meta. Refutada.

### Rodadas 59–61 (T-124) — Tese H com o cardápio ampliado pela defesa da cesta (44 variantes; retro 180 d fixado antes), passo 1 d
| | orig | sim2 | sim3 |
|---|---|---|---|
| H 36 (tese-01) | 72,7 / 67,9% (média valid −0,50%) | 73,8 / 75,4% (+0,46%) | 76,8 / 76,5% (−0,34%) |
| **H 44 (com defesa)** | 73,3 / 67,9% (−0,77%) | 73,6 / 78,1% (+0,93%) | 77,6 / 79,1% (+0,08%) |
- Sobe 2–3 p.p. nos universos novos e a média melhora um pouco; o original não muda (67,9%). Não salvei (o cardápio ampliado foi pensado depois de ver o sim3).

### Escada só quando a cesta está em baixa (em alta compra 100%), passo 1 d
| Config | orig calib / valid | sim2 | sim3 |
|---|---|---|---|
| vol 14 d, escada 4% se cesta < EMA20 d | 71,9 / **68,4%** (média valid −0,49%) | 73,6 / 76,5% | 74,4 / 80,2% |
| vol 14 d, escada 6% se cesta < EMA20 d | 67,9 / 66,8% | 73,3 / 74,3% | 75,3 / 79,7% |
| vol 7 d, escada 4% se cesta < EMA30 d | 70,9 / 64,2% | 73,8 / 81,8% | 74,7 / 76,5% |
- A melhor no original até agora (68,4% no passo 1 d), mas com calibração menor que a base (71,9% contra 72,6%): a calibração não a escolheria. Mesmo platô.

### Escada em OUTRA moeda (1ª compra 50%; se cair 4/8%, compra a mais volátil seguinte com o resto), passo 1 d
- orig 59,7–64,0% calib / **49,2–52,9% valid**; sim2 68,8–69,9 / 69,0–73,8%; sim3 69,6–70,5 / 68,4–69,0%. Pior que a escada na mesma moeda e que o all-in: com duas moedas a meta do ciclo exige que a soma suba, e (no motor) a meta com 2 posições só é checada no close. Refutada.

### Reimplementação independente da tese-04 no universo original (sem o motor; `D:\binance_trade_work\tmp\reimplementa_tese04.py`)
- Lê os CSVs brutos com pandas, escolhe a moeda pelo desvio dos retornos log das últimas 336 velas fechadas, compra no open com slippage e taxa, procura o 1º high ≥ preço da meta a partir da 2ª vela, senão marca no último close com custos.
- Resultado: calibração **75,2%** (214 janelas; a 1ª janela não tem 14 d de histórico), validação **61,9%** (63), média −0,37% / −2,02%. Motor: 75,3% (215) / 61,9% (63), média −0,31% / −1,99%. **Bate.** (O orquestrador fez a mesma conferência no sim3: T-120.)

### Rodada 62 (T-125) — a busca ampla (160 configs) também no sim3; escolha pela calibração dos 3 universos juntos (R26 + R32 + R62)
- Escolhida (taxa média de calibração 75,3%): mais volátil de 14 d entre as 8 de maior volume, rotação a cada 6 h → validação **orig 61,0% / sim2 79,7% / sim3 72,7%**, média −1,7 / +0,6 / −0,9%.
- **Nenhuma das 160 tem média de calibração > 0 nos 3 universos.** Escolher com mais universos de calibração não resolve o original.

### Sensibilidade à meta (regra da tese-04 com meta de 2–6% em 10 d; passo 1 d; % de janelas que atingem a meta)
| Meta | orig calib / valid · 84 ciclos (11 →) | sim2 | sim3 |
|---|---|---|---|
| 2% | 85,3 / 81,3% · 6,45 | 83,6 / 87,2% · 5,12 | 83,3 / 88,8% · 3,49 |
| 3% | 78,0 / 73,3% · 5,17 | 78,1 / 79,7% · 4,63 | 79,7 / 85,6% · 3,69 |
| **4% (régua)** | 72,6 / 65,2% · 3,36 | 74,6 / 75,4% · 5,48 | 73,8 / 78,6% · 2,66 |
| 5% | 66,8 / 57,8% · 2,76 | 68,8 / 71,7% · 2,75 | 69,0 / 76,5% · 2,35 |
| 6% | 61,9 / 53,5% · 1,85 | 64,8 / 70,1% · 2,93 | 64,8 / 71,1% · 1,98 |
- Cada 1 p.p. de meta custa ~5–7 p.p. de taxa. Com meta de 3% o original passaria de 70% (73,3%), mas **em nenhuma meta o dinheiro cresce**: o problema não é o tamanho da meta, é a cauda das janelas ruins.

### Quando o bot "morre" (saldo < 5,10 USDT, não abre mais posição) rodando a tese-04 em ciclos seguidos
- orig: em **6 de 10** datas de início, no ciclo ~37 (≈ 12 meses). sim2: 6 de 10, ciclo ~22 (≈ 8 meses). sim3: **8 de 10**, ciclo ~32 (≈ 11 meses).
- Com 11 USDT e ordem mínima de 5 USDT, a estratégia tende a ficar travada em menos de um ano.
- **Taxa com desconto BNB (0,075% por lado, só informativo; a régua usa 0,1%):** tese-04 orig 72,7 / 65,2%, sim2 74,6 / 75,9%, sim3 74,6 / 78,1%; média quase igual. A taxa não é o problema (a estratégia faz ~1 trade por ciclo).
- **As salvas com as 31 moedas juntas** (estudo, não prova): tese-02 74,1 / 74,3%, tese-03 74,1 / 73,3%, tese-04 73,3 / 72,7% (calib / valid, passo 1 d); média −1,1 a −1,3% por janela.

### Como são as janelas reprovadas da tese-04 (passo 1 d, todas as 832 janelas, % do total)
| Universo | reprovadas | mediana | ≤ −30% | −30 a −20% | −20 a −15% | −15 a −10% | −10 a −5% | −5 a 0% | 0 a +4% |
|---|---|---|---|---|---|---|---|---|---|
| orig | 29% | −12,5% | 1,0% | 4,3% | 5,5% | 7,0% | 7,0% | 3,5% | 0,8% |
| sim2 | 25% | −14,0% | 1,2% | 5,0% | 5,3% | 6,1% | 4,8% | 2,4% | 0,4% |
| sim3 | 25% | −15,9% | 1,9% | 5,8% | 6,7% | 4,2% | 3,6% | 2,3% | 0,6% |
- Quase nenhuma reprovada fica "perto" (0 a +4%: < 1%): ou toca a meta, ou cai de verdade. ~1 em cada 10 janelas perde mais de 15%.

### Abandonar o ciclo quando a cesta despenca (vende tudo e para; protege o capital), passo 1 d
| Regra | orig calib / valid · 84 ciclos | sim2 | sim3 |
|---|---|---|---|
| base (tese-04) | 72,6 / 65,2% · 3,36 | 74,6 / 75,4% · 5,48 | 73,8 / 78,6% · 2,66 |
| cesta −5% em 24 h | 55,3 / 52,4% · 5,29 | 52,2 / 57,8% · 6,67 | 56,6 / 63,1% · 5,65 |
| cesta −8% em 24 h | 66,8 / 62,6% · 3,23 | 66,8 / 68,4% · 6,13 | 68,5 / 75,9% · 4,15 |
| cesta −12% em 72 h | 66,5 / 62,0% · 3,04 | 65,6 / 71,1% · 5,68 | 67,9 / 77,5% · 2,67 |
- Sair no pânico derruba a taxa (muitas dessas janelas voltariam e tocariam a meta) e o dinheiro continua encolhendo (3–6,7 USDT). Refutada.

### Rodadas 63–65 (T-127) — busca aleatória grande: 300 configs × 3 universos com todas as peças novas (passo 1 d; semente nova)
| | orig | sim2 | sim3 |
|---|---|---|---|
| maior calibração | 73,3% | 78,1% | 78,9% |
| configs com validação ≥ 70% | **26 de 300** | 257 de 300 | 196 de 300 |
| configs com média de calibração > 0 | 0 | 0 | 17 |
| correlação calibração × validação | **0,12** | 0,66 | 0,62 |
- Escolhida pela calibração dos 3 universos (taxa média 75,7%): "2ª mais volátil de 14 d" → validação **orig 59,4% / sim2 79,7% / sim3 73,3%**.
- **No original, a calibração praticamente não prevê a validação (correlação 0,12)**: as 26 configs que passariam de 70% não são as que a calibração escolhe. Nos universos novos, a calibração prevê bem (0,6+) e quase tudo passa.
- **Platô confirmado com a maior busca da noite.** Nenhuma config tem média de calibração > 0 nos 3 universos.
- As 26 configs que passariam de 70% no original são, na maioria, "a mais volátil de **30 dias**" e ficam no **posto mediano 200 de 300 na calibração** (calibração média 67,3% contra 68,6% de todas): na calibração elas são piores que a média. Escolhê-las seria escolher pela validação. Fica registrado como pista para o futuro (volatilidade de 30 d funcionou em 2026), não como estratégia.

### Sensibilidade à data de corte calibração/validação (tese-04, passo 1 d; calib / valid)
| Corte | orig | sim2 | sim3 |
|---|---|---|---|
| 31/10/2025 | 75,0 / 64,4% | 78,0 / 70,1% | 76,9 / 72,8% |
| 31/01/2026 | 72,8 / 67,4% | 77,2 / 71,0% | 74,1 / 79,0% |
| **30/04/2026 (régua)** | 72,6 / 65,2% | 74,6 / 75,4% | 73,8 / 78,6% |
| 31/07/2026 | 71,6 / 66,3% | 74,2 / 77,9% | 74,5 / 85,3% |
- O original fica em 64–67% em qualquer corte; os universos novos ficam ≥ 70% em qualquer corte. O quadro não depende da data escolhida.

### Pista registrada (NÃO é estratégia aprovada): "a mais volátil de 30 d" — 15/11/2026 05:57
- Achada OLHANDO a validação do original (as 26 que passavam na R63), então não pode ser provada com estes dados.
- Números (passo 1 d, calib / valid): vol 30 d a mercado — orig 68,8 / 69,5%, sim2 74,7 / 75,9%, sim3 74,7 / 75,9%; vol 30 d + desconto 2% — orig 68,5 / **70,6%**, sim2 73,8 / 75,9%, sim3 73,0 / 79,1%. Média por janela segue ≤ 0 na calibração (−0,5 a −0,9%).
- **Congelada também para um eventual 4º universo (sim4)**, junto com a E-defesa-cesta: `{"escolha": "vol", "escolha_h": 720, "entrada_limite_pct": 2.0, "entrada_limite_h": 24, "max_posicoes": 1, "meta_trava_pct": 4.1, "meta_modo": "limite"}`.
- Em ciclos seguidos ela também encolhe o saldo: 11 → 4,51 (orig), 6,08 (sim2), 3,94 (sim3) USDT.

### Rodada 66 — tese-01 (H) com execução conservadora no sim3 (`calibracao-rodada66.csv`)
- H 36 variantes versão "meta só no close", retro 180 d: **71,4% calib / 72,2% valid** (passo 1 d), média −0,8 / −0,6%. Junto com o sim2 (71,7%, R33), a H fica ≥ 70% nos dois universos novos mesmo sem a ordem limitada no pavio; no original, 52–61% (R28).
- Bootstrap por blocos no sim3 (20 blocos de 10 d): tese-01 H 76,5% (IC 90% 68,8–83,9%, P(≥ 70%) = 92%); tese-04 78,6% (71,1–86,0%, 97%). No original a mesma conta dava P(≥ 70%) = 20–35%.
