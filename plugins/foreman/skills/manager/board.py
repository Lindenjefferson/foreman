"""What the project's task board should show for a delivery (ledger.py board lists it and records what was done).

config(root) reads the "Quadro de tarefas" section: the tool, the space, the columns and the types from CLAUDE.md;
the site, the MCP server and the card standard, which hold for this machine only, from CLAUDE.local.md. Its state is
none (no CLAUDE.md, or the project said it has no board), unanswered (unfilled lists the lines missing) or on.

wanted(view, types) gives the cards, from a view of the delivery that ledger.py builds (view_of):
  epic       the approved plan: planned, doing with the first task started, done once published
  <task>     each task of the scope, a story: a cycle moves together, from its first task started
  delivery   the one card of a small delivery (a task started before any plan), a bug on a fix/ branch
  <D id>     a deferred item moved to a later delivery, in the backlog; one fixed here, done once published, only when
             it already has a card
A fix-N or cleanup task makes none. The card is found again by its marker, one line of its own:
foreman:<project>/<slug>/<board id>#<item>. An item is due while the stage recorded for its marker is behind; a card
recorded as gone (deleted on the board) is never due again.

held(text, root) says why a text may not leave for the board (a secret, an owner term, a home path), by the pre-commit
scanner's own rules, or None; a scanner that does not load holds everything. Nothing here writes a file.
"""
import functools, importlib.util, os, re, unicodedata

STAGES = ("backlog", "planned", "doing", "done")
SECTION = "quadro de tarefas"
COLUMNS = {"backlog": "backlog", "planejado": "planned", "fazendo": "doing", "feito": "done"}
TYPES = {"epico": "epic", "historia": "story", "tarefa": "task", "bug": "bug"}
SHARED = (("Ferramenta", "tool"), ("Chave do espaço", "space"), ("Colunas", "columns"), ("Tipos", "types"))
LOCAL = (("Site", "site"), ("Servidor", "server"), ("Padrão de cards", "standard"))
NO_BOARD = re.compile(r"(?:ainda )?(?:nao|nenhuma?|sem)\b|(?:none|n/a)\W*$")
NO_BOARD_PROSE = re.compile(r"(?:[-*] )?(?:(?:o|este) projeto )?(?:ainda )?(?:nao (?:tem|temos|ha|usa|usamos)|sem) "
                            r"(?:um )?quadro(?: de tarefas)?\W*")
QUOTES = " `\"'“”‘’"
SERVER = re.compile(r"mcp__[A-Za-z0-9_-]+")
TITLE = 120
SCANNER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "hooks", "pre-commit-secret-scan.py")


def plain(text):
    return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if not unicodedata.combining(c)).strip()


def no_board(text):
    return bool(NO_BOARD.match(plain(text)))


def section(path):
    """The section's lines, or None when the file or the section is missing."""
    try:
        with open(path, encoding="utf-8") as handle:
            rows = handle.read().splitlines()
    except (OSError, ValueError):
        return None
    found, inside = None, False
    for row in rows:
        if row.startswith("#"):
            inside = plain(row.lstrip("#")) == SECTION
            found = [] if inside and found is None else found
        elif inside and row.strip():
            found.append(row.strip())
    return found


def answers(rows):
    """{label: value} of the filled "- Label (note): value" lines; a _(...)_ placeholder is no answer."""
    found = {}
    for row in rows or []:
        line = re.match(r"[-*][ \t]+([^:(]+?)[ \t]*(?:\([^)]*\))?[ \t]*:(.*)$", row.replace("**", ""))
        if line and "_(" not in line.group(2) and line.group(2).strip(QUOTES):
            found.setdefault(plain(line.group(1)), line.group(2).strip(QUOTES))
    return found


def pairs(text, names):
    """"backlog=Backlog, feito=Done" as {stage: name}, or None when one of the names is missing."""
    found = {}
    for part in (text or "").split(","):
        key, _, value = part.partition("=")
        if plain(key) in names and value.strip(QUOTES):
            found[names[plain(key)]] = value.strip(QUOTES)
    return found if len(found) == len(names) else None


def config(root):
    values = dict.fromkeys(key for _, key in SHARED + LOCAL)
    shared = os.path.join(root, "CLAUDE.md")
    if not os.path.isfile(shared):
        return {"state": "none", "unfilled": [], **values}
    rows = section(shared)
    if rows is None:
        return {"state": "unanswered", "unfilled": [{"file": "CLAUDE.md", "line": None}], **values}
    given = answers(rows)
    if no_board(given.get("ferramenta", "")) or (
            not given.get("ferramenta") and any(NO_BOARD_PROSE.fullmatch(plain(row)) for row in rows)):
        return {"state": "none", "unfilled": [], **values}
    values.update({key: given.get(plain(label)) for label, key in SHARED})
    values.update(columns=pairs(values["columns"], COLUMNS), types=pairs(values["types"], TYPES))
    unfilled = [{"file": "CLAUDE.md", "line": label} for label, key in SHARED if not values[key]]
    if not unfilled:
        given = answers(section(os.path.join(root, "CLAUDE.local.md")))
        values.update({key: given.get(plain(label)) for label, key in LOCAL})
        if values["server"] and not SERVER.fullmatch(values["server"]):
            values["server"] = None
        unfilled = [{"file": "CLAUDE.local.md", "line": label} for label, key in LOCAL if not values[key]]
        if values["standard"] and no_board(values["standard"]):
            values["standard"] = None
    return {"state": "unanswered" if unfilled else "on", "unfilled": unfilled, **values}


def marker(project, slug, board_id, item):
    """It goes in single quotes into a command: the names keep only what cannot close them."""
    project, slug = (re.sub(r"[^\w.-]+", "-", name) for name in (project, slug))
    return f"foreman:{project}/{slug}/{board_id}#{item}"


def cut(text):
    """At most TITLE characters, ending at a whole word and with no ellipsis: the board's agent completed a title that
    ended in one with the whole text, which the tool refused."""
    text = " ".join(text.split())
    words = text[:TITLE + 1].rpartition(" ")[0]
    return text if len(text) <= TITLE else words if len(words) > TITLE // 2 else text[:TITLE]


def wanted(view, types):
    slug, done, started = view["slug"], view["published"], set(view["started"])
    items = []

    def item(name, stage, kind, title, text, **more):
        items.append({"item": name, "marker": marker(view["project"], slug, view["board_id"], name), "stage": stage,
                      "type": kind, "title": cut(title), "text": text,
                      "version": view["version"] if stage == "done" else None, **more})

    if view["claimed_before_plan"] or not view["approved"]:
        if started:
            item("delivery", "done" if done else "doing",
                 "bug" if (view["branch"] or "").startswith("fix/") else "story", slug, f"Origem: entrega {slug}")
    else:
        text = view["plan_text"]
        moving = {name for name, tasks in view["cycles"].items() if started & set(tasks)}
        if not no_board(types["epic"]):
            title = re.search(r"^#[ \t]+(.+)$", text, re.MULTILINE)
            named = re.search(r"^[ \t>*_-]*vers(?:ão|ao|ion)[*_]*:[*_` \t]*v?(\d+\.\d+\.\d+)", text,
                              re.MULTILINE | re.IGNORECASE)
            version = view["version"] or (named.group(1) if named else "a definir")
            item("epic", "done" if done else "doing" if moving else "planned", "epic", title.group(1) if title else slug,
                 f"Origem: {view['plan'] or slug}\nVersão: {version}")
        for name, tasks in view["cycles"].items():
            for task in tasks:
                goal = view["goals"].get(task)
                criteria = [line.strip("-*+ \t").replace("**", "") for line in text.splitlines() if re.match(
                    r"[ \t]*[-*+][ \t]+[*_`]*AC-" + re.escape(task) + r"-\d+(?!\d)", line)]
                item(task, "done" if done else "doing" if name in moving else "planned", "story", goal or task,
                     "\n".join([*([goal] if goal else []), *criteria, f"Origem: {view['plan'] or slug}, {task}"]))
    for late in view["deferred"]:
        decision = plain(late["decision"] or "")
        own = {"marker": late["marker"]} if late["marker"] else {}
        title, text = cut(late["text"]), f"{late['text']}\nOrigem: entrega {slug}, {late['id']}"
        if view["sensitive"]:
            title, text = (f"Item adiado {late['id']}",
                           f"{late['id']}: ver o relatório da entrega {slug}, no commit da versão dela")
        kind = "bug" if late["bug"] else "task"
        if decision.startswith("moved to"):
            item(late["id"], "backlog", kind, title, text, **own)
        elif decision.startswith("fixed") and done:
            item(late["id"], "done", kind, title, text, only_existing=True, **own)
    return items


@functools.lru_cache(maxsize=None)
def scanner(root):
    """The pre-commit scanner and the owner's terms for this project, or None when it does not load."""
    try:
        spec = importlib.util.spec_from_file_location("foreman_scan", SCANNER)
        scan = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(scan)
        return scan, scan.Owner(root)
    except Exception:  # whatever broke it, the text was not checked
        return None


def held(text, root):
    loaded = scanner(root)
    if not loaded:
        return "no scanner"
    scan, owner = loaded
    if any(scan.line_findings(line) for line in text.splitlines()):
        return "secret"
    if owner.term_in(text):
        return "owner term"
    return "home path" if any(scan.home_path(line) for line in text.splitlines()) else None


def due(items, recorded):
    found = []
    for item in items:
        card = recorded.get(item["marker"]) or {}
        stage = card.get("stage")
        if stage == "gone" or (item.get("only_existing") and not card.get("ref")):
            continue
        if stage is None or STAGES.index(stage) < STAGES.index(item["stage"]):
            found.append({**item, "ref": card.get("ref")})
    return found


def closed(view, types, recorded):
    """Whether the board owes this delivery nothing, not even once it is published."""
    return not due(wanted({**view, "published": True}, types), recorded)
