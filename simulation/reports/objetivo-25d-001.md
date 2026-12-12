# objetivo-25d-001: 11 USDT → 13 / 14 / 15 em até 25 dias, sem mexer no núcleo (T-138)

> Estrategista (`ag-estrategista`), 12/12/2026. Código: `simulation/objetivo_25d.py`, que importa o runner do
> `simulation/modo_queda.py` sem alterá-lo. Não foram alterados nem `binance_trade_bot/` nem o comportamento padrão do
> `simulation/engine.py`.
>
> **Cronologia do protocolo anti-viés:**
> - rodadas 1 a 3 de calibração (36 variantes, só no universo original e só em janelas que terminam até 30/04/2026)
>   gravadas às 17:27, 17:28 e 17:29;
> - lista congelada gravada às **17:29:19** em `objetivo-25d-congeladas.json`;
> - a sessão caiu por volta das 18:00 e foi retomada às 18:11. Não houve nova calibração;
> - a primeira tentativa de validação começou às **18:11:42** e falhou por falta de memória, sem gerar nenhum
>   resultado. A validação completa rodou das **18:14:08 às 18:15:11**, por universo.
>
> Nenhuma janela de validação foi rodada antes do congelamento. Os arquivos `objetivo-25d-validacao-*.csv` têm
> horário de gravação posterior ao do JSON congelado.

## Resumo para o Micael (leia isto primeiro)

- **Não bate o objetivo.** Nenhuma configuração alcançável só com parâmetros chega a 13 de forma confiável. A melhor
  candidata, escolhida e congelada antes da validação, foi a **trail 8/2.5 + D1**. Na validação (janelas que começam
  de maio a outubro de 2026, 3 universos, 513 janelas), ela teve este resultado:

  | Meta | Janelas que tocam a meta | Dias até tocar (mediana) | Saldo esperado no dia 25 com trava |
  |---|---|---|---|
  | 13 (+18%) | **8,2%** (orig 4,7 / sim2 10,5 / sim3 9,4) | 10 a 21 | **10,95** |
  | 14 (+27%) | **3,3%** | 11 a 22 | 10,94 |
  | 15 (+36%) | **0,4%** | 13 | 10,90 |

  Ficar parado em USDT dá 11,00. Ou seja, em média a melhor configuração **perde um pouco** contra não operar.
- **Qual chega mais perto, e a que risco.** Entre as candidatas congeladas, a **trail 20/6 + D1** foi a que mais tocou
  13 na validação:
  - toca 13 em **24%** das janelas, 14 em 6% e 15 em 5,5%;
  - esperado com trava de **11,17** (+1,5% em 25 dias);
  - 1,8% das janelas terminam abaixo de 9; a pior termina em 7,96.

  Ressalva importante: na calibração ela foi **igual** à melhor (13,5% contra 15,2%), e a diferença na validação está
  no limite do ruído. Por universo são ±17 p.p., com só ~7 janelas independentes; nos 3 juntos, a diferença é de ~2
  erros-padrão. As três variantes "trailing alto + D1"
  contam a mesma história: **tocam 13 em 8% a 24% das janelas, tocam 15 em no máximo ~6%, e o esperado fica em
  torno de 11**.
- **A configuração que mais toca a meta perde dinheiro.** A trail 20/6 sem D1 tocou 13 em 29% das janelas na
  validação. Em troca, 15% das janelas terminam abaixo de 9, o esperado com trava é 10,96 e, na calibração, foi de
  10,73. "Segurar a cesta" (teórico) toca 13 em 26–28% das janelas, com 54% delas terminando abaixo de 11.
- **Por que não dá.** São três motivos, medidos no diagnóstico (calibração, universo original):
  1. **O ganho por trade é pequeno e negativo.** A profit_gain padrão faz ~16 trades em 25 dias e ganha +1,41% em 78%
     deles, mas perde −5,49% nos stops. A média fica em **−0,09% líquido por trade**. Para +18% em 25 dias, ela
     precisaria fazer **+1,10% por trade** em média; para +36%, +2,05%.
  2. **O mercado raramente oferece o movimento.** Em 25 dias:
     - a moeda mediana sobe +18% (máxima contra o preço de início, sem custos) em só **27%** das janelas;
     - a cesta sobe +18% em 24%;
     - mesmo sabendo o futuro e pegando a melhor moeda, isso acontece em 76% das janelas.
  3. **A trava de meta não cria vantagem.** Ela transforma "tocar" em "realizar", mas o saldo esperado com trava fica
     perto do saldo esperado sem trava (até ±0,2 USDT nos 3 universos juntos). Às vezes a trava até atrapalha: no sim2,
     a trail 20/6 dá 11,39 com trava contra 12,02 sem. As janelas que não tocam a meta pagam pelas que tocam.
- **Ciclos seguidos (11 USDT, ciclos de 25 dias com trava, ~1 ano = 14 ciclos):** ver a tabela abaixo. Com a melhor configuração congelada e trava de +18%, depois de
  ~1 ano (101 inícios):
  - a mediana de saldo é **12,13** no original (+10%), mas esse período é o mesmo em que ela foi escolhida;
  - nos universos que não entraram na escolha, a mediana é **10,47 no sim2** e **8,94 no sim3**;
  - os piores inícios terminam em 8,56, 6,89 e 6,47;
  - só 17–69% dos inícios terminam acima de 11.

  Só na validação (7 ciclos, maio a novembro de 2026), a mediana é 11,71 (orig), 9,15 (sim2) e 9,79 (sim3). A
  profit_gain padrão vira **6,4 / 9,4 / 6,2 em 1 ano** e 9,3 / 7,5 / 6,1 na validação. **Não existe juro composto de
  +18% por ciclo**: 1,18^14 daria ~111 USDT em 1 ano, e a melhor configuração não passou de 28 USDT nem no seu melhor início.
- **Risco da melhor configuração (validação, 3 universos):**
  - quase nunca termina abaixo de 9: 1,4% das janelas sem trava, pior 7,96, no sim2;
  - termina abaixo de 11 em ~49% das janelas;
  - fica sem operar nada em 56% das janelas do original, porque o D1 deixa o bot em USDT.

  O risco é baixo justamente porque ela quase não opera. Por isso também não chega à meta.

### Configuração (chaves do `user.cfg`)

Melhor configuração congelada: **`trail 8/2.5 D1`**. A seção `[profit_gain]` do `user.cfg` vence as chaves legadas de
mesmo nome em `[binance_user_config]`.

| O que muda | Chave real | Padrão | Valor |
|---|---|---|---|
| Arma o trailing com pico de +8% | `trailing_activation_pct` | 1.5 | **8.0** |
| Vende ao recuar 2,5 p.p. do pico | `trailing_drop_pct` | 0.3 | **2.5** |
| Veto de queda D1 | `fall_veto_enabled` | true (só papel) | **true** |
| | `fall_veto_breadth_ema_hours` | 336 | 336 |
| | `fall_veto_breadth_min_fraction` | 0.7 | 0.7 |
| | `fall_veto_hold_hours` | 24 | 24 |
| | `fall_veto_early_exit` | true | true |
| | `fall_veto_breadth_coins` | as 11 de `data/sim` | as 11 de `data/sim` |
| Entrada a mercado (como no engine) | `limit_entry_enabled` | true (só papel) | **false** |
| Moedas | arquivo `supported_coin_list` | — | ADA, AVAX, BNB, BTC, DOGE, ETH, LINK, POL, SOL, TRUMP, XRP |
| Trava de meta (+18%: 11 → 13) | **não existe no bot** | — | externa: ao tocar a meta, vender tudo e parar até o fim do ciclo de 25 dias |

As demais chaves ficam no padrão:

- `regime_filter_sma200=true`;
- `atr_stop_multiplier=4`, `alt_stop_min_pct=4`, `base_stop_loss_pct=7`, `disaster_stop_pct=15`;
- `max_daily_trades=3`, `daily_profit_target_pct=5`;
- `entry_balance_fraction=0.99`, `min_entry_balance=5.1`.

O mapeamento completo, sem ambiguidade, está em `objetivo-25d-congeladas.json` → `candidatas` → `trail 8/2.5 D1` →
`user_cfg_profit_gain`. Para usar a trail 20/6 + D1, troque `trailing_activation_pct` para 20 e `trailing_drop_pct`
para 6. Essa variante também está no JSON.

**Para o ensaio no bot:** rode em **modo papel**, porque no modo real o D1 é ignorado. Com
`limit_entry_enabled=false`, a entrada fica a mercado, como no engine. A trava de meta precisa ser aplicada de fora.
A IA real vai vetar parte das entradas que o oráculo mock aprova, então o número de trades tende a ser menor que o
simulado.

### O que NÃO muda sem mexer no núcleo

1. **A vantagem por trade.** O sinal de entrada (Porteiro + IA) dá ~+0,2% bruto por trade, contra 0,3% de custo de ida
   e volta. Nenhum parâmetro testado transformou isso em +1,1% por trade. Os ajustes só trocam frequência por tamanho
   do ganho, ou risco por tempo parado.
2. **O veto D1 só existe no papel.** No modo real, `fall_veto_enabled` é **ignorado** (D-021; o motor avisa no log).
   Sem o D1, a melhor configuração vira "trail 8/2.5", que teve esperado de **10,78** na calibração, ou seja, −2% por
   janela de 25 dias. Para valer no dinheiro real, o D1 precisa ser liberado no núcleo.
3. **A trava de meta e a trava de perda não existem no bot.** Hoje elas teriam de ser feitas à mão ou por um
   supervisor externo. Os números da trava assumem que a venda acontece no preço-alvo assim que a máxima da vela de
   15m o atravessa em 0,05%.
4. **A IA não é simulada.** O oráculo mock aprova tudo o que passa no Porteiro, e o Tribunal de Swap não é modelado.
   O bot real com Gemini vai fazer outros trades. O ensaio deve mostrar quanto isso muda.

## Métrica (exatamente como foi medida)

- **Janelas:** uma janela começa em cada dia (00:00 UTC), dura 25 dias e parte de 11 USDT.
  - Calibração: janelas que terminam até 30/04/2026 (630 janelas, de 15/07/2024 a 05/04/2026).
  - Validação: janelas que começam a partir de 01/05/2026 (171 por universo, até 18/10/2026). São **só ~7 janelas
    independentes** por universo.
- **Regras de mercado:** taxa de 0,1% e slippage de 0,05% por lado; ordem mínima de 5 USDT; veto de entrada com saldo
  livre abaixo de 5,10; sinal na vela fechada e execução na abertura da seguinte; stop ganha empate com o alvo.
  Entrada a mercado de 99% do saldo, uma posição por vez. A posição aberta no fim é marcada a mercado no close da
  última vela de 15m.
- **Equity:** USDT + posição × preço × (1 − slippage) × (1 − taxa), ou seja, o que sobraria vendendo agora.
- **Sucesso em M:** a equity toca M em até 25 dias. Com posição aberta, o toque conta quando a máxima de uma vela de
  15m passa em 0,05% o preço que leva a equity a M. Na vela da saída do bot, o toque não conta se a saída foi por
  stop. Também conta como toque a venda do próprio bot que realiza um saldo ≥ M.
- **(a) sem trava:** o bot segue até o dia 25. Medimos o saldo final.
- **(b) com trava de meta:** ao tocar M, vende em max(abertura, preço-alvo) e para em USDT. O saldo é M (um pouco mais
  se a vela abriu acima). Sem toque, é o saldo do dia 25. Antes do primeiro toque, as trajetórias (a) e (b) são
  idênticas. A conferência `sanidade` (21 toques em 210 janelas) deu 0 divergências entre a trava derivada e a trava
  rodada de verdade.
- **Esperado com trava** = média do saldo (b) no dia 25.
- **Falhas** = janelas que não tocam M. O saldo delas no dia 25 é o mesmo em (a) e (b).
- **Referências:**
  - **profit_gain padrão**: parâmetros padrão do bot (gate SMA200 do ativo), sem D1 e com entrada a mercado, que é o
    modo real;
  - **segurar a cesta**: igual-ponderada, compra no close da hora anterior ao início, equity no close de cada hora.
    É teórica, porque com 11 USDT a ordem mínima não deixa montar 10–11 posições;
  - **ficar em USDT**.
- **Conferência:** com 15 USDT e janelas de 10 dias, o runner novo reproduz o `modo_queda.run_window` em 58 janelas,
  com diferença de 0,00 USDT (`python -m simulation.objetivo_25d conferir`).

## Diagnóstico: o que limita chegar a +18%

Calibração, universo original, rodada contínua de 15/07/2024 a 30/04/2026 (654 dias):

| | profit_gain padrão | profit_gain + D1 |
|---|---|---|
| trades por 25 dias | 15,2 | 7,2 |
| líquido por trade | média **−0,088%**, mediana +1,08%, desvio 2,96% | média **+0,209%**, desvio 2,47% |
| acerto | 78,3% | 74,5% |
| saídas | 311 trailing × +1,41%; 86 stops × −5,49% | 139 trailing × +1,42%; 21 stops × −5,35%; 28 saídas D1 × −1,66% |
| tempo posicionado | 45% | 16% |
| preciso por trade para +18% em 25 dias | +1,10% | +2,33% |
| capital composto no período | ×0,60 | ×1,39 |

Movimento disponível em 25 dias (máxima contra o preço de início, sem custos):

| | ≥ +18% | ≥ +27% | ≥ +36% |
|---|---|---|---|
| melhor moeda, sabendo o futuro | 76% das janelas | 61% | 48% |
| moeda mediana | 27% | 14% | 9% |
| cesta | 24% | 12% | 10% |

Leitura do diagnóstico, alavanca por alavanca (rodada 1):

- **Tamanho do ganho por trade** é a única alavanca que sobe a taxa de toque. Com o trailing armando em 1,5% e
  vendendo a 0,3 p.p. do pico, o trade típico rende +1,4% e não chega a +18% em 25 dias. Com o trailing em 8/2,5, o
  toque em 13 vai de 9,7% para 16,7% das janelas; com 20/6, para 19,5%.
- **Número de trades** não ajuda: cada trade tem vantagem ≈ 0 e paga 0,3% de custo. Mais trades/dia (6, meta 20%),
  Porteiro mais frouxo (`atr_mult` 1,5) e sem gate SMA200 dão toque de 8–15% e esperado de 10,28–10,89. Sem o gate,
  22% das janelas terminam abaixo de 9.
- **Stops:** um stop mais largo (7–10%) piora (5,2% de toque, esperado 10,55). Um stop curto (3% fixo) faz 22 trades
  e pior ainda (4,0%, 10,52).
- **Moedas:** tirar BTC, BNB e ETH (só as voláteis) dá 10,2% de toque e esperado de 10,78, sem ganho.
- **Veto D1:** é o único ajuste que leva o esperado para cima de 11 (11,14–11,16). Ele faz isso tirando os trades em
  mercado de queda, ao custo de ficar em USDT a maior parte do tempo.
- **Combinação:** trailing alto + D1 (rodadas 2 e 3) é a fronteira. Toque em 13 de 12–15%, esperado de 11,08–11,30.
  Com o D1 completo, nenhuma janela termina abaixo de 9 na calibração do original.
- **Trava de perda em 9:** corta a cauda (pior 8,97), mas não melhora o esperado (10,75 contra 10,78).

## Calibração (universo original, 630 janelas que terminam até 30/04/2026)

Rodadas 1–3, 36 variantes. "Toca M" = % de janelas que tocam a meta. Esperado = saldo médio no dia 25 com trava.
Também aparece o saldo sem trava no dia 25: médio, P10 e pior.

| Variante | Univ. | Trades/jan. | Toca 13 | Toca 14 | Toca 15 | Esperado c/ trava 13 / 14 / 15 | Sem trava: médio / P10 / pior | < 9 sem trava |
|---|---|---|---|---|---|---|---|---|
| REF profit_gain padrão | orig | 16.0 | 9.7% | 3.8% | 0.5% | 10.82 / 10.83 / 10.82 | 10.81 / 9.22 / 7.43 | 7.9% |
| D1 | orig | 7.3 | 7.5% | 2.2% | 0.0% | 11.14 / 11.16 / 11.15 | 11.15 / 10.26 / 9.09 | 0.0% |
| trail 3/0.8 | orig | 10.1 | 10.2% | 4.6% | 1.3% | 10.68 / 10.70 / 10.71 | 10.71 / 8.91 / 6.54 | 10.6% |
| trail 5/1.5 | orig | 7.3 | 14.8% | 6.2% | 2.4% | 10.78 / 10.79 / 10.80 | 10.83 / 8.98 / 6.94 | 10.3% |
| trail 8/2.5 | orig | 5.4 | 16.7% | 10.0% | 5.6% | 10.78 / 10.83 / 10.87 | 10.92 / 8.87 / 7.36 | 11.7% |
| trail 5/1.5 D1 | orig | 3.9 | 9.7% | 3.5% | 2.1% | 11.12 / 11.13 / 11.14 | 11.16 / 10.15 / 9.11 | 0.0% |
| trail 3/0.8 D1 | orig | 4.9 | 7.0% | 3.5% | 1.0% | 11.12 / 11.15 / 11.16 | 11.15 / 10.30 / 9.22 | 0.0% |
| stop 10 (alt 7-10) | orig | 13.7 | 5.2% | 1.9% | 0.3% | 10.55 / 10.56 / 10.55 | 10.55 / 8.89 / 7.46 | 11.1% |
| stop 3 fixo | orig | 21.8 | 4.0% | 0.5% | 0.0% | 10.52 / 10.50 / 10.50 | 10.50 / 9.33 / 8.40 | 5.7% |
| 6 trades/dia meta 20 | orig | 16.3 | 8.3% | 5.2% | 0.8% | 10.71 / 10.75 / 10.73 | 10.72 / 9.01 / 7.20 | 9.8% |
| sem gate SMA200 | orig | 26.2 | 14.9% | 6.3% | 0.6% | 10.36 / 10.35 / 10.28 | 10.28 / 8.34 / 5.83 | 21.7% |
| altas vol (sem BTC/BNB/ETH) | orig | 16.4 | 10.2% | 2.2% | 0.2% | 10.78 / 10.76 / 10.75 | 10.75 / 9.05 / 7.21 | 9.2% |
| atr_mult 1.5 | orig | 17.0 | 10.5% | 5.7% | 1.3% | 10.85 / 10.89 / 10.87 | 10.86 / 9.22 / 7.52 | 7.5% |
| atr_mult 3 | orig | 13.8 | 8.3% | 4.8% | 1.4% | 10.76 / 10.80 / 10.81 | 10.80 / 9.33 / 6.48 | 4.8% |
| REF segurar a cesta | orig | 1.0 | 23.2% | 11.4% | 9.5% | 10.85 / 10.84 / 10.92 | 11.07 / 8.70 / 6.74 | 13.7% |
| REF ficar em USDT | orig | 0.0 | 0.0% | 0.0% | 0.0% | 11.00 / 11.00 / 11.00 | 11.00 / 11.00 / 11.00 | 0.0% |
| trail 8/2.5 D1 | orig | 3.1 | 15.2% | 5.7% | 3.2% | 11.23 / 11.25 / 11.27 | 11.31 / 10.27 / 9.38 | 0.0% |
| trail 12/4 | orig | 4.3 | 17.9% | 10.5% | 4.3% | 10.80 / 10.86 / 10.85 | 10.86 / 8.96 / 7.12 | 10.3% |
| trail 12/4 D1 | orig | 2.6 | 12.4% | 8.7% | 5.7% | 11.16 / 11.23 / 11.30 | 11.30 / 10.23 / 9.14 | 0.0% |
| trail 20/6 | orig | 3.4 | 19.5% | 11.3% | 7.3% | 10.73 / 10.78 / 10.79 | 10.80 / 8.78 / 6.49 | 12.4% |
| trail 8/2.5 stop 7-10 | orig | 4.7 | 17.5% | 10.2% | 6.3% | 10.68 / 10.72 / 10.76 | 10.80 / 8.64 / 6.04 | 15.1% |
| trail 12/4 stop 8-12 | orig | 3.2 | 17.1% | 11.1% | 5.4% | 10.77 / 10.83 / 10.82 | 10.85 / 8.92 / 6.56 | 10.8% |
| trail 8/2.5 stop 4 fixo | orig | 6.8 | 14.4% | 8.7% | 4.4% | 10.57 / 10.61 / 10.64 | 10.70 / 8.65 / 7.01 | 15.2% |
| trail 12/4 stop 5 fixo | orig | 4.4 | 13.7% | 6.8% | 2.2% | 10.61 / 10.63 / 10.61 | 10.59 / 8.73 / 6.75 | 14.1% |
| trail 8/2.5 altas vol | orig | 6.0 | 19.2% | 9.8% | 4.9% | 10.77 / 10.73 / 10.71 | 10.79 / 8.56 / 5.93 | 14.6% |
| trail 12/4 altas vol | orig | 5.0 | 20.8% | 12.4% | 4.9% | 10.66 / 10.69 / 10.63 | 10.64 / 8.47 / 6.12 | 16.7% |
| trail 8/2.5 sem gate D1 | orig | 3.9 | 14.8% | 7.1% | 3.3% | 10.98 / 11.02 / 11.03 | 11.08 / 9.89 / 8.67 | 1.4% |
| trail 8/2.5 perda 9 | orig | 4.6 | 16.5% | 9.8% | 5.4% | 10.75 / 10.80 / 10.83 | 10.88 / 9.00 / 8.97 | 2.9% |
| trail 12/4 D1 perda 9 | orig | 2.6 | 12.4% | 8.7% | 5.7% | 11.16 / 11.23 / 11.30 | 11.30 / 10.23 / 9.14 | 0.0% |
| trail 8/2.5 atr_mult 1.5 | orig | 5.3 | 16.7% | 8.1% | 4.3% | 10.74 / 10.77 / 10.81 | 10.90 / 8.77 / 7.35 | 13.2% |
| trail 5/1.5 sem gate D1 | orig | 5.2 | 9.5% | 3.2% | 2.1% | 10.81 / 10.80 / 10.81 | 10.83 / 9.80 / 8.67 | 1.6% |
| trail 20/6 D1 | orig | 2.2 | 13.5% | 10.0% | 7.3% | 11.14 / 11.23 / 11.28 | 11.27 / 10.08 / 9.14 | 0.0% |
| trail 8/2.5 D1 altas vol | orig | 3.2 | 14.3% | 5.1% | 4.1% | 11.19 / 11.18 / 11.20 | 11.28 / 10.21 / 8.50 | 0.5% |
| trail 12/4 D1 altas vol | orig | 2.4 | 12.4% | 9.2% | 5.6% | 11.08 / 11.14 / 11.14 | 11.13 / 10.07 / 8.47 | 1.0% |
| trail 8/2.5 D1 stop 7-10 | orig | 2.6 | 14.8% | 4.6% | 3.5% | 11.20 / 11.21 / 11.24 | 11.27 / 10.13 / 9.19 | 0.0% |
| trail 8/2.5 D1(80%) | orig | 3.5 | 15.2% | 6.0% | 3.3% | 11.13 / 11.18 / 11.19 | 11.24 / 9.99 / 9.14 | 0.0% |
| trail 8/2.5 D1 sem saída | orig | 2.6 | 11.7% | 4.8% | 3.0% | 11.08 / 11.09 / 11.11 | 11.16 / 10.04 / 8.65 | 0.6% |
| trail 8/2.5 D1 atr_mult 1.5 | orig | 3.2 | 12.7% | 6.0% | 3.8% | 11.20 / 11.25 / 11.28 | 11.36 / 10.27 / 9.38 | 0.0% |

## Lista congelada (17:29:19, antes de qualquer janela de validação)

| Candidata | Papel | Por quê |
|---|---|---|
| **trail 8/2.5 D1** | **melhor** | maior toque em 13 (15,2%) entre as que têm esperado ≥ 11 (11,23); nenhuma janela abaixo de 9 |
| trail 12/4 D1 | candidata | troca toque em 13 por toque em 14/15 (8,7% / 5,7%); esperado 11,16–11,30 |
| trail 20/6 D1 | candidata | o maior toque em 15 com esperado ≥ 11 (7,3%) |
| D1 | referência | o veto do papel hoje, com trailing padrão |
| trail 20/6 | controle | maior toque sem filtro de moedas (19,5%); esperado < 11; mede o custo da "aposta" |
| trail 8/2.5 perda 9 | controle | efeito da trava de perda |

## Validação (janelas que começam de 01/05 a 18/10/2026, sem reajuste)

### Visão compacta

| Variante | Univ. | Trades/jan. | Toca 13 | Toca 14 | Toca 15 | Esperado c/ trava 13 / 14 / 15 | Sem trava: médio / P10 / pior | < 9 sem trava |
|---|---|---|---|---|---|---|---|---|
| REF profit_gain padrão | orig | 10.2 | 0.0% | 0.0% | 0.0% | 10.78 / 10.78 / 10.78 | 10.78 / 9.50 / 8.58 | 1.8% |
| trail 8/2.5 D1 | orig | 1.6 | 4.7% | 3.5% | 0.0% | 11.19 / 11.22 / 11.21 | 11.21 / 10.79 / 9.57 | 0.0% |
| trail 12/4 D1 | orig | 1.4 | 11.7% | 3.5% | 0.0% | 11.38 / 11.38 / 11.35 | 11.35 / 11.00 / 9.44 | 0.0% |
| trail 20/6 D1 | orig | 1.0 | 21.1% | 3.5% | 3.5% | 11.45 / 11.44 / 11.48 | 11.44 / 11.00 / 9.67 | 0.0% |
| D1 | orig | 5.5 | 0.0% | 0.0% | 0.0% | 10.98 / 10.98 / 10.98 | 10.98 / 10.42 / 8.80 | 0.6% |
| trail 20/6 | orig | 1.5 | 18.1% | 5.3% | 3.5% | 11.15 / 11.20 / 11.21 | 11.18 / 9.70 / 8.03 | 2.9% |
| trail 8/2.5 perda 9 | orig | 2.4 | 14.6% | 4.7% | 0.6% | 11.30 / 11.30 / 11.28 | 11.27 / 10.23 / 9.00 | 0.6% |
| REF segurar a cesta | orig | 1.0 | 21.6% | 14.0% | 12.9% | 10.89 / 11.00 / 11.13 | 11.01 / 8.99 / 7.71 | 10.5% |
| REF ficar em USDT | orig | 0.0 | 0.0% | 0.0% | 0.0% | 11.00 / 11.00 / 11.00 | 11.00 / 11.00 / 11.00 | 0.0% |
| REF profit_gain padrão | sim2 | 28.4 | 23.4% | 12.9% | 7.0% | 10.44 / 10.48 / 10.45 | 10.39 / 8.29 / 6.98 | 25.7% |
| trail 8/2.5 D1 | sim2 | 4.9 | 10.5% | 6.4% | 1.2% | 10.77 / 10.77 / 10.65 | 10.63 / 9.59 / 7.96 | 3.5% |
| trail 12/4 D1 | sim2 | 4.4 | 29.2% | 15.2% | 10.5% | 11.07 / 11.06 / 11.12 | 11.22 / 9.64 / 7.96 | 3.5% |
| trail 20/6 D1 | sim2 | 3.7 | 25.7% | 14.6% | 12.9% | 10.98 / 11.02 / 11.10 | 11.24 / 9.64 / 7.96 | 3.5% |
| D1 | sim2 | 12.5 | 13.5% | 5.3% | 0.6% | 11.26 / 11.23 / 11.21 | 11.20 / 10.26 / 9.34 | 0.0% |
| trail 20/6 | sim2 | 6.4 | 50.9% | 36.8% | 31.6% | 11.39 / 11.52 / 11.75 | 12.02 / 8.61 / 6.57 | 14.0% |
| trail 8/2.5 perda 9 | sim2 | 8.7 | 36.8% | 24.6% | 18.7% | 10.81 / 10.86 / 10.95 | 10.80 / 9.00 / 8.99 | 5.8% |
| REF segurar a cesta | sim2 | 1.0 | 35.1% | 20.5% | 19.3% | 11.11 / 11.23 / 11.43 | 11.56 / 8.91 / 8.29 | 12.9% |
| REF ficar em USDT | sim2 | 0.0 | 0.0% | 0.0% | 0.0% | 11.00 / 11.00 / 11.00 | 11.00 / 11.00 / 11.00 | 0.0% |
| REF profit_gain padrão | sim3 | 17.6 | 1.2% | 0.0% | 0.0% | 10.09 / 10.08 / 10.08 | 10.08 / 8.92 / 8.01 | 12.9% |
| trail 8/2.5 D1 | sim3 | 3.5 | 9.4% | 0.0% | 0.0% | 10.87 / 10.83 / 10.83 | 10.83 / 9.72 / 8.91 | 0.6% |
| trail 12/4 D1 | sim3 | 3.2 | 7.6% | 0.6% | 0.0% | 10.74 / 10.68 / 10.67 | 10.67 / 9.89 / 8.57 | 1.8% |
| trail 20/6 D1 | sim3 | 2.9 | 25.1% | 0.0% | 0.0% | 11.08 / 10.78 / 10.78 | 10.78 / 9.57 / 8.57 | 1.8% |
| D1 | sim3 | 7.6 | 0.0% | 0.0% | 0.0% | 10.64 / 10.64 / 10.64 | 10.64 / 10.07 / 9.46 | 0.0% |
| trail 20/6 | sim3 | 5.3 | 19.3% | 7.0% | 4.1% | 10.32 / 10.06 / 10.06 | 9.94 / 7.94 / 5.35 | 26.9% |
| trail 8/2.5 perda 9 | sim3 | 4.4 | 16.4% | 8.2% | 3.5% | 10.29 / 10.21 / 10.18 | 10.18 / 9.00 / 8.98 | 4.1% |
| REF segurar a cesta | sim3 | 1.0 | 28.7% | 23.4% | 6.4% | 11.21 / 11.42 / 11.36 | 11.27 / 9.71 / 8.92 | 1.2% |
| REF ficar em USDT | sim3 | 0.0 | 0.0% | 0.0% | 0.0% | 11.00 / 11.00 / 11.00 | 11.00 / 11.00 / 11.00 | 0.0% |

### Os 3 universos juntos (513 janelas)

| Variante | Toca 13 | Toca 14 | Toca 15 | Esperado c/ trava 13 / 14 / 15 | Abaixo de 11 c/ trava (M=13) | Sem trava: médio / < 9 |
|---|---|---|---|---|---|---|
| REF profit_gain padrão | 8,2% | 4,3% | 2,3% | 10,43 / 10,45 / 10,43 | 61% | 10,41 / 13,5% |
| **trail 8/2.5 D1 (melhor)** | **8,2%** | **3,3%** | **0,4%** | **10,95 / 10,94 / 10,90** | 49% | 10,89 / 1,4% |
| trail 12/4 D1 | 16,2% | 6,4% | 3,5% | 11,06 / 11,04 / 11,05 | 49% | 11,08 / 1,8% |
| trail 20/6 D1 | 24,0% | 6,0% | 5,5% | 11,17 / 11,08 / 11,12 | 45% | 11,15 / 1,8% |
| D1 | 4,5% | 1,8% | 0,2% | 10,96 / 10,95 / 10,94 | 48% | 10,94 / 0,2% |
| trail 20/6 (controle) | 29,4% | 16,4% | 13,1% | 10,96 / 10,93 / 11,01 | 41% | 11,05 / **14,6%** |
| trail 8/2.5 perda 9 (controle) | 22,6% | 12,5% | 7,6% | 10,80 / 10,79 / 10,80 | 48% | 10,75 / 3,5% |
| REF segurar a cesta (teórica) | 28,5% | 19,3% | 12,9% | 11,07 / 11,22 / 11,30 | 54% | 11,28 / 8,2% |
| REF ficar em USDT | 0% | 0% | 0% | 11,00 | 0% | 11,00 / 0% |

Na mesma visão, a calibração dos 3 universos (sim2 e sim3 não foram usados na escolha) dá para a melhor: 14,2% /
7,9% / 4,0%, esperado 11,11–11,16 e 0,5% das janelas abaixo de 9.

### Detalhe por meta (validação; falhas = janelas que não tocam M)

| Variante | Univ. | Jan. | Trades/jan. | Meta | Sucesso | Dias (mediana) | Falhas: mediana / P10 / pior | Falhas < 11 / < 9 | Esperado c/ trava | Sem trava: médio / mediano / ≥ meta no dia 25 |
|---|---|---|---|---|---|---|---|---|---|---|
| REF profit_gain padrão | orig | 171 | 10.2 | 13 | **0.0%** | — | 11.00 / 9.50 / 8.58 | 31.0% / 1.8% | **10.78** | 10.78 / 11.00 / 0.0% |
| REF profit_gain padrão | orig | 171 | 10.2 | 14 | **0.0%** | — | 11.00 / 9.50 / 8.58 | 31.0% / 1.8% | **10.78** | 10.78 / 11.00 / 0.0% |
| REF profit_gain padrão | orig | 171 | 10.2 | 15 | **0.0%** | — | 11.00 / 9.50 / 8.58 | 31.0% / 1.8% | **10.78** | 10.78 / 11.00 / 0.0% |
| trail 8/2.5 D1 | orig | 171 | 1.6 | 13 | **4.7%** | 20.89 | 11.00 / 10.75 / 9.57 | 14.7% / 0.0% | **11.19** | 11.21 / 11.00 / 3.5% |
| trail 8/2.5 D1 | orig | 171 | 1.6 | 14 | **3.5%** | 22.37 | 11.00 / 10.76 / 9.57 | 14.5% / 0.0% | **11.22** | 11.21 / 11.00 / 1.2% |
| trail 8/2.5 D1 | orig | 171 | 1.6 | 15 | **0.0%** | — | 11.00 / 10.79 / 9.57 | 14.0% / 0.0% | **11.21** | 11.21 / 11.00 / 0.0% |
| trail 12/4 D1 | orig | 171 | 1.4 | 13 | **11.7%** | 18.70 | 11.00 / 10.86 / 9.44 | 11.3% / 0.0% | **11.38** | 11.35 / 11.00 / 2.9% |
| trail 12/4 D1 | orig | 171 | 1.4 | 14 | **3.5%** | 22.38 | 11.00 / 10.94 / 9.44 | 10.3% / 0.0% | **11.38** | 11.35 / 11.00 / 0.0% |
| trail 12/4 D1 | orig | 171 | 1.4 | 15 | **0.0%** | — | 11.00 / 11.00 / 9.44 | 9.9% / 0.0% | **11.35** | 11.35 / 11.00 / 0.0% |
| trail 20/6 D1 | orig | 171 | 1.0 | 13 | **21.1%** | 14.06 | 11.00 / 10.87 / 9.67 | 11.9% / 0.0% | **11.45** | 11.44 / 11.00 / 10.5% |
| trail 20/6 D1 | orig | 171 | 1.0 | 14 | **3.5%** | 21.58 | 11.00 / 11.00 / 9.67 | 9.7% / 0.0% | **11.44** | 11.44 / 11.00 / 1.8% |
| trail 20/6 D1 | orig | 171 | 1.0 | 15 | **3.5%** | 22.38 | 11.00 / 11.00 / 9.67 | 9.7% / 0.0% | **11.48** | 11.44 / 11.00 / 0.6% |
| D1 | orig | 171 | 5.5 | 13 | **0.0%** | — | 11.00 / 10.42 / 8.80 | 20.5% / 0.6% | **10.98** | 10.98 / 11.00 / 0.0% |
| D1 | orig | 171 | 5.5 | 14 | **0.0%** | — | 11.00 / 10.42 / 8.80 | 20.5% / 0.6% | **10.98** | 10.98 / 11.00 / 0.0% |
| D1 | orig | 171 | 5.5 | 15 | **0.0%** | — | 11.00 / 10.42 / 8.80 | 20.5% / 0.6% | **10.98** | 10.98 / 11.00 / 0.0% |
| trail 20/6 | orig | 171 | 1.5 | 13 | **18.1%** | 12.28 | 11.00 / 9.62 / 8.03 | 26.4% / 3.6% | **11.15** | 11.18 / 11.00 / 10.5% |
| trail 20/6 | orig | 171 | 1.5 | 14 | **5.3%** | 22.07 | 11.00 / 9.65 / 8.03 | 22.8% / 3.1% | **11.20** | 11.18 / 11.00 / 2.3% |
| trail 20/6 | orig | 171 | 1.5 | 15 | **3.5%** | 22.37 | 11.00 / 9.67 / 8.03 | 22.4% / 3.0% | **11.21** | 11.18 / 11.00 / 0.6% |
| trail 8/2.5 perda 9 | orig | 171 | 2.4 | 13 | **14.6%** | 18.39 | 11.00 / 10.20 / 9.00 | 19.2% / 0.7% | **11.30** | 11.27 / 11.00 / 4.7% |
| trail 8/2.5 perda 9 | orig | 171 | 2.4 | 14 | **4.7%** | 22.19 | 11.00 / 10.22 / 9.00 | 17.2% / 0.6% | **11.30** | 11.27 / 11.00 / 1.2% |
| trail 8/2.5 perda 9 | orig | 171 | 2.4 | 15 | **0.6%** | 20.51 | 11.00 / 10.23 / 9.00 | 16.5% / 0.6% | **11.28** | 11.27 / 11.00 / 0.0% |
| REF segurar a cesta | orig | 171 | 1.0 | 13 | **21.6%** | 11.33 | 10.37 / 8.93 / 7.71 | 70.9% / 13.4% | **10.89** | 11.01 / 10.86 / 15.2% |
| REF segurar a cesta | orig | 171 | 1.0 | 14 | **14.0%** | 13.54 | 10.53 / 8.98 / 7.71 | 64.6% / 12.2% | **11.00** | 11.01 / 10.86 / 9.4% |
| REF segurar a cesta | orig | 171 | 1.0 | 15 | **12.9%** | 13.69 | 10.55 / 8.99 / 7.71 | 63.8% / 12.1% | **11.13** | 11.01 / 10.86 / 0.6% |
| REF ficar em USDT | orig | 171 | 0.0 | 13 | **0.0%** | — | 11.00 / 11.00 / 11.00 | 0.0% / 0.0% | **11.00** | 11.00 / 11.00 / 0.0% |
| REF ficar em USDT | orig | 171 | 0.0 | 14 | **0.0%** | — | 11.00 / 11.00 / 11.00 | 0.0% / 0.0% | **11.00** | 11.00 / 11.00 / 0.0% |
| REF ficar em USDT | orig | 171 | 0.0 | 15 | **0.0%** | — | 11.00 / 11.00 / 11.00 | 0.0% / 0.0% | **11.00** | 11.00 / 11.00 / 0.0% |
| REF profit_gain padrão | sim2 | 171 | 28.4 | 13 | **23.4%** | 10.61 | 9.52 / 8.19 / 6.98 | 87.8% / 33.6% | **10.44** | 10.39 / 10.10 / 11.7% |
| REF profit_gain padrão | sim2 | 171 | 28.4 | 14 | **12.9%** | 12.68 | 9.87 / 8.22 / 6.98 | 79.2% / 29.5% | **10.48** | 10.39 / 10.10 / 5.3% |
| REF profit_gain padrão | sim2 | 171 | 28.4 | 15 | **7.0%** | 15.83 | 9.96 / 8.26 / 6.98 | 74.8% / 27.7% | **10.45** | 10.39 / 10.10 / 1.2% |
| trail 8/2.5 D1 | sim2 | 171 | 4.9 | 13 | **10.5%** | 9.96 | 10.59 / 9.30 / 7.96 | 81.7% / 3.9% | **10.77** | 10.63 / 10.60 / 2.3% |
| trail 8/2.5 D1 | sim2 | 171 | 4.9 | 14 | **6.4%** | 11.17 | 10.60 / 9.50 / 7.96 | 79.4% / 3.8% | **10.77** | 10.63 / 10.60 / 0.0% |
| trail 8/2.5 D1 | sim2 | 171 | 4.9 | 15 | **1.2%** | 13.47 | 10.60 / 9.58 / 7.96 | 76.9% / 3.6% | **10.65** | 10.63 / 10.60 / 0.0% |
| trail 12/4 D1 | sim2 | 171 | 4.4 | 13 | **29.2%** | 10.93 | 10.44 / 9.24 / 7.96 | 96.7% / 5.0% | **11.07** | 11.22 / 10.59 / 13.5% |
| trail 12/4 D1 | sim2 | 171 | 4.4 | 14 | **15.2%** | 15.08 | 10.49 / 9.62 / 7.96 | 84.1% / 4.1% | **11.06** | 11.22 / 10.59 / 10.5% |
| trail 12/4 D1 | sim2 | 171 | 4.4 | 15 | **10.5%** | 18.07 | 10.54 / 9.64 / 7.96 | 80.4% / 3.9% | **11.12** | 11.22 / 10.59 / 8.8% |
| trail 20/6 D1 | sim2 | 171 | 3.7 | 13 | **25.7%** | 11.22 | 10.44 / 9.24 / 7.96 | 96.1% / 4.7% | **10.98** | 11.24 / 10.59 / 13.5% |
| trail 20/6 D1 | sim2 | 171 | 3.7 | 14 | **14.6%** | 12.83 | 10.49 / 9.44 / 7.96 | 84.2% / 4.1% | **11.02** | 11.24 / 10.59 / 11.7% |
| trail 20/6 D1 | sim2 | 171 | 3.7 | 15 | **12.9%** | 16.14 | 10.49 / 9.56 / 7.96 | 83.9% / 4.0% | **11.10** | 11.24 / 10.59 / 10.5% |
| D1 | sim2 | 171 | 12.5 | 13 | **13.5%** | 16.50 | 10.84 / 10.26 / 9.34 | 56.8% / 0.0% | **11.26** | 11.20 / 10.98 / 6.4% |
| D1 | sim2 | 171 | 12.5 | 14 | **5.3%** | 12.50 | 10.96 / 10.26 / 9.34 | 53.1% / 0.0% | **11.23** | 11.20 / 10.98 / 0.6% |
| D1 | sim2 | 171 | 12.5 | 15 | **0.6%** | 22.63 | 10.98 / 10.26 / 9.34 | 50.6% / 0.0% | **11.21** | 11.20 / 10.98 / 0.0% |
| trail 20/6 | sim2 | 171 | 6.4 | 13 | **50.9%** | 6.76 | 9.80 / 7.75 / 6.57 | 78.6% / 27.4% | **11.39** | 12.02 / 11.32 / 28.1% |
| trail 20/6 | sim2 | 171 | 6.4 | 14 | **36.8%** | 9.10 | 10.06 / 8.00 / 6.57 | 69.4% / 22.2% | **11.52** | 12.02 / 11.32 / 22.8% |
| trail 20/6 | sim2 | 171 | 6.4 | 15 | **31.6%** | 14.14 | 10.22 / 8.11 / 6.57 | 64.1% / 20.5% | **11.75** | 12.02 / 11.32 / 14.0% |
| trail 8/2.5 perda 9 | sim2 | 171 | 8.7 | 13 | **36.8%** | 9.62 | 9.00 / 9.00 / 8.99 | 95.4% / 9.3% | **10.81** | 10.80 / 10.15 / 17.0% |
| trail 8/2.5 perda 9 | sim2 | 171 | 8.7 | 14 | **24.6%** | 11.55 | 9.00 / 9.00 / 8.99 | 86.8% / 7.8% | **10.86** | 10.80 / 10.15 / 10.5% |
| trail 8/2.5 perda 9 | sim2 | 171 | 8.7 | 15 | **18.7%** | 13.30 | 9.41 / 9.00 / 8.99 | 81.3% / 7.2% | **10.95** | 10.80 / 10.15 / 5.8% |
| REF segurar a cesta | sim2 | 171 | 1.0 | 13 | **35.1%** | 8.58 | 10.12 / 8.80 / 8.29 | 82.9% / 19.8% | **11.11** | 11.56 / 10.78 / 23.4% |
| REF segurar a cesta | sim2 | 171 | 1.0 | 14 | **20.5%** | 9.71 | 10.31 / 8.85 / 8.29 | 67.6% / 16.2% | **11.23** | 11.56 / 10.78 / 18.1% |
| REF segurar a cesta | sim2 | 171 | 1.0 | 15 | **19.3%** | 17.67 | 10.31 / 8.86 / 8.29 | 66.7% / 15.9% | **11.43** | 11.56 / 10.78 / 14.0% |
| REF ficar em USDT | sim2 | 171 | 0.0 | 13 | **0.0%** | — | 11.00 / 11.00 / 11.00 | 0.0% / 0.0% | **11.00** | 11.00 / 11.00 / 0.0% |
| REF ficar em USDT | sim2 | 171 | 0.0 | 14 | **0.0%** | — | 11.00 / 11.00 / 11.00 | 0.0% / 0.0% | **11.00** | 11.00 / 11.00 / 0.0% |
| REF ficar em USDT | sim2 | 171 | 0.0 | 15 | **0.0%** | — | 11.00 / 11.00 / 11.00 | 0.0% / 0.0% | **11.00** | 11.00 / 11.00 / 0.0% |
| REF profit_gain padrão | sim3 | 171 | 17.6 | 13 | **1.2%** | 8.81 | 10.10 / 8.90 / 8.01 | 86.4% / 13.0% | **10.09** | 10.08 / 10.11 / 0.0% |
| REF profit_gain padrão | sim3 | 171 | 17.6 | 14 | **0.0%** | — | 10.11 / 8.92 / 8.01 | 85.4% / 12.9% | **10.08** | 10.08 / 10.11 / 0.0% |
| REF profit_gain padrão | sim3 | 171 | 17.6 | 15 | **0.0%** | — | 10.11 / 8.92 / 8.01 | 85.4% / 12.9% | **10.08** | 10.08 / 10.11 / 0.0% |
| trail 8/2.5 D1 | sim3 | 171 | 3.5 | 13 | **9.4%** | 14.76 | 10.86 / 9.71 / 8.91 | 65.2% / 0.6% | **10.87** | 10.83 / 10.88 / 1.2% |
| trail 8/2.5 D1 | sim3 | 171 | 3.5 | 14 | **0.0%** | — | 10.88 / 9.72 / 8.91 | 59.1% / 0.6% | **10.83** | 10.83 / 10.88 / 0.0% |
| trail 8/2.5 D1 | sim3 | 171 | 3.5 | 15 | **0.0%** | — | 10.88 / 9.72 / 8.91 | 59.1% / 0.6% | **10.83** | 10.83 / 10.88 / 0.0% |
| trail 12/4 D1 | sim3 | 171 | 3.2 | 13 | **7.6%** | 18.34 | 10.63 / 9.75 / 8.57 | 74.7% / 1.9% | **10.74** | 10.67 / 10.66 / 0.0% |
| trail 12/4 D1 | sim3 | 171 | 3.2 | 14 | **0.6%** | 11.34 | 10.64 / 9.88 / 8.57 | 69.4% / 1.8% | **10.68** | 10.67 / 10.66 / 0.0% |
| trail 12/4 D1 | sim3 | 171 | 3.2 | 15 | **0.0%** | — | 10.66 / 9.89 / 8.57 | 69.0% / 1.8% | **10.67** | 10.67 / 10.66 / 0.0% |
| trail 20/6 D1 | sim3 | 171 | 2.9 | 13 | **25.1%** | 13.04 | 10.48 / 9.49 / 8.57 | 74.2% / 2.3% | **11.08** | 10.78 / 10.88 / 0.6% |
| trail 20/6 D1 | sim3 | 171 | 2.9 | 14 | **0.0%** | — | 10.88 / 9.57 / 8.57 | 57.9% / 1.8% | **10.78** | 10.78 / 10.88 / 0.0% |
| trail 20/6 D1 | sim3 | 171 | 2.9 | 15 | **0.0%** | — | 10.88 / 9.57 / 8.57 | 57.9% / 1.8% | **10.78** | 10.78 / 10.88 / 0.0% |
| D1 | sim3 | 171 | 7.6 | 13 | **0.0%** | — | 10.74 / 10.07 / 9.46 | 74.3% / 0.0% | **10.64** | 10.64 / 10.74 / 0.0% |
| D1 | sim3 | 171 | 7.6 | 14 | **0.0%** | — | 10.74 / 10.07 / 9.46 | 74.3% / 0.0% | **10.64** | 10.64 / 10.74 / 0.0% |
| D1 | sim3 | 171 | 7.6 | 15 | **0.0%** | — | 10.74 / 10.07 / 9.46 | 74.3% / 0.0% | **10.64** | 10.64 / 10.74 / 0.0% |
| trail 20/6 | sim3 | 171 | 5.3 | 13 | **19.3%** | 7.37 | 9.67 / 8.03 / 5.35 | 76.8% / 29.7% | **10.32** | 9.94 / 10.05 / 3.5% |
| trail 20/6 | sim3 | 171 | 5.3 | 14 | **7.0%** | 10.42 | 9.88 / 7.87 / 5.35 | 74.8% / 28.9% | **10.06** | 9.94 / 10.05 / 1.2% |
| trail 20/6 | sim3 | 171 | 5.3 | 15 | **4.1%** | 6.01 | 9.99 / 7.89 / 5.35 | 73.2% / 28.0% | **10.06** | 9.94 / 10.05 / 0.0% |
| trail 8/2.5 perda 9 | sim3 | 171 | 4.4 | 13 | **16.4%** | 10.81 | 9.00 / 9.00 / 8.98 | 81.8% / 4.9% | **10.29** | 10.18 / 9.66 / 7.0% |
| trail 8/2.5 perda 9 | sim3 | 171 | 4.4 | 14 | **8.2%** | 19.16 | 9.04 / 9.00 / 8.98 | 79.0% / 4.5% | **10.21** | 10.18 / 9.66 / 5.3% |
| trail 8/2.5 perda 9 | sim3 | 171 | 4.4 | 15 | **3.5%** | 23.56 | 9.28 / 9.00 / 8.98 | 75.8% / 4.2% | **10.18** | 10.18 / 9.66 / 1.2% |
| REF segurar a cesta | sim3 | 171 | 1.0 | 13 | **28.7%** | 12.62 | 10.40 / 9.55 / 8.92 | 73.0% / 1.6% | **11.21** | 11.27 / 10.92 / 19.3% |
| REF segurar a cesta | sim3 | 171 | 1.0 | 14 | **23.4%** | 13.56 | 10.47 / 9.59 / 8.92 | 67.9% / 1.5% | **11.42** | 11.27 / 10.92 / 6.4% |
| REF segurar a cesta | sim3 | 171 | 1.0 | 15 | **6.4%** | 8.21 | 10.79 / 9.69 / 8.92 | 55.6% / 1.2% | **11.36** | 11.27 / 10.92 / 0.0% |
| REF ficar em USDT | sim3 | 171 | 0.0 | 13 | **0.0%** | — | 11.00 / 11.00 / 11.00 | 0.0% / 0.0% | **11.00** | 11.00 / 11.00 / 0.0% |
| REF ficar em USDT | sim3 | 171 | 0.0 | 14 | **0.0%** | — | 11.00 / 11.00 / 11.00 | 0.0% / 0.0% | **11.00** | 11.00 / 11.00 / 0.0% |
| REF ficar em USDT | sim3 | 171 | 0.0 | 15 | **0.0%** | — | 11.00 / 11.00 / 11.00 | 0.0% / 0.0% | **11.00** | 11.00 / 11.00 / 0.0% |

**Janelas sem nenhum trade, na validação:**

- D1 e variantes com D1: 56% no original, 0,6% no sim2 e 13,5% no sim3;
- profit_gain padrão: 48% no original e 0% nos outros dois.

No original, o bot passou metade do semestre parado. Por isso a mediana das falhas é exatamente 11,00.

**Incerteza (±1 erro-padrão, só janelas que não se sobrepõem):**

- validação, ~7 janelas independentes por universo:
  - taxa de sucesso em 13: até ±20 p.p.;
  - esperado com trava: ±0,2 a ±0,8 USDT;
- calibração, 25 janelas independentes: ±3 a ±9 p.p. e ±0,1 a ±0,4 USDT.

As diferenças entre as três candidatas com D1 ficam no limite do ruído: nos 3 universos juntos, 8% contra 24% são
~2 erros-padrão, e na calibração a ordem era a inversa. A diferença entre elas e "tocar 13 em
mais da metade das janelas" está **fora**.

**Ressalva do sim2 e do sim3:** no runner, a amplitude do D1 é calculada com as moedas do próprio universo. No bot, ela
usa `fall_veto_breadth_coins`, as 11 do original.

## Ciclos seguidos de 25 dias com trava (11 USDT, saldo carregado)

A trava é proporcional ao saldo do início de cada ciclo: "+18%" significa vender ao tocar 1,18 × o saldo do ciclo e
esperar o próximo ciclo. Saldo abaixo de 5,10 bloqueia.

**≈ 1 ano: 14 ciclos de 25 d (350 d), 101 inícios a cada 5 d de 15/07/2024 a 30/11/2025. ATENÇÃO: cobre quase toda a calibração (no orig, é o período onde as variantes foram escolhidas).**

| Variante | Trava | orig: mediana / P10 / pior (% acima de 11) | sim2 | sim3 |
|---|---|---|---|---|
| REF profit_gain padrão | sem trava | 6.52 / 5.00 / 4.09 (11%) | 8.19 / 6.00 / 4.61 (24%) | 6.33 / 5.06 / 4.38 (2%) |
| REF profit_gain padrão | +18% (13) | 6.41 / 5.06 / 4.09 (7%) | 9.41 / 6.31 / 4.61 (27%) | 6.22 / 4.97 / 4.38 (2%) |
| REF profit_gain padrão | +27% (14) | 6.52 / 5.00 / 4.09 (13%) | 8.19 / 6.00 / 4.61 (27%) | 6.11 / 5.04 / 4.38 (1%) |
| REF profit_gain padrão | +36% (15) | 6.52 / 5.00 / 4.09 (11%) | 8.41 / 6.06 / 4.61 (24%) | 6.32 / 5.03 / 4.38 (6%) |
| trail 8/2.5 D1 | sem trava | 11.71 / 9.74 / 8.56 (67%) | 9.71 / 8.11 / 6.89 (28%) | 8.81 / 7.36 / 6.47 (9%) |
| trail 8/2.5 D1 | +18% (13) | 12.13 / 9.74 / 8.56 (69%) | 10.47 / 8.19 / 6.89 (46%) | 8.94 / 7.48 / 6.47 (17%) |
| trail 8/2.5 D1 | +27% (14) | 11.71 / 9.74 / 8.56 (67%) | 10.80 / 8.19 / 6.89 (47%) | 9.05 / 7.49 / 6.47 (20%) |
| trail 8/2.5 D1 | +36% (15) | 11.71 / 9.74 / 8.56 (67%) | 9.83 / 8.11 / 6.89 (29%) | 8.89 / 7.36 / 6.47 (16%) |
| trail 12/4 D1 | sem trava | 14.15 / 10.85 / 8.36 (87%) | 8.90 / 7.13 / 5.99 (31%) | 7.75 / 6.86 / 5.02 (5%) |
| trail 12/4 D1 | +18% (13) | 12.21 / 10.23 / 8.36 (77%) | 8.99 / 7.19 / 6.16 (28%) | 8.08 / 6.78 / 4.74 (12%) |
| trail 12/4 D1 | +27% (14) | 13.00 / 10.70 / 8.36 (84%) | 9.41 / 7.13 / 5.99 (28%) | 7.75 / 6.64 / 5.10 (10%) |
| trail 12/4 D1 | +36% (15) | 13.72 / 10.85 / 8.36 (87%) | 8.90 / 7.13 / 5.99 (30%) | 7.75 / 6.76 / 5.04 (12%) |
| trail 20/6 D1 | sem trava | 13.71 / 10.92 / 8.36 (87%) | 9.60 / 7.06 / 6.20 (28%) | 7.54 / 5.53 / 3.85 (3%) |
| trail 20/6 D1 | +18% (13) | 12.68 / 10.07 / 8.36 (74%) | 9.30 / 7.17 / 6.16 (26%) | 8.07 / 5.58 / 5.06 (3%) |
| trail 20/6 D1 | +27% (14) | 13.11 / 10.64 / 8.36 (82%) | 9.92 / 7.06 / 6.20 (34%) | 7.64 / 5.53 / 3.85 (3%) |
| trail 20/6 D1 | +36% (15) | 13.62 / 10.75 / 8.36 (86%) | 10.29 / 7.06 / 6.20 (34%) | 7.64 / 5.53 / 3.85 (0%) |
| D1 | sem trava | 10.98 / 9.78 / 9.47 (50%) | 10.90 / 9.98 / 8.54 (49%) | 9.71 / 8.17 / 6.36 (18%) |
| D1 | +18% (13) | 10.98 / 9.78 / 9.47 (50%) | 10.92 / 9.97 / 8.54 (50%) | 9.38 / 8.13 / 6.36 (12%) |
| D1 | +27% (14) | 10.98 / 9.78 / 9.47 (50%) | 10.90 / 9.98 / 8.54 (49%) | 9.38 / 8.13 / 6.36 (14%) |
| D1 | +36% (15) | 10.98 / 9.78 / 9.47 (50%) | 10.90 / 9.98 / 8.54 (49%) | 9.53 / 8.15 / 6.36 (17%) |
| trail 20/6 | sem trava | 8.25 / 6.25 / 5.07 (21%) | 4.93 / 3.52 / 2.92 (11%) | 5.29 / 4.58 / 3.60 (8%) |
| trail 20/6 | +18% (13) | 8.13 / 6.17 / 4.86 (14%) | 5.05 / 3.51 / 2.92 (12%) | 5.48 / 4.61 / 3.60 (10%) |
| trail 20/6 | +27% (14) | 8.48 / 6.23 / 4.48 (26%) | 5.07 / 3.51 / 2.86 (9%) | 5.28 / 4.59 / 3.60 (11%) |
| trail 20/6 | +36% (15) | 8.21 / 5.96 / 5.07 (20%) | 5.07 / 3.51 / 2.66 (14%) | 5.22 / 4.59 / 3.60 (9%) |
| trail 8/2.5 perda 9 | sem trava | 7.60 / 5.69 / 5.06 (23%) | 5.96 / 4.12 / 3.11 (9%) | 5.06 / 4.56 / 4.22 (9%) |
| trail 8/2.5 perda 9 | +18% (13) | 7.44 / 5.66 / 4.67 (12%) | 6.47 / 4.59 / 3.79 (7%) | 5.08 / 4.60 / 3.47 (13%) |
| trail 8/2.5 perda 9 | +27% (14) | 7.91 / 5.71 / 5.09 (21%) | 6.41 / 4.38 / 3.16 (5%) | 5.06 / 4.50 / 3.70 (11%) |
| trail 8/2.5 perda 9 | +36% (15) | 7.93 / 5.71 / 5.06 (21%) | 5.85 / 4.12 / 3.11 (4%) | 5.06 / 4.54 / 3.41 (11%) |
| REF segurar a cesta | sem trava | 6.28 / 4.30 / 3.52 (25%) | 4.35 / 3.06 / 2.52 (2%) | 6.05 / 4.18 / 3.59 (25%) |
| REF segurar a cesta | +18% (13) | 6.70 / 4.45 / 3.52 (22%) | 5.92 / 3.63 / 2.26 (4%) | 6.28 / 4.49 / 3.25 (15%) |
| REF segurar a cesta | +27% (14) | 6.39 / 4.24 / 3.52 (21%) | 4.90 / 3.24 / 2.61 (4%) | 6.34 / 4.11 / 3.59 (19%) |
| REF segurar a cesta | +36% (15) | 6.49 / 4.46 / 3.52 (21%) | 4.41 / 3.13 / 2.53 (5%) | 6.31 / 4.21 / 3.59 (23%) |

**Só validação: 7 ciclos de 25 d (175 d), inícios 01, 06, 11, 16 e 21/05/2026 (5 inícios; quase o mesmo período, pouco independente).**

| Variante | Trava | orig: mediana / P10 / pior (% acima de 11) | sim2 | sim3 |
|---|---|---|---|---|
| REF profit_gain padrão | sem trava | 9.33 / 8.42 / 7.84 (0%) | 7.41 / 5.36 / 5.16 (0%) | 6.05 / 5.13 / 5.09 (0%) |
| REF profit_gain padrão | +18% (13) | 9.33 / 8.42 / 7.84 (0%) | 7.47 / 6.17 / 5.89 (0%) | 6.05 / 5.13 / 5.09 (0%) |
| REF profit_gain padrão | +27% (14) | 9.33 / 8.42 / 7.84 (0%) | 7.41 / 5.38 / 5.16 (0%) | 6.05 / 5.13 / 5.09 (0%) |
| REF profit_gain padrão | +36% (15) | 9.33 / 8.42 / 7.84 (0%) | 7.41 / 5.55 / 5.16 (0%) | 6.05 / 5.13 / 5.09 (0%) |
| trail 8/2.5 D1 | sem trava | 11.71 / 11.49 / 11.45 (100%) | 8.44 / 7.79 / 7.42 (0%) | 9.75 / 8.09 / 7.92 (0%) |
| trail 8/2.5 D1 | +18% (13) | 11.71 / 11.49 / 11.45 (100%) | 9.15 / 7.79 / 7.42 (0%) | 9.79 / 8.28 / 7.92 (0%) |
| trail 8/2.5 D1 | +27% (14) | 11.71 / 11.49 / 11.45 (100%) | 9.85 / 7.79 / 7.42 (40%) | 9.75 / 8.09 / 7.92 (0%) |
| trail 8/2.5 D1 | +36% (15) | 11.71 / 11.49 / 11.45 (100%) | 8.44 / 7.79 / 7.42 (20%) | 9.75 / 8.09 / 7.92 (0%) |
| trail 12/4 D1 | sem trava | 13.03 / 11.91 / 11.58 (100%) | 13.20 / 9.38 / 8.28 (80%) | 8.40 / 7.97 / 7.92 (0%) |
| trail 12/4 D1 | +18% (13) | 13.45 / 11.91 / 11.58 (100%) | 11.44 / 8.51 / 7.72 (60%) | 8.76 / 8.11 / 7.92 (0%) |
| trail 12/4 D1 | +27% (14) | 13.03 / 11.91 / 11.58 (100%) | 11.04 / 8.90 / 8.32 (60%) | 8.40 / 7.97 / 7.92 (0%) |
| trail 12/4 D1 | +36% (15) | 13.03 / 11.91 / 11.58 (100%) | 11.04 / 9.16 / 8.28 (60%) | 8.40 / 7.97 / 7.92 (0%) |
| trail 20/6 D1 | sem trava | 13.69 / 12.49 / 12.43 (100%) | 11.40 / 9.09 / 8.83 (60%) | 8.98 / 8.01 / 7.46 (0%) |
| trail 20/6 D1 | +18% (13) | 14.22 / 12.77 / 12.44 (100%) | 10.69 / 8.40 / 7.55 (40%) | 10.39 / 9.78 / 9.40 (40%) |
| trail 20/6 D1 | +27% (14) | 13.69 / 12.49 / 12.43 (100%) | 10.56 / 8.72 / 8.13 (20%) | 8.98 / 8.01 / 7.46 (0%) |
| trail 20/6 D1 | +36% (15) | 13.69 / 12.49 / 12.43 (100%) | 11.32 / 9.02 / 8.71 (60%) | 8.98 / 8.01 / 7.46 (0%) |
| D1 | sem trava | 10.94 / 9.85 / 9.30 (20%) | 11.82 / 11.12 / 10.67 (80%) | 8.50 / 8.35 / 8.33 (0%) |
| D1 | +18% (13) | 10.94 / 9.85 / 9.30 (20%) | 11.79 / 11.09 / 10.67 (80%) | 8.50 / 8.35 / 8.33 (0%) |
| D1 | +27% (14) | 10.94 / 9.85 / 9.30 (20%) | 12.00 / 11.12 / 10.67 (80%) | 8.50 / 8.35 / 8.33 (0%) |
| D1 | +36% (15) | 10.94 / 9.85 / 9.30 (20%) | 11.82 / 11.12 / 10.67 (80%) | 8.50 / 8.35 / 8.33 (0%) |
| trail 20/6 | sem trava | 11.00 / 9.81 / 9.77 (60%) | 18.85 / 8.06 / 7.79 (60%) | 6.42 / 5.07 / 5.06 (0%) |
| trail 20/6 | +18% (13) | 11.24 / 9.77 / 9.71 (60%) | 13.14 / 8.32 / 6.77 (60%) | 7.65 / 6.08 / 5.31 (20%) |
| trail 20/6 | +27% (14) | 11.00 / 9.81 / 9.77 (60%) | 12.82 / 8.63 / 7.29 (60%) | 6.42 / 5.07 / 5.06 (0%) |
| trail 20/6 | +36% (15) | 11.00 / 9.81 / 9.77 (60%) | 14.72 / 9.58 / 7.81 (80%) | 6.42 / 5.07 / 5.06 (0%) |
| trail 8/2.5 perda 9 | sem trava | 11.84 / 9.14 / 7.82 (80%) | 8.25 / 6.73 / 6.15 (0%) | 5.92 / 4.66 / 4.52 (0%) |
| trail 8/2.5 perda 9 | +18% (13) | 12.70 / 9.39 / 8.23 (80%) | 7.93 / 6.93 / 6.79 (0%) | 5.92 / 5.08 / 4.52 (0%) |
| trail 8/2.5 perda 9 | +27% (14) | 11.84 / 9.14 / 7.82 (80%) | 8.27 / 7.66 / 7.31 (0%) | 5.92 / 4.66 / 4.52 (0%) |
| trail 8/2.5 perda 9 | +36% (15) | 11.84 / 9.14 / 7.82 (80%) | 8.87 / 7.34 / 7.01 (20%) | 5.92 / 4.66 / 4.52 (0%) |
| REF segurar a cesta | sem trava | 9.56 / 9.53 / 9.52 (0%) | 12.62 / 11.96 / 11.87 (100%) | 11.66 / 11.11 / 11.00 (100%) |
| REF segurar a cesta | +18% (13) | 9.28 / 8.84 / 8.56 (0%) | 11.71 / 9.30 / 9.29 (60%) | 11.06 / 10.61 / 10.40 (60%) |
| REF segurar a cesta | +27% (14) | 10.07 / 9.14 / 9.04 (20%) | 12.70 / 9.52 / 8.72 (60%) | 12.82 / 12.35 / 12.21 (100%) |
| REF segurar a cesta | +36% (15) | 10.45 / 9.90 / 9.84 (20%) | 13.18 / 10.67 / 9.51 (80%) | 12.67 / 11.43 / 11.27 (100%) |

## Comandos para reproduzir

```bash
export TMP=/d/binance_trade_work/tmp TEMP=/d/binance_trade_work/tmp PYTHONUTF8=1
cd /d/binance_trade
.venv/Scripts/python -m simulation.objetivo_25d conferir                 # runner == modo_queda.run_window
.venv/Scripts/python -m simulation.objetivo_25d diagnostico              # tabela do diagnóstico
.venv/Scripts/python -m simulation.objetivo_25d calibrar --rodada 1      # idem 2 e 3 (só calibração, orig)
.venv/Scripts/python -m simulation.objetivo_25d congelar --melhor "trail 8/2.5 D1" --nomes ... --sobrescrever  # NÃO rodar de novo: a lista já está congelada
for universe in sim sim2 sim3; do .venv/Scripts/python -m simulation.objetivo_25d validar --universos $universe --processos 3; done
.venv/Scripts/python -m simulation.objetivo_25d detalhe --segmentos validacao calibracao   # tabelas por meta + incerteza
for universe in sim sim2 sim3; do
  .venv/Scripts/python -m simulation.objetivo_25d ciclos --periodo ano --universos $universe --processos 3
  .venv/Scripts/python -m simulation.objetivo_25d ciclos --periodo validacao --universos $universe --processos 3
done
```

Os universos rodam um por vez: rodar os 3 juntos em 4 processos estourou a memória com os outros workers ativos.

Arquivos:

- `simulation/reports/objetivo-25d-rodada{1,2,3}.csv`: calibração;
- `objetivo-25d-validacao-{orig,sim2,sim3}.csv`: calibração e validação das congeladas e referências;
- `objetivo-25d-congeladas.json`: lista congelada, parâmetros do engine e chaves do bot;
- cache por janela em `D:\binance_trade_work\tmp\objetivo25\*.pkl`.
