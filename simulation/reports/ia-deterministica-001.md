# IA determinística 001 — checklist fechado + regra de código (T-137)

## Resumo para o Micael

**O que era aleatório.** O Gemini recebia o lote e respondia "compre a moeda X com N% de confiança". Ninguém fixava a temperatura, a semente ou o formato da resposta. Por isso o mesmo lote podia dar ADA 91% numa chamada e NENHUMA 85% na seguinte. Como a compra dependia de um número que o próprio modelo inventava (≥ 90 na entrada e ≥ 95 no Tribunal), quem decidia na prática era o sorteio interno do modelo.

**O que ficou fixo.**
1. **Configuração da chamada.** `temperature=0`, `top_k=1` (sem `top_p`: removido pelo orquestrador por ser redundante e nunca testado), um candidato, `seed=42`, thinking desligado (`thinking_budget=0`), limite fixo de tokens e timeout de 60 s.
2. **Formato da resposta.** Um schema obriga o modelo a responder só com as moedas do lote e só com SIM, NAO ou INCONCLUSIVO, mais um código de motivo de uma lista fechada.
3. **Entrada.** Antes de ir ao modelo, o lote é padronizado: moedas em ordem alfabética, chaves ordenadas, números arredondados e nenhum horário. O mesmo mercado gera sempre o mesmo texto e a mesma impressão digital (hash).
4. **Decisão.** O modelo **não escolhe mais moeda nem dá confiança**. Ele só responde um checklist de 7 perguntas por moeda, e **o código decide** por uma regra fixa. A "confiança" que a estratégia lê agora sai da pontuação da regra.
5. **Repetição.** A mesma entrada devolve o mesmo veredito por 15 min (cache por hash), sem chamar o modelo de novo.
6. **Resposta estranha não compra.** JSON quebrado, moeda fora do lote, campo faltando, valor desconhecido, markdown em volta, timeout ou erro 503 dão sempre NEGAR (NENHUMA/HOLD/ERROR_503) com o motivo registrado.

**O que continua dependendo do modelo.**
- As 7 respostas SIM/NAO/INCONCLUSIVO. Cinco delas o código confere contra o dado (ver "guarda" abaixo), então o modelo só pode *negar* nelas. Duas são leitura de gráfico de verdade: "fundo em exaustão" e "sem faca caindo".
- A semente (`seed`) **não garante saída idêntica bit a bit no Gemini**. O Google documenta a semente como "melhor esforço": mudança de hardware ou de versão do modelo no servidor ainda pode alterar uma resposta. O cache e a regra de código existem para isso: para o mesmo checklist, a decisão é sempre a mesma.
- O nome `gemini-2.5-flash` é o alias estável que o Google mantém. O Google pode atualizar o modelo por trás dele, e isso pode mudar as respostas.

**Efeito medido nos testes.** A mesma entrada com 100 respostas textualmente diferentes, mas equivalentes (ordem de chaves, ordem das moedas, espaços, indentação), deu **100 decisões idênticas em 100**. Antes, a decisão dependia do número livre de confiança, sem nenhuma garantia.

---

## 1. Auditoria

### 1.1 Onde a IA entra em cada decisão

| Decisão | Onde (profit_gain_strategy.py) | Chamada | Como o veredito é usado |
|---|---|---|---|
| Entrada (compra) | ~l.1620 | `ai_agent.analyze_batch(ai_batch_payload)` | Compra se `winning_coin != "NENHUMA"` e `final_confidence >= ai_min_confidence_entry` (90). `ERROR_503` → nova tentativa em `ai_503_retry_seconds`. Veto → cooldown da regra de ouro. |
| Tribunal de swap (vende a perdedora e compra outra) | ~l.1530 | `ai_agent.analyze_swap(swap_payload, moeda_atual, queda, horas)` | Faz o swap se `winning_coin not in ["HOLD","NENHUMA"]` e `final_confidence >= ai_min_confidence_swap` (95). `ERROR_503` → nova tentativa. |
| Venda por stop/trailing/alvo | `_evaluate_open_position` | — | **A IA não participa.** É só regra de código. |
| Porteiro (filtro antes da IA) | ~l.1400–1440 | — | Só código: Bollinger, volume, EMA21, queda ATR e regime SMA200. A IA só vê quem passou nele. |

Resumo: a IA decide **duas permissões de compra** (a entrada e o swap, que também vende). Nenhuma venda de proteção depende dela.

### 1.2 O que era não determinístico

1. A config da chamada só tinha `response_mime_type`, então temperatura, top_p, top_k e thinking ficavam no padrão do Gemini (amostragem aleatória).
2. Não havia `seed` nem `response_schema`: o modelo podia devolver qualquer ticker, qualquer formato ou texto em volta.
3. O thinking do 2.5-flash estava ligado no padrão, com orçamento variável, e o raciocínio interno muda a cada chamada.
4. A decisão vinha de um número livre (`final_confidence`) que o modelo inventava, sem critério verificável.
5. A ordem das moedas e dos campos no prompt seguia a ordem da mineração, e os floats iam em precisão total. Uma variação de 1e-9 no preço já mudava o prompt.
6. No Tribunal, a queda e as horas presas (valores contínuos) entravam no prompt, então dois Tribunais nunca tinham o mesmo texto.
7. Não havia cache: a mesma situação podia dar respostas diferentes em ciclos seguidos.

### 1.3 O que a IA decidia que poderia ser regra de código

| Passo do prompt antigo | Dado usado | Já é booleano no dossiê? | Situação agora |
|---|---|---|---|
| PASSO 2: Bollinger "15m + 1H" | `bollinger_touch_timeframe` | Sim (string fixa) | Critério `bollinger_duplo` com **guarda de código** |
| PASSO 3: MACD 1h virando | `macd_1h_shifting_up` | Sim | `macd_1h_virando` com guarda |
| PASSO 3: MACD 15m acelerando | `macd_histogram_15m_positive` | Sim | `macd_15m_acelerando` com guarda |
| PASSO 3: defesa compradora | `bottom_rejection_1h` | Sim | `rejeicao_de_fundo` com guarda |
| Gatilho: candle 1h comprador | `bullish_1h_candle` | Sim | `candle_1h_comprador` com guarda |
| PASSO 1: fundo lateral × derretendo | `price_action_1h_last_12` | Não | `fundo_em_exaustao`: julgamento do modelo |
| REGRA 2: faca caindo | `price_action_1h_last_12` | Não | `sem_faca_caindo`: julgamento do modelo |
| PASSO 4: "escolha a mais explosiva" | — | — | **Removido do modelo.** É a regra de código abaixo. |

Cinco dos sete critérios são leitura direta de campo que o código já calcula. Dois poderiam virar regra de código, por exemplo "a última mínima não é menor que as duas anteriores" e "três mínimas e fechamentos descendentes com queda crescente". O `OfflineChecklistClient` já faz exatamente isso, para o ensaio. A recomendação é medir no ensaio se o modelo acrescenta algo nesses dois critérios antes de tirá-lo de vez.

---

## 2. Configuração determinística (SDK `google-genai`)

Conferido em `types.GenerateContentConfig` nas versões instaladas: **2.3.0** (venv313, Python 3.13) e **3.1.0** (`.venv`, Python 3.14). As duas aceitam os mesmos campos.

| Parâmetro | Valor | Aceito pelo SDK? | Observação |
|---|---|---|---|
| `temperature` | 0.0 | sim | |
| `top_k` | 1 | sim | o SDK guarda como float (1.0) |
| `top_p` | (não enviado) | — | removido pelo orquestrador: redundante com temperature 0 + top_k 1 e nunca testado na API real; o teste confere `top_p is None` |
| `candidate_count` | 1 | sim | |
| `seed` | 42 (configurável) | sim | melhor esforço no Gemini; não garante bit a bit |
| `max_output_tokens` | 8192 | sim | fixo; resposta truncada vira JSON quebrado → NEGAR |
| `thinking_config` | `thinking_budget=0`, `include_thoughts=False` | sim (`ThinkingConfig`: `include_thoughts`, `thinking_budget`, `thinking_level`) | 0 desliga o thinking no 2.5-flash (o 2.5-pro não aceita 0) |
| `response_mime_type` | `application/json` | sim | |
| `response_schema` | `types.Schema` com `enum`, `required`, `property_ordering`, `min_items`/`max_items` | sim | validado com `types.Schema.model_validate` |
| `http_options.timeout` | 60000 ms (configurável) | sim (`HttpOptions.timeout`) | |
| `response_json_schema` | não usado | existe | alternativa ao `response_schema`; não precisa |
| `presence_penalty` / `frequency_penalty` | não usados | existem | irrelevantes com top_k=1 |

**Não há no SDK:** fixar o snapshot do modelo além do nome (`gemini-2.5-flash`) nem garantir saída idêntica entre chamadas. Por isso existem a regra de código e o cache.

Modelo e versão do prompt são constantes registradas em `decision_gate.py`: `MODEL_NAME="gemini-2.5-flash"`, `PROMPT_VERSION="checklist-v1"` e `COMPAT_PROMPT_VERSION="legado-confianca-v1"`. Os três entram no hash e no `audit` de cada veredito.

---

## 3. Entrada canônica e hash

`decision_gate.canonicalize_batch`:
- **Campos:** só os que o modelo já via. Ficam fora `suggested_atr_stop_loss`, `volume_24h_usdt`, timestamps e qualquer campo extra.
- **Ordem:** moedas em ordem alfabética, sem duplicatas e em maiúsculas. Chaves ordenadas no JSON (`sort_keys`, separadores fixos).
- **Percentuais e RSI:** viram número com 2 casas (`"-2.50%"` → `-2.5`). O `-0.0` é normalizado para `0.0`.
- **Preços e velas:** 6 algarismos significativos.
- **Booleanos:** só `True` literal ou a string "true"/"1" contam como verdadeiro.
- **Bollinger:** normalizado para `"15m"`, `"1H"`, `"15m + 1H"` ou `"Nenhuma"`, em qualquer ordem de entrada.
- **Prompt:** nenhum horário. No modo determinístico, o swap não leva moeda atual, queda nem horas, porque o checklist avalia cada candidata isoladamente.

Hash: `sha256(json canônico de {lote, contexto do swap só no compat, modo, decision_mode, modelo, versão do prompt, config de geração})`. O timeout não entra, porque não muda a saída.

---

## 4. Regra de decisão

O modelo responde, **por moeda**, os 7 critérios abaixo com `status` ∈ {SIM, NAO, INCONCLUSIVO} e `motivo` ∈ a lista fixa.

### 4.1 Critérios

| # | Critério | Origem no prompt antigo | Peso | Guarda de código (o SIM só vale se o campo confirmar) |
|---|---|---|---|---|
| 1 | `fundo_em_exaustao` | PASSO 1 | 3 | — (julgamento do price action) |
| 2 | `sem_faca_caindo` | REGRA 2 | 3 | — (julgamento do price action) |
| 3 | `bollinger_duplo` | PASSO 2 | 2 | `bollinger_touch_timeframe == "15m + 1H"` |
| 4 | `macd_1h_virando` | PASSO 3 | 2 | `macd_1h_shifting_up` |
| 5 | `macd_15m_acelerando` | PASSO 3 | 1 | `macd_histogram_15m_positive` |
| 6 | `rejeicao_de_fundo` | PASSO 3 | 2 | `bottom_rejection_1h` |
| 7 | `candle_1h_comprador` | PASSO 3 | 1 | `bullish_1h_candle` |

A pontuação máxima é 14. Só SIM soma pontos; NAO e INCONCLUSIVO valem 0. A guarda **só rebaixa**: SIM com o campo em False vira NAO e fica registrado em `rebaixados_pela_guarda`. Ela nunca promove um NAO do modelo a SIM.

Motivos permitidos: `CAMPO_CONFIRMA`, `CAMPO_NEGA`, `CONSOLIDACAO_LATERAL`, `ABSORCAO_COM_PAVIO`, `MINIMAS_DESCENDENTES`, `QUEDA_ACELERANDO`, `QUEDA_DESACELERANDO`, `TOQUE_15M_E_1H`, `TOQUE_UM_TEMPO`, `SINAL_AMBIGUO`, `DADO_AUSENTE`.

### 4.2 Permissão, vencedora e confiança

| | Entrada (`analyze_batch`) | Tribunal (`analyze_swap`), mais duro |
|---|---|---|
| Obrigatórios em SIM | `fundo_em_exaustao`, `sem_faca_caindo` | `fundo_em_exaustao`, `sem_faca_caindo`, `macd_1h_virando`, `bollinger_duplo` |
| Grupo "ao menos um SIM" | momentum: `macd_1h_virando` ou `macd_15m_acelerando` | — |
| Menor pontuação permitida | 7 | 10 |
| `final_confidence` se PERMITIR | `90 + (10 × (pontos − 7)) // 7` → 90..100 | `95 + (5 × (pontos − 10)) // 4` → 95..100 |
| Se NEGAR | `NENHUMA`, 0 | `HOLD`, 0 |

- **PERMITIR** uma moeda ⇔ todos os obrigatórios em SIM, depois da guarda, e o grupo de momentum atendido.
- **Vencedora:** maior pontuação entre as permitidas; no empate, a primeira em ordem alfabética.
- **Compatibilidade:** com os limiares padrão (90 e 95), "a estratégia compra" ⇔ `permission == "PERMITIR"`, o que é verificado em teste. Se o Micael subir `ai_min_confidence_entry` no `[profit_gain]`, a estratégia passa a exigir pontuação maior, e de forma determinística: por exemplo, 95 exige 11 pontos ou mais.

### 4.3 Formato da saída (compatível com a estratégia)

```
winning_coin      str   moeda do lote | NENHUMA | HOLD | ERROR_503
final_confidence  int   0..100 (derivada da regra; 0 em todo veto)
decision_summary  str   1ª linha = manchete ("PERMITIR ADA pela regra ..."); depois uma linha por moeda
permission        str   PERMITIR | NEGAR                    (novo, só informativo)
reason_code       str   REGRA_PERMITIU | NENHUMA_PASSOU_NOS_OBRIGATORIOS | RESPOSTA_FORA_DO_SCHEMA |
                        ERRO_DE_COMUNICACAO | CLIENTE_AUSENTE | LOTE_VAZIO | COMPAT_CONFIANCA_DO_MODELO
audit             dict  input_hash, model, prompt_version, decision_mode, mode, seed, cache_hit, rows (por moeda)
```
A estratégia lê só os três primeiros campos, via `.get`. Os novos não mudam nada nela.

---

## 5. Fail-closed

| Situação | Resultado | `reason_code` |
|---|---|---|
| Timeout, 503 ou qualquer exceção do cliente | `ERROR_503`, 0 (a estratégia tenta de novo em `ai_503_retry_seconds`, como antes) | `ERRO_DE_COMUNICACAO` |
| Sem cliente (sem chave) | `ERROR_503`, 0 | `CLIENTE_AUSENTE` |
| Texto vazio ou `None`, JSON quebrado, markdown em volta, raiz que não é objeto, chave extra ou faltando, moeda fora do lote, moeda repetida, moeda do lote sem avaliação, status ou motivo fora do enum | `NENHUMA` (entrada) ou `HOLD` (swap), 0, com o detalhe no resumo e um `warning` no log | `RESPOSTA_FORA_DO_SCHEMA` |
| Lote vazio | `NENHUMA`/`HOLD` sem chamar o modelo | `LOTE_VAZIO` |

Falhas **não vão para o cache**: a próxima chamada tenta de novo.

## 6. Cache por hash

`VerdictCache` guarda o veredito por `input_hash` durante `cache_ttl_seconds` (padrão 900; 0 desliga), com no máximo 256 entradas e relógio injetável. Cada leitura devolve uma cópia profunda. No mercado real, o acerto do cache deve ser **raro**: basta o preço mexer no 6º algarismo significativo ou a vela mudar para o hash mudar. O ganho real é a reprodutibilidade em ensaio e replay, e evitar duas chamadas no mesmo ciclo com o mesmo lote.

## 7. Modo de compatibilidade

`decision_mode="compat"` (ou `[ai_gate] decision_mode = compat`) usa o **prompt antigo** (o modelo escolhe moeda e confiança) com a mesma config determinística, a entrada canônica, o schema com `winning_coin` ∈ lote + `NENHUMA` (+ `HOLD` no swap) e o cache. A saída continua passando por `normalize_verdict`. JSON quebrado continua dando `ERROR_503`, como antes. O padrão é `deterministico`.

## 8. Configuração (`user.cfg`, seção opcional `[ai_gate]`)

`decision_mode` (`deterministico` | `compat`), `seed` (42), `cache_ttl_seconds` (900) e `request_timeout_seconds` (60). Os exemplos comentados estão no fim do `user.cfg.exemple`. A seção só é lida quando o analisador cria o cliente real. Com cliente injetado, nenhum arquivo é lido.

## 9. Testes (`tests/test_ai_deterministic.py`, 53 testes, todos offline)

| Bloco | O que prova |
|---|---|
| Config enviada | temperature 0, top_k 1, top_p ausente, 1 candidato, seed, thinking 0, timeout, schema com enum das moedas ordenadas e dos status; modelo registrado; seed configurável; schema do compat com sentinelas |
| Entrada canônica | 20 permutações aleatórias de moedas e de chaves → mesmo prompt e mesmo hash; ruído abaixo da precisão, campos extras, timestamp e ordem do Bollinger não mudam o hash; seed, modo, decision_mode e dado relevante mudam o hash; no swap determinístico, o contexto fica fora do prompt |
| Regra | mesmo checklist → mesma decisão; desempate por pontuação e depois alfabético; obrigatório INCONCLUSIVO → NEGAR; grupo de momentum; guarda rebaixa SIM contra o campo; confiança derivada ≥ limiares padrão; swap mais duro que a entrada |
| Fail-closed | 13 respostas inválidas (lixo, vazio, None, markdown, raiz, chave extra, moeda fora do lote, moeda faltando, repetida, status inválido, motivo inválido, critério extra, item mal formado) → NEGAR; swap → HOLD; timeout e 503 → ERROR_503; sem cliente; lote vazio |
| Cache | acerto sem nova chamada; expira no TTL; TTL 0 desliga; falhas não entram; cópias isoladas |
| Compat | contrato legado (ticker sujo normalizado, confiança do modelo), JSON quebrado → ERROR_503, alucinação no swap → HOLD, modo desconhecido → determinístico |
| Contrato com a estratégia | 2 modos × 5 respostas × entrada/swap: tipos, faixa, sentinela com 0 e "estratégia compra ⇔ PERMITIR"; `AI_ANALYZER_FACTORY` plugado numa `Strategy` real (fixture `make_strategy`) |
| Bônus | **100 variações textuais equivalentes → 1 decisão única** (ADA, 13/14, PERMITIR) |
| Cliente offline | `OfflineChecklistClient` respeita o schema e é reprodutível (5 execuções iguais; faca caindo negada) |

Suíte completa: **254 passed** (201 antes + 53 novos); com os 4 testes do ensaio, **258 passed**.

## 10. Riscos e pendências

1. **`thinking_budget=0` não foi testado contra a API real**, porque a regra proíbe rede. Se a API rejeitar o valor com 400, toda chamada vira `ERROR_503` e o bot **não compra** (fail-closed, mas parado). Na primeira execução real, conferir no log `Erro na IA:`. Os valores são constantes em `decision_gate.py`.
2. **O schema estrito pode negar mais.** Se o modelo errar o formato com frequência (por exemplo, truncar com lote grande, cerca de 7×30 campos), a taxa de NEGAR sobe. O limite de 8192 tokens cobre lotes de dezenas de moedas, mas isso não foi medido.
3. **A regra é mais conservadora que o prompt antigo em alguns casos** e mais permissiva em outros: qualquer moeda com fundo + sem faca + algum momentum passa com confiança ≥ 90. Antes, o modelo podia negar tudo por "intuição". **É preciso medir no ensaio** (compat × determinístico) a taxa de entradas e o resultado.
4. **O seed é melhor esforço:** a mesma entrada pode, raramente, dar checklists diferentes entre chamadas fora do TTL do cache.
5. **Texto fixo na estratégia (fora do meu escopo, cosmético).** O relatório do Tribunal recusado diz "Nenhuma moeda com 95%+ de chance", e o rótulo do histórico é `SWAP_IA_95%`. Continuam corretos com os limiares padrão.

### Gancho sugerido na estratégia (não aplicado)

Para o diário e o devpanel registrarem a auditoria, bastaria repassar o hash e o motivo no `on_ai` (as linhas ~1540 e ~1631), por exemplo `ai_agent_analysis.get("audit", {}).get("input_hash")` e `ai_agent_analysis.get("reason_code")`. Nenhuma mudança de lógica: a decisão já sai idêntica com os campos atuais.
