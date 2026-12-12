# E10: relatório final. Dá para transformar 11 USDT em 13+ em 25 dias?

Data: 12/12/2026, de 17:16 a 22:16 (5 h de autonomia). Autor: orquestrador.
Este documento consolida três relatórios:

- [objetivo-25d-001.md](objetivo-25d-001.md): configurações e metas na engine, com calibração e validação separadas;
- [ia-deterministica-001.md](ia-deterministica-001.md): LLM determinístico;
- [ensaio-001.md](ensaio-001.md): o código real do bot rodando sobre a linha do tempo de 11 moedas, com relógio
  simulado e sem rede.

## 1. Veredito

**Não. Com a estratégia atual, só mexendo em configuração, o objetivo não é alcançável de forma confiável.**

- Na simulação, a melhor configuração congelada antes da validação foi a **trail 8/2.5 + veto D1**:
  - toca 13 USDT em **8%** das janelas de 25 dias, 14 em 3% e 15 em 0,4%;
  - termina, em média, com **10,95**. Ficar em USDT dá 11,00.
- A configuração que mais se aproxima é a **trail 20/6 + D1**:
  - toca 13 em **24%**, 14 em 6% e 15 em 5,5%;
  - termina, em média, com **11,17**;
  - essa vantagem fica no limite do ruído (~2 erros-padrão).
- No **bot real**, o resultado é pior que na simulação:
  - ele entra menos e mais tarde;
  - a "poeira" de venda come até 5% de uma conta de 11 USDT;
  - nas janelas pós-maio/2026, **nenhuma** configuração tocou 13 no bot;
  - nas 9 janelas, as duas configs congeladas tocaram 13 em 2 (altas de +110% e +33%), igual à engine, com média de
    11,39 no bot contra 11,00 de ficar parado. A média vale só para essas 9 janelas escolhidas, não é estatística.

A estratégia funciona como software: zero crash, zero violação de saldo, e ela retoma a posição depois de reinício.
Ela **não tem vantagem por trade** suficiente para +18% em 25 dias:

- hoje faz **−0,09%** líquido por trade;
- precisaria de **+1,10%**.

Isso não se corrige com `user.cfg`.

## 2. O teto: quanto o mercado oferece em 25 dias

Foram 825 janelas de 25 dias nas 11 moedas, com taxas, olhando o futuro: o melhor caso possível, não uma estratégia.

| Meta | Melhor moeda (sabendo o futuro) toca | Moeda mediana toca | Cesta termina acima |
|---|---:|---:|---:|
| 13 (+18%) | 74% | 24% | 12% |
| 14 (+27%) | 56% | 13% | 9% |
| 15 (+36%) | 44% | 9% | 5% |

A cesta no dia 25 tem mediana de −1,7%, P10 de −19,8% e P90 de +25,2%.

**Leitura:** só quem acerta a moeda certa na hora certa bate a meta na maioria das janelas. Uma moeda típica sobe
+18% em 1 de cada 4 janelas. Uma estratégia sem previsão real fica perto da moeda mediana, e é isso que medimos.

## 3. Resultado na engine (validação: 513 janelas, 3 universos, sem reajuste)

| Configuração | Toca 13 | Toca 14 | Toca 15 | Esperado no dia 25 (com trava em 13) | Abaixo de 9 |
|---|---:|---:|---:|---:|---:|
| Ficar em USDT | — | — | — | 11,00 | 0% |
| profit_gain padrão | 8% | — | — | 10,43 | 13,5% |
| **trail 8/2.5 + D1** (melhor congelada) | 8,2% | 3,3% | 0,4% | 10,95 | 1,4% |
| **trail 20/6 + D1** (mais perto da meta) | 24% | 6% | 5,5% | 11,17 | 1,8% |
| trail 20/6 sem D1 | 29% | — | — | 10,96 | 15% |

**Ciclos seguidos (~1 ano, 14 ciclos de 25 dias):**

| Configuração | orig | sim2 | sim3 |
|---|---:|---:|---:|
| profit_gain padrão | 6,4 | 9,4 | 6,2 |
| trail 8/2.5 + D1 com trava | 12,13 | 10,47 | 8,94 |

O universo orig coincide com o período em que a trail 8/2.5 + D1 foi escolhida. **Não existe juros compostos de +18%
por ciclo.**

Diagnóstico (profit_gain padrão, ~16 trades em 25 dias):

| Saída | Fatia dos trades | Resultado |
|---|---:|---:|
| Pelo trailing | 78% | +1,41% |
| Pelo stop | 22% | −5,49% |
| **Média líquida** | | **−0,09% por trade** |

O sinal de entrada (Porteiro + IA) dá ~+0,2% bruto por trade, contra 0,3% de custo de ida e volta (taxa 0,1% +
slippage 0,05% por lado).

## 4. Resultado no bot real (ensaio)

### 4.1 O bot funciona? Sim

- Foram 46 rodadas:
  - 9 janelas históricas com os extras do papel;
  - 6 janelas sem os extras;
  - 2 com a IA determinística;
  - 10 cenários sintéticos adversariais;
  - 18 rodadas do T-139 (as 2 configs congeladas nas 9 janelas);
  - 1 auditoria.
- Em todas, as invariantes valeram a cada tick:
  - saldo nunca negativo;
  - nenhuma venda sem saldo;
  - nenhuma compra abaixo de 5 USDT;
  - nenhum lookahead;
  - o estado bateu com a carteira, inclusive em 3 reinícios no meio da posição.
- Duas saídas pelo stop passaram 1–1,3 p.p. do nível (−8,23% com stop de 7%; −5,98% com stop de 4,92%). Foi
  latência de 1 minuto numa vela de queda rápida, não bug.
- Sintéticos adversariais:

  | Cenário | Saldo final | O que aconteceu |
  |---|---:|---|
  | Crash de −30% com posição aberta | 10,84 | saiu pelo D1 a −0,85% |
  | Pump-and-dump | 9,71 | comprou 2× na queda (achado 5) |
  | Pavio de −12% | 11,85 | saiu pelo stop e recomprou no fundo |
  | Buraco de 2 h no ticker + 5% de erros de conexão | 11,37 | nenhuma exceção |
  | IA devolvendo lixo (JSON quebrado, moeda fora do lote, markdown) | — | **0 compras** |

### 4.2 Toca 13? Quase nunca

| Janela (início) | Regime da cesta | Papel padrão (D1 + limit) | Modo real (sem extras) |
|---|---|---:|---:|
| h01 2024-08 | lateral −4% | 11,12 | — |
| h02 2024-11 | alta +110% | **13,58 (tocou 13 e 14)** | 12,77 |
| h03 2025-02 | queda −29% | 11,00 (0 trades) | — |
| h04 2025-04 | alta +33% | 11,24 | 12,17 |
| h05 2025-10 | queda −12% | 10,75 | 10,10 (DD 22,5%) |
| h06 2026-02 | queda −9% | 11,00 (0 trades) | — |
| h07 2026-05 | lateral −7% | 11,00 (0 trades) | 11,00 |
| h08 2026-08 | alta +33% | 10,68 | 10,71 |
| h09 2026-10 | queda −17% | 11,00 (0 trades) | 10,26 |

**Bot × engine** (sem extras, 5 das 6 janelas): a engine superestima o resultado nos dois sentidos.

| Janela | Bot | Engine |
|---|---:|---:|
| h02 | +16% | +29% |
| h05 | −8% | −17% |
| h08 | −2,6% | +2,3% |

Os trades que coincidem têm resultado parecido; o bot entra de 12 a 16 minutos depois.

### 4.3 Verificação cruzada das configs congeladas no bot (T-139, trava externa em 13)

As 9 janelas, no bot real e na engine:

| Janela | Regime da cesta | Bot A | Bot B | Engine A | Engine B |
|---|---|---:|---:|---:|---:|
| h01 2024-08 | lateral −4% | 11,29 | 11,29 | 11,30 | 11,30 |
| h02 2024-11 | alta +110% | **13,05 (dia 8,6)** | **13,01 (dia 5,1)** | **13,00** | **13,00** |
| h03 2025-02 | queda −29% | 11,00 | 11,00 | 11,00 | 11,00 |
| h04 2025-04 | alta +33% | **13,03 (dia 22,6)** | **13,00 (dia 22,6)** | **13,00** | 12,46 |
| h05 2025-10 | queda −12% | 10,46 | 10,46 | 10,27 | 10,27 |
| h06 2026-02 | queda −9% | 11,00 | 11,00 | 11,00 | 11,00 |
| h07 2026-05 | lateral −7% | 11,00 | 11,00 | 11,00 | 11,00 |
| h08 2026-08 | alta +33% | 10,71 | 10,71 | 12,12 | **13,00** |
| h09 2026-10 | queda −17% | 11,00 | 11,00 | 11,00 | 11,00 |
| **Média** | | **11,39** | **11,39** | 11,52 | 11,45 |
| **Tocou 13** | | 2 de 9 | 2 de 9 | 2 de 9 | 2 de 9 |

- **O bot reproduz a engine.**
  - Em "tocou 13", A concorda em 9 de 9 janelas e B em 7 de 9.
  - A engine é um pouco otimista na média (+0,06 a +0,13 USDT por janela).
- **Só houve toque nas altas fortes antes de maio/2026** (h02 e h04). Esse período é o mesmo em que as configs foram
  escolhidas.
- **Nas 3 janelas pós-maio, nenhuma config tocou 13 no bot.**
  - Na h08, uma alta de +33%, o bot perdeu o sinal de LINK que a engine pegou (achado do "sinal efêmero").
  - O bot comprou só 4 dias depois, perto do topo.
- **Na queda, o veto D1 protegeu no bot como na engine.**
  - Ficou 100% em USDT em h03, h06 e h09.
  - Perdeu 4,9% em h05, contra 6,6% na engine.
- **A poeira apareceu também na trava.** Em A/h02 sobraram 0,26 USDT invendáveis, abaixo da ordem mínima de 5 USDT.

São 9 janelas escolhidas, então isto não é estatística. Serve para confirmar que o bot faz o que a engine diz. A taxa de
toque confiável continua sendo a da validação da engine: 8% para A e 24% para B.

### 4.4 IA determinística × stub (oráculo que aprova tudo)

| Janela | Stub | Determinística |
|---|---|---|
| h02 | 26 entradas, +23,5% | 8 entradas, +2,3% |
| h04 | 6 entradas, +2,2% | 2 entradas, +4,3% |

A determinística aprova bem menos. Com 2 janelas não dá para dizer se ela é melhor ou pior em resultado. É mais seletiva
e nunca compra com resposta inválida.

## 5. LLM determinístico (pedido explícito): o que foi feito

Arquivos: `binance_trade_bot/models/decision_gate.py` (novo) e `ai_agent.py`, com 53 testes em
`tests/test_ai_deterministic.py`.

- **A saída não é mais texto livre.**
  - O Gemini preenche um **checklist com enum**: 7 critérios por moeda, cada um SIM, NÃO ou INCONCLUSIVO, com um código
    de motivo de uma lista fixa.
  - O **código** soma os pontos e decide PERMITIR ou NEGAR.
  - O modelo não escolhe a confiança.
- **A compreensão é ancorada nos dados.** Se o modelo marcar SIM num critério que os indicadores do dossiê contradizem,
  o código rebaixa para NÃO.
- **Mesma entrada, mesma resposta.**
  - Entrada canônica, com moedas e chaves ordenadas e números arredondados, mais um hash.
  - Cache por hash por 15 min.
  - `temperature=0`, `top_k=1`, 1 candidato, `seed=42` e thinking desligado.
  - Prova: 100 redações equivalentes dão **1 decisão única**, e 20 permutações da entrada dão o mesmo hash.
  - `top_p` foi tirado da chamada, porque é redundante e nunca foi testado na API.
- **Fail-closed.** Qualquer resposta fora do schema vira NEGAR ou HOLD com confiança 0; timeout ou 503 vira
  `ERROR_503`. Os 13 tipos de lixo testados viraram NEGAR em todos os casos, e no ensaio deram 0 compras.
- **Modo antigo** disponível em `[ai_gate] decision_mode=compat`.
- **Risco:** `thinking_budget=0` e o schema estrito nunca rodaram contra a API real. Se a API rejeitar, o bot fica
  parado, sem comprar. Na primeira execução real, conferir no log a linha `Erro na IA:`.

## 6. Ajustes sem mudar o núcleo

Nenhum destes ajustes leva ao objetivo. Eles levam ao **melhor resultado possível com o núcleo atual**, em ordem de
efeito.

1. **Rodar em modo papel até o núcleo mudar.** O veto D1 só funciona no papel (`fall_detector=None` no modo real).
   Sem ele:

   | Config | Esperado na calibração | Abaixo de 9 |
   |---|---:|---:|
   | trail 8/2.5 sem D1 | **10,78** (−2% por janela) | — |
   | trail 8/2.5 + D1 | 10,95 | 1,4% |
   | profit_gain padrão | 10,43 | 13,5% |

2. **`user.cfg`, seção `[profit_gain]`, com a melhor congelada.** Os valores estão em
   `simulation/reports/objetivo-25d-congeladas.json`.
   ```ini
   trailing_activation_pct = 8.0
   trailing_drop_pct = 2.5
   fall_veto_enabled = true          ; EMA 336h, 70% das 11 moedas, 24h, saída antecipada
   limit_entry_enabled = false       ; a limit -0,6% não preencheu 40-70% das vezes no ensaio
   ; demais chaves no padrão; supported_coin_list = as 11 moedas
   ```
   Para arriscar mais, use `trailing_activation_pct = 20.0` e `trailing_drop_pct = 6.0`:

   | Config | Toca 13 | Esperado | Na validação | No bot (pós-maio) |
   |---|---:|---:|---|---|
   | trail 8/2.5 + D1 | 8% | 10,95 | — | — |
   | trail 20/6 + D1 | 24% | 11,17 | dentro do ruído | não confirmou |

3. **Pagar a taxa em BNB (configuração da conta Binance, não do bot).** Com um pouco de BNB e "Usar BNB para taxas":
   - a taxa deixa de ser descontada da moeda comprada, e a **poeira de LOT_SIZE some**;
   - no ensaio, a poeira chegou a 0,57 USDT (5% da conta) em 3 trades;
   - a taxa cai de 0,1% para 0,075% por lado, o que economiza ~0,05% por trade, ≈ +0,8% em 25 dias com 16 trades.

   A média por trade sai de −0,09% para ≈ −0,04%. Melhora, mas continua longe de +1,10%.
4. **Trava de meta externa.** Ao tocar 13, vender tudo e desligar o bot até o fim da janela. Hoje isso é manual. A
   trava não cria vantagem: o esperado com e sem trava difere em ±0,2 USDT. Ela só garante o ganho quando ele aparece.
5. **Deixar a IA no modo determinístico**, que já é o padrão. Ela é mais seletiva e reprodutível, e vale para auditoria.
6. **Não ligar a entrada limit −0,6%.** Ela perde de 40 a 70% das entradas e não mostrou ganho.

## 7. O que exige mudar o núcleo

Em ordem de impacto estimado. São propostas, nada foi implementado.

| # | Mudança | Por quê (medido) |
|---|---|---|
| 1 | **Fonte de vantagem por trade** (sinal novo ou regime) | É a única alavanca do objetivo: precisa sair de −0,09% para +1,10% por trade. Nenhum parâmetro chegou perto. |
| 2 | **Veto D1 no modo real** | Leva o esperado de 10,78 para 10,95 e corta os maus finais (abaixo de 9) de 13,5% para 1,4%. |
| 3 | **Porteiro na vela de 15m fechada** (ou cooldown curto após veto por volume) | O bot perde sinais que duram minutos. Na h08, perdeu o LINK de +18% que a engine pegou. |
| 4 | **Espera após STOP_LOSS** | O bot recompra a faca caindo; no pump-and-dump, comprou 2× durante −35%. |
| 5 | **Cooldown após ordem recusada** | Hoje gasta 1 chamada de IA por minuto enquanto a corretora recusa. |
| 6 | **Trava de meta e de perda dentro do bot** | Hoje é manual. |
| 7 | **Varrer a poeira** (vender o resto ou converter em BNB) | Alternativa ao item 3 da seção 6. |

Achado de teste, sem efeito no bot ao vivo: `FallDetector(clock=time.time)` é fixado na importação, e os testes
precisam injetar o relógio.

## 8. Limitações

- O bot só rodou 9 janelas, de 7 a 15 min cada. A engine cobre 513 a 825 janelas. Os números do bot são indicativos, não
  estatísticos.
- A IA real (Gemini) não foi chamada, por causa da regra de não usar rede nos testes. A IA determinística foi exercitada
  com um cliente offline que segue o mesmo schema e a mesma regra.
- A paridade bot × engine cobre 6 das 9 janelas.

## 9. Como reproduzir

```bash
# engine (objetivo); comandos completos no fim de objetivo-25d-001.md
.venv/Scripts/python -m simulation.objetivo_25d validar --universos sim --processos 3
# bot real (ensaio); use o venv313, que tem pandas_ta
/d/binance_trade_work/venv313/Scripts/python -m simulation.ensaio.rodar --grupo historico --processos 4
/d/binance_trade_work/venv313/Scripts/python -m simulation.ensaio.rodar --cenario t139A_h02_2024-11
# testes
/d/binance_trade_work/venv313/Scripts/python -m pytest -q
```
