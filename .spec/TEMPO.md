# TEMPO — estimado × gasto

> Atualizado em **2026-12-13T03:06:14-03:00** · estimado total **4227 min** · gasto total **9349 min**. Tempos em minutos (relógio de parede).

## Por task

| task | título | estimado | gasto | Δ | início | fim |
|---|---|---|---|---|---|---|
| T-001 | CLI track.py (STATUS/TEMPO com lock) | 25.0 | 0.3 | -25 | 2026-11-10T23:49:14-03:00 | 2026-11-10T23:49:30-03:00 |
| T-002 | Servidor + UI do painel de dev | 60.0 | 6.7 | -53 | 2026-11-10T23:49:31-03:00 | 2026-11-10T23:56:10-03:00 |
| T-003 | Watchdog de heartbeat no servidor (agente parado = alerta) | 10.0 | — | — | 2026-11-10T23:56:12-03:00 | 2026-11-10T23:56:12-03:00 |
| T-010 | Inventário .spec atual + plano de migração | 15.0 | 11.4 | -4 | 2026-11-10T23:51:53-03:00 | 2026-11-11T00:03:18-03:00 |
| T-011 | arch.yaml único (arquitetura do projeto inteiro) | 45.0 | 3.1 | -42 | 2026-11-11T00:03:27-03:00 | 2026-11-11T00:06:32-03:00 |
| T-012 | ADRs (decisões existentes + novas) | 30.0 | 4.5 | -26 | 2026-11-11T00:06:49-03:00 | 2026-11-11T00:11:16-03:00 |
| T-013 | UNITs (specs migradas + novas unidades) | 40.0 | 5.0 | -35 | 2026-11-11T00:11:18-03:00 | 2026-11-11T00:16:15-03:00 |
| T-014 | .spec/README.md (convenções e índice) | 15.0 | 2.0 | -13 | 2026-11-11T00:16:16-03:00 | 2026-11-11T00:18:19-03:00 |
| T-020 | Coleta de klines públicos (≥8 moedas, 1h/15m/4h/1d) | 30.0 | 23.0 | -7 | 2026-11-10T23:52:08-03:00 | 2026-11-11T00:15:10-03:00 |
| T-021 | Mock exchange + motor de simulação fiel à profit_gain | 90.0 | 16.9 | -73 | 2026-11-10T23:58:19-03:00 | 2026-11-11T00:15:12-03:00 |
| T-022 | Grade ≥50 variações (entrada × stop × stopwin) multi-moeda | 60.0 | 27.5 | -32 | 2026-11-11T00:13:17-03:00 | 2026-11-11T00:40:46-03:00 |
| T-023 | Relatório + recomendação de parâmetros | 30.0 | 1.8 | -28 | 2026-11-11T00:40:48-03:00 | 2026-11-11T00:42:35-03:00 |
| T-030 | Redesign templates/index.html | 60.0 | 44.0 | -16 | 2026-11-10T23:52:10-03:00 | 2026-11-11T00:36:11-03:00 |
| T-031 | Verificação visual com dados mock | 20.0 | 37.4 | +17 | 2026-11-10T23:58:46-03:00 | 2026-11-11T00:36:12-03:00 |
| T-040 | Aplicar gate SMA200 diária (único ajuste robusto da sim-001), configurável | 45.0 | 8.8 | -36 | 2026-11-11T00:44:40-03:00 | 2026-11-11T00:53:27-03:00 |
| T-041 | Parametrizar profit_gain (defaults atuais) + fix latência do stop e fill real | 75.0 | 12.0 | -63 | 2026-11-11T00:31:20-03:00 | 2026-11-11T00:43:18-03:00 |
| T-004 | Painel: evitar re-render a cada 4s (clique/scroll estáveis) + verificação visual | 15.0 | — | — | 2026-11-11T00:39:50-03:00 | 2026-11-11T00:39:51-03:00 |
| T-024 | sim-002: variações estruturais (R:R, confirmação, custos) | 90.0 | 29.2 | -61 | 2026-11-11T00:45:05-03:00 | 2026-11-11T01:14:18-03:00 |
| T-005 | Painel com a cara do modelo pedido (ao vivo, Agora, fluxo n8n, agentes, pendências) | 90.0 | 6.4 | -84 | 2026-11-11T22:15:58-03:00 | 2026-11-11T22:22:20-03:00 |
| T-006 | Painel: tile/card de UNITs reais e 'tudo concluído' no progresso | 15.0 | — | — | 2026-11-11T22:33:35-03:00 | 2026-11-11T22:33:35-03:00 |
| T-007 | Fluxo: faixa com UNITs sem task, cor pelo status da spec | 15.0 | — | — | 2026-11-11T22:36:43-03:00 | 2026-11-11T22:36:43-03:00 |
| T-008 | Painel: topo compacto (título / ao vivo / próxima+links no canto) e Agora/Testes lado a lado | 20.0 | — | — | 2026-11-11T22:40:56-03:00 | 2026-11-11T22:40:57-03:00 |
| T-009 | Painel: topo em grade alinhada (título+ao vivo / próxima+links), alturas iguais | 20.0 | — | — | 2026-11-11T22:42:43-03:00 | 2026-11-11T22:42:43-03:00 |
| T-050 | Painel: Agora com eventos reais do tracker e Ao vivo sem dado velho como atual | 20.0 | 1.4 | -19 | 2026-11-11T22:45:36-03:00 | 2026-11-11T22:47:00-03:00 |
| T-051 | Painel: Agora unificado (situação, sua vez, último movimento, sistema) + Links/Testes laterais | 30.0 | 0.8 | -29 | 2026-11-11T22:51:58-03:00 | 2026-11-11T22:52:49-03:00 |
| T-060 | Contrato do diário data/paper (UNIT-013) | 10.0 | — | — | 2026-11-11T23:01:03-03:00 | 2026-11-11T23:01:04-03:00 |
| T-061 | PaperClient: dados públicos + exchange simulada, sem chaves | 45.0 | 11.9 | -33 | 2026-11-11T23:01:46-03:00 | 2026-11-11T23:13:38-03:00 |
| T-062 | IA stub + diário (estado, eventos, equity, preços) | 40.0 | 3.6 | -36 | 2026-11-11T23:10:02-03:00 | 2026-11-11T23:13:38-03:00 |
| T-063 | Testes do modo papel (sem endpoint privado, sem Gemini) | 30.0 | 3.5 | -26 | 2026-11-11T23:10:05-03:00 | 2026-11-11T23:13:37-03:00 |
| T-064 | Rodar o modo papel em paralelo (processo no D:) | 15.0 | 7.4 | -8 | 2026-11-11T23:13:40-03:00 | 2026-11-11T23:21:03-03:00 |
| T-065 | View /papel no painel: gráficos + fluxo de decisões | 60.0 | 17.0 | -43 | 2026-11-11T23:05:01-03:00 | 2026-11-11T23:22:02-03:00 |
| T-066 | Card Modo papel no painel + botão para a view | 20.0 | 1.5 | -18 | 2026-11-11T23:05:01-03:00 | 2026-11-11T23:06:33-03:00 |
| T-069 | simulation/aprovador.py + rota /aprovador no painel | 60.0 | — | — | 2026-11-11T23:15:44-03:00 | 2026-11-11T23:15:45-03:00 |
| T-070 | Bateria de base: 5h, 1d, 3d, 5d, 10d (atual) + 10d sem-regime/sim001 | 15.0 | 4.5 | -10 | 2026-11-11T23:15:46-03:00 | 2026-11-11T23:20:18-03:00 |
| T-071 | Bateria de base com velas até hoje (11 USDT) | 20.0 | 4.3 | -16 | 2026-11-11T23:20:43-03:00 | 2026-11-11T23:25:00-03:00 |
| T-072 | Aprovador v2: julgar decisões de compra e de venda (não só o lucro) | 60.0 | 442.3 | +382 | 2026-11-11T23:27:52-03:00 | 2026-11-12T06:50:10-03:00 |
| T-074 | Bateria v2: julgar compra e venda (11 USDT, velas até hoje) | 15.0 | 4.2 | -11 | 2026-11-11T23:31:52-03:00 | 2026-11-11T23:36:05-03:00 |
| T-073 | Nomes completos no Python do devpanel (regra do Micael) | 30.0 | 14.3 | -16 | 2026-11-11T23:32:00-03:00 | 2026-11-11T23:46:17-03:00 |
| T-075 | Calibrador: muitas rodadas em janelas de 10d até ≥ 5% (só parafusos) | 120.0 | 95.1 | -25 | 2026-11-11T23:33:12-03:00 | 2026-11-12T01:08:20-03:00 |
| T-076 | Aprovador: rodar estratégias salvas (janelas 5h–10d + rodadas de 10d) com histórico limpo | 20.0 | 80.7 | +61 | 2026-11-11T23:47:42-03:00 | 2026-11-12T01:08:21-03:00 |
| T-077 | Calibrador: régua nova (4%/10d) e conferir mediana 0,0 | 15.0 | 10.6 | -4 | 2026-11-11T23:51:05-03:00 | 2026-11-12T00:01:43-03:00 |
| T-078 | Diagnóstico da compra: vencedoras × perdedoras no candle do sinal | 25.0 | 0.4 | -25 | 2026-11-11T23:54:11-03:00 | 2026-11-11T23:54:34-03:00 |
| T-079 | Diagnóstico da venda: stops prematuros e lucro deixado na mesa | 20.0 | 0.4 | -20 | 2026-11-11T23:54:12-03:00 | 2026-11-11T23:54:36-03:00 |
| T-080 | Hipóteses de entrada (saltos grandes) + rodada | 30.0 | 408.4 | +378 | 2026-11-12T00:01:45-03:00 | 2026-11-12T06:50:10-03:00 |
| T-081 | Hipóteses de saída (saltos grandes) + rodada | 30.0 | 408.4 | +378 | 2026-11-12T00:01:46-03:00 | 2026-11-12T06:50:11-03:00 |
| T-082 | Combinar hipóteses que funcionaram + validação + latência | 15.0 | 361.6 | +347 | 2026-11-12T00:48:35-03:00 | 2026-11-12T06:50:12-03:00 |
| T-083 | Salvar estratégias ≥ 70% na validação (até 5) | 10.0 | — | — | 2026-11-12T06:50:12-03:00 | 2026-11-12T06:50:12-03:00 |
| T-084 | Linha de base: 40 rodadas de 10d com a configuração atual | 10.0 | 4.6 | -5 | 2026-11-11T23:51:16-03:00 | 2026-11-11T23:55:53-03:00 |
| T-085 | Conferência independente de cada estratégia salva (histórico limpo) | 20.0 | 23.7 | +4 | 2026-11-12T00:44:42-03:00 | 2026-11-12T01:08:22-03:00 |
| T-086 | Janelas do print (5h, 1d, 3d, 5d, 10d) para cada estratégia salva | 15.0 | — | — | 2026-11-12T00:33:45-03:00 | 2026-11-12T00:33:45-03:00 |
| T-090 | Testes: página única (abas papel/aprovador), radar das moedas, rodadas com rolagem | 45.0 | — | — | 2026-11-12T00:02:50-03:00 | 2026-11-12T00:02:51-03:00 |
| T-087 | Rodada 5: queda 24h funda, alvo fixo grande, trailing muito largo | — | 1.8 | — | 2026-11-12T00:03:21-03:00 | 2026-11-12T00:05:06-03:00 |
| T-088 | Rodada 6: família alvo grande × regime × stop | — | 0.7 | — | 2026-11-12T00:05:07-03:00 | 2026-11-12T00:05:49-03:00 |
| T-089 | Rodada 7: alvo grande + gate off + filtro de faca caindo | — | 1.5 | — | 2026-11-12T00:05:51-03:00 | 2026-11-12T00:07:20-03:00 |
| T-091 | Rodada 8: núcleo C × reciclagem de capital, stop, alvo | — | — | — | 2026-11-12T00:08:13-03:00 | 2026-11-12T00:08:13-03:00 |
| T-092 | Rodada 9: núcleo sem stop × alvo, seletividade, hold | 25.0 | 29.9 | +5 | 2026-11-12T00:08:14-03:00 | 2026-11-12T00:38:10-03:00 |
| T-093 | Painel: busca de estratégias ao vivo (etapas do Estrategista, evolução, top 10 legível) | 30.0 | — | — | 2026-11-12T00:30:55-03:00 | 2026-11-12T00:30:56-03:00 |
| T-094 | Rodada 10: entrar mais fundo / confirmar virada | 12.0 | 0.1 | -12 | 2026-11-12T00:39:05-03:00 | 2026-11-12T00:39:12-03:00 |
| T-095 | Rodada 11: busca ampla no espaço estrutural (teto?) | 15.0 | 8.6 | -6 | 2026-11-12T00:39:47-03:00 | 2026-11-12T00:48:23-03:00 |
| T-096 | Prova fresca por janela (run novo, 11 US$) do top-12 | 15.0 | 5.3 | -10 | 2026-11-12T00:52:14-03:00 | 2026-11-12T00:57:35-03:00 |
| T-097 | Prova real com marcação a mercado: atual, K1 e H32 (40×10 d, 11 US$) | 12.0 | 8.9 | -3 | 2026-11-12T00:59:26-03:00 | 2026-11-12T01:08:19-03:00 |
| T-098 | Painel principal em abas (Início, Progresso, Fluxo, Agentes e pendências, Specs, Tasks) sem perder elementos | 40.0 | 3047.0 | +3007 | 2026-11-13T00:31:41-03:00 | 2026-11-15T03:18:43-03:00 |
| T-099 | Página de testes em abas (Ao vivo, Placar das estratégias, Janela simulada, Busca de estratégias) sem perder elementos | 40.0 | 3047.1 | +3007 | 2026-11-13T00:31:41-03:00 | 2026-11-15T03:18:44-03:00 |
| T-100 | Motor de teses com prova por janela (11 US$, ordem mín. 5 USDT, taxa+slippage, sem olhar o futuro) | 45.0 | 178.2 | +133 | 2026-11-15T03:21:56-03:00 | 2026-11-15T06:20:09-03:00 |
| T-101 | Tese A: rotação de momentum entre moedas | 25.0 | 5.1 | -20 | 2026-11-15T03:28:08-03:00 | 2026-11-15T03:33:12-03:00 |
| T-102 | Tese B: reversão à média com 2 posições ao mesmo tempo | 20.0 | 2.7 | -17 | 2026-11-15T03:33:13-03:00 | 2026-11-15T03:35:57-03:00 |
| T-103 | Tese C: rompimento / seguir tendência | 20.0 | 3.6 | -16 | 2026-11-15T03:33:14-03:00 | 2026-11-15T03:36:51-03:00 |
| T-104 | Tese D: troca de regime (combina as que funcionarem) | 20.0 | 2.3 | -18 | 2026-11-15T03:57:55-03:00 | 2026-11-15T04:00:15-03:00 |
| T-105 | Salvar teses ≥ 70% na validação (até 5) + conferência independente | 20.0 | 1.5 | -18 | 2026-11-15T04:55:22-03:00 | 2026-11-15T04:56:53-03:00 |
| T-106 | Tese E: ciclo com meta (vende tudo ao bater +X% nos 10 d e para) | 45.0 | 37.8 | -7 | 2026-11-15T03:36:53-03:00 | 2026-11-15T04:14:43-03:00 |
| T-107 | Tese E2: ciclo com meta com média > 0 (defesa da cauda, escolha menos arriscada) | 30.0 | 27.3 | -3 | 2026-11-15T03:47:24-03:00 | 2026-11-15T04:14:44-03:00 |
| T-108 | Tese G: grade simples com 2 ordens de 5,5 USDT | 10.0 | — | — | 2026-11-15T04:02:19-03:00 | 2026-11-15T04:02:20-03:00 |
| T-109 | Tese H: recalibração contínua (walk-forward) entre variantes da Tese E | 30.0 | 12.4 | -18 | 2026-11-15T04:02:22-03:00 | 2026-11-15T04:14:45-03:00 |
| T-110 | Provas fora da amostra da Tese H/E: janelas deslocadas +1/+2 d e universo novo de 10 moedas | 35.0 | 29.6 | -5 | 2026-11-15T04:06:59-03:00 | 2026-11-15T04:36:34-03:00 |
| T-111 | Tese D2: a moeda decide a entrada (desconto só em queda) — escolha por calibração de passo 1 d | 20.0 | 1.1 | -19 | 2026-11-15T04:10:19-03:00 | 2026-11-15T04:11:26-03:00 |
| T-112 | Busca aleatória ampla na Tese E (160 configs, passo 1 d): o platô é real? | 15.0 | 3.0 | -12 | 2026-11-15T04:11:28-03:00 | 2026-11-15T04:14:30-03:00 |
| T-113 | Tese H2: walk-forward entre REGRAS DE ESCOLHA da moeda (20 variantes) | 10.0 | 0.8 | -9 | 2026-11-15T04:19:00-03:00 | 2026-11-15T04:19:47-03:00 |
| T-114 | Escolha pela calibração de 2 universos juntos (orig + sim2) na busca ampla da Tese E | 15.0 | 2.9 | -12 | 2026-11-15T04:37:21-03:00 | 2026-11-15T04:40:12-03:00 |
| T-115 | Prova do 3º universo (sim3) com as candidatas congeladas às 04:39 | 25.0 | 13.3 | -12 | 2026-11-15T04:42:04-03:00 | 2026-11-15T04:55:21-03:00 |
| T-120 | Conferência independente da tese-04 (reimplementação do zero no sim3, sem usar o motor do Estrategista) | 25.0 | 7.3 | -18 | 2026-11-15T04:56:25-03:00 | 2026-11-15T05:03:43-03:00 |
| T-116 | Manter ≥70% e levar a média por janela a > 0 (escolha pela calibração dos 3 universos) | 30.0 | 7.3 | -23 | 2026-11-15T04:56:54-03:00 | 2026-11-15T05:04:15-03:00 |
| T-117 | Estudo: dependência da taxa em relação à lista de moedas (31 moedas, sorteios) | 10.0 | — | — | 2026-11-15T05:05:04-03:00 | 2026-11-15T05:05:06-03:00 |
| T-118 | Escolha mista volatilidade + tendência (busca de média > 0 com taxa ≥ 70%) | 15.0 | 0.8 | -14 | 2026-11-15T05:05:43-03:00 | 2026-11-15T05:06:34-03:00 |
| T-119 | Defesa contra queda contínua pelo índice da própria cesta (vale nos 3 universos) | 15.0 | 3.6 | -11 | 2026-11-15T05:07:22-03:00 | 2026-11-15T05:10:59-03:00 |
| T-121 | Rede de resgate: depois de queda funda, vende no repique e troca de moeda (3 universos) | 12.0 | — | — | 2026-11-15T05:13:11-03:00 | 2026-11-15T05:13:13-03:00 |
| T-122 | 2 posições em moedas pouco correlacionadas + meta de ciclo (3 universos) | 12.0 | 5.2 | -7 | 2026-11-15T05:13:50-03:00 | 2026-11-15T05:19:03-03:00 |
| T-123 | Combinação: defesa pela cesta + rede de resgate (3 universos, escolha pela calibração) | 12.0 | 0.8 | -11 | 2026-11-15T05:19:17-03:00 | 2026-11-15T05:20:05-03:00 |
| T-124 | Tese H com cardápio ampliado pela defesa da cesta (44 variantes), 3 universos | 12.0 | 0.6 | -11 | 2026-11-15T05:33:46-03:00 | 2026-11-15T05:34:23-03:00 |
| T-125 | Busca ampla da Tese E no sim3 + escolha pela calibração dos 3 universos (160 configs) | 10.0 | 1.9 | -8 | 2026-11-15T05:37:29-03:00 | 2026-11-15T05:39:25-03:00 |
| T-126 | Consolidação final: relatório, JSON das salvas, tracker e resumo para o orquestrador | 20.0 | 36.5 | +16 | 2026-11-15T05:41:30-03:00 | 2026-11-15T06:18:01-03:00 |
| T-127 | Busca aleatória grande (300 configs × 3 universos) com todas as peças novas: o platô se mantém? | 20.0 | 11.8 | -8 | 2026-11-15T05:44:10-03:00 | 2026-11-15T05:55:57-03:00 |
| T-128 | Resolver as 22 pendencias, subir o trabalho pro git e migrar o chat pro D: | 60.0 | 3.2 | -57 | 2026-11-15T12:24:53-03:00 | 2026-11-15T12:28:05-03:00 |
| T-129 | Correcoes do bot: D-401 moeda registrada, D-403 mineracao no cooldown, D-406 atributo morto | 60.0 | 29.0 | -31 | 2026-11-15T22:16:34-03:00 | 2026-11-15T22:45:32-03:00 |
| T-130 | Modo papel: D-502 zerar contadores por processo e saldo virtual 15 USDT (D-405) | 30.0 | 13.8 | -16 | 2026-11-15T22:31:44-03:00 | 2026-11-15T22:45:33-03:00 |
| T-131 | D-210: entrada limit -0,6% valida 1h so no papel, medindo fill | 90.0 | 12.4 | -78 | 2026-11-15T22:33:10-03:00 | 2026-11-15T22:45:34-03:00 |
| T-132 | Tese profit_gain + modo queda: UNIT-014 e simulacao com as duas reguas | 240.0 | 20.9 | -219 | 2026-11-15T22:16:33-03:00 | 2026-11-15T22:37:26-03:00 |
| T-133 | D-019: fill da limit no papel exige atravessar 0,05% | 20.0 | 18.7 | -1 | 2026-11-15T23:07:20-03:00 | 2026-11-15T23:26:00-03:00 |
| T-134 | D-021: veto de queda D1 + saida antecipada so no papel | 90.0 | 16.8 | -73 | 2026-11-15T23:09:15-03:00 | 2026-11-15T23:26:01-03:00 |
| T-135 | D-020: painel do papel mostra entrada limit e veto de queda; UNIT-013 atualizada | 45.0 | 18.7 | -26 | 2026-11-15T23:07:18-03:00 | 2026-11-15T23:26:02-03:00 |
| T-136 | Ensaio do bot real sobre linha do tempo simulada (historico + cenarios adversariais) | 150.0 | 154.6 | +5 | 2026-12-12T17:19:56-03:00 | 2026-12-12T19:54:33-03:00 |
| T-137 | IA deterministica: config fixa, schema rigido, decisao por regra, cache, fail-closed | 150.0 | 57.3 | -93 | 2026-12-12T17:19:53-03:00 | 2026-12-12T18:17:10-03:00 |
| T-138 | Objetivo 11 -> 13/14/15 USDT em ate 25 dias so com parametros + trava de meta | 150.0 | 62.9 | -87 | 2026-12-12T17:19:49-03:00 | 2026-12-12T18:22:44-03:00 |
| T-139 | Verificacao cruzada: config congelada rodando no bot real pelo ensaio | 60.0 | 128.8 | +69 | 2026-12-12T18:22:52-03:00 | 2026-12-12T20:31:37-03:00 |
| T-140 | Relatorio final do E10 | 30.0 | 35.1 | +5 | 2026-12-12T19:56:33-03:00 | 2026-12-12T20:31:37-03:00 |
| T-141 | Pesquisa: rotação por momentum + regime | 210.0 | 42.6 | -167 | 2026-12-13T02:23:21-03:00 | 2026-12-13T03:05:59-03:00 |
| T-142 | Pesquisa: rompimento/tendência por moeda + regime | 210.0 | 25.2 | -185 | 2026-12-13T02:23:24-03:00 | 2026-12-13T02:48:39-03:00 |
| T-143 | Auditoria adversarial independente da melhor candidata | 45.0 | — | — | 2026-12-13T03:06:01-03:00 | 2026-12-13T03:06:01-03:00 |
| T-144 | Relatório final E11 + commit + entrega até 08:00 | 60.0 | — | — | 2026-12-13T03:06:04-03:00 | 2026-12-13T03:06:04-03:00 |
| T-145 | Fronteira toque x risco | — | 9.8 | — | 2026-12-13T02:49:16-03:00 | 2026-12-13T02:59:05-03:00 |

## Por agente

| agente | criado | encerrado | vivo (min) |
|---|---|---|---|
| orquestrador | 2026-11-10T23:49:29-03:00 | — | 46276.8 |
| ag-spec | 2026-11-10T23:51:53-03:00 | 2026-11-11T00:18:26-03:00 | 26.6 |
| ag-sim | 2026-11-10T23:52:06-03:00 | 2026-11-15T06:18:02-03:00 | 6145.9 |
| ag-ui | 2026-11-10T23:52:07-03:00 | 2026-11-11T00:36:13-03:00 | 44.1 |
| ag-calib | 2026-11-11T00:31:17-03:00 | 2026-11-11T00:53:50-03:00 | 22.6 |
| ag-paper | 2026-11-11T23:01:45-03:00 | 2026-11-11T23:21:05-03:00 | 19.3 |
| ag-nomes | 2026-11-11T23:31:59-03:00 | 2026-11-11T23:46:19-03:00 | 14.3 |
| ag-bot | 2026-11-15T22:15:06-03:00 | 2026-11-15T23:26:03-03:00 | 71.0 |
| ag-estrategista | 2026-11-15T22:15:07-03:00 | 2026-12-12T18:22:03-03:00 | 38646.9 |
| ag-painel | 2026-11-15T23:06:07-03:00 | 2026-11-15T23:26:04-03:00 | 19.9 |
| ag-ensaio | 2026-12-12T17:18:00-03:00 | 2026-12-12T19:54:38-03:00 | 156.6 |
| ag-llm | 2026-12-12T17:18:03-03:00 | 2026-12-12T18:15:23-03:00 | 57.3 |
| ag-momentum | 2026-12-13T02:23:32-03:00 | 2026-12-13T03:06:07-03:00 | 42.6 |
| ag-tendencia | 2026-12-13T02:23:34-03:00 | 2026-12-13T02:59:09-03:00 | 35.6 |

<!-- DATA:BEGIN (gerado por devpanel/track.py — não edite à mão) -->
```yaml
tasks:
  T-001:
    estimate_min: 25.0
    started_at: '2026-11-10T23:49:14-03:00'
    spent_min: 0.3
    finished_at: '2026-11-10T23:49:30-03:00'
  T-002:
    estimate_min: 60.0
    spent_min: 6.7
    started_at: '2026-11-10T23:49:31-03:00'
    finished_at: '2026-11-10T23:56:10-03:00'
  T-003:
    estimate_min: 10.0
    spent_min: 0.0
    started_at: '2026-11-10T23:56:12-03:00'
    finished_at: '2026-11-10T23:56:12-03:00'
  T-010:
    estimate_min: 15.0
    spent_min: 11.4
    started_at: '2026-11-10T23:51:53-03:00'
    finished_at: '2026-11-11T00:03:18-03:00'
  T-011:
    estimate_min: 45.0
    spent_min: 3.1
    started_at: '2026-11-11T00:03:27-03:00'
    finished_at: '2026-11-11T00:06:32-03:00'
  T-012:
    estimate_min: 30.0
    spent_min: 4.5
    started_at: '2026-11-11T00:06:49-03:00'
    finished_at: '2026-11-11T00:11:16-03:00'
  T-013:
    estimate_min: 40.0
    spent_min: 5.0
    started_at: '2026-11-11T00:11:18-03:00'
    finished_at: '2026-11-11T00:16:15-03:00'
  T-014:
    estimate_min: 15.0
    spent_min: 2.0
    started_at: '2026-11-11T00:16:16-03:00'
    finished_at: '2026-11-11T00:18:19-03:00'
  T-020:
    estimate_min: 30.0
    spent_min: 23.0
    started_at: '2026-11-10T23:52:08-03:00'
    finished_at: '2026-11-11T00:15:10-03:00'
  T-021:
    estimate_min: 90.0
    spent_min: 16.9
    started_at: '2026-11-10T23:58:19-03:00'
    finished_at: '2026-11-11T00:15:12-03:00'
  T-022:
    estimate_min: 60.0
    spent_min: 27.5
    started_at: '2026-11-11T00:13:17-03:00'
    finished_at: '2026-11-11T00:40:46-03:00'
  T-023:
    estimate_min: 30.0
    spent_min: 1.8
    started_at: '2026-11-11T00:40:48-03:00'
    finished_at: '2026-11-11T00:42:35-03:00'
  T-030:
    estimate_min: 60.0
    spent_min: 44.0
    started_at: '2026-11-10T23:52:10-03:00'
    finished_at: '2026-11-11T00:36:11-03:00'
  T-031:
    estimate_min: 20.0
    spent_min: 37.4
    started_at: '2026-11-10T23:58:46-03:00'
    finished_at: '2026-11-11T00:36:12-03:00'
  T-040:
    estimate_min: 45.0
    spent_min: 8.8
    started_at: '2026-11-11T00:44:40-03:00'
    finished_at: '2026-11-11T00:53:27-03:00'
  T-041:
    estimate_min: 75.0
    started_at: '2026-11-11T00:31:20-03:00'
    spent_min: 12.0
    finished_at: '2026-11-11T00:43:18-03:00'
  T-004:
    estimate_min: 15.0
    started_at: '2026-11-11T00:39:50-03:00'
    spent_min: 0.0
    finished_at: '2026-11-11T00:39:51-03:00'
  T-024:
    estimate_min: 90.0
    started_at: '2026-11-11T00:45:05-03:00'
    spent_min: 29.2
    finished_at: '2026-11-11T01:14:18-03:00'
  T-005:
    estimate_min: 90.0
    started_at: '2026-11-11T22:15:58-03:00'
    spent_min: 6.4
    finished_at: '2026-11-11T22:22:20-03:00'
  T-006:
    estimate_min: 15.0
    started_at: '2026-11-11T22:33:35-03:00'
    spent_min: 0.0
    finished_at: '2026-11-11T22:33:35-03:00'
  T-007:
    estimate_min: 15.0
    started_at: '2026-11-11T22:36:43-03:00'
    spent_min: 0.0
    finished_at: '2026-11-11T22:36:43-03:00'
  T-008:
    estimate_min: 20.0
    started_at: '2026-11-11T22:40:56-03:00'
    spent_min: 0.0
    finished_at: '2026-11-11T22:40:57-03:00'
  T-009:
    estimate_min: 20.0
    started_at: '2026-11-11T22:42:43-03:00'
    spent_min: 0.0
    finished_at: '2026-11-11T22:42:43-03:00'
  T-050:
    estimate_min: 20.0
    started_at: '2026-11-11T22:45:36-03:00'
    spent_min: 1.4
    finished_at: '2026-11-11T22:47:00-03:00'
  T-051:
    estimate_min: 30.0
    started_at: '2026-11-11T22:51:58-03:00'
    spent_min: 0.8
    finished_at: '2026-11-11T22:52:49-03:00'
  T-060:
    estimate_min: 10.0
    started_at: '2026-11-11T23:01:03-03:00'
    spent_min: 0.0
    finished_at: '2026-11-11T23:01:04-03:00'
  T-061:
    estimate_min: 45.0
    spent_min: 11.9
    started_at: '2026-11-11T23:01:46-03:00'
    finished_at: '2026-11-11T23:13:38-03:00'
  T-062:
    estimate_min: 40.0
    spent_min: 3.6
    started_at: '2026-11-11T23:10:02-03:00'
    finished_at: '2026-11-11T23:13:38-03:00'
  T-063:
    estimate_min: 30.0
    spent_min: 3.5
    started_at: '2026-11-11T23:10:05-03:00'
    finished_at: '2026-11-11T23:13:37-03:00'
  T-064:
    estimate_min: 15.0
    spent_min: 7.4
    started_at: '2026-11-11T23:13:40-03:00'
    finished_at: '2026-11-11T23:21:03-03:00'
  T-065:
    estimate_min: 60.0
    spent_min: 17.0
    started_at: '2026-11-11T23:05:01-03:00'
    finished_at: '2026-11-11T23:22:02-03:00'
  T-066:
    estimate_min: 20.0
    spent_min: 1.5
    started_at: '2026-11-11T23:05:01-03:00'
    finished_at: '2026-11-11T23:06:33-03:00'
  T-069:
    estimate_min: 60.0
    started_at: '2026-11-11T23:15:44-03:00'
    spent_min: 0.0
    finished_at: '2026-11-11T23:15:45-03:00'
  T-070:
    estimate_min: 15.0
    started_at: '2026-11-11T23:15:46-03:00'
    spent_min: 4.5
    finished_at: '2026-11-11T23:20:18-03:00'
  T-071:
    estimate_min: 20.0
    started_at: '2026-11-11T23:20:43-03:00'
    spent_min: 4.3
    finished_at: '2026-11-11T23:25:00-03:00'
  T-072:
    estimate_min: 60.0
    started_at: '2026-11-11T23:27:52-03:00'
    spent_min: 442.3
    finished_at: '2026-11-12T06:50:10-03:00'
  T-074:
    estimate_min: 15.0
    started_at: '2026-11-11T23:31:52-03:00'
    spent_min: 4.2
    finished_at: '2026-11-11T23:36:05-03:00'
  T-073:
    estimate_min: 30.0
    started_at: '2026-11-11T23:32:00-03:00'
    spent_min: 14.3
    finished_at: '2026-11-11T23:46:17-03:00'
  T-075:
    estimate_min: 120.0
    spent_min: 95.1
    started_at: '2026-11-11T23:33:12-03:00'
    finished_at: '2026-11-12T01:08:20-03:00'
  T-076:
    estimate_min: 20.0
    spent_min: 80.7
    started_at: '2026-11-11T23:47:42-03:00'
    finished_at: '2026-11-12T01:08:21-03:00'
  T-077:
    estimate_min: 15.0
    started_at: '2026-11-11T23:51:05-03:00'
    spent_min: 10.6
    finished_at: '2026-11-12T00:01:43-03:00'
  T-078:
    estimate_min: 25.0
    spent_min: 0.4
    started_at: '2026-11-11T23:54:11-03:00'
    finished_at: '2026-11-11T23:54:34-03:00'
  T-079:
    estimate_min: 20.0
    spent_min: 0.4
    started_at: '2026-11-11T23:54:12-03:00'
    finished_at: '2026-11-11T23:54:36-03:00'
  T-080:
    estimate_min: 30.0
    spent_min: 408.4
    started_at: '2026-11-12T00:01:45-03:00'
    finished_at: '2026-11-12T06:50:10-03:00'
  T-081:
    estimate_min: 30.0
    spent_min: 408.4
    started_at: '2026-11-12T00:01:46-03:00'
    finished_at: '2026-11-12T06:50:11-03:00'
  T-082:
    estimate_min: 15.0
    spent_min: 361.6
    started_at: '2026-11-12T00:48:35-03:00'
    finished_at: '2026-11-12T06:50:12-03:00'
  T-083:
    estimate_min: 10.0
    spent_min: 0.0
    started_at: '2026-11-12T06:50:12-03:00'
    finished_at: '2026-11-12T06:50:12-03:00'
  T-084:
    estimate_min: 10.0
    started_at: '2026-11-11T23:51:16-03:00'
    spent_min: 4.6
    finished_at: '2026-11-11T23:55:53-03:00'
  T-085:
    estimate_min: 20.0
    spent_min: 23.7
    started_at: '2026-11-12T00:44:42-03:00'
    finished_at: '2026-11-12T01:08:22-03:00'
  T-086:
    estimate_min: 15.0
    spent_min: 0.0
    started_at: '2026-11-12T00:33:45-03:00'
    finished_at: '2026-11-12T00:33:45-03:00'
  T-090:
    estimate_min: 45.0
    started_at: '2026-11-12T00:02:50-03:00'
    spent_min: 0.0
    finished_at: '2026-11-12T00:02:51-03:00'
  T-087:
    started_at: '2026-11-12T00:03:21-03:00'
    spent_min: 1.8
    finished_at: '2026-11-12T00:05:06-03:00'
  T-088:
    started_at: '2026-11-12T00:05:07-03:00'
    spent_min: 0.7
    finished_at: '2026-11-12T00:05:49-03:00'
  T-089:
    started_at: '2026-11-12T00:05:51-03:00'
    spent_min: 1.5
    finished_at: '2026-11-12T00:07:20-03:00'
  T-091:
    started_at: '2026-11-12T00:08:13-03:00'
    finished_at: '2026-11-12T00:08:13-03:00'
    spent_min: 0.0
  T-092:
    started_at: '2026-11-12T00:08:14-03:00'
    spent_min: 29.9
    estimate_min: 25.0
    finished_at: '2026-11-12T00:38:10-03:00'
  T-093:
    estimate_min: 30.0
    started_at: '2026-11-12T00:30:55-03:00'
    spent_min: 0.0
    finished_at: '2026-11-12T00:30:56-03:00'
  T-094:
    estimate_min: 12.0
    started_at: '2026-11-12T00:39:05-03:00'
    spent_min: 0.1
    finished_at: '2026-11-12T00:39:12-03:00'
  T-095:
    estimate_min: 15.0
    started_at: '2026-11-12T00:39:47-03:00'
    spent_min: 8.6
    finished_at: '2026-11-12T00:48:23-03:00'
  T-096:
    estimate_min: 15.0
    started_at: '2026-11-12T00:52:14-03:00'
    spent_min: 5.3
    finished_at: '2026-11-12T00:57:35-03:00'
  T-097:
    estimate_min: 12.0
    started_at: '2026-11-12T00:59:26-03:00'
    spent_min: 8.9
    finished_at: '2026-11-12T01:08:19-03:00'
  T-098:
    estimate_min: 40.0
    started_at: '2026-11-13T00:31:41-03:00'
    spent_min: 3047.0
    finished_at: '2026-11-15T03:18:43-03:00'
  T-099:
    estimate_min: 40.0
    started_at: '2026-11-13T00:31:41-03:00'
    spent_min: 3047.1
    finished_at: '2026-11-15T03:18:44-03:00'
  T-100:
    estimate_min: 45.0
    spent_min: 178.2
    started_at: '2026-11-15T03:21:56-03:00'
    finished_at: '2026-11-15T06:20:09-03:00'
  T-101:
    estimate_min: 25.0
    spent_min: 5.1
    started_at: '2026-11-15T03:28:08-03:00'
    finished_at: '2026-11-15T03:33:12-03:00'
  T-102:
    estimate_min: 20.0
    spent_min: 2.7
    started_at: '2026-11-15T03:33:13-03:00'
    finished_at: '2026-11-15T03:35:57-03:00'
  T-103:
    estimate_min: 20.0
    spent_min: 3.6
    started_at: '2026-11-15T03:33:14-03:00'
    finished_at: '2026-11-15T03:36:51-03:00'
  T-104:
    estimate_min: 20.0
    spent_min: 2.3
    started_at: '2026-11-15T03:57:55-03:00'
    finished_at: '2026-11-15T04:00:15-03:00'
  T-105:
    estimate_min: 20.0
    spent_min: 1.5
    started_at: '2026-11-15T04:55:22-03:00'
    finished_at: '2026-11-15T04:56:53-03:00'
  T-106:
    estimate_min: 45.0
    started_at: '2026-11-15T03:36:53-03:00'
    spent_min: 37.8
    finished_at: '2026-11-15T04:14:43-03:00'
  T-107:
    estimate_min: 30.0
    started_at: '2026-11-15T03:47:24-03:00'
    spent_min: 27.3
    finished_at: '2026-11-15T04:14:44-03:00'
  T-108:
    estimate_min: 10.0
    started_at: '2026-11-15T04:02:19-03:00'
    spent_min: 0.0
    finished_at: '2026-11-15T04:02:20-03:00'
  T-109:
    estimate_min: 30.0
    started_at: '2026-11-15T04:02:22-03:00'
    spent_min: 12.4
    finished_at: '2026-11-15T04:14:45-03:00'
  T-110:
    estimate_min: 35.0
    started_at: '2026-11-15T04:06:59-03:00'
    spent_min: 29.6
    finished_at: '2026-11-15T04:36:34-03:00'
  T-111:
    estimate_min: 20.0
    started_at: '2026-11-15T04:10:19-03:00'
    spent_min: 1.1
    finished_at: '2026-11-15T04:11:26-03:00'
  T-112:
    estimate_min: 15.0
    started_at: '2026-11-15T04:11:28-03:00'
    spent_min: 3.0
    finished_at: '2026-11-15T04:14:30-03:00'
  T-113:
    estimate_min: 10.0
    started_at: '2026-11-15T04:19:00-03:00'
    spent_min: 0.8
    finished_at: '2026-11-15T04:19:47-03:00'
  T-114:
    estimate_min: 15.0
    started_at: '2026-11-15T04:37:21-03:00'
    spent_min: 2.9
    finished_at: '2026-11-15T04:40:12-03:00'
  T-115:
    estimate_min: 25.0
    started_at: '2026-11-15T04:42:04-03:00'
    spent_min: 13.3
    finished_at: '2026-11-15T04:55:21-03:00'
  T-120:
    estimate_min: 25.0
    started_at: '2026-11-15T04:56:25-03:00'
    spent_min: 7.3
    finished_at: '2026-11-15T05:03:43-03:00'
  T-116:
    estimate_min: 30.0
    started_at: '2026-11-15T04:56:54-03:00'
    spent_min: 7.3
    finished_at: '2026-11-15T05:04:15-03:00'
  T-117:
    estimate_min: 10.0
    started_at: '2026-11-15T05:05:04-03:00'
    spent_min: 0.0
    finished_at: '2026-11-15T05:05:06-03:00'
  T-118:
    estimate_min: 15.0
    started_at: '2026-11-15T05:05:43-03:00'
    spent_min: 0.8
    finished_at: '2026-11-15T05:06:34-03:00'
  T-119:
    estimate_min: 15.0
    started_at: '2026-11-15T05:07:22-03:00'
    spent_min: 3.6
    finished_at: '2026-11-15T05:10:59-03:00'
  T-121:
    estimate_min: 12.0
    started_at: '2026-11-15T05:13:11-03:00'
    spent_min: 0.0
    finished_at: '2026-11-15T05:13:13-03:00'
  T-122:
    estimate_min: 12.0
    started_at: '2026-11-15T05:13:50-03:00'
    spent_min: 5.2
    finished_at: '2026-11-15T05:19:03-03:00'
  T-123:
    estimate_min: 12.0
    started_at: '2026-11-15T05:19:17-03:00'
    spent_min: 0.8
    finished_at: '2026-11-15T05:20:05-03:00'
  T-124:
    estimate_min: 12.0
    started_at: '2026-11-15T05:33:46-03:00'
    spent_min: 0.6
    finished_at: '2026-11-15T05:34:23-03:00'
  T-125:
    estimate_min: 10.0
    started_at: '2026-11-15T05:37:29-03:00'
    spent_min: 1.9
    finished_at: '2026-11-15T05:39:25-03:00'
  T-126:
    estimate_min: 20.0
    started_at: '2026-11-15T05:41:30-03:00'
    spent_min: 36.5
    finished_at: '2026-11-15T06:18:01-03:00'
  T-127:
    estimate_min: 20.0
    started_at: '2026-11-15T05:44:10-03:00'
    spent_min: 11.8
    finished_at: '2026-11-15T05:55:57-03:00'
  T-128:
    estimate_min: 60.0
    started_at: '2026-11-15T12:24:53-03:00'
    spent_min: 3.2
    finished_at: '2026-11-15T12:28:05-03:00'
  T-129:
    estimate_min: 60.0
    spent_min: 29.0
    started_at: '2026-11-15T22:16:34-03:00'
    finished_at: '2026-11-15T22:45:32-03:00'
  T-130:
    estimate_min: 30.0
    spent_min: 13.8
    started_at: '2026-11-15T22:31:44-03:00'
    finished_at: '2026-11-15T22:45:33-03:00'
  T-131:
    estimate_min: 90.0
    spent_min: 12.4
    started_at: '2026-11-15T22:33:10-03:00'
    finished_at: '2026-11-15T22:45:34-03:00'
  T-132:
    estimate_min: 240.0
    spent_min: 20.9
    started_at: '2026-11-15T22:16:33-03:00'
    finished_at: '2026-11-15T22:37:26-03:00'
  T-133:
    estimate_min: 20.0
    spent_min: 18.7
    started_at: '2026-11-15T23:07:20-03:00'
    finished_at: '2026-11-15T23:26:00-03:00'
  T-134:
    estimate_min: 90.0
    spent_min: 16.8
    started_at: '2026-11-15T23:09:15-03:00'
    finished_at: '2026-11-15T23:26:01-03:00'
  T-135:
    estimate_min: 45.0
    spent_min: 18.7
    started_at: '2026-11-15T23:07:18-03:00'
    finished_at: '2026-11-15T23:26:02-03:00'
  T-136:
    estimate_min: 150.0
    spent_min: 154.6
    started_at: '2026-12-12T17:19:56-03:00'
    finished_at: '2026-12-12T19:54:33-03:00'
  T-137:
    estimate_min: 150.0
    spent_min: 57.3
    started_at: '2026-12-12T17:19:53-03:00'
    finished_at: '2026-12-12T18:17:10-03:00'
  T-138:
    estimate_min: 150.0
    spent_min: 62.9
    started_at: '2026-12-12T17:19:49-03:00'
    finished_at: '2026-12-12T18:22:44-03:00'
  T-139:
    estimate_min: 60.0
    spent_min: 128.8
    started_at: '2026-12-12T18:22:52-03:00'
    finished_at: '2026-12-12T20:31:37-03:00'
  T-140:
    estimate_min: 30.0
    spent_min: 35.1
    started_at: '2026-12-12T19:56:33-03:00'
    finished_at: '2026-12-12T20:31:37-03:00'
  T-141:
    estimate_min: 210.0
    started_at: '2026-12-13T02:23:21-03:00'
    spent_min: 42.6
    finished_at: '2026-12-13T03:05:59-03:00'
  T-142:
    estimate_min: 210.0
    started_at: '2026-12-13T02:23:24-03:00'
    spent_min: 25.2
    finished_at: '2026-12-13T02:48:39-03:00'
  T-143:
    estimate_min: 45.0
    spent_min: 0.0
    started_at: '2026-12-13T03:06:01-03:00'
    finished_at: '2026-12-13T03:06:01-03:00'
  T-144:
    estimate_min: 60.0
    spent_min: 0.0
    started_at: '2026-12-13T03:06:04-03:00'
    finished_at: '2026-12-13T03:06:04-03:00'
  T-145:
    started_at: '2026-12-13T02:49:16-03:00'
    spent_min: 9.8
    finished_at: '2026-12-13T02:59:05-03:00'
agents:
  orquestrador:
    spawned_at: '2026-11-10T23:49:29-03:00'
    alive_min: 46276.8
  ag-spec:
    spawned_at: '2026-11-10T23:51:53-03:00'
    alive_min: 26.6
    ended_at: '2026-11-11T00:18:26-03:00'
  ag-sim:
    spawned_at: '2026-11-10T23:52:06-03:00'
    alive_min: 6145.9
    ended_at: '2026-11-15T06:18:02-03:00'
  ag-ui:
    spawned_at: '2026-11-10T23:52:07-03:00'
    alive_min: 44.1
    ended_at: '2026-11-11T00:36:13-03:00'
  ag-calib:
    spawned_at: '2026-11-11T00:31:17-03:00'
    alive_min: 22.6
    ended_at: '2026-11-11T00:53:50-03:00'
  ag-paper:
    spawned_at: '2026-11-11T23:01:45-03:00'
    alive_min: 19.3
    ended_at: '2026-11-11T23:21:05-03:00'
  ag-nomes:
    spawned_at: '2026-11-11T23:31:59-03:00'
    alive_min: 14.3
    ended_at: '2026-11-11T23:46:19-03:00'
  ag-bot:
    spawned_at: '2026-11-15T22:15:06-03:00'
    alive_min: 71.0
    ended_at: '2026-11-15T23:26:03-03:00'
  ag-estrategista:
    spawned_at: '2026-11-15T22:15:07-03:00'
    alive_min: 38646.9
    ended_at: '2026-12-12T18:22:03-03:00'
  ag-painel:
    spawned_at: '2026-11-15T23:06:07-03:00'
    alive_min: 19.9
    ended_at: '2026-11-15T23:26:04-03:00'
  ag-ensaio:
    spawned_at: '2026-12-12T17:18:00-03:00'
    alive_min: 156.6
    ended_at: '2026-12-12T19:54:38-03:00'
  ag-llm:
    spawned_at: '2026-12-12T17:18:03-03:00'
    alive_min: 57.3
    ended_at: '2026-12-12T18:15:23-03:00'
  ag-momentum:
    spawned_at: '2026-12-13T02:23:32-03:00'
    alive_min: 42.6
    ended_at: '2026-12-13T03:06:07-03:00'
  ag-tendencia:
    spawned_at: '2026-12-13T02:23:34-03:00'
    alive_min: 35.6
    ended_at: '2026-12-13T02:59:09-03:00'
totals:
  estimate_min: 4227.0
  spent_min: 9348.7
```
<!-- DATA:END -->
