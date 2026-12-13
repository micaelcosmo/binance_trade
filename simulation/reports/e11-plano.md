# E11 — Pesquisa de estratégia: 11 → 13/14/15 USDT em ≤ 25 dias (plano e estado)

Arquivo de estado do orquestrador. Se a sessão cair, retomar por aqui.
Pedido do Micael (13/12/2026 02:20): "Pode continuar... com autonomia até às 8h. Coloca um agendador porque vai
resetar a sessão às 7:10. A ideia é chegar em uma estratégia realmente que leve 11 dólares para 13, 14, 15 ou mais
em 25 dias." (Ele foi dormir às 02:21.)

## Contexto (E10, já entregue: simulation/reports/e10-relatorio-final.md)
- profit_gain e variações de config NÃO batem: melhor congelada (trail 8/2.5 D1) toca 13 em 8,2% da validação,
  esperado 10,95. Ganho por trade −0,09% (precisa +1,10%). Mercado: moeda mediana toca +18% em 24–27% das janelas;
  melhor moeda com hindsight em 74%.
- Conclusão: precisa de outra FAMÍLIA de estratégia (não ajuste de parâmetro). Hipótese: seguir tendência /
  momentum concentrado (pegar a moeda que está andando e deixar o ganho correr), com filtro de regime para ficar em
  USDT nas quedas.

## Protocolo comum (vale para todos os workers)
- Dados: `data/sim` (11 moedas: ADA AVAX BNB BTC DOGE ETH LINK POL SOL TRUMP XRP), `data/sim2` (10), `data/sim3` (10);
  velas 15m/1h/1d (4h só no sim); de 2024-07-01 a 2026-11-11.
- Janela: começa todo dia 00:00 UTC, dura 25 dias, parte de 11 USDT. Indicadores podem usar histórico anterior ao
  início (aquecimento), nunca dado futuro.
- **Calibração:** só universo `sim`, janelas que TERMINAM até 2026-04-30.
- **Congelar** (JSON com horário) no máx. 3 candidatas ANTES de rodar qualquer validação.
- **Validação (uma vez, sem reajuste):** V1 = `sim` com janelas que começam ≥ 2026-05-01; V2 = `sim2` e `sim3`
  inteiros (moedas nunca vistas), reportando também o recorte ≥ 2026-05-01.
- Custos: taxa 0,1% + slippage 0,05% por lado; ordem mínima 5 USDT; spot, sem alavancagem, sem short.
- Execução: decisão na vela FECHADA, preenchimento na abertura da próxima (+slippage); stop intravela no pior caso
  (O→L→H→C); trava de meta: equity líquida a mercado ≥ meta → vende na meta e para até o fim da janela.
- Métricas: toca 13/14/15 (%), dias até tocar, saldo esperado no dia 25 com trava em 13 (e 14, 15), mediana,
  P(final < 9), P(final < 11), pior, trades/janela, % do tempo em USDT, erro-padrão por blocos independentes.
- Sanidade do simulador: reproduzir "segurar a cesta" (toca 13 em ~26–28% na validação, objetivo-25d-001.md) e
  ficar em USDT = 11,00.
- Critério de sucesso PRÉ-DECLARADO (validação V1+V2): toca 13 ≥ 50%, esperado com trava ≥ 11,5,
  P(final < 9) ≤ 5%. Se nada passar, reportar a fronteira honesta (melhor toque × risco).
- Contar e listar TODAS as variantes tentadas na calibração (teste múltiplo).

## Workers (E11)
| task | agente | família | prazo |
|---|---|---|---|
| T-141 | ag-momentum | rotação por momentum entre moedas (top-1/top-2) + filtro de regime | congelar 05:15, relatório 06:00 |
| T-142 | ag-tendencia | rompimento/tendência por moeda (Donchian, ATR chandelier, squeeze) + regime | congelar 05:15, relatório 06:00 |
| T-143 | (orquestrador / ag-auditor) | auditoria adversarial: reimplementar a melhor candidata de forma independente | 06:00–06:45 |
| T-144 | orquestrador | relatório final E11 + commit/push + tracker | até 07:05 (sessão reseta 07:10); fechamento 07:13–08:00 |

## Agendador (CronCreate, só nesta sessão)
- heartbeat de hora em hora (:23, 03h–06h): se ocioso, retomar por este arquivo.
- 07:13 one-shot: retomar após reset, conferir entregas, fechar relatório e commit.
- 07:47 one-shot: entregar ao Micael até 08:00 o que houver, honestamente.

## Estado (atualizar a cada passo)
- 02:25 plano escrito; workers sendo lançados.
- 02:30 agendador criado (heartbeat :23 de 03h a 06h; 07:13 retomada; 07:47 fechamento). Painel reiniciado em :5055.
- 02:31 lançados ag-momentum (T-141, simulation/pesquisa/momentum.py, relatório e11-momentum.md) e
  ag-tendencia (T-142, simulation/pesquisa/tendencia.py, relatório e11-tendencia.md). Prazos: congelar 05:15,
  relatório 06:00. Próximo do orquestrador: revisar entregas, T-143 auditoria independente, T-144 relatório final.
- 02:48 T-142 (tendência) entregue e conferido: NÃO passa (melhor C: toca 13 em 28,6%, esperado 11,07 ±0,16, P<9 0,16%;
  cesta 27,8% / 10,86 / 15,6%). Argumento: sem vantagem, p_toque ≈ (E−L)/(G−L). Relatório e11-tendencia.md.
- 02:50 ag-tendencia retomado para T-145 (fronteira toque × risco, prazo 04:45, e11-fronteira.md).
- 02:59 T-145 (fronteira) entregue e conferido: 15 combinações (piso L × meta G) todas ABAIXO do teórico de vantagem
  zero p=(11−L)/(G−L); esperado 10,50–10,77. Meta 13: piso 10 → 25%, piso 9 → 36%, piso 8 → 40%. Relatório e11-fronteira.md.
  Falta: ag-momentum (T-141, prazo 06:00). Depois: auditoria (T-143) só se houver candidata positiva; relatório final T-144.
- 03:15 T-141 conferido (não passa). Relatório final escrito; commit e push em seguida. E11 done.
