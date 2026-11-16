# UNIT-013 · Modo papel (paper trading) e view ao vivo no painel (E5)

- **Status:** Implemented (motor papel: T-061…T-064, ag-paper, 2026-11-11) · painel T-065/T-066 com o orquestrador
  (aprovada em 2026-11-11 pelo pedido do Micael: "Modo papel… view que mostra esses testes acontecendo… obrigatoriamente no painel com fluxo")
- **Épico:** E5 · **Prioridade:** 0 · **Tasks:** T-060…T-066 · E9: T-130, T-131, T-133…T-135 (D-405, D-502, D-210/D-019, D-021, D-020, D-022)
- **ADRs:** ADR-0013 (testes de trading só com mock), ADR-0003 (credenciais nunca lidas)
- **Arquitetura:** `arch.yaml#dev_tooling.devpanel`, `#strategies.profit_gain`

## Objetivo
Rodar o **motor real** (`python -m binance_trade_bot`, estratégia profit_gain) de ponta a ponta sem tocar na conta:
preços reais de endpoints **públicos** da Binance, ordens e saldo numa exchange **simulada**, e um **stub determinístico**
no lugar do Gemini. O painel de dev ganha uma view ao vivo (gráficos + fluxo de decisões) e um card de resumo.

## Escopo
- Ativação: variável de ambiente `PAPER=1` (ou `paper_mode=true` em `[profit_gain]`). Em papel o motor **não** usa as chaves do
  `user.cfg` para nada (cliente sem chaves), não abre user-data stream e não chama o Gemini (`PAPER_AI=stub`, padrão).
- Saldo virtual inicial: `PAPER_SALDO_USDT` (padrão **15**, D-405; era 11). Só vale ao **criar** a carteira (`data/paper/carteira.json`); com carteira existente o saldo salvo é recarregado. Valem as regras reais de saldo pequeno: `min_entry_balance` 5,1 e notional mínimo 5. Taxa 0,1% e slippage 0,05% por lado (mesmo mock da simulação).
- Diário em `data/paper/` (gitignored), contrato abaixo. Escrita atômica para `estado.json`; append para `.jsonl`.
- Contadores `funil` e `ciclos` valem só para o processo atual: zerados a cada início (D-502). Do `estado.json` anterior só o `ultimoScan` é recarregado; carteira, trades e eventos continuam persistidos.
- Entrada limit (D-210, só no papel): a compra vira ordem limit **−0,6%** do preço do sinal, válida **1 h**. Só preenche se o preço
  **atravessar** o limite em 0,05% (gatilho = limite × 0,9995, D-019); o fill sai no preço do limite. Sem fill na validade: expira.
- Veto de queda D1 (D-021, só no papel, T-134): com ≥ 70% das moedas abaixo da EMA de 336 h, não abre posição nova e sai da que estiver aberta;
  o sinal fica ligado por 24 h depois do último disparo.
- Carteira de 11 USDT (com ARB aberto) arquivada em `data/paper/arquivo-20261115/` (D-022); a próxima subida nasce com 15 USDT.
- Fora do escopo: mudar regras da estratégia; usar a IA real (fica para o shadow-mode da D-210/D-211).

## Contrato do diário (`data/paper/`)
```yaml
estado.json:            # reescrito a cada ciclo (atômico)
  modo: papel
  ia: stub                              # stub | gemini
  iniciadoEm: ISO-8601 local            # início do processo papel
  atualizadoEm: ISO-8601 local          # último ciclo (heartbeat)
  heartbeatEpoch: float
  pid: int
  saldoInicialUSDT: float
  usdt: float                           # saldo livre virtual
  equity: float                         # usdt + valor da posição a preço atual
  pnlPct: float                         # (equity / saldoInicial - 1) * 100
  trades: int
  ganhos: int
  perdas: int
  ciclos: int                           # scouts executados neste processo (D-502)
  posicao:                              # null quando sem posição
    moeda: str                          # ex.: SOL
    simbolo: str                        # ex.: SOLUSDT
    qtd: float
    precoCompra: float                  # fill médio simulado
    precoAtual: float
    alvo: float                         # ativação do trailing
    stop: float                         # preço do stop ATR
    disaster: float                     # preço do disaster stop
    pico: float                         # maior P/L % visto
    plPct: float
    desdeEpoch: float
  ultimoScan:                           # resumo do último ciclo
    epoch: float
    moedas: int                         # varridas
    candidatas: int                     # passaram no Porteiro (antes do regime)
    bloqueadasRegime: int               # barradas pelo gate SMA200
    enviadasIA: int
    aprovadasIA: int
    resultado: str                      # texto curto (ex.: "MERCADO VETADO", "COMPRA APROVADA: SOL")
  funil:                                # do processo atual, zerado a cada início (D-502)
    varridas: int
    candidatas: int
    bloqueadasRegime: int
    enviadasIA: int
    aprovadasIA: int
    compras: int
    vendas: int
  entradaLimit:                         # D-210/D-019; contagens acumuladas entre reinícios (relidas de entradas_limit.jsonl)
    colocadas: int
    preenchidas: int
    expiradas: int
    taxaPreenchimentoPct: float|null    # preenchidas / (preenchidas + expiradas) * 100; a pendente não conta
    tempoMedioAteFillSeg: float|null
    pendente:                           # null sem ordem aberta
      moeda: str
      precoSinal: float
      precoLimite: float
      qtd: float
      colocadaEpoch: float
      expiraEpoch: float
      bloqueadoUSDT: float              # USDT reservado pela ordem (continua contando no usdt/equity)
  vetoQueda:                            # D-021 (T-134); ausente nas versões anteriores
    ligado: bool                        # true = bloqueia entradas
    fracaoAbaixoEma: float|null         # 0–1, moedas abaixo da EMA de emaHoras
    moedasAvaliadas: int
    limiteFracao: 0.7
    emaHoras: 336
    esperaHoras: 24                     # ligado até 24 h depois do último disparo
    ativoAte: ISO-8601|null
    entradasVetadas: int
    saidasAntecipadas: int
    atualizadoEm: ISO-8601|null
eventos.jsonl:          # 1 linha por evento
  {hora: ISO, epoch: float, tipo: scan|candidata|regime|ia|compra|venda|limite|veto_queda|saida_queda|erro|inicio|fim,
   moeda: str|null, preco: float|null, detalhe: str (curto, ≤200),
   motivo: str|null (venda: trailing|stop_atr|disaster|forcada|swap), plPct: float|null}
  # limite = ordem limit colocada/preenchida/expirada; veto_queda e saida_queda chegam com a T-134
entradas_limit.jsonl:   # 1 linha por ordem limit colocada/preenchida/expirada (base da taxa de preenchimento)
  {hora: ISO, epoch: float, evento: colocada|preenchida|expirada, moeda: str, precoLimite: float, ...}
equity.jsonl:           # 1 linha por ciclo
  {epoch: float, equity: float, usdt: float, posicao: float}
precos.jsonl:           # 1 linha por ciclo com posição aberta (moeda monitorada)
  {epoch: float, moeda: str, preco: float, alvo: float, stop: float}
```

## Critérios de aceite
- [x] `PAPER=1 python -m binance_trade_bot` sobe, varre o mercado com dados públicos e grava o diário, sem ler credenciais nem chamar o Gemini.
- [x] Ordens só na exchange simulada; nenhuma chamada autenticada à Binance (teste com cliente que falha em qualquer endpoint privado).
- [x] Testes pytest do modo papel passam junto com a suíte (venv313).
- [ ] Painel: card "Modo papel" com botão para a view `/papel`; view com patrimônio, preço da posição com compra/venda/alvo/stop, fluxo de decisões com contagens e lista de eventos/trades, atualizando sozinha.
- [ ] Épico E5 aparece no fluxo do plano com as tasks.
- [x] View `/papel`: cards "Entrada limit" (taxa de preenchimento, contagens, ordem pendente) e "Veto de queda" (estado, amplitude
  contra o limite, prazo, contadores); eventos `limite`, `veto_queda` e `saida_queda` com rótulo em português. Sem `estado.json`
  ou sem as chaves novas a view continua de pé (T-135, D-020).

## Implementação (motor)
- Código: `binance_trade_bot/paper/` (`client.py`, `ai_stub.py`, `journal.py`, `runtime.py`, `README.md`).
- Ganchos: `config.py` (PAPER_MODE, STATE_DIR, PAPER_AI, PAPER_SALDO_USDT; zera as chaves em papel),
  `binance_api_manager.py` (PaperClient + NullStreamManager), `crypto_trading.py` (log/DB separados, injeção do stub,
  verificação fail-closed, diário), `profit_gain_strategy.py` (`_state_path`, `journal`/`_journal_event`,
  `AI_ANALYZER_FACTORY` — regras de decisão inalteradas).
- Testes: `tests/test_paper_client.py`, `tests/test_paper_journal.py` (rede bloqueada; ciclo completo da estratégia real
  validando o contrato do diário).
