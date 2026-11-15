# calibracao-001: parafusos da profit_gain para ≥ 4% em 10 dias (T-075, E6)

> **Resposta direta: NÃO.** Nenhuma das ~3.400 combinações chegou a 70% de janelas de 10 dias com lucro ≥ 4% na validação. Com a prova fresca (run novo por janela, 11 US$, igual ao aprovador), as melhores pela calibração ficam em **~34–35% na calibração** e **~27–35% na validação** (no aprovador do orquestrador, o núcleo S168 deu 22%). Faltam **~35–43 p.p.** O maior valor de validação visto em qualquer combinação (fatiado) foi 44,4%, e ele não é selecionável. Baseline (`atual`): 18% / 6% (aprovador: 10%).

## Régua (Micael; versão final de 12/11)
- **Janela aprovada (10 dias) = lucro ≥ 4%. Ponto.**
  - Janela sem trade conta como reprovada.
  - O acerto de compra e de venda (aprovador) continua sendo medido, mas só como diagnóstico.
  - Histórico: até a rodada 7 a régua também exigia acerto ≥ 60% nos lados com ≥ 3 decisões. Todas as rodadas 1–7 foram recalculadas com a régua final (`calibrador regua`) sem rerodar o motor, porque o `pct_lucro4` já estava gravado. As tabelas das rodadas 4–7 abaixo foram escritas com a régua anterior; a coluna "lucro ≥ 4%" delas é a % aprovada pela régua final.
- **Estratégia boa:** ≥ 70% das janelas de **validação** aprovadas.
- **Calibração:** janelas de 10 dias, passo de 3 dias, de 15/07/2024 a 30/04/2026 (215 janelas).
- **Validação:** de 30/04/2026 a 12/11/2026 (62 janelas). Nunca é usada para escolher.
- **Saldo:** 11 USDT, com veto de entrada abaixo de 5,10 USDT. 11 moedas.
- **Execução:** stop intra-vela em pior caso, taxa de 0,1% e slippage de 0,05%. A IA é substituída pelo oráculo mock que aprova tudo.
- **Escopo:** só parafusos existentes em `engine.Params`.
- **Aproximações da medição. Leia antes dos números.**
  1. **Run global fatiado.** Cada combinação roda o motor UMA vez no período inteiro e as janelas são fatias dos trades por data de entrada. A escolha de trades não reinicia em cada janela: posição aberta, limite diário e cooldown herdam o estado anterior. Cada janela parte de 11 US$, com o veto < 5,10 US$ aplicado na janela. A prova final de toda estratégia salva é do orquestrador: o aprovador roda cada janela do zero com 11 US$, e a estratégia só conta se passar lá também.
  2. **Marcação a mercado no fim da janela (a partir da reavaliação pós-rodada 9).** Trade que entra na janela e fecha depois dela é vendido a mercado no fechamento da última vela, com taxa e slippage, como o aprovador faz. Antes disso a régua usava o resultado final do trade, o que dava resultado futuro a configurações de hold longo ou sem stop. As tabelas das rodadas 4–9 foram escritas antes da correção; a seção "Reavaliação" traz os números corrigidos.
- **Score de escolha (só calibração):** % aprovadas + 0,1 × mediana das janelas com trade − 0,25 × % de janelas com drawdown > 15%.

## Conferência da anomalia `mediana_ret = 0,0`
- **Não é bug.** Uma janela sem trade tem retorno exatamente 0. No preset `atual`:
  - **36 das 215 janelas de calibração (17%)** não têm trade;
  - **34 das 62 de validação (55%)** não têm trade. O gate SMA200 desliga a estratégia na maior parte de 2026.
- Na calibração há ~40% de janelas negativas, então a faixa de zeros cai no meio da distribuição e a mediana dá exatamente 0.
- A mediana só das janelas com trade é **+0,82%** na calibração e **−2,25%** na validação.
- A partir de agora o relatório traz `mediana_ret_com_trade` e `pct_sem_trade`.

## Diagnóstico 1: baseline (`atual`), só trades da calibração (397 trades)
Fonte: `calibracao-diagnostico-baseline.csv`, gerado com `python -m simulation.calibrador diagnostico`.

**Assimetria**
- Ganhadores: 311, média **+1,41%**. Perdedores: 86, média **−5,49%**.
- Os stops somam **−472 p.p.**, contra **+437 p.p.** dos trailings. O resultado líquido fica perto de zero (−35 p.p. em 397 trades).
- A expectância por trade ≈ 0 não sustenta 4% a cada 10 dias de forma consistente. Uma janela aprovada hoje depende de sorte na variância.

**A venda corta cedo**
- O MFE de 24 h mediano dos ganhadores é **+2,94%**, mas o trailing vende em ~+1,2–1,5%.
- Depois da venda no trailing, o preço ainda sobe **+2,13%** (mediana) em 24 h.
- **41%** das vendas são "cedo". Só **4%** dos stops são "prematuros": quando o stop bate, o preço não volta.

**As compras erradas são facas de verdade**
- O MAE de 24 h mediano das erradas é **−8,2%** (as certas, −1,9%).
- Alargar o stop não salva essas compras.

**O que separa compra certa de errada, no candle do sinal**
- Queda 24 h mais funda (`min24` ≤ −6,5%): **76% certas**, 18% de stops. Quedas rasas (−1,1 a −2,6%): **53% certas**, 26% de stops.
- `atr_pct` > 1,7%: **76% certas**, +0,19%/trade. `atr_pct` < 0,9%: 52% certas.
- Distância da EMA21 < −2,46%: **73% certas**. As faixas intermediárias ficam em ~59%.
- Moeda, dia da semana, hora, RSI e volume não mostram padrão monotônico; variam dentro do ruído com n ~ 25–100.
- O BTC acima ou abaixo da SMA200 quase não muda o resultado: 59% contra 65% de certas, ret −0,10% contra −0,08%.

**Tempo até o alvo:** mediana de 6,5 h, P75 de 22 h. Em 16% dos trades o alvo não bateu em 5 dias.

**Frequência**
- O baseline faz ~6 trades por janela na calibração e ~3,8 na validação.
- Mais da metade das janelas de validação ficam sem nenhum trade. Com 0 trades a janela não chega a 4%: o gate SMA200, sozinho, limita a validação a no máximo ~45% de janelas aprovadas.

## Rodada 4 (T-080/T-081): hipóteses em saltos grandes
Hipóteses tiradas do diagnóstico:
- **H1 (saída):** o trailing de +1,5%/0,3 corta os vencedores, que andam ~3%. Testes: trailing de 3/1, 4/1,5 e 6/2, e TP fixo de 3%.
- **H2 (entrada):** comprar só capitulação de verdade (queda funda e volátil, longe da EMA21). Testes: `atr_mult` 3–4 e `ema_dist_max` −2,5 a −3,5.
- **H3 (frequência/regime):** o gate SMA200 deixa a maioria das janelas de validação sem trade e o diagnóstico não mostra ganho de qualidade com o regime do BTC. Testes: gate `none`/`btc` e limite diário maior.
- **H4 (stop):** as erradas caem −8% (stop largo não salva), então um stop fixo de 3% corta a perda média. Testes: stop fixo de 3% e, como contraprova, stop largo de 8–12%.
- **Combinações:** H1×H2, H1×H3 e H1×H2×H3.

_(resultados abaixo)_

### Rodada 4: resultado (`calibracao-rodada4.csv`, 25 blocos)

| Bloco | Calib. aprovadas | Calib. lucro ≥ 4% | Calib. sem trade | Calib. venda reprovada | Valid. aprovadas | Valid. sem trade |
|---|---|---|---|---|---|---|
| base_atual | 8,4% | 20,5% | 16,7% | 34,0% | 6,3% | 54,0% |
| H1 trailing 4/1,5 | **18,6%** | 27,4% | 19,5% | 22,8% | 4,8% | 57,1% |
| H1 trailing 6/2 | 16,3% | 23,7% | 21,9% | 15,3% | **19,0%** | 58,7% |
| H1 trailing 3/1 | 12,1% | 22,8% | 18,6% | 28,4% | 6,3% | 55,6% |
| H1×H2×H3 (gate none + capitulação + trailing 3/1) | 13,0% | 28,4% | 0,5% | 50,2% | 11,1% | 0% |
| H5 permissivo + trailing 3/1 | 11,6% | 25,6% | 18,6% | 32,6% | 11,1% | 52,4% |
| H2 capitulação (ATR×3, EMA −2,5) | 0,9% | 15,3% | 20,9% | 35,3% | 0,0% | 57,1% |
| H3 gate none | 4,2% | 26,0% | 1,4% | 58,1% | 7,9% | 1,6% |
| H4 stop fixo 3% | 5,6% | 12,6% | 15,3% | 47,0% | 1,6% | 52,4% |
| H6 stop 3% + breakeven 1,5% | 5,6% | 12,6% | 15,3% | 47,0% | 1,6% | 52,4% |

**Conclusões**
- **H1 (trailing largo): confirmada na calibração.**
  - As aprovadas sobem de 8,4% para 18,6%, porque as vendas "cedo" caem: as reprovações de venda passam de 34% para 23% das janelas.
  - Na validação o efeito não se repete com 4/1,5 (4,8%); com 6/2 chega a 19%.
- **H2 (capitulação): refutada para esta régua.** O acerto de compra melhora, mas a frequência cai e as aprovadas caem.
- **H3 (gate off): metade confirmada.**
  - As janelas sem trade praticamente somem (de 17–54% para ~1%) e as janelas com lucro ≥ 4% sobem para ~26–28%.
  - Mas a venda reprova em 50–66% das janelas e o drawdown > 15% aparece em 25% delas. As aprovadas caem para 4–13%.
- **H4/H6 (stop curto, breakeven): refutadas.** O ruído logo depois da entrada estopa 19% das compras, e venda e lucro pioram.
- **H5 (Porteiro permissivo): neutra.** Mais trades de pior qualidade, como o diagnóstico previa: quedas rasas acertam 53% contra 76% das fundas.

**Diagnóstico 2: por que as janelas reprovam (calibração)**

| Configuração | Sem trade | Lucro < 4% | Lucro ≥ 4% mas venda reprovada | Aprovada |
|---|---|---|---|---|
| base | 16,7% | **62,8%** | 12,1% | 8,4% |
| trailing 4/1,5 | 19,5% | **53,0%** | 8,4% | 18,6% |
| trailing 6/2 | 21,9% | **54,4%** | 7,4% | 16,3% |
| gate none | 1,4% | **72,6%** | 21,9% | 4,2% |
| gate none + trailing 6/2 | 1,4% | **73,0%** | 12,6% | 13,0% |

- O gargalo nº 1 é o **lucro**, e não a frequência nem o acerto: em mais da metade das janelas que operam, o lucro fica abaixo de 4%.
- Mesmo sem exigir acerto, no máximo ~28% das janelas de calibração passam de 4% em qualquer configuração testada.

## Rodada 5 (T-087): queda 24 h funda, alvo fixo grande, trailing muito largo

**Hipóteses**
- **H7:** o diagnóstico mostra que quedas 24 h mais fundas acertam mais. Teste: `chg24_max` −3 / −4,5, com e sem gate.
- **H8:** como o gargalo é o lucro por janela, um único trade bom de +4–5% fecha a meta. Teste: alvo fixo grande de 4–5% (com `trail_act` = alvo, para o aprovador julgar a compra contra o mesmo alvo) e stop largo de 8–12%, porque as compras certas chegam a cair ~−2–3% antes.
- **H9:** limit −0,6% (sim-002) com trailing largo.
- **H10:** trailing 6/2 com `max_hold` de 72 h.
- **H11:** trailing 8/3.

**Resultado** (`calibracao-rodada5.csv`)

| Bloco | Calib. aprovadas | Calib. lucro ≥ 4% | Calib. sem trade | Valid. aprovadas |
|---|---|---|---|---|
| **H8 TP 5% + stop 8–12%** | **24,7%** | 29,8% | 34,4% | 15,9% |
| H11 trailing 8/3 + stop 8–12% | 23,3% | 24,7% | 47,4% | 14,3% |
| H7 queda −3% + trailing 6/2 | 19,5% | 28,4% | 20,0% | 7,9% |
| H7 queda −3% + gate none + trailing 6/2 | 17,7% | 33,5% | 0,5% | 23,8% |
| H11 trailing 8/3 + gate none | 14,4% | 25,1% | 14,9% | **27,0%** |
| H9 trailing 6/2 + gate none + limit | 16,7% | 31,6% | 3,7% | 11,1% |
| H8 TP 4% + stop 8–12% | 11,2% | 19,5% | 32,1% | 6,3% |
| H7 queda −3% (sozinha) | 3,7% | 17,2% | 17,2% | 0,0% |
| H10 trailing 6/2 + hold 72 h | 7,4% | 19,1% | 15,3% | 4,8% |
| base | 8,4% | 20,5% | 16,7% | 6,3% |

**Conclusões**
- **H8 (um trade grande fecha a janela) é a melhor da calibração até aqui (24,7%).** A janela vira aposta binária: TP de 5% ou nada. Na validação cai para 15,9%.
- H7 sozinha piora: menos trades. Combinada com gate off, dá o maior % de janelas com lucro ≥ 4% (33,5%), mas a venda reprova.
- Nenhum bloco passa de ~1/3 das janelas com lucro ≥ 4%, mesmo sem exigir acerto.

**Diagnóstico 3: as janelas boas dependem do mercado DURANTE a janela, que é informação futura**
- Para a H8 (TP 5% + stop 10%):
  - janelas em que o BTC subiu > 5% nos 10 dias: **46% aprovadas**;
  - BTC entre −4% e 0: **9%**;
  - BTC caindo > 4%: **11%**.
- Já o retrospecto dos 30 dias **anteriores** à janela, que é o que um parafuso consegue ver, separa pouco: 9% a 32%.
- Ou seja, a estratégia só fecha 4% quando o mercado inteiro sobe no período. Nenhum filtro de entrada atual prevê isso. A régua de 70% exigiria acertar o regime futuro em 7 de cada 10 janelas.

## Rodada 6 (T-088): família "alvo grande" × regime × stop

**Hipótese:** H8 foi a melhor. Testar saltos de alvo (5/6/8%), de stop (10–20%, até "sem stop" com disaster de 20%), de gate e de hold, e a família com Porteiro permissivo ou de capitulação.

**Resultado** (`calibracao-rodada6.csv`)

| Bloco | Calib. aprovadas | Calib. lucro ≥ 4% | Calib. sem trade | Valid. aprovadas |
|---|---|---|---|---|
| H16 TP 5% + stop 10% + capitulação | **26,0%** | 31,6% | 28,8% | 12,7% |
| H13 TP 6% + stop 10–12% | 25,6% | 27,9% | 40,5% | 15,9% |
| H13 TP 5% sem stop (disaster 20%) | 25,1% | 28,8% | 57,7% | 17,5% |
| H8 TP 5% + stop 10% | 24,7% | 29,8% | 34,4% | 15,9% |
| H12 TP 5% + stop 10% + gate none | 19,5% | 30,2% | 14,4% | **30,2%** |
| H12 … gate both | 19,1% | 24,2% | 48,8% | 12,7% |
| H15 trailing 5/2 + stop 10% | 16,3% | 22,3% | 37,7% | 9,5% |
| H13 TP 8% + stop 15% | 14,4% | 16,3% | 57,2% | 15,9% |
| H14 TP 5% + hold 120 h | 13,0% | 23,3% | 15,8% | 9,5% |
| H12 … gate btc | 12,1% | 18,6% | 47,9% | 15,9% |

**Conclusões**
- A família estabiliza em **~25% na calibração**: aumentar o alvo, alargar o stop ou endurecer a entrada só troca frequência por qualidade.
- Desligar o gate dobra a validação (30%), mas na calibração fica em 19,5% e 23% das janelas têm drawdown > 15%: as facas do bear entram.
- Pela regra, a validação não serve para escolher. A rodada 7 ataca o problema que a calibração aponta: **com o gate off, como evitar as facas?**

## Rodada 7: alvo grande + gate off + filtro de faca caindo (saltos)

**Hipótese:** com o gate off a frequência resolve o "sem trade", e as perdas vêm de comprar em tendência de baixa forte. Os filtros existentes que medem isso são:
- veto ADX 4h > 25/30 com DI− dominante;
- confirmação "fechamento > EMA9" em até 4 velas;
- RSI(2) virando;
- capitulação (ATR×3, EMA −2,5);
- limite de 1 trade por dia.

Também testo a mesma confirmação ou o veto ADX com o gate do ativo ligado.

**Resultado da rodada 7** (`calibracao-rodada7.csv`; régua final = lucro ≥ 4%)

| Bloco | Calib. aprovadas | Calib. sem trade | Calib. DD > 15% | Valid. aprovadas | Valid. sem trade |
|---|---|---|---|---|---|
| **gate none + capitulação + TP 5% + stop 8–12%** | **37,2%** | 2,8% | 30,7% | **38,1%** | 23,8% |
| … + veto ADX 30 | 35,3% | 5,1% | 27,9% | 38,1% | 23,8% |
| gate none + TP 5% + veto ADX 25 | 33,5% | 18,1% | 19,1% | 30,2% | 23,8% |
| gate none + TP 5% + RSI(2) virando | 33,5% | 12,6% | 21,4% | 30,2% | 33,3% |
| gate none + TP 5% + 1 trade/dia | 31,2% | 14,0% | 18,6% | 36,5% | 28,6% |
| TP 5% + stop 10% (gate do ativo) | 29,8% | 34,4% | 13,5% | 17,5% | 60,3% |

**Conclusões**
- Com o gate off, os filtros de faca caindo que mais ajudam são a capitulação (ATR×3, EMA −2,5) e o veto ADX. Eles sobem a calibração para 35–37%.
- O custo é o drawdown: em ~30% das janelas o DD passa de 15%.
- Mesmo com o gate off, 24% das janelas de validação não têm trade. A posição fica presa esperando o alvo de 5% ou o stop de 10%, e o capital fica parado. Essa é a próxima hipótese.

## Rodada 8: núcleo C (gate none + capitulação + TP 5% + stop 8–12%) × reciclagem de capital, stop, alvo

**Hipóteses (diagnóstico da rodada 7)**
- **H20:** trades presos travam o capital. Testes: `max_hold` de 48/96 h e time-stop de 24 h quando não andou +1%.
- **H21:** as compras certas do núcleo caem bastante antes de subir. Testes: stop 12–15% e "sem stop" (disaster de 20%).
- **H22:** alvo. Um trade só aprova a janela com alvo líquido ≥ 4%, então o mínimo útil é TP ≈ 4,5%. Testes: 4,5, 6 e 8%.
- **H23:** entrada ainda mais seletiva (ATR×4/EMA −3,5, queda 24 h ≤ −3%) ou 1 trade por dia.
- **H24:** saída trailing 5/2 ou parcial (50% em +5% e o resto em trailing 8/2) em vez de TP fixo.

**Resultado da rodada 8** (`calibracao-rodada8.csv`)

| Bloco | Calib. aprovadas | Calib. sem trade | Calib. DD > 15% | Acerto compra | Valid. aprovadas | Valid. sem trade |
|---|---|---|---|---|---|---|
| **C + "sem stop" (stop 19–19,5%, disaster 20%)** | **43,3%** | 25,6% | 35,8% | 92,7% | **39,7%** | 39,7% |
| C + stop 12–15% | 40,5% | 7,4% | 31,6% | 84,2% | 23,8% | 44,4% |
| C + TP 6% | 37,2% | 7,0% | 26,5% | 71,4% | 31,7% | 27,0% |
| C + queda 24 h ≤ −3% | 37,2% | 4,2% | 30,2% | 76,3% | 39,7% | 17,5% |
| C (núcleo) | 37,2% | 2,8% | 30,7% | 75,0% | 38,1% | 23,8% |
| C sem stop + hold 96 h | 35,8% | 0,0% | 27,0% | 93,9% | 33,3% | 0,0% |
| C + 1 trade/dia | 35,3% | 3,7% | 19,5% | 77,0% | 31,7% | 22,2% |
| C + time-stop 24 h | 34,9% | 2,3% | 25,1% | 72,5% | 23,8% | 22,2% |
| C + TP 4,5% | 35,3% | 2,3% | 30,7% | 75,5% | 31,7% | 14,3% |
| C + parcial 50% em 5% + trailing 8/2 | 34,0% | 6,5% | 25,1% | 46,4% | 17,5% | 22,2% |
| C + TP 8% + stop 15% | 32,1% | 21,4% | 23,7% | 73,9% | 11,1% | 61,9% |

**Conclusões**
- **H21 confirmada na calibração:** tirar o stop de verdade (só um disaster de 20%) sobe para 43,3%, porque 93% das compras de capitulação acabam batendo +5%.
- O preço é o risco: 36% das janelas têm drawdown > 15%, e uma janela ruim pode levar −20%.
- **H20 (reciclar com hold ou time-stop) refutada:** sair antes realiza perdas que o tempo recuperaria.
- **H22/H23/H24:** neutras ou piores.
- Agora o limite é outro: com sem stop, 26% das janelas de calibração e 40% das de validação ficam sem trade, porque a única posição fica presa.

## Rodada 9: núcleo S (C sem stop)

**Hipóteses**
- **H25:** um alvo menor (3–3,5%) gira mais vezes. Dois acertos de 3% também fecham 4%.
- **H26:** com o stop fora, a seletividade passa a decidir. Testes: ADX 30, capitulação mais forte, queda 24 h ≤ −3%, gate do ativo.
- **H27:** hold de 7–10 dias para destravar.
- **H28:** disaster de 15% ou de 25%.
- **H29:** saída em trailing 5/1,5 em vez de TP fixo, e alvo de 3% com capitulação forte.

**Resultado da rodada 9, antes da correção de marcação:**
- Calibração em platô de ~42–44%: disaster 25%, hold 240 h, queda ≤ −3% e ADX 30 ficaram todos em torno do núcleo S (43,3%).
- O alvo de 3% piora (34,9%).
- A capitulação forte cai para 39,1% na calibração, mas tem a maior validação da rodada (46%). Não pode ser escolhida pela validação.

## Reavaliação de todas as rodadas com marcação a mercado no fim da janela (`reavaliar --rodadas 1–9`)
O diagnóstico da rodada 9 mostrou que a régua usava o resultado FINAL de trades que ainda estavam abertos no fim da janela. Isso favorecia "sem stop" e hold longo. Corrigido (ver "Aproximações"). Números corrigidos:

| Combinação | Calib. aprovadas | Calib. DD > 15% | Calib. pior janela | Valid. aprovadas | Valid. pior janela |
|---|---|---|---|---|---|
| **S + hold 168 h** (gate none, capitulação, TP 5%, disaster 20%) | **37,2%** | 28,8% | −44,4% | 30,2% | −17,4% |
| C + 1 trade/dia | 32,6% | 19,1% | −36,1% | 22,2% | −19,3% |
| S + hold 240 h | 34,9% | 30,2% | −44,4% | 23,8% | −17,3% |
| C + queda 24 h ≤ −3% | 33,0% | 30,2% | −37,2% | 31,7% | −18,5% |
| C (núcleo, stop 8–12%) | 33,0% | 30,7% | −37,2% | 27,0% | −18,5% |
| base (atual) | 18,1% | 11,2% | −21,2% | 6,3% | −15,9% |

- A melhor validação de todas as 1.853 combinações, já corrigida, é **36,5%**.
- O "sem stop" puro caiu de 43,3% para ~30%, porque a melhora vinha do resultado futuro.

**Diagnóstico 4: por que as janelas reprovam, já corrigido (calibração)**

| Configuração | Sem entrada (posição presa) | Sem sinal | **Aberto no prejuízo no fim** | Fechados com < 4% | Aprovada |
|---|---|---|---|---|---|
| S (sem stop) | 21,4% | 4,2% | **40,9%** | 7,9% | 25,6% |
| S + hold 168 h | 0,0% | 0,9% | **46,5%** | 15,3% | 37,2% |
| C (stop 8–12%) | 0,5% | 2,3% | **36,3%** | 27,9% | 33,0% |
| C + 1/dia | 0,9% | 2,8% | 27,0% | 36,7% | 32,6% |

- O motivo nº 1 é **comprar e chegar ao fim da janela no prejuízo**: a faca continua caindo por dias.
- A estratégia compra cedo demais dentro da capitulação.

## Rodada 10: núcleo S168 (S + hold 168 h) × preço de entrada mais fundo, frequência, saída AVWAP, gates e confirmações
**Hipóteses**
- **H30:** comprar mais fundo. Testes: limit −1,5% válida por 2 h e −3% válida por 4 h, para pegar o pavio. O MAE das erradas é −8%.
- **H31:** sem exigir Bollinger, ou sem Bollinger e sem volume, para ganhar frequência. A capitulação (ATR×3, EMA −2,5) já garante a esticada.
- **H32:** alvo AVWAP com teto de 6% e piso de 4,5%.
- **H33:** gate BTC ou do ativo, e veto ADX 30, com o núcleo S168.
- **H34:** confirmação de virada (EMA9 em 4 velas, rompimento em 8) para não comprar a faca no meio da queda, que é o diagnóstico 4.

**Resultado da rodada 10** (`calibracao-rodada10.csv`)

| Bloco | Calib. aprovadas | Calib. sem trade | Calib. pior janela | Valid. aprovadas |
|---|---|---|---|---|
| S168 (núcleo) | **37,2%** | 0,9% | −44,4% | 30,2% |
| H31 sem Bollinger | 36,7% | 0,9% | −45,1% | 30,2% |
| H31 sem Bollinger e sem volume | 36,3% | 0,5% | −35,1% | 28,6% |
| H32 alvo AVWAP (teto 6%) | 35,3% | 0,5% | −44,6% | 19,0% |
| H30 limit −1,5% ×8 | 34,0% | 15,3% | −45,1% | 34,9% |
| H30 limit −1,5% ×8 + TP 4,5% | 33,0% | 14,9% | −49,4% | 44,4% |
| H30 limit −3% ×16 | 33,5% | 25,6% | −34,8% | 23,8% |
| H34 rompimento em 8 velas | 32,1% | 0,9% | −30,1% | 28,6% |
| H34 EMA9 em 4 velas | 32,6% | 2,3% | −32,1% | 23,8% |
| H33 ADX 30 | 31,2% | 2,8% | −50,1% | 28,6% |
| H33 gate do ativo | 26,5% | 24,7% | −34,5% | 19,0% |
| H33 gate BTC | 20,5% | 38,1% | −44,4% | 19,0% |

**Conclusões**
- **Todas as hipóteses da rodada 10 foram refutadas na calibração.** Nenhuma bate o núcleo S168 (37,2%).
- A entrada mais funda (H30) e a confirmação de virada (H34) cortam a pior janela (de −44% para −30/−35%), mas também cortam as janelas boas.
- A validação de 44,4% da limit −1,5% + TP 4,5% não pode ser escolhida: ela é pior no IS.
- O teto da família continua em ~37% na calibração.

## Rodada 11: busca AMPLA aleatória no espaço estrutural (1.500 combinações, `calibracao-rodada11.csv`)
**Hipótese H35:** o teto de ~37% talvez seja só da região que explorei. Sorteei 1.500 combinações em todo o espaço de parafusos existentes:
- gate e ADX;
- saída trailing ou fixa, alvo de 3–8%;
- stop de 4 a 19,5%;
- hold;
- limite diário;
- confirmação;
- entrada limit;
- Bollinger ligado ou desligado.

**Resultado**
- Melhor calibração: **33,5%** (R11-0821), abaixo do núcleo S168 (37,2%).
- Melhor validação: 44,4% (não selecionável).
- O top-30 da calibração converge para a mesma região das hipóteses:
  - gate `none` (27 de 30);
  - alvo de 4,5–6%;
  - stop largo (15–19,5% em 18 de 30);
  - hold de 96–240 h;
  - 1–2 trades por dia;
  - capitulação (EMA21 ≤ −2,5% na mediana).

**Conclusão:** H35 refutada. A busca cega não acha nada melhor que a região derivada do diagnóstico. O teto para esta estratégia, com os parafusos existentes, é de **~37% das janelas** na calibração.


## Rodada 12 (T-082): combinação das hipóteses confirmadas
Núcleo S168 combinado com 1 ou 2 trades por dia, stop de 15%, Bollinger desligado, queda 24 h ≤ −3% e TP de 6% (`calibracao-rodada12.csv`).

| Bloco | Calib. aprovadas | Calib. DD > 15% | Calib. pior janela | Valid. aprovadas | Valid. pior janela |
|---|---|---|---|---|---|
| **K1 S168 + 1 trade/dia** | **37,7%** | 27,4% | −31,5% | 33,3% | −19,1% |
| K6 S168 + queda ≤ −3% + 1/dia | 37,7% | 27,4% | −31,5% | 38,1% | −19,1% |
| K5 S168 sem Bollinger + 1/dia | 37,2% | 27,0% | −31,5% | 31,7% | −19,1% |
| S168 (núcleo) | 37,2% | 28,8% | −44,4% | 30,2% | −17,4% |
| K4 S168 + stop 15% + 1/dia | 34,0% | 19,1% | −27,5% | 34,9% | −27,5% |
| base (atual) | 18,1% | 11,2% | −21,2% | 6,3% | −15,9% |

- **K1 e K6 empatam na calibração:** números idênticos, porque o filtro de queda quase não muda os trades do IS.
- Escolhi **K1 por parcimônia**: um parafuso a menos. Não usei a validação para desempatar.

## Teste de latência e de slippage (`calibracao-latencia.csv`)

| Combinação | intrabar (calib / valid) | check=close | slippage 0,2% | close + slippage 0,2% |
|---|---|---|---|---|
| base (atual) | 18,1 / 6,3 | 18,1 / 3,2 | 10,7 / 1,6 | 13,5 / 0,0 |
| **K1** | **37,7 / 33,3** | 34,0 / 31,7 | 34,0 / 27,0 | 32,6 / 28,6 |
| K6 | 37,7 / 38,1 | 34,9 / 31,7 | 34,4 / 31,7 | 33,5 / 28,6 |
| K5 | 37,2 / 31,7 | 33,5 / 28,6 | 33,5 / 27,0 | 31,6 / 27,0 |
| S168 | 37,2 / 30,2 | 32,6 / 25,4 | 34,4 / 28,6 | 31,2 / 23,8 |
| K4 (stop 15%) | 34,0 / 34,9 | 31,2 / 30,2 | 31,2 / 27,0 | 30,2 / 27,0 |

**A família não desaba com latência** (perde 3–5 p.p.), porque não depende de stop apertado. Nenhuma chega perto de 70% em nenhum cenário.

## Top-5 pela calibração (régua final, marcação a mercado) × validação

| # | Combinação | Calib. aprovadas | Valid. aprovadas | Valid. @close | Calib. pior janela | Veredito |
|---|---|---|---|---|---|---|
| 1 | K1 S168 + 1/dia | 37,7% | 33,3% | 31,7% | −31,5% | FALHOU |
| 2 | K6 S168 + queda ≤ −3% + 1/dia | 37,7% | 38,1% | 31,7% | −31,5% | FALHOU |
| 3 | K5 S168 sem Bollinger + 1/dia | 37,2% | 31,7% | 28,6% | −31,5% | FALHOU |
| 4 | S168 (núcleo) | 37,2% | 30,2% | 25,4% | −44,4% | FALHOU |
| 5 | H31 S168 sem Bollinger | 36,7% | 30,2% | — | −45,1% | FALHOU |

## Parâmetros da melhor combinação pela calibração (NÃO aprovada; preset só para conferência no aprovador)
Overrides sobre o preset `atual`:

```python
{"exit_mode": "fixed", "tp_pct": 5.0, "trail_act": 5.0, "gate_sma200": "none", "atr_mult": 3.0, "ema_dist_max": -2.5,
 "stop_lo": 19.0, "stop_hi": 19.5, "btc_stop_lo": 19.0, "btc_stop_hi": 19.5, "stop_mult": 10.0, "disaster": 20.0,
 "max_hold_h": 168.0, "max_daily_trades": 1}
```

O `Params` completo está em `calibracao-vencedora.json`.

**Risco medido (o Micael pediu o número na mão)**

| Segmento | Janelas com DD > 15% | DD máximo numa janela | Pior janela | Melhor janela | Janelas negativas |
|---|---|---|---|---|---|
| Calibração | 27,4% | 34,5% | **−31,5%** | +31,2% | 47,9% |
| Validação | 9,5% | 22,6% | −19,1% | +19,9% | 41,3% |

- Na prática a estratégia vira uma aposta: compra a capitulação, espera até 7 dias por +5% e não tem stop real (disaster de 20%).
- O acerto de compra é de 97–100%: quase toda compra chega a +5% em algum momento.
- Mas em ~48% das janelas o trade termina a janela no prejuízo.

## Conclusão (honesta)
1. **Nenhuma combinação de parafusos da estratégia atual atinge a régua (≥ 70% das janelas de validação com ≥ 4% em 10 dias).**
   - O teto medido na calibração é de **~37–38%**, alcançado tanto pelas hipóteses derivadas do diagnóstico como pela busca cega de 1.500 combinações.
   - Na validação o máximo selecionável é **33–38%**, e o máximo absoluto, 44%.
2. **A melhora existe e é grande em relação ao baseline** (de 18% para 38% na calibração; de 6% para 33% na validação). Ela veio de quatro mudanças de regime:
   - desligar o gate SMA200: frequência;
   - comprar só capitulação (ATR×3, EMA21 −2,5%);
   - trocar o trailing curto por um alvo fixo de 5%, o mínimo para um único trade fechar a janela;
   - tirar o stop real e trocar por um disaster de 20% mais hold de 7 dias.
3. **O que impede de passar de ~38%** (diagnósticos 3 e 4):
   - as janelas boas são as em que o mercado sobe DURANTE a janela, o que é informação futura;
   - em ~45% das janelas a compra de capitulação termina a janela no prejuízo, porque a faca segue caindo por dias;
   - nenhum parafuso existente prevê isso: confirmação de virada, ADX, gates e entrada mais funda foram todos testados e refutados.
4. **Para chegar a 70% é preciso mudar a tese** (lógica nova, fora do escopo desta task), ou rever a meta. Um caminho seria ter várias posições simultâneas em vez de all-in numa moeda só, para não depender de um único trade por janela.
5. **Encerrei o loop às 00:50**, antes do limite de 05:00.
   - As rodadas 10–12 não moveram o teto (37,2 → 37,7%), e a busca ampla (rodada 11) confirmou o platô.
   - Continuar seria refino de 0,1 em volta do mesmo ponto, que o Micael pediu para não fazer.
   - **Nenhuma estratégia foi salva em `simulation/estrategias/`**, porque nenhuma chegou a ≥ 70% na validação.


## Prova fresca por janela (`calibrador fresco`, `calibracao-fresco.csv`)
- **O que o orquestrador achou no aprovador:** S168 aprovou **9/40 = 22%** (cada janela de 10 dias rodada do zero com 11 US$, 40 janelas com passo de 5 dias, ~mai–nov/2026). No calibrador fatiado o mesmo S168 marcava ~30% na validação. O run global fatiado infla o resultado, porque herda posição, limite diário e cooldown da janela anterior.
- **O que mudei:** o modo `fresco` roda `engine.run` NOVO em cada janela, igual ao aprovador: saldo de 11 US$, veto de 5,10 US$, retorno = `metrics` dos trades permitidos.
- **Cobertura:** rodei o top-12 da calibração fatiada de todas as rodadas, sem duplicatas (assinatura = % calib, % valid e nº de trades). O ranking final usa a **calibração fresca**; a validação fresca só é reportada.

| # | Combinação | **Calib. fresca** | Valid. fresca | Calib. fatiada | Pior janela fresca (calib / valid) |
|---|---|---|---|---|---|
| 1 | H32 S168 + alvo AVWAP (teto 6%, piso 4,5%) | **35,3%** | 27,0% | 35,3% | −40,8% / −23,5% |
| 2 | H30 S168 + limit −3% ×16 | 34,4% | 28,6% | 33,5% | −50,7% / −17,2% |
| 3 | S168 (núcleo) | 34,0% | 30,2% | 37,2% | −40,0% / −20,6% |
| 4 | H31 S168 sem Bollinger | 34,0% | 30,2% | 36,7% | −43,0% / −20,6% |
| 5 | K2 S168 + 2/dia | 34,0% | 30,2% | 36,7% | −40,0% / −20,6% |
| 6 | K3 S168 + stop 15% | 33,5% | 30,2% | 35,3% | −38,9% / −20,6% |
| 7 | K1 S168 + 1/dia | 33,0% | 30,2% | 37,7% | −34,5% / −20,6% |
| 8 | K6 S168 + queda ≤ −3% + 1/dia | 32,6% | 34,9% | 37,7% | −34,5% / −20,6% |
| 12 | K8 C + 1/dia + hold 168 h | 29,3% | 30,2% | 32,6% | −36,1% / −23,1% |

**Leitura**
- **Com o run fresco, a calibração cai 0–5 p.p.** e o top-12 fica empatado em ~33–35%. As diferenças entre essas combinações estão dentro do ruído: 1 p.p. = 2 janelas.
- **Diferença entre a minha validação fresca (~30%) e o aprovador (22%) para o S168:**
  - o conjunto de janelas é outro: aqui 62 janelas com passo de 3 dias a partir de 30/04; no aprovador, 40 com passo de 5 dias recuando de 12/11;
  - nenhum dos dois marca a mercado o trade aberto no fim da janela (engine e aprovador deixam o trade correr até sair).
  - Tomando o pior dos dois, a família S168 fica em **22–30% na validação**.
- **Escolha formal pela calibração fresca: H32** (35,3%). A vantagem sobre S168, K1 e K2 (33–34%) não é significativa.
- **Por parcimônia e risco, a recomendação para conferência continua K1** (pior janela de calibração −34,5% contra −40,8% da H32). Os dois estão em `calibracao-vencedora.json` e no relatório, e **nenhum é vencedor**.
- **Resposta direta, depois da prova fresca:**
  - nenhuma combinação chega perto de 70%;
  - o melhor número honesto é **~34–35% na calibração e ~27–35% na validação**;
  - faltam **~35–43 p.p.** para a meta.
