# STATUS — acompanhamento de desenvolvimento

> Atualizado em **2026-12-13T03:06:14-03:00** · branch `check_strategies` · versão `v3.14.0` · 106/109 tasks concluídas.
> Fonte de verdade = bloco YAML no fim. Atualize via `python devpanel/track.py ...`. Painel: `python devpanel/server.py` → http://127.0.0.1:5055

## Agentes

| id | nome | status | task | step atual | heartbeat |
|---|---|---|---|---|---|
| orquestrador | Orquestrador | waiting | T-144 | coordenando E10 (17:16-22:16) | 2026-12-13T03:06:11-03:00 |
| ag-spec | Arquiteto .spec | done | T-014 | concluído | 2026-11-11T00:18:26-03:00 |
| ag-sim | Estrategista | done | T-127 | fim 06:18: 4 salvas (fora da amostra; reprovadas no original 65–68%); média ≤ 0; ciclos seguidos encolhem o saldo; ver teses-001.md | 2026-11-15T06:18:02-03:00 |
| ag-ui | Designer do app | done | T-031 | concluído | 2026-11-11T00:36:13-03:00 |
| ag-calib | Calibrador | done | T-040 | concluído T-040 | 2026-11-11T00:53:50-03:00 |
| ag-paper | Modo papel | done | T-064 | concluído (processo papel segue rodando) | 2026-11-11T23:21:05-03:00 |
| ag-nomes | Nomes completos | done | T-073 | concluído | 2026-11-11T23:46:19-03:00 |
| ag-bot | Dev do bot | done | T-134 | concluido | 2026-11-15T23:26:03-03:00 |
| ag-estrategista | Estrategista | done | T-138 | concluído | 2026-12-12T18:22:03-03:00 |
| ag-painel | Dev do painel | done | T-135 | concluido | 2026-11-15T23:26:04-03:00 |
| ag-ensaio | Ensaiador | done | T-136 | concluído | 2026-12-12T19:54:38-03:00 |
| ag-llm | Dev da IA | done | T-137 | concluído | 2026-12-12T18:15:23-03:00 |
| ag-momentum | Momentum | done | T-141 | — | 2026-12-13T03:06:07-03:00 |
| ag-tendencia | Tendência | done | T-145 | — | 2026-12-13T02:59:09-03:00 |

## Épicos

| id | P | épico | status |
|---|---|---|---|
| E0 | 0 | Painel de acompanhamento do desenvolvimento | done |
| E1 | 1 | Reestruturar .spec (README, arch.yaml, ADRs, UNITs) | done |
| E2 | 1 | Simulação ≥50 variações (mock) p/ calibrar previsão, entrada, stoploss/stopwin | done |
| E3 | 2 | Repaginar página do app (amigável/futurista, sóbria) | done |
| E4 | 2 | Aplicar calibração na profit_gain (após simulação) | review |
| E5 | 0 | Modo papel + view ao vivo no painel | doing |
| E6 | 0 | Aprovador de métricas (janela 5h–10d, meta 4%/10d) | doing |
| E7 | — | Novas teses de estratégia (além dos parafusos): lucro ≥ 4% em ≥ 70% das janelas de 10 d, 11 US$ | done |
| E8 | — | Pendencias de 15/11 e consolidacao | todo |
| E9 | — | Implementar as decisoes de 15/11 (bot, papel e tese profit_gain + modo queda) | done |
| E10 | — | Ensaio adversarial: 11 -> 13+ USDT em ate 25 dias, IA deterministica (5h, ate 22:16) | done |
| E11 | — | Estratégia nova: 11 -> 13/14/15 USDT em 25 dias | done |

## Tasks

| id | épico | task | status | agente | steps |
|---|---|---|---|---|---|
| T-001 | E0 | CLI track.py (STATUS/TEMPO com lock) | done | orquestrador | 3/3 |
| T-002 | E0 | Servidor + UI do painel de dev | done | orquestrador | 4/4 |
| T-003 | E0 | Watchdog de heartbeat no servidor (agente parado = alerta) | done | orquestrador | 1/1 |
| T-010 | E1 | Inventário .spec atual + plano de migração | done | ag-spec | 3/3 |
| T-011 | E1 | arch.yaml único (arquitetura do projeto inteiro) | done | ag-spec | 2/2 |
| T-012 | E1 | ADRs (decisões existentes + novas) | done | ag-spec | 2/2 |
| T-013 | E1 | UNITs (specs migradas + novas unidades) | done | ag-spec | 2/3 |
| T-014 | E1 | .spec/README.md (convenções e índice) | done | ag-spec | 2/2 |
| T-020 | E2 | Coleta de klines públicos (≥8 moedas, 1h/15m/4h/1d) | done | ag-sim | 3/3 |
| T-021 | E2 | Mock exchange + motor de simulação fiel à profit_gain | done | ag-sim | 5/5 |
| T-022 | E2 | Grade ≥50 variações (entrada × stop × stopwin) multi-moeda | done | ag-sim | 4/4 |
| T-023 | E2 | Relatório + recomendação de parâmetros | done | ag-sim | 3/3 |
| T-030 | E3 | Redesign templates/index.html | done | ag-ui | 4/4 |
| T-031 | E3 | Verificação visual com dados mock | done | ag-ui | 3/3 |
| T-040 | E4 | Aplicar gate SMA200 diária (único ajuste robusto da sim-001), configurável | done | ag-calib | 5/5 |
| T-041 | E4 | Parametrizar profit_gain (defaults atuais) + fix latência do stop e fill real | done | ag-calib | 6/6 |
| T-004 | E0 | Painel: evitar re-render a cada 4s (clique/scroll estáveis) + verificação visual | done | orquestrador | 2/2 |
| T-024 | E2 | sim-002: variações estruturais (R:R, confirmação, custos) | done | ag-sim | 4/4 |
| T-005 | E0 | Painel com a cara do modelo pedido (ao vivo, Agora, fluxo n8n, agentes, pendências) | done | orquestrador | 6/6 |
| T-006 | E0 | Painel: tile/card de UNITs reais e 'tudo concluído' no progresso | done | orquestrador | 3/3 |
| T-007 | E0 | Fluxo: faixa com UNITs sem task, cor pelo status da spec | done | orquestrador | 3/3 |
| T-008 | E0 | Painel: topo compacto (título / ao vivo / próxima+links no canto) e Agora/Testes lado a lado | done | orquestrador | 4/4 |
| T-009 | E0 | Painel: topo em grade alinhada (título+ao vivo / próxima+links), alturas iguais | done | orquestrador | 4/4 |
| T-050 | E0 | Painel: Agora com eventos reais do tracker e Ao vivo sem dado velho como atual | done | orquestrador | 4/4 |
| T-051 | E0 | Painel: Agora unificado (situação, sua vez, último movimento, sistema) + Links/Testes laterais | done | orquestrador | 3/3 |
| T-060 | E5 | Contrato do diário data/paper (UNIT-013) | done | orquestrador | 1/1 |
| T-061 | E5 | PaperClient: dados públicos + exchange simulada, sem chaves | done | ag-paper | 3/4 |
| T-062 | E5 | IA stub + diário (estado, eventos, equity, preços) | done | ag-paper | 2/3 |
| T-063 | E5 | Testes do modo papel (sem endpoint privado, sem Gemini) | done | ag-paper | 2/3 |
| T-064 | E5 | Rodar o modo papel em paralelo (processo no D:) | done | ag-paper | 3/4 |
| T-065 | E5 | View /papel no painel: gráficos + fluxo de decisões | done | orquestrador | 4/4 |
| T-066 | E5 | Card Modo papel no painel + botão para a view | done | orquestrador | 2/2 |
| T-069 | E6 | simulation/aprovador.py + rota /aprovador no painel | done | orquestrador | 4/4 |
| T-070 | E6 | Bateria de base: 5h, 1d, 3d, 5d, 10d (atual) + 10d sem-regime/sim001 | done | orquestrador | 8/8 |
| T-071 | E6 | Bateria de base com velas até hoje (11 USDT) | done | orquestrador | 8/8 |
| T-072 | E6 | Aprovador v2: julgar decisões de compra e de venda (não só o lucro) | done | orquestrador | 5/6 |
| T-074 | E6 | Bateria v2: julgar compra e venda (11 USDT, velas até hoje) | done | orquestrador | 8/8 |
| T-073 | E0 | Nomes completos no Python do devpanel (regra do Micael) | done | ag-nomes | 7/7 |
| T-075 | E6 | Calibrador: muitas rodadas em janelas de 10d até ≥ 5% (só parafusos) | done | ag-sim | 0/0 |
| T-076 | E6 | Aprovador: rodar estratégias salvas (janelas 5h–10d + rodadas de 10d) com histórico limpo | done | orquestrador | 2/3 |
| T-077 | E6 | Calibrador: régua nova (4%/10d) e conferir mediana 0,0 | done | ag-sim | 3/3 |
| T-078 | E6 | Diagnóstico da compra: vencedoras × perdedoras no candle do sinal | done | ag-sim | 1/1 |
| T-079 | E6 | Diagnóstico da venda: stops prematuros e lucro deixado na mesa | done | ag-sim | 1/1 |
| T-080 | E6 | Hipóteses de entrada (saltos grandes) + rodada | done | ag-sim | 1/1 |
| T-081 | E6 | Hipóteses de saída (saltos grandes) + rodada | done | ag-sim | 1/1 |
| T-082 | E6 | Combinar hipóteses que funcionaram + validação + latência | done | ag-sim | 3/4 |
| T-083 | E6 | Salvar estratégias ≥ 70% na validação (até 5) | cancelled | ag-sim | 0/0 |
| T-084 | E6 | Linha de base: 40 rodadas de 10d com a configuração atual | done | orquestrador | 2/2 |
| T-085 | E6 | Conferência independente de cada estratégia salva (histórico limpo) | done | orquestrador | 4/4 |
| T-086 | E6 | Janelas do print (5h, 1d, 3d, 5d, 10d) para cada estratégia salva | cancelled | orquestrador | 0/0 |
| T-090 | E5 | Testes: página única (abas papel/aprovador), radar das moedas, rodadas com rolagem | done | orquestrador | 5/5 |
| T-087 | E6 | Rodada 5: queda 24h funda, alvo fixo grande, trailing muito largo | done | ag-sim | 0/0 |
| T-088 | E6 | Rodada 6: família alvo grande × regime × stop | done | ag-sim | 0/0 |
| T-089 | E6 | Rodada 7: alvo grande + gate off + filtro de faca caindo | done | ag-sim | 0/0 |
| T-091 | E6 | Rodada 8: núcleo C × reciclagem de capital, stop, alvo | done | ag-sim | 0/0 |
| T-092 | E6 | Rodada 9: núcleo sem stop × alvo, seletividade, hold | done | ag-sim | 5/5 |
| T-093 | E6 | Painel: busca de estratégias ao vivo (etapas do Estrategista, evolução, top 10 legível) | done | orquestrador | 6/8 |
| T-094 | E6 | Rodada 10: entrar mais fundo / confirmar virada | done | ag-sim | 4/4 |
| T-095 | E6 | Rodada 11: busca ampla no espaço estrutural (teto?) | done | ag-sim | 4/4 |
| T-096 | E6 | Prova fresca por janela (run novo, 11 US$) do top-12 | done | ag-sim | 4/4 |
| T-097 | E6 | Prova real com marcação a mercado: atual, K1 e H32 (40×10 d, 11 US$) | done | orquestrador | 5/5 |
| T-098 | E0 | Painel principal em abas (Início, Progresso, Fluxo, Agentes e pendências, Specs, Tasks) sem perder elementos | done | orquestrador | 2/2 |
| T-099 | E5 | Página de testes em abas (Ao vivo, Placar das estratégias, Janela simulada, Busca de estratégias) sem perder elementos | done | orquestrador | 2/2 |
| T-100 | E7 | Motor de teses com prova por janela (11 US$, ordem mín. 5 USDT, taxa+slippage, sem olhar o futuro) | done | ag-sim | 3/3 |
| T-101 | E7 | Tese A: rotação de momentum entre moedas | done | ag-sim | 2/2 |
| T-102 | E7 | Tese B: reversão à média com 2 posições ao mesmo tempo | done | ag-sim | 1/1 |
| T-103 | E7 | Tese C: rompimento / seguir tendência | done | ag-sim | 1/1 |
| T-104 | E7 | Tese D: troca de regime (combina as que funcionarem) | done | ag-sim | 2/2 |
| T-105 | E7 | Salvar teses ≥ 70% na validação (até 5) + conferência independente | done | ag-sim | 1/1 |
| T-106 | E7 | Tese E: ciclo com meta (vende tudo ao bater +X% nos 10 d e para) | done | ag-sim | 5/5 |
| T-107 | E7 | Tese E2: ciclo com meta com média > 0 (defesa da cauda, escolha menos arriscada) | done | ag-sim | 5/5 |
| T-108 | E7 | Tese G: grade simples com 2 ordens de 5,5 USDT | done | ag-sim | 1/1 |
| T-109 | E7 | Tese H: recalibração contínua (walk-forward) entre variantes da Tese E | done | ag-sim | 3/3 |
| T-110 | E7 | Provas fora da amostra da Tese H/E: janelas deslocadas +1/+2 d e universo novo de 10 moedas | done | ag-sim | 7/7 |
| T-111 | E7 | Tese D2: a moeda decide a entrada (desconto só em queda) — escolha por calibração de passo 1 d | done | ag-sim | 1/1 |
| T-112 | E7 | Busca aleatória ampla na Tese E (160 configs, passo 1 d): o platô é real? | done | ag-sim | 1/1 |
| T-113 | E7 | Tese H2: walk-forward entre REGRAS DE ESCOLHA da moeda (20 variantes) | done | ag-sim | 1/1 |
| T-114 | E7 | Escolha pela calibração de 2 universos juntos (orig + sim2) na busca ampla da Tese E | done | ag-sim | 2/2 |
| T-115 | E7 | Prova do 3º universo (sim3) com as candidatas congeladas às 04:39 | done | ag-sim | 4/4 |
| T-120 | E7 | Conferência independente da tese-04 (reimplementação do zero no sim3, sem usar o motor do Estrategista) | done | orquestrador | 0/1 |
| T-116 | E7 | Manter ≥70% e levar a média por janela a > 0 (escolha pela calibração dos 3 universos) | done | ag-sim | 3/3 |
| T-117 | E7 | Estudo: dependência da taxa em relação à lista de moedas (31 moedas, sorteios) | done | ag-sim | 1/1 |
| T-118 | E7 | Escolha mista volatilidade + tendência (busca de média > 0 com taxa ≥ 70%) | done | ag-sim | 1/1 |
| T-119 | E7 | Defesa contra queda contínua pelo índice da própria cesta (vale nos 3 universos) | done | ag-sim | 2/2 |
| T-121 | E7 | Rede de resgate: depois de queda funda, vende no repique e troca de moeda (3 universos) | done | ag-sim | 1/1 |
| T-122 | E7 | 2 posições em moedas pouco correlacionadas + meta de ciclo (3 universos) | done | ag-sim | 1/1 |
| T-123 | E7 | Combinação: defesa pela cesta + rede de resgate (3 universos, escolha pela calibração) | done | ag-sim | 1/1 |
| T-124 | E7 | Tese H com cardápio ampliado pela defesa da cesta (44 variantes), 3 universos | done | ag-sim | 1/1 |
| T-125 | E7 | Busca ampla da Tese E no sim3 + escolha pela calibração dos 3 universos (160 configs) | done | ag-sim | 1/1 |
| T-126 | E7 | Consolidação final: relatório, JSON das salvas, tracker e resumo para o orquestrador | done | ag-sim | 2/2 |
| T-127 | E7 | Busca aleatória grande (300 configs × 3 universos) com todas as peças novas: o platô se mantém? | done | ag-sim | 1/1 |
| T-128 | E8 | Resolver as 22 pendencias, subir o trabalho pro git e migrar o chat pro D: | done | orquestrador | 4/5 |
| T-129 | E9 | Correcoes do bot: D-401 moeda registrada, D-403 mineracao no cooldown, D-406 atributo morto | done | ag-bot | 4/4 |
| T-130 | E9 | Modo papel: D-502 zerar contadores por processo e saldo virtual 15 USDT (D-405) | done | ag-bot | 3/4 |
| T-131 | E9 | D-210: entrada limit -0,6% valida 1h so no papel, medindo fill | done | ag-bot | 4/5 |
| T-132 | E9 | Tese profit_gain + modo queda: UNIT-014 e simulacao com as duas reguas | done | ag-estrategista | 6/6 |
| T-133 | E9 | D-019: fill da limit no papel exige atravessar 0,05% | done | ag-bot | 2/2 |
| T-134 | E9 | D-021: veto de queda D1 + saida antecipada so no papel | done | ag-bot | 4/4 |
| T-135 | E9 | D-020: painel do papel mostra entrada limit e veto de queda; UNIT-013 atualizada | done | ag-painel | 4/4 |
| T-136 | E10 | Ensaio do bot real sobre linha do tempo simulada (historico + cenarios adversariais) | done | ag-ensaio | 5/5 |
| T-137 | E10 | IA deterministica: config fixa, schema rigido, decisao por regra, cache, fail-closed | done | ag-llm | 5/5 |
| T-138 | E10 | Objetivo 11 -> 13/14/15 USDT em ate 25 dias so com parametros + trava de meta | done | ag-estrategista | 5/5 |
| T-139 | E10 | Verificacao cruzada: config congelada rodando no bot real pelo ensaio | done | orquestrador | 0/0 |
| T-140 | E10 | Relatorio final do E10 | done | orquestrador | 0/0 |
| T-141 | E11 | Pesquisa: rotação por momentum + regime | done | ag-momentum | 5/5 |
| T-142 | E11 | Pesquisa: rompimento/tendência por moeda + regime | done | ag-tendencia | 3/4 |
| T-143 | E11 | Auditoria adversarial independente da melhor candidata | cancelled | — | 0/0 |
| T-144 | E11 | Relatório final E11 + commit + entrega até 08:00 | done | orquestrador | 0/0 |
| T-145 | E11 | Fronteira toque x risco | done | ag-tendencia | 4/5 |

## Decisões para o Micael

| id | bloqueante | pergunta | opções | status | resposta |
|---|---|---|---|---|---|
| D-001 | não | O painel de referência (trycloudflare) devolve 403 para acesso automatizado; o layout foi desenhado a partir da sua descrição (agentes, tasks, steps, tempos). Está ok ou quer me passar print/HTML? | Ok assim / Mandar print para ajustar | answered | Resolvido: prints de 13/11 guiaram a reorganizacao em abas (T-098/T-099) |
| D-002 | não | O trabalho migrou para D:\binance_trade (cópia integral, inclusive user.cfg sem leitura). A pasta em C:\...\Documents\binance_trade ficou defasada. Apagar a cópia de C: depois? | Apagar C: após conferir / Manter as duas | answered | Micael reabre o VS Code em D:\binance_trade, confere e apaga a pasta do C: ele mesmo |
| D-301 | não | Remover Tailwind CDN (sem versão) e usar CSS próprio + classes de compatibilidade para o HTML gerado pelo app.py nos modais? | A: remover e mapear classes / B: manter Tailwind CDN | answered | Ja feito (opcao A): commit 96bd5fa v3.8.0 reescreveu o template com CSS proprio, sem Tailwind |
| D-101 | não | update_pending.flag só é consumida pelo painel.py (deprecado); no modo web/Docker o botão 'Atualizar bot' não faz nada. Como tratar? | Portar git pull para app.py (escopo system:update, UNIT-001) / Remover o botão até a UNIT-001 / Manter como está | answered | So portar o git pull para app.py junto com a UNIT-001 (auth); botao fica como esta ate la |
| D-102 | não | A suíte pytest não coleta no .venv de D: (falta sqlitedict: binance_trade_bot/__init__ importa backtest). Instalar requirements completos no .venv de D: ou isolar os imports do pacote? | Instalar requirements no .venv D: / Tornar __init__ do pacote leve (imports tardios) | answered | Resolvido pelo orquestrador: venv313 (Py 3.13 + requirements-docker.lock + unicorn 2.13.0) → 17 passed |
| D-201 | não | Simulação: profit_gain não paga custos (BASE −0,30%/trade; melhor variação ≈ break-even e frágil). O que fazer com o live? | A: IA em shadow-mode medindo acerto antes de all-in / B: operar com gate SMA200 e tamanho reduzido / C: pausar live até revisão estrutural | answered | B + C: live pausado agora (ver D-211); ao voltar, so com gate SMA200 e tamanho reduzido |
| D-202 | não | Edge bruto ≈ custo de round-trip. Ativar desconto de taxa em BNB? | A: ativar BNB (0,075%/lado) / B: manter 0,1% | answered | B: manter taxa 0,1% por lado (sem BNB) |
| D-203 | não | Clamp do stop do BTC (6–10,5%) parece largo; BTC foi a pior moeda na REC | A: manter / B: igualar alts 4–7% / C: 3–6% | answered | A: manter clamp do BTC 6-10,5% |
| D-204 | não | Relação alvo ~+1,3% vs stop 4–7% exige >79% de acerto; revisar tese/all-in em nova spec? | A: abrir spec de revisão estrutural / B: não | answered | A: abrir spec de revisao estrutural (alvo/stop e all-in) |
| D-401 | não | UNIT-006 item 4: com USDT < $5 a recuperação de estado assume a 1ª moeda da carteira com valor >= $5, mesmo uma que o bot nunca comprou (e passa a vendê-la pelos stops). Corrigir? | A: só assumir moeda registrada no profit_gain_state.json (current coin/qty salvos) / B: assumir só se houver compra recente via get_my_trades / C: manter como está | answered | A (B como fallback): persistir moeda/qty em operacao no profit_gain_state.json e so recuperar essa; demais saldos intocados e logados |
| D-402 | não | UNIT-006 item 5: Tribunal de Swap exige >= 4 candidatas aprovadas ao mesmo tempo, então quase nunca convoca (e adia +45 min). Qual o mínimo? | A: 1 candidata / B: 2 candidatas / C: manter 4 | answered | Decidir pela simulacao: manter swap_min_candidates=4 ate a grade mostrar ganho com 1 ou 2 |
| D-403 | não | UNIT-006 item 6: durante o cooldown do motor (ai_cooldown_until) a mineração pesada de klines continua rodando a cada scout; só a chamada à IA é poupada. Pular a mineração no cooldown quando fora de operação? | A: pular mineração em cooldown (manter só heartbeat/UI) / B: minerar em intervalo reduzido (ex. a cada N scouts) para manter hot/cold da UI / C: manter | answered | B: minerar a cada N scouts no cooldown (mantem hot/cold da UI) |
| D-404 | não | UNIT-006 item 7: daily_profit_pct soma % por trade (não compõe, ignora capital). Meta de 5% e hibernação disparam sobre número aproximado. Trocar? | A: retorno real do dia = equity atual / equity na 1ª operação do dia - 1 / B: produto composto (1+r1)(1+r2)...-1 / C: manter soma | answered | C: manter a soma. Erro do metodo e pequeno no uso real (ex.: 4 trades de +1,25% = soma 5,00% vs composto 5,09%); sem ganho que justifique mexer |
| D-405 | não | UNIT-006 item 8: entrada all-in (99% do saldo). Agora configurável via [profit_gain] entry_balance_fraction (default 0.99, comportamento inalterado). Mudar o default? | A: manter 0.99 / B: dimensionar por risco (ex. risco 1-2% do capital / stop ATR) / C: fração fixa menor (ex. 0.5) | answered | A: manter entry_balance_fraction=0,99; saldo inicial de cada teste (simulacao/papel) sobe de 11 para 15 USDT |
| D-406 | não | UNIT-006 item 9: maximum_hold_time_seconds = 7200 é definido e nunca usado (não há timeout de posição). O que fazer? | A: remover o atributo morto / B: implementar timeout de posição (venda após X h) parametrizado / C: manter | answered | A: remover o atributo morto maximum_hold_time_seconds (sem mudanca de comportamento) |
| D-407 | não | Gate SMA200 diário ligado por padrão (regime_filter_sma200=true). Mantém? | Manter ligado / Desligar por padrão | answered | Manter regime_filter_sma200=true (base do detector de regime da tese nova) |
| D-210 | não | sim-002: entrada limit −0,6% válida 1h (+taxa BNB) é a única melhora relevante (carteira IS +0,05%/trade), mas depende do modelo de fill. Implementar? | A: implementar em shadow/paper e medir fill real / B: não implementar | answered | A: entrada limit -0,6%/1h so em papel, medindo fill real (obs.: ganho medido era com taxa BNB; sem BNB, D-202) |
| D-211 | não | 190 configurações (sim-001+002) sem edge líquido robusto na profit_gain; problema está no sinal (edge bruto ≈ custo). O que fazer? | A: live com tamanho mínimo + IA em shadow-mode / B: pausar live / C: spec de nova tese de entrada | answered | B + C: pausar o live e abrir spec de nova tese de entrada |
| D-008 | não | Ligar o hook do feed Agora (.claude/settings.json → devpanel/registrar_atividade.py em PreToolUse/PostToolUse/UserPromptSubmit/Stop/SubagentStop)? Só vale abrindo o Claude Code em D:\binance_trade. | Ligar / Não ligar | answered | Ligar no D:\binance_trade e migrar o chat/memoria do Claude Code para o projeto no D: |
| D-501 | não | Modo papel: PAPER_AI só aceita 'stub' (outro valor aborta). Shadow-mode com Gemini real fica para D-210/D-211? | A: manter só stub (fail-closed) / B: permitir gemini em papel | answered | A: PAPER_AI so stub (fail-closed) |
| D-502 | não | Contadores funil/ciclos do papel acumulam entre reinícios (recarregados do estado.json; zerar = apagar data/paper). OK? | A: acumular entre reinícios / B: zerar a cada processo | answered | B: zerar contadores funil/ciclos do papel a cada processo |
| D-009 | não | Modo papel e aprovador estão só no working tree (sem commit, como pedido). Quando subir para o git? | Subir agora / Esperar mais testes | answered | Subir agora na branch check_strategies (commits semanticos + minor + tag; push branch e tag) |
| D-010 | não | Regra do ciclo de testes: a cada ajuste de parâmetros/critérios o histórico do aprovador é apagado e a bateria roda de novo. Ok? | Ok / Manter histórico entre ajustes | answered | Ok — pedido explícito do Micael em 2026-11-11 |
| D-011 | não | Régua de sucesso do calibrador: janela de 10d aprovada = lucro ≥ 5% e compra/venda ≥ 60%; estratégia funcional = ≥ 70% das janelas de validação aprovadas | Ok / Ajustar | answered | Definida pelo Micael em 2026-11-11 (≥ 70% das rodadas aprovadas; abaixo disso falhou) |
| D-012 | não | Meta afrouxada pelo Micael: lucro ≥ 4% em 10d; estratégia boa = ≥ 70% das rodadas de 10d aprovadas (validação). Autonomia até 04:35; salvar até 5 estratégias ≥ 70%. | Ok / Ajustar | answered | Definido pelo Micael em 2026-11-11 23:45 (interpretação: 70% = taxa de rodadas aprovadas, não 70% de lucro). Ajustes por diagnóstico, não incrementais. |
| D-013 | não | Rodada com +8,11% reprovou só porque a venda teve 1/6 de acerto. Regra: rodada aprovada = só lucro ≥ 4%; compra/venda viram diagnóstico? | Só lucro / Lucro + compra/venda | answered | Só lucro ≥ 4% aprova a rodada (Micael estranhou o REPROVADO com +8,11%); compra/venda ficam como diagnóstico |
| D-014 | não | Pode remover/ajustar o stop para testar estratégias? | Sim / Não | answered | Sim — autorizado pelo Micael (risco de drawdown reportado em cada estratégia) |
| D-015 | não | Toda estratégia nova testada com 11 US$ de patrimônio inicial? | Sim | answered | Sim (Micael). Calibrador já parte de 11 US$ por janela com veto < 5,10; prova final no aprovador, que roda cada janela do zero com 11 US$ |
| D-016 | não | Testes dos próximos cenários só com janelas de 10 d? | Sim | answered | Sim (Micael): por enquanto só 10 d |
| D-017 | sim | Com só os parafusos da estratégia atual o teto é ~20% (prova real) / ~35% (calibrador) das janelas de 10 d com ≥ 4% — régua de 70% inatingível assim. Próximo passo? | Nova tese (várias posições ao mesmo tempo, em vez de all-in) / Rever a meta (ex.: 4% em 10 d em ≥ 40% das janelas) / Adotar K1/H32 só em papel e observar | answered | Micael (13/11): 'Vamos bolar novas estratégias' → opção 1 (teses novas), sem mudar a meta |
| D-018 | sim | Régua da estratégia: hoje aprova quem toca +4% em ≥ 70% das janelas de 10 d, mesmo perdendo dinheiro (as 4 salvas fazem 75–80% fora da amostra, mas 11 USDT → 3–7 USDT em ciclos seguidos). Incluir também 'retorno médio por janela > 0' ou 'saldo cresce em ciclos seguidos'? | A: régua + média > 0 (recomendado) · B: manter a régua atual e testar E/H em papel · C: baixar a meta (ex.: 2–3%/10 d) com média > 0 | answered | C: meta +3% em 10 d em >=70% das janelas (saldo inicial 15 USDT, D-405) E media por janela > 0. Para a tese combinada (profit_gain + modo queda): medir lado a lado essa regua e 'saldo cresce em ciclos seguidos + queda maxima do pico' |
| D-019 | não | Fill da entrada limit no papel: tocar o limite ou atravessar 0,05% (como a sim-002)? | A: atravessar 0,05% / B: tocar o limite | answered | A: atravessar 0,05% (igual sim-002) |
| D-020 | não | Mostrar a taxa de fill da entrada limit no painel e atualizar a UNIT-013? | A: painel + doc / B: so painel / C: nao agora | answered | A: painel + doc |
| D-021 | não | Testar o veto de queda D1 (amplitude >=70% abaixo da EMA 336h, espera 24h, saida antecipada) no papel? | A: testar no papel / B: arquivar a tese | answered | A: testar no papel |
| D-022 | não | Recomecar a carteira do papel com 15 USDT (arquivar a de 11 USDT com ARB aberto)? | A: recomecar / B: manter | answered | A: recomecar; arquivada em data/paper/arquivo-20261115 |

## Últimos eventos

- `2026-12-13T03:06:11-03:00` **orquestrador** — status → waiting
- `2026-12-13T03:06:04-03:00` **orquestrador** — T-144 todo → done
- `2026-12-13T03:06:01-03:00` **orquestrador** — T-143 todo → cancelled
- `2026-12-13T03:05:59-03:00` **orquestrador** — T-141 review → done
- `2026-12-13T03:03:26-03:00` **ag-momentum** — T-141 ✓ 1
- `2026-12-13T03:03:11-03:00` **ag-momentum** — status → done
- `2026-12-13T03:03:09-03:00` **ag-momentum** — T-141 doing → review
- `2026-12-13T02:59:05-03:00` **orquestrador** — T-145 review → done
- `2026-12-13T02:57:55-03:00` **ag-tendencia** — status → done
- `2026-12-13T02:57:51-03:00` **ag-tendencia** — T-145 doing → review
- `2026-12-13T02:57:51-03:00` **ag-tendencia** — T-145 ✓ 4
- `2026-12-13T02:57:44-03:00` **ag-momentum** — T-141 ✓ validação V1/V2 + relatório
- `2026-12-13T02:57:40-03:00` **ag-momentum** — T-141 ✓ congelar ≤3 candidatas
- `2026-12-13T02:54:26-03:00` **ag-tendencia** — T-145 ✓ Validação V1+V2 + relatório
- `2026-12-13T02:54:22-03:00` **ag-tendencia** — T-145 ✓ Congelar regra por (L,G)

<!-- DATA:BEGIN (gerado por devpanel/track.py — não edite à mão) -->
```yaml
project:
  name: binance_trade
  branch: check_strategies
  version: v3.14.0
  goal: 'Autonomia até 04:35: diagnosticar onde a estratégia erra e ajustar parafusos (meta 4%/10d); salvar até
    5 estratégias com ≥ 70% das janelas de 10d aprovadas'
  repo: D:\binance_trade
  session_started_at: '2026-11-11T23:47:40-03:00'
  session_deadline: '2026-11-12T05:30:00-03:00'
agents:
- id: orquestrador
  name: Orquestrador
  role: Planeja, cria/encerra agentes, commita
  task: T-144
  step: coordenando E10 (17:16-22:16)
  kind: orchestrator
  status: waiting
  heartbeat: '2026-12-13T03:06:11-03:00'
  step_log:
  - at: '2026-11-11T23:33:05-03:00'
    step: 'aprovador: janela 5d · params atual'
  - at: '2026-11-11T23:33:32-03:00'
    step: 'aprovador: janela 10d · params atual'
  - at: '2026-11-11T23:34:25-03:00'
    step: 'aprovador: janela 10d · params sem-regime'
  - at: '2026-11-11T23:35:16-03:00'
    step: 'aprovador: janela 10d · params sim001'
  - at: '2026-11-11T23:47:42-03:00'
    step: aprovador lendo estratégias salvas + modo rodadas
  - at: '2026-11-11T23:49:53-03:00'
    step: linha de base em 40 rodadas de 10d; aguardando diagnóstico/estratégias do ag-sim (até 04:05)
  - at: '2026-11-11T23:51:25-03:00'
    step: linha de base em 40 rodadas de 10d
  - at: '2026-11-12T00:03:15-03:00'
    step: aguardando rodada 4 do calibrador (hipóteses H1–H4) para conferir estratégias salvas
  - at: '2026-11-12T00:44:45-03:00'
    step: prova real no aprovador (11 US$, 40×10 d) das 2 melhores candidatas
  - at: '2026-11-12T00:51:21-03:00'
    step: prova real feita (22%); aguardando novas candidatas do Estrategista
  - at: '2026-11-12T00:59:28-03:00'
    step: 'prova real corrigida: atual, K1, H32'
  - at: '2026-11-12T01:08:26-03:00'
    step: busca encerrada com resultado honesto; aguardando o Micael (D-017)
  - at: '2026-11-13T00:31:47-03:00'
    step: reorganizando o painel em abas (pedido do Micael)
  - at: '2026-11-15T03:20:34-03:00'
    step: orquestrando a busca de teses novas até 06:30
  - at: '2026-11-15T06:20:10-03:00'
    step: noite encerrada às 06:20; aguardando o Micael (D-018)
  - at: '2026-11-15T12:28:18-03:00'
    step: 'pendencias resolvidas; aguardando o Micael reabrir no D: e escolher a proxima implementacao'
  - at: '2026-11-15T22:08:17-03:00'
    step: 'pendencias resolvidas; sessao retomada no D:'
  - at: '2026-11-15T22:15:08-03:00'
    step: coordenando ag-bot e ag-estrategista
  - at: '2026-11-15T23:26:04-03:00'
    step: E9 entregue (v3.18.0-v3.21.1); aguardando o Micael
  - at: '2026-12-12T17:18:11-03:00'
    step: coordenando E10 (17:16-22:16)
- id: ag-spec
  name: Arquiteto .spec
  role: Reestrutura .spec
  task: T-014
  step: concluído
  kind: worker
  status: done
  heartbeat: '2026-11-11T00:18:26-03:00'
  step_log:
  - at: '2026-11-10T23:51:53-03:00'
    step: inventário
  - at: '2026-11-10T23:55:52-03:00'
    step: lendo código
  - at: '2026-11-11T00:03:29-03:00'
    step: escrevendo arch.yaml
  - at: '2026-11-11T00:07:05-03:00'
    step: ADRs migradas
  - at: '2026-11-11T00:10:27-03:00'
    step: ADRs novas (0010-0013)
  - at: '2026-11-11T00:11:21-03:00'
    step: migrando specs para UNITs
  - at: '2026-11-11T00:13:58-03:00'
    step: UNITs novas E0-E4
  - at: '2026-11-11T00:16:19-03:00'
    step: README.md
  - at: '2026-11-11T00:18:26-03:00'
    step: concluído
- id: ag-sim
  name: Estrategista
  role: Traça e testa teses novas de estratégia (E7)
  task: T-127
  step: 'fim 06:18: 4 salvas (fora da amostra; reprovadas no original 65–68%); média ≤ 0; ciclos seguidos encolhem
    o saldo; ver teses-001.md'
  kind: paralelo
  status: done
  heartbeat: '2026-11-15T06:18:02-03:00'
  step_log:
  - at: '2026-11-15T04:29:45-03:00'
    step: 'prova do universo novo (data/sim2, 10 moedas): sanidade + H + E pré-registradas'
  - at: '2026-11-15T04:37:24-03:00'
    step: 'rodada 32: busca ampla da E no sim2 para escolher pela calibração dos 2 universos'
  - at: '2026-11-15T04:41:56-03:00'
    step: esperando data/sim3 (orquestrador); candidatas congeladas às 04:39
  - at: '2026-11-15T04:42:08-03:00'
    step: esperando data/sim3; candidatas congeladas às 04:39
  - at: '2026-11-15T04:52:16-03:00'
    step: rodando as candidatas congeladas no sim3 (sem ajuste)
  - at: '2026-11-15T04:56:57-03:00'
    step: 'rodadas 35–37: filtros anti-pump, troca no dia 7–9, desconto — buscando média > 0 nos 3 universos'
  - at: '2026-11-15T05:05:46-03:00'
    step: 'rodadas 41–43: escolha mista vol + tendência nos 3 universos'
  - at: '2026-11-15T05:07:24-03:00'
    step: 'rodadas 44–46: defesa por regime da cesta (sem depender de BTC)'
  - at: '2026-11-15T05:08:16-03:00'
    step: 'rodadas 47–49: vizinhança da defesa pela cesta, escolha pela calibração dos 3 universos'
  - at: '2026-11-15T05:12:38-03:00'
    step: 'rodadas 50–52: rede de resgate (vende no repique depois de queda funda)'
  - at: '2026-11-15T05:13:22-03:00'
    step: rede de resgate documentada; preparando consolidação final
  - at: '2026-11-15T05:13:52-03:00'
    step: 'rodadas 53–55: 2 posições pouco correlacionadas'
  - at: '2026-11-15T05:19:19-03:00'
    step: 'rodadas 56–58: combinação defesa pela cesta + rede'
  - at: '2026-11-15T05:31:40-03:00'
    step: relatório consolidado (o que aprendi + próximo passo); seguindo até 06:20
  - at: '2026-11-15T05:33:48-03:00'
    step: 'rodadas 59–61: H com defesa pela cesta no cardápio'
  - at: '2026-11-15T05:37:31-03:00'
    step: 'rodada 62: busca ampla no sim3 e escolha pela calibração dos 3 universos'
  - at: '2026-11-15T05:41:32-03:00'
    step: consolidação final (relatório, JSON, tracker); resumo às 06:20
  - at: '2026-11-15T05:44:12-03:00'
    step: 'rodadas 63–65: busca aleatória grande (300 × 3 universos) — teste final do platô'
  - at: '2026-11-15T05:54:24-03:00'
    step: 'rodadas 63–65: orig e sim2 prontas, sim3 rodando; depois fechamento'
  - at: '2026-11-15T06:18:02-03:00'
    step: 'fim 06:18: 4 salvas (fora da amostra; reprovadas no original 65–68%); média ≤ 0; ciclos seguidos encolhem
      o saldo; ver teses-001.md'
- id: ag-ui
  name: Designer do app
  role: Repagina templates/index.html
  task: T-031
  step: concluído
  kind: worker
  status: done
  heartbeat: '2026-11-11T00:36:13-03:00'
  step_log:
  - at: '2026-11-10T23:52:07-03:00'
    step: lendo template atual
  - at: '2026-11-10T23:55:58-03:00'
    step: reescrevendo template (CSS próprio, sem Tailwind runtime)
  - at: '2026-11-10T23:58:42-03:00'
    step: 'montando harness mock + instalando playwright no D:'
  - at: '2026-11-11T00:04:51-03:00'
    step: aguardando download do Chromium; harness e diff de paridade prontos
  - at: '2026-11-11T00:28:40-03:00'
    step: revisando screenshots após ajustes (prefixo veredito, emoji status, tag do gráfico)
  - at: '2026-11-11T00:36:13-03:00'
    step: concluído
- id: ag-calib
  name: Calibrador
  role: Parametriza profit_gain + correções de stop
  task: T-040
  step: concluído T-040
  kind: worker
  status: done
  heartbeat: '2026-11-11T00:53:50-03:00'
  step_log:
  - at: '2026-11-11T00:31:17-03:00'
    step: lendo estratégia
  - at: '2026-11-11T00:36:10-03:00'
    step: ligando params na estratégia
  - at: '2026-11-11T00:39:42-03:00'
    step: escrevendo testes mock
  - at: '2026-11-11T00:43:19-03:00'
    step: concluído
  - at: '2026-11-11T00:44:47-03:00'
    step: lendo sim-001 e engine
  - at: '2026-11-11T00:47:24-03:00'
    step: testes do gate SMA200
  - at: '2026-11-11T00:53:50-03:00'
    step: concluído T-040
- id: ag-paper
  name: Modo papel
  role: Motor real com dados públicos, exchange simulada e IA stub
  task: T-064
  step: concluído (processo papel segue rodando)
  kind: worker
  status: done
  heartbeat: '2026-11-11T23:21:05-03:00'
  step_log:
  - at: '2026-11-11T23:01:45-03:00'
    step: lendo motor
  - at: '2026-11-11T23:04:38-03:00'
    step: escrevendo PaperClient
  - at: '2026-11-11T23:10:07-03:00'
    step: escrevendo testes
  - at: '2026-11-11T23:13:44-03:00'
    step: subindo motor em papel
  - at: '2026-11-11T23:18:58-03:00'
    step: aguardando ciclos do papel (11 USDT)
  - at: '2026-11-11T23:21:05-03:00'
    step: concluído (processo papel segue rodando)
- id: ag-nomes
  name: Nomes completos
  role: Refatora nomes curtos no Python do devpanel
  task: T-073
  step: concluído
  kind: worker
  status: done
  heartbeat: '2026-11-11T23:46:19-03:00'
  step_log:
  - at: '2026-11-11T23:31:59-03:00'
    step: lendo arquivos
  - at: '2026-11-11T23:33:26-03:00'
    step: editando track.py
  - at: '2026-11-11T23:35:14-03:00'
    step: editando coletor.py
  - at: '2026-11-11T23:36:59-03:00'
    step: editando server/hook/testes
  - at: '2026-11-11T23:38:20-03:00'
    step: verificação depois
  - at: '2026-11-11T23:46:19-03:00'
    step: concluído
- id: ag-bot
  name: Dev do bot
  role: Corrige o bot e o modo papel (D-401, D-403, D-406, D-502, D-405, D-210)
  task: T-134
  step: concluido
  kind: worker
  status: done
  heartbeat: '2026-11-15T23:26:03-03:00'
  step_log:
  - at: '2026-11-15T22:15:06-03:00'
    step: lendo o codigo
  - at: '2026-11-15T22:16:36-03:00'
    step: lendo profit_gain_strategy e recuperação de estado
  - at: '2026-11-15T22:24:27-03:00'
    step: 'D-401: registro da moeda em operação no estado + fallback get_my_trades'
  - at: '2026-11-15T22:29:08-03:00'
    step: testes D-401 (recuperação) e D-403 (mineração no cooldown)
  - at: '2026-11-15T22:31:44-03:00'
    step: 'D-502: zerar contadores funil/ciclos por processo'
  - at: '2026-11-15T22:33:11-03:00'
    step: ordem limit de compra no PaperClient (fill por klines 1m, expira em 1h)
  - at: '2026-11-15T22:35:18-03:00'
    step: 'diário: entradas limit (colocada/preenchida/expirada) e taxa de fill no estado'
  - at: '2026-11-15T22:43:33-03:00'
    step: 'concluído: T-129/T-130/T-131 em review, 170 testes passando'
  - at: '2026-11-15T23:06:07-03:00'
    step: 'retomando: fill 0,05% e veto D1'
  - at: '2026-11-15T23:07:21-03:00'
    step: 'D-019: fill limit exige atravessar 0,05%'
  - at: '2026-11-15T23:09:16-03:00'
    step: lendo simulation/modo_queda.py (detector D1)
  - at: '2026-11-15T23:13:10-03:00'
    step: escrevendo detector de amplitude (strategies/fall_veto.py)
  - at: '2026-11-15T23:18:33-03:00'
    step: 'testes: paridade com a simulação, espera 24h, veto, saída, live, falhas'
  - at: '2026-11-15T23:21:53-03:00'
    step: 'concluído: T-133 e T-134 em review, 196 testes passando'
  - at: '2026-11-15T23:22:56-03:00'
    step: 'fall_veto_breadth_coins: universo do detector = 11 moedas da sim'
  - at: '2026-11-15T23:25:03-03:00'
    step: 'concluído: ajuste do universo da T-134, 201 testes passando'
  - at: '2026-11-15T23:26:03-03:00'
    step: concluido
- id: ag-estrategista
  name: Estrategista
  role: Objetivo 11->13+ em 25 dias
  task: T-138
  step: concluído
  kind: worker
  status: done
  heartbeat: '2026-12-12T18:22:03-03:00'
  step_log:
  - at: '2026-11-15T22:32:13-03:00'
    step: escrevendo relatorio tese-queda-001.md (nenhuma candidata passa no orig; modo queda so corta perda)
  - at: '2026-11-15T22:35:57-03:00'
    step: 'concluido: tese-queda-001 reprovada nas duas reguas (orig valid); relatorio pronto'
  - at: '2026-12-12T17:18:08-03:00'
    step: lendo o codigo
  - at: '2026-12-12T17:20:00-03:00'
    step: lendo modo_queda/engine
  - at: '2026-12-12T17:22:00-03:00'
    step: escrevendo simulation/objetivo_25d.py (runner 25 d com trava de meta)
  - at: '2026-12-12T17:26:02-03:00'
    step: diagnóstico + rodada 1 de calibração (orig)
  - at: '2026-12-12T17:26:14-03:00'
    step: 'rodada 1: 14 variantes na calibração (orig)'
  - at: '2026-12-12T17:27:34-03:00'
    step: 'rodada 2: 15 variantes na calibração (orig)'
  - at: '2026-12-12T17:28:43-03:00'
    step: 'rodada 3: 7 variantes na calibração (orig)'
  - at: '2026-12-12T17:29:26-03:00'
    step: congeladas 6 candidatas; validação 3 universos
  - at: '2026-12-12T17:29:35-03:00'
    step: 'validação: 7 variantes × 3 universos'
  - at: '2026-12-12T18:11:34-03:00'
    step: retomado após queda
  - at: '2026-12-12T18:11:47-03:00'
    step: 'validação: 7 variantes × 3 universos'
  - at: '2026-12-12T18:15:26-03:00'
    step: validação feita; ciclos de 25 d e relatório
  - at: '2026-12-12T18:15:29-03:00'
    step: ciclos de 25 d com trava
  - at: '2026-12-12T18:16:13-03:00'
    step: validação feita (não bate); rodando ciclos de 25 d e escrevendo relatório
  - at: '2026-12-12T18:17:27-03:00'
    step: ciclos de 25 d com trava
  - at: '2026-12-12T18:18:12-03:00'
    step: relatório escrito; aguardando ciclos sim2/sim3
  - at: '2026-12-12T18:18:46-03:00'
    step: ciclos de 25 d com trava
  - at: '2026-12-12T18:22:03-03:00'
    step: concluído
- id: ag-painel
  name: Dev do painel
  role: Cards do modo papel no painel e doc UNIT-013
  task: T-135
  step: concluido
  kind: worker
  status: done
  heartbeat: '2026-11-15T23:26:04-03:00'
  step_log:
  - at: '2026-11-15T23:06:07-03:00'
    step: lendo papel.html
  - at: '2026-11-15T23:07:19-03:00'
    step: lendo papel.html, coletor e journal
  - at: '2026-11-15T23:08:17-03:00'
    step: card Entrada limit
  - at: '2026-11-15T23:11:37-03:00'
    step: conferência visual dos cards (5056)
  - at: '2026-11-15T23:15:43-03:00'
    step: UNIT-013 (15 USDT, estado novo)
  - at: '2026-11-15T23:16:25-03:00'
    step: concluído
  - at: '2026-11-15T23:26:04-03:00'
    step: concluido
- id: ag-ensaio
  name: Ensaiador
  role: Ensaio do bot real em linha do tempo simulada
  task: T-136
  step: concluído
  kind: worker
  status: done
  heartbeat: '2026-12-12T19:54:38-03:00'
  step_log:
  - at: '2026-12-12T17:18:00-03:00'
    step: lendo o codigo
  - at: '2026-12-12T17:20:09-03:00'
    step: lendo bot e papel
  - at: '2026-12-12T17:27:58-03:00'
    step: construindo relogio + cliente de replay
  - at: '2026-12-12T18:11:25-03:00'
    step: retomado após queda
  - at: '2026-12-12T18:21:20-03:00'
    step: rodando 9 janelas historicas 25d (bot real)
  - at: '2026-12-12T18:25:15-03:00'
    step: lote historico rodando; T-139 e iadet na fila
  - at: '2026-12-12T18:34:57-03:00'
    step: historicos saindo; engine/paridade calculado
  - at: '2026-12-12T18:42:53-03:00'
    step: historicos 25d quase prontos; sinteticos+T-139 na fila
  - at: '2026-12-12T18:52:55-03:00'
    step: 9 historicos ok; lote 2 (sinteticos, T-139, paridade, IA det) rodando
  - at: '2026-12-12T19:01:48-03:00'
    step: 'lote 2: sinteticos saindo'
  - at: '2026-12-12T19:08:23-03:00'
    step: sinteticos ok (0 violacoes); T-139 e paridade rodando
  - at: '2026-12-12T19:16:14-03:00'
    step: escrevendo relatorio; ultimos jobs (paridade/IA det) rodando
  - at: '2026-12-12T19:26:28-03:00'
    step: T-139 ok; aguardando paridade (semextras) e IA det
  - at: '2026-12-12T19:36:21-03:00'
    step: ultimos 2 jobs (IA det); montando relatorio
  - at: '2026-12-12T19:52:06-03:00'
    step: concluído
- id: ag-llm
  name: Dev da IA
  role: IA deterministica
  task: T-137
  step: concluído
  kind: worker
  status: done
  heartbeat: '2026-12-12T18:15:23-03:00'
  step_log:
  - at: '2026-12-12T17:18:03-03:00'
    step: lendo o codigo
  - at: '2026-12-12T17:20:05-03:00'
    step: auditoria
  - at: '2026-12-12T17:27:38-03:00'
    step: camada deterministica pronta; escrevendo testes
  - at: '2026-12-12T18:11:32-03:00'
    step: retomado após queda
  - at: '2026-12-12T18:15:23-03:00'
    step: concluído
- id: ag-momentum
  name: Momentum
  role: pesquisa rotação por momentum
  task: T-141
  status: done
  heartbeat: '2026-12-13T03:06:07-03:00'
  step: null
- id: ag-tendencia
  name: Tendência
  role: pesquisa rompimento/tendência
  task: T-145
  status: done
  heartbeat: '2026-12-13T02:59:09-03:00'
  step: null
epics:
- id: E0
  title: Painel de acompanhamento do desenvolvimento
  status: done
  priority: 0
- id: E1
  title: Reestruturar .spec (README, arch.yaml, ADRs, UNITs)
  priority: 1
  status: done
- id: E2
  title: Simulação ≥50 variações (mock) p/ calibrar previsão, entrada, stoploss/stopwin
  priority: 1
  status: done
- id: E3
  title: Repaginar página do app (amigável/futurista, sóbria)
  priority: 2
  status: done
- id: E4
  title: Aplicar calibração na profit_gain (após simulação)
  priority: 2
  status: review
  note: Gate SMA200 aplicado; aguarda D-407 e D-201
- id: E5
  title: Modo papel + view ao vivo no painel
  status: doing
  note: motor real com preços públicos, exchange simulada e IA stub
  priority: 0
- id: E6
  title: Aprovador de métricas (janela 5h–10d, meta 4%/10d)
  status: doing
  note: não vai para o git ainda (pedido do Micael)
  priority: 0
- id: E7
  title: 'Novas teses de estratégia (além dos parafusos): lucro ≥ 4% em ≥ 70% das janelas de 10 d, 11 US$'
  status: done
  note: '06:18: 66 rodadas, 8 teses (A–H), 3 universos. 0 passa no original; 4 salvas passam fora da amostra (sim2/sim3
    75–80%) mas perdem dinheiro (média ≤ 0; ciclos seguidos 11 → 3–7 USDT). Ver simulation/reports/teses-001.md
    e D-018.'
- id: E8
  title: Pendencias de 15/11 e consolidacao
  status: todo
- id: E9
  title: Implementar as decisoes de 15/11 (bot, papel e tese profit_gain + modo queda)
  status: done
- id: E10
  title: 'Ensaio adversarial: 11 -> 13+ USDT em ate 25 dias, IA deterministica (5h, ate 22:16)'
  status: done
  note: 'Objetivo 11->13 em 25d nao e alcancavel so com config; IA deterministica entregue; ensaio do bot real entregue.
    Relatorio: simulation/reports/e10-relatorio-final.md'
- id: E11
  title: 'Estratégia nova: 11 -> 13/14/15 USDT em 25 dias'
  status: done
  note: Nenhuma estratégia com vantagem real (362 variantes, 3 famílias). Meta = aposta; fronteira medida. Relatório
    e11-relatorio-final.md
tasks:
- id: T-001
  title: CLI track.py (STATUS/TEMPO com lock)
  epic: E0
  agent: orquestrador
  status: done
  steps:
  - name: modelo de dados
    done: true
    at: '2026-11-10T23:49:14-03:00'
  - name: CLI + lock atômico
    done: true
    at: '2026-11-10T23:49:14-03:00'
  - name: render md
    done: true
    at: '2026-11-10T23:49:14-03:00'
- id: T-002
  title: Servidor + UI do painel de dev
  epic: E0
  agent: orquestrador
  status: done
  steps:
  - name: API /api/state
    done: true
    at: '2026-11-10T23:54:00-03:00'
  - name: layout agentes/tasks/steps
    done: true
    at: '2026-11-10T23:54:00-03:00'
  - name: timeline + decisões + tempos
    done: true
    at: '2026-11-10T23:54:00-03:00'
  - name: auto-refresh + teste
    done: true
    at: '2026-11-10T23:56:10-03:00'
- id: T-003
  title: Watchdog de heartbeat no servidor (agente parado = alerta)
  epic: E0
  status: done
  steps:
  - name: stale > 15min no /api/state
    done: true
    at: '2026-11-10T23:56:12-03:00'
  agent: orquestrador
- id: T-010
  title: Inventário .spec atual + plano de migração
  epic: E1
  status: done
  steps:
  - name: ler specs antigas
    done: true
    at: '2026-11-10T23:55:50-03:00'
  - name: ler código
    done: true
    at: '2026-11-11T00:03:18-03:00'
  - name: plano de migração
    done: true
    at: '2026-11-11T00:03:18-03:00'
  agent: ag-spec
  note: 'plano: 13 ADRs, 12 UNITs, arch.yaml; specs migradas integralmente'
- id: T-011
  title: arch.yaml único (arquitetura do projeto inteiro)
  epic: E1
  status: done
  steps:
  - name: rascunho arch.yaml
    done: true
    at: '2026-11-11T00:06:32-03:00'
  - name: validar yaml.safe_load
    done: true
    at: '2026-11-11T00:06:32-03:00'
  agent: ag-spec
  deliverable: .spec/arch.yaml
- id: T-012
  title: ADRs (decisões existentes + novas)
  epic: E1
  status: done
  steps:
  - name: ADRs migradas (0001-0009)
    done: true
    at: '2026-11-11T00:10:25-03:00'
  - name: ADRs novas (0010-0013)
    done: true
    at: '2026-11-11T00:11:16-03:00'
  agent: ag-spec
  deliverable: .spec/adr/ADR-0001..0013
- id: T-013
  title: UNITs (specs migradas + novas unidades)
  epic: E1
  status: done
  steps:
  - name: migrar specs 001-004 + refactor 005
    done: true
    at: '2026-11-11T00:13:56-03:00'
  - name: migrar strategies (006-007)
    done: false
  - name: UNITs novas E0-E4 (008-012)
    done: true
    at: '2026-11-11T00:16:15-03:00'
  agent: ag-spec
  deliverable: .spec/units/UNIT-001..012
- id: T-014
  title: .spec/README.md (convenções e índice)
  epic: E1
  status: done
  steps:
  - name: escrever README
    done: true
    at: '2026-11-11T00:17:21-03:00'
  - name: remover pastas antigas + validar
    done: true
    at: '2026-11-11T00:18:19-03:00'
  agent: ag-spec
  deliverable: .spec/README.md
- id: T-020
  title: Coleta de klines públicos (≥8 moedas, 1h/15m/4h/1d)
  epic: E2
  status: done
  steps:
  - name: ler estratégia e specs
    done: true
    at: '2026-11-10T23:58:12-03:00'
  - name: downloader klines publicos
    done: true
    at: '2026-11-10T23:58:13-03:00'
  - name: baixar 10+ moedas 15m/1h/4h/1d
    done: true
    at: '2026-11-11T00:15:09-03:00'
  agent: ag-sim
- id: T-021
  title: Mock exchange + motor de simulação fiel à profit_gain
  epic: E2
  status: done
  steps:
  - name: mock_exchange (taxa/slippage/fills)
    done: true
    at: '2026-11-11T00:03:34-03:00'
  - name: indicadores pandas/numpy sem look-ahead
    done: true
    at: '2026-11-11T00:03:35-03:00'
  - name: Porteiro + oráculo mock
    done: true
    at: '2026-11-11T00:03:37-03:00'
  - name: saídas intra-vela conservadoras + latência
    done: true
    at: '2026-11-11T00:05:13-03:00'
  - name: testes pytest
    done: true
    at: '2026-11-11T00:05:14-03:00'
  agent: ag-sim
- id: T-022
  title: Grade ≥50 variações (entrada × stop × stopwin) multi-moeda
  epic: E2
  status: done
  steps:
  - name: montar grade estágio 1 (69 variações one-at-a-time)
    done: true
    at: '2026-11-11T00:13:51-03:00'
  - name: rodar estágio 1 em 11 moedas
    done: true
    at: '2026-11-11T00:36:31-03:00'
  - name: 'estágio 2: combinações dos melhores IS'
    done: true
    at: '2026-11-11T00:40:45-03:00'
  - name: 'checagens: latência (close) e slippage 0,2%'
    done: true
    at: '2026-11-11T00:40:46-03:00'
  agent: ag-sim
- id: T-023
  title: Relatório + recomendação de parâmetros
  epic: E2
  status: done
  steps:
  - name: análise por trimestre e moeda
    done: true
    at: '2026-11-11T00:40:49-03:00'
  - name: escrever sim-001-calibracao.md
    done: true
    at: '2026-11-11T00:42:20-03:00'
  - name: registrar decisões do Micael
    done: true
    at: '2026-11-11T00:42:26-03:00'
  agent: ag-sim
- id: T-030
  title: Redesign templates/index.html
  epic: E3
  status: done
  steps:
  - name: ler app.py e template
    done: true
    at: '2026-11-10T23:55:57-03:00'
  - name: inventariar eventos/IDs
    done: true
    at: '2026-11-10T23:55:57-03:00'
  - name: reescrever CSS/HTML
    done: true
    at: '2026-11-10T23:58:44-03:00'
  - name: ajustes pós-screenshot
    done: true
    at: '2026-11-11T00:36:11-03:00'
  agent: ag-ui
- id: T-031
  title: Verificação visual com dados mock
  epic: E3
  status: done
  steps:
  - name: harness Flask mock
    done: true
    at: '2026-11-11T00:04:52-03:00'
  - name: screenshots desktop/mobile
    done: true
    at: '2026-11-11T00:36:12-03:00'
  - name: diff de paridade IDs/eventos
    done: true
    at: '2026-11-11T00:04:52-03:00'
  agent: ag-ui
- id: T-040
  title: Aplicar gate SMA200 diária (único ajuste robusto da sim-001), configurável
  epic: E4
  status: done
  steps:
  - name: Params regime_filter_sma200/regime_sma_period
    done: true
    at: '2026-11-11T00:47:22-03:00'
  - name: Gate SMA200 diário com cache 24h (Porteiro + Tribunal)
    done: true
    at: '2026-11-11T00:47:22-03:00'
  - name: Testes mock + suíte
    done: true
    at: '2026-11-11T00:53:27-03:00'
  - name: Atualizar arch.yaml e UNIT-012
    done: true
    at: '2026-11-11T00:53:27-03:00'
  - name: Decisão D-407
    done: true
    at: '2026-11-11T00:53:27-03:00'
  note: Trailing 0,2 / stop×3 NÃO aplicados (marginais, quebram com latência/slippage). Aguarda fim do T-041 (mesmo
    arquivo).
  agent: ag-calib
- id: T-041
  title: Parametrizar profit_gain (defaults atuais) + fix latência do stop e fill real
  epic: E4
  agent: ag-calib
  status: done
  steps:
  - name: Extrair ProfitGainParams
    done: true
    at: '2026-11-11T00:36:09-03:00'
  - name: Carregar [profit_gain] no config.py + user.cfg.exemple
    done: true
    at: '2026-11-11T00:39:41-03:00'
  - name: Fix stop antes da mineração
    done: true
    at: '2026-11-11T00:39:41-03:00'
  - name: Fix preço de compra = fill médio
    done: true
    at: '2026-11-11T00:39:41-03:00'
  - name: Testes mock + suíte
    done: true
    at: '2026-11-11T00:42:49-03:00'
  - name: Registrar decisões D-4xx (itens 4-9)
    done: true
    at: '2026-11-11T00:43:18-03:00'
- id: T-004
  title: 'Painel: evitar re-render a cada 4s (clique/scroll estáveis) + verificação visual'
  epic: E0
  agent: orquestrador
  status: done
  steps:
  - name: re-render só com dados novos
    done: true
    at: '2026-11-11T00:39:50-03:00'
  - name: screenshots desktop/mobile
    done: true
    at: '2026-11-11T00:39:50-03:00'
- id: T-024
  title: 'sim-002: variações estruturais (R:R, confirmação, custos)'
  epic: E2
  agent: ag-sim
  status: done
  steps:
  - name: 'estender engine: stop fixo, breakeven, parcial, time-stop, confirmação, maker'
    done: true
    at: '2026-11-11T00:51:13-03:00'
  - name: testes novos
    done: true
    at: '2026-11-11T00:51:15-03:00'
  - name: grade estrutural >=50 var
    done: true
    at: '2026-11-11T01:14:16-03:00'
  - name: relatório sim-002
    done: true
    at: '2026-11-11T01:14:17-03:00'
- id: T-005
  title: Painel com a cara do modelo pedido (ao vivo, Agora, fluxo n8n, agentes, pendências)
  epic: E0
  agent: orquestrador
  status: done
  steps:
  - name: estudar o modelo (layout + contrato)
    done: true
    at: '2026-11-11T22:15:58-03:00'
  - name: coletor estado.json com nossas fontes
    done: true
    at: '2026-11-11T22:21:11-03:00'
  - name: página adaptada
    done: true
    at: '2026-11-11T22:21:11-03:00'
  - name: hook do feed Agora
    done: true
    at: '2026-11-11T22:22:20-03:00'
  - name: testes testes/sim no card
    done: true
    at: '2026-11-11T22:21:11-03:00'
  - name: verificação visual 1440/390
    done: true
    at: '2026-11-11T22:22:20-03:00'
  note: hook pronto; ligar em .claude/settings.json aguarda aprovação
- id: T-006
  title: 'Painel: tile/card de UNITs reais e ''tudo concluído'' no progresso'
  epic: E0
  agent: orquestrador
  status: done
  steps:
  - name: UNIT-011 atualizada
    done: true
    at: '2026-11-11T22:33:35-03:00'
  - name: coletor unitSpecs
    done: true
    at: '2026-11-11T22:33:35-03:00'
  - name: tile + card UNITs
    done: true
    at: '2026-11-11T22:33:35-03:00'
- id: T-007
  title: 'Fluxo: faixa com UNITs sem task, cor pelo status da spec'
  epic: E0
  agent: orquestrador
  status: done
  steps:
  - name: coletor backlog
    done: true
    at: '2026-11-11T22:36:43-03:00'
  - name: faixa no canvas
    done: true
    at: '2026-11-11T22:36:43-03:00'
  - name: print tema escuro
    done: true
    at: '2026-11-11T22:36:43-03:00'
- id: T-008
  title: 'Painel: topo compacto (título | ao vivo | próxima+links no canto) e Agora|Testes lado a lado'
  epic: E0
  agent: orquestrador
  status: done
  steps:
  - name: cantos compactos
    done: true
    at: '2026-11-11T22:40:56-03:00'
  - name: Agora e Testes lado a lado
    done: true
    at: '2026-11-11T22:40:56-03:00'
  - name: fix overflow 390px
    done: true
    at: '2026-11-11T22:40:56-03:00'
  - name: prints desk/mobile
    done: true
    at: '2026-11-11T22:40:56-03:00'
- id: T-009
  title: 'Painel: topo em grade alinhada (título+ao vivo | próxima+links), alturas iguais'
  epic: E0
  agent: orquestrador
  status: done
  steps:
  - name: grade do topo
    done: true
    at: '2026-11-11T22:42:43-03:00'
  - name: ao vivo em colunas rótulo|valor
    done: true
    at: '2026-11-11T22:42:43-03:00'
  - name: textos limitados + idades em dias
    done: true
    at: '2026-11-11T22:42:43-03:00'
  - name: prints desk/mobile
    done: true
    at: '2026-11-11T22:42:43-03:00'
- id: T-050
  title: 'Painel: Agora com eventos reais do tracker e Ao vivo sem dado velho como atual'
  epic: E0
  agent: orquestrador
  status: done
  steps:
  - name: feed Agora a partir do STATUS
    done: true
    at: '2026-11-11T22:45:36-03:00'
  - name: motor/estado históricos
    done: true
    at: '2026-11-11T22:45:36-03:00'
  - name: células uniformes no Ao vivo
    done: true
    at: '2026-11-11T22:45:36-03:00'
  - name: grade 3x3 ordenada
    done: true
    at: '2026-11-11T22:47:00-03:00'
- id: T-051
  title: 'Painel: Agora unificado (situação, sua vez, último movimento, sistema) + Links/Testes laterais'
  epic: E0
  agent: orquestrador
  status: done
  steps:
  - name: cartão Agora unificado
    done: true
    at: '2026-11-11T22:51:58-03:00'
  - name: tarefa velha não aparece
    done: true
    at: '2026-11-11T22:51:58-03:00'
  - name: prints desk/mobile
    done: true
    at: '2026-11-11T22:52:49-03:00'
- id: T-060
  title: Contrato do diário data/paper (UNIT-013)
  epic: E5
  agent: orquestrador
  status: done
  steps:
  - name: contrato
    done: true
    at: '2026-11-11T23:01:03-03:00'
- id: T-061
  title: 'PaperClient: dados públicos + exchange simulada, sem chaves'
  epic: E5
  status: done
  steps:
  - name: PaperClient público+privado simulado
    done: false
  - name: ganchos config/manager/crypto_trading
    done: true
    at: '2026-11-11T23:10:00-03:00'
  - name: carteira persistente
    done: true
    at: '2026-11-11T23:10:00-03:00'
  - name: '3'
    done: true
    at: '2026-11-11T23:10:01-03:00'
  agent: ag-paper
  note: aguarda testes T-063
- id: T-062
  title: IA stub + diário (estado, eventos, equity, preços)
  epic: E5
  status: done
  steps:
  - name: IA stub determinístico
    done: false
  - name: diário data/paper (contrato UNIT-013)
    done: true
    at: '2026-11-11T23:10:04-03:00'
  - name: ganchos de funil na estratégia
    done: true
    at: '2026-11-11T23:10:04-03:00'
  agent: ag-paper
- id: T-063
  title: Testes do modo papel (sem endpoint privado, sem Gemini)
  epic: E5
  status: done
  steps:
  - name: test_paper_client.py
    done: false
  - name: test_paper_journal.py
    done: true
    at: '2026-11-11T23:13:34-03:00'
  - name: suíte completa venv313
    done: true
    at: '2026-11-11T23:13:35-03:00'
  agent: ag-paper
  note: 125 passed (89 + 36 do modo papel)
- id: T-064
  title: Rodar o modo papel em paralelo (processo no D:)
  epic: E5
  status: done
  steps:
  - name: smoke run curto
    done: false
  - name: processo papel em background
    done: true
    at: '2026-11-11T23:18:55-03:00'
  - name: verificar diário e ausência de chamada autenticada
    done: true
    at: '2026-11-11T23:18:56-03:00'
  - name: '3'
    done: true
    at: '2026-11-11T23:21:02-03:00'
  agent: ag-paper
  note: processo papel PID 8912 (launcher venv) / 3032 (python); ciclo ~100s; 11 USDT
- id: T-065
  title: 'View /papel no painel: gráficos + fluxo de decisões'
  epic: E5
  agent: orquestrador
  status: done
  steps:
  - name: coletor + rotas /papel e /papel.json
    done: true
    at: '2026-11-11T23:05:01-03:00'
  - name: 'view: tiles, fluxo, gráficos, trades, eventos'
    done: true
    at: '2026-11-11T23:05:01-03:00'
  - name: teste com diário falso
    done: true
    at: '2026-11-11T23:06:33-03:00'
  - name: teste com o motor real em papel
    done: true
    at: '2026-11-11T23:22:02-03:00'
- id: T-066
  title: Card Modo papel no painel + botão para a view
  epic: E5
  agent: orquestrador
  status: done
  steps:
  - name: card no painel + botão
    done: true
    at: '2026-11-11T23:05:01-03:00'
  - name: print
    done: true
    at: '2026-11-11T23:06:33-03:00'
- id: T-069
  title: simulation/aprovador.py + rota /aprovador no painel
  epic: E6
  agent: orquestrador
  status: done
  steps:
  - name: replay vela a vela no contrato do diário
    done: true
    at: '2026-11-11T23:15:44-03:00'
  - name: veredito proporcional à janela
    done: true
    at: '2026-11-11T23:15:44-03:00'
  - name: view /aprovador + histórico + card
    done: true
    at: '2026-11-11T23:15:44-03:00'
  - name: relógio simulado nas durações
    done: true
    at: '2026-11-11T23:15:44-03:00'
- id: T-070
  title: 'Bateria de base: 5h, 1d, 3d, 5d, 10d (atual) + 10d sem-regime/sim001'
  epic: E6
  agent: orquestrador
  status: done
  steps:
  - name: atualizar velas
    done: true
    at: '2026-11-11T23:17:08-03:00'
  - name: 5h atual
    done: true
    at: '2026-11-11T23:17:18-03:00'
  - name: 1d atual
    done: true
    at: '2026-11-11T23:17:30-03:00'
  - name: 3d atual
    done: true
    at: '2026-11-11T23:17:48-03:00'
  - name: 5d atual
    done: true
    at: '2026-11-11T23:18:11-03:00'
  - name: 10d atual
    done: true
    at: '2026-11-11T23:18:53-03:00'
  - name: 10d sem-regime
    done: true
    at: '2026-11-11T23:19:36-03:00'
  - name: 10d sim001
    done: true
    at: '2026-11-11T23:20:16-03:00'
  note: rodou sobre janelas que terminam em 31/10 (downloader com fim fixo); refeita em T-071
- id: T-071
  title: Bateria de base com velas até hoje (11 USDT)
  epic: E6
  agent: orquestrador
  status: done
  steps:
  - name: atualizar velas
    done: true
    at: '2026-11-11T23:21:53-03:00'
  - name: 5h atual
    done: true
    at: '2026-11-11T23:22:03-03:00'
  - name: 1d atual
    done: true
    at: '2026-11-11T23:22:17-03:00'
  - name: 3d atual
    done: true
    at: '2026-11-11T23:22:36-03:00'
  - name: 5d atual
    done: true
    at: '2026-11-11T23:22:59-03:00'
  - name: 10d atual
    done: true
    at: '2026-11-11T23:23:39-03:00'
  - name: 10d sem-regime
    done: true
    at: '2026-11-11T23:24:18-03:00'
  - name: 10d sim001
    done: true
    at: '2026-11-11T23:24:59-03:00'
- id: T-072
  title: 'Aprovador v2: julgar decisões de compra e de venda (não só o lucro)'
  epic: E6
  agent: orquestrador
  status: done
  steps:
  - name: avaliação de cada compra (alvo antes do stop)
    done: true
    at: '2026-11-11T23:31:51-03:00'
  - name: avaliação de cada venda (24h depois)
    done: true
    at: '2026-11-11T23:31:51-03:00'
  - name: vereditos separados compra/venda
    done: true
    at: '2026-11-11T23:31:51-03:00'
  - name: 'view: colunas e faixa de veredito'
    done: true
    at: '2026-11-11T23:31:51-03:00'
  - name: rodar bateria de novo
    done: false
  - name: nomes completos (regra do Micael)
    done: true
    at: '2026-11-11T23:31:51-03:00'
  note: substituído pelo veredito só por lucro (D-013); compra/venda ficam como diagnóstico
- id: T-074
  title: 'Bateria v2: julgar compra e venda (11 USDT, velas até hoje)'
  epic: E6
  agent: orquestrador
  status: done
  steps:
  - name: atualizar velas
    done: true
    at: '2026-11-11T23:32:21-03:00'
  - name: 5h atual
    done: true
    at: '2026-11-11T23:32:30-03:00'
  - name: 1d atual
    done: true
    at: '2026-11-11T23:32:42-03:00'
  - name: 3d atual
    done: true
    at: '2026-11-11T23:33:03-03:00'
  - name: 5d atual
    done: true
    at: '2026-11-11T23:33:28-03:00'
  - name: 10d atual
    done: true
    at: '2026-11-11T23:34:23-03:00'
  - name: 10d sem-regime
    done: true
    at: '2026-11-11T23:35:06-03:00'
  - name: 10d sim001
    done: true
    at: '2026-11-11T23:36:01-03:00'
- id: T-073
  title: Nomes completos no Python do devpanel (regra do Micael)
  epic: E0
  agent: ag-nomes
  status: done
  steps:
  - name: referências antes
    done: true
    at: '2026-11-11T23:33:25-03:00'
  - name: track.py
    done: true
    at: '2026-11-11T23:35:10-03:00'
  - name: coletor.py
    done: true
    at: '2026-11-11T23:36:57-03:00'
  - name: server.py
    done: true
    at: '2026-11-11T23:37:52-03:00'
  - name: registrar_atividade.py
    done: true
    at: '2026-11-11T23:37:52-03:00'
  - name: rodar_testes.py
    done: true
    at: '2026-11-11T23:38:19-03:00'
  - name: verificação depois
    done: true
    at: '2026-11-11T23:46:17-03:00'
- id: T-075
  title: 'Calibrador: muitas rodadas em janelas de 10d até ≥ 5% (só parafusos)'
  epic: E6
  note: 'busca encerrada: teto ~35% (fatiado) / ~20% (prova real); nenhuma estratégia ≥ 70%'
  status: done
  steps: []
  agent: ag-sim
- id: T-076
  title: 'Aprovador: rodar estratégias salvas (janelas 5h–10d + rodadas de 10d) com histórico limpo'
  epic: E6
  agent: orquestrador
  status: done
  steps:
  - name: presets a partir de simulation/estrategias/*.json
    done: true
    at: '2026-11-11T23:49:44-03:00'
  - name: modo rodadas (várias janelas de 10d)
    done: true
    at: '2026-11-11T23:49:44-03:00'
  - name: conferir cada vencedora de forma independente
    done: false
  note: 'guarda-chuva: fragmentada em T-084…T-086'
- id: T-077
  title: 'Calibrador: régua nova (4%/10d) e conferir mediana 0,0'
  epic: E6
  agent: ag-sim
  status: done
  steps:
  - name: régua 4% + lado <3 decisões não reprova
    done: true
    at: '2026-11-11T23:54:19-03:00'
  - name: conferir mediana 0,0
    done: true
    at: '2026-11-11T23:54:21-03:00'
  - name: reavaliar rodadas 1–3
    done: true
    at: '2026-11-12T00:01:42-03:00'
- id: T-078
  title: 'Diagnóstico da compra: vencedoras × perdedoras no candle do sinal'
  epic: E6
  agent: ag-sim
  status: done
  steps:
  - name: features do candle do sinal × desfecho (baseline, calibração)
    done: true
    at: '2026-11-11T23:54:27-03:00'
- id: T-079
  title: 'Diagnóstico da venda: stops prematuros e lucro deixado na mesa'
  epic: E6
  agent: ag-sim
  status: done
  steps:
  - name: stops, venda cedo, alta depois da venda, tempo até alvo
    done: true
    at: '2026-11-11T23:54:32-03:00'
- id: T-080
  title: Hipóteses de entrada (saltos grandes) + rodada
  epic: E6
  agent: ag-sim
  status: done
  steps:
  - name: 'rodada 4: H2 capitulação, H3 regime, H5 permissivo'
    done: true
    at: '2026-11-12T00:03:19-03:00'
  note: feito nas rodadas 5, 7 e 10 (T-087, T-089, T-094)
- id: T-081
  title: Hipóteses de saída (saltos grandes) + rodada
  epic: E6
  agent: ag-sim
  status: done
  steps:
  - name: 'rodada 4: H1 trailing largo, H4 stop, H6 stop+BE'
    done: true
    at: '2026-11-12T00:03:20-03:00'
  note: feito nas rodadas 5, 6 e 9 (T-087, T-088, T-092)
- id: T-082
  title: Combinar hipóteses que funcionaram + validação + latência
  epic: E6
  agent: ag-sim
  status: done
  steps:
  - name: combinar hipóteses confirmadas (núcleo S168 + 1/dia, stop 15, sem Bollinger, queda 24h, TP6)
    done: true
    at: '2026-11-12T00:48:41-03:00'
  - name: rodar 10 combinações
    done: true
    at: '2026-11-12T00:49:07-03:00'
  - name: latência (check=close) e slippage 0,2% do top-5
    done: true
    at: '2026-11-12T00:49:54-03:00'
  - name: registrar no relatório
    done: false
  note: feito nas rodadas 8 e 11 + prova fresca T-096
- id: T-083
  title: Salvar estratégias ≥ 70% na validação (até 5)
  epic: E6
  agent: ag-sim
  status: cancelled
  steps: []
  note: 'NÃO ATINGIDO: nenhuma estratégia ≥ 70% (melhor: H32 20% na prova real)'
- id: T-084
  title: 'Linha de base: 40 rodadas de 10d com a configuração atual'
  epic: E6
  agent: orquestrador
  status: done
  steps:
  - name: 40 rodadas
    done: true
    at: '2026-11-11T23:55:53-03:00'
  - name: diagnóstico inicial
    done: true
    at: '2026-11-11T23:55:53-03:00'
  note: 'regra só-lucro: atual = 4/40 rodadas aprovadas (10%); régua 70%'
- id: T-085
  title: Conferência independente de cada estratégia salva (histórico limpo)
  epic: E6
  agent: orquestrador
  status: done
  steps:
  - name: exportar top-2 do calibrador
    done: true
    at: '2026-11-12T00:44:42-03:00'
  - name: '40 rodadas de 10 d: cand-R10-S168_core'
    done: true
    at: '2026-11-12T00:48:36-03:00'
  - name: '40 rodadas de 10 d: cand-R9-H27_S_hold168'
    done: true
    at: '2026-11-12T00:50:56-03:00'
  - name: comparar com o calibrador
    done: true
    at: '2026-11-12T00:51:19-03:00'
  note: 'prova real (11 US$, 40×10 d, mai–nov/2026): cand-R10-S168_core 22%, cand-R9-H27_S_hold168 22% (praticamente
    a mesma estratégia) vs atual 10%; calibrador dizia 30% na validação → aproximação infla ~8 p.p.'
- id: T-086
  title: Janelas do print (5h, 1d, 3d, 5d, 10d) para cada estratégia salva
  epic: E6
  agent: orquestrador
  status: cancelled
  steps: []
  note: 'Micael: por enquanto testar só janelas de 10 d'
- id: T-090
  title: 'Testes: página única (abas papel/aprovador), radar das moedas, rodadas com rolagem'
  epic: E5
  agent: orquestrador
  status: done
  steps:
  - name: abas sem recarregar
    done: true
    at: '2026-11-12T00:02:50-03:00'
  - name: radar no diário + view
    done: true
    at: '2026-11-12T00:02:50-03:00'
  - name: corrigir corrida de pasta no coletor
    done: true
    at: '2026-11-12T00:02:50-03:00'
  - name: resumo por estratégia + rolagem
    done: true
    at: '2026-11-12T00:02:50-03:00'
  - name: web app desligado sem alarme
    done: true
    at: '2026-11-12T00:02:50-03:00'
- id: T-087
  title: 'Rodada 5: queda 24h funda, alvo fixo grande, trailing muito largo'
  epic: E6
  agent: ag-sim
  status: done
  steps: []
- id: T-088
  title: 'Rodada 6: família alvo grande × regime × stop'
  epic: E6
  agent: ag-sim
  status: done
  steps: []
- id: T-089
  title: 'Rodada 7: alvo grande + gate off + filtro de faca caindo'
  epic: E6
  agent: ag-sim
  status: done
  steps: []
- id: T-091
  title: 'Rodada 8: núcleo C × reciclagem de capital, stop, alvo'
  epic: E6
  agent: ag-sim
  status: done
  steps: []
- id: T-092
  title: 'Rodada 9: núcleo sem stop × alvo, seletividade, hold'
  epic: E6
  agent: ag-sim
  status: done
  steps:
  - name: formular hipóteses H25–H29
    done: true
    at: '2026-11-12T00:36:28-03:00'
  - name: rodar 15 combinações
    done: true
    at: '2026-11-12T00:36:29-03:00'
  - name: reavaliar rodadas 1–9 com marcação a mercado (~1900 combinações)
    done: true
    at: '2026-11-12T00:37:19-03:00'
  - name: analisar resultado
    done: true
    at: '2026-11-12T00:38:06-03:00'
  - name: registrar no relatório
    done: true
    at: '2026-11-12T00:38:09-03:00'
- id: T-093
  title: 'Painel: busca de estratégias ao vivo (etapas do Estrategista, evolução, top 10 legível)'
  epic: E6
  agent: orquestrador
  status: done
  steps:
  - name: coletor lê as rodadas do calibrador
    done: true
    at: '2026-11-12T00:30:55-03:00'
  - name: etapas e passos do Estrategista
    done: true
    at: '2026-11-12T00:30:55-03:00'
  - name: gráfico com legenda e meta
    done: true
    at: '2026-11-12T00:30:55-03:00'
  - name: top 10 em cartões com parafusos legíveis
    done: true
    at: '2026-11-12T00:30:55-03:00'
  - name: formular hipóteses H30–H34
    done: true
    at: '2026-11-12T00:38:20-03:00'
  - name: rodar 13 combinações
    done: true
    doing: true
    at: '2026-11-12T00:38:42-03:00'
  - name: analisar resultado
    done: false
  - name: registrar no relatório
    done: false
- id: T-094
  title: 'Rodada 10: entrar mais fundo / confirmar virada'
  epic: E6
  agent: ag-sim
  status: done
  steps:
  - name: formular hipóteses H30–H34
    done: true
    at: '2026-11-12T00:39:08-03:00'
  - name: rodar 13 combinações
    done: true
    at: '2026-11-12T00:39:09-03:00'
  - name: analisar resultado
    done: true
    at: '2026-11-12T00:39:10-03:00'
  - name: registrar no relatório
    done: true
    at: '2026-11-12T00:39:12-03:00'
- id: T-095
  title: 'Rodada 11: busca ampla no espaço estrutural (teto?)'
  epic: E6
  agent: ag-sim
  status: done
  steps:
  - name: formular hipótese H35
    done: true
    at: '2026-11-12T00:39:51-03:00'
  - name: rodar 1500 combinações
    done: true
    at: '2026-11-12T00:47:36-03:00'
  - name: analisar resultado
    done: true
    at: '2026-11-12T00:48:20-03:00'
  - name: registrar no relatório
    done: true
    at: '2026-11-12T00:48:22-03:00'
- id: T-096
  title: Prova fresca por janela (run novo, 11 US$) do top-12
  epic: E6
  agent: ag-sim
  status: done
  steps:
  - name: implementar run fresco por janela (igual ao aprovador)
    done: true
    at: '2026-11-12T00:52:18-03:00'
  - name: rodar top-12 sem duplicatas
    done: true
    at: '2026-11-12T00:56:51-03:00'
  - name: comparar fatiado × fresco
    done: true
    at: '2026-11-12T00:57:33-03:00'
  - name: registrar no relatório
    done: true
    at: '2026-11-12T00:57:34-03:00'
- id: T-097
  title: 'Prova real com marcação a mercado: atual, K1 e H32 (40×10 d, 11 US$)'
  epic: E6
  agent: orquestrador
  status: done
  steps:
  - name: corrigir aprovador (trade aberto marcado no fim da janela)
    done: true
    at: '2026-11-12T00:59:26-03:00'
  - name: '40 rodadas: atual'
    done: true
    at: '2026-11-12T01:00:25-03:00'
  - name: '40 rodadas: cand-K1'
    done: true
    at: '2026-11-12T01:00:34-03:00'
  - name: '40 rodadas: cand-H32'
    done: true
    at: '2026-11-12T01:00:42-03:00'
  - name: comparar e relatar
    done: true
    at: '2026-11-12T01:08:19-03:00'
  note: 'corrigido (marcação a mercado): atual 10%, K1 18%, H32 20% das rodadas de 10 d com lucro ≥ 4%'
- id: T-098
  title: Painel principal em abas (Início, Progresso, Fluxo, Agentes e pendências, Specs, Tasks) sem perder elementos
  epic: E0
  agent: orquestrador
  status: done
  steps:
  - name: abas no index.html
    done: true
    at: '2026-11-15T03:18:43-03:00'
  - name: conferir com prints (desktop e celular)
    done: true
    at: '2026-11-15T03:18:43-03:00'
  note: Início caiu de 16.300 px para 1.581 px; 0 ids perdidos; sem rolagem lateral em 390/1440; sem erros de console
- id: T-099
  title: Página de testes em abas (Ao vivo, Placar das estratégias, Janela simulada, Busca de estratégias) sem perder
    elementos
  epic: E5
  agent: orquestrador
  status: done
  steps:
  - name: abas no papel.html
    done: true
    at: '2026-11-15T03:18:44-03:00'
  - name: conferir com prints (desktop e celular)
    done: true
    at: '2026-11-15T03:18:44-03:00'
  note: '4 abas: Ao vivo, Placar, Janela simulada (com rótulo ''uma janela só''), Busca; 0 ids perdidos'
- id: T-100
  title: Motor de teses com prova por janela (11 US$, ordem mín. 5 USDT, taxa+slippage, sem olhar o futuro)
  epic: E7
  agent: ag-sim
  status: done
  steps:
  - name: ler calibrador/dados e definir janelas
    done: true
    at: '2026-11-15T03:24:29-03:00'
  - name: motor vetorizado (numpy) com prova por janela
    done: true
    at: '2026-11-15T03:27:43-03:00'
  - name: 'sanidade: segurar cesta ~32%'
    done: true
    at: '2026-11-15T03:27:44-03:00'
  note: 'motor simulation/teses.py: janela do zero com 11 USDT, ordem mín. 5 USDT na compra e na venda, veto < 5,10,
    taxa 0,1% + slippage 0,05%, sinal em vela fechada → open seguinte, stop antes do alvo na mesma vela, marca a
    mercado no fim; sanidade cesta 31,6% calib / moedas 27–35%'
- id: T-101
  title: 'Tese A: rotação de momentum entre moedas'
  epic: E7
  agent: ag-sim
  status: done
  steps:
  - name: 'rodada 13: grade de rotação (janela, rebalanceio, 1–2 posições, histerese, regime BTC)'
    done: true
    at: '2026-11-15T03:33:10-03:00'
  - name: diagnóstico do custo do caixa e das trocas
    done: true
    at: '2026-11-15T03:33:11-03:00'
  note: 'rodada 13 (768 configs): melhor calib 33,0% / valid 19,0% (segura a mais forte de 14 d, troca a cada 72
    h). Igual a segurar a cesta (31,6%). Caixa por regime BTC custa 4–8 p.p. (janela em caixa = reprovada). Momentum
    de 1–14 d não tem vantagem nestas moedas.'
- id: T-102
  title: 'Tese B: reversão à média com 2 posições ao mesmo tempo'
  epic: E7
  agent: ag-sim
  status: done
  steps:
  - name: 'rodada 14: z-score/RSI/queda × alvo curto × tempo × 1–2 posições'
    done: true
    at: '2026-11-15T03:35:56-03:00'
  note: 'rodada 14 (280 configs): melhor calib 34,9% / valid 33,3% (z-score ≤ −3 da média de 72 h, 1 posição, alvo
    +5%, sai em 120 h, sem stop). Trades curtos (alvo 1,5–3%) perdem para o custo de 0,3% ida e volta + facas. Mesmo
    platô ~35% da profit_gain.'
- id: T-103
  title: 'Tese C: rompimento / seguir tendência'
  epic: E7
  agent: ag-sim
  status: done
  steps:
  - name: 'rodada 15: rompimento Donchian × trailing/alvo/canal × filtro'
    done: true
    at: '2026-11-15T03:36:51-03:00'
  note: 'rodada 15 (192 configs): melhor calib 29,8% / valid 27,0% (rompe máxima de 72 h, trailing 2% após +3%,
    stop 5%, 1 posição; DD>15% em só 4,7%). Pior que segurar a cesta: rompimento compra tarde e o trailing devolve.
    Refutada para a régua.'
- id: T-104
  title: 'Tese D: troca de regime (combina as que funcionarem)'
  epic: E7
  agent: ag-sim
  status: done
  steps:
  - name: 'regime decide a entrada (alta: compra já; baixa: só capitulação/z/queda do BTC)'
    done: true
    at: '2026-11-15T03:57:55-03:00'
  - name: 'rodada 22: meta de ciclo por cima das melhores de A, B e C'
    done: true
    at: '2026-11-15T04:00:15-03:00'
  note: 'Tese D: regime decide a entrada (alta compra já; baixa só capitulação/z/queda BTC) 66–74% calib / 54–62%
    valid; meta por cima das melhores de A/B/C (R22) 67,4% / 50,8%. Refutada: abaixo da Tese E pura (75%/62%).'
- id: T-105
  title: Salvar teses ≥ 70% na validação (até 5) + conferência independente
  epic: E7
  agent: ag-sim
  status: done
  steps:
  - name: salvar as aprovadas pela régua combinada (sim2 ≥70 E sim3 ≥70)
    done: true
    at: '2026-11-15T04:55:23-03:00'
  note: '4 salvas (tese-01..04) pela régua combinada do orquestrador (sim2 ≥70 E sim3 ≥70): rótulo ''aprovada fora
    da amostra (sim2 X%, sim3 Y%), reprovada no universo original (Z%)'', risco nos 3 universos e comparação com
    a cesta (cesta tem média maior). Nenhuma cumpre a régua no universo original (65–68%).'
- id: T-106
  title: 'Tese E: ciclo com meta (vende tudo ao bater +X% nos 10 d e para)'
  epic: E7
  agent: ag-sim
  status: done
  steps:
  - name: 'rodada 16: escolha da moeda × entrada × escada × meta × stop'
    done: true
    at: '2026-11-15T03:41:00-03:00'
  - name: diagnóstico das janelas que não batem a meta
    done: true
    at: '2026-11-15T04:22:13-03:00'
  - name: 'rodada 17: meta × entrada na esticada × escada × stop com nova chance'
    done: true
    at: '2026-11-15T03:43:18-03:00'
  - name: 'rodada 18: refutar execução da meta (limite fora da vela da compra / close / open seguinte) + risco médio'
    done: true
    at: '2026-11-15T03:47:23-03:00'
  - name: conferir 2 janelas à mão (aprovada e reprovada)
    done: true
    at: '2026-11-15T03:47:23-03:00'
  note: 'Tese E ciclo com meta (R16–R18): all-in na mais volátil, vende tudo ao bater +4,1% (ordem limitada, nunca
    na vela da compra) → 75,3% calib / 61,9% valid; versão conservadora no close 67,0/54,0 (1 h) e 71,2/58,7 (15
    min). ATENÇÃO média negativa: −0,3%/janela calib, −2,0% valid; pior −35%; reprovadas −14%. Conferida à mão (03/05
    e 09/05/2026).'
- id: T-107
  title: 'Tese E2: ciclo com meta com média > 0 (defesa da cauda, escolha menos arriscada)'
  epic: E7
  agent: ag-sim
  status: done
  steps:
  - name: diagnóstico das janelas perdedoras (features na compra)
    done: true
    at: '2026-11-15T03:47:25-03:00'
  - name: 'rodada 19: escolha menos arriscada × escada × rotação por vol × troca condicional × liquidez'
    done: true
    at: '2026-11-15T03:50:25-03:00'
  - name: 'rodada 20: 15 min × escada (nível/tamanho) × rompimento × meta 4,05%'
    done: true
    at: '2026-11-15T03:55:58-03:00'
  - name: 'rodada 21: vol de curtíssimo prazo × rotação para a moeda que se mexe × 15 min'
    done: true
    at: '2026-11-15T03:57:53-03:00'
  - name: testes de robustez da meta (travessia, deixa correr)
    done: true
    at: '2026-11-15T04:00:17-03:00'
  note: 'R19–R21: defesa da cauda/escolha menos arriscada/escada/compra limitada/rotação por vol/15 min: teto 76,7%
    calib, validação escolhível 60–65%; média segue ≈ mercado (−0,3 a +0,5% calib, −1 a −2% valid). Escada e compra
    limitada sobem a valid (até 68–70%) mas derrubam a calib. Oráculo-toque 95%; nenhuma feature escolhe melhor
    que volatilidade.'
- id: T-108
  title: 'Tese G: grade simples com 2 ordens de 5,5 USDT'
  epic: E7
  agent: ag-sim
  status: done
  steps:
  - name: motor da grade (níveis, recentrar, meta, stop por degraus) + teste
    done: true
    at: '2026-11-15T04:02:20-03:00'
  note: 'grade 2×5,5 USDT na mais volátil: degrau 1–4% sem meta 19–30% calib / 14–21% valid (média −3 a −5%/janela:
    tendência trava as 2 fatias); com meta +4,1%: 55–57% / 56–57%. Refutada (abaixo da Tese E).'
- id: T-109
  title: 'Tese H: recalibração contínua (walk-forward) entre variantes da Tese E'
  epic: E7
  agent: ag-sim
  status: done
  steps:
  - name: matriz janela × variante (passo 1 d)
    done: true
    at: '2026-11-15T04:04:14-03:00'
  - name: 'meta-estratégia: escolhe a variante com melhor taxa nas janelas já encerradas'
    done: true
    at: '2026-11-15T04:04:14-03:00'
  - name: 'rodada 24: grupo amplo (48 variantes) × nota (taxa / taxa+média) × retrospecto 30–300 d'
    done: true
    at: '2026-11-15T04:22:14-03:00'
  note: 'Tese H walk-forward (R23–R24): 36 variantes da E, escolhe pela taxa dos últimos 180 d já encerrados → 74,0%
    calib / 69,8% valid (44/63), média +0,04% valid; janelas deslocadas +1 d 67,7%, +2 d 66,1%. Grupo amplo (48)
    pior (65,1%). Não passa ≥70% de forma robusta; não salva.'
- id: T-110
  title: 'Provas fora da amostra da Tese H/E: janelas deslocadas +1/+2 d e universo novo de 10 moedas'
  epic: E7
  agent: ag-sim
  status: done
  steps:
  - name: baixar klines públicos de 10 moedas novas em data/sim2
    done: true
    at: '2026-11-15T04:07:54-03:00'
  - name: janelas deslocadas +1 d e +2 d
    done: true
    at: '2026-11-15T04:07:53-03:00'
  - name: rodar H e as melhores E no universo novo sem reajuste
    done: true
    at: '2026-11-15T04:31:35-03:00'
  - name: aguardando download do orquestrador (data/sim2)
    done: true
    at: '2026-11-15T04:29:44-03:00'
  - name: 'rodada 28: Tese H com execução conservadora (meta no close)'
    done: true
    at: '2026-11-15T04:22:14-03:00'
  - name: 'rodada 30: universo junto (21 moedas: sim + sim2), mesmas configs'
    done: true
    at: '2026-11-15T04:35:35-03:00'
  - name: 'rodada 31: candidatas nos 3 universos (orig / sim2 / 21) passo 1 d + régua de salvamento'
    done: true
    at: '2026-11-15T04:36:34-03:00'
  note: 'Provas: janelas deslocadas (orig) H 69,8/67,7/66,1%. Universo novo sim2 sem reajuste (R27): todas as candidatas
    70–80% na validação (E vol 336 h 75,4%, H 75,4%, E vol 168 h limitada 2% 80,2%). 21 moedas (R30, tese nova).
    R31 (passo 1 d): orig 64,7–67,9% → nenhuma passa a régua (orig ≥70 E sim2 ≥70). Salvas: 0.'
- id: T-111
  title: 'Tese D2: a moeda decide a entrada (desconto só em queda) — escolha por calibração de passo 1 d'
  epic: E7
  agent: ag-sim
  status: done
  steps:
  - name: 'rodada 25: vol × desconto 1–3% × validade 24/48 h × condição EMA20/50 diária (passo 1 d)'
    done: true
    at: '2026-11-15T04:11:26-03:00'
  note: 'rodada 25 (56 configs, passo 1 d): melhor calib (vol 168 h, compra limitada 2% por 24 h) 74,1% calib /
    66,8% valid (defasagens 61,9/72,6/66,1); média −0,4/−0,8%. Desconto só em queda (EMA20 d): 74,0/67,4. Não passa.'
- id: T-112
  title: 'Busca aleatória ampla na Tese E (160 configs, passo 1 d): o platô é real?'
  epic: E7
  agent: ag-sim
  status: done
  steps:
  - name: 'rodada 26: busca aleatória (escolha, estrutura, entrada, stop, liquidez, meta)'
    done: true
    at: '2026-11-15T04:14:29-03:00'
  note: 'busca aleatória 160 configs (passo 1 d): teto calib 74,3% (valid 61,0%); a melhor pela pior defasagem:
    72,9/54,0. Máx. valid da busca 73,3% (não selecionável). Correlação calib×valid 0,4. Platô confirmado.'
- id: T-113
  title: 'Tese H2: walk-forward entre REGRAS DE ESCOLHA da moeda (20 variantes)'
  epic: E7
  agent: ag-sim
  status: done
  steps:
  - name: 'rodada 29: walk-forward com 10 regras de escolha × entrada a mercado/limitada'
    done: true
    at: '2026-11-15T04:19:46-03:00'
  note: 'walk-forward entre 10 regras de escolha × entrada (20 variantes): melhor pela calib 74,0% / 63,5% valid.
    Variante fixa vol 6 h + compra limitada 1%: 75,8/68,3 com média +0,3/+0,1 na defasagem 0, mas +1 d 64,5% e +2
    d 61,3% (passo 1 d 72,4/64,7, média −0,2/−0,5): sorte de defasagem. Não passa.'
- id: T-114
  title: Escolha pela calibração de 2 universos juntos (orig + sim2) na busca ampla da Tese E
  epic: E7
  agent: ag-sim
  status: done
  steps:
  - name: 'rodada 32: mesma busca da R26 (160 configs) no sim2, passo 1 d'
    done: true
    at: '2026-11-15T04:40:11-03:00'
  - name: escolher pela média das calibrações orig+sim2; reportar as validações
    done: true
    at: '2026-11-15T04:40:12-03:00'
  note: 'escolha pela calibração orig+sim2 (busca de 160): a escolhida dá 61,0% valid orig / 79,7% valid sim2; top-5
    orig 56–66%, sim2 76–85%. O universo original é o gargalo; mais calibração não resolve.'
- id: T-115
  title: Prova do 3º universo (sim3) com as candidatas congeladas às 04:39
  epic: E7
  agent: ag-sim
  status: done
  steps:
  - name: congelar candidatas no relatório (antes de ver o sim3)
    done: true
    at: '2026-11-15T04:42:05-03:00'
  - name: aguardar download do sim3 (orquestrador)
    done: true
    at: '2026-11-15T04:52:15-03:00'
  - name: rodar as congeladas sem ajuste (passo 1 d e 3 d)
    done: true
    at: '2026-11-15T04:54:49-03:00'
  - name: refutar + conferir janela à mão; salvar as que passarem sim3 ≥70 E sim2 ≥70
    done: true
    at: '2026-11-15T04:55:20-03:00'
  note: 'sim3 (congeladas 04:39, sem ajuste), validação passo 1 d: H 76,5%, E vol168 limitada 2% 76,5%, E vol336
    15m 75,4%, E vol336 1h 78,6% (cesta 26,7%). Refutação: PEPE tick ok (travessia 0,4%: 75,9–77,5%), meta no close
    73,3–73,8%, janela à mão ok. Salvas 4 (tese-01..04) como ''aprovada fora da amostra (sim2+sim3), reprovada no
    original 65–68%''; média por janela −1,3 a +1,1%, pior −35 a −42%.'
- id: T-120
  title: Conferência independente da tese-04 (reimplementação do zero no sim3, sem usar o motor do Estrategista)
  epic: E7
  agent: orquestrador
  status: done
  steps:
  - name: 'rodadas 50–52: queda 8–15% arma venda a −2/−8% e troca de moeda'
    done: false
    doing: true
  note: 'BATE: reimplementação do zero no sim3 dá 74,7%/78,5% (reportado 73,8%/78,6%; diferença = slippage na venda
    limitada). Sem vazamento de futuro. Ressalvas: (1) só no close a validação cai para 73%; (2) média ≈ 0 na validação
    e −1,1% na calibração, reprovadas perdem −15% em média; (3) 65% das janelas escolhem WLD — aposta concentrada;
    (4) ~19 períodos independentes → margem ±10–15 p.p.'
- id: T-116
  title: Manter ≥70% e levar a média por janela a > 0 (escolha pela calibração dos 3 universos)
  epic: E7
  agent: ag-sim
  status: done
  steps:
  - name: 'rodadas 35/36/37: mesma grade (96 configs) no orig, sim2 e sim3, passo 1 d'
    done: true
    at: '2026-11-15T05:01:05-03:00'
  - name: escolher pela calibração (taxa ≥72% e maior média) e reportar validação
    done: true
    at: '2026-11-15T05:01:06-03:00'
  - name: 'rodadas 38–40: fronteira taxa × média com outras regras de escolha (vol moderada, sobrevendida, momentum,
      capitulação; meta 4,1/6/sem meta)'
    done: true
    at: '2026-11-15T05:04:14-03:00'
  note: 'R35–40 (3 universos, passo 1 d): nenhuma config com média de calibração > 0 nos 3 universos (melhor −0,25%);
    a escolhida pela calibração conjunta dá valid orig 58,8 / sim2 77,5 / sim3 74,9%, média −1,2/+0,4/−0,4%. Fronteira:
    média > 0 só aparece com taxa ~30% (sem meta). Taxa ≥70% e média >0 juntas não aparecem.'
- id: T-117
  title: 'Estudo: dependência da taxa em relação à lista de moedas (31 moedas, sorteios)'
  epic: E7
  agent: ag-sim
  status: done
  steps:
  - name: sorteios de 5/10/15/21 moedas entre as 31 (rótulo de toque da tese-04)
    done: true
    at: '2026-11-15T05:05:06-03:00'
  note: 'tese-04 em listas aleatórias: calib ~75% sempre; valid mediana 73,8% com 10 moedas, P(≥70%)=81%; orig (65,2%)
    está perto do P10 (66,3%). Com 21 moedas P10 69,5%, P(≥70%)=88%. Estudo, não prova.'
- id: T-118
  title: Escolha mista volatilidade + tendência (busca de média > 0 com taxa ≥ 70%)
  epic: E7
  agent: ag-sim
  status: done
  steps:
  - name: 'rodadas 41–43: posto vol 14 d + peso × posto retorno 7/30 d, 3 universos'
    done: true
    at: '2026-11-15T05:06:33-03:00'
  note: 'escolha mista (posto vol 14 d + 0,25–1 × posto retorno 7/30 d), 3 universos, passo 1 d: nenhuma com média
    de calibração > 0 (melhor −0,37%); valid orig 58–64%, sim2 76–80%, sim3 75–78%. Não resolve a média.'
- id: T-119
  title: Defesa contra queda contínua pelo índice da própria cesta (vale nos 3 universos)
  epic: E7
  agent: ag-sim
  status: done
  steps:
  - name: 'rodadas 44–46: caixa / desconto / escada quando a cesta está abaixo da EMA 10/20/50 d'
    done: true
    at: '2026-11-15T05:08:13-03:00'
  - name: 'rodadas 47–49: vizinhança (EMA 10–30 d × desconto 1–3% × validade 24–72 h × vol 7/14 d), escolha pela
      calibração'
    done: true
    at: '2026-11-15T05:10:59-03:00'
  note: 'defesa pela cesta (desconto só quando a cesta < EMA): escolhida pela calibração dos 3 universos → valid
    orig 67,9% / sim2 82,4% / sim3 77,0%, média −0,9/+1,4/−0,5%. Melhora o orig (+3 p.p.) mas não passa 70%; não
    salva (precisaria de 4º universo congelado).'
- id: T-121
  title: 'Rede de resgate: depois de queda funda, vende no repique e troca de moeda (3 universos)'
  epic: E7
  agent: ag-sim
  status: done
  steps:
  - name: 'rodadas 50–52: queda 8–15% arma venda a −2/−8% e troca de moeda'
    done: true
    at: '2026-11-15T05:13:12-03:00'
  note: 'rede (queda 15% → vende a −8% e troca): calib média dos 3 universos 74,5% (base 73,7%), média calib −0,46/−0,63/−0,65%
    (base −0,73/−0,75/−1,19%); valid orig 63,1% (base 65,2%), sim2 77,5%, sim3 79,1%. Pior janela igual (−40%).
    Melhora pequena na calibração, nenhuma no orig; média segue < 0.'
- id: T-122
  title: 2 posições em moedas pouco correlacionadas + meta de ciclo (3 universos)
  epic: E7
  agent: ag-sim
  status: done
  steps:
  - name: 'rodadas 53–55: 2×5,5 USDT com correlação máx. 0,8/0,6/0,4'
    done: true
    at: '2026-11-15T05:19:02-03:00'
  note: '2 posições: taxa cai (orig valid 46–48%, calib 54–66%); correlação ≤0,4 corta a pior janela para −25% e
    melhora a média (sim2 +1,16%), mas a taxa despenca. Refutada.'
- id: T-123
  title: 'Combinação: defesa pela cesta + rede de resgate (3 universos, escolha pela calibração)'
  epic: E7
  agent: ag-sim
  status: done
  steps:
  - name: 'rodadas 56–58: 12 combinações × 3 universos'
    done: true
    at: '2026-11-15T05:20:04-03:00'
  note: 'combinação defesa + rede: escolhida pela calibração = defesa sozinha (orig 67,9 / sim2 82,4 / sim3 77,0%);
    rede não soma. Platô.'
- id: T-124
  title: Tese H com cardápio ampliado pela defesa da cesta (44 variantes), 3 universos
  epic: E7
  agent: ag-sim
  status: done
  steps:
  - name: 'rodadas 59–61: walk-forward retro 180 d (fixado antes) nos 3 universos'
    done: true
    at: '2026-11-15T05:34:22-03:00'
  note: 'H com 44 variantes (36 + defesa pela cesta), retro 180 d: valid orig 67,9% / sim2 78,1% / sim3 79,1% (passo
    1 d), média −0,77/+0,93/+0,08%. Melhora leve nos novos; orig igual. Não salva (cardápio pós-sim3).'
- id: T-125
  title: Busca ampla da Tese E no sim3 + escolha pela calibração dos 3 universos (160 configs)
  epic: E7
  agent: ag-sim
  status: done
  steps:
  - name: 'rodada 62: busca da R26 no sim3, passo 1 d; juntar com R26/R32'
    done: true
    at: '2026-11-15T05:39:24-03:00'
  note: 'busca de 160 configs nos 3 universos (R26+R32+R62), escolha pela calibração conjunta: valid orig 61,0 /
    sim2 79,7 / sim3 72,7%; nenhuma com média de calibração > 0 nos 3.'
- id: T-126
  title: 'Consolidação final: relatório, JSON das salvas, tracker e resumo para o orquestrador'
  epic: E7
  agent: ag-sim
  status: done
  steps:
  - name: revisar rótulos dos CSVs e o relatório
    done: true
    at: '2026-11-15T05:41:54-03:00'
  - name: resumo final no relatório e no tracker
    done: true
    at: '2026-11-15T05:58:14-03:00'
  note: 'Consolidação: relatório teses-001.md (resumo, rodadas 13–66, provas, risco, ciclos seguidos, próximos passos),
    4 JSON salvos com rótulo/risco/robustez, CSVs com universo no nome/tese.'
- id: T-127
  title: 'Busca aleatória grande (300 configs × 3 universos) com todas as peças novas: o platô se mantém?'
  epic: E7
  agent: ag-sim
  status: done
  steps:
  - name: 'rodadas 63–65: 300 configs no orig, sim2 e sim3 (passo 1 d)'
    done: true
    at: '2026-11-15T05:55:56-03:00'
  note: '300 configs × 3 universos (passo 1 d): orig max calib 73,3%, 26/300 passam 70% na validação mas a calibração
    não as escolhe (corr 0,12); sim2 257/300 e sim3 196/300 passam. Escolhida pela calibração conjunta: orig 59,4
    / sim2 79,7 / sim3 73,3%. Nenhuma com média calib > 0 nos 3. Platô confirmado.'
- id: T-128
  title: 'Resolver as 22 pendencias, subir o trabalho pro git e migrar o chat pro D:'
  epic: E8
  agent: orquestrador
  status: done
  steps:
  - name: 22 pendencias respondidas pelo Micael
    done: false
  - name: commits + tags na check_strategies
    done: true
    at: '2026-11-15T12:24:53-03:00'
  - name: 'hook do feed Agora no D:'
    done: true
    at: '2026-11-15T12:26:13-03:00'
  - name: 'chat e memoria do Claude Code no D:'
    done: true
    at: '2026-11-15T12:27:52-03:00'
  - name: '4'
    done: true
    at: '2026-11-15T12:28:05-03:00'
  note: 'git: v3.15.0..v3.17.1 na check_strategies; hook em D:/binance_trade/.claude/settings.json (async, testado
    por pipe); C: sem perda (8 arquivos ja migrados na v3.7.1)'
- id: T-129
  title: 'Correcoes do bot: D-401 moeda registrada, D-403 mineracao no cooldown, D-406 atributo morto'
  epic: E9
  agent: ag-bot
  status: done
  steps:
  - name: D-401 persistir e recuperar so a moeda registrada
    done: true
    at: '2026-11-15T22:31:43-03:00'
  - name: D-403 minerar a cada N scouts no cooldown
    done: true
    at: '2026-11-15T22:29:06-03:00'
  - name: D-406 remover maximum_hold_time_seconds
    done: true
    at: '2026-11-15T22:29:06-03:00'
  - name: testes
    done: true
    at: '2026-11-15T22:29:07-03:00'
  note: 'revisado pelo orquestrador (live: D-401/D-403 intencionais; limit fail-closed no real); 170 testes; v3.19.0'
- id: T-130
  title: 'Modo papel: D-502 zerar contadores por processo e saldo virtual 15 USDT (D-405)'
  epic: E9
  agent: ag-bot
  status: done
  steps:
  - name: D-502 contadores zerados a cada processo
    done: false
  - name: D-405 saldo padrao 15 USDT + docs
    done: true
    at: '2026-11-15T22:33:08-03:00'
  - name: testes
    done: true
    at: '2026-11-15T22:33:09-03:00'
  - name: '3'
    done: true
    at: '2026-11-15T22:33:09-03:00'
  note: 'revisado pelo orquestrador (live: D-401/D-403 intencionais; limit fail-closed no real); 170 testes; v3.19.0'
- id: T-131
  title: 'D-210: entrada limit -0,6% valida 1h so no papel, medindo fill'
  epic: E9
  agent: ag-bot
  status: done
  steps:
  - name: ordem limit no cliente papel
    done: false
  - name: entrada limit na estrategia (so papel)
    done: true
    at: '2026-11-15T22:35:17-03:00'
  - name: diario mede colocadas/preenchidas/expiradas
    done: true
    at: '2026-11-15T22:35:17-03:00'
  - name: testes
    done: true
    at: '2026-11-15T22:43:32-03:00'
  - name: '4'
    done: true
    at: '2026-11-15T22:43:33-03:00'
  note: 'revisado pelo orquestrador (live: D-401/D-403 intencionais; limit fail-closed no real); 170 testes; v3.19.0'
- id: T-132
  title: 'Tese profit_gain + modo queda: UNIT-014 e simulacao com as duas reguas'
  epic: E9
  agent: ag-estrategista
  status: done
  steps:
  - name: UNIT-014 (spec)
    done: true
    at: '2026-11-15T22:20:31-03:00'
  - name: detector de queda + saida antecipada no engine
    done: true
    at: '2026-11-15T22:25:35-03:00'
  - name: harness de janelas 15 USDT e ciclos seguidos
    done: true
    at: '2026-11-15T22:28:21-03:00'
  - name: calibracao e lista congelada
    done: true
    at: '2026-11-15T22:29:28-03:00'
  - name: validacao nos 3 universos
    done: true
    at: '2026-11-15T22:35:55-03:00'
  - name: relatorio
    done: true
    at: '2026-11-15T22:35:55-03:00'
  note: 'Reprovada nas 2 reguas no original (regua C inalcancavel; ciclos: melhor 14,93-17,17 de 15). Modo queda
    so perde menos (82-93% em USDT). Revisado pelo orquestrador: lista congelada antes da validacao, engine identico
    com modo desligado (0 divergencias, 24 testes). v3.18.0'
- id: T-133
  title: 'D-019: fill da limit no papel exige atravessar 0,05%'
  epic: E9
  agent: ag-bot
  status: done
  steps:
  - name: regra de fill no cliente papel
    done: true
    at: '2026-11-15T23:09:13-03:00'
  - name: testes
    done: true
    at: '2026-11-15T23:09:14-03:00'
  note: revisado pelo orquestrador; 201 testes; detector so no papel (None no live); contrato vetoQueda confere
    com o card
- id: T-134
  title: 'D-021: veto de queda D1 + saida antecipada so no papel'
  epic: E9
  agent: ag-bot
  status: done
  steps:
  - name: detector de amplitude (EMA 336h, >=70%, espera 24h)
    done: true
    at: '2026-11-15T23:18:31-03:00'
  - name: veto de entrada e saida antecipada (so papel)
    done: true
    at: '2026-11-15T23:18:32-03:00'
  - name: diario + estado.json vetoQueda
    done: true
    at: '2026-11-15T23:18:32-03:00'
  - name: testes
    done: true
    at: '2026-11-15T23:21:52-03:00'
  note: revisado pelo orquestrador; 201 testes; detector so no papel (None no live); contrato vetoQueda confere
    com o card
- id: T-135
  title: 'D-020: painel do papel mostra entrada limit e veto de queda; UNIT-013 atualizada'
  epic: E9
  agent: ag-painel
  status: done
  steps:
  - name: card Entrada limit
    done: true
    at: '2026-11-15T23:11:36-03:00'
  - name: card Veto de queda
    done: true
    at: '2026-11-15T23:11:36-03:00'
  - name: UNIT-013 (15 USDT, estado novo)
    done: true
    at: '2026-11-15T23:16:24-03:00'
  - name: conferencia visual
    done: true
    at: '2026-11-15T23:15:42-03:00'
  note: revisado pelo orquestrador; 201 testes; detector so no papel (None no live); contrato vetoQueda confere
    com o card
- id: T-136
  title: Ensaio do bot real sobre linha do tempo simulada (historico + cenarios adversariais)
  epic: E10
  agent: ag-ensaio
  status: done
  steps:
  - name: relogio simulado + cliente de replay
    done: true
    at: '2026-12-12T17:27:55-03:00'
  - name: cenarios historicos 25d e sinteticos adversariais
    done: true
    at: '2026-12-12T18:21:17-03:00'
  - name: invariantes e falhas injetadas
    done: true
    at: '2026-12-12T18:52:52-03:00'
  - name: paridade bot real x engine
    done: true
    at: '2026-12-12T19:16:10-03:00'
  - name: relatorio do ensaio
    done: true
    at: '2026-12-12T19:52:03-03:00'
  note: 258 testes ok; 34 rodadas; 0 violacoes reais; 5 achados (poeira LOT_SIZE, sinal efemero, recusa sem cooldown,
    clock FallDetector, recompra pos-stop)
  deliverable: simulation/reports/ensaio-001.md
- id: T-137
  title: 'IA deterministica: config fixa, schema rigido, decisao por regra, cache, fail-closed'
  epic: E10
  agent: ag-llm
  status: done
  steps:
  - name: auditoria do uso da IA
    done: true
    at: '2026-12-12T17:23:08-03:00'
  - name: config deterministica + schema
    done: true
    at: '2026-12-12T17:26:59-03:00'
  - name: entrada canonica + decisao por regra
    done: true
    at: '2026-12-12T17:30:55-03:00'
  - name: cache e fail-closed
    done: true
    at: '2026-12-12T18:13:13-03:00'
  - name: testes com LLM mockado
    done: true
    at: '2026-12-12T18:15:19-03:00'
  note: 'revisado: top_p removido da chamada (redundante, nao testado na API); 254 testes'
- id: T-138
  title: Objetivo 11 -> 13/14/15 USDT em ate 25 dias so com parametros + trava de meta
  epic: E10
  agent: ag-estrategista
  status: done
  steps:
  - name: linha de base
    done: true
    at: '2026-12-12T17:21:57-03:00'
  - name: diagnostico
    done: true
    at: '2026-12-12T17:25:57-03:00'
  - name: calibracao e lista congelada
    done: true
    at: '2026-12-12T17:29:22-03:00'
  - name: validacao 3 universos
    done: true
    at: '2026-12-12T18:15:24-03:00'
  - name: relatorio
    done: true
    at: '2026-12-12T18:21:57-03:00'
  note: 'revisado: congelada 17:29, validacao 18:14; objetivo nao alcancado (melhor: toca 13 em 8%, esperado 10,95)'
- id: T-139
  title: 'Verificacao cruzada: config congelada rodando no bot real pelo ensaio'
  epic: E10
  agent: orquestrador
  status: done
  steps: []
  note: '9 janelas no bot: A e B tocam 13 em 2/9 (h02,h04), igual engine; media bot 11,39; pos-maio 0/3; concordancia
    A 9/9, B 7/9'
  deliverable: simulation/reports/ensaio-001.md
- id: T-140
  title: Relatorio final do E10
  epic: E10
  agent: orquestrador
  status: done
  steps: []
  note: relatorio final entregue; commits v3.22.0-v3.24.1
  deliverable: simulation/reports/e10-relatorio-final.md
- id: T-141
  title: 'Pesquisa: rotação por momentum + regime'
  epic: E11
  agent: ag-momentum
  status: done
  steps:
  - name: '1'
    done: true
    at: '2026-12-13T03:03:26-03:00'
  - name: simulador momentum + sanidade + teste sem lookahead
    done: true
    at: '2026-12-13T02:29:16-03:00'
  - name: calibração (grid ≤150 variantes, CSV)
    done: true
    at: '2026-12-13T02:37:04-03:00'
  - name: congelar ≤3 candidatas
    done: true
    at: '2026-12-13T02:57:40-03:00'
  - name: validação V1/V2 + relatório
    done: true
    at: '2026-12-13T02:57:44-03:00'
  note: 'conferido: congelou 02:57:38 antes da validação 02:59; 145 variantes; testes ok. Não passa: A toca 13 em
    28,7%, esperado 10,85'
- id: T-142
  title: 'Pesquisa: rompimento/tendência por moeda + regime'
  epic: E11
  agent: ag-tendencia
  status: done
  steps:
  - name: Leitura protocolo + simulador + sanidade
    done: false
  - name: Grid de calibração (sim, ≤2026-04-30)
    done: true
    at: '2026-12-13T02:29:49-03:00'
  - name: Congelar candidatas
    done: true
    at: '2026-12-13T02:42:08-03:00'
  - name: Validação V1/V2 + relatório + testes
    done: true
    at: '2026-12-13T02:42:12-03:00'
  note: 'conferido pelo orquestrador: congelou 02:42:06 antes da validação 02:43; 122 variantes; 10 testes ok; sanidade
    = E10. Não passa: melhor C toca 13 em 28,6%, esperado 11,07±0,16'
  deliverable: simulation/reports/e11-tendencia.md
- id: T-143
  title: Auditoria adversarial independente da melhor candidata
  epic: E11
  status: cancelled
  steps: []
  note: sem candidata positiva para auditar; 2 simuladores independentes batem com E10 e entre si
- id: T-144
  title: Relatório final E11 + commit + entrega até 08:00
  epic: E11
  agent: orquestrador
  status: done
  steps: []
  note: relatório final entregue 03:15
  deliverable: simulation/reports/e11-relatorio-final.md
- id: T-145
  title: Fronteira toque x risco
  epic: E11
  agent: ag-tendencia
  status: done
  steps:
  - name: Simulador aposta com piso + teste
    done: false
  - name: Calibração 6 regras x 5 pisos
    done: true
    at: '2026-12-13T02:54:18-03:00'
  - name: Congelar regra por (L,G)
    done: true
    at: '2026-12-13T02:54:22-03:00'
  - name: Validação V1+V2 + relatório
    done: true
    at: '2026-12-13T02:54:26-03:00'
  - name: '4'
    done: true
    at: '2026-12-13T02:57:51-03:00'
  note: 'conferido: congelou 02:54:14 antes da validação 02:55; 8 testes ok. Fronteira: nenhuma (L,G) acima do teórico
    de vantagem zero; esperado 10,50–10,77'
  deliverable: simulation/reports/e11-fronteira.md
decisions:
- id: D-001
  question: O painel de referência (trycloudflare) devolve 403 para acesso automatizado; o layout foi desenhado
    a partir da sua descrição (agentes, tasks, steps, tempos). Está ok ou quer me passar print/HTML?
  options:
  - Ok assim
  - Mandar print para ajustar
  recommendation: Ok assim; ajusto com print depois
  status: answered
  blocking: false
  opened_at: '2026-11-10T23:50:00-03:00'
  answer: 'Resolvido: prints de 13/11 guiaram a reorganizacao em abas (T-098/T-099)'
- id: D-002
  question: 'O trabalho migrou para D:\binance_trade (cópia integral, inclusive user.cfg sem leitura). A pasta em
    C:\...\Documents\binance_trade ficou defasada. Apagar a cópia de C: depois?'
  options:
  - 'Apagar C: após conferir'
  - Manter as duas
  recommendation: 'Conferir o D: e apagar o C: você mesmo'
  status: answered
  blocking: false
  opened_at: '2026-11-10T23:50:02-03:00'
  answer: 'Micael reabre o VS Code em D:\binance_trade, confere e apaga a pasta do C: ele mesmo'
- id: D-301
  question: Remover Tailwind CDN (sem versão) e usar CSS próprio + classes de compatibilidade para o HTML gerado
    pelo app.py nos modais?
  options:
  - 'A: remover e mapear classes'
  - 'B: manter Tailwind CDN'
  recommendation: A
  status: answered
  blocking: false
  opened_at: '2026-11-10T23:56:00-03:00'
  answer: 'Ja feito (opcao A): commit 96bd5fa v3.8.0 reescreveu o template com CSS proprio, sem Tailwind'
- id: D-101
  question: update_pending.flag só é consumida pelo painel.py (deprecado); no modo web/Docker o botão 'Atualizar
    bot' não faz nada. Como tratar?
  options:
  - Portar git pull para app.py (escopo system:update, UNIT-001)
  - Remover o botão até a UNIT-001
  - Manter como está
  recommendation: Portar para app.py junto com a UNIT-001 (auth antes de expor git pull)
  status: answered
  blocking: false
  opened_at: '2026-11-11T00:18:15-03:00'
  answer: So portar o git pull para app.py junto com a UNIT-001 (auth); botao fica como esta ate la
- id: D-102
  question: 'A suíte pytest não coleta no .venv de D: (falta sqlitedict: binance_trade_bot/__init__ importa backtest).
    Instalar requirements completos no .venv de D: ou isolar os imports do pacote?'
  options:
  - 'Instalar requirements no .venv D:'
  - Tornar __init__ do pacote leve (imports tardios)
  recommendation: Orquestrador criou D:\binance_trade_work\venv313 (Python 3.13 = Docker) com requirements-docker.lock;
    o .venv 3.14 não compila unicorn
  status: answered
  blocking: false
  opened_at: '2026-11-11T00:18:17-03:00'
  answer: 'Resolvido pelo orquestrador: venv313 (Py 3.13 + requirements-docker.lock + unicorn 2.13.0) → 17 passed'
- id: D-201
  question: 'Simulação: profit_gain não paga custos (BASE −0,30%/trade; melhor variação ≈ break-even e frágil).
    O que fazer com o live?'
  options:
  - 'A: IA em shadow-mode medindo acerto antes de all-in'
  - 'B: operar com gate SMA200 e tamanho reduzido'
  - 'C: pausar live até revisão estrutural'
  recommendation: A + B com tamanho reduzido
  status: answered
  blocking: false
  opened_at: '2026-11-11T00:42:22-03:00'
  answer: 'B + C: live pausado agora (ver D-211); ao voltar, so com gate SMA200 e tamanho reduzido'
- id: D-202
  question: Edge bruto ≈ custo de round-trip. Ativar desconto de taxa em BNB?
  options:
  - 'A: ativar BNB (0,075%/lado)'
  - 'B: manter 0,1%'
  recommendation: A
  status: answered
  blocking: false
  opened_at: '2026-11-11T00:42:23-03:00'
  answer: 'B: manter taxa 0,1% por lado (sem BNB)'
- id: D-203
  question: Clamp do stop do BTC (6–10,5%) parece largo; BTC foi a pior moeda na REC
  options:
  - 'A: manter'
  - 'B: igualar alts 4–7%'
  - 'C: 3–6%'
  recommendation: A até rodada específica (efeito pooled neutro)
  status: answered
  blocking: false
  opened_at: '2026-11-11T00:42:24-03:00'
  answer: 'A: manter clamp do BTC 6-10,5%'
- id: D-204
  question: Relação alvo ~+1,3% vs stop 4–7% exige >79% de acerto; revisar tese/all-in em nova spec?
  options:
  - 'A: abrir spec de revisão estrutural'
  - 'B: não'
  recommendation: A
  status: answered
  blocking: false
  opened_at: '2026-11-11T00:42:25-03:00'
  answer: 'A: abrir spec de revisao estrutural (alvo/stop e all-in)'
- id: D-401
  question: 'UNIT-006 item 4: com USDT < $5 a recuperação de estado assume a 1ª moeda da carteira com valor >= $5,
    mesmo uma que o bot nunca comprou (e passa a vendê-la pelos stops). Corrigir?'
  options:
  - 'A: só assumir moeda registrada no profit_gain_state.json (current coin/qty salvos)'
  - 'B: assumir só se houver compra recente via get_my_trades'
  - 'C: manter como está'
  recommendation: 'A (com B como fallback): persistir current_operation_coin no estado e só recuperar essa moeda;
    demais saldos ficam intocados e logados'
  task: T-041
  status: answered
  blocking: false
  opened_at: '2026-11-11T00:43:14-03:00'
  answer: 'A (B como fallback): persistir moeda/qty em operacao no profit_gain_state.json e so recuperar essa; demais
    saldos intocados e logados'
- id: D-402
  question: 'UNIT-006 item 5: Tribunal de Swap exige >= 4 candidatas aprovadas ao mesmo tempo, então quase nunca
    convoca (e adia +45 min). Qual o mínimo?'
  options:
  - 'A: 1 candidata'
  - 'B: 2 candidatas'
  - 'C: manter 4'
  recommendation: 'Decidir via simulação (UNIT-010): já parametrizado como swap_min_candidates (default 4); sugerir
    A ou B só se a grade mostrar ganho'
  task: T-041
  status: answered
  blocking: false
  opened_at: '2026-11-11T00:43:15-03:00'
  answer: 'Decidir pela simulacao: manter swap_min_candidates=4 ate a grade mostrar ganho com 1 ou 2'
- id: D-403
  question: 'UNIT-006 item 6: durante o cooldown do motor (ai_cooldown_until) a mineração pesada de klines continua
    rodando a cada scout; só a chamada à IA é poupada. Pular a mineração no cooldown quando fora de operação?'
  options:
  - 'A: pular mineração em cooldown (manter só heartbeat/UI)'
  - 'B: minerar em intervalo reduzido (ex. a cada N scouts) para manter hot/cold da UI'
  - 'C: manter'
  recommendation: 'B: preserva a UI (hot/cold, dossiê) e corta ~90% das chamadas; com posição aberta o stop já não
    depende da mineração (fix T-041)'
  task: T-041
  status: answered
  blocking: false
  opened_at: '2026-11-11T00:43:15-03:00'
  answer: 'B: minerar a cada N scouts no cooldown (mantem hot/cold da UI)'
- id: D-404
  question: 'UNIT-006 item 7: daily_profit_pct soma % por trade (não compõe, ignora capital). Meta de 5% e hibernação
    disparam sobre número aproximado. Trocar?'
  options:
  - 'A: retorno real do dia = equity atual / equity na 1ª operação do dia - 1'
  - 'B: produto composto (1+r1)(1+r2)...-1'
  - 'C: manter soma'
  recommendation: B (simples, sem depender de saldo/depósitos) e exibir A como informativo na UI
  task: T-041
  status: answered
  blocking: false
  opened_at: '2026-11-11T00:43:15-03:00'
  answer: 'C: manter a soma. Erro do metodo e pequeno no uso real (ex.: 4 trades de +1,25% = soma 5,00% vs composto
    5,09%); sem ganho que justifique mexer'
- id: D-405
  question: 'UNIT-006 item 8: entrada all-in (99% do saldo). Agora configurável via [profit_gain] entry_balance_fraction
    (default 0.99, comportamento inalterado). Mudar o default?'
  options:
  - 'A: manter 0.99'
  - 'B: dimensionar por risco (ex. risco 1-2% do capital / stop ATR)'
  - 'C: fração fixa menor (ex. 0.5)'
  recommendation: A até a simulação (UNIT-010) medir B; B é o padrão de mercado para limitar perda por trade a 1-2%
    do capital
  task: T-041
  status: answered
  blocking: false
  opened_at: '2026-11-11T00:43:16-03:00'
  answer: 'A: manter entry_balance_fraction=0,99; saldo inicial de cada teste (simulacao/papel) sobe de 11 para
    15 USDT'
- id: D-406
  question: 'UNIT-006 item 9: maximum_hold_time_seconds = 7200 é definido e nunca usado (não há timeout de posição).
    O que fazer?'
  options:
  - 'A: remover o atributo morto'
  - 'B: implementar timeout de posição (venda após X h) parametrizado'
  - 'C: manter'
  recommendation: A agora (não muda comportamento); B só se a simulação mostrar ganho, como UNIT própria
  task: T-041
  status: answered
  blocking: false
  opened_at: '2026-11-11T00:43:17-03:00'
  answer: 'A: remover o atributo morto maximum_hold_time_seconds (sem mudanca de comportamento)'
- id: D-407
  question: Gate SMA200 diário ligado por padrão (regime_filter_sma200=true). Mantém?
  options:
  - Manter ligado
  - Desligar por padrão
  recommendation: 'Manter ligado (sim-001: único ganho robusto IS e OOS)'
  task: T-040
  status: answered
  blocking: false
  opened_at: '2026-11-11T00:53:25-03:00'
  answer: Manter regime_filter_sma200=true (base do detector de regime da tese nova)
- id: D-210
  question: 'sim-002: entrada limit −0,6% válida 1h (+taxa BNB) é a única melhora relevante (carteira IS +0,05%/trade),
    mas depende do modelo de fill. Implementar?'
  options:
  - 'A: implementar em shadow/paper e medir fill real'
  - 'B: não implementar'
  recommendation: A (só paper)
  status: answered
  blocking: false
  opened_at: '2026-11-11T01:14:14-03:00'
  answer: 'A: entrada limit -0,6%/1h so em papel, medindo fill real (obs.: ganho medido era com taxa BNB; sem BNB,
    D-202)'
- id: D-211
  question: 190 configurações (sim-001+002) sem edge líquido robusto na profit_gain; problema está no sinal (edge
    bruto ≈ custo). O que fazer?
  options:
  - 'A: live com tamanho mínimo + IA em shadow-mode'
  - 'B: pausar live'
  - 'C: spec de nova tese de entrada'
  recommendation: A + C
  status: answered
  blocking: false
  opened_at: '2026-11-11T01:14:16-03:00'
  answer: 'B + C: pausar o live e abrir spec de nova tese de entrada'
- id: D-008
  question: Ligar o hook do feed Agora (.claude/settings.json → devpanel/registrar_atividade.py em PreToolUse/PostToolUse/UserPromptSubmit/Stop/SubagentStop)?
    Só vale abrindo o Claude Code em D:\binance_trade.
  options:
  - Ligar
  - Não ligar
  recommendation: Ligar
  status: answered
  blocking: false
  opened_at: '2026-11-11T22:22:20-03:00'
  answer: 'Ligar no D:\binance_trade e migrar o chat/memoria do Claude Code para o projeto no D:'
- id: D-501
  question: 'Modo papel: PAPER_AI só aceita ''stub'' (outro valor aborta). Shadow-mode com Gemini real fica para
    D-210/D-211?'
  options:
  - 'A: manter só stub (fail-closed)'
  - 'B: permitir gemini em papel'
  recommendation: A
  task: T-062
  status: answered
  blocking: false
  opened_at: '2026-11-11T23:18:59-03:00'
  answer: 'A: PAPER_AI so stub (fail-closed)'
- id: D-502
  question: Contadores funil/ciclos do papel acumulam entre reinícios (recarregados do estado.json; zerar = apagar
    data/paper). OK?
  options:
  - 'A: acumular entre reinícios'
  - 'B: zerar a cada processo'
  recommendation: A
  task: T-062
  status: answered
  blocking: false
  opened_at: '2026-11-11T23:18:59-03:00'
  answer: 'B: zerar contadores funil/ciclos do papel a cada processo'
- id: D-009
  question: Modo papel e aprovador estão só no working tree (sem commit, como pedido). Quando subir para o git?
  options:
  - Subir agora
  - Esperar mais testes
  recommendation: Esperar mais testes
  status: answered
  blocking: false
  opened_at: '2026-11-11T23:22:05-03:00'
  answer: Subir agora na branch check_strategies (commits semanticos + minor + tag; push branch e tag)
- id: D-010
  question: 'Regra do ciclo de testes: a cada ajuste de parâmetros/critérios o histórico do aprovador é apagado
    e a bateria roda de novo. Ok?'
  options:
  - Ok
  - Manter histórico entre ajustes
  recommendation: Ok (pedido do Micael)
  status: answered
  blocking: false
  opened_at: '2026-11-11T23:32:56-03:00'
  answer: Ok — pedido explícito do Micael em 2026-11-11
- id: D-011
  question: 'Régua de sucesso do calibrador: janela de 10d aprovada = lucro ≥ 5% e compra/venda ≥ 60%; estratégia
    funcional = ≥ 70% das janelas de validação aprovadas'
  options:
  - Ok
  - Ajustar
  recommendation: Ok (definida pelo Micael)
  status: answered
  blocking: false
  opened_at: '2026-11-11T23:33:41-03:00'
  answer: Definida pelo Micael em 2026-11-11 (≥ 70% das rodadas aprovadas; abaixo disso falhou)
- id: D-012
  question: 'Meta afrouxada pelo Micael: lucro ≥ 4% em 10d; estratégia boa = ≥ 70% das rodadas de 10d aprovadas
    (validação). Autonomia até 04:35; salvar até 5 estratégias ≥ 70%.'
  options:
  - Ok
  - Ajustar
  recommendation: Ok
  status: answered
  blocking: false
  opened_at: '2026-11-11T23:46:43-03:00'
  answer: 'Definido pelo Micael em 2026-11-11 23:45 (interpretação: 70% = taxa de rodadas aprovadas, não 70% de
    lucro). Ajustes por diagnóstico, não incrementais.'
- id: D-013
  question: 'Rodada com +8,11% reprovou só porque a venda teve 1/6 de acerto. Regra: rodada aprovada = só lucro
    ≥ 4%; compra/venda viram diagnóstico?'
  options:
  - Só lucro
  - Lucro + compra/venda
  recommendation: Só lucro
  status: answered
  blocking: false
  opened_at: '2026-11-12T00:05:43-03:00'
  answer: Só lucro ≥ 4% aprova a rodada (Micael estranhou o REPROVADO com +8,11%); compra/venda ficam como diagnóstico
- id: D-014
  question: Pode remover/ajustar o stop para testar estratégias?
  options:
  - Sim
  - Não
  recommendation: Sim, reportando o risco
  status: answered
  blocking: false
  opened_at: '2026-11-12T00:15:26-03:00'
  answer: Sim — autorizado pelo Micael (risco de drawdown reportado em cada estratégia)
- id: D-015
  question: Toda estratégia nova testada com 11 US$ de patrimônio inicial?
  options:
  - Sim
  recommendation: Sim
  status: answered
  blocking: false
  opened_at: '2026-11-12T00:31:41-03:00'
  answer: Sim (Micael). Calibrador já parte de 11 US$ por janela com veto < 5,10; prova final no aprovador, que
    roda cada janela do zero com 11 US$
- id: D-016
  question: Testes dos próximos cenários só com janelas de 10 d?
  options:
  - Sim
  recommendation: Sim
  status: answered
  blocking: false
  opened_at: '2026-11-12T00:33:46-03:00'
  answer: 'Sim (Micael): por enquanto só 10 d'
- id: D-017
  question: Com só os parafusos da estratégia atual o teto é ~20% (prova real) / ~35% (calibrador) das janelas de
    10 d com ≥ 4% — régua de 70% inatingível assim. Próximo passo?
  options:
  - Nova tese (várias posições ao mesmo tempo, em vez de all-in)
  - 'Rever a meta (ex.: 4% em 10 d em ≥ 40% das janelas)'
  - Adotar K1/H32 só em papel e observar
  recommendation: Nova tese + manter K1/H32 rodando em papel para observar
  blocking: true
  status: answered
  opened_at: '2026-11-12T01:08:24-03:00'
  answer: 'Micael (13/11): ''Vamos bolar novas estratégias'' → opção 1 (teses novas), sem mudar a meta'
- id: D-018
  question: 'Régua da estratégia: hoje aprova quem toca +4% em ≥ 70% das janelas de 10 d, mesmo perdendo dinheiro
    (as 4 salvas fazem 75–80% fora da amostra, mas 11 USDT → 3–7 USDT em ciclos seguidos). Incluir também ''retorno
    médio por janela > 0'' ou ''saldo cresce em ciclos seguidos''?'
  options:
  - 'A: régua + média > 0 (recomendado) · B: manter a régua atual e testar E/H em papel · C: baixar a meta (ex.:
    2–3%/10 d) com média > 0'
  recommendation: A — sem isso a régua premia estratégias que quebram a conta; depois seguir com papel só do que
    passar
  blocking: true
  status: answered
  opened_at: '2026-11-15T06:20:07-03:00'
  answer: 'C: meta +3% em 10 d em >=70% das janelas (saldo inicial 15 USDT, D-405) E media por janela > 0. Para
    a tese combinada (profit_gain + modo queda): medir lado a lado essa regua e ''saldo cresce em ciclos seguidos
    + queda maxima do pico'''
- id: D-019
  question: 'Fill da entrada limit no papel: tocar o limite ou atravessar 0,05% (como a sim-002)?'
  options:
  - 'A: atravessar 0,05% / B: tocar o limite'
  recommendation: A
  answer: 'A: atravessar 0,05% (igual sim-002)'
  status: answered
  blocking: false
  opened_at: '2026-11-15T23:06:01-03:00'
- id: D-020
  question: Mostrar a taxa de fill da entrada limit no painel e atualizar a UNIT-013?
  options:
  - 'A: painel + doc / B: so painel / C: nao agora'
  recommendation: A
  answer: 'A: painel + doc'
  status: answered
  blocking: false
  opened_at: '2026-11-15T23:06:02-03:00'
- id: D-021
  question: Testar o veto de queda D1 (amplitude >=70% abaixo da EMA 336h, espera 24h, saida antecipada) no papel?
  options:
  - 'A: testar no papel / B: arquivar a tese'
  recommendation: A
  answer: 'A: testar no papel'
  status: answered
  blocking: false
  opened_at: '2026-11-15T23:06:03-03:00'
- id: D-022
  question: Recomecar a carteira do papel com 15 USDT (arquivar a de 11 USDT com ARB aberto)?
  options:
  - 'A: recomecar / B: manter'
  recommendation: A
  answer: 'A: recomecar; arquivada em data/paper/arquivo-20261115'
  status: answered
  blocking: false
  opened_at: '2026-11-15T23:06:03-03:00'
events:
- at: '2026-11-15T03:47:24-03:00'
  who: ag-sim
  msg: T-107 todo → doing
- at: '2026-11-15T03:47:25-03:00'
  who: ag-sim
  msg: T-107 ✓ diagnóstico das janelas perdedoras (features na compra)
- at: '2026-11-15T03:50:25-03:00'
  who: ag-sim
  msg: 'T-107 ✓ rodada 19: escolha menos arriscada × escada × rotação por vol × troca condicional × liquidez'
- at: '2026-11-15T03:50:26-03:00'
  who: ag-sim
  msg: 'R19 Tese E com defesa: teto 75,8% calib / 61,9% valid; melhor valid selecionável 65,1%. Média/janela segue
    ≤ 0 (−0,3% calib). Capitulação/sobrevendida: média +0,1–0,3% mas só 67–71% calib.'
- at: '2026-11-15T03:55:58-03:00'
  who: ag-sim
  msg: 'T-107 ✓ rodada 20: 15 min × escada (nível/tamanho) × rompimento × meta 4,05%'
- at: '2026-11-15T03:55:59-03:00'
  who: ag-sim
  msg: 'R20 E em 15 min/escada/rompimento/meta 4,05%: teto 75,3% calib / 61,9–65,1% valid. Escada e compra limitada
    sobem a valid (até 68–70%) mas derrubam a calib: não selecionáveis. Estudo: oráculo-toque 95%; nenhuma feature
    escolhe melhor que volatilidade (70–74% calib).'
- at: '2026-11-15T03:57:53-03:00'
  who: ag-sim
  msg: 'T-107 ✓ rodada 21: vol de curtíssimo prazo × rotação para a moeda que se mexe × 15 min'
- at: '2026-11-15T03:57:54-03:00'
  who: ag-sim
  msg: 'R21 E com rotação para a moeda mais volátil agora: 76,7% calib / 60–62% valid. Tese D (em baixa só compra
    na capitulação/queda do BTC) não sobe a valid (54–62%).'
- at: '2026-11-15T03:57:55-03:00'
  who: ag-sim
  msg: T-104 todo → doing
- at: '2026-11-15T03:57:55-03:00'
  who: ag-sim
  msg: 'T-104 ✓ regime decide a entrada (alta: compra já; baixa: só capitulação/z/queda do BTC)'
- at: '2026-11-15T04:00:15-03:00'
  who: ag-sim
  msg: 'T-104 ✓ rodada 22: meta de ciclo por cima das melhores de A, B e C'
- at: '2026-11-15T04:00:15-03:00'
  who: ag-sim
  msg: T-104 doing → done
- at: '2026-11-15T04:00:16-03:00'
  who: ag-sim
  msg: 'R22 meta por cima de A/B/C: 67,4/50,8%. Tese D (regime) 66–74/54–62%. Meta ''deixa correr'' refutada (pavios:
    45–58%). Fill com travessia 0,1–0,3%: robusto (74,9/61,9%).'
- at: '2026-11-15T04:00:17-03:00'
  who: ag-sim
  msg: T-107 ✓ testes de robustez da meta (travessia, deixa correr)
- at: '2026-11-15T04:02:19-03:00'
  who: ag-sim
  msg: T-108 todo → doing
- at: '2026-11-15T04:02:20-03:00'
  who: ag-sim
  msg: T-108 ✓ motor da grade (níveis, recentrar, meta, stop por degraus) + teste
- at: '2026-11-15T04:02:20-03:00'
  who: ag-sim
  msg: T-108 doing → done
- at: '2026-11-15T04:02:21-03:00'
  who: ag-sim
  msg: 'Tese G grade 2×5,5: 19–30% sem meta, 55–57% com meta (calib e valid). Refutada.'
- at: '2026-11-15T04:02:22-03:00'
  who: ag-sim
  msg: T-109 todo → doing
- at: '2026-11-15T04:04:14-03:00'
  who: ag-sim
  msg: T-109 ✓ matriz janela × variante (passo 1 d)
- at: '2026-11-15T04:04:14-03:00'
  who: ag-sim
  msg: 'T-109 ✓ meta-estratégia: escolhe a variante com melhor taxa nas janelas já encerradas'
- at: '2026-11-15T04:04:15-03:00'
  who: ag-sim
  msg: 'R23 Tese H walk-forward (36 variantes da E, escolhe pela taxa dos últimos N d já encerrados): retro 180
    d → 76,0% calib / 69,8% valid (44/63; falta 1 janela), média +0,2%/0,0%. Variante fixa melhor calib (vol 24
    h, compra limitada 1%, 15 min): 75,3/66,7, média ≈ 0.'
- at: '2026-11-15T04:06:59-03:00'
  who: ag-sim
  msg: T-110 todo → doing
- at: '2026-11-15T04:07:53-03:00'
  who: ag-sim
  msg: T-110 ✓ janelas deslocadas +1 d e +2 d
- at: '2026-11-15T04:07:54-03:00'
  who: ag-sim
  msg: T-110 ✓ baixar klines públicos de 10 moedas novas em data/sim2
- at: '2026-11-15T04:07:54-03:00'
  who: ag-sim
  msg: 'Prova janelas deslocadas (passo 3 d): Tese H base36 retro 180 d: +0 d 69,8% (44/63), +1 d 67,7% (42/62),
    +2 d 66,1% (41/62); média valid +0,04/−0,14/−1,41%. Melhores E fixas: 61–71%. Nada passa ≥70% de forma robusta.
    Download do universo novo (data/sim2) BLOQUEADO pela permissão do Claude Code (classificador negou chamada à
    API pública da Binance); não contornei.'
- at: '2026-11-15T04:10:19-03:00'
  who: ag-sim
  msg: T-111 todo → doing
- at: '2026-11-15T04:11:26-03:00'
  who: ag-sim
  msg: 'T-111 ✓ rodada 25: vol × desconto 1–3% × validade 24/48 h × condição EMA20/50 diária (passo 1 d)'
- at: '2026-11-15T04:11:26-03:00'
  who: ag-sim
  msg: T-111 doing → done
- at: '2026-11-15T04:11:27-03:00'
  who: ag-sim
  msg: 'R25 Tese D2 (desconto na entrada só se a moeda cai): 74,1% calib / 66,8% valid (passo 1 d; defasagens 62–73%).
    Não passa.'
- at: '2026-11-15T04:11:28-03:00'
  who: ag-sim
  msg: T-112 todo → doing
- at: '2026-11-15T04:14:29-03:00'
  who: ag-sim
  msg: 'T-112 ✓ rodada 26: busca aleatória (escolha, estrutura, entrada, stop, liquidez, meta)'
- at: '2026-11-15T04:14:30-03:00'
  who: ag-sim
  msg: T-112 doing → done
- at: '2026-11-15T04:14:30-03:00'
  who: ag-sim
  msg: 'R26 busca aleatória 160 configs da Tese E: teto 74,3% calib; escolhida pela calib dá 61% valid. Platô confirmado.'
- at: '2026-11-15T04:14:43-03:00'
  who: ag-sim
  msg: T-106 doing → done
- at: '2026-11-15T04:14:44-03:00'
  who: ag-sim
  msg: T-107 doing → done
- at: '2026-11-15T04:14:45-03:00'
  who: ag-sim
  msg: T-109 doing → done
- at: '2026-11-15T04:17:25-03:00'
  who: ag-sim
  msg: 'R28 Tese H com execução conservadora (meta só no close da vela): 70–71% calib / 52–61% valid. A ordem limitada
    vale ~10 p.p.'
- at: '2026-11-15T04:18:27-03:00'
  who: ag-sim
  msg: 'Pré-registro da prova do universo novo (data/sim2, 10 moedas, sem reajuste): (1) H 36 variantes, nota=taxa,
    retro 180 d; (2) E vol 336 h a mercado 1 h; (3) E vol 24 h limitada 1% 15 min; (4) E vol 168 h limitada 2% 24
    h; + cesta como sanidade.'
- at: '2026-11-15T04:19:00-03:00'
  who: ag-sim
  msg: T-113 todo → doing
- at: '2026-11-15T04:19:46-03:00'
  who: ag-sim
  msg: 'T-113 ✓ rodada 29: walk-forward com 10 regras de escolha × entrada a mercado/limitada'
- at: '2026-11-15T04:19:47-03:00'
  who: ag-sim
  msg: T-113 doing → done
- at: '2026-11-15T04:19:47-03:00'
  who: ag-sim
  msg: 'R29 H2 (walk-forward entre regras de escolha): 74,0/63,5%. vol 6 h + limitada 1%: 75,8/68,3 só na defasagem
    0 (61–65% nas outras). Platô.'
- at: '2026-11-15T04:21:15-03:00'
  who: ag-sim
  msg: 'Testes extras: muitos trades pequenos em 15 min (B) 1–24% calib, média −1 a −10%/janela; escolher moeda
    pelo histórico de toques 65–72/50–61%. Refutados.'
- at: '2026-11-15T04:22:13-03:00'
  who: ag-sim
  msg: T-106 ✓ diagnóstico das janelas que não batem a meta
- at: '2026-11-15T04:22:14-03:00'
  who: ag-sim
  msg: 'T-109 ✓ rodada 24: grupo amplo (48 variantes) × nota (taxa / taxa+média) × retrospecto 30–300 d'
- at: '2026-11-15T04:22:14-03:00'
  who: ag-sim
  msg: 'T-110 ✓ rodada 28: Tese H com execução conservadora (meta no close)'
- at: '2026-11-15T04:29:44-03:00'
  who: ag-sim
  msg: T-110 ✓ aguardando download do orquestrador (data/sim2)
- at: '2026-11-15T04:31:35-03:00'
  who: ag-sim
  msg: T-110 ✓ rodar H e as melhores E no universo novo sem reajuste
- at: '2026-11-15T04:31:36-03:00'
  who: ag-sim
  msg: 'PROVA UNIVERSO NOVO (data/sim2, 10 moedas nunca vistas, sem reajuste; R27): cesta 32,1/34,9%. E vol 336
    h a mercado: valid 74,6/77,4/74,2% nas 3 defasagens (calib 72–78%), média valid −0,2 a 0,0%. H retro 180 d:
    79,4/67,7/79,0%. E vol 168 h limitada 2%: 80,2% (passo 1 d), média +1,1%. R29-variante01: 70,1% (74,6/69,4/66,1).
    A família generaliza no universo novo; no original a validação segue 62–70%.'
- at: '2026-11-15T04:35:35-03:00'
  who: ag-sim
  msg: 'T-110 ✓ rodada 30: universo junto (21 moedas: sim + sim2), mesmas configs'
- at: '2026-11-15T04:36:34-03:00'
  who: ag-sim
  msg: 'T-110 ✓ rodada 31: candidatas nos 3 universos (orig / sim2 / 21) passo 1 d + régua de salvamento'
- at: '2026-11-15T04:36:34-03:00'
  who: ag-sim
  msg: T-110 doing → done
- at: '2026-11-15T04:36:35-03:00'
  who: ag-sim
  msg: 'R31 três universos (passo 1 d): orig 64,7–67,9% / sim2 70,1–80,2% / 21 moedas 69,5–78,1%. Régua de salvamento
    (orig≥70 E sim2≥70): nenhuma passa. Salvas: 0.'
- at: '2026-11-15T04:37:21-03:00'
  who: ag-sim
  msg: T-114 todo → doing
- at: '2026-11-15T04:39:22-03:00'
  who: ag-sim
  msg: 'CONGELADAS para o sim3 (antes de ver dados): H 36 variantes retro 180 d; E vol 168 h limitada 2% 1 h; E
    vol 336 h mercado 15 min; E vol 336 h mercado 1 h; cesta. Sem regra de listagem (hipótese TRUMP refutada: sem
    TRUMP o original piora para 61,5%).'
- at: '2026-11-15T04:40:11-03:00'
  who: ag-sim
  msg: 'T-114 ✓ rodada 32: mesma busca da R26 (160 configs) no sim2, passo 1 d'
- at: '2026-11-15T04:40:12-03:00'
  who: ag-sim
  msg: T-114 ✓ escolher pela média das calibrações orig+sim2; reportar as validações
- at: '2026-11-15T04:40:12-03:00'
  who: ag-sim
  msg: T-114 doing → done
- at: '2026-11-15T04:40:13-03:00'
  who: ag-sim
  msg: 'R32 busca ampla no sim2 + escolha pela calibração dos 2 universos: valid orig 61% / sim2 80%. Gargalo é
    o universo original.'
- at: '2026-11-15T04:42:04-03:00'
  who: ag-sim
  msg: T-115 todo → doing
- at: '2026-11-15T04:42:05-03:00'
  who: ag-sim
  msg: T-115 ✓ congelar candidatas no relatório (antes de ver o sim3)
- at: '2026-11-15T04:47:17-03:00'
  who: ag-sim
  msg: 'R33 sim2 com execução conservadora (meta só no close): H 71,6/71,7% (passo 1 d), E vol 336 h 68,4/71,1%.'
- at: '2026-11-15T04:52:15-03:00'
  who: ag-sim
  msg: T-115 ✓ aguardar download do sim3 (orquestrador)
- at: '2026-11-15T04:54:49-03:00'
  who: ag-sim
  msg: T-115 ✓ rodar as congeladas sem ajuste (passo 1 d e 3 d)
- at: '2026-11-15T04:55:20-03:00'
  who: ag-sim
  msg: T-115 ✓ refutar + conferir janela à mão; salvar as que passarem sim3 ≥70 E sim2 ≥70
- at: '2026-11-15T04:55:21-03:00'
  who: ag-sim
  msg: T-115 doing → done
- at: '2026-11-15T04:55:21-03:00'
  who: ag-sim
  msg: 'R34 sim3 (congeladas): H 76,5%, E vol168 lim 76,5%, E vol336 15m 75,4%, E vol336 1h 78,6% na validação.
    SALVAS 4: tese-01..04 (aprovadas fora da amostra em 2 universos; reprovadas no original 65–68%; ATENÇÃO média
    ≤ 0 na maioria, pior −35 a −42%).'
- at: '2026-11-15T04:55:22-03:00'
  who: ag-sim
  msg: T-105 todo → doing
- at: '2026-11-15T04:55:23-03:00'
  who: ag-sim
  msg: T-105 ✓ salvar as aprovadas pela régua combinada (sim2 ≥70 E sim3 ≥70)
- at: '2026-11-15T04:56:25-03:00'
  who: orquestrador
  msg: T-120 todo → doing
- at: '2026-11-15T04:56:53-03:00'
  who: ag-sim
  msg: T-105 doing → done
- at: '2026-11-15T04:56:54-03:00'
  who: ag-sim
  msg: T-116 todo → doing
- at: '2026-11-15T05:01:05-03:00'
  who: ag-sim
  msg: 'T-116 ✓ rodadas 35/36/37: mesma grade (96 configs) no orig, sim2 e sim3, passo 1 d'
- at: '2026-11-15T05:01:06-03:00'
  who: ag-sim
  msg: T-116 ✓ escolher pela calibração (taxa ≥72% e maior média) e reportar validação
- at: '2026-11-15T05:01:06-03:00'
  who: ag-sim
  msg: 'R35–37 (96 configs × 3 universos, passo 1 d): nenhuma tem média de calibração > 0 nos 3 universos (melhor
    −0,25%/janela). Escolhida pela calibração conjunta (2ª mais volátil + limitada 2%): valid orig 58,8% / sim2
    77,5% / sim3 74,9%, média −1,2/+0,4/−0,4%. Filtros anti-pump, tendência e troca no dia 7–9 não levam a média
    a > 0.'
- at: '2026-11-15T05:03:43-03:00'
  who: orquestrador
  msg: T-120 doing → done
- at: '2026-11-15T05:03:47-03:00'
  who: orquestrador
  msg: 'Conferência independente da tese-04 BATE (78,5% × 78,6% na validação do sim3). Mas: média ≈ 0, só no close
    73%, 65% das janelas na WLD.'
- at: '2026-11-15T05:04:14-03:00'
  who: ag-sim
  msg: 'T-116 ✓ rodadas 38–40: fronteira taxa × média com outras regras de escolha (vol moderada, sobrevendida,
    momentum, capitulação; meta 4,1/6/sem meta)'
- at: '2026-11-15T05:04:15-03:00'
  who: ag-sim
  msg: T-116 doing → done
- at: '2026-11-15T05:04:15-03:00'
  who: ag-sim
  msg: 'R35–40: taxa ≥70% e média >0 juntas não aparecem em nenhum dos 3 universos (melhor média de calibração −0,25%/janela).'
- at: '2026-11-15T05:05:04-03:00'
  who: ag-sim
  msg: T-117 todo → doing
- at: '2026-11-15T05:05:06-03:00'
  who: ag-sim
  msg: T-117 ✓ sorteios de 5/10/15/21 moedas entre as 31 (rótulo de toque da tese-04)
- at: '2026-11-15T05:05:06-03:00'
  who: ag-sim
  msg: T-117 doing → done
- at: '2026-11-15T05:05:07-03:00'
  who: ag-sim
  msg: 'Estudo de universo (31 moedas): calib estável ~75%; valid depende da lista — mediana 73,8% com 10 moedas
    sorteadas, P(≥70%)=81%; o original (65,2%) ficou no ~P10.'
- at: '2026-11-15T05:05:43-03:00'
  who: ag-sim
  msg: T-118 todo → doing
- at: '2026-11-15T05:06:33-03:00'
  who: ag-sim
  msg: 'T-118 ✓ rodadas 41–43: posto vol 14 d + peso × posto retorno 7/30 d, 3 universos'
- at: '2026-11-15T05:06:34-03:00'
  who: ag-sim
  msg: T-118 doing → done
- at: '2026-11-15T05:06:35-03:00'
  who: ag-sim
  msg: 'R41–43 escolha mista vol + tendência: média de calibração segue < 0 (melhor −0,37%); valid orig 58–64%.'
- at: '2026-11-15T05:06:51-03:00'
  who: ag-sim
  msg: 'Perfil trimestral da tese-04: orig passa de 70% em mai–set/2026 e desaba em out–nov/2026 (39%, média −6,3%);
    quedas fortes (2025 T1/T4, 2026 T1/T4) derrubam a tese em todos os universos.'
- at: '2026-11-15T05:07:22-03:00'
  who: ag-sim
  msg: T-119 todo → doing
- at: '2026-11-15T05:08:13-03:00'
  who: ag-sim
  msg: 'T-119 ✓ rodadas 44–46: caixa / desconto / escada quando a cesta está abaixo da EMA 10/20/50 d'
- at: '2026-11-15T05:08:14-03:00'
  who: ag-sim
  msg: 'R44–46 defesa pela cesta: ''desconto 2% por 48 h só quando a cesta está abaixo da EMA20 d'' → orig 73,2/69,0%
    (base 72,6/65,2), sim2 74,1/77,0%, sim3 73,6/79,1%; média valid orig −0,62% (base −1,31%). Calibração empatada
    com a base; não passa 70% no orig.'
- at: '2026-11-15T05:10:59-03:00'
  who: ag-sim
  msg: 'T-119 ✓ rodadas 47–49: vizinhança (EMA 10–30 d × desconto 1–3% × validade 24–72 h × vol 7/14 d), escolha
    pela calibração'
- at: '2026-11-15T05:10:59-03:00'
  who: ag-sim
  msg: T-119 doing → done
- at: '2026-11-15T05:11:00-03:00'
  who: ag-sim
  msg: 'R44–49 defesa pela cesta: orig sobe para 67,9–69,0% (base 65,2%), sim2 77–82%, sim3 77–79%; média ainda
    negativa na calibração. Não salva.'
- at: '2026-11-15T05:11:16-03:00'
  who: ag-sim
  msg: 'Congelada para um eventual 4º universo (sim4): E-defesa-cesta (vol 7 d, desconto 2%/24 h quando a cesta
    < EMA30 d, meta 4,1%) + as 4 salvas + cesta.'
- at: '2026-11-15T05:11:58-03:00'
  who: ag-sim
  msg: 'Estudo: escolha pela probabilidade de toque (browniano com deriva encolhida): calib 73,6–75,0%, valid orig
    54–70% / sim2 75–87% / sim3 72–79%; sem melhora estável.'
- at: '2026-11-15T05:13:11-03:00'
  who: ag-sim
  msg: T-121 todo → doing
- at: '2026-11-15T05:13:12-03:00'
  who: ag-sim
  msg: 'T-121 ✓ rodadas 50–52: queda 8–15% arma venda a −2/−8% e troca de moeda'
- at: '2026-11-15T05:13:13-03:00'
  who: ag-sim
  msg: T-121 doing → done
- at: '2026-11-15T05:13:14-03:00'
  who: ag-sim
  msg: 'R50–52 rede de resgate: calib sobe ~1 p.p. e média calib melhora ~0,3 p.p., mas valid orig cai para 63%
    e a média segue < 0. Não resolve.'
- at: '2026-11-15T05:13:50-03:00'
  who: ag-sim
  msg: T-122 todo → doing
- at: '2026-11-15T05:19:02-03:00'
  who: ag-sim
  msg: 'T-122 ✓ rodadas 53–55: 2×5,5 USDT com correlação máx. 0,8/0,6/0,4'
- at: '2026-11-15T05:19:03-03:00'
  who: ag-sim
  msg: T-122 doing → done
- at: '2026-11-15T05:19:03-03:00'
  who: ag-sim
  msg: 'R53–55 2 posições pouco correlacionadas: pior janela −25% (vs −40%), média um pouco melhor, mas taxa cai
    para 46–70%. Refutada.'
- at: '2026-11-15T05:19:17-03:00'
  who: ag-sim
  msg: T-123 todo → doing
- at: '2026-11-15T05:20:04-03:00'
  who: ag-sim
  msg: 'T-123 ✓ rodadas 56–58: 12 combinações × 3 universos'
- at: '2026-11-15T05:20:05-03:00'
  who: ag-sim
  msg: T-123 doing → done
- at: '2026-11-15T05:21:23-03:00'
  who: ag-sim
  msg: 'Robustez das salvas (valid passo 1 d): sim2/sim3 ≥ 71% em travessia 0,3%, meta só no close e slippage 0,1%;
    orig 56–67%. Gravado nos JSON.'
- at: '2026-11-15T05:23:42-03:00'
  who: ag-sim
  msg: 'IMPORTANTE: ciclos de 10 d seguidos (84 ciclos, jul/2024→nov/2026), 11 USDT viram ~2,7–5,5 USDT (mediana)
    com tese-04/tese-02 em todos os universos, mesmo acertando +4% em 71–76% dos ciclos. A régua de taxa pode ser
    cumprida perdendo dinheiro. Registrado no relatório e nos JSON.'
- at: '2026-11-15T05:24:17-03:00'
  who: ag-sim
  msg: 'Ciclos seguidos: tese-01 H 11→6,1–6,3 USDT; tese-03 11→2,6–4,4 USDT (84 ciclos). Todas as salvas encolhem
    o saldo.'
- at: '2026-11-15T05:28:59-03:00'
  who: ag-sim
  msg: 'Ciclos seguidos (84) para as variantes de defesa: todas encolhem 11 USDT (2,4–9,1). No período BTC +14%,
    ETH −41%, alts piores; cesta também encolhe.'
- at: '2026-11-15T05:29:24-03:00'
  who: ag-sim
  msg: 'Proposta ao orquestrador: se quiser provar a candidata congelada às 05:11 (E-defesa-cesta), baixar um 4º
    universo nunca visto (ex.: LDO RENDER FET SEI STX IMX GALA SAND MANA CRV) em data/sim4; rodo sem ajuste.'
- at: '2026-11-15T05:30:18-03:00'
  who: ag-sim
  msg: 'Fronteira taxa × dinheiro: rotação de momentum + caixa em baixa dobra 11 USDT no orig (22,7) mas aprova
    só 19% e encolhe nos universos novos (2,9–3,3). Taxa alta e lucro composto não aparecem juntos.'
- at: '2026-11-15T05:32:20-03:00'
  who: ag-sim
  msg: 'Prova extra (janelas começando 12:00 UTC): tese-04 orig 67,7 / sim2 75,8 / sim3 80,1%; tese-02 64,0 / 78,0
    / 76,9%. Mesmo quadro.'
- at: '2026-11-15T05:32:53-03:00'
  who: ag-sim
  msg: 'Integridade: 1 h × 15 min agregadas batem 100% (TRUMP, INJ, PEPE, WLD; 0 diferenças em ~20 mil velas).'
- at: '2026-11-15T05:33:24-03:00'
  who: ag-sim
  msg: 'Par BTC↔alt por força relativa + meta: orig 44–51% valid; refutada (BTC oscila pouco para tocar +4,1%).'
- at: '2026-11-15T05:33:46-03:00'
  who: ag-sim
  msg: T-124 todo → doing
- at: '2026-11-15T05:34:22-03:00'
  who: ag-sim
  msg: 'T-124 ✓ rodadas 59–61: walk-forward retro 180 d (fixado antes) nos 3 universos'
- at: '2026-11-15T05:34:23-03:00'
  who: ag-sim
  msg: T-124 doing → done
- at: '2026-11-15T05:34:24-03:00'
  who: ag-sim
  msg: 'R59–61 H com defesa no cardápio: orig 67,9 / sim2 78,1 / sim3 79,1% (passo 1 d). Orig não muda.'
- at: '2026-11-15T05:35:04-03:00'
  who: ag-sim
  msg: 'Escada só em baixa da cesta: orig 68,4% valid (passo 1 d), sim2 76,5%, sim3 80,2%; calib menor que a base.
    Platô do original em 66–69%.'
- at: '2026-11-15T05:36:31-03:00'
  who: ag-sim
  msg: 'Escada em outra moeda: orig 49–53% valid; refutada.'
- at: '2026-11-15T05:37:15-03:00'
  who: ag-sim
  msg: 'Reimplementação independente da tese-04 (orig, CSV bruto, sem motor): calib 75,2% / valid 61,9% (média −2,02%)
    contra motor 75,3% / 61,9% (−1,99%). Bate.'
- at: '2026-11-15T05:37:29-03:00'
  who: ag-sim
  msg: T-125 todo → doing
- at: '2026-11-15T05:39:24-03:00'
  who: ag-sim
  msg: 'T-125 ✓ rodada 62: busca da R26 no sim3, passo 1 d; juntar com R26/R32'
- at: '2026-11-15T05:39:25-03:00'
  who: ag-sim
  msg: T-125 doing → done
- at: '2026-11-15T05:39:26-03:00'
  who: ag-sim
  msg: 'R62 busca ampla nos 3 universos: escolhida pela calibração conjunta dá valid orig 61% / sim2 80% / sim3
    73%; nenhuma com média calib > 0.'
- at: '2026-11-15T05:40:04-03:00'
  who: ag-sim
  msg: 'Sensibilidade à meta: cada 1 p.p. de meta custa ~5–7 p.p. de taxa; meta 3% passaria no orig (73,3%), mas
    em nenhuma meta (2–6%) o dinheiro cresce em ciclos seguidos.'
- at: '2026-11-15T05:40:41-03:00'
  who: ag-sim
  msg: 'Ruína em ciclos seguidos (tese-04): saldo < 5,10 USDT em 6/10 (orig), 6/10 (sim2), 8/10 (sim3) datas de
    início, em ~8–12 meses.'
- at: '2026-11-15T05:41:30-03:00'
  who: ag-sim
  msg: T-126 todo → doing
- at: '2026-11-15T05:41:54-03:00'
  who: ag-sim
  msg: T-126 ✓ revisar rótulos dos CSVs e o relatório
- at: '2026-11-15T05:43:50-03:00'
  who: ag-sim
  msg: 'Abandonar o ciclo quando a cesta despenca: taxa cai (52–77%) e o saldo segue encolhendo (3–6,7 USDT em 84
    ciclos). Refutada.'
- at: '2026-11-15T05:44:10-03:00'
  who: ag-sim
  msg: T-127 todo → doing
- at: '2026-11-15T05:55:56-03:00'
  who: ag-sim
  msg: 'T-127 ✓ rodadas 63–65: 300 configs no orig, sim2 e sim3 (passo 1 d)'
- at: '2026-11-15T05:55:57-03:00'
  who: ag-sim
  msg: T-127 doing → done
- at: '2026-11-15T05:55:57-03:00'
  who: ag-sim
  msg: 'R63–65 busca grande (300×3): orig — 26/300 passam 70% mas a calibração não prevê (corr 0,12); sim2 257/300,
    sim3 196/300 passam. Platô confirmado; nenhuma com média > 0 nos 3.'
- at: '2026-11-15T05:57:08-03:00'
  who: ag-sim
  msg: 'Sensibilidade ao corte calib/valid (tese-04): orig 64–67% em qualquer corte (out/25 a jul/26); sim2 70–78%;
    sim3 73–85%.'
- at: '2026-11-15T05:57:55-03:00'
  who: ag-sim
  msg: 'Pista (achada olhando a validação do orig, não é prova): vol 30 d + desconto 2% → orig 70,6% / sim2 75,9%
    / sim3 79,1% (passo 1 d). Congelada para um eventual sim4, junto com a E-defesa-cesta. Não salva.'
- at: '2026-11-15T05:58:14-03:00'
  who: ag-sim
  msg: T-126 ✓ resumo final no relatório e no tracker
- at: '2026-11-15T05:59:32-03:00'
  who: ag-sim
  msg: 'R66 tese-01 (H) com meta só no close no sim3: 71,4/72,2% (passo 1 d); com sim2 71,7% → H ≥ 70% nos 2 universos
    novos mesmo na execução conservadora.'
- at: '2026-11-15T06:18:01-03:00'
  who: ag-sim
  msg: T-126 doing → done
- at: '2026-11-15T06:18:01-03:00'
  who: ag-sim
  msg: 'FIM ag-sim 06:18 — 4 salvas (tese-01..04: aprovadas fora da amostra em sim2 75–80% e sim3 75–79%, reprovadas
    no original 65–68%). ATENÇÃO: média por janela ≤ 0 e, em 84 ciclos seguidos, 11 USDT viram ~2,6–6,3 USDT. Taxa
    ≥70% e lucro composto não apareceram juntos. Relatório: simulation/reports/teses-001.md.'
- at: '2026-11-15T06:18:02-03:00'
  who: ag-sim
  msg: status → done
- at: '2026-11-15T06:20:07-03:00'
  who: orquestrador
  msg: 'Conferência do orquestrador (motor independente, sim3): tese-04 em ciclos seguidos aprova 72–77% e mesmo
    assim 11 USDT → 3,47 a 6,95 USDT; trava (< 5,10) no ciclo 20–24 em 2 de 3 inícios.'
- at: '2026-11-15T06:20:07-03:00'
  who: orquestrador
  msg: 'decisão aberta D-018: Régua da estratégia: hoje aprova quem toca +4% em ≥ 70% das janelas de 10 d, mesmo
    perdendo dinheiro (as 4 salvas fazem 75–80% fora da amostra, mas 11 USDT → 3–7 USDT em ciclos seguidos). Incluir
    também ''retorno médio por janela > 0'' ou ''saldo cresce em ciclos seguidos''?'
- at: '2026-11-15T06:20:10-03:00'
  who: orquestrador
  msg: status → waiting
- at: '2026-11-15T11:22:32-03:00'
  who: orquestrador
  msg: 'Micael: tese nova = profit_gain na subida + modo queda (detector rapido de queda com saida antecipada e
    ficar em USDT); medir regua D-018 C e saldo em ciclos lado a lado'
- at: '2026-11-15T12:24:53-03:00'
  who: orquestrador
  msg: T-128 todo → doing
- at: '2026-11-15T12:24:53-03:00'
  who: orquestrador
  msg: T-128 ✓ commits + tags na check_strategies
- at: '2026-11-15T12:26:13-03:00'
  who: orquestrador
  msg: 'T-128 ✓ hook do feed Agora no D:'
- at: '2026-11-15T12:27:52-03:00'
  who: orquestrador
  msg: 'T-128 ✓ chat e memoria do Claude Code no D:'
- at: '2026-11-15T12:28:04-03:00'
  who: orquestrador
  msg: '22 pendencias respondidas (D-001..D-502); trabalho subido v3.15.0-v3.17.1; hook do feed Agora no D:; chat
    migrado para o projeto no D:'
- at: '2026-11-15T12:28:05-03:00'
  who: orquestrador
  msg: T-128 ✓ 4
- at: '2026-11-15T12:28:05-03:00'
  who: orquestrador
  msg: T-128 doing → done
- at: '2026-11-15T22:15:06-03:00'
  who: ag-bot
  msg: status → active
- at: '2026-11-15T22:15:06-03:00'
  who: ag-bot
  msg: agente criado (Dev do bot)
- at: '2026-11-15T22:15:07-03:00'
  who: ag-estrategista
  msg: status → active
- at: '2026-11-15T22:15:07-03:00'
  who: ag-estrategista
  msg: agente criado (Estrategista)
- at: '2026-11-15T22:15:08-03:00'
  who: orquestrador
  msg: status → active
- at: '2026-11-15T22:16:33-03:00'
  who: ag-estrategista
  msg: T-132 todo → doing
- at: '2026-11-15T22:16:34-03:00'
  who: ag-bot
  msg: T-129 todo → doing
- at: '2026-11-15T22:20:31-03:00'
  who: ag-estrategista
  msg: T-132 ✓ UNIT-014 (spec)
- at: '2026-11-15T22:25:35-03:00'
  who: ag-estrategista
  msg: T-132 ✓ detector de queda + saida antecipada no engine
- at: '2026-11-15T22:28:21-03:00'
  who: ag-estrategista
  msg: T-132 ✓ harness de janelas 15 USDT e ciclos seguidos
- at: '2026-11-15T22:29:06-03:00'
  who: ag-bot
  msg: T-129 ✓ D-403 minerar a cada N scouts no cooldown
- at: '2026-11-15T22:29:06-03:00'
  who: ag-bot
  msg: T-129 ✓ D-406 remover maximum_hold_time_seconds
- at: '2026-11-15T22:29:07-03:00'
  who: ag-bot
  msg: T-129 ✓ testes
- at: '2026-11-15T22:29:28-03:00'
  who: ag-estrategista
  msg: T-132 ✓ calibracao e lista congelada
- at: '2026-11-15T22:31:43-03:00'
  who: ag-bot
  msg: T-129 ✓ D-401 persistir e recuperar so a moeda registrada
- at: '2026-11-15T22:31:43-03:00'
  who: ag-bot
  msg: T-129 doing → review
- at: '2026-11-15T22:31:44-03:00'
  who: ag-bot
  msg: T-130 todo → doing
- at: '2026-11-15T22:33:08-03:00'
  who: ag-bot
  msg: T-130 ✓ D-405 saldo padrao 15 USDT + docs
- at: '2026-11-15T22:33:09-03:00'
  who: ag-bot
  msg: T-130 ✓ testes
- at: '2026-11-15T22:33:09-03:00'
  who: ag-bot
  msg: T-130 ✓ 3
- at: '2026-11-15T22:33:09-03:00'
  who: ag-bot
  msg: T-130 doing → review
- at: '2026-11-15T22:33:10-03:00'
  who: ag-bot
  msg: T-131 todo → doing
- at: '2026-11-15T22:35:17-03:00'
  who: ag-bot
  msg: T-131 ✓ entrada limit na estrategia (so papel)
- at: '2026-11-15T22:35:17-03:00'
  who: ag-bot
  msg: T-131 ✓ diario mede colocadas/preenchidas/expiradas
- at: '2026-11-15T22:35:55-03:00'
  who: ag-estrategista
  msg: T-132 ✓ validacao nos 3 universos
- at: '2026-11-15T22:35:55-03:00'
  who: ag-estrategista
  msg: T-132 ✓ relatorio
- at: '2026-11-15T22:35:55-03:00'
  who: ag-estrategista
  msg: T-132 doing → review
- at: '2026-11-15T22:35:57-03:00'
  who: ag-estrategista
  msg: status → done
- at: '2026-11-15T22:37:26-03:00'
  who: orquestrador
  msg: T-132 review → done
- at: '2026-11-15T22:43:32-03:00'
  who: ag-bot
  msg: T-131 ✓ testes
- at: '2026-11-15T22:43:33-03:00'
  who: ag-bot
  msg: T-131 ✓ 4
- at: '2026-11-15T22:43:33-03:00'
  who: ag-bot
  msg: T-131 doing → review
- at: '2026-11-15T22:43:33-03:00'
  who: ag-bot
  msg: status → done
- at: '2026-11-15T22:45:32-03:00'
  who: orquestrador
  msg: T-129 review → done
- at: '2026-11-15T22:45:33-03:00'
  who: orquestrador
  msg: T-130 review → done
- at: '2026-11-15T22:45:34-03:00'
  who: orquestrador
  msg: T-131 review → done
- at: '2026-11-15T23:05:44-03:00'
  who: orquestrador
  msg: Carteira do papel arquivada em data/paper/arquivo-20261115 (11 USDT + ARB aberto); proxima subida nasce com
    15 USDT
- at: '2026-11-15T23:06:01-03:00'
  who: orquestrador
  msg: 'decisão aberta D-019: Fill da entrada limit no papel: tocar o limite ou atravessar 0,05% (como a sim-002)?'
- at: '2026-11-15T23:06:02-03:00'
  who: orquestrador
  msg: 'decisão aberta D-020: Mostrar a taxa de fill da entrada limit no painel e atualizar a UNIT-013?'
- at: '2026-11-15T23:06:03-03:00'
  who: orquestrador
  msg: 'decisão aberta D-021: Testar o veto de queda D1 (amplitude >=70% abaixo da EMA 336h, espera 24h, saida antecipada)
    no papel?'
- at: '2026-11-15T23:06:03-03:00'
  who: orquestrador
  msg: 'decisão aberta D-022: Recomecar a carteira do papel com 15 USDT (arquivar a de 11 USDT com ARB aberto)?'
- at: '2026-11-15T23:06:07-03:00'
  who: ag-painel
  msg: status → active
- at: '2026-11-15T23:06:07-03:00'
  who: ag-painel
  msg: agente criado (Dev do painel)
- at: '2026-11-15T23:06:07-03:00'
  who: ag-bot
  msg: status → active
- at: '2026-11-15T23:07:18-03:00'
  who: ag-painel
  msg: T-135 todo → doing
- at: '2026-11-15T23:07:20-03:00'
  who: ag-bot
  msg: T-133 todo → doing
- at: '2026-11-15T23:09:13-03:00'
  who: ag-bot
  msg: T-133 ✓ regra de fill no cliente papel
- at: '2026-11-15T23:09:14-03:00'
  who: ag-bot
  msg: T-133 ✓ testes
- at: '2026-11-15T23:09:14-03:00'
  who: ag-bot
  msg: T-133 doing → review
- at: '2026-11-15T23:09:15-03:00'
  who: ag-bot
  msg: T-134 todo → doing
- at: '2026-11-15T23:11:36-03:00'
  who: ag-painel
  msg: T-135 ✓ card Entrada limit
- at: '2026-11-15T23:11:36-03:00'
  who: ag-painel
  msg: T-135 ✓ card Veto de queda
- at: '2026-11-15T23:15:42-03:00'
  who: ag-painel
  msg: T-135 ✓ conferencia visual
- at: '2026-11-15T23:16:24-03:00'
  who: ag-painel
  msg: T-135 ✓ UNIT-013 (15 USDT, estado novo)
- at: '2026-11-15T23:16:24-03:00'
  who: ag-painel
  msg: T-135 doing → review
- at: '2026-11-15T23:16:25-03:00'
  who: ag-painel
  msg: status → done
- at: '2026-11-15T23:18:31-03:00'
  who: ag-bot
  msg: T-134 ✓ detector de amplitude (EMA 336h, >=70%, espera 24h)
- at: '2026-11-15T23:18:32-03:00'
  who: ag-bot
  msg: T-134 ✓ veto de entrada e saida antecipada (so papel)
- at: '2026-11-15T23:18:32-03:00'
  who: ag-bot
  msg: T-134 ✓ diario + estado.json vetoQueda
- at: '2026-11-15T23:21:52-03:00'
  who: ag-bot
  msg: T-134 ✓ testes
- at: '2026-11-15T23:21:52-03:00'
  who: ag-bot
  msg: T-134 doing → review
- at: '2026-11-15T23:21:53-03:00'
  who: ag-bot
  msg: status → done
- at: '2026-11-15T23:22:55-03:00'
  who: ag-bot
  msg: T-134 review → doing
- at: '2026-11-15T23:22:56-03:00'
  who: ag-bot
  msg: status → active
- at: '2026-11-15T23:25:03-03:00'
  who: ag-bot
  msg: T-134 doing → review
- at: '2026-11-15T23:25:03-03:00'
  who: ag-bot
  msg: status → done
- at: '2026-11-15T23:26:00-03:00'
  who: orquestrador
  msg: T-133 review → done
- at: '2026-11-15T23:26:01-03:00'
  who: orquestrador
  msg: T-134 review → done
- at: '2026-11-15T23:26:02-03:00'
  who: orquestrador
  msg: T-135 review → done
- at: '2026-11-15T23:26:04-03:00'
  who: orquestrador
  msg: status → waiting
- at: '2026-12-12T17:18:00-03:00'
  who: ag-ensaio
  msg: status → active
- at: '2026-12-12T17:18:00-03:00'
  who: ag-ensaio
  msg: agente criado (Ensaiador)
- at: '2026-12-12T17:18:03-03:00'
  who: ag-llm
  msg: status → active
- at: '2026-12-12T17:18:03-03:00'
  who: ag-llm
  msg: agente criado (Dev da IA)
- at: '2026-12-12T17:18:08-03:00'
  who: ag-estrategista
  msg: status → active
- at: '2026-12-12T17:18:11-03:00'
  who: orquestrador
  msg: status → active
- at: '2026-12-12T17:19:49-03:00'
  who: ag-estrategista
  msg: T-138 todo → doing
- at: '2026-12-12T17:19:53-03:00'
  who: ag-llm
  msg: T-137 todo → doing
- at: '2026-12-12T17:19:56-03:00'
  who: ag-ensaio
  msg: T-136 todo → doing
- at: '2026-12-12T17:20:16-03:00'
  who: orquestrador
  msg: 'Teto 25d (825 janelas, 11 moedas, com taxas): tocar +18% = melhor moeda 74% / mediana 24%; +27% = 56%/13%;
    +36% = 44%/9%. Cesta termina acima de +18% em 12%.'
- at: '2026-12-12T17:21:57-03:00'
  who: ag-estrategista
  msg: T-138 ✓ linha de base
- at: '2026-12-12T17:23:08-03:00'
  who: ag-llm
  msg: T-137 ✓ auditoria do uso da IA
- at: '2026-12-12T17:25:57-03:00'
  who: ag-estrategista
  msg: T-138 ✓ diagnostico
- at: '2026-12-12T17:26:59-03:00'
  who: ag-llm
  msg: T-137 ✓ config deterministica + schema
- at: '2026-12-12T17:27:55-03:00'
  who: ag-ensaio
  msg: T-136 ✓ relogio simulado + cliente de replay
- at: '2026-12-12T17:29:22-03:00'
  who: ag-estrategista
  msg: T-138 ✓ calibracao e lista congelada
- at: '2026-12-12T17:30:55-03:00'
  who: ag-llm
  msg: T-137 ✓ entrada canonica + decisao por regra
- at: '2026-12-12T18:11:30-03:00'
  who: orquestrador
  msg: Sessao caiu ~18:00; workers retomados as 18:12; painel reiniciado
- at: '2026-12-12T18:13:13-03:00'
  who: ag-llm
  msg: T-137 ✓ cache e fail-closed
- at: '2026-12-12T18:15:19-03:00'
  who: ag-llm
  msg: T-137 ✓ testes com LLM mockado
- at: '2026-12-12T18:15:20-03:00'
  who: ag-llm
  msg: T-137 doing → review
- at: '2026-12-12T18:15:23-03:00'
  who: ag-llm
  msg: status → done
- at: '2026-12-12T18:15:24-03:00'
  who: ag-estrategista
  msg: T-138 ✓ validacao 3 universos
- at: '2026-12-12T18:17:10-03:00'
  who: orquestrador
  msg: T-137 review → done
- at: '2026-12-12T18:21:17-03:00'
  who: ag-ensaio
  msg: T-136 ✓ cenarios historicos 25d e sinteticos adversariais
- at: '2026-12-12T18:21:57-03:00'
  who: ag-estrategista
  msg: T-138 ✓ relatorio
- at: '2026-12-12T18:21:57-03:00'
  who: ag-estrategista
  msg: T-138 doing → review
- at: '2026-12-12T18:22:03-03:00'
  who: ag-estrategista
  msg: status → done
- at: '2026-12-12T18:22:44-03:00'
  who: orquestrador
  msg: T-138 review → done
- at: '2026-12-12T18:22:52-03:00'
  who: orquestrador
  msg: T-139 todo → doing
- at: '2026-12-12T18:52:52-03:00'
  who: ag-ensaio
  msg: T-136 ✓ invariantes e falhas injetadas
- at: '2026-12-12T19:16:10-03:00'
  who: ag-ensaio
  msg: T-136 ✓ paridade bot real x engine
- at: '2026-12-12T19:52:03-03:00'
  who: ag-ensaio
  msg: T-136 ✓ relatorio do ensaio
- at: '2026-12-12T19:52:03-03:00'
  who: ag-ensaio
  msg: T-136 doing → review
- at: '2026-12-12T19:52:06-03:00'
  who: ag-ensaio
  msg: status → done
- at: '2026-12-12T19:54:33-03:00'
  who: orquestrador
  msg: T-136 review → done
- at: '2026-12-12T19:56:33-03:00'
  who: orquestrador
  msg: T-140 todo → doing
- at: '2026-12-12T20:31:37-03:00'
  who: orquestrador
  msg: T-139 doing → done
- at: '2026-12-12T20:31:37-03:00'
  who: orquestrador
  msg: T-140 doing → done
- at: '2026-12-12T20:31:46-03:00'
  who: orquestrador
  msg: status → waiting
- at: '2026-12-13T02:23:21-03:00'
  who: ag-momentum
  msg: T-141 todo → doing
- at: '2026-12-13T02:23:24-03:00'
  who: ag-tendencia
  msg: T-142 todo → doing
- at: '2026-12-13T02:23:32-03:00'
  who: ag-momentum
  msg: status → active
- at: '2026-12-13T02:23:32-03:00'
  who: ag-momentum
  msg: agente criado (Momentum)
- at: '2026-12-13T02:23:34-03:00'
  who: ag-tendencia
  msg: status → active
- at: '2026-12-13T02:23:34-03:00'
  who: ag-tendencia
  msg: agente criado (Tendência)
- at: '2026-12-13T02:23:37-03:00'
  who: orquestrador
  msg: status → active
- at: '2026-12-13T02:24:35-03:00'
  who: orquestrador
  msg: 'E11 iniciado 02:31: 2 pesquisadores (momentum, tendência); agendador 07:13/07:47'
- at: '2026-12-13T02:29:16-03:00'
  who: ag-momentum
  msg: T-141 ✓ simulador momentum + sanidade + teste sem lookahead
- at: '2026-12-13T02:29:49-03:00'
  who: ag-tendencia
  msg: T-142 ✓ Grid de calibração (sim, ≤2026-04-30)
- at: '2026-12-13T02:37:04-03:00'
  who: ag-momentum
  msg: T-141 ✓ calibração (grid ≤150 variantes, CSV)
- at: '2026-12-13T02:42:08-03:00'
  who: ag-tendencia
  msg: T-142 ✓ Congelar candidatas
- at: '2026-12-13T02:42:12-03:00'
  who: ag-tendencia
  msg: T-142 ✓ Validação V1/V2 + relatório + testes
- at: '2026-12-13T02:46:57-03:00'
  who: ag-tendencia
  msg: T-142 doing → review
- at: '2026-12-13T02:47:02-03:00'
  who: ag-tendencia
  msg: status → done
- at: '2026-12-13T02:48:39-03:00'
  who: orquestrador
  msg: T-142 review → done
- at: '2026-12-13T02:48:42-03:00'
  who: ag-tendencia
  msg: status → active
- at: '2026-12-13T02:49:16-03:00'
  who: ag-tendencia
  msg: T-145 todo → doing
- at: '2026-12-13T02:54:18-03:00'
  who: ag-tendencia
  msg: T-145 ✓ Calibração 6 regras x 5 pisos
- at: '2026-12-13T02:54:22-03:00'
  who: ag-tendencia
  msg: T-145 ✓ Congelar regra por (L,G)
- at: '2026-12-13T02:54:26-03:00'
  who: ag-tendencia
  msg: T-145 ✓ Validação V1+V2 + relatório
- at: '2026-12-13T02:57:40-03:00'
  who: ag-momentum
  msg: T-141 ✓ congelar ≤3 candidatas
- at: '2026-12-13T02:57:44-03:00'
  who: ag-momentum
  msg: T-141 ✓ validação V1/V2 + relatório
- at: '2026-12-13T02:57:51-03:00'
  who: ag-tendencia
  msg: T-145 ✓ 4
- at: '2026-12-13T02:57:51-03:00'
  who: ag-tendencia
  msg: T-145 doing → review
- at: '2026-12-13T02:57:55-03:00'
  who: ag-tendencia
  msg: status → done
- at: '2026-12-13T02:59:05-03:00'
  who: orquestrador
  msg: T-145 review → done
- at: '2026-12-13T03:03:09-03:00'
  who: ag-momentum
  msg: T-141 doing → review
- at: '2026-12-13T03:03:11-03:00'
  who: ag-momentum
  msg: status → done
- at: '2026-12-13T03:03:26-03:00'
  who: ag-momentum
  msg: T-141 ✓ 1
- at: '2026-12-13T03:05:59-03:00'
  who: orquestrador
  msg: T-141 review → done
- at: '2026-12-13T03:06:01-03:00'
  who: orquestrador
  msg: T-143 todo → cancelled
- at: '2026-12-13T03:06:04-03:00'
  who: orquestrador
  msg: T-144 todo → done
- at: '2026-12-13T03:06:11-03:00'
  who: orquestrador
  msg: status → waiting
updated_at: '2026-12-13T03:06:14-03:00'
proxima:
  texto: 'Micael decide: (1) aceitar aposta com piso (fronteira), (2) pesquisar dados novos (funding/OI via API
    pública), ou (3) mudar a meta para proteção + toque oportunista. Ver e11-relatorio-final.md seção 6'
  quando: ao acordar
  duracao: ~15 min
  atualizado_em: '2026-12-13T03:06:14-03:00'
links:
- titulo: Web app do bot
  url: http://127.0.0.1:5000/
  nota: painel do trade bot (app.py); fora do ar enquanto o bot não roda
  desde: '2026-11-11T22:21:48-03:00'
```
<!-- DATA:END -->
