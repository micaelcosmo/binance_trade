"""Monta o estado.json do painel de desenvolvimento.

Fontes (cada uma isolada em try/except; falha vira {"erro": "..."}):
- .spec/STATUS.md e .spec/TEMPO.md (bloco YAML do track.py): épicos → fases, tasks → units,
  agentes, decisões abertas → pendências, próxima interação e links;
- .spec/units/UNIT-*.md: status da spec de cada épico; .spec/adr/ADR-*.md: decisões;
- git, disco (C:/D:), versão do Python;
- bot: web app em 127.0.0.1:5000, bot_status.json (heartbeat do motor), profit_gain_state.json;
- devpanel/atividade.jsonl (hook do Claude Code) → feed "Agora", "rodando" e "tarefa";
- devpanel/testes.json (python devpanel/rodar_testes.py) e simulation/reports/ → card "Testes".

Nunca lê user.cfg/.env. Só copia campos conhecidos.

    python devpanel/coletor.py --uma-vez   # imprime o estado e sai
"""
from __future__ import annotations

import datetime as dt
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import track  # noqa: E402

ROOT = track.ROOT
DEVPANEL = os.path.join(ROOT, "devpanel")
SPEC = track.SPEC
ATIVIDADE = os.path.join(DEVPANEL, "atividade.jsonl")
PAPEL_DIR = os.environ.get("PAINEL_PAPEL_DIR") or os.path.join(ROOT, "data", "paper")
PAPEL_PARADO_S = 300
APROVADOR_DIR = os.path.join(ROOT, "data", "aprovador")   # sem ciclo há mais que isso: processo papel parado
TESTES = os.path.join(DEVPANEL, "testes.json")
WEBAPP_URL = os.environ.get("PAINEL_WEBAPP_URL", "http://127.0.0.1:5000/")
SEM_JANELA = getattr(subprocess, "CREATE_NO_WINDOW", 0)

ATIVIDADE_N = 25
ATIVIDADE_BYTES = 64 * 1024
FOLGA_DA_MESMA_LEVA_S = 3
LIMITE_PRIMEIRO_PLANO_S = 15 * 60
LIMITE_SEGUNDO_PLANO_S = 60 * 60
EVENTOS_QUE_FECHAM = ("PreToolUse", "Stop", "SubagentStop", "Tarefa")
MOTOR_PARADO_S = 180
MOTOR_DESLIGADO_S = 24 * 3600   # sem sinal há mais de 1 dia: bot desligado, dados são históricos

TASK_ESTADO = {"todo": "pendente", "doing": "andamento", "done": "concluida", "blocked": "bloqueada",
               "review": "aguardando", "cancelled": "concluida"}
AGENTE_ESTADO = {"active": "ativo", "waiting": "ativo", "idle": "previsto", "done": "entregue",
                 "killed": "encerrado", "error": "encerrado"}
SPEC_ESTADO = {"DRAFT": "pendente", "APPROVED": "aguardando", "IMPLEMENTED": "concluida", "VERIFIED": "concluida"}
ADR_STATUS = {"accepted": "aceita", "proposed": "proposta", "deferred": "adiada", "rejected": "rejeitada",
              "superseded": "substituida"}


def iso_local(epoch: float) -> str:
    return dt.datetime.fromtimestamp(epoch).astimezone().isoformat(timespec="seconds")


def epoch_de(iso) -> float | None:
    parsed_time = track.parse_ts(iso)
    return parsed_time.timestamp() if parsed_time else None


def seguro(function):
    try:
        return function()
    except Exception as error:  # o painel nunca cai por causa de uma fonte
        return {"erro": f"{type(error).__name__}: {str(error)[:120]}"}


def rel(path: str) -> str:
    return os.path.relpath(path, SPEC).replace("\\", "/")


# ------------------------------------------------------------------ .spec
def _cabecalho_md(path: str) -> dict:
    """Lê as linhas '- **Chave:** valor' do topo de um ADR/UNIT."""
    cabecalho, titulo = {}, None
    with open(path, encoding="utf-8") as arquivo:
        for numero_linha, linha in enumerate(arquivo):
            if numero_linha > 25:
                break
            if titulo is None and linha.startswith("# "):
                titulo = linha[2:].strip()
            casamento = re.match(r"^-\s+\*\*([^*:]+):\*\*\s*(.+)$", linha.strip())
            if casamento:
                cabecalho[casamento.group(1).strip().lower()] = casamento.group(2).strip()
    cabecalho["_titulo"] = titulo or os.path.basename(path)
    return cabecalho


def _units_por_epico() -> dict:
    """{E2: ('units/UNIT-010-....md', 'IMPLEMENTED')} a partir dos cabeçalhos das UNITs."""
    mapa = {}
    for path in sorted(glob.glob(os.path.join(SPEC, "units", "UNIT-*.md"))):
        cabecalho = _cabecalho_md(path)
        casamento_epico = re.search(r"\bE(\d+)\b", cabecalho.get("épico", "") or cabecalho.get("epico", ""))
        if not casamento_epico:
            continue
        status = ((cabecalho.get("status", "") or "").split()[0].strip("*,.;")
                  if cabecalho.get("status") else "")
        mapa.setdefault(f"E{casamento_epico.group(1)}", (rel(path), status.upper() or None))
    return mapa


def _unit_specs() -> list:
    """Todas as UNITs de .spec/units/ com status, épico e prioridade (tile e card "UNITs")."""
    specs = []
    for path in sorted(glob.glob(os.path.join(SPEC, "units", "UNIT-*.md"))):
        cabecalho = _cabecalho_md(path)
        bruto = cabecalho.get("status", "") or ""
        palavra = bruto.split()[0].strip("*,.;") if bruto else ""
        detalhe = bruto[len(palavra):].strip(" —-()") if palavra else ""
        casamento_epico = re.search(r"\bE\d+\b", cabecalho.get("épico", "") or cabecalho.get("epico", "") or "")
        specs.append({
            "id": os.path.basename(path)[:8], "titulo": re.sub(r"^UNIT-\d+\s*[·—:-]\s*", "", cabecalho["_titulo"]),
            "status": palavra.upper() or "SEM STATUS", "detalhe": detalhe[:200] or None,
            "epico": casamento_epico.group(0) if casamento_epico else None, "arquivo": rel(path),
        })
    return specs


def _adrs() -> list:
    adrs = []
    for path in sorted(glob.glob(os.path.join(SPEC, "adr", "ADR-*.md"))):
        cabecalho = _cabecalho_md(path)
        palavras_status = (cabecalho.get("status", "") or "").split()
        status_adr = palavras_status[0].strip("*,.;").lower() if palavras_status else "proposed"
        titulo = re.sub(r"^ADR-\d+\s*[—·:-]\s*", "", cabecalho["_titulo"])
        casamento_data = re.search(r"\d{4}-\d{2}-\d{2}", cabecalho.get("data", "") or cabecalho.get("status", ""))
        adrs.append({
            "id": os.path.basename(path)[:8], "titulo": titulo, "status": ADR_STATUS.get(status_adr, status_adr),
            "arquivo": rel(path), "data": casamento_data.group(0) if casamento_data else None,
            "afeta": [], "resumo": None,
        })
    return adrs


def coletar_spec() -> dict:
    dados_status, dados_tempo = track.load()
    unit_do_epico = _units_por_epico()
    fases = [{"id": epico["id"], "titulo": epico.get("title", epico["id"]), "objetivo": epico.get("note")}
             for epico in sorted(dados_status["epics"],
                                 key=lambda epico_ordem: (epico_ordem.get("priority", 9), epico_ordem["id"]))]
    units = []
    for task in dados_status["tasks"]:
        registro = dados_tempo["tasks"].get(task["id"], {})
        steps = task.get("steps", [])
        feitos = sum(1 for step in steps if step.get("done"))
        step_atual = next((step["name"] for step in steps if step.get("doing") and not step.get("done")), None)
        spec_path, spec_status = unit_do_epico.get(task.get("epic"), (None, None))
        estimativa = registro.get("estimate_min")
        nota = task.get("note") or ""
        if steps:
            nota = (f"steps {feitos}/{len(steps)}" + (f" · agora: {step_atual}" if step_atual else "")
                    + (f" · {nota}" if nota else ""))
        units.append({
            "id": task["id"], "titulo": task.get("title", task["id"]), "fase": task.get("epic"),
            "estado": TASK_ESTADO.get(task.get("status"), "pendente"), "quem": task.get("agent"),
            "spec": spec_path, "specStatus": spec_status,
            "previsto": f"{int(estimativa)} min" if estimativa else None, "depends_on": [],
            "arquivos": [task["deliverable"]] if task.get("deliverable") else [], "nota": nota,
            "entregue_em": (registro.get("finished_at") or "")[:10] or None,
            "steps": [{"nome": step["name"], "feito": bool(step.get("done")), "agora": bool(step.get("doing"))}
                      for step in steps],
            "gastoMin": (track.minutes_between(registro["started_at"], registro.get("finished_at"))
                         if registro.get("started_at") else None),
        })
    agentes = []
    for agente in dados_status["agents"]:
        registro = dados_tempo["agents"].get(agente["id"], {})
        cuida_de = [unit["id"] for unit in units if unit.get("quem") == agente["id"]]
        agentes.append({
            "id": agente["id"], "papel": agente.get("role") or agente.get("name"),
            "fixo": agente.get("kind") == "orchestrator", "paralelo": agente.get("kind") != "orchestrator",
            "estado": AGENTE_ESTADO.get(agente.get("status"), "previsto"), "cuida_de": cuida_de,
            "desde": (registro.get("spawned_at") or "")[:16].replace("T", " ") or None,
            "nota": (f"{agente.get('task')}: {agente['step']}" if agente.get("step") else None),
        })
    # orquestrador primeiro (a raia de agentes liga a partir dele)
    agentes.sort(key=lambda agente_ordem: 0 if agente_ordem["id"] == "orquestrador" else 1)
    pendencias = [{"id": decisao["id"], "texto": decisao.get("question"), "quem": "Micael",
                   "estado": "fechada" if decisao.get("status") == "answered" else "aberta",
                   "recomendacao": decisao.get("recommendation"), "bloqueante": bool(decisao.get("blocking")),
                   "opcoes": decisao.get("options") or []}
                  for decisao in dados_status["decisions"]]
    # UNITs sem task viram uma faixa própria no fluxo (cor pelo status da spec);
    # ficam fora do progresso e da tabela, que contam só tasks
    specs = _unit_specs()
    epicos_com_task = {unit["fase"] for unit in units}
    backlog = [{
        "id": spec["id"], "titulo": spec["titulo"], "fase": "UN", "kind": "spec",
        "estado": SPEC_ESTADO.get(spec["status"], "pendente"), "quem": spec.get("epico") or "sem épico",
        "spec": spec["arquivo"], "specStatus": spec["status"], "previsto": None, "depends_on": [], "arquivos": [],
        "nota": spec.get("detalhe"), "entregue_em": None, "steps": [], "gastoMin": None,
    } for spec in specs if spec.get("epico") not in epicos_com_task]
    backlog_fase = {"id": "UN", "titulo": "UNITs sem task", "objetivo": "specs anteriores e backlog; cor = status da spec"}
    links = [link for link in dados_status.get("links", [])
             if str(link.get("url", "")).lower().startswith(("http://", "https://"))]
    projeto = dados_status["project"]
    status_mtime = os.path.getmtime(track.STATUS_MD)
    arch_mtime = os.path.getmtime(os.path.join(SPEC, "arch.yaml"))
    return {
        "projeto": {"nome": projeto.get("name", "binance_trade"), "branch": projeto.get("branch"),
                    "versao": projeto.get("version"), "atualizado": (dados_status.get("updated_at") or "")[:10],
                    "objetivo": projeto.get("goal"), "sessaoInicio": projeto.get("session_started_at"),
                    "sessaoPrazo": projeto.get("session_deadline")},
        "proximaInteracao": dados_status.get("proxima") or {},
        "fases": fases, "units": units, "unitSpecs": specs, "backlog": backlog, "backlogFase": backlog_fase,
        "adrs": _adrs(), "agentes": agentes, "pendencias": pendencias,
        "links": links[:20], "linksRecusados": len(dados_status.get("links", [])) - len(links),
        "statusMtimeEpoch": round(status_mtime, 3), "archMtimeEpoch": round(arch_mtime, 3),
        "archIso": iso_local(arch_mtime),
        "tempo": dados_tempo.get("totals", {}),
    }


# ------------------------------------------------------------------ git / disco
def _git(*args) -> str:
    resultado = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                               timeout=8, creationflags=SEM_JANELA)
    if resultado.returncode != 0:
        raise RuntimeError(resultado.stderr.strip()[:100] or f"git {args[0]} falhou")
    return resultado.stdout.strip()


def coletar_git() -> dict:
    hash_commit, assunto, quando = _git("log", "-1", "--pretty=format:%h%x1f%s%x1f%cI").split("\x1f")
    try:
        upstream = _git("rev-parse", "--abbrev-ref", "@{u}")
        behind, ahead = (int(contagem) for contagem in
                         _git("rev-list", "--left-right", "--count", "@{u}...HEAD").split())
    except RuntimeError:
        upstream, ahead, behind = None, 0, 0
    linhas = [linha for linha in _git("status", "--porcelain").splitlines() if linha.strip()]
    try:
        tag = _git("describe", "--tags", "--abbrev=0")
    except RuntimeError:
        tag = None
    try:
        descricao = _git("describe", "--tags", "--always")
    except RuntimeError:
        descricao = None
    return {
        "branch": _git("rev-parse", "--abbrev-ref", "HEAD"),
        "commit": {"hash": hash_commit, "assunto": assunto, "quando": quando},
        "upstream": upstream, "ahead": ahead, "behind": behind,
        "modificados": sum(1 for linha in linhas if not linha.startswith("??")),
        "naoVersionados": sum(1 for linha in linhas if linha.startswith("??")),
        "tag": tag, "descricao": descricao,
    }


def coletar_disco() -> dict:
    discos = {}
    for letra in ("C", "D"):
        try:
            uso = shutil.disk_usage(f"{letra}:\\")
            discos[letra] = {"livreGB": round(uso.free / 1e9, 1), "totalGB": round(uso.total / 1e9, 1)}
        except OSError as erro:
            discos[letra] = {"erro": str(erro)[:60]}
    return discos


# ------------------------------------------------------------------ bot
def _ler_json(nome: str):
    path = os.path.join(ROOT, nome)
    if not os.path.exists(path):
        return None, None
    with open(path, encoding="utf-8") as arquivo:
        return json.load(arquivo), os.path.getmtime(path)


def coletar_bot() -> dict:
    bot = {}
    inicio = time.perf_counter()
    try:
        with urllib.request.urlopen(WEBAPP_URL, timeout=1.0) as resposta:
            bot["web"] = {"ok": 200 <= resposta.status < 400, "codigo": resposta.status,
                          "ms": round((time.perf_counter() - inicio) * 1000)}
    except urllib.error.HTTPError as erro:
        bot["web"] = {"erro": f"HTTP {erro.code}", "ms": round((time.perf_counter() - inicio) * 1000)}
    except (TimeoutError, OSError) as erro:
        motivo = "tempo esgotado" if "timed out" in str(erro).lower() else "sem resposta"
        bot["web"] = {"erro": motivo, "ms": round((time.perf_counter() - inicio) * 1000)}
    status_motor, mtime_status = _ler_json("bot_status.json")
    if status_motor is None:
        bot["motor"] = {"existe": False}
    else:
        heartbeat = status_motor.get("last_heartbeat_ts")
        heartbeat = float(heartbeat) if isinstance(heartbeat, (int, float)) else mtime_status
        bot["motor"] = {
            "existe": True, "heartbeatEpoch": heartbeat, "parado": (time.time() - heartbeat) > MOTOR_PARADO_S,
            "desligado": (time.time() - heartbeat) > MOTOR_DESLIGADO_S,
            "status": str(status_motor.get("status") or "")[:80], "moeda": status_motor.get("coin"),
            "tradesHoje": status_motor.get("daily_trades"), "maxTrades": status_motor.get("max_daily_trades"),
            "ganhos": status_motor.get("trades_won"), "perdas": status_motor.get("trades_lost"),
        }
    estado_lucro, _mtime_lucro = _ler_json("profit_gain_state.json")
    if estado_lucro is not None:
        bot["estado"] = {"dia": estado_lucro.get("current_date"), "lucroDiaPct": estado_lucro.get("daily_profit_pct"),
                         "emOperacao": bool(estado_lucro.get("active_altcoin_quantity"))}
    return bot


# ------------------------------------------------------------------ testes e simulações
def coletar_testes() -> dict:
    testes = {"existe": False}
    if os.path.exists(TESTES):
        with open(TESTES, encoding="utf-8") as arquivo:
            testes = json.load(arquivo)
        testes["existe"] = True
    simulacoes = []
    for path in sorted(glob.glob(os.path.join(ROOT, "simulation", "reports", "sim-*.md"))):
        cabecalho = _cabecalho_md(path)
        simulacoes.append({"arquivo": os.path.relpath(path, ROOT).replace("\\", "/"),
                           "titulo": re.sub(r"^sim-\d+\s*[—·-]\s*", "", cabecalho["_titulo"])[:120],
                           "quandoEpoch": os.path.getmtime(path)})
    testes["simulacoes"] = simulacoes
    return testes


# ------------------------------------------------------------------ atividade (hook)
def _ler_eventos() -> list:
    if not os.path.exists(ATIVIDADE):
        return []
    with open(ATIVIDADE, "rb") as arquivo:
        arquivo.seek(0, 2)
        tamanho = arquivo.tell()
        arquivo.seek(max(0, tamanho - ATIVIDADE_BYTES))
        linhas_brutas = arquivo.read().decode("utf-8", "replace").splitlines()
    if tamanho > ATIVIDADE_BYTES:
        linhas_brutas = linhas_brutas[1:]
    eventos = []
    for linha in linhas_brutas:
        try:
            evento = json.loads(linha)
        except ValueError:
            continue
        if isinstance(evento, dict):
            evento["epoch"] = epoch_de(evento.get("hora"))
            eventos.append(evento)
    return eventos


def _eventos_do_tracker() -> list:
    """Eventos do STATUS.md (track.py) no formato do feed, mais um "Stop" sintético quando o
    orquestrador está marcado como aguardando. Assim o "Agora" reflete o trabalho real mesmo
    sem o hook do Claude Code ligado."""
    dados_status, _dados_tempo = track.load()
    feed = []
    for evento in dados_status["events"][-ATIVIDADE_N:]:
        who = evento.get("who") or "orquestrador"
        if who == "micael":
            continue
        feed.append({"hora": evento.get("at"), "evento": "Track", "ferramenta": "track",
                     "descricao": evento.get("msg"), "agente": "" if who == "orquestrador" else who,
                     "epoch": epoch_de(evento.get("at"))})
    orquestrador = next((agente for agente in dados_status["agents"] if agente["id"] == "orquestrador"), None)
    if orquestrador and orquestrador.get("status") in ("waiting", "idle") and orquestrador.get("heartbeat"):
        feed.append({"hora": orquestrador["heartbeat"], "evento": "Stop", "ferramenta": "",
                     "descricao": orquestrador.get("step") or "", "agente": "",
                     "epoch": epoch_de(orquestrador["heartbeat"])})
    return feed


def coletar_atividade() -> list:
    eventos = ([evento for evento in _ler_eventos() if evento.get("evento") != "PostToolUse"]
               + _eventos_do_tracker())
    eventos = [evento for evento in eventos if evento.get("epoch") is not None]
    eventos.sort(key=lambda evento: evento["epoch"])
    campos = ("hora", "evento", "ferramenta", "descricao", "agente", "epoch")
    return [{campo: evento.get(campo) for campo in campos} for evento in eventos[-ATIVIDADE_N:]]


def coletar_rodando(agora=None) -> list:
    agora = agora or time.time()
    eventos = _ler_eventos()
    fim_por_id = {}
    for evento in eventos:
        if evento.get("evento") == "PostToolUse" and evento.get("id"):
            fim_por_id[evento["id"]] = evento
    rodando = []
    for indice, inicio in enumerate(eventos):
        if inicio.get("evento") != "PreToolUse" or not inicio.get("id") or inicio.get("epoch") is None:
            continue
        fim = fim_por_id.get(inicio["id"])
        fundo = bool(fim and fim.get("fundo"))
        if fim and not fundo:
            continue
        idade = agora - inicio["epoch"]
        if idade > (LIMITE_SEGUNDO_PLANO_S if fundo else LIMITE_PRIMEIRO_PLANO_S):
            continue
        if not fundo and any(
            posterior.get("agente", "") == inicio.get("agente", "") and posterior.get("evento") in EVENTOS_QUE_FECHAM
            and (posterior.get("epoch") or 0) - inicio["epoch"] > FOLGA_DA_MESMA_LEVA_S
            for posterior in eventos[indice + 1:]
        ):
            continue
        rodando.append({"descricao": inicio.get("descricao"), "ferramenta": inicio.get("ferramenta"),
                        "agente": inicio.get("agente", ""), "desde": inicio.get("hora"),
                        "desdeEpoch": inicio["epoch"], "fundo": fundo})
    return rodando


def coletar_tarefa():
    """Tarefa atual: a mais recente entre o evento "Tarefa" do hook e a task do orquestrador no STATUS."""
    hook = None
    for evento in reversed(_ler_eventos()):
        if evento.get("evento") == "Tarefa":
            hook = {"descricao": evento.get("descricao"), "desde": evento.get("hora"),
                    "desdeEpoch": evento.get("epoch")}
            break
    dados_status, dados_tempo = track.load()
    orquestrador = next((agente for agente in dados_status["agents"] if agente["id"] == "orquestrador"), None)
    task = next((candidata for candidata in dados_status["tasks"]
                 if orquestrador and candidata["id"] == orquestrador.get("task")), None)
    status = None
    if task and task.get("status") not in ("done", "cancelled"):
        inicio = dados_tempo["tasks"].get(task["id"], {}).get("started_at") or orquestrador.get("heartbeat")
        status = {"descricao": f"{task['id']} · {task.get('title')}", "desde": inicio, "desdeEpoch": epoch_de(inicio)}
    if orquestrador and not status and orquestrador.get("status") in ("waiting", "idle"):
        # terminou a vez: tarefa do hook só vale se for mais nova que o último sinal do orquestrador
        heartbeat = epoch_de(orquestrador.get("heartbeat"))
        if hook and heartbeat and (hook.get("desdeEpoch") or 0) < heartbeat:
            hook = None
    candidatos = [candidato for candidato in (hook, status) if candidato and candidato.get("desdeEpoch")]
    return max(candidatos, key=lambda candidato: candidato["desdeEpoch"]) if candidatos else None


# ------------------------------------------------------------------ montagem
# ------------------------------------------------------------------ modo papel (UNIT-013)
def _ler_jsonl_fim(path: str, quantidade: int, max_bytes: int = 512 * 1024) -> list:
    if not os.path.exists(path):
        return []
    with open(path, "rb") as arquivo:
        arquivo.seek(0, 2)
        tamanho = arquivo.tell()
        arquivo.seek(max(0, tamanho - max_bytes))
        linhas = arquivo.read().decode("utf-8", "replace").splitlines()
    if tamanho > max_bytes:
        linhas = linhas[1:]
    registros = []
    for linha in linhas[-quantidade:]:
        try:
            registro = json.loads(linha)
        except ValueError:
            continue
        if isinstance(registro, dict):
            registros.append(registro)
    return registros


def _estado_papel(pasta: str | None = None) -> dict | None:
    path = os.path.join(pasta or PAPEL_DIR, "estado.json")
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as arquivo:
        estado = json.load(arquivo)
    heartbeat = estado.get("heartbeatEpoch")
    estado["parado"] = not isinstance(heartbeat, (int, float)) or (time.time() - heartbeat) > PAPEL_PARADO_S
    return estado


def coletar_papel() -> dict:
    """Resumo do modo papel para o painel principal (card)."""
    estado = _estado_papel()
    if estado is None:
        return {"existe": False}
    resumo = {campo: estado.get(campo) for campo in (
        "ia", "iniciadoEm", "atualizadoEm", "heartbeatEpoch", "saldoInicialUSDT", "usdt", "equity", "pnlPct",
        "trades", "ganhos", "perdas", "ciclos", "posicao", "ultimoScan", "funil", "parado")}
    resumo["existe"] = True
    resumo["equityRecente"] = [ponto.get("equity")
                               for ponto in _ler_jsonl_fim(os.path.join(PAPEL_DIR, "equity.jsonl"), 120)]
    return resumo


def _trades_papel(pasta: str | None = None) -> list:
    """Compras e vendas do diário inteiro (o feed de eventos só traz o fim; os trades precisam do todo)."""
    path = os.path.join(pasta or PAPEL_DIR, "eventos.jsonl")
    if not os.path.exists(path):
        return []
    trades = []
    with open(path, encoding="utf-8", errors="replace") as arquivo:
        for linha in arquivo:
            if '"compra"' not in linha and '"venda"' not in linha:
                continue
            try:
                evento = json.loads(linha)
            except ValueError:
                continue
            if isinstance(evento, dict) and evento.get("tipo") in ("compra", "venda"):
                trades.append(evento)
    return trades[-400:]


def _historico_aprovador(quantidade: int = 200) -> list:
    return list(reversed(_ler_jsonl_fim(os.path.join(APROVADOR_DIR, "historico.jsonl"), quantidade)))


def _pasta_aprovador_atual() -> str | None:
    marca = os.path.join(APROVADOR_DIR, "atual.txt")
    if not os.path.exists(marca):
        return None
    id_execucao = open(marca, encoding="utf-8").read().strip()
    pasta = os.path.join(APROVADOR_DIR, id_execucao)
    return pasta if id_execucao and os.path.isdir(pasta) else None


def coletar_aprovador() -> dict:
    """Resumo para o card do painel: última execução e últimos vereditos."""
    pasta = _pasta_aprovador_atual()
    historico = _historico_aprovador(5)
    if not pasta and not historico:
        return {"existe": False}
    atual = None
    if pasta and os.path.exists(os.path.join(pasta, "estado.json")):
        with open(os.path.join(pasta, "estado.json"), encoding="utf-8") as arquivo:
            estado = json.load(arquivo)
        atual = {campo: estado.get(campo) for campo in (
            "execucao", "janela", "params", "concluido", "veredito", "velaAtual", "velasTotal", "pnlPct",
            "heartbeatEpoch")}
    por_estrategia = {}
    for rodada in reversed(_historico_aprovador(200)):   # do mais antigo ao mais novo
        grupo = por_estrategia.setdefault(rodada.get("params"), {"nome": rodada.get("params"), "janela": rodada.get("janela"),
                                                                 "rodadas": 0, "aprovadas": 0})
        grupo["rodadas"] += 1
        grupo["aprovadas"] += rodada.get("status") == "APROVADO"
    progresso = seguro(_progresso_rodadas)
    if isinstance(progresso, dict) and progresso.get("emAndamento") and progresso.get("params") in por_estrategia:
        por_estrategia[progresso["params"]]["total"] = progresso.get("total")
        por_estrategia[progresso["params"]]["rodando"] = True
    return {"existe": True, "atual": atual, "historico": historico, "porEstrategia": list(por_estrategia.values())}


def _progresso_rodadas():
    caminho = os.path.join(APROVADOR_DIR, "rodadas.json")
    if not os.path.exists(caminho):
        return None
    with open(caminho, encoding="utf-8") as arquivo:
        return json.load(arquivo)


RELATORIOS_DIR = os.path.join(ROOT, "simulation", "reports")
ESTRATEGIAS_DIR = os.path.join(ROOT, "simulation", "estrategias")
PARAMETROS_RESUMO = ("exit_mode", "tp_pct", "trail_act", "trail_drop", "stop_mult", "stop_lo", "stop_hi", "disaster",
                     "gate_sma200", "atr_mult", "ema_dist_max", "max_hold_h", "max_daily_trades")


def _numero(valor):
    try:
        numero = float(valor)
    except (TypeError, ValueError):
        return None
    return numero if numero == numero else None   # descarta NaN


def coletar_calibrador() -> dict:
    """Progresso da busca de estratégias: lê simulation/reports/calibracao-rodadaN.csv e o tracker.

    "Aprovada" = janela de 10 d com lucro ≥ 4% (coluna *_pct_lucro4); a ordem do ranking usa só a
    calibração (a validação é mostrada, nunca usada para escolher).
    """
    import csv
    import re
    arquivos = sorted(glob.glob(os.path.join(RELATORIOS_DIR, "calibracao-rodada*.csv")),
                      key=lambda caminho: int(re.search(r"rodada(\d+)", caminho).group(1)))
    if not arquivos:
        return {"existe": False}
    rodadas, combinacoes = [], []
    for caminho in arquivos:
        numero_rodada = int(re.search(r"rodada(\d+)", caminho).group(1))
        with open(caminho, encoding="utf-8") as arquivo:
            linhas = list(csv.DictReader(arquivo))
        coluna_cal = "calibracao_pct_lucro4" if linhas and "calibracao_pct_lucro4" in linhas[0] else "calibracao_pct_aprovadas"
        coluna_val = "validacao_pct_lucro4" if linhas and "validacao_pct_lucro4" in linhas[0] else "validacao_pct_aprovadas"
        melhor_cal = melhor_val_da_melhor_cal = None
        for linha in linhas:
            calibracao = _numero(linha.get(coluna_cal))
            validacao = _numero(linha.get(coluna_val))
            if calibracao is None:
                continue
            if melhor_cal is None or calibracao > melhor_cal:
                melhor_cal, melhor_val_da_melhor_cal = calibracao, validacao
            combinacoes.append({
                "nome": linha.get("nome"), "rodada": numero_rodada, "calibracao": calibracao, "validacao": validacao,
                "semTradeCal": _numero(linha.get("calibracao_pct_sem_trade")),
                "tradesPorJanela": _numero(linha.get("calibracao_trades_por_janela")),
                "medianaComTrade": _numero(linha.get("calibracao_mediana_ret_com_trade")),
                "piorJanela": _numero(linha.get("calibracao_pior_ret")),
                "ddMax": _numero(linha.get("calibracao_dd_max")),
                "pctDd15": _numero(linha.get("calibracao_pct_dd15")),
                "parametros": {chave: linha.get("param_" + chave) for chave in PARAMETROS_RESUMO if linha.get("param_" + chave) not in (None, "")},
                "tese": linha.get("tese") or None, "descricao": linha.get("descricao") or None,
            })
        rodadas.append({"rodada": numero_rodada, "combinacoes": len(linhas), "melhorCalibracao": melhor_cal,
                        "validacaoDaMelhor": melhor_val_da_melhor_cal,
                        "atualizadoEpoch": os.path.getmtime(caminho)})
    combinacoes.sort(key=lambda item: (-(item["calibracao"] or 0), -(item["tradesPorJanela"] or 0)))
    dados_status, dados_tempo = track.load()
    agente = next((item for item in dados_status["agents"] if item["id"] == "ag-sim"), {})
    task_atual = next((item for item in dados_status["tasks"] if item["id"] == agente.get("task")), {})
    epicos_busca = ("E6", "E7")
    tasks_rodada = [item for item in dados_status["tasks"] if item.get("epic") in epicos_busca and item.get("agent") == "ag-sim"
                    and item.get("status") == "doing"]
    salvas = sorted(os.path.basename(caminho) for caminho in glob.glob(os.path.join(ESTRATEGIAS_DIR, "*.json")))
    etapas = [{"id": item["id"], "titulo": item.get("title"), "status": item.get("status"),
               "steps": [step.get("name") for step in item.get("steps", []) if step.get("done")]}
              for item in dados_status["tasks"] if item.get("epic") in epicos_busca and item.get("agent") == "ag-sim"]
    passos = [{"hora": evento.get("at"), "texto": evento.get("msg")} for evento in dados_status["events"]
              if evento.get("who") == "ag-sim"][-12:]
    melhor_validacao = max((item["validacao"] or 0 for item in combinacoes), default=0)
    return {
        "existe": True, "totalCombinacoes": len(combinacoes), "rodadas": rodadas, "top": combinacoes[:10],
        "melhorCalibracao": combinacoes[0]["calibracao"] if combinacoes else None,
        "melhorValidacao": melhor_validacao, "regua": 70,
        "validacaoDaMelhor": combinacoes[0]["validacao"] if combinacoes else None,
        "nomeDaMelhor": combinacoes[0]["nome"] if combinacoes else None,
        "agente": {"status": agente.get("status"), "passo": agente.get("step"), "heartbeat": agente.get("heartbeat")},
        "tarefa": (tasks_rodada[-1].get("title") if tasks_rodada else task_atual.get("title")),
        "estrategiasSalvas": salvas, "etapas": list(reversed(etapas)), "passos": list(reversed(passos)),
        "nomeAgente": agente.get("name"),
        "etapaAtual": _etapa_atual_estrategista(dados_status, dados_tempo, tasks_rodada or ([task_atual] if task_atual else [])),
    }


def _etapa_atual_estrategista(dados_status, dados_tempo, candidatas) -> dict | None:
    """Task em andamento do Estrategista: previsto × decorrido, passos feitos, passo atual e próximo."""
    if not candidatas:
        return None
    task = candidatas[-1]
    registro = dados_tempo["tasks"].get(task["id"], {})
    inicio = registro.get("started_at")
    passos = task.get("steps", [])
    atual = next((passo for passo in passos if passo.get("doing") and not passo.get("done")), None)
    pendentes = [passo for passo in passos if not passo.get("done") and passo is not atual]
    return {
        "id": task["id"], "titulo": task.get("title"), "status": task.get("status"),
        "previstoMin": registro.get("estimate_min"),
        "decorridoMin": track.minutes_between(inicio, registro.get("finished_at")) if inicio else None,
        "inicio": inicio,
        "feitos": [{"nome": passo.get("name"), "quando": passo.get("at")} for passo in passos if passo.get("done")],
        "atual": atual.get("name") if atual else None,
        "proximo": pendentes[0].get("name") if pendentes else None,
        "totalPassos": len(passos),
    }


def aprovador_completo() -> dict:
    """Mesmo formato do papel_completo, lido da execução atual do aprovador, + histórico."""
    pasta = _pasta_aprovador_atual()
    if not pasta:
        return {"geradoEmEpoch": round(time.time(), 3), "estado": {"existe": False}, "eventos": [], "equity": [],
                "precos": [], "trades": [], "historico": seguro(_historico_aprovador),
                "calibrador": seguro(coletar_calibrador)}
    completo = papel_completo(pasta)   # pasta passada por parâmetro: nada global (o servidor atende em paralelo)
    estado = completo.get("estado") or {}
    if isinstance(estado, dict) and estado.get("concluido"):
        estado["parado"] = False   # execução terminada não é "processo parado"
    completo["historico"] = seguro(_historico_aprovador)
    completo["rodadas"] = seguro(_progresso_rodadas)
    completo["calibrador"] = seguro(coletar_calibrador)
    return completo


def _ler_json_opcional(caminho: str):
    if not os.path.exists(caminho):
        return None
    with open(caminho, encoding="utf-8") as arquivo:
        return json.load(arquivo)


def papel_completo(pasta: str | None = None) -> dict:
    """Tudo o que a view de testes desenha: estado, eventos, patrimônio, preços e radar de uma pasta de diário."""
    pasta = pasta or PAPEL_DIR
    agora = time.time()
    estado = seguro(lambda: _estado_papel(pasta))
    return {
        "geradoEmEpoch": round(agora, 3),
        "estado": estado if estado is not None else {"existe": False},
        "eventos": seguro(lambda: _ler_jsonl_fim(os.path.join(pasta, "eventos.jsonl"), 300)),
        "trades": seguro(lambda: _trades_papel(pasta)),
        "equity": seguro(lambda: _ler_jsonl_fim(os.path.join(pasta, "equity.jsonl"), 3000)),
        "precos": seguro(lambda: _ler_jsonl_fim(os.path.join(pasta, "precos.jsonl"), 2000)),
        "radar": seguro(lambda: _ler_json_opcional(os.path.join(pasta, "radar.json"))),
    }


def coletar(processos: dict | None = None) -> dict:
    agora = time.time()
    return {
        "geradoEm": iso_local(agora), "geradoEmEpoch": round(agora, 3), "pid": os.getpid(), "intervaloS": 3,
        "python": sys.version.split()[0],
        "spec": seguro(coletar_spec), "git": seguro(coletar_git), "disco": seguro(coletar_disco),
        "bot": seguro(coletar_bot), "testes": seguro(coletar_testes),
        "atividade": seguro(coletar_atividade), "rodando": seguro(coletar_rodando), "tarefa": seguro(coletar_tarefa),
        "papel": seguro(coletar_papel),
        "aprovador": seguro(coletar_aprovador),
        "processos": processos or {},
    }


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(coletar(), ensure_ascii=False, indent=1)[:4000])
