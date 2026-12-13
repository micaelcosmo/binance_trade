# E11: existe uma estratégia que leva 11 USDT a 13, 14 ou 15 em 25 dias?

Data: 13/12/2026, das 02:20 às 08:00 (autonomia). Autor: orquestrador.

Este documento consolida três relatórios:
- [e11-momentum.md](e11-momentum.md): rotação por momentum entre moedas;
- [e11-tendencia.md](e11-tendencia.md): rompimento e seguir tendência por moeda;
- [e11-fronteira.md](e11-fronteira.md): fronteira entre a chance de tocar a meta e o risco.

O plano e o protocolo estão em [e11-plano.md](e11-plano.md).

## 1. Veredito

**Não encontramos estratégia com vantagem real.** Testamos três famílias novas, com 362 variantes na calibração e
validação única fora da amostra. Nenhuma passou no critério declarado antes do teste: toca 13 em ≥ 50% das janelas,
esperado com trava ≥ 11,5 e P(final < 9) ≤ 5%. Fora da amostra, todas ficam no nível de "segurar a cesta" ou abaixo.

- **Com os dados que temos, a meta é uma aposta, não uma estratégia.** Os dados são preço e volume de 31 moedas
  entre 07/2024 e 11/2026.
- **A chance de tocar 13 depende de quanto se aceita perder.** Sem vantagem, essa chance fica limitada por
  p ≈ (11 − piso)/(13 − piso), e os custos de taxa a deixam ainda um pouco abaixo disso.
- **Tocar 13 em 50% das janelas** exigiria aceitar terminar perto de 9 em quase metade delas, ou ter uma vantagem
  real de ~+4,5% por janela. Isso não apareceu.

## 2. Resultado na validação

A validação usou 1.823 janelas de 25 dias:
- V1: as 11 moedas originais, de maio a novembro de 2026;
- V2: 20 moedas que nunca entraram na escolha, no período inteiro.

| Estratégia | Toca 13 | Toca 14 | Toca 15 | Esperado com trava em 13 | Final < 9 |
|---|---:|---:|---:|---:|---:|
| Ficar em USDT | 0% | 0% | 0% | 11,00 | 0% |
| Segurar a cesta (referência) | 27,8% | 16,1% | 10,5% | 10,86 | 15,6% |
| profit_gain, melhor config do E10 (validação do E10) | 8,2% | 3,3% | 0,4% | 10,95 | 1,4% |
| **Tendência C**: rompimento da máxima de 48 h + regime + stop 6×ATR + piso 9,5 | 28,6% ±5,3 | 15,7% | 10,9% | **11,07** ±0,16 | 0,16% |
| **Momentum A**: maior retorno em 48 h, a cada 4 h, BTC > EMA20, piso 9 | 28,7% ±5,3 | 18,5% | 13,1% | 10,85 ±0,18 | 2,9% |
| **Momentum C**: momentum 14 d, sem regime, piso 9,5 | 35,4% | — | — | 10,88 | 0% |

- **A tendência C é a melhor em risco.** Toca 13 tanto quanto a cesta, mas fica abaixo de 9 em 0,16% das janelas,
  contra 15,6% da cesta. Mesmo assim, o ganho sobre ficar parado é de +0,07 USDT por janela, com erro-padrão de
  ±0,16: indistinguível de zero.
- **O que funcionou na calibração caiu fora da amostra.** O momentum A tocava 42,4% e tinha esperado de 11,33 na
  calibração. Na validação, ficou em 28,7% e 10,85. É a queda esperada para a melhor de 145 tentativas.
- **Todas só batem a meta quando o mercado inteiro sobe.** A tendência C toca 13 em 60% das janelas de alta da cesta e
  em 8% das janelas de queda. Ninguém conseguiu prever qual janela vai ser de alta.

## 3. A fronteira: quanto risco compra quanto toque

Regra testada: comprar a moeda com maior momentum em 7 dias, girando todo dia. Validação V1+V2.

| Aceita perder até | Toca 13 | Teórico sem vantagem | Termina no piso | Esperado |
|---|---:|---:|---:|---:|
| 1 USDT (piso 10) | 25% | 33% | 73% | 10,77 |
| 1,5 USDT (piso 9,5) | 32% | 43% | 61% | 10,70 |
| 2 USDT (piso 9) | 36% | 50% | 49% | 10,66 |
| 3 USDT (piso 8) | 40% | 60% | 27% | 10,58 |

- Nenhuma das 15 combinações de piso e meta ficou acima do teórico sem vantagem.
- Todas perdem 0,2 a 0,5 USDT por janela contra ficar em USDT, por causa do custo de girar de moeda.

## 4. Por que não existe (com estes dados)

1. **O movimento existe, mas não dá para prever.** A melhor moeda da janela sobe +18% em 74% das janelas, mas só
   sabendo o futuro. Uma moeda típica sobe +18% em 24 a 27% das janelas, e é aí que todas as estratégias ficam.
2. **Os sinais de preço e volume não previram fora da amostra.** Nas três famílias, o ganho por trade na validação
   ficou entre −0,4% e +0,3%. O custo é de 0,3% por ida e volta.
3. **Concentrar o saldo numa moeda só compra volatilidade.** Isso sobe o toque e sobe a perda na mesma medida, e o
   esperado não melhora.
4. **A trava de meta não cria ganho.** Ela só realiza o ganho quando ele aparece, e as janelas que falham pagam pelas
   que tocam.

## 5. Conferências (visão adversarial)

- **Protocolo cumprido nas três frentes.** A calibração usou só janelas até 30/04/2026. As candidatas foram congeladas
  com horário antes da validação, conferido pelos horários dos arquivos:

  | Frente | Congelamento | Validação |
  |---|---|---|
  | Tendência | 02:42:06 | 02:43 |
  | Fronteira | 02:54:14 | 02:55 |
  | Momentum | 02:57:38 | 02:59 |

  A validação rodou uma única vez, e todas as variantes testadas estão registradas em CSV: 122 na tendência, 90 na
  fronteira e 145 no momentum.
- **Os dois simuladores são independentes e batem com o E10.** Eles foram escritos por agentes diferentes e
  reproduzem o "segurar a cesta" do E10 com 0,0 p.p. de diferença (28,5% na validação). "Ficar em USDT" dá 11,00.
- **Os testes provam que não há lookahead.** Cortar os dados em t não muda nenhuma decisão até t, e embaralhar os
  preços depois de t não muda nenhum trade anterior. São 28 testes novos, e a suíte inteira passa (**286 passed**).
- **Um resultado negativo pode esconder bug que mata a vantagem.** Os dois simuladores independentes concordam com o
  E10 e entre si na cesta. A fronteira também fica no teórico menos os custos, que é o que se espera de um simulador
  correto sem vantagem. Por isso não abri uma auditoria separada (T-143): não havia candidata positiva para auditar.

## 6. O que daria para tentar (decisões do Micael)

1. **Aceitar que é aposta e escolher o risco.** Pela tabela da seção 3, com piso 9 a meta de 13 é tocada em ~36% das
   janelas, e em ~49% delas se termina em 9. Em média se perde ~0,3 USDT por janela.

   Não recomendo: o esperado é negativo, e repetir isso ciclo a ciclo consome o saldo.
2. **Dados novos, que podem ter a vantagem que preço e volume não têm.** Exemplos: funding rate e open interest dos
   futuros, fluxo de ordens, listagens e notícias. Isso precisa de download pela API pública da Binance, sem
   credenciais, e de uma pesquisa nova com o mesmo protocolo. Não garante nada, mas é a única frente que ainda não foi
   testada.
3. **Mudar a meta.** O que os dados sustentam:
   - proteção forte: a tendência C fica abaixo de 9 em 0,16% das janelas e termina em média em ~11,07;
   - um toque de 13 em ~1 de cada 4 janelas, concentrado nos meses de alta do mercado.

   O que não sustentam é chegar a 13 com confiança em 25 dias.
4. **Alavancagem (futuros)** aumentaria o toque pela mesma conta da fronteira, mas sem vantagem isso só aumenta a perda
   esperada. Além disso, exigiria mudar o núcleo do bot para futuros. Não recomendo.

## 7. Arquivos

- **Código:**
  - `simulation/pesquisa/momentum.py`
  - `simulation/pesquisa/tendencia.py` e `tendencia_variantes.py`
  - `simulation/pesquisa/fronteira.py`
- **Testes:** `tests/test_pesquisa_momentum.py`, `tests/test_pesquisa_tendencia.py`, `tests/test_pesquisa_fronteira.py`.
- **Relatórios:** `simulation/reports/e11-*.md`.
- **Dados:**
  - CSVs com todas as variantes, a validação e os trades;
  - JSON das congeladas, versionados com `git add -f`.
- **Para reproduzir:** veja a seção "Para reproduzir" de cada relatório.
