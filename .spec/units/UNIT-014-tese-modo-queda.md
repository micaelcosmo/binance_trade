# UNIT-014 · Tese profit_gain + modo queda, medida com as duas réguas (E9)

- **Status:** Implemented (simulação) — **resultado: reprovada** nas duas réguas na validação do universo original; nada muda no bot
- **Relatório:** `simulation/reports/tese-queda-001.md`
- **Épico:** E9 · **Prioridade:** 1 · **Tasks:** T-132
- **Depende de:** UNIT-012 (gate SMA200 diário, D-407 mantido), teses-001 (rodadas 13–66)
- **Decisões:** D-018 (réguas lado a lado), D-202 (taxa 0,1% sem BNB), D-405 (15 USDT), D-407 (gate SMA200 ligado)
- **ADRs:** ADR-0003 (credenciais nunca lidas), ADR-0013 (só mock)

## Objetivo
Testar a tese do Micael (15/11): a `profit_gain` opera na subida; um **modo queda** cuida da queda com
(1) um **detector rápido de queda + saída antecipada** (mais rápido que o SMA200 diário) e (2) **ficar em USDT**
até o regime virar. Sem short, margem ou futuros. Repique e troca de moeda ficam fora.

## Desenho do modo queda (`simulation/modo_queda.py`)
- **Detector** calculado no fechamento de cada vela de 15m, usando só velas de 1h **fechadas**. Componentes
  ligáveis um a um (parâmetros em `QuedaParams`):
  - mercado: BTC abaixo da sua EMA de N horas (com margem) e/ou BTC X% abaixo da máxima de N dias;
  - amplitude: fração das moedas do universo abaixo da EMA de N horas ≥ limiar;
  - ativo: preço do ativo X% abaixo da máxima de N dias, ou abaixo da EMA de N horas.
  - combinação "qualquer" (OU) ou "todos" (E); **espera** (`hold_h`): o sinal só apaga depois de N horas sem disparar.
- **Com o detector ligado:** não entra (candidata vetada) e, com posição aberta, **vende na abertura da vela de 15m
  seguinte** (motivo `SAIDA_QUEDA`). Depois fica em USDT até o detector apagar.
- **Gate SMA200 diário do ativo continua ligado** em todas as variantes (D-407).
- **Desligado = comportamento atual.** A extensão do `engine.py` (`simulate_position(..., last_bar, exit_flags)`)
  tem default `None`; os trades do `engine.run` com os parâmetros padrão foram comparados antes/depois (hash idêntico).

## Réguas (D-018), sempre as duas
- **Régua C:** lucro ≥ +3% em ≥ 70% das janelas de 10 d **E** retorno médio por janela > 0.
- **Régua de ciclos:** 15 USDT em ciclos de 10 d seguidos (início deslocado 0, 3 e 6 d) termina acima de 15 USDT
  **nos 3 deslocamentos** (calibração e validação começam cada uma com 15 USDT).
  Reporta saldo final, ciclos até bloquear (< 5,10 USDT), queda máxima do pico e % de ciclos com +3%.
- **Execução:** 15 USDT por janela, entrada all-in 99%, ordem mínima 5 USDT, veto de entrada < 5,10 USDT, taxa 0,1% +
  slippage 0,05% por lado, sinal na vela fechada e fill na abertura seguinte, stop vence o alvo na mesma vela,
  posição aberta marcada a mercado no fechamento da última vela da janela.
- **Referências em toda tabela:** profit_gain atual (gate SMA200, sem modo queda), segurar a cesta igual-ponderada
  (teórica: ignora a ordem mínima) e ficar em USDT. Também % do tempo em USDT, trades por janela e taxas pagas.

## Protocolo anti-viés
- Janelas de passo 1 d. **Calibração** = janelas que terminam ≤ 2026-04-30; **validação** = começam depois.
- Hipóteses do detector escolhidas por **diagnóstico** dos trades da calibração (universo original), algumas dezenas de
  variantes no máximo.
- **Lista de candidatas congelada** em `simulation/reports/tese-queda-001-congeladas.json` (com data/hora) **antes** de
  rodar qualquer janela de validação; depois validação nos 3 universos (original, sim2, sim3) sem reajuste.
- Ciclos da calibração e da validação começam cada um com 15 USDT.

## Critérios de aceite
- [x] Detector + saída antecipada parametrizáveis; desligado = engine atual (hash dos trades igual antes/depois, 8 execuções; runner de janela = `engine.run` em 397/661/332 trades).
- [x] Harness das duas réguas com 15 USDT (janelas do zero + ciclos seguidos 0/3/6 d).
- [x] Lista congelada com data/hora antes da validação (2026-11-15 22:29, 4 candidatas + 2 controles).
- [x] Relatório `simulation/reports/tese-queda-001.md` com resumo honesto no topo e comandos para reproduzir.
- [x] `simulation/estrategias/tese-queda-NN.json` só para candidatas que passem em ≥ 1 régua na validação do universo original: **nenhuma passou, nenhum arquivo**.

## Resultado (resumo)
- Régua C inalcançável: máximo de +3% em 26,7% das janelas (sim2, validação) com modo queda; profit_gain atual 10–32%.
- Régua de ciclos na validação do original: melhor R2i 17,17 / 14,93 / 15,09 USDT (não passa); profit_gain atual 13,64 / 12,94 / 11,44.
- Efeito robusto: perde menos que a profit_gain atual nos 6 cenários (+0,7 a +2,7 p.p. por janela), ficando 82–93% do tempo em USDT.
- Detector rápido e veto por queda da própria moeda pioram; saída antecipada tem efeito pequeno e de sinal trocado.

## Fora de escopo
- Mudar `binance_trade_bot/` (vira unidade própria só se a simulação aprovar e o Micael decidir).
- Simular a IA Gemini (o oráculo mock aprova tudo que passa no Porteiro, como na sim-001).
