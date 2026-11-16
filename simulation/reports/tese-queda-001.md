# tese-queda-001: profit_gain + modo queda (T-132, UNIT-014)

> Estrategista (`ag-estrategista`), 15/11/2026 22:15–22:45. Duas rodadas de calibração (28 variantes, só no universo
> original), lista congelada às **22:29** em `tese-queda-001-congeladas.json` **antes** de rodar qualquer janela de
> validação, depois validação nos 3 universos sem reajuste.

## Resumo para o Micael (leia isto primeiro)

- **Não passou.** Nenhuma candidata passa em nenhuma das duas réguas na **validação do universo original** (maio a
  novembro de 2026). Por isso **nenhuma estratégia foi salva** em `simulation/estrategias/`.
- **Régua C (+3% em ≥ 70% das janelas E média > 0): inalcançável com a profit_gain, com ou sem modo queda.** O melhor
  que qualquer variante com modo queda fez foi **+3% em 26,7% das janelas** (sim2, validação). A profit_gain atual faz 10–32%, segurar a
  cesta faz 25–35%. O modo queda **piora** essa taxa, porque deixa o bot em USDT (janela parada = 0% = reprovada). Para
  passar seria preciso ganhar +3% em 7 de cada 10 janelas num período em que a moeda mediana caiu em 55% das janelas, e
  nem escolhendo a melhor moeda sabendo o futuro isso chega a 70% (67%).
- **Régua de ciclos (15 USDT em ciclos de 10 d seguidos termina acima de 15 nos 3 inícios), validação:**

  | | original | sim2 | sim3 |
  |---|---|---|---|
  | profit_gain atual (sem modo queda) | 13,64 / 12,94 / 11,44 ✗ | 8,33 / 9,63 / 9,27 ✗ | 6,33 / 8,38 / 5,95 ✗ |
  | **D1** amplitude ≥ 70% abaixo da EMA 336 h, espera 24 h | 16,33 / 14,16 / 14,77 ✗ | **17,27 / 19,35 / 17,55 ✓** | 11,38 / 12,35 / 12,75 ✗ |
  | **R2h** BTC < EMA 336 h E amplitude ≥ 70%, espera 24 h | 16,72 / 14,37 / 14,75 ✗ | 15,25 / 16,94 / 14,78 ✗ | 10,85 / 12,62 / 11,16 ✗ |
  | **R2i** veto BTC < EMA 336 h, espera 24 h + saída amplitude ≥ 90% | 17,17 / **14,93** / 15,09 ✗ | **16,67 / 16,38 / 15,68 ✓** | 10,89 / 12,03 / 11,81 ✗ |
  | R2c = D1 sem saída antecipada | 15,78 / 14,88 / 14,48 ✗ | 14,45 / 16,73 / 15,26 ✗ | 9,23 / 10,30 / 10,03 ✗ |
  | segurar a cesta (teórica) | 13,05 / 12,28 / 11,94 ✗ | 17,58 / 16,97 / 16,35 ✓ | 16,07 / 14,90 / 14,33 ✗ |
  | ficar em USDT | 15,00 | 15,00 | 15,00 |

  (saldo final em USDT com início em 30/04, 03/05 e 06/05/2026; 18–19 ciclos.) R2i ficou a **0,07 USDT** de passar no
  original; na prática é empate com deixar o dinheiro parado. No sim2 passam D1 e R2i, mas a cesta também passa (o
  sim2 subiu na validação). No sim3 todas perdem 2–4 USDT em 6 meses.
- **O que o modo queda faz de verdade: corta o prejuízo da profit_gain, quase sempre ficando parado.** A melhora da
  média por janela (D1 contra a profit_gain atual) foi positiva nos 6 cenários (3 universos × calibração/validação):
  +1,35 / +0,82 p.p. (orig), +0,83 / +2,73 (sim2), +0,67 / +2,43 (sim3). A queda máxima do pico nos ciclos cai de 71% para
  26% (calibração, orig) e de 29% para 14% (validação, orig). O custo disso: **82–93% do tempo em USDT** e 2–5 trades
  por janela (a profit_gain atual faz 4–12).
- **No período inteiro** (15/07/2024 → 12/11/2026, 85 ciclos, 15 USDT, sem recomeçar): profit_gain atual vira
  **5,3–6,6 USDT** (orig), 5,0–5,3 (sim2), 4,7–5,5 (sim3). Com o modo queda D1: **16,6–19,0** (orig), 13,7–17,1 (sim2),
  11,4–15,7 (sim3). Segurar a cesta: 7,3–8,0 / 4,5–5,1 / 10,2–11,6. O ganho do original vem da calibração, que é onde as
  variantes foram escolhidas.
- **O "detector rápido" não funcionou.** Detectores rápidos (BTC abaixo da EMA de 72 h ou 168 h, BTC 5% abaixo da máxima
  de 3 d, amplitude com EMA de 168 h) foram piores que os lentos (EMA de 336 h ≈ 14 dias) na calibração, e o controle
  A5 (BTC < EMA 168 h) perdeu na validação dos 3 universos (média −0,63 a −0,97%/janela). O mais rápido que funcionou ainda
  é ~14 d — bem mais rápido que o SMA200 diário, mas não "rápido".
- **"Moeda em queda" não é o problema.** Vetar a moeda que caiu (15% abaixo da máxima de 14 d, ou abaixo da EMA de 336 h)
  piorou em todos os cenários (controle E2: −1,53 / −2,16 / −3,61%/janela na validação). No diagnóstico, as quedas fundas do
  próprio ativo são as **melhores** entradas da profit_gain (17% de stops contra 25%). O que separa um pouco os trades bons
  dos ruins é o **mercado inteiro** (quantas moedas estão abaixo da média), não a moeda.
- **Saída antecipada: efeito pequeno e de sinal trocado.** Na calibração, tirar a saída antecipada melhorou um pouco
  (R2c +0,54% contra D1 +0,48%/janela); na validação ela ajudou no sim2 e no sim3 (quedas mais bruscas). Sozinha, sem vetar a
  entrada, é desastre: vende e recompra em seguida (9–14 trades/janela) e o saldo trava abaixo de 5,10 USDT.
- **Por que não dá lucro:** os trades da profit_gain acertam 78% (+1,2% em média) mas os 22% de stops levam ~−5%; a
  vantagem bruta por trade (~+0,2%) não paga o custo de ida e volta (0,3%). No mercado em queda a vantagem bruta é ≈ 0 e o
  trade só paga taxa; o modo queda tira esses trades. No mercado bom sobra ~+0,08%/trade, a ~1 erro-padrão de zero.
- **Riscos e ressalvas:**
  - **Concentração:** na calibração do original, **XRP sozinho responde por +32 a +43 dos +39 a +55 pontos** (soma dos
    retornos por trade) das candidatas. Sem a alta do XRP no fim de 2024, a calibração ficaria perto de zero.
  - **Incerteza:** com janelas que não se sobrepõem, a média por janela das candidatas tem ±0,7 a ±1,8 p.p. (2 erros-padrão) na
    calibração (65 períodos independentes) e ±1,2 a ±3,5 p.p. na validação (**só 19 períodos independentes**). +0,5% e 0% são
    estatisticamente a mesma coisa.
  - **Execução:** com slippage de 0,1% por lado, a validação do original cai para 13,7–16,4 USDT; checando só no
    fechamento da vela (latência do scout), cai para 11,5–13,8 USDT (perde).
  - **A IA (Gemini) não é simulada:** o oráculo mock aprova tudo que passa no Porteiro e no gate SMA200. A IA real pode
    filtrar melhor ou pior.
  - Ordens a mercado no open seguinte (sem dependência de ordem LIMIT); ciclos liquidam a posição no fim de cada ciclo
    (o bot real carregaria a posição; custo ≤ 0,3% por virada, raro porque fica 80–90% em USDT). A cesta é teórica (com
    15 USDT em 10–11 moedas a ordem mínima de 5 USDT não deixa montar). Nos universos sim2/sim3 as velas de 4 h foram
    montadas das de 1 h (só afetam o desempate do oráculo) e o BTC (de `data/sim`) é o termômetro de mercado.
  - No desenho com detector de saída próprio (R2i, C1), o detector de saída não veta a entrada: o bot pode comprar e
    vender na vela seguinte (C1 mostra o estrago: 6,6 trades/janela). Numa implementação real ele também deveria vetar.
- **O "+17% em 30 dias" do outro dev:** a profit_gain atual (orig, 821 janelas de 30 d) fez ≥ +17% em **4,8%** das janelas
  de 30 d (melhor +37%), mediana 0%, negativa em 46%. Acontece, mas é um mês de sorte, não o comportamento típico
  (os parâmetros dele não estão aqui para conferir).
- **Recomendação (efeito quantificado):** **não mexer no bot por causa desta tese.** O modo queda não cria lucro
  demonstrável fora da amostra (orig validação: −0,14 a +0,07%/janela, contra 0 de ficar em USDT). O único efeito robusto é
  **perder menos que a profit_gain atual** (+0,7 a +2,7 p.p. por janela nos 6 cenários), e esse efeito vem de ficar parado.
  Se o objetivo for só proteção, a regra mais simples e estável é **vetar entradas quando ≥ 70% das moedas da lista estão
  abaixo da EMA de 336 h (1 h), com 24 h de espera** (D1/R2c); valeria medir em papel antes. A pergunta de fundo para você
  é outra: com taxa de 0,1% e o oráculo aprovando tudo, a profit_gain não tem vantagem que pague o custo; o que muda isso
  é a entrada (ou a IA), não um filtro de queda.

## Régua e execução
- **Janela:** 10 d, começa do zero com **15 USDT** (D-405), passo de 1 d. **Calibração** = janelas que terminam
  ≤ 30/04/2026 (645); **validação** = começam ≥ 30/04/2026 (187). Mesmos cortes do `calibrador.py`.
- **Régua C:** retorno ≥ +3% em ≥ 70% das janelas **e** média por janela > 0.
- **Régua de ciclos:** ciclos de 10 d seguidos, saldo carregado, início deslocado 0, 3 e 6 d; calibração e validação
  começam cada uma com 15 USDT. **Passa se terminar acima de 15 USDT nos 3 deslocamentos** (regra no código desde a
  rodada 1, antes da validação: coluna `calibracao_ciclos_passa_regua_ciclos` dos CSVs das rodadas 1 e 2). Saldo < 5,10 no
  início de um ciclo = bloqueado (fica parado). Queda máxima do pico medida com a pior excursão de cada trade.
- **Execução:** profit_gain do `engine.py` com o gate SMA200 diário do ativo (D-407): Porteiro atual, oráculo mock que
  aprova tudo, stop ATR 4× (4–7%, BTC 6–10,5%), trailing 1,5%/0,3%, 3 trades/dia, meta diária 5%, entrada 99% do saldo.
  Taxa 0,1% + slippage 0,05% por lado (D-202), ordem mínima 5 USDT na compra e na venda (posição < 5 USDT fica presa até o
  fim da janela), veto de entrada < 5,10 USDT. Sinal na vela de 15m fechada, fill no open seguinte, stop vence o alvo na
  mesma vela, posição aberta marcada a mercado no close da última vela da janela (com taxa + slippage).
- **Modo queda** (`simulation/modo_queda.py`, `QuedaParams`): detector no fechamento de cada vela de 15m com velas de 1 h
  **fechadas**; com ele ligado não entra; com posição aberta, vende na abertura da vela de 15m seguinte (`SAIDA_QUEDA`).
  "Espera N h" = o sinal só apaga depois de N h sem disparar. "Amplitude 336 h ≥ 70%" = ≥ 70% das moedas da lista com o
  close de 1 h abaixo da própria EMA de 336 h (≈ 14 d).

## Conferências
- **Engine sem mudança com o modo queda desligado:** hash dos trades do `engine.run` igual antes e depois da extensão em
  8 execuções (BASE, atual, `check=close`, sim-002 estrutural; carteira e SOL sozinha). `tests/test_sim_*.py`: 24 passam.
- **Runner de janela = `engine.run`:** no período de calibração inteiro com saldo grande, 397 / 661 / 332 trades
  idênticos (moeda, entrada, retorno, motivo) para atual / BASE / `check=close` (`python -m simulation.modo_queda conferir`).
- **Detector:** em 292 entradas amostradas nenhuma com o detector ligado; nas 44 `SAIDA_QUEDA` a venda foi exatamente na
  vela seguinte ao primeiro sinal.

## Diagnóstico (calibração, universo original)
397 trades da profit_gain atual (run contínuo): média líquida −0,09%/trade, desvio 2,96%, acerto 78%, 22% stops.
Quartis de cada componente candidato do detector no momento do sinal (média líquida %/trade, ~100 trades por quartil,
erro-padrão ≈ 0,3 p.p.): nada separa com força. Os únicos com efeito de ~1 erro-padrão são de mercado **lento**:

| Componente no sinal | Trades vetados | Média vetados | Média restantes | Diferença / erro |
|---|---|---|---|---|
| amplitude 336 h ≥ 70% | 194 | −0,27% | +0,08% | 1,2 |
| BTC < EMA 336 h | 189 | −0,25% | +0,06% | 1,0 |
| ativo < EMA 336 h − 3% | 149 | −0,28% | +0,03% | 1,0 |
| amplitude 168 h ≥ 70% | 198 | −0,20% | +0,02% | 0,7 |
| BTC < EMA 72 h | 239 | −0,07% | −0,11% | −0,15 |
| BTC 5% abaixo da máx. 7 d | 162 | 0,00% | −0,15% | −0,5 |
| ativo 10% abaixo da máx. 7 d | 167 | **+0,13%** | −0,24% | −1,2 (vetar piora) |

(CSV por trade: `tese-queda-001-diagnostico-orig.csv`.)

## Rodadas de calibração (só universo original)
- **Rodada 1 (19 variantes):** famílias A (mercado lento, veta e sai), B (só veta / só sai), C (veto lento + saída rápida),
  D (espera), E (hipóteses do Micael: queda do ativo, queda rápida do BTC). Aprendizado: (a) quase todo o ganho vem de vetar
  a entrada no mercado fraco; (b) a saída sozinha é desastre (recompra); (c) detectores rápidos pioram; (d) a espera de 24 h
  foi a maior melhora (A2 +0,01% → D1 +0,48%/janela).
- **Rodada 2 (9 variantes):** vizinhos de D1 para ver se era platô: espera 12/24/48 h = +0,38 / +0,48 / +0,01%; limiar
  60/70/80% = +0,09 / +0,48 / +0,42%; EMA 240/336/504 h = +0,04 / +0,48 / +0,33%. **Não é um platô limpo** (48 h e 240 h
  despencam), sinal de que boa parte do +0,5% é ruído — o que a validação confirmou.
- **Congeladas (22:29):** R2h, D1, R2c, R2i (escolhidas pela calibração) + controles A5 (detector rápido) e E2 (moeda em
  queda), que pioravam na calibração e entraram só para testar as hipóteses fora da amostra.

## Tabelas completas

Colunas: % das janelas com retorno ≥ +3%; média e % de janelas com perda > 10%; trades e % do tempo em USDT por janela; taxas pagas por janela (USDT, sobre 15 USDT); vendas por `SAIDA_QUEDA` por janela; saldo final dos ciclos (início 0/3/6 d) e a maior queda do pico entre eles.

### Rodada 1 — calibração, universo original (645 janelas, ciclos 15/07/2024 → 30/04/2026)

| Variante | +3% (jan.) | Média/jan. | Perda > 10% | Trades/jan. | Tempo em USDT | Taxas/jan. | Saídas queda/jan. | Régua C | Ciclos 0/3/6 d (USDT) | DD máx. ciclos | Régua ciclos |
|---|---|---|---|---|---|---|---|---|---|---|---|
| D1 amplitude336h>=70% espera 24h | 16,0% | +0,48% | 1,4% | 3,0 | 84% | 0,092 | 0,43 | não | 19,28 / 18,04 / 19,57 | 26% | PASSA |
| C2 veto BTC<EMA336h + saída amplitude336h>=90% | 17,8% | +0,30% | 2,9% | 3,6 | 80% | 0,109 | 0,42 | não | 15,37 / 16,28 / 17,96 | 38% | PASSA |
| A4 BTC<EMA336h E amplitude336h>=70% | 17,2% | +0,14% | 1,7% | 4,1 | 81% | 0,122 | 0,86 | não | 15,08 / 14,80 / 15,33 | 34% | não |
| B1 amplitude336h>=70% só veta entrada | 20,5% | +0,14% | 3,3% | 3,4 | 75% | 0,104 | 0,00 | não | 12,89 / 14,41 / 16,63 | 41% | não |
| D2 amplitude336h>=70% espera 72h | 10,7% | +0,10% | 0,8% | 2,4 | 87% | 0,072 | 0,27 | não | 15,06 / 13,87 / 16,36 | 30% | não |
| A5 BTC<EMA168h | 13,6% | +0,04% | 1,1% | 4,3 | 87% | 0,129 | 1,66 | não | 14,72 / 13,70 / 15,75 | 36% | não |
| A2 amplitude336h>=70% | 14,6% | +0,01% | 0,9% | 3,8 | 83% | 0,114 | 0,98 | não | 14,18 / 13,21 / 14,43 | 34% | não |
| **REF ficar em USDT** | 0,0% | +0,00% | 0,0% | 0,0 | 100% | 0,000 | 0,00 | não | 15,00 / 15,00 / 15,00 | 0% | não |
| B2 BTC<EMA336h só veta entrada | 21,7% | -0,01% | 4,5% | 3,5 | 76% | 0,105 | 0,00 | não | 11,91 / 13,65 / 15,86 | 46% | não |
| A1 BTC<EMA336h | 15,3% | -0,04% | 1,9% | 3,9 | 83% | 0,117 | 0,89 | não | 14,27 / 13,13 / 13,42 | 37% | não |
| A3 BTC<EMA336h OU amplitude336h>=70% | 12,7% | -0,17% | 1,1% | 3,6 | 86% | 0,108 | 1,02 | não | 13,42 / 11,71 / 12,63 | 37% | não |
| D3 BTC<EMA336h espera 72h | 10,7% | -0,17% | 1,4% | 2,4 | 86% | 0,073 | 0,32 | não | 13,12 / 12,12 / 13,23 | 30% | não |
| **REF segurar a cesta** (teórica) | 34,9% | -0,18% | 19,2% | 1,0 | 0% | 0,030 | 0,00 | não | 9,30 / 8,65 / 8,69 | 72% | não |
| A6 amplitude168h>=70% | 12,9% | -0,36% | 2,3% | 4,3 | 87% | 0,128 | 1,75 | não | 10,95 / 11,16 / 10,89 | 49% | não |
| **REF profit_gain atual (sem modo queda)** | 25,1% | -0,87% | 9,6% | 6,6 | 58% | 0,196 | 0,00 | não | 6,97 / 7,53 / 7,81 | 71% | não |
| E3 BTC 5% abaixo da máx. 3d espera 24h | 18,9% | -0,96% | 4,5% | 4,6 | 74% | 0,138 | 0,65 | não | 6,92 / 7,60 / 7,00 | 62% | não |
| C1 veto amplitude336h>=70% + saída BTC<EMA72h | 7,1% | -1,00% | 2,8% | 6,6 | 92% | 0,196 | 5,14 | não | 7,39 / 7,99 / 7,60 | 52% | não |
| E2 ativo 15% abaixo da máx. 14d | 21,1% | -1,01% | 7,1% | 5,8 | 62% | 0,170 | 0,66 | não | 7,06 / 5,70 / 8,38 | 63% | não |
| E1 ativo<EMA336h-3% | 20,2% | -1,05% | 8,1% | 6,2 | 71% | 0,185 | 1,61 | não | 6,76 / 6,42 / 6,21 | 68% | não |
| B3 só saída: amplitude336h>=90% | 17,5% | -1,54% | 9,1% | 10,6 | 76% | 0,308 | 6,75 | não | 5,09 / 5,09 / 4,98 | 77% | não |
| B5 só saída: ativo 10% abaixo da máx. 7d | 15,3% | -2,22% | 11,3% | 9,5 | 68% | 0,275 | 5,53 | não | 5,09 / 5,07 / 5,09 | 68% | não |
| B4 só saída: BTC<EMA72h | 5,3% | -3,14% | 8,8% | 14,3 | 90% | 0,414 | 12,47 | não | 5,08 / 5,07 / 5,09 | 67% | não |

### Rodada 2 — calibração, universo original (645 janelas, ciclos 15/07/2024 → 30/04/2026)

| Variante | +3% (jan.) | Média/jan. | Perda > 10% | Trades/jan. | Tempo em USDT | Taxas/jan. | Saídas queda/jan. | Régua C | Ciclos 0/3/6 d (USDT) | DD máx. ciclos | Régua ciclos |
|---|---|---|---|---|---|---|---|---|---|---|---|
| R2h BTC<EMA336h E amplitude336h>=70% espera 24h | 18,3% | +0,67% | 0,8% | 3,3 | 82% | 0,101 | 0,37 | não | 21,13 / 21,36 / 21,92 | 24% | PASSA |
| R2c amplitude336h>=70% espera 24h só veta entrada | 18,0% | +0,54% | 0,9% | 3,0 | 79% | 0,090 | 0,00 | não | 18,47 / 18,91 / 22,64 | 29% | PASSA |
| R2i veto BTC<EMA336h espera 24h + saída amplitude336h>=90% | 17,5% | +0,47% | 1,2% | 3,2 | 82% | 0,096 | 0,23 | não | 17,95 / 18,58 / 20,81 | 34% | PASSA |
| R2e amplitude336h>=80% espera 24h | 17,5% | +0,42% | 1,4% | 3,4 | 82% | 0,103 | 0,50 | não | 18,42 / 17,66 / 18,73 | 29% | PASSA |
| R2a amplitude336h>=70% espera 12h | 15,3% | +0,38% | 1,4% | 3,2 | 84% | 0,098 | 0,57 | não | 18,10 / 16,85 / 18,37 | 27% | PASSA |
| R2g amplitude504h>=70% espera 24h | 16,0% | +0,33% | 1,4% | 3,2 | 83% | 0,098 | 0,47 | não | 17,39 / 16,59 / 18,03 | 30% | PASSA |
| R2d amplitude336h>=60% espera 24h | 9,6% | +0,09% | 0,9% | 2,5 | 86% | 0,077 | 0,38 | não | 15,19 / 14,20 / 16,52 | 27% | não |
| R2f amplitude240h>=70% espera 24h | 11,2% | +0,04% | 0,6% | 2,9 | 86% | 0,087 | 0,60 | não | 14,74 / 14,30 / 15,79 | 28% | não |
| R2b amplitude336h>=70% espera 48h | 11,8% | +0,01% | 0,9% | 2,6 | 85% | 0,080 | 0,35 | não | 13,92 / 14,31 / 14,05 | 34% | não |
| **REF ficar em USDT** | 0,0% | +0,00% | 0,0% | 0,0 | 100% | 0,000 | 0,00 | não | 15,00 / 15,00 / 15,00 | 0% | não |
| **REF segurar a cesta** (teórica) | 34,9% | -0,18% | 19,2% | 1,0 | 0% | 0,030 | 0,00 | não | 9,30 / 8,65 / 8,69 | 72% | não |
| **REF profit_gain atual (sem modo queda)** | 25,1% | -0,87% | 9,6% | 6,6 | 58% | 0,196 | 0,00 | não | 6,97 / 7,53 / 7,81 | 71% | não |

### orig — VALIDAÇÃO (187 janelas, ciclos 30/04 → 12/11/2026)

| Variante | +3% (jan.) | Média/jan. | Perda > 10% | Trades/jan. | Tempo em USDT | Taxas/jan. | Saídas queda/jan. | Régua C | Ciclos 0/3/6 d (USDT) | DD máx. ciclos | Régua ciclos |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **REF profit_gain atual (sem modo queda)** | 11,2% | -0,96% | 7,0% | 4,2 | 73% | 0,124 | 0,00 | não | 13,64 / 12,94 / 11,44 | 29% | não |
| A5 BTC<EMA168h | 9,6% | -0,66% | 4,3% | 3,0 | 90% | 0,087 | 1,05 | não | 13,81 / 12,86 / 12,95 | 22% | não |
| D1 amplitude336h>=70% espera 24h | 9,6% | -0,14% | 2,7% | 2,2 | 88% | 0,065 | 0,11 | não | 16,33 / 14,16 / 14,77 | 14% | não |
| E2 ativo 15% abaixo da máx. 14d | 6,4% | -1,53% | 5,9% | 3,8 | 73% | 0,111 | 0,79 | não | 11,69 / 11,19 / 9,52 | 40% | não |
| R2c amplitude336h>=70% espera 24h só veta entrada | 10,7% | -0,11% | 4,3% | 2,2 | 87% | 0,065 | 0,00 | não | 15,78 / 14,88 / 14,48 | 17% | não |
| R2h BTC<EMA336h E amplitude336h>=70% espera 24h | 11,2% | -0,04% | 2,7% | 2,3 | 87% | 0,068 | 0,11 | não | 16,72 / 14,37 / 14,75 | 14% | não |
| R2i veto BTC<EMA336h espera 24h + saída amplitude336h>=90% | 11,2% | +0,07% | 1,1% | 2,2 | 87% | 0,065 | 0,16 | não | 17,17 / 14,93 / 15,09 | 11% | não |
| **REF segurar a cesta** (teórica) | 24,6% | -0,40% | 9,1% | 1,0 | 0% | 0,030 | 0,00 | não | 13,05 / 12,28 / 11,94 | 31% | não |
| **REF ficar em USDT** | 0,0% | +0,00% | 0,0% | 0,0 | 100% | 0,000 | 0,00 | não | 15,00 / 15,00 / 15,00 | 0% | não |

### sim2 — VALIDAÇÃO (187 janelas, ciclos 30/04 → 12/11/2026)

| Variante | +3% (jan.) | Média/jan. | Perda > 10% | Trades/jan. | Tempo em USDT | Taxas/jan. | Saídas queda/jan. | Régua C | Ciclos 0/3/6 d (USDT) | DD máx. ciclos | Régua ciclos |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **REF profit_gain atual (sem modo queda)** | 27,8% | -1,87% | 21,9% | 11,7 | 47% | 0,346 | 0,00 | não | 8,33 / 9,63 / 9,27 | 58% | não |
| A5 BTC<EMA168h | 18,2% | -0,63% | 2,7% | 6,5 | 82% | 0,196 | 2,52 | não | 14,00 / 12,88 / 12,49 | 25% | não |
| D1 amplitude336h>=70% espera 24h | 26,7% | +0,86% | 3,2% | 4,9 | 82% | 0,150 | 0,89 | não | 17,27 / 19,35 / 17,55 | 20% | PASSA |
| E2 ativo 15% abaixo da máx. 14d | 24,1% | -2,16% | 12,3% | 9,7 | 66% | 0,286 | 2,09 | não | 9,13 / 8,96 / 8,44 | 50% | não |
| R2c amplitude336h>=70% espera 24h só veta entrada | 22,5% | +0,19% | 8,6% | 4,9 | 78% | 0,149 | 0,00 | não | 14,45 / 16,73 / 15,26 | 28% | não |
| R2h BTC<EMA336h E amplitude336h>=70% espera 24h | 25,7% | +0,17% | 3,2% | 5,7 | 77% | 0,175 | 0,80 | não | 15,25 / 16,94 / 14,78 | 34% | não |
| R2i veto BTC<EMA336h espera 24h + saída amplitude336h>=90% | 17,6% | +0,69% | 0,0% | 5,0 | 81% | 0,155 | 0,98 | não | 16,67 / 16,38 / 15,68 | 28% | PASSA |
| **REF segurar a cesta** (teórica) | 34,8% | +1,44% | 13,9% | 1,0 | 0% | 0,030 | 0,00 | não | 17,58 / 16,97 / 16,35 | 32% | PASSA |
| **REF ficar em USDT** | 0,0% | +0,00% | 0,0% | 0,0 | 100% | 0,000 | 0,00 | não | 15,00 / 15,00 / 15,00 | 0% | não |

### sim3 — VALIDAÇÃO (187 janelas, ciclos 30/04 → 12/11/2026)

| Variante | +3% (jan.) | Média/jan. | Perda > 10% | Trades/jan. | Tempo em USDT | Taxas/jan. | Saídas queda/jan. | Régua C | Ciclos 0/3/6 d (USDT) | DD máx. ciclos | Régua ciclos |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **REF profit_gain atual (sem modo queda)** | 10,2% | -3,46% | 16,0% | 8,0 | 51% | 0,232 | 0,00 | não | 6,33 / 8,38 / 5,95 | 61% | não |
| A5 BTC<EMA168h | 13,9% | -0,97% | 4,3% | 5,1 | 85% | 0,149 | 1,94 | não | 11,92 / 11,81 / 12,99 | 31% | não |
| D1 amplitude336h>=70% espera 24h | 5,9% | -1,03% | 0,5% | 3,3 | 83% | 0,098 | 0,62 | não | 11,38 / 12,35 / 12,75 | 31% | não |
| E2 ativo 15% abaixo da máx. 14d | 11,2% | -3,61% | 18,2% | 6,7 | 59% | 0,195 | 1,71 | não | 7,54 / 6,99 / 6,41 | 58% | não |
| R2c amplitude336h>=70% espera 24h só veta entrada | 4,8% | -2,15% | 3,2% | 3,3 | 78% | 0,098 | 0,00 | não | 9,23 / 10,30 / 10,03 | 39% | não |
| R2h BTC<EMA336h E amplitude336h>=70% espera 24h | 7,5% | -1,15% | 1,1% | 3,6 | 81% | 0,108 | 0,52 | não | 10,85 / 12,62 / 11,16 | 35% | não |
| R2i veto BTC<EMA336h espera 24h + saída amplitude336h>=90% | 5,9% | -1,32% | 1,6% | 3,3 | 82% | 0,099 | 0,58 | não | 10,89 / 12,03 / 11,81 | 34% | não |
| **REF segurar a cesta** (teórica) | 29,9% | +0,60% | 8,0% | 1,0 | 0% | 0,030 | 0,00 | não | 16,07 / 14,90 / 14,33 | 24% | não |
| **REF ficar em USDT** | 0,0% | +0,00% | 0,0% | 0,0 | 100% | 0,000 | 0,00 | não | 15,00 / 15,00 / 15,00 | 0% | não |

### orig — calibração (645 janelas)

| Variante | +3% (jan.) | Média/jan. | Perda > 10% | Trades/jan. | Tempo em USDT | Taxas/jan. | Saídas queda/jan. | Régua C | Ciclos 0/3/6 d (USDT) | DD máx. ciclos | Régua ciclos |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **REF profit_gain atual (sem modo queda)** | 25,1% | -0,87% | 9,6% | 6,6 | 58% | 0,196 | 0,00 | não | 6,97 / 7,53 / 7,81 | 71% | não |
| A5 BTC<EMA168h | 13,6% | +0,04% | 1,1% | 4,3 | 87% | 0,129 | 1,66 | não | 14,72 / 13,70 / 15,75 | 36% | não |
| D1 amplitude336h>=70% espera 24h | 16,0% | +0,48% | 1,4% | 3,0 | 84% | 0,092 | 0,43 | não | 19,28 / 18,04 / 19,57 | 26% | PASSA |
| E2 ativo 15% abaixo da máx. 14d | 21,1% | -1,01% | 7,1% | 5,8 | 62% | 0,170 | 0,66 | não | 7,06 / 5,70 / 8,38 | 63% | não |
| R2c amplitude336h>=70% espera 24h só veta entrada | 18,0% | +0,54% | 0,9% | 3,0 | 79% | 0,090 | 0,00 | não | 18,47 / 18,91 / 22,64 | 29% | PASSA |
| R2h BTC<EMA336h E amplitude336h>=70% espera 24h | 18,3% | +0,67% | 0,8% | 3,3 | 82% | 0,101 | 0,37 | não | 21,13 / 21,36 / 21,92 | 24% | PASSA |
| R2i veto BTC<EMA336h espera 24h + saída amplitude336h>=90% | 17,5% | +0,47% | 1,2% | 3,2 | 82% | 0,096 | 0,23 | não | 17,95 / 18,58 / 20,81 | 34% | PASSA |
| **REF segurar a cesta** (teórica) | 34,9% | -0,18% | 19,2% | 1,0 | 0% | 0,030 | 0,00 | não | 9,30 / 8,65 / 8,69 | 72% | não |
| **REF ficar em USDT** | 0,0% | +0,00% | 0,0% | 0,0 | 100% | 0,000 | 0,00 | não | 15,00 / 15,00 / 15,00 | 0% | não |

### sim2 — calibração (645 janelas)

| Variante | +3% (jan.) | Média/jan. | Perda > 10% | Trades/jan. | Tempo em USDT | Taxas/jan. | Saídas queda/jan. | Régua C | Ciclos 0/3/6 d (USDT) | DD máx. ciclos | Régua ciclos |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **REF profit_gain atual (sem modo queda)** | 16,0% | -0,86% | 10,1% | 4,7 | 80% | 0,139 | 0,00 | não | 8,49 / 6,43 / 7,23 | 62% | não |
| A5 BTC<EMA168h | 10,7% | -0,09% | 1,2% | 3,0 | 92% | 0,091 | 0,83 | não | 13,83 / 13,13 / 14,14 | 36% | não |
| D1 amplitude336h>=70% espera 24h | 9,1% | -0,03% | 1,1% | 2,1 | 93% | 0,064 | 0,24 | não | 14,60 / 12,89 / 14,39 | 30% | não |
| E2 ativo 15% abaixo da máx. 14d | 12,2% | -0,80% | 7,9% | 3,8 | 87% | 0,115 | 0,79 | não | 9,51 / 6,60 / 8,25 | 60% | não |
| R2c amplitude336h>=70% espera 24h só veta entrada | 9,8% | -0,06% | 1,2% | 2,1 | 91% | 0,064 | 0,00 | não | 15,41 / 11,88 / 14,25 | 38% | não |
| R2h BTC<EMA336h E amplitude336h>=70% espera 24h | 10,4% | -0,22% | 3,1% | 2,8 | 90% | 0,085 | 0,20 | não | 13,11 / 10,76 / 12,42 | 37% | não |
| R2i veto BTC<EMA336h espera 24h + saída amplitude336h>=90% | 8,5% | -0,59% | 3,4% | 3,2 | 92% | 0,093 | 1,19 | não | 9,86 / 8,49 / 9,88 | 49% | não |
| **REF segurar a cesta** (teórica) | 34,3% | -1,63% | 26,7% | 1,0 | 0% | 0,030 | 0,00 | não | 4,66 / 4,51 / 5,07 | 81% | não |
| **REF ficar em USDT** | 0,0% | +0,00% | 0,0% | 0,0 | 100% | 0,000 | 0,00 | não | 15,00 / 15,00 / 15,00 | 0% | não |

### sim3 — calibração (645 janelas)

| Variante | +3% (jan.) | Média/jan. | Perda > 10% | Trades/jan. | Tempo em USDT | Taxas/jan. | Saídas queda/jan. | Régua C | Ciclos 0/3/6 d (USDT) | DD máx. ciclos | Régua ciclos |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **REF profit_gain atual (sem modo queda)** | 32,1% | -0,36% | 13,6% | 9,0 | 54% | 0,268 | 0,00 | não | 6,96 / 11,18 / 10,00 | 76% | não |
| A5 BTC<EMA168h | 18,1% | +0,23% | 2,8% | 5,7 | 81% | 0,172 | 1,69 | não | 14,57 / 18,95 / 15,47 | 45% | não |
| D1 amplitude336h>=70% espera 24h | 16,7% | +0,31% | 3,3% | 4,0 | 86% | 0,121 | 0,62 | não | 15,13 / 20,01 / 14,93 | 51% | não |
| E2 ativo 15% abaixo da máx. 14d | 26,7% | -0,73% | 9,8% | 7,5 | 59% | 0,223 | 0,97 | não | 6,56 / 7,53 / 10,16 | 71% | não |
| R2c amplitude336h>=70% espera 24h só veta entrada | 18,0% | +0,32% | 4,8% | 4,0 | 82% | 0,122 | 0,00 | não | 16,53 / 20,88 / 15,81 | 47% | PASSA |
| R2h BTC<EMA336h E amplitude336h>=70% espera 24h | 20,8% | +0,40% | 4,8% | 4,8 | 80% | 0,148 | 0,42 | não | 16,24 / 23,96 / 14,07 | 49% | não |
| R2i veto BTC<EMA336h espera 24h + saída amplitude336h>=90% | 16,0% | +0,29% | 4,3% | 5,0 | 82% | 0,151 | 0,91 | não | 16,07 / 17,60 / 18,97 | 46% | PASSA |
| **REF segurar a cesta** (teórica) | 33,5% | +0,27% | 19,2% | 1,0 | 0% | 0,030 | 0,00 | não | 10,79 / 10,61 / 10,07 | 76% | não |
| **REF ficar em USDT** | 0,0% | +0,00% | 0,0% | 0,0 | 100% | 0,000 | 0,00 | não | 15,00 / 15,00 / 15,00 | 0% | não |

## Números de apoio (`python -m simulation.modo_queda extras`, depois da validação)

**Incerteza** — média por janela ± 2 erros-padrão, só janelas que não se sobrepõem (passo 10 d):

| Universo | Variante | Calibração (n = 65) | Validação (n = 19) |
|---|---|---|---|
| orig | profit_gain atual | −0,92% ± 1,74 | −1,31% ± 2,09 |
| orig | D1 | +0,48% ± 1,08 | −0,03% ± 1,44 |
| orig | R2h | +0,61% ± 1,02 | −0,04% ± 1,47 |
| orig | R2i | +0,37% ± 1,09 | +0,06% ± 1,21 |
| sim2 | profit_gain atual | −0,73% ± 1,29 | −1,81% ± 5,54 |
| sim2 | D1 | +0,00% ± 0,74 | +1,00% ± 2,89 |
| sim2 | R2h | −0,14% ± 0,93 | +0,17% ± 3,45 |
| sim2 | R2i | −0,54% ± 1,08 | +0,44% ± 3,11 |
| sim3 | profit_gain atual | −0,77% ± 2,22 | −4,64% ± 2,18 |
| sim3 | D1 | +0,25% ± 1,71 | −0,80% ± 1,48 |
| sim3 | R2h | +0,39% ± 1,81 | −1,47% ± 1,81 |
| sim3 | R2i | +0,31% ± 1,64 | −1,16% ± 1,94 |

**Ciclos no período inteiro** (15/07/2024 → 12/11/2026, 85 ciclos, 15 USDT, início 0/3/6 d):

| Variante | orig | sim2 | sim3 |
|---|---|---|---|
| profit_gain atual | 5,31 / 6,59 / 5,77 (DD 77%) | 5,25 / 4,96 / 4,99 (DD 68%) | 4,70 / 5,06 / 5,54 (DD 85%) |
| D1 | 18,99 / 17,86 / 16,62 (DD 29%) | 17,08 / 13,69 / 16,91 (DD 40%) | 12,86 / 15,65 / 11,41 (DD 63%) |
| R2h | 20,78 / 21,64 / 19,06 (DD 28%) | 12,92 / 9,96 / 12,34 (DD 54%) | 12,09 / 17,88 / 11,52 (DD 60%) |
| R2i | 18,06 / 19,25 / 18,46 (DD 36%) | 10,31 / 9,08 / 10,52 (DD 59%) | 12,66 / 12,76 / 14,50 (DD 61%) |
| segurar a cesta | 7,59 / 7,98 / 7,33 | 4,66 / 4,51 / 5,07 | 10,43 / 11,62 / 10,21 |
| ficar em USDT | 15,00 | 15,00 | 15,00 |

**Concentração por moeda** (orig, run contínuo, soma dos retornos líquidos por trade, em pontos %):

| Variante | Calibração | Validação |
|---|---|---|
| profit_gain atual | 397 trades, −34,8: XRP +32,2 · … · ADA −18,3 · LINK −23,1 | 73 trades, −16,4: LINK +8,1 · POL +7,4 · … · ADA −9,9 |
| D1 | 188 trades, +39,2: **XRP +32,0** · ETH +11,5 · AVAX +10,9 · … · SOL −12,6 | 35 trades, +0,8: POL +11,0 · … · DOGE −7,7 · TRUMP −8,9 |
| R2h | 205 trades, +54,5: **XRP +42,8** · ETH +11,5 · AVAX +10,8 · … · LINK −10,6 | 36 trades, +1,5: POL +11,0 · … · TRUMP −8,9 |
| R2i | 195 trades, +43,4: **XRP +43,5** · AVAX +14,5 · BTC +13,3 · … · LINK −21,2 | 34 trades, +3,6: POL +11,0 · … · TRUMP −8,9 |

**Estresse de execução** (orig; saldo final dos ciclos 0/3/6 d):

| Cenário | Variante | Calibração | Validação |
|---|---|---|---|
| slippage 0,1%/lado | profit_gain atual | 5,09 / 5,08 / 5,13 (bloqueia) | 12,56 / 12,03 / 10,61 |
| slippage 0,1%/lado | D1 | 15,92 / 14,63 / 16,18 | 15,59 / 13,68 / 14,27 |
| slippage 0,1%/lado | R2h | 17,15 / 17,01 / 17,76 | 15,93 / 13,90 / 14,22 |
| slippage 0,1%/lado | R2i | 14,73 / 14,99 / 17,06 | 16,39 / 14,47 / 14,57 |
| só no close (latência) | profit_gain atual | 5,01 / 5,09 / 4,78 (bloqueia) | 11,66 / 10,55 / 9,21 |
| só no close (latência) | D1 | 15,37 / 16,43 / 17,25 | 13,53 / 11,49 / 12,39 |
| só no close (latência) | R2h | 15,68 / 19,22 / 18,89 | 13,81 / 11,80 / 12,31 |
| só no close (latência) | R2i | 14,00 / 16,74 / 15,26 | 13,39 / 11,96 / 12,31 |

**Janelas de 30 d da profit_gain atual** (orig, passo 1 d, 15 USDT): 821 janelas, mediana +0,0%, melhor +37,1%, ≥ +17% em
4,8%, ≥ +10% em 11,8%, negativas em 46%.

## Como reproduzir

```bash
cd /d/binance_trade
export PYTHONUTF8=1 TMP=/d/binance_trade_work/tmp TEMP=/d/binance_trade_work/tmp
PY=.venv/Scripts/python
$PY -m simulation.modo_queda conferir                 # runner de janela == engine.run (modo queda desligado)
$PY -m simulation.modo_queda diagnostico              # trades da calibração × componentes do detector → CSV
$PY -m simulation.modo_queda calibrar --rodada 1 --processos 1   # 19 variantes, só calibração (orig) → CSV
$PY -m simulation.modo_queda calibrar --rodada 2 --processos 1   # 9 variantes
$PY -m simulation.modo_queda congelar --rodadas 1 2 --nomes "..." --justificativa "..."   # já feito: não reescreve
$PY -m simulation.modo_queda validar --processos 1    # congeladas + referências, 3 universos, calib + valid → CSV
$PY -m simulation.modo_queda extras                   # incerteza, período inteiro, concentração, estresse, 30 d
$PY -m pytest -q tests/test_sim_engine.py tests/test_sim_mock_exchange.py
```
Cada avaliação (645 + 187 janelas + 6 séries de ciclos) leva ~2–4 s; o primeiro uso de cada universo monta um cache em
`D:\binance_trade_work\tmp\queda\universo_<universo>.pkl` (~350 MB, ~3 s).

## Arquivos
- `simulation/modo_queda.py` — detector (`QuedaParams`), runner de janela com 15 USDT, ciclos, referências e os modos acima.
- `simulation/modo_queda_variantes.py` — variantes das rodadas 1 e 2, com o diagnóstico que motivou cada uma.
- `simulation/engine.py` — `simulate_position(..., last_bar=None, exit_flags=None)`: fim de janela e saída antecipada;
  `None` = comportamento original (hash dos trades igual).
- `simulation/reports/tese-queda-001-congeladas.json` — lista congelada (22:29), antes da validação.
- `simulation/reports/tese-queda-001-diagnostico-orig.csv`, `tese-queda-001-rodada1-orig.csv`,
  `tese-queda-001-rodada2-orig.csv`, `tese-queda-001-validacao.csv`.
- `.spec/units/UNIT-014-tese-modo-queda.md`.
- Nenhum `simulation/estrategias/tese-queda-NN.json`: nenhuma candidata passou em régua na validação do universo original.

## O que ficou por fazer
- Testar o modo queda por cima de **outros parâmetros da profit_gain** (ex.: os do "+17% em 30 d", que não temos). Exige
  nova lista congelada; os universos e o período de validação já foram vistos, então só valeria com dados novos
  (papel ou dados posteriores a 12/11/2026).
- Se o Micael quiser a proteção mesmo assim: implementar o veto de amplitude (D1/R2c) só no modo papel e medir alguns
  ciclos; nesse desenho, o detector de saída precisa também vetar a entrada.
