# Ensaio 001: o bot real da profit_gain sobre a linha do tempo (T-136, com o pedido extra T-139)

Data: 2026-12-12. Autor: ag-ensaio. Código em `simulation/ensaio/`, testes em `tests/test_ensaio_harness.py`
e JSON por cenário em `simulation/reports/ensaio-001/`.

## Resumo honesto

**O ensaio funciona?** Sim. Pela primeira vez, o código real do bot (`Strategy.scout()` → `scan_market`, o mesmo
`PaperClient` do modo papel, o stub de IA e, depois, a IA determinística do ag-llm) rodou 25 dias de mercado com
relógio simulado e sem rede. Foram 9 janelas históricas, 10 sintéticos adversariais e as configs congeladas do
T-139: 34 rodadas ao todo (46 com as 12 do T-139 completadas depois pelo orquestrador). O bot nunca travou e nunca deixou escapar exceção. As invariantes valeram em todas: saldo
nunca negativo, nenhuma venda sem saldo, nenhuma compra abaixo de 5 USDT, nenhum lookahead e o estado sempre
batendo com a carteira, inclusive depois de 3 reinícios no meio da posição. O stop e o disaster foram respeitados.
Houve **2 marcações** de estouro além da tolerância de 1 p.p.: XRP −8,23% com stop de 7% e ETH −5,98% com stop de
4,92%. Ambas vieram da latência de 1 min numa vela de queda rápida, e não de bug.

**O que quebrou?** Nenhum crash. Achados reais, sem correção no bot:
1. **Poeira de LOT_SIZE come o saldo pequeno.** A venda trunca a quantidade no `stepSize` e deixa sobra de moeda.
   Com 11 USDT, isso pesa: na janela h05, **0,57 USDT (5% da conta)** ficou parado em ADA, LINK e AVAX depois de só
   3 trades. A engine não modela isso. Ver "Bugs e achados".
2. **Sinal efêmero + cooldown de 15 min + vela em formação.** O Porteiro do bot olha a vela de 15m ainda aberta:
   no minuto 0 o volume é 0% e no 5 é cerca de 20%. Na prática, o filtro de volume só passa no fim da vela. Como
   depois de cada veto o bot dorme 15 min, ele perde muitos sinais que a engine pega no fechamento. Exemplo
   reproduzido: LINK em 2026-08-18 02:59, que na engine valeu **+18% e a meta de 13** na config B.
3. **Entrada limit −0,6% (extra do papel):** de 40 a 70% das limits não preencheram. Preencheram 26 de 47 em h02, 6 de 10 em h04, 3 de 10 em h05 e 3 de 6 em h08.
4. Com o veto D1 ligado, o bot passou **85 a 100% do tempo em USDT em 8 das 9 janelas** (na h02, de alta forte, foram 30%) e ficou **sem nenhum trade em 4 das 9 janelas**.

**Toca 13+ em 25 dias?** **Quase nunca.** Com a config padrão (extras do papel ligados e stub), tocou 13 USDT em
**1 de 9 janelas**: h02, a alta pós-eleição de nov/2024 (cesta +110%), no dia 12,4. Tocou 14 no dia 16,0 e nunca
tocou 15. Nas janelas depois de 2026-05-01 (h07, h08, h09), ficou entre 10,68 e 11,00. As configs congeladas do
T-139 tocaram 13 no bot em 2 de 9 janelas (h02 e h04, altas fortes antes de maio/2026), igual à engine, e em nenhuma janela pós-maio; na h08 a engine tocava e o bot não (detalhe abaixo).
**Leitura:** o que a engine mede vale como teto otimista. O bot real entra menos, entra depois e carrega poeira.
**IA determinística do ag-llm × stub.** A determinística aprova muito menos.
   - h02: 8 entradas e +2,31% (46 chamadas ao modelo), contra 26 entradas e +23,48% do stub.
   - h04: 2 entradas e +4,30%, contra 6 entradas e +2,22%.
   - IA devolvendo lixo (JSON quebrado, moeda fora do lote, confiança em texto, markdown) **nunca virou compra**,
     nem no modo determinístico nem no compat.

## Históricos (extras do papel ligados, IA stub)

| cenário | início | regime (cesta) | final USDT | retorno | 13 | 14 | 15 | DD máx | trades | taxas | % em USDT | violações | tempo |
|---|---|---|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| h01_2024-08 | 2024-08-01 | lateral (-4%) | 11.12 | +1.13% | não | não | não | 1.9% | 1 | 0.021 | 98% | 0 | 563s |
| h02_2024-11 | 2024-11-05 | alta (+110%) | 13.58 | +23.48% | sim (d12.4) | sim (d16.0) | não | 12.2% | 26 | 0.577 | 30% | 0 | 891s |
| h03_2025-02 | 2025-02-01 | queda (-29%) | 11.00 | +0.00% | não | não | não | 0.0% | 0 | 0.000 | 100% | 0 | 852s |
| h04_2025-04 | 2025-04-20 | alta (+33%) | 11.24 | +2.22% | não | não | não | 6.2% | 6 | 0.127 | 85% | 0 | 764s |
| h05_2025-10 | 2025-10-01 | queda (-12%) | 10.75 | -2.28% | não | não | não | 8.1% | 3 | 0.065 | 97% | 0 | 762s |
| h06_2026-02 | 2026-02-01 | queda (-9%) | 11.00 | +0.00% | não | não | não | 0.0% | 0 | 0.000 | 100% | 0 | 633s |
| h07_2026-05 | 2026-05-05 | lateral (-7%) | 11.00 | +0.00% | não | não | não | 0.0% | 0 | 0.000 | 100% | 0 | 597s |
| h08_2026-08 | 2026-08-01 | alta (+33%) | 10.68 | -2.90% | não | não | não | 7.8% | 2 | 0.055 | 96% | 0 | 592s |
| h09_2026-10 | 2026-10-15 | queda (-17%) | 11.00 | +0.00% | não | não | não | 0.0% | 0 | 0.000 | 100% | 0 | 508s |

## Históricos sem extras (veto D1 e entrada limit desligados = comportamento do modo real)

| cenário | início | regime (cesta) | final USDT | retorno | 13 | 14 | 15 | DD máx | trades | taxas | % em USDT | violações | tempo |
|---|---|---|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| h02_2024-11_semextras | 2024-11-05 | alta (+110%) | 12.77 | +16.11% | não | não | não | 10.1% | 28 | 0.590 | 42% | 1 | 797s |
| h04_2025-04_semextras | 2025-04-20 | alta (+33%) | 12.17 | +10.66% | não | não | não | 5.6% | 11 | 0.252 | 47% | 0 | 844s |
| h05_2025-10_semextras | 2025-10-01 | queda (-12%) | 10.10 | -8.19% | não | não | não | 22.5% | 24 | 0.491 | 32% | 0 | 1040s |
| h07_2026-05_semextras | 2026-05-05 | lateral (-7%) | 11.00 | +0.00% | não | não | não | 0.0% | 0 | 0.000 | 100% | 0 | 428s |
| h08_2026-08_semextras | 2026-08-01 | alta (+33%) | 10.71 | -2.61% | não | não | não | 9.2% | 6 | 0.143 | 94% | 0 | 432s |
| h09_2026-10_semextras | 2026-10-15 | queda (-17%) | 10.26 | -6.72% | não | não | não | 14.8% | 20 | 0.398 | 31% | 1 | 1517s |

## Históricos com a IA determinística do ag-llm

| cenário | início | regime (cesta) | final USDT | retorno | 13 | 14 | 15 | DD máx | trades | taxas | % em USDT | violações | tempo |
|---|---|---|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| h02_2024-11_iadet | 2024-11-05 | alta (+110%) | 11.25 | +2.31% | não | não | não | 10.7% | 8 | 0.160 | 72% | 0 | 506s |
| h04_2025-04_iadet | 2025-04-20 | alta (+33%) | 11.47 | +4.30% | não | não | não | 1.4% | 2 | 0.044 | 99% | 0 | 403s |

## Sintéticos adversariais

| cenário | início | regime (cesta) | final USDT | retorno | 13 | 14 | 15 | DD máx | trades | taxas | % em USDT | violações | tempo |
|---|---|---|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| s01_crash30_posicao | 2025-04-20 |  | 10.84 | -1.42% | não | não | não | 1.9% | 1 | 0.021 | 99% | 0 | 228s |
| s02_pump_dump | 2025-04-20 |  | 9.71 | -11.69% | não | não | não | 13.9% | 3 | 0.062 | 93% | 0 | 240s |
| s03_lateral_estreita | 2025-04-20 |  | 11.00 | +0.00% | não | não | não | 0.0% | 0 | 0.000 | 100% | 0 | 428s |
| s04_pavio_12 | 2025-04-20 |  | 11.85 | +7.72% | não | não | não | 7.1% | 3 | 0.065 | 94% | 0 | 178s |
| s05_sangria | 2025-04-20 |  | 11.50 | +4.59% | não | não | não | 1.0% | 3 | 0.065 | 96% | 0 | 625s |
| s06_buraco_ticker | 2025-04-20 |  | 11.37 | +3.37% | não | não | não | 3.1% | 2 | 0.044 | 92% | 0 | 206s |
| s07_ordem_recusada | 2025-04-20 |  | 11.30 | +2.70% | não | não | não | 1.9% | 1 | 0.022 | 97% | 0 | 158s |
| s08_reinicio | 2025-04-20 |  | 11.38 | +3.44% | não | não | não | 3.0% | 2 | 0.054 | 93% | 0 | 258s |
| s09_ia_lixo_det | 2025-04-20 |  | 11.00 | +0.00% | não | não | não | 0.0% | 0 | 0.000 | 100% | 0 | 108s |
| s10_ia_lixo_compat | 2025-04-20 |  | 11.00 | +0.00% | não | não | não | 0.0% | 0 | 0.000 | 100% | 0 | 104s |

## T-139: configs congeladas no bot real (papel, 11 USDT, trava de meta externa em 13)

Completado pelo orquestrador às 20:30: as 9 janelas rodaram no bot para A (trail 8/2.5 D1) e B (trail 20/6 D1).

| janela | regime (cesta) | bot A | bot B | engine A | engine B |
|---|---|---:|---:|---:|---:|
| h01_2024-08 | lateral (-4%) | 11.29 | 11.29 | 11.30 | 11.30 |
| h02_2024-11 | alta (+110%) | **13.05 (tocou d8,6)** | **13.01 (tocou d5,1)** | **13.00** | **13.00** |
| h03_2025-02 | queda (-29%) | 11.00 (0 compras) | 11.00 (0 compras) | 11.00 | 11.00 |
| h04_2025-04 | alta (+33%) | **13.03 (tocou d22,6)** | **13.00 (tocou d22,6)** | **13.00** | 12.46 |
| h05_2025-10 | queda (-12%) | 10.46 | 10.46 | 10.27 | 10.27 |
| h06_2026-02 | queda (-9%) | 11.00 (0 compras) | 11.00 (0 compras) | 11.00 | 11.00 |
| h07_2026-05 | lateral (-7%) | 11.00 (0 compras) | 11.00 (0 compras) | 11.00 | 11.00 |
| h08_2026-08 | alta (+33%) | 10.71 (LINK aberta) | 10.71 (LINK aberta) | 12.12 | **13.00** |
| h09_2026-10 | queda (-17%) | 11.00 (0 compras) | 11.00 (0 compras) | 11.00 | 11.00 |
| **média** | | **11.39** | **11.39** | 11.52 | 11.45 |
| **tocou 13** | | 2/9 | 2/9 | 2/9 | 2/9 |

Notas do T-139:

- **Concordância bot × engine em "tocou 13":** A 9/9; B 7/9 (h04: o bot tocou 13,00 e a engine parou em 12,46; h08: a engine tocou e o bot não).
- **Os toques só vieram em altas fortes anteriores a maio/2026** (h02, h04), que ficam no período de calibração. Nas 3 janelas pós-maio, nenhuma config tocou 13 no bot. Na h08 (alta +33%) as duas configs compraram LINK em 08-22 15:28, perto do topo, e terminaram em 10,71; a engine entrou em 08-18 03:00 e B tocou 13 em 08-21. O bot perdeu esse sinal (achado 2).
- **Proteção na queda confirmada no bot:** em h03, h06 e h09 (quedas de -9% a -29%) o D1 manteve A e B 100% em USDT; em h05 perderam 4,9% (engine: 6,6%).
- **Poeira na trava:** em A/h02 a trava não conseguiu vender DOGE e LINK (0,26 USDT ao todo, abaixo da ordem mínima de 5 USDT): 2 registros `trava_meta_nao_vendeu` (achado 1). Em h05 sobraram 0,17 USDT em AVAX.
- Os números de 9 janelas escolhidas não são estatística: servem para confirmar que o bot reproduz a engine. A taxa de toque vem da validação da engine (513 janelas).

## Paridade (bot real sem extras × engine, 11 USDT, 25 d)

| janela | bot trades | bot retorno | engine trades | engine retorno | casados (±2 h, mesma moeda) | só bot | só engine |
|---|---:|---:|---:|---:|---:|---:|---:|
| h02_2024-11 | 28 | +16.11% | 29 | +28.89% | 10 | 18 | 19 |
| h04_2025-04 | 11 | +10.66% | 13 | +13.01% | 6 | 6 | 7 |
| h05_2025-10 | 24 | -8.19% | 19 | -16.94% | 4 | 20 | 15 |
| h07_2026-05 | 0 | +0.00% | 0 | +0.00% | 0 | 0 | 0 |
| h08_2026-08 | 6 | -2.61% | 10 | +2.25% | 2 | 5 | 8 |
| h09_2026-10 | 20 | -6.72% | 21 | -13.55% | 6 | 14 | 15 |

## IA: stub × determinística (ag-llm), extras ligados

| janela | stub: entradas / retorno | determinística: entradas / retorno / chamadas ao modelo |
|---|---|---|
| h02_2024-11 | 26 / +23.48% | 8 / +2.31% / 46 |
| h04_2025-04 | 6 / +2.22% | 2 / +4.30% / 21 |

## Violações

- **h02_2024-11_semextras** 2024-11-29 23:59 `stop_estourado`: XRP perdeu -8.23% com stop 7.00% (saída 2024-11-24 12:32, STOP_LOSS_DINAMICO)
- **h09_2026-10_semextras** 2026-11-08 23:59 `stop_estourado`: ETH perdeu -5.98% com stop 4.92% (saída 2026-11-08 21:49, STOP_LOSS_DINAMICO)

## Divergências bot real × engine: o que medimos na reimplementação vale?

Na tabela "Paridade", os dois lados rodam sem extras e com 11 USDT. Um trade conta como "casado" quando tem a mesma
moeda e entrada a até 2 h de distância. Em resumo, **a engine acerta a direção, mas é otimista**. Os trades casados
têm resultado parecido; o bot faz trades diferentes e perde parte dos que a engine faz. Por ordem de impacto:

1. **Momento da decisão (o maior efeito).**
   - Engine: decide no fechamento de cada vela de 15m, com a vela inteira.
   - Bot: decide quando o scout cai fora do cooldown e usa a vela **em formação**. O volume parcial reprova o
     início da vela, e a EMA e a Bollinger mexem a cada minuto.
   - Resultado: em h02 e h04, só de 1/3 a 1/2 dos trades casam. Os casados entram, em média, 12 a 16 min depois da
     engine. Os não casados se dividem em dois grupos: sinais da engine que o bot perdeu (cooldown de 15 min depois de
     cada veto) e sinais que só o bot viu (cruzamentos dentro da vela que reprovam no fechamento).
   Nas janelas de queda (h05 e h09), isso **protege** o bot: −8,2% contra −16,9% da engine e −6,7% contra −13,6%.
   Nas de alta, **custa**: h02 +16,1% contra +28,9%, h04 +10,7% contra +13,0%. A engine superestima tanto o ganho
   quanto a perda: é mais "alavancada" no sinal.
2. **Retorno dos casados é parecido** (TAKE_PROFIT de +1 a +2% nos dois). Há exceções de caminho: DOGE em
   2024-11-16 deu −7,24% no bot (stop) e +1,01% na engine, com entradas a minutos de distância e preços diferentes.
3. **Stop.**
   - Engine: executa exatamente no nível do stop.
   - Bot: vende no primeiro scout depois do cruzamento. Medido: de 0,1 a 1,23 p.p. além do stop.
   - Os piores casos foram XRP em 2024-11-24 (−8,23% com stop de 7%) e ETH em 2026-11-08 (−5,98% com stop de 4,92%), em velas de queda rápida. Estão acima da tolerância
     de 1 p.p. e aparecem como violação, mas é latência de 1 min, não bug.
4. **Poeira de LOT_SIZE** (achado 1). A engine compra e vende frações exatas. O bot carrega de 0,1 a 0,6 USDT de
   poeira depois de algumas dezenas de trades. Em 11 USDT, isso vale de 1 a 5 p.p. de retorno.
5. **Extras do papel** (fora da paridade, mas medidos nos históricos com extras).
   - A entrada limit de −0,6% deixa de preencher de 40 a 70% das vezes.
   - O veto D1 deixa o bot em USDT de 85 a 100% do tempo.
   - Em alta forte (h02), os extras ajudaram: com extras 13,58 (tocou 13 e 14); sem extras 12,77 (não tocou 13).
   - Em h04 atrapalharam: com extras 11,24; sem extras 12,17.

## Bugs e achados no bot (nada foi corrigido; vão para o orquestrador)

1. **Poeira de LOT_SIZE com saldo pequeno.** Isto é comportamento real da Binance, mas a engine não o modela.
   - **Reprodução** (h05, AVAX, `stepSize` 0,01). A limit compra 0,36 AVAX. A taxa de 0,1% é cobrada na moeda base,
     então o saldo vira 0,35964. A venda do stop manda `format_decimal(0,35964, 0,01)` = 0,35, e sobram
     0,00964 AVAX ≈ **0,28 USDT (2,6% de 11 USDT)** que não podem ser vendidos (< 5 USDT).
   - **Efeito medido.** Na janela h05, depois de 3 trades, a carteira tinha 10,33 USDT + ADA 0,087 + LINK 0,0095 +
     AVAX 0,0096. A poeira valia cerca de 0,57 USDT no dia 8. No dia 25, depois da queda de outubro, valia menos:
     é por isso que a h05 terminou em 10,75 e não em 10,87.
   - **Por que importa.** O teto de poeira por trade é um `stepSize` × preço: BTC 0,00001 ≈ 1 USDT, BNB 0,001 ≈ 0,6,
     AVAX e LINK 0,01 ≈ 0,2 a 0,3. Com 11 USDT e 3 trades por dia, isso pesa de 1 a 9% por trade nas moedas caras.
     A poeira só volta quando o bot compra a mesma moeda de novo, porque a venda seguinte leva o saldo livre inteiro.
   - **Opções para o Micael decidir:** pagar taxa em BNB, sair de BTC e BNB com saldo < 50 USDT, ou contar a poeira
     no P/L. Sem quantificação nas configs, a recomendação é **não mexer agora, só medir**.
2. **Sinal efêmero perdido pelo cooldown + vela em formação.** O Porteiro usa a última linha do `get_klines` (a vela
   de 15m aberta). O filtro de volume (≥ 80% da média das 10 anteriores) quase só passa no fim da vela.
   - **Reprodução:** `python -m simulation.ensaio.sonda t139B_h08_2026-08 LINK "2026-08-18 03:00"`
     (o script chama `get_enriched_data` no replay):

     | instante | resultado |
     |---|---|
     | 02:59:59 | tudo passa: volume 342%, EMA −1,16%, queda −1,77 ≤ −1,63, BB, regime ok |
     | 03:00 | volume 0%, não passa |
     | 03:05 | volume 20%, não passa |
     | 03:14 | EMA −0,93%, não passa |

   - O sinal vive poucos minutos. Se o scout cai no cooldown de 15 min do veto anterior, o bot perde o sinal.
     A engine pegou esse trade (+18,4%, trava de meta na config B), e o bot entrou em LINK só 4 dias depois, no topo.
   - É o principal motivo de o bot fazer menos trades que a engine (ver paridade).
3. **Ordem recusada não arma cooldown.** Se a corretora recusa a compra (`place_limit_entry` ou
   `execute_real_trade` devolvem False), o próximo scout chama a IA de novo. Com o Gemini real, uma corretora fora do
   ar vira uma chamada de IA por minuto. Medido em s07: 6 chamadas de IA, 3 limits recusadas e 1 entrada.
4. **`FallDetector(clock=time.time)`.** O default é avaliado na importação, e o patch de `time` no módulo não o
   alcança. Não é bug ao vivo, mas quem testar precisa injetar `fall_detector.clock`, como o harness faz.
5. **Recompra imediata depois do stop.** Não existe cooldown depois de STOP_LOSS.
   - No s04 (pavio de −12%), o bot tomou stop de −4,69% e recomprou 3 min depois, no fundo do pavio (+11,55%).
   - No s02 (pump-and-dump), comprou duas vezes durante a queda de −35%: −7,28% no stop e −6,03% na saída D1.
   - Ou seja, depende da sorte do caminho. É o "pegar a faca" previsto.

## Como o ensaio funciona

- **Código real.** Roda a classe `Strategy` de `binance_trade_bot/strategies/profit_gain_strategy.py` chamando
  `scout()` (o mesmo método que o `SafeScheduler` chama a cada 60 s). Nada em `binance_trade_bot/` foi alterado.
- **Montagem igual à do modo papel**, sem ler `user.cfg`: config em memória com `PAPER_MODE=True`, `STATE_DIR`
  temporário em `D:\binance_trade_work\tmp\ensaio\`, `PROFIT_GAIN_PARAMS` e `AI_ANALYZER_FACTORY`
  (padrão `PaperStubAnalyzer`). O cliente é o `PaperClient` de verdade (carteira `PaperWallet`, taxa de 0,1%,
  slippage de 0,05%, ordem mínima de 5 USDT, compra limit com reserva e fill só se atravessar 0,05%), sobre um
  cliente público de replay (`simulation/ensaio/mercado.py`) que serve klines, ticker 24h e exchangeInfo a partir
  da linha do tempo. Nada de rede.
- **Relógio simulado.** `time.time`, `time.sleep` (avança o relógio) e `datetime.now` (hora de Brasília, UTC−3, igual
  à engine) são trocados só no namespace do módulo da estratégia, e o patch é desfeito no fim. O `FallDetector`
  recebe o relógio por atributo, porque o default `clock=time.time` é avaliado na importação.
- **Linha do tempo.** Velas de 15m de `data/sim`. Dentro de cada vela, o preço segue um caminho linear por minuto,
  O → mínima (min 5) → máxima (min 10) → fechamento (min 15). É a ordem pior para quem está comprado.
  1h, 4h e 1d são agregados das velas de 15m, e o 1d anterior a 2024-07 vem do arquivo diário.
- **Sem lookahead.** O `get_klines` devolve só velas fechadas e mais **a vela em formação**, montada com o caminho
  percorrido até o minuto atual: máxima e mínima parciais, preço atual e volume proporcional ao tempo. É o que a
  Binance devolve. Toda linha servida é conferida, e um teste cobre isso.
- **Quando o bot roda.** Há um scout nos minutos 0, 5, 10 e 15 de cada vela. Fora de operação, roda também um scout no
  primeiro minuto depois do fim do cooldown da IA, como faria o scout de 60 s. Com posição aberta, roda um scout
  extra no minuto em que o preço cruza o stop, o disaster ou o recuo do trailing, ou faz pico novo acima da ativação
  do trailing. Cada mineração cobra 11 s de latência no relógio (1 s por moeda), para a fase do scout dentro da vela
  andar como ao vivo.
- **Acelerações declaradas.** Cada uma tem a prova de que não muda nenhuma decisão.
  1. `cooldown_mining_every_n_scouts=10000`. A mineração "de UI" durante o cooldown da IA não decide nada, porque o
     scan retorna antes da IA quando `time < ai_cooldown_until`.
  2. **Pré-filtro folgado** (`prefiltro.py`). Só são mineradas as moedas que passam numa versão afrouxada do
     Porteiro: EMA < 0% em vez de −1%, volume ≥ 70% em vez de 80%, Bollinger com 0,8 × o desvio e queda ≥ 0,3 × o
     mínimo exigido em ATR. Uma moeda barrada pelo pré-filtro não passaria no Porteiro real, então o lote da IA,
     o Tribunal e o veto "nenhuma candidata" ficam idênticos. Fora de operação e com USDT < 5, a lista é completa,
     porque a recuperação de estado olha todas as moedas. O modo `--auditoria` minera tudo e lista toda candidata
     real que o pré-filtro teria barrado.
  Motivo: `get_enriched_data` custa cerca de 120 ms por moeda (pandas_ta), ou seja, 1,3 s por scout com 11 moedas.
  Sem essas acelerações, uma janela de 25 dias levaria horas.

## Como plugar outro analisador de IA e outros parâmetros

```python
from simulation.ensaio.harness import Scenario, EnsaioRun, run_scenario

# 1) IA pronta por nome: "stub" (padrão), "deterministica" (ag-llm:
#    offline_analyzer_factory(decision_mode="deterministico", cache_ttl_seconds=900, clock=relógio simulado)),
#    "lixo_deterministico" / "lixo_compat" (cliente devolvendo lixo).
run_scenario(Scenario(name="x", start="2026-05-05", days=25, ia="deterministica"))

# 2) Qualquer fábrica logger -> analisador (analyze_batch / analyze_swap):
run_scenario(Scenario(name="x", start="2026-05-05", analyzer_factory=MinhaFabrica))

# 3) Fábrica que precisa do relógio simulado:
run = EnsaioRun(Scenario(name="x", start="2026-05-05"))
run.config.AI_ANALYZER_FACTORY = offline_analyzer_factory(decision_mode="deterministico", clock=run.clock)
report = run.run(); run.cleanup()

# 4) Parâmetros: a seção [profit_gain] do user.cfg, lida pelo MESMO loader do bot (rejeita chave inválida):
run_scenario(Scenario(name="x", start="2026-05-05", params_cfg={"trailing_activation_pct": 8.0, ...}))
#    ou campos diretos: Scenario(params_overrides={"trailing_drop_pct": 2.5}), ou EnsaioRun(s, params=ProfitGainParams(...))
# 5) Trava de meta externa (T-139): Scenario(goal_lock=13.0). Ao tocar 13 USDT líquidos a mercado, vende tudo e para.
```

`extras=False` desliga o veto D1 e a entrada limit (é o comportamento do modo real). Para adicionar cenários, use
`simulation/ensaio/cenarios.py`. As deformações disponíveis são `scale_prices`, `compress_range`, `wick` e
`drop_bars`, e os gatilhos `deform` (no início) e `on_first_position` (na 1ª entrada).

## Tempo por janela (desempenho)

- Uma janela de 25 dias leva **de 7 a 15 min** nesta máquina (4 núcleos), rodando 4 janelas em paralelo.
  Exemplos: 428 a 891 s nas históricas, 104 a 625 s nos sintéticos de 8 a 25 dias.
  Rodando sozinha, 1,5 dia leva 29 s, o que dá cerca de 8 min por janela de 25 dias.
- Por janela: cerca de 11 400 scouts do bot real, mais 300 a 1 900 scouts de alarme de stop/trailing e de 2 600 a
  7 500 mineradas de moeda.
- O custo é quase todo de `get_enriched_data` (pandas_ta, 120 ms por moeda). Sem as duas acelerações, seriam horas
  por janela.
- A meta de "poucos minutos" **não foi atingida**. Para chegar lá, faltaria um cache das métricas por (moeda, vela).
  Esse cache mudaria o bot, porque o bot recalcula a vela em formação a cada minuto.
- **Validação da aceleração:** `--auditoria` em h04 (1,5 dia, minerando todas as moedas em todo scout) deu
  **0 candidatas perdidas pelo pré-filtro**. O resultado (1 trade XRP, 11,19 USDT) foi idêntico ao rodado com o
  pré-filtro. Uma auditoria mais longa, cobrindo uma janela inteira, ficou para depois.

## Limitações (o que este ensaio NÃO prova)

- O caminho dentro da vela é sintético: linear O→L→H→C por minuto. Pavios reais mais rápidos dariam estouro de stop
  um pouco maior.
- O volume da vela em formação é proporcional ao tempo decorrido; ao vivo ele chega em rajadas.
- Os `stepSize`/`tickSize` são aproximações dos da Binance (tabela em `mercado.py`).
- POL e TRUMP não existem antes de 2024-09 e 2025-01. O bot loga "Invalid symbol", que é o comportamento real.
- Nas 9 janelas, a IA de entrada foi o stub do papel, que aprova a candidata mais esticada com confiança de 92.
  A IA determinística do ag-llm rodou só em h02 e h04 (ver tabela).
- O Tribunal de swap nunca aprovou (o stub sempre diz HOLD), então o caminho de swap não foi exercitado.
- Paridade (sem extras): rodou em 6 das 9 janelas. Faltaram h01, h03 e h06 (rodar com `--grupo semextras`).
- T-139: as configs A e B rodaram no bot nas 9 janelas (as 6 que faltavam foram completadas pelo orquestrador às 20:30).
  Os valores da engine para as 9 janelas estão em `simulation/reports/ensaio-001/engine_resultados.json`.

## Como reproduzir

```bash
cd /d/binance_trade
export TMP=/d/binance_trade_work/tmp TEMP=/d/binance_trade_work/tmp
PY=/d/binance_trade_work/venv313/Scripts/python      # o .venv não tem pandas_ta
$PY -m simulation.ensaio.rodar --listar
$PY -m simulation.ensaio.rodar --cenario h02_2024-11                 # uma janela (cerca de 8 min)
$PY -m simulation.ensaio.rodar --grupo historico --processos 4       # 9 janelas
$PY -m simulation.ensaio.rodar --grupo sintetico semextras iadet t139 --processos 4
$PY -m simulation.ensaio.rodar --cenario h04_2025-04 --dias 1.5 --auditoria   # confere o pré-filtro
$PY -c "from simulation.ensaio.paridade import engine_all; engine_all()"     # lado engine (paridade + T-139)
$PY -m simulation.ensaio.relatorio                                   # tabelas deste relatório
$PY -m pytest -q tests/test_ensaio_harness.py
```
