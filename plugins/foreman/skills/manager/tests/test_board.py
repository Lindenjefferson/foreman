"""board.py: the board's configuration and the cards a delivery should show."""
import os, shutil, subprocess, sys, tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import board

results = []
root = tempfile.mkdtemp(prefix="board_")


def check(name, ok, detail=""):
    results.append(bool(ok))
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(detail)[-400:]}")


def project(claude=None, local=None):
    for name, text in (("CLAUDE.md", claude), ("CLAUDE.local.md", local)):
        path = os.path.join(root, name)
        if os.path.exists(path):
            os.remove(path)
        if text is not None:
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(text)
    return board.config(root)


SHARED = ("# App\n\n## Quadro de tarefas\n\n- Ferramenta: Exemplo\n- Chave do espaço (a do quadro): `APP`\n"
          "- Colunas: backlog=Backlog, planejado=Planejado, fazendo=Em andamento, feito=Feito\n"
          "- Tipos: épico=Epic, história=História, tarefa=Tarefa, bug=Bug\n\n## Outra\n\n- Ferramenta: martelo\n")
LOCAL = "# Local\n\n## Quadro de tarefas\n\n- Site: exemplo.test\n- Servidor: `mcp__exemplo`\n- Padrão de cards: nenhum\n"

# config
check("no CLAUDE.md: none", project()["state"] == "none", project())
got = project("# App\n")
check("section missing: unanswered", got["state"] == "unanswered" and got["unfilled"] == [
    {"file": "CLAUDE.md", "line": None}], got)
got = project("## Quadro de tarefas\n\n- Ferramenta: _(o nome)_\n- Chave do espaço: _(x)_\n")
check("placeholders: unanswered, each line named once, the missing ones too", got["state"] == "unanswered"
      and [row["line"] for row in got["unfilled"]] == ["Ferramenta", "Chave do espaço", "Colunas", "Tipos"], got)
for answer in ("- Ferramenta: não tem quadro", "- Ferramenta: Não temos quadro", "- Ferramenta: nenhum",
               "Não temos quadro.", '- Ferramenta: "não tem quadro"', "- Ferramenta: “não tem quadro”",
               "- Ferramenta: 'nenhum'", "- Ferramenta: n/a", "- Ferramenta: ainda não temos",
               "Este projeto não tem quadro.", "- **Ferramenta:** não tem quadro"):
    got = project(f"## Quadro de tarefas\n\n{answer}\n- Colunas: _(x)_\n")
    check(f"no board in other words: {answer}", got["state"] == "none" and not got["unfilled"], got)
got = project(SHARED, LOCAL)
check("filled: on, with the four columns and types", got["state"] == "on" and not got["unfilled"]
      and got["columns"] == {"backlog": "Backlog", "planned": "Planejado", "doing": "Em andamento", "done": "Feito"}
      and got["types"] == {"epic": "Epic", "story": "História", "task": "Tarefa", "bug": "Bug"}, got)
check("filled: tool, space, site and server without backticks, no standard", (got["tool"], got["space"], got["site"],
      got["server"], got["standard"]) == ("Exemplo", "APP", "exemplo.test", "mcp__exemplo", None), got)
for note in ("Não apagar cards do quadro à mão.", "- Sem mexer nas colunas do quadro sem avisar"):
    got = project(SHARED.replace("- Ferramenta: Exemplo", f"{note}\n- Ferramenta: Exemplo"), LOCAL)
    check(f"a note about the board does not turn it off: {note}", got["state"] == "on", got)
got = project("## Quadro de tarefas\n\nOnde o dono acompanha.\nSem quadro, a primeira linha diz que não tem.\n\n"
              "- Ferramenta: _(x)_\n")
check("the template's prose, wrapped, is no answer", got["state"] == "unanswered", got)
got = project(SHARED.replace("épico=Epic", 'épico="nenhum"'), LOCAL.replace("nenhum", '"nenhum"'))
check("quotes are no part of a value", got["types"]["epic"] == "nenhum" and got["standard"] is None, got)
for local in (None, "# Local\n"):
    got = project(SHARED, local)
    check("CLAUDE.local.md empty: unanswered, only its lines", got["state"] == "unanswered"
          and {row["file"] for row in got["unfilled"]} == {"CLAUDE.local.md"}, got)
got = project(SHARED.replace("feito=Feito", "pronto=Feito"), LOCAL)
check("a stage with no column is unfilled", got["state"] == "unanswered" and got["unfilled"] == [
    {"file": "CLAUDE.md", "line": "Colunas"}], got)
got = project(SHARED.replace("- Tipos", "- Servidor: mcp__outro\n- Tipos"), LOCAL.replace("`mcp__exemplo`", "_(x)_"))
check("a Servidor in CLAUDE.md is ignored", got["server"] is None and got["unfilled"] == [
    {"file": "CLAUDE.local.md", "line": "Servidor"}], got)
for bad in ("mcp__a, Bash", "mcp__a b", "Bash"):
    got = project(SHARED, LOCAL.replace("`mcp__exemplo`", bad))
    check(f"a Servidor that is not one MCP server is unfilled: {bad}", got["state"] == "unanswered"
          and got["server"] is None, got)

# marker
check("marker", board.marker("app", "login", "a1b2c3", "T1") == "foreman:app/login/a1b2c3#T1")

# wanted
TYPES = {"epic": "Epic", "story": "História", "task": "Tarefa", "bug": "Bug"}
PLAN = "# Login novo\n\n### T1\n\nGoal: entrar\n- AC-T1-1: entra\n- AC-T1-2: sai\n- AC-T10-1: outra\n"


def view(**over):
    return {"slug": "login", "project": "app", "board_id": "a1b2c3", "branch": "feat/x", "plan": "docs/plans/login.md",
            "plan_text": PLAN, "goals": {"T1": "entrar", "T2": "x" * 300}, "approved": True, "cycles": {}, "started": [],
            "claimed_before_plan": False, "deferred": [], "sensitive": False, "published": False, "version": None, **over}


def shape(items):
    return [(item["item"], item["stage"], item["type"]) for item in items]


def late(decision, **over):
    return {"id": "D1", "text": "um achado", "decision": decision, "bug": False, "marker": None, **over}


CYCLES = {"c1": ["T1", "T2"], "c2": ["T3"]}
for started in ([], ["T1"]):
    got = board.wanted(view(started=started), TYPES)
    check(f"approved, no scope: the epic planned ({started})", shape(got) == [("epic", "planned", "epic")], got)
got = board.wanted(view(cycles=CYCLES, started=["T1"]), TYPES)
check("a cycle moves together", shape(got) == [("epic", "doing", "epic"), ("T1", "doing", "story"),
      ("T2", "doing", "story"), ("T3", "planned", "story")], got)
check("each item has its marker", got[1]["marker"] == "foreman:app/login/a1b2c3#T1", got)
check("the task's card: goal, criteria of that task only, origin", got[1]["title"] == "entrar"
      and "AC-T1-1: entra" in got[1]["text"] and "AC-T1-2: sai" in got[1]["text"] and "AC-T10-1" not in got[1]["text"]
      and "Origem: docs/plans/login.md, T1" in got[1]["text"], got[1])
check("a long title without a space is cut at 120", len(got[2]["title"]) == 120, got[2]["title"])
check("a long word near the start does not leave a title of one word", len(board.cut("Corrigir " + "x" * 200)) == 120)
check("a marker never closes the quotes of the command it goes in", board.marker("p'1", "it's; echo x", "a1b2c3", "T1")
      == "foreman:p-1/it-s-echo-x/a1b2c3#T1", board.marker("p'1", "it's; echo x", "a1b2c3", "T1"))
for name, none in (("N/A Tracker", False), ("n/atlas", False), ("None Board", False), ("n/a", True), ("none", True),
                   ("nenhum", True), ("não tem quadro", True)):
    check(f"a tool called {name}: no board is {none}", board.no_board(name) == none)
words = board.cut("palavra " * 30)
check("a long title ends at a whole word, with no mark that invites completing it",
      words == " ".join(["palavra"] * 15), words)
check("no Goal: the id is the title", got[3]["title"] == "T3", got[3])
check("the epic's title and undecided version", got[0]["title"] == "Login novo"
      and "Versão: a definir" in got[0]["text"], got[0])
check("the plan names the version", "Versão: 2.1.0" in board.wanted(
    view(plan_text="# X\n\n**Versão:** 2.1.0\n"), TYPES)[0]["text"])
check("the recorded version wins", "Versão: 2.2.0" in board.wanted(
    view(plan_text="# X\n\nVersion: 2.1.0\n", version="2.2.0"), TYPES)[0]["text"])
check("a plan with no title: the slug", board.wanted(view(plan_text=""), TYPES)[0]["title"] == "login")
got = board.wanted(view(cycles={"c1": ["T1"]}, started=["T1", "fix-1", "cleanup"]), TYPES)
check("fix-N and cleanup make no card", [item["item"] for item in got] == ["epic", "T1"], got)
for branch, kind in (("fix/x", "bug"), ("feat/x", "story"), (None, "story")):
    got = board.wanted(view(plan=None, plan_text="", approved=False, started=["T1"], branch=branch), TYPES)
    check(f"a small delivery is one card ({branch})", shape(got) == [("delivery", "doing", kind)], got)
got = board.wanted(view(started=["T1"], claimed_before_plan=True, cycles=CYCLES), TYPES)
check("a small delivery that gained a plan keeps its one card", [i["item"] for i in got] == ["delivery"], got)
check("nothing started, no plan: nothing", board.wanted(view(approved=False, plan=None), TYPES) == [])
for bug, kind in ((False, "task"), (True, "bug")):
    got = board.wanted(view(deferred=[late("moved to proxima: depois", bug=bug)]), TYPES)
    check(f"moved to: backlog, {kind}", shape(got)[1:] == [("D1", "backlog", kind)], got)
got = board.wanted(view(deferred=[late("Moved to proxima: depois", marker="foreman:app/a/1#D9")]), TYPES)
check("a carried item keeps its marker", got[1]["marker"] == "foreman:app/a/1#D9", got)
check("fixed, not published: nothing", len(board.wanted(view(deferred=[late("fixed in fix-2")]), TYPES)) == 1)
got = board.wanted(view(deferred=[late("fixed in fix-2")], published=True), TYPES)
check("fixed and published: done, only an existing card", got[1]["stage"] == "done" and got[1]["only_existing"], got)
for decision in ("discarded: não vale", None):
    check(f"no item for {decision}", len(board.wanted(view(deferred=[late(decision)]), TYPES)) == 1)
got = board.wanted(view(cycles=CYCLES, started=["T1"], published=True, version="1.2.0",
                        deferred=[late("moved to proxima: x")]), TYPES)
check("published: all done with the version, the moved one stays in the backlog",
      [item["stage"] for item in got] == ["done"] * 4 + ["backlog"] and got[1]["version"] == "1.2.0"
      and got[4]["version"] is None, got)
for word in ("nenhum", "Nenhum"):
    got = board.wanted(view(cycles=CYCLES), {**TYPES, "epic": word})
    check(f"a tool with no epic ({word})", [item["item"] for item in got] == ["T1", "T2", "T3"], got)
got = board.wanted(view(deferred=[late("moved to proxima: segredo")], sensitive=True), TYPES)[1]
check("sensitive: only the id and where to read it", got["title"] == "Item adiado D1"
      and got["text"] == "D1: ver o relatório da entrega login, no commit da versão dela", got)

# due and closed
ITEMS = board.wanted(view(cycles={"c1": ["T1"]}, started=["T1"]), {**TYPES, "epic": "nenhum"})
MARK = ITEMS[0]["marker"]
got = board.due(ITEMS, {MARK: {"ref": "APP-1", "stage": "planned"}})
check("behind: due, with its card", len(got) == 1 and got[0]["ref"] == "APP-1", got)
check("never recorded: due, with no card", board.due(ITEMS, {})[0]["ref"] is None)
for stage in ("doing", "done", "gone"):
    check(f"recorded {stage}: not due", board.due(ITEMS, {MARK: {"ref": "APP-1", "stage": stage}}) == [])
fixed = board.wanted(view(approved=False, deferred=[late("fixed in fix-2")], published=True), TYPES)
check("only_existing with no card: not due", board.due(fixed, {}) == [])
check("only_existing with a card: due", len(board.due(fixed, {fixed[0]["marker"]: {"ref": "A-1", "stage": "backlog"}})) == 1)
whole = view(cycles={"c1": ["T1"]}, started=["T1"], deferred=[late("moved to proxima: x")])
marks = [item["marker"] for item in board.wanted(whole, TYPES)]
done = {marks[0]: {"ref": "A-1", "stage": "done"}, marks[1]: {"ref": "A-2", "stage": "gone"},
        marks[2]: {"ref": "A-3", "stage": "backlog"}}
check("closed: nothing left even once published", board.closed(whole, TYPES, done))
check("open: a card still doing", not board.closed(whole, TYPES, {**done, marks[0]: {"ref": "A-1", "stage": "doing"}}))

# held
terms = os.path.join(root, "termos")
subprocess.run(["git", "init", "-q", root], check=True)


def owner(text):
    with open(terms, "w", encoding="utf-8") as handle:
        handle.write(text)
    subprocess.run(["git", "-C", root, "config", "foreman.terms", terms], check=True)
    board.scanner.cache_clear()


KEY, HOME = "AKIA" + "ABCDEFGHIJKLMNOP", "C:/Users/" + "fulano/projetos"
owner("Fulano Ltda\n")
for name, text, why in (("a secret", f"usar\na chave {KEY}", "secret"), ("an owner term", "para a fulano ltda", "owner term"),
                        ("a home path", f"ler de {HOME}", "home path"), ("plain text", "entrar com senha", None)):
    check(f"held: {name}", board.held(text, root) == why, board.held(text, root))
owner("")
check("with no terms, only secrets and home paths", board.held("para a fulano ltda", root) is None
      and board.held(KEY, root) == "secret" and board.held(HOME, root) == "home path")
kept, board.SCANNER = board.SCANNER, os.path.join(root, "nenhum.py")
board.scanner.cache_clear()
check("a scanner that does not load holds everything", board.held("entrar", root) == "no scanner")
board.SCANNER = kept
board.scanner.cache_clear()

# the kickoff's templates
KICKOFF = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "kickoff", "templates")


def template(name):
    try:
        with open(os.path.join(KICKOFF, name), encoding="utf-8") as handle:
            return handle.read()
    except OSError:
        return ""


got = project(template("CLAUDE.md"))
check("the CLAUDE.md template is unanswered, with every shared line", got["state"] == "unanswered" and [
    row["line"] for row in got["unfilled"]] == ["Ferramenta", "Chave do espaço", "Colunas", "Tipos"]
    and all(f"- {label}" in template("CLAUDE.md").split("## Quadro de tarefas")[-1] for label, _ in board.SHARED), got)
got = project(SHARED, template("CLAUDE.local.md"))
check("the CLAUDE.local.md template is unanswered, with every local line", got["state"] == "unanswered" and [
    row["line"] for row in got["unfilled"]] == ["Site", "Servidor", "Padrão de cards"]
    and all(f"- {label}" in template("CLAUDE.local.md").split("## Quadro de tarefas")[-1] for label, _ in board.LOCAL), got)
check("the board agent reaches one server and nothing else",
      "\ntools: ToolSearch, {{SERVIDOR}}\n" in template("foreman-board.md"), template("foreman-board.md")[:300])
blocks = [block.splitlines() for block in template("gitignore").split("\n\n")]
check("its file is ignored in a block of its own, which the kickoff adds to an existing .gitignore", any(
    len(block) == 2 and block[0].startswith("#") and block[1] == ".claude/agents/foreman-board.md" for block in blocks), blocks)

shutil.rmtree(root, ignore_errors=True)
print("ALL PASS" if all(results) else f"{results.count(False)} FAILED")
sys.exit(0 if all(results) else 1)
