# E11 / T-141: rotação por momentum entre moedas (ag-momentum)

> Relatório final do worker (13/12/2026, 02:24–03:10). Calibração: 145 variantes; congeladas às 02:57:38; validação
> rodada uma vez, sem reajuste.

## Resumo (3 linhas)
- **NÃO PASSA.** A melhor congelada (A: top-1 por retorno de 48 h, a cada 4 h, só com BTC > EMA20 diária, piso 9) faz
  na validação V1+V2 (1.823 janelas): **toca 13 em 28,7% ± 5,3** (14: 18,5%; 15: 13,1%), **esperado com trava
  10,85 ± 0,18**, P(final < 9) 2,9%. No recorte ≥ 2026-05-01 (513): 26,3%, 10,79, 2,5%. Segurar a cesta: 27,8% / 10,86.
- Nenhuma das 145 variantes passou nem na calibração (máx. 44,9% de toque; máx. 11,41 de esperado). A vantagem da
  calibração (sem trava: 11 → 12,01 em média) **some fora da amostra** (10,68): o momentum não prevê a moeda forte.
- Fronteira honesta: dá para trocar esperado por toque (C: 35–37% de toque, 0% abaixo de 9, esperado 10,9), mas
  esperado > 11,0 com toque > 30% não aparece fora da amostra. Critério (toque ≥ 50%, esperado ≥ 11,5, P(<9) ≤ 5%)
  exige vantagem real de ~+4,5% por janela, que esta família não tem.

## Protocolo (seguido à risca, `e11-plano.md`)
- Dados 1h de `data/sim`, `data/sim2`, `data/sim3` (2024-07-01 a 2026-11-11) + velas 1d (desde 2023-06) só para as
  médias do regime (dias completos).
- Janela: começa todo dia 00:00 UTC desde 2024-07-15, 25 dias, 11 USDT. Calibração = `sim`, janelas que terminam
  ≤ 2026-04-30 (630). V1 = `sim`, começam ≥ 2026-05-01 (171). V2 = `sim2` e `sim3` inteiros (826 cada, incluindo as
  25 que cruzam o corte) + recorte ≥ 2026-05-01 (171 cada).
- Execução: decisão na vela 1h FECHADA, ordem na abertura da seguinte; taxa 0,1% + slippage 0,05% por lado; 99% do
  saldo por entrada; compra mínima 5 USDT; spot, sem alavancagem/short.
- Stop intravela no pior caso (O→L→H→C): stop testado na abertura e na mínima antes da máxima; se o stop dispara, a
  meta daquela vela não conta (só a venda realizada ≥ M). Meta: a máxima passa o preço-alvo com folga de 0,05%;
  vende em max(abertura, alvo) e para (trava).
- Métricas como em `objetivo_25d` (mesma conta de janelas, toque, trava, erro-padrão por 25 deslocamentos de
  janelas que não se sobrepõem).

## Sanidade do simulador (`python -m simulation.pesquisa.momentum sanidade`, `e11-momentum-sanidade.csv`)

| Referência | Universo/segmento | Toca 13 aqui | Relatado (objetivo-25d-001) | Esperado c/ trava 13 |
|---|---|---:|---:|---:|
| segurar a cesta (fórmula) | orig calibração | 23,2% | 23,2% | 10,85 |
| segurar a cesta (fórmula) | orig validação | 21,6% | 21,6% | 10,89 |
| segurar a cesta (fórmula) | sim2 validação | 35,1% | 35,1% | 11,11 |
| segurar a cesta (fórmula) | sim3 validação | 28,7% | 28,7% | 11,21 |
| segurar a cesta (fórmula), 3 universos | validação | 28,5% | 28,5% | 11,07 |
| cesta rodando PELO simulador (compra na abertura, toque no close) | orig valid / sim2 / sim3 | 21,6 / 35,1 / 28,7% | idem | 10,88 / 11,08 / 11,19 |
| cesta pelo simulador, toque pela máxima (regra usada nas estratégias) | orig valid / sim2 / sim3 | 22,2 / 36,3 / 31,0% | — | — |
| ficar em USDT | todos | 0% | 0% | **11,00** |

Diferença máxima entre o simulador e o relatado: 0,0 p.p. (toque pela máxima soma +0,6 a +3,5 p.p., efeito de
medir a máxima intra-hora em vez do close; é a convenção do `objetivo_25d`, que mede pela máxima de 15m).

Testes (`tests/test_pesquisa_momentum.py`, 10 passando):
- sinais na hora t idênticos com os dados truncados em t (3 conjuntos de parâmetros × 3 datas);
- bagunçar todos os preços (1h e 1d, moedas e BTC) depois de um instante T não muda nenhuma decisão/ordem anterior a T
  (e muda as posteriores: o teste não é vazio);
- ficar em USDT = 11,00 em todas as 630 janelas; comprar e segurar bate com a conta fechada (1e-12);
- vela que fura o stop e passaria a meta: o stop ganha e a meta não conta; sem stop, vende exatamente na meta.

## Grid de calibração
Orçamento: 145 variantes em 4 rodadas (todas registradas). Só universo `sim`, 630 janelas que terminam ≤ 2026-04-30.

### Rodada 1 (42 variantes; `e11-momentum-calibracao-rodada1.csv`): sinal × frequência × regime
Top-1, sem trailing, histerese 2 (mantém enquanto estiver entre as 2 primeiras), compra só com momentum > 0.
L = retorno de 1/3/7/14 dias; H = reavalia a cada 4/12/24 h; regime: nenhum, BTC > EMA20 diária, ≥ 50% das moedas
acima da própria EMA20 diária ("breadth"); + 6 com retorno ÷ volatilidade (voladj). Calibração `sim`, 630 janelas.

| Variante (melhores) | Toca 13 | 14 | 15 | Esperado c/ trava 13 | P(<9) c/ trava | Sem trava médio | Trades | % em USDT | Ganho/trade |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| L1 H12 sem regime | **43,8%** | 30,3% | 16,7% | 11,03 | 21,6% | 11,28 | 22,2 | 23% | +0,03% |
| L14 H4 sem regime | 43,7% | 31,3% | 21,4% | 11,02 | 20,6% | 11,84 | 7,4 | 25% | +0,77% |
| L1 H12 BTC | 40,3% | 26,8% | 17,0% | 11,19 | 14,0% | 11,65 | 12,7 | 55% | +0,33% |
| L14 H4 BTC | 36,2% | 24,1% | 14,4% | 11,14 | 7,8% | **12,06** | 6,0 | 51% | +1,25% |
| L14 H24 breadth | 35,2% | 24,0% | 16,2% | 11,18 | 8,1% | 11,60 | 2,8 | 60% | +1,67% |
| L1 H12 breadth | 34,3% | 21,4% | 14,9% | 11,27 | 4,3% | 11,55 | 10,5 | 63% | +0,34% |
| L1 H4 breadth | 33,2% | 19,7% | 12,2% | **11,33** | **3,2%** | 11,34 | 16,2 | 63% | +0,23% |
| ref. segurar a cesta | 23,2% | 11,4% | 9,5% | 10,85 | 13,7% | 11,07 | — | 0% | — |

Leitura:
- Concentrar na mais forte **quase dobra o toque** em relação à cesta (23% → 38–44%), mas **sem regime o esperado com
  trava fica em ~11,0 e 1 em cada 5 janelas termina abaixo de 9**: é volatilidade comprada, não vantagem.
- O regime (BTC ou breadth) corta a cauda (P(<9) de ~21% para 3–15%) e sobe o esperado para 11,1–11,3, ao custo de
  4–10 p.p. de toque. Breadth corta mais risco que BTC.
- Momentum de 14 d tem o maior ganho por trade (+0,8% a +1,7%) e o maior saldo sem trava (até 12,06): há tendência
  que paga. **A trava em 13 corta essa cauda direita** (o esperado com trava cai de 12,06 para 11,14).
- 3 e 7 dias são os piores horizontes; voladj não ajuda.

### A conta que limita tudo (jogo justo com trava)
Com trava em 13, o esperado é E = 13·p + f·(1 − p), onde p = fração que toca e f = saldo médio das que não tocam.
- O critério (p ≥ 50%, E ≥ 11,5) exige **f ≥ 10,0** com p = 50%: as janelas que falham podem perder no máximo ~9% em
  média.
- Sem vantagem real (preço sem deriva, custo zero), E ≈ 11,00 para QUALQUER regra de parada (teorema da parada
  opcional). Aí, com piso em 9,5 o toque máximo é (11 − 9,5)/(13 − 9,5) = **43%**; com piso em 9, **50%**, e o
  esperado continua 11,0. **Passar no critério exige uma vantagem de ~+4,5% por janela de 25 dias, sustentada fora
  da amostra.** Escolher melhor a moeda (momentum) só ajuda se o momentum prever retorno; volatilidade sozinha só
  troca esperado por toque.

### Rodada 2 (48 variantes; `e11-momentum-calibracao-rodada2.csv`): saídas, histerese, piso, regime
Sobre L1 H12, L14 H4, L14 H24 e L1 H4: trailing por ATR diário (máxima desde a entrada − k × média de 14 d da
amplitude de 24 h; k = 2/3/5), piso de perda da janela (vende tudo e para se a equity < 9,5 ou 9), histerese
(keep 1/3), 2 posições de ~5,4, filtro por moeda (acima da EMA20 diária), regime BTC com EMA 10/50, breadth 0,4/0,6 e
breadth com EMA50.

| Variante (melhores) | Toca 13 | 14 | 15 | Esperado c/ trava 13 | P(<9) c/ trava | Sem trava médio | Trades | % USDT | Ganho/trade |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| L14 H4 sem regime, piso 9 | **42,9%** | 31,1% | 21,3% | 11,04 | 3,8% | 11,81 | 5,9 | 37% | +0,93% |
| L14 H4 sem regime, piso 9,5 | 39,8% | 30,0% | 21,0% | 11,05 | **0,0%** | 11,82 | 5,1 | 45% | +1,13% |
| L1 H12 BTC, piso 9,5 | 39,0% | 25,6% | 15,7% | 11,22 | 0,0% | 11,57 | 10,8 | 62% | +0,35% |
| L1 H12 breadth ≥ 0,4 | 36,8% | 23,3% | 15,7% | **11,34** | 4,4% | 11,63 | 11,3 | 59% | +0,40% |
| L14 H4 breadth ≥ 0,4 | 34,8% | 27,8% | 14,0% | 11,25 | 7,0% | 11,85 | 5,7 | 56% | +1,12% |
| L14 H4 breadth EMA50 | 28,9% | 20,8% | 12,4% | 11,28 | 4,3% | 11,96 | 3,4 | 64% | +2,23% |

Leitura:
- **Piso de perda é a alavanca de risco**: P(<9) vai a 0% perdendo só 1–4 p.p. de toque. O esperado não muda
  (11,05 → 11,05): o piso só troca a forma da perda.
- **Trailing por ATR quase não muda nada** (k = 3 e 5 ≈ sem trailing; k = 2 piora 1–3 p.p.): numa janela de 25 d
  o que decide é a rotação/regime, não o stop.
- **2 posições pioram** (toque 26–33%): diluir é o oposto do que a meta pede.
- Histerese 2 (padrão) é melhor que 1 (gira demais) e que 3 (segura perdedora).
- Fronteira até aqui: ~40% de toque com esperado ~11,05 (sem regime + piso) ou ~37% com esperado ~11,3 (regime).
  Ninguém passa de 11,35 de esperado: exatamente o que a conta do jogo justo prevê.

### Rodada 3 (40 variantes; `e11-momentum-calibracao-rodada3.csv`): piso × regimes, aperto perto da meta, L = 2/10 d, momentum mínimo, regime duplo
| Variante (melhores) | Toca 13 | Esperado c/ trava 13 | P(<9) c/ trava | Sem trava médio | Trades | % USDT |
|---|---:|---:|---:|---:|---:|---:|
| L2 H4 sem regime | **44,9%** | 10,88 | 27,0% | 11,31 | 24,7 | 23% |
| L2 H4 BTC | 42,9% | 11,34 | 7,9% | 12,01 | 14,7 | 54% |
| L1 H12 BTC, piso 9 | 39,8% | 11,22 | 2,7% | 11,63 | 11,9 | 58% |
| L1 H12 BTC + breadth ≥ 0,4 | 37,1% | 11,37 | 4,1% | 11,71 | 10,8 | 62% |
| L1 H4 BTC + breadth ≥ 0,4 | 33,0% | 11,37 | 2,9% | 11,44 | 16,9 | 62% |

- **Aperto do stop perto da meta (zona 5–10%, k = 0,5–1 ATR) não ajuda**: −0 a −5 p.p. de toque, esperado igual ou
  pior. O aperto vende no repique e perde a perna final.
- Momentum mínimo (3–10%) e regime duplo (BTC + breadth) trocam toque por esperado, sem sair da fronteira.
- L = 10 d é ruim (como 3 e 7 d); os bons horizontes são 1–2 d (curto) e 14 d (longo).

### Rodada 4 (15 variantes; `e11-momentum-calibracao-rodada4.csv`): vizinhança da L2 H4 BTC
| Variante | Toca 13 | 14 | 15 | Esperado c/ trava 13 | P(<9) c/ trava | Sem trava médio |
|---|---:|---:|---:|---:|---:|---:|
| **L2 H4 BTC, piso 9** | **42,4%** | 24,6% | 19,7% | 11,33 | 2,1% | 12,01 |
| L2 H4 BTC, trailing 3 ATR, piso 9 | 42,2% | 24,8% | 19,7% | 11,32 | 1,7% | 12,13 |
| L2 H8 BTC, piso 9 | 41,7% | 24,3% | 19,8% | 11,29 | 1,1% | 11,85 |
| L2 H4 BTC, piso 9,5 | 40,6% | 23,5% | 18,6% | 11,31 | 0,0% | 11,92 |
| **L2 H4 BTC + breadth ≥ 0,4, piso 9** | 38,4% | 24,0% | 18,9% | **11,40** | 1,0% | 11,94 |
| L1,5 H4 BTC | 37,6% | 21,6% | 20,0% | 11,18 | 10,2% | 11,71 |
| L2 H4 BTC, EMA10 / EMA50 | 40,0% / 29,0% | | | 10,99 / 11,16 | 14,3% / 7,6% | |
| L2 H4 BTC, keep 1 / keep 3 | 34,1% / 31,7% | | | 11,02 / 11,15 | 11,7% / 8,7% | |

A superfície é ruidosa: trocar L de 2 para 1,5 d, a EMA do regime de 20 para 50 ou a histerese de 2 para 1/3 tira
5–13 p.p. de toque. **Sinal de sobreajuste**: o pico da L2 H4 é estreito.

### Fronteira da calibração (145 variantes, todas em `e11-momentum-calibracao-todas.csv`)
- **Nenhuma das 145 passa no critério.** Máximo de toque em 13: 44,9% (com P(<9) = 27%); máximo de esperado com trava:
  11,41.
- Melhor toque com P(<9) ≤ 5%: esperado ≥ 11,0 → 42,9% (L14 H4, piso 9); ≥ 11,2 → 42,4% (L2 H4 BTC, piso 9);
  ≥ 11,4 → 38,7%.
- Erro-padrão do toque (25 blocos de janelas que não se sobrepõem): **~10 p.p.**; do esperado: ~0,32. Com 145
  tentativas, o melhor resultado está inflado (o máximo de 145 ensaios ruidosos fica tipicamente ~2,5 erros-padrão
  acima do valor real). Na calibração o edge vem de 2 trimestres de alta (2024T4: toque 71%; 2025T3: 70%); em 2025T1
  (queda) toca 10%.

## Candidatas congeladas (`e11-momentum-congeladas.json`, 02:57:38, ANTES de qualquer validação)
| Papel | Variante | Regras | Calibração: toque 13 / esperado / P(<9) |
|---|---|---|---|
| **A (melhor)** | R4 L2H4 btc piso9 | top-1 por retorno de 48 h, reavalia a cada 4 h, segura enquanto estiver no top-2 e com retorno > 0; só compra/segura com BTC acima da EMA20 diária; piso: equity < 9 → vende e para | 42,4% / 11,33 / 2,1% |
| B (esperado) | R4 L2H4 btc+breadth0.4 piso9 | A + exige ≥ 40% das moedas acima da própria EMA20 diária | 38,4% / 11,40 / 1,0% |
| C (outro mecanismo) | R2 L14H4 none piso9.5 | top-1 por retorno de 14 d, a cada 4 h, sem regime; piso 9,5 | 39,8% / 11,05 / 0,0% |

## Validação (uma vez, 03:00, sem reajuste; `e11-momentum-validacao.csv`, janela a janela em `e11-momentum-validacao-janelas.csv`)
V1 = `sim`, janelas que começam ≥ 2026-05-01 (171). V2 = `sim2` e `sim3` inteiros (826 cada: moedas nunca vistas,
de jul/2024 a out/2026) e o recorte ≥ 2026-05-01 (171 cada). ± = 1 erro-padrão por blocos de janelas que não se
sobrepõem (25 deslocamentos; os 3 universos têm o mesmo calendário, então o ± real é maior).

### V1 + V2 juntos
| Variante | Recorte | Janelas | Toca 13 | Toca 14 | Toca 15 | Esperado c/ trava 13 / 14 / 15 | Mediana c/ trava 13 | P(<9) c/ trava 13 | P(<11) c/ trava 13 | Sem trava médio | Trades | % USDT | Ganho/trade |
|---|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|
| **A L2 H4 BTC piso 9** | inteiro | 1823 | **28,7% ± 5,3** | 18,5% | 13,1% | **10,85 ± 0,18** / 10,82 / 10,82 | 10,62 | 2,9% | 60% | 10,68 | 13,3 | 60% | −0,20% |
| A | ≥ 05/2026 | 513 | 26,3% ± 9,9 | 16,4% | 13,6% | 10,79 ± 0,34 / 10,72 / 10,78 | 10,72 | 2,5% | 65% | 10,42 | 12,4 | 60% | −0,40% |
| B A + breadth ≥ 0,4 | inteiro | 1823 | 26,5% ± 5,2 | 17,1% | 10,4% | 10,90 ± 0,17 / 10,87 / 10,81 | 10,71 | 1,6% | 62% | 10,72 | 11,3 | 67% | −0,19% |
| B | ≥ 05/2026 | 513 | 25,5% ± 9,8 | 15,8% | 11,7% | 10,80 ± 0,33 / 10,73 / 10,73 | 10,77 | 3,1% | 67% | 10,36 | 11,3 | 66% | −0,48% |
| C L14 H4 sem regime piso 9,5 | inteiro | 1823 | **35,4% ± 5,6** | 23,1% | 14,1% | 10,88 ± 0,19 / 10,81 / 10,71 | 9,50 | **0,0%** | 61% | 10,75 | 5,2 | 45% | −0,45% |
| C | ≥ 05/2026 | 513 | 37,0% ± 10,7 | 25,0% | 15,6% | 10,95 ± 0,37 / 10,89 / 10,77 | 9,50 | 0,0% | 58% | 10,49 | 4,8 | 43% | −0,85% |
| ref. segurar a cesta (teórica) | inteiro | 1823 | 27,8% ± 5,3 | 16,1% | 10,5% | 10,86 ± 0,20 / 10,90 / 10,95 | — | 15,6% | — | 11,04 | 1 | 0% | — |
| ref. segurar a cesta | ≥ 05/2026 | 513 | 28,5% ± 10,2 | 19,3% | 12,9% | 11,07 ± 0,34 / 11,22 / 11,30 | — | 8,2% | — | 11,28 | 1 | 0% | — |
| ref. ficar em USDT | todos | — | 0% | 0% | 0% | 11,00 | 11,00 | 0% | 0% | 11,00 | 0 | 100% | — |

**Critério (toca 13 ≥ 50%, esperado ≥ 11,5, P(<9) ≤ 5%): nenhuma passa.** A e B cumprem só o risco; C cumpre o
risco e chega mais perto no toque (35–37%), mas o esperado (10,9) fica abaixo de ficar parado em USDT.

### Por universo (validação)
| Variante | orig ≥ 05/2026 (V1) | sim2 inteiro | sim2 ≥ 05/2026 | sim3 inteiro | sim3 ≥ 05/2026 |
|---|---|---|---|---|---|
| A: toque 13 / esperado | 21,1% / 10,73 | 24,2% / 10,75 | 29,2% / 10,94 | 34,7% / 10,96 | 28,7% / 10,69 |
| B | 20,5% / 10,71 | 20,3% / 10,82 | 29,2% / 10,99 | 34,0% / 11,02 | 26,9% / 10,71 |
| C | 23,4% / 10,54 | 32,4% / 10,83 | 45,6% / 11,32 | 40,8% / 11,00 | 42,1% / 11,00 |
| cesta | 21,6% / 10,89 | 29,8% / 10,80 | 35,1% / 11,11 | 27,0% / 10,92 | 28,7% / 11,21 |

Calibração → validação da A: toque 42,4% → 28,7%; esperado 11,33 → 10,85; sem trava 12,01 → 10,68; ganho por trade
+0,50% → −0,20%. A queda (−13,7 p.p.) é do tamanho esperado para o máximo de 145 ensaios com erro-padrão de ~10 p.p.

## Diagnóstico: por que ganha/perde
- **Não há previsão.** A rotação compra a moeda que mais subiu em 48 h; fora da amostra, essa moeda não sobe mais que
  as outras nas horas seguintes: ganho médio por troca de −0,4% a +0,1% (mediana −0,7% a −1,0%), acerto 32–33%. Com
  ~13 trocas por janela, o custo (0,3% ida e volta) leva ~4% da janela.
- **O que sobra é volatilidade.** Concentrar numa moeda que está andando aumenta a dispersão do resultado: toca mais
  vezes 13 (como uma moeda volátil sozinha) e também cai mais. O piso converte a cauda esquerda em "−18% e para"; o
  resultado vira uma aposta binária. Na C, a mediana com trava é exatamente o piso (9,50): 35% das janelas tocam 13
  e quase todo o resto termina no piso → ≈ 0,35 × 13 + 0,65 × 9,5 ≈ 10,7, perto do medido (10,88). É a conta do jogo
  justo menos custo.
- **Tempo em USDT:** A e B ficam 60–67% do tempo em USDT (regime BTC desligado). O regime corta perdas na queda, mas
  também corta as subidas que começam com o BTC ainda abaixo da EMA (a C, sem regime, fica 45% em USDT só por causa
  do piso/momentum ≤ 0 e toca mais).
- **Regimes:** por trimestre de início (A, orig validação): 2026T2 (lateral) 0% de toque, 80% do tempo em USDT,
  esperado 10,75; 2026T3 (repique) 39% de toque, esperado 10,90; 2026T4 (queda out–nov) 0%, esperado 9,82. No sim3
  inteiro: 2024T4 (alta) 59%, 2025T2 58%, 2026T3 48%; quedas (2025T1, 2026T1) 14–19% e 14% das janelas abaixo de 9
  em 2025T1. **Só funciona em mercado de alta ampla, que é quando segurar a cesta também funciona.**
- **Saídas (A, orig validação):** rotação 2.249 trocas, média −0,41%; piso 25 janelas (15%), média −3,5% na última
  troca; fim da janela +1,1%. O trailing por ATR, o aperto perto da meta e 2 posições não mudaram o quadro na
  calibração (rodadas 2–3).

## Se mesmo assim fosse para o bot: candidata A em pseudocódigo
> Não recomendo implementar: fora da amostra ela empata com segurar a cesta no toque e perde ~0,15 USDT por janela
> para ficar em USDT. Segue o que seria preciso, para registro e auditoria (T-143).

```
parâmetros: L = 48 h, H = 4 h, keep_rank = 2, ema_regime = 20 dias (fechamentos diários), piso = 9,0 USDT,
            meta = 13 USDT (trava), 99% do saldo por entrada, compra mínima 5 USDT
a cada vela de 1h FECHADA cujo fechamento cai em 00/04/08/12/16/20 h UTC (e no início da janela):
    para cada moeda: score = close_agora / close_48h_atrás − 1   (sem vela 48 h atrás → inelegível)
    elegíveis = moedas com score > 0, ordenadas por score (desc)
    regime = close_1h(BTC) > EMA20(fechamentos diários completos do BTC)
    se tenho moeda X:
        se (não regime) ou X não está entre as 2 primeiras elegíveis: vender X a mercado na abertura seguinte
    se não tenho moeda (ou acabei de vender) e regime e há elegíveis:
        comprar a 1ª elegível (≠ X) com 99% do USDT, a mercado, na abertura seguinte (se ≥ 5 USDT)
a cada tick (intravela):
    equity = USDT + qtd × preço × (1 − 0,0005) × (1 − 0,001)
    se equity ≥ 13: vender tudo (limit no preço-alvo) e parar até o fim da janela de 25 d
    se equity < 9: vender tudo a mercado e parar até o fim da janela
```

O que mudaria no núcleo (`binance_trade_bot/`, não alterado aqui):
1. **Estratégia nova** (`rotation_momentum`) no lugar do ciclo de compra/venda da profit_gain: ranking entre todas as
   moedas do `supported_coin_list` em velas 1h fechadas (hoje a profit_gain avalia moeda a moeda por Porteiro/IA).
2. **Agendador por horário fixo** (decide a cada 4 h em vela fechada, executa na abertura seguinte) e histerese de
   ranking (precisa guardar a moeda atual e o ranking no estado).
3. **Estado de janela**: início da janela, saldo inicial, meta 13 e piso 9 com parada até o fim dos 25 d (hoje não
   existe "janela" nem trava de meta/perda no bot).
4. **Regime por BTC** (EMA20 de fechamentos diários), reaproveitável do gate SMA200/D1 que já existe.
5. **Troca direta**: vender X e comprar Y na mesma abertura (2 ordens a mercado; a "poeira" observada no ensaio do E10
   come até 5% de uma conta de 11 USDT e pioraria esta estratégia, que faz ~13 trocas por janela).

## Arquivos e como reproduzir
- Simulador: `simulation/pesquisa/momentum.py`; testes: `tests/test_pesquisa_momentum.py` (10).
- CSVs: `e11-momentum-sanidade.csv`, `e11-momentum-calibracao-rodada{1..4}.csv`, `e11-momentum-calibracao-todas.csv`
  (145), `e11-momentum-validacao.csv`, `e11-momentum-validacao-janelas.csv`; congeladas: `e11-momentum-congeladas.json`.

```
export TMP=/d/binance_trade_work/tmp TEMP=/d/binance_trade_work/tmp PYTHONUTF8=1
.venv/Scripts/python -m simulation.pesquisa.momentum sanidade
.venv/Scripts/python -m simulation.pesquisa.momentum calibrar --rodada 1   # 2, 3, 4 (grid fixo no código)
.venv/Scripts/python -m simulation.pesquisa.momentum validar               # lê e11-momentum-congeladas.json
.venv/Scripts/python -m simulation.pesquisa.momentum detalhe --nomes "R4 L2H4 btc piso9" --universo sim --segmentos validacao
/d/binance_trade_work/venv313/Scripts/python -m pytest tests/test_pesquisa_momentum.py -q
```
Cache em `D:\binance_trade_work\tmp\e11_momentum\` (mercados e rodadas em JSON; apagar para regerar).
