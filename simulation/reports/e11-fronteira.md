# E11 / T-145: fronteira entre a chance de tocar a meta e o risco

Autor: ag-tendencia. Data: 13/12/2026, 02:49–02:58 (−03:00). Congelado às 02:54:14, antes da validação.

O código está em `simulation/pesquisa/fronteira.py`; os testes, em `tests/test_pesquisa_fronteira.py` (8 testes)
somados aos 10 do T-142, com 18 passando.

## Resumo

1. **Nenhuma combinação de piso e meta fica acima da linha de vantagem zero na validação V1+V2** (1.823 janelas).
   - **Toque:** em todas as 15 combinações, a chance de tocar a meta fica abaixo do teórico
     p = (11 − L)/(G − L), por 1,6 a 4,9 erros-padrão.
   - **Esperado:** fica entre **10,50 e 10,77**, ou seja, **0,23 a 0,50 USDT abaixo de 11**, a −1,3 a −1,65
     erros-padrão.
   - **Conclusão:** não há evidência de vantagem real. Há uma perda pequena, coerente com o custo: a regra escolhida
     gira de moeda todo dia, faz ~9 trades por janela a ~0,3% de ida e volta, o que dá cerca de −0,3 USDT.
2. **A fronteira medida.** Com a regra congelada, a cada meia unidade de piso a mais que se aceita perder, a chance
   de tocar 13 sobe ~3–4 p.p.:

   | Piso | Toca 13 | Final no piso |
   |---:|---:|---:|
   | 10 | 25% | 73% |
   | 9,5 | 32% | 60% |
   | 9 | 36% | 49% |
   | 8,5 | 38% | 37% |
   | 8 | 40% | 27% |

   O esperado fica sempre abaixo de 11.
3. **Para o Micael escolher.** Tocar 13 em ~50% das janelas só aconteceu no recorte de 05/2026 em diante:
   - nesse recorte, com piso 8, tocou em 49% e terminou no piso em 22% das janelas;
   - o esperado foi 11,01, empatado com ficar em USDT;
   - no conjunto completo, com o mesmo piso 8, tocou em 40%.

   Mais chance de tocar só vem comprando mais risco de terminar no piso, sem ganho no médio.

## 1. Regras de exposição

Nenhuma das regras tenta ter vantagem: a ideia é ficar o mais exposto possível e deixar o piso e a meta decidirem.

| Regra | Descrição |
|---|---|
| `cesta` | segurar a cesta igual-ponderada. É teórica: meta e piso são checados no close de cada hora, então o piso pode ser furado, como num gap |
| `vol14` | segurar a moeda de maior volatilidade nos últimos 14 dias (desvio dos retornos de 1h), escolhida no início da janela |
| `mom7` | a moeda de maior retorno em 7 dias, com rotação diária às 00:00 UTC (sempre posicionado) |
| `c_piso` | a candidata C do T-142 (1h, rompimento de 48 h, escolha por momentum de 168 h, regime de amplitude) com o stop largo trocado pelo piso. Entra uma vez e segura até o piso, a meta ou o fim da janela |
| `vol14_reg` | `vol14` só com o regime da C ligado (≥ 50% das moedas acima da EMA de 480 h, checado às 00:00 UTC); com o regime desligado, fica em USDT |
| `mom7_reg` | `mom7` só com o regime da C ligado; com o regime desligado, fica em USDT |

**Piso L ∈ {10; 9,5; 9; 8,5; 8}.** É o preço que leva a equity líquida a L.

- É checado dentro da hora no pior caso O→L→H→C: o piso vem antes da meta.
- Ao tocar o piso, vende no preço do piso e para a janela.
- Se a hora abre abaixo do piso (gap), vende na abertura.

**Meta G ∈ {13, 14, 15}.** É uma trava com venda limit, como no T-142. Antes do primeiro toque da meta, as
trajetórias são iguais, então cada rodada de (regra, L) mede as três metas.

Custos, janelas e segmentos são iguais aos do T-142: taxa de 0,1% e slippage de 0,05% por lado, decisão com dados
até o close anterior e ordem na abertura.

## 2. Protocolo

- **Calibração:** só o universo `sim`, com janelas que terminam até 30/04/2026 (630 janelas). Foram 6 regras × 5
  pisos × 3 metas = **90 combinações**, todas em [e11-fronteira-calibracao.csv](e11-fronteira-calibracao.csv).
- **Regra de escolha**, escrita no código antes de a calibração rodar: para cada (L, G), a regra de maior toque; se
  outra ficar a até 2 p.p. do melhor toque, vence a de maior esperado com trava.
  - Resultado: `mom7` venceu nas 15 combinações.
  - Na calibração, `mom7` teve o maior toque em todos os pisos (31,8% com piso 10 a 40,8% com piso 8, na meta 13).
  - Também teve esperado abaixo de 11 em todas (10,69–10,98).
- **Congelamento:** em [e11-fronteira-congeladas.json](e11-fronteira-congeladas.json), às 2026-12-13T02:54:14-03:00.
- **Validação:** uma única vez, em V1 + V2 (sim a partir de 05/2026, e sim2 e sim3 inteiros), mais o recorte a
  partir de 05/2026. Arquivo: [e11-fronteira-validacao.csv](e11-fronteira-validacao.csv).
- **Erro-padrão (EP):** por blocos independentes, isto é, janelas sem sobreposição com passo de 25 dias, por
  universo, combinados com pesos.

## 3. Validação V1+V2 (1.823 janelas), regra `mom7`

Como ler as colunas:

- **"Teórico (piso)"** = (11 − L)/(G − L): o toque de uma aposta sem vantagem em que toda falha termina exatamente
  no piso.
- **"Teórico (falhas)"** = (11 − F)/(G − F), em que F é a média real das janelas que não tocaram. É o teste justo,
  porque muitas falhas terminam no dia 25 acima do piso.
- **Esperado com trava:** a média do saldo, em que cada janela que toca G vale o valor de venda na meta.
- **Finais:** saldo da janela com trava em G.

| Piso L | Meta G | Toca G | Teórico (piso) | Teórico (falhas) | Esperado com trava | Esperado − 11 | Final < 11 | Final ≤ L + 0,1 | Pior |
|---:|---:|---|---:|---:|---|---:|---:|---:|---:|
| 10 | 13 | 25,1% ±5,0 | 33,3% | 32,8% | 10,77 ±0,15 | −0,23 | 74,1% | 73,0% | 10,00 |
| 10 | 14 | 17,1% ±4,3 | 25,0% | 23,4% | 10,75 ±0,18 | −0,25 | 79,9% | 77,8% | 10,00 |
| 10 | 15 | 13,1% ±3,9 | 20,0% | 18,2% | 10,75 ±0,20 | −0,25 | 82,7% | 80,1% | 10,00 |
| 9,5 | 13 | 31,8% ±5,5 | 42,9% | 40,6% | 10,70 ±0,19 | −0,30 | 66,0% | 60,5% | 9,50 |
| 9,5 | 14 | 22,3% ±4,9 | 33,3% | 29,5% | 10,69 ±0,22 | −0,31 | 72,3% | 64,9% | 9,50 |
| 9,5 | 15 | 16,2% ±4,2 | 27,3% | 22,9% | 10,65 ±0,24 | −0,35 | 76,0% | 67,5% | 9,50 |
| 9 | 13 | 35,9% ±5,6 | 50,0% | 45,4% | 10,66 ±0,22 | −0,34 | 60,8% | 48,7% | 8,99 |
| 9 | 14 | 25,5% ±5,1 | 40,0% | 33,5% | 10,64 ±0,25 | −0,36 | 67,7% | 52,4% | 8,99 |
| 9 | 15 | 18,1% ±4,4 | 33,3% | 25,8% | 10,58 ±0,27 | −0,42 | 71,8% | 53,9% | 8,99 |
| 8,5 | 13 | 38,4% ±5,7 | 55,6% | 48,3% | 10,62 ±0,24 | −0,38 | 58,1% | 37,2% | 8,50 |
| 8,5 | 14 | 27,0% ±5,2 | 45,5% | 35,6% | 10,60 ±0,27 | −0,40 | 65,3% | 39,5% | 8,50 |
| 8,5 | 15 | 19,4% ±4,5 | 38,5% | 27,7% | 10,54 ±0,29 | −0,46 | 69,6% | 40,7% | 8,50 |
| 8 | 13 | **39,7%** ±5,8 | 60,0% | 50,1% | 10,58 ±0,25 | −0,42 | 56,7% | 27,3% | 8,00 |
| 8 | 14 | 27,8% ±5,3 | 50,0% | 37,1% | 10,56 ±0,28 | −0,44 | 64,3% | 29,0% | 8,00 |
| 8 | 15 | 20,1% ±4,6 | 42,9% | 29,0% | 10,50 ±0,30 | −0,50 | 68,6% | 30,0% | 8,00 |

O pior resultado de 8,99 com piso 9 vem da venda na rotação diária, que cai um pouco abaixo do piso por causa da taxa.
A mediana até tocar 13 é de ~7 dias.

**Recorte a partir de 05/2026** (513 janelas, cerca de 21 independentes; EP do toque ±8 a ±11 p.p.):

- o toque fica 8 a 10 p.p. maior: com piso 8, 49,1% / 36,1% / 25,3% para 13 / 14 / 15;
- o esperado fica em 10,90–11,17, com vantagem de −0,2 a +0,3 EP, ou seja, **empatado com 11**;
- o toque fica 0 a 4 p.p. acima do teórico pelas falhas, dentro do ruído.

Foi um período melhor para o mercado, não sinal de vantagem.

**Comparação com a calibração:** com piso 8 e meta 13, o toque foi de 40,8% na calibração e 39,7% na validação. A
fronteira é estável; ela só não tem vantagem.

## 4. Resposta às perguntas

**Alguma combinação fica acima do teórico de vantagem zero?** Não.

- Em V1+V2, o toque de todas as combinações fica abaixo de (11 − L)/(G − L), por 1,6 a 4,9 EP.
- Também fica abaixo do teórico calculado com a média real das falhas, em 5 a 10,5 p.p.
- O esperado com trava fica abaixo de 11 em todas.
- O teste direto de vantagem é esperado − 11 > 0, porque, com trava, esperado = p·G + (1 − p)·F. Ele dá −0,23 a
  −0,50.

**Por que o toque observado fica abaixo do teórico pelo piso.** Nem toda falha termina no piso: muitas chegam ao dia
25 entre L e G. Isso puxa para baixo o toque "justo". Some-se o custo de ~9 trades por janela.

**Como escolher.** Este é o cardápio honesto de risco para a meta 13. Todas as opções pagam, em média, 0,2 a 0,4
USDT por janela em relação a ficar parado:

| Aceito perder até | Toca 13 | Termina no piso |
|---|---:|---:|
| 1 USDT (piso 10) | ~25% | ~73% das janelas |
| 2 USDT (piso 9) | ~36% | ~49% |
| 3 USDT (piso 8) | ~40% | ~27% |

Chegar a 50% de toque com essa família exigiria um piso abaixo de 8. Pela própria conta, as falhas teriam de
terminar em média perto de 9, e o esperado continuaria ≤ 11.

**Calibração das outras regras**, só para referência e não validadas:

- `mom7_reg` foi a única com esperado ≥ 11 na calibração: 11,00–11,09, a +0,1–0,3 EP, ou seja, ruído. Tocou 13 em
  25–32%.
- `cesta` (21–23%), `vol14` (25–36%), `c_piso` (19–25%) e `vol14_reg` (19–23%) tocaram menos, todas com esperado
  < 11.
- Os detalhes estão em [e11-fronteira-calibracao.csv](e11-fronteira-calibracao.csv).

## 5. Testes

`tests/test_pesquisa_fronteira.py` tem 8 testes:

- **Sem lookahead:** embaralhar os preços depois da hora t não muda nenhum toque anterior a t, nas regras `vol14`,
  `mom7`, `c_piso` e `mom7_reg`.
- **Piso respeitado:** nenhuma janela que parou no piso termina acima dele; mais de 80% saem exatamente no piso; as
  janelas que não pararam terminam ≥ L.
- **Cesta:** a regra `cesta` sem piso reproduz a referência do T-142.

## 6. Reprodução

```bash
export TMP=/d/binance_trade_work/tmp TEMP=/d/binance_trade_work/tmp PYTHONUTF8=1
.venv/Scripts/python -m simulation.pesquisa.fronteira calibrar      # ~2 min, 2 processos
.venv/Scripts/python -m simulation.pesquisa.fronteira congelar      # já feito às 02:54; refazer exige --force
.venv/Scripts/python -m simulation.pesquisa.fronteira validar       # ~1 min
/d/binance_trade_work/venv313/Scripts/python -m pytest tests/test_pesquisa_fronteira.py tests/test_pesquisa_tendencia.py -q
```
