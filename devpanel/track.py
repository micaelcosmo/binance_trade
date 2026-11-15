"""Rastreador de desenvolvimento: mantém .spec/STATUS.md e .spec/TEMPO.md.

Cada arquivo é markdown legível + um bloco YAML (entre marcadores) que é a
fonte de verdade lida pelo painel (devpanel/server.py). Toda escrita passa por
lock exclusivo + escrita atômica, então vários agentes podem chamar em paralelo.

Uso rápido (sempre a partir da raiz do repo):
  python devpanel/track.py agent ag-sim --name "Simulador" --status active --task T-020 --step "baixando klines"
  python devpanel/track.py task T-020 --status doing --agent ag-sim --step-done "baixar klines"
  python devpanel/track.py task T-020 --add-step "rodar grade" --estimate 90
  python devpanel/track.py event "grade de 60 variações iniciada" --who ag-sim
  python devpanel/track.py decision D-003 --question "..." --options "A|B" --blocking
  python devpanel/track.py show
"""
from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import os
import sys
import tempfile
import time

import yaml

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SPEC = os.path.join(ROOT, ".spec")
STATUS_MD = os.path.join(SPEC, "STATUS.md")
TEMPO_MD = os.path.join(SPEC, "TEMPO.md")
LOCK = os.path.join(SPEC, ".track.lock")

BEGIN = "<!-- DATA:BEGIN (gerado por devpanel/track.py — não edite à mão) -->"
END = "<!-- DATA:END -->"

AGENT_STATUS = ("active", "idle", "waiting", "done", "killed", "error")
TASK_STATUS = ("todo", "doing", "blocked", "review", "done", "cancelled")
MAX_EVENTS = 300


def now() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def parse_ts(value):
    if not value:
        return None
    try:
        return dt.datetime.fromisoformat(str(value))
    except ValueError:
        return None


def minutes_between(start, end=None) -> float:
    start_time = parse_ts(start)
    if not start_time:
        return 0.0
    end_time = parse_ts(end) or dt.datetime.now().astimezone()
    return round(max((end_time - start_time).total_seconds(), 0) / 60, 1)


# --------------------------------------------------------------------------- io
@contextlib.contextmanager
def locked(timeout: float = 20.0):
    os.makedirs(SPEC, exist_ok=True)
    deadline = time.time() + timeout
    while True:
        try:
            lock_descriptor = os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(lock_descriptor, str(os.getpid()).encode())
            os.close(lock_descriptor)
            break
        except FileExistsError:
            # lock órfão (processo morreu) — expira após 30s
            with contextlib.suppress(OSError):
                if time.time() - os.path.getmtime(LOCK) > 30:
                    os.remove(LOCK)
                    continue
            if time.time() > deadline:
                raise TimeoutError("lock de .spec ocupado")
            time.sleep(0.1)
    try:
        yield
    finally:
        with contextlib.suppress(OSError):
            os.remove(LOCK)


def atomic_write(path: str, text: str) -> None:
    directory = os.path.dirname(path)
    temp_descriptor, temp_path = tempfile.mkstemp(dir=directory, prefix=".tmp-", suffix=".md")
    with os.fdopen(temp_descriptor, "w", encoding="utf-8", newline="\n") as temp_file:
        temp_file.write(text)
        temp_file.flush()
        os.fsync(temp_file.fileno())
    for _attempt in range(20):  # Windows: leitor pode segurar o arquivo por instantes
        try:
            os.replace(temp_path, path)
            return
        except PermissionError:
            time.sleep(0.05)
    os.replace(temp_path, path)


def read_block(path: str) -> dict:
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as markdown_file:
        text = markdown_file.read()
    if BEGIN not in text:
        return {}
    chunk = text.split(BEGIN, 1)[1].split(END, 1)[0]
    chunk = chunk.strip().removeprefix("```yaml").removesuffix("```")
    return yaml.safe_load(chunk) or {}


def load() -> tuple[dict, dict]:
    status = read_block(STATUS_MD)
    tempo = read_block(TEMPO_MD)
    status.setdefault("project", {"name": "binance_trade"})
    for key in ("agents", "epics", "tasks", "decisions", "events"):
        status.setdefault(key, [])
    tempo.setdefault("tasks", {})
    tempo.setdefault("agents", {})
    return status, tempo


def dump_yaml(data: dict) -> str:
    return yaml.safe_dump(data, allow_unicode=True, sort_keys=False, width=110)


# ------------------------------------------------------------------- rendering
def _cell(value) -> str:
    return str(value if value not in (None, "") else "—").replace("|", "/").replace("\n", " ")


def _table(headers, rows) -> str:
    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    lines += ["| " + " | ".join(_cell(cell) for cell in row) + " |" for row in rows]
    return "\n".join(lines)


def render_status(status_data: dict) -> str:
    project = status_data["project"]
    tasks = status_data["tasks"]
    done = sum(1 for task in tasks if task.get("status") == "done")
    lines = [
        "# STATUS — acompanhamento de desenvolvimento",
        "",
        f"> Atualizado em **{status_data.get('updated_at', '—')}** · branch `{project.get('branch', '—')}` · "
        f"versão `{project.get('version', '—')}` · {done}/{len(tasks)} tasks concluídas.",
        "> Fonte de verdade = bloco YAML no fim. Atualize via `python devpanel/track.py ...`. "
        "Painel: `python devpanel/server.py` → http://127.0.0.1:5055",
        "",
        "## Agentes",
        "",
        _table(["id", "nome", "status", "task", "step atual", "heartbeat"],
               [[agent.get("id"), agent.get("name"), agent.get("status"), agent.get("task"), agent.get("step"),
                 agent.get("heartbeat")] for agent in status_data["agents"]]),
        "",
        "## Épicos",
        "",
        _table(["id", "P", "épico", "status"],
               [[epic.get("id"), epic.get("priority"), epic.get("title"), epic.get("status")]
                for epic in status_data["epics"]]),
        "",
        "## Tasks",
        "",
        _table(["id", "épico", "task", "status", "agente", "steps"],
               [[task.get("id"), task.get("epic"), task.get("title"), task.get("status"), task.get("agent"),
                 f"{sum(1 for step in task.get('steps', []) if step.get('done'))}/{len(task.get('steps', []))}"]
                for task in tasks]),
        "",
        "## Decisões para o Micael",
        "",
        _table(["id", "bloqueante", "pergunta", "opções", "status", "resposta"],
               [[decision.get("id"), "sim" if decision.get("blocking") else "não", decision.get("question"),
                 " / ".join(decision.get("options", []) or []), decision.get("status"), decision.get("answer")]
                for decision in status_data["decisions"]]),
        "",
        "## Últimos eventos",
        "",
        "\n".join(f"- `{event_item.get('at')}` **{event_item.get('who')}** — {event_item.get('msg')}"
                  for event_item in status_data["events"][-15:][::-1])
        or "- —",
        "",
        BEGIN,
        "```yaml",
        dump_yaml(status_data).rstrip(),
        "```",
        END,
        "",
    ]
    return "\n".join(lines)


def render_tempo(status_data: dict, tempo_data: dict) -> str:
    task_rows, total_estimate, total_spent = [], 0.0, 0.0
    for task in status_data["tasks"]:
        record = tempo_data["tasks"].get(task["id"], {})
        estimate = float(record.get("estimate_min") or 0)
        spent = (minutes_between(record.get("started_at"), record.get("finished_at"))
                 if record.get("started_at") else 0.0)
        record["spent_min"] = spent
        total_estimate += estimate
        total_spent += spent
        delta = f"{spent - estimate:+.0f}" if estimate and spent else "—"
        task_rows.append([task["id"], task.get("title"), estimate or "—", spent or "—", delta,
                          record.get("started_at"), record.get("finished_at")])
    agent_rows = []
    for agent_id, record in tempo_data["agents"].items():
        record["alive_min"] = minutes_between(record.get("spawned_at"), record.get("ended_at"))
        agent_rows.append([agent_id, record.get("spawned_at"), record.get("ended_at"), record["alive_min"]])
    tempo_data["totals"] = {"estimate_min": round(total_estimate, 1), "spent_min": round(total_spent, 1)}
    lines = [
        "# TEMPO — estimado × gasto",
        "",
        f"> Atualizado em **{status_data.get('updated_at', '—')}** · estimado total **{total_estimate:.0f} min** · "
        f"gasto total **{total_spent:.0f} min**. Tempos em minutos (relógio de parede).",
        "",
        "## Por task",
        "",
        _table(["task", "título", "estimado", "gasto", "Δ", "início", "fim"], task_rows),
        "",
        "## Por agente",
        "",
        _table(["agente", "criado", "encerrado", "vivo (min)"], agent_rows),
        "",
        BEGIN,
        "```yaml",
        dump_yaml(tempo_data).rstrip(),
        "```",
        END,
        "",
    ]
    return "\n".join(lines)


def save(status_data: dict, tempo_data: dict) -> None:
    status_data["updated_at"] = now()
    status_data["events"] = status_data["events"][-MAX_EVENTS:]
    atomic_write(STATUS_MD, render_status(status_data))
    atomic_write(TEMPO_MD, render_tempo(status_data, tempo_data))


# --------------------------------------------------------------------- helpers
def find(items: list, item_id: str, create: bool = True) -> dict | None:
    for item in items:
        if item.get("id") == item_id:
            return item
    if not create:
        return None
    item = {"id": item_id}
    items.append(item)
    return item


def event(status_data: dict, who: str, msg: str) -> None:
    status_data["events"].append({"at": now(), "who": who, "msg": msg})


def match_step(steps: list, key: str) -> dict | None:
    if key.isdigit() and int(key) < len(steps):
        return steps[int(key)]
    for step in steps:
        if step["name"] == key:
            return step
    for step in steps:
        if key.lower() in step["name"].lower():
            return step
    return None


# ------------------------------------------------------------------- commands
def cmd_agent(arguments, status_data, tempo_data):
    agent = find(status_data["agents"], arguments.id)
    record = tempo_data["agents"].setdefault(arguments.id, {})
    is_new = "spawned_at" not in record
    if is_new:
        record["spawned_at"] = now()
    for field in ("name", "role", "task", "step", "kind"):
        value = getattr(arguments, field)
        if value is not None:
            agent[field] = value
    if arguments.status:
        if arguments.status not in AGENT_STATUS:
            sys.exit(f"status inválido: {AGENT_STATUS}")
        previous_status = agent.get("status")
        agent["status"] = arguments.status
        if arguments.status in ("done", "killed", "error"):
            record["ended_at"] = now()
            agent["step"] = arguments.step or agent.get("step")
        elif previous_status in ("done", "killed", "error"):
            record.pop("ended_at", None)
        if previous_status != arguments.status:
            event(status_data, arguments.id, f"status → {arguments.status}")
    agent.setdefault("status", "active")
    agent["heartbeat"] = now()
    if arguments.step:
        step_history = agent.setdefault("step_log", [])
        if not step_history or step_history[-1]["step"] != arguments.step:
            step_history.append({"at": now(), "step": arguments.step})
            agent["step_log"] = step_history[-20:]
    if is_new:
        event(status_data, arguments.id, f"agente criado ({agent.get('name', arguments.id)})")


def cmd_task(arguments, status_data, tempo_data):
    existing_task = find(status_data["tasks"], arguments.id, create=False)
    if existing_task and not arguments.force:
        for field, new_value in (("title", arguments.title), ("epic", arguments.epic)):
            if new_value is not None and existing_task.get(field) and existing_task[field] != new_value:
                sys.exit(f"{arguments.id} já existe com {field}={existing_task[field]!r}; use outro id ou --force")
    task = find(status_data["tasks"], arguments.id)
    record = tempo_data["tasks"].setdefault(arguments.id, {})
    for field in ("title", "epic", "agent", "note", "deliverable"):
        value = getattr(arguments, field)
        if value is not None:
            task[field] = value
    task.setdefault("status", "todo")
    task.setdefault("steps", [])
    if arguments.estimate is not None:
        record["estimate_min"] = arguments.estimate
    for name in arguments.add_step or []:
        if not any(step["name"] == name for step in task["steps"]):
            task["steps"].append({"name": name, "done": False})
    for key in arguments.step_done or []:
        step = match_step(task["steps"], key)
        if step is None:
            step = {"name": key, "done": False}
            task["steps"].append(step)
        if not step["done"]:
            step["done"] = True
            step["at"] = now()
            event(status_data, arguments.who or task.get("agent") or "?", f"{arguments.id} ✓ {step['name']}")
    if arguments.step_doing:
        for step in task["steps"]:
            step.pop("doing", None)
        step = match_step(task["steps"], arguments.step_doing)
        if step is None:
            step = {"name": arguments.step_doing, "done": False}
            task["steps"].append(step)
        step["doing"] = True
    if arguments.status:
        if arguments.status not in TASK_STATUS:
            sys.exit(f"status inválido: {TASK_STATUS}")
        previous_status = task["status"]
        task["status"] = arguments.status
        if arguments.status == "doing" and not record.get("started_at"):
            record["started_at"] = now()
        if arguments.status in ("done", "cancelled"):
            record.setdefault("started_at", now())
            record["finished_at"] = now()
            for step in task["steps"]:
                step.pop("doing", None)
        elif previous_status in ("done", "cancelled"):
            record.pop("finished_at", None)
        if previous_status != arguments.status:
            event(status_data, arguments.who or task.get("agent") or "?",
                  f"{arguments.id} {previous_status} → {arguments.status}")


def cmd_epic(arguments, status_data, tempo_data):
    epic = find(status_data["epics"], arguments.id)
    for field in ("title", "status", "note"):
        value = getattr(arguments, field)
        if value is not None:
            epic[field] = value
    if arguments.priority is not None:
        epic["priority"] = arguments.priority
    epic.setdefault("status", "todo")


def cmd_decision(arguments, status_data, tempo_data):
    decision = find(status_data["decisions"], arguments.id)
    is_new = "question" not in decision
    if arguments.question:
        decision["question"] = arguments.question
    if arguments.options:
        decision["options"] = [option.strip() for option in arguments.options.split("|")]
    if arguments.recommendation:
        decision["recommendation"] = arguments.recommendation
    if arguments.blocking:
        decision["blocking"] = True
    if arguments.task:
        decision["task"] = arguments.task
    if arguments.answer:
        decision["answer"] = arguments.answer
        decision["status"] = "answered"
    if arguments.status:
        decision["status"] = arguments.status
    decision.setdefault("status", "pending")
    decision.setdefault("blocking", False)
    decision.setdefault("opened_at", now())
    if is_new:
        event(status_data, arguments.who or "orquestrador", f"decisão aberta {arguments.id}: {decision.get('question')}")


def cmd_event(arguments, status_data, tempo_data):
    event(status_data, arguments.who or "orquestrador", arguments.msg)


def cmd_project(arguments, status_data, tempo_data):
    for field in ("name", "branch", "version", "goal", "repo"):
        value = getattr(arguments, field)
        if value is not None:
            status_data["project"][field] = value
    if arguments.session_start:
        status_data["project"]["session_started_at"] = now()
    if arguments.session_deadline:
        status_data["project"]["session_deadline"] = arguments.session_deadline


def cmd_proxima(arguments, status_data, tempo_data):
    """Cartão "Próxima interação do Micael" do painel."""
    proxima = status_data.setdefault("proxima", {})
    for field in ("texto", "quando", "duracao"):
        value = getattr(arguments, field)
        if value is not None:
            proxima[field] = value
    proxima["atualizado_em"] = now()


def cmd_link(arguments, status_data, tempo_data):
    """Botões da caixa "Links" do painel (só http/https). --remover apaga pelo título."""
    links = status_data.setdefault("links", [])
    links[:] = [link for link in links if link.get("titulo") != arguments.titulo]
    if arguments.remover:
        return
    if not str(arguments.url or "").lower().startswith(("http://", "https://")):
        sys.exit("url precisa começar com http:// ou https://")
    links.append({"titulo": arguments.titulo, "url": arguments.url, "nota": arguments.nota or "", "desde": now()})


def cmd_show(arguments, status_data, tempo_data):
    print(render_status(status_data).split(BEGIN)[0])


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    subparsers = parser.add_subparsers(dest="command", required=True)

    agent_parser = subparsers.add_parser("agent")
    agent_parser.add_argument("id")
    for option_name in ("name", "role", "status", "task", "step", "kind"):
        agent_parser.add_argument(f"--{option_name}")
    agent_parser.set_defaults(handler=cmd_agent)

    task_parser = subparsers.add_parser("task")
    task_parser.add_argument("id")
    for option_name in ("title", "epic", "status", "agent", "note", "deliverable", "who"):
        task_parser.add_argument(f"--{option_name}")
    task_parser.add_argument("--estimate", type=float, help="minutos estimados")
    task_parser.add_argument("--add-step", action="append")
    task_parser.add_argument("--step-done", action="append", help="nome, trecho ou índice do step")
    task_parser.add_argument("--step-doing", help="marca step em andamento")
    task_parser.add_argument("--force", action="store_true", help="permite trocar título/épico de task existente")
    task_parser.set_defaults(handler=cmd_task)

    epic_parser = subparsers.add_parser("epic")
    epic_parser.add_argument("id")
    for option_name in ("title", "status", "note"):
        epic_parser.add_argument(f"--{option_name}")
    epic_parser.add_argument("--priority", type=int)
    epic_parser.set_defaults(handler=cmd_epic)

    decision_parser = subparsers.add_parser("decision")
    decision_parser.add_argument("id")
    for option_name in ("question", "options", "recommendation", "answer", "status", "task", "who"):
        decision_parser.add_argument(f"--{option_name}")
    decision_parser.add_argument("--blocking", action="store_true")
    decision_parser.set_defaults(handler=cmd_decision)

    event_parser = subparsers.add_parser("event")
    event_parser.add_argument("msg")
    event_parser.add_argument("--who")
    event_parser.set_defaults(handler=cmd_event)

    project_parser = subparsers.add_parser("project")
    for option_name in ("name", "branch", "version", "goal", "repo", "session-deadline"):
        project_parser.add_argument(f"--{option_name}")
    project_parser.add_argument("--session-start", action="store_true")
    project_parser.set_defaults(handler=cmd_project)

    proxima_parser = subparsers.add_parser("proxima", help="cartão 'Próxima interação do Micael'")
    for option_name in ("texto", "quando", "duracao"):
        proxima_parser.add_argument(f"--{option_name}")
    proxima_parser.set_defaults(handler=cmd_proxima)

    link_parser = subparsers.add_parser("link", help="botão na caixa de Links do painel")
    link_parser.add_argument("titulo")
    link_parser.add_argument("--url")
    link_parser.add_argument("--nota")
    link_parser.add_argument("--remover", action="store_true")
    link_parser.set_defaults(handler=cmd_link)

    show_parser = subparsers.add_parser("show")
    show_parser.set_defaults(handler=cmd_show)
    return parser


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    arguments = build_parser().parse_args(argv)
    with locked():
        status_data, tempo_data = load()
        arguments.handler(arguments, status_data, tempo_data)
        if arguments.command != "show":
            save(status_data, tempo_data)


if __name__ == "__main__":
    main()
