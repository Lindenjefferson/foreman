"""ledger.py board: the cards each delivery owes the project's task board, and the record of what was done."""
import glob

from ledger_testlib import *

FOLDER = os.path.join(repo, ".superpowers")
MAIN = os.path.join(FOLDER, "ledger.jsonl")
SECTION = ("# App\n\n## Quadro de tarefas\n\n- Ferramenta: Exemplo\n- Chave do espaço: APP\n"
           "- Colunas: backlog=Backlog, planejado=Planejado, fazendo=Fazendo, feito=Feito\n"
           "- Tipos: épico=Épico, história=História, tarefa=Tarefa, bug=Bug\n")
LOCAL = "## Quadro de tarefas\n\n- Site: exemplo.test\n- Servidor: mcp__exemplo\n- Padrão de cards: nenhum\n"
PLAN = "# Login novo\n\n### T1\n\nGoal: entrar\n\n- **AC-T1-1** entra\n\n### T2\n\nGoal: sair\n\n### T3\n\nGoal: voltar\n"


def put(path, text):
    path = os.path.join(repo, path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def fresh(configured=True):
    """No delivery, no report, on main; the project has a board or has not answered yet."""
    git(repo, "checkout", "-q", "main")
    for path in glob.glob(os.path.join(FOLDER, "*.jsonl")) + glob.glob(os.path.join(FOLDER, "board-sync*")):
        if path != LEGACY:
            os.remove(path)
    shutil.rmtree(os.path.join(repo, "docs", "quality-reports"), ignore_errors=True)
    put("CLAUDE.md", SECTION if configured else "# App\n")
    put("CLAUDE.local.md", LOCAL)
    put("docs/plano.md", PLAN)


def board(*args, ledger=None):
    out = run("board", "--json", *args, ledger=ledger)
    return json.loads(out.stdout) if out.returncode == 0 and out.stdout.startswith("{") else {"error": out.stdout + out.stderr}


def lines(path=MAIN):
    with open(path, encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def ids(path=MAIN):
    return [entry["id"] for entry in lines(path) if entry["type"] == "board" and "id" in entry]


def names(found):
    return [(item["item"], item["stage"]) for item in found.get("items", [])] if "items" in found else found


def moved_report(text, target, number=1):
    put(f"docs/quality-reports/2026-01-0{number}-x.md", f"# R\n\n## Deferred\n\n- D1 {text} -> moved to {target}: depois\n")


def archived(slug):
    return os.path.join(FOLDER, f"ledger-{slug}.jsonl")


# the identifier
fresh()
run("start", "--slug", "a")
first = ids()
check("start gives the ledger an id of 6 characters", len(first) == 1 and re.fullmatch(r"[0-9a-f]{6}", first[0]), first)
board()
check("board writes no second id", ids() == first, ids())
run("start", "--slug", "a", "--archive")
check("the same slug again has another id", ids() and ids() != first, ids())
fresh(configured=False)
run("start", "--slug", "a")
check("no answer yet: no id", ids() == [], ids())
got = board()
check("no answer yet: unanswered, nothing listed or written", got.get("state") == "unanswered" and got["items"] == []
      and got["unfilled"] == [{"file": "CLAUDE.md", "line": None}] and ids() == [], got)
check("no answer yet: a record is refused", run("board", "--card", "T1", "--stage", "doing", "--ref", "A-1").returncode != 0)
put("CLAUDE.md", SECTION)
before = open(MAIN, encoding="utf-8").read()
run("status")
check("status writes nothing", open(MAIN, encoding="utf-8").read() == before)
board()
check("answered after the start: the first board gives the id", len(ids()) == 1, ids())
fresh()
run("start", "--slug", "a")
run("start", "--slug", "b", "--next")
prepared = os.path.join(FOLDER, "next-b.jsonl")
kept = ids(prepared)
run("plan", "--path", "docs/plano.md", ledger=prepared)
got = board()
check("a preparation with its plan approved shows its epic", [(i["item"], i["stage"], i["ledger"]) for i in got["items"]]
      == [("epic", "planned", os.path.abspath(prepared))], got)
out = run("board", "--card", "epic", "--stage", "planned", "--ref", "A-1", ledger=prepared)
check("board is taken in a preparation", out.returncode == 0 and names(board()) == [], out.stderr)
run("start", "--slug", "b", "--archive")
check("the promotion keeps the id and the record", ids() == kept and len(kept) == 1 and names(board()) == [], ids())

# no board, no delivery
fresh()
put("CLAUDE.md", "## Quadro de tarefas\n\n- Ferramenta: não tem quadro\n")
run("start", "--slug", "a")
run("claim", "--task", "T1")
before = lines()
for args in ([], ["--card", "T1", "--stage", "doing", "--ref", "A-1"], ["--drop"]):
    out = run("board", *args)
    check(f"no board: exit 0, says so, writes nothing {args}", out.returncode == 0 and "no board" in out.stdout
          and lines() == before, out.stdout + out.stderr)
check("no board: status is silent", "board" not in run("status").stdout and status()["board"]["state"] == "none")
fresh()
for args in (["--card", "T1", "--stage", "doing", "--ref", "A-1"], []):
    out = run("board", *args)
    check(f"no delivery: refused {args}", out.returncode != 0 and "no delivery started" in out.stderr
          and not os.path.exists(MAIN), out.stderr)
check("a start still works after it", run("start", "--slug", "a").returncode == 0)

# the stages and the record
fresh()
run("start", "--slug", "login", "--plan", "docs/plano.md")
check("plan approved: the epic planned", names(board()) == [("epic", "planned")], board())
run("scope", "--cycle", "1", "--tasks", "T1,T2")
run("scope", "--cycle", "2", "--tasks", "T3")
run("claim", "--task", "T1")
got = board()
check("the cycle moves together", names(got) == [("epic", "doing"), ("T1", "doing"), ("T2", "doing"), ("T3", "planned")], got)
check("the goal and the criterion reach the card", got["items"][1]["title"] == "entrar"
      and "AC-T1-1 entra" in got["items"][1]["text"], got["items"][1])
check("the marker names project, slug and id", got["items"][1]["marker"]
      == f"foreman:{os.path.basename(repo)}/login/{ids()[0]}#T1", got["items"][1])
check("the configuration goes along for the agent", got["config"]["server"] == "mcp__exemplo"
      and got["config"]["columns"]["doing"] == "Fazendo" and got["config"]["space"] == "APP", got["config"])
for name, args in (("an item that does not exist", ["--card", "T9", "--ref", "A-1"]),
                   ("a ref with a space", ["--card", "T1", "--ref", "A 1"]),
                   ("a ref with 61 characters", ["--card", "T1", "--ref", "a" * 61]),
                   ("a ref with a line break", ["--card", "T1", "--ref", "A-1\n"]),
                   ("a ref that starts as an option", ["--card", "T1", "--ref=-rf"]),
                   ("no ref for a card never recorded", ["--card", "T1"])):
    check(f"refused: {name}", run("board", *args, "--stage", "doing").returncode != 0)
check("recorded", run("board", "--card", "T1", "--stage", "doing", "--ref", "A-1").returncode == 0)
check("a recorded item leaves the list", "T1" not in [i["item"] for i in board()["items"]])
check("refused: a ref already tied to another item",
      run("board", "--card", "T2", "--stage", "doing", "--ref", "A-1").returncode != 0)
check("gone needs no ref and is never due again", run("board", "--card", "T2", "--stage", "gone").returncode == 0
      and "T2" not in [i["item"] for i in board()["items"]])
check("--stage with no --card is refused", run("board", "--stage", "doing").returncode != 0)

# orphans
run("board", "--card", "T3", "--stage", "planned", "--ref", "A-3")
run("scope", "--cycle", "2", "--tasks", "")
run("defer", "--text", "achado", "--recommend", "depois")
run("resolve", "--id", "D1", "--decision", "moved to outra: depois")
check("moved to another delivery: a task in the backlog", ("D1", "backlog") in names(board()), board())
run("board", "--card", "D1", "--stage", "backlog", "--ref", "A-4")
run("resolve", "--id", "D1", "--decision", "discarded: não vale")
got = board()
check("a task out of the scope and a discarded item with a card are orphans", sorted(
    (o["item"], o["ref"]) for o in got["orphans"]) == [("D1", "A-4"), ("T3", "A-3")]
    and not {"D1", "T3"} & {i["item"] for i in got["items"]}, got)
run("board", "--card", "T3", "--stage", "gone")
check("an orphan recorded as gone leaves", [o["item"] for o in board()["orphans"]] == ["D1"], board()["orphans"])

# several ledgers
run("start", "--slug", "outra", "--archive", "--plan", "docs/plano.md")
run("scope", "--cycle", "1", "--tasks", "T1,T3")
got = board()
check("the archived one is still listed, with its path", ("epic", os.path.abspath(archived("login"))) in [
    (i["item"], i["ledger"]) for i in got["items"]], got)
check("the same id in two ledgers asks for --ledger", run("board", "--card", "T1", "--stage", "doing", "--ref",
                                                          "B-1").returncode != 0)
check("--ledger records in the archived one", run("board", "--card", "epic", "--stage", "doing", "--ref", "A-9",
      ledger=archived("login")).returncode == 0 and lines(archived("login"))[-1]["ref"] == "A-9")
put(".superpowers/ledger-velha.jsonl", json.dumps({"type": "start", "slug": "velha", "base": "x", "at": "2026-01-01T00:00:00+00:00"})
    + "\n" + json.dumps({"type": "claim", "task": "T1", "at": "2026-01-01T00:00:00+00:00"}) + "\n")
put(".superpowers/ledger-ruim.jsonl", "{\n")
got = board()
check("an archived one with no id is not listed, a corrupt one is named, the others go on", got["unreadable"] == [
    os.path.abspath(archived("ruim"))] and os.path.abspath(archived("velha")) not in [i["ledger"] for i in got["items"]]
    and got["items"], got)
check("--drop is refused for the current delivery", run("board", "--drop").returncode != 0)
check("--drop stops following an archived one", run("board", "--drop", ledger=archived("login")).returncode == 0
      and os.path.abspath(archived("login")) not in [i["ledger"] for i in board()["items"] + board()["orphans"]])

# published
def deliver(version=None, slug="pub"):
    """A small delivery, through the gate, on a branch of its own."""
    git(repo, "checkout", "-q", "-B", f"feat/{slug}", "main")
    run("start", "--slug", slug, "--base", "main", "--archive")
    run("claim", "--task", "T1")
    git(repo, "commit", "-q", "--allow-empty", "-m", slug)
    add("dev", "DONE", "T1")
    run("gate", "--verdict", "READY", *(["--version", version] if version else []))


for version in ("1.2.0", None):
    fresh()
    deliver(version)
    check(f"not integrated: the one card doing ({version})", names(board()) == [("delivery", "doing")], board())
    git(repo, "checkout", "-q", "main")
    git(repo, "merge", "-q", "--ff-only", "feat/pub")
    if version:
        check("integrated with no tag: still doing", names(board()) == [("delivery", "doing")], board())
        git(repo, "tag", "v1.2.0")
        check("with the tag: done, with the version", [(i["stage"], i["version"]) for i in board()["items"]]
              == [("done", "1.2.0")], board())
    else:
        put("CLAUDE.md", SECTION + "\n## Comandos\n\n- Versão: `VERSION`\n")
        check("no version recorded: integrated is enough, even if the project gains the line later",
              names(board()) == [("delivery", "done")], board())
    run("board", "--card", "delivery", "--stage", "done", "--ref", "P-1")
    run("start", "--slug", "depois", "--archive")
    check("a closed archived one is not listed", names(board()) == [], board())

# a published plan that left the repository
OTHER = "# Outra\n\n### T1\n\nGoal: outra coisa\n"
for version, later in (("2.0.0", None), (None, None), ("2.1.0", OTHER), (None, OTHER)):
    fresh()
    git(repo, "checkout", "-q", "-B", "feat/saiu", "main")
    put("docs/plans/saiu.md", PLAN)
    git(repo, "add", "docs/plans/saiu.md")
    git(repo, "commit", "-q", "-m", "plano")
    run("start", "--slug", "saiu", "--base", "main", "--plan", os.path.join(repo, "docs", "plans", "saiu.md"))
    run("scope", "--cycle", "1", "--tasks", "T1")
    run("claim", "--task", "T1")
    git(repo, "commit", "-q", "--allow-empty", "-m", "T1")
    add("dev", "DONE", "T1")
    run("gate", "--verdict", "READY", *(["--version", version] if version else []))
    if version:
        git(repo, "tag", f"v{version}", "main~1" if later else "main")
        put("docs/plans/saiu.md", PLAN.replace("entrar", "entrar já"))
        check(f"before it is published the file on disk counts, whatever the tag holds ({version})",
              [i["title"] for i in board()["items"]] == ["Login novo", "entrar já"], board())
        git(repo, "checkout", "-q", "--", "docs/plans/saiu.md")
        git(repo, "tag", "-d", f"v{version}")
    git(repo, "checkout", "-q", "main")
    git(repo, "merge", "-q", "--ff-only", "feat/saiu")
    if version:
        git(repo, "tag", f"v{version}")
    git(repo, "rm", "-q", "docs/plans/saiu.md")
    git(repo, "commit", "-q", "-m", "sai o plano publicado")
    if later:
        put("docs/plans/saiu.md", later)
    got = board()
    check(f"the cards keep the published plan's titles (version {version}, path reused: {bool(later)})",
          [(i["item"], i["stage"], i["title"]) for i in got.get("items", [])]
          == [("epic", "done", "Login novo"), ("T1", "done", "entrar")]
          and "AC-T1-1 entra" in got["items"][1]["text"], got)
    shutil.rmtree(os.path.join(repo, "docs", "plans"), ignore_errors=True)

# a sync in flight while the delivery is archived
fresh()
for slug in ("a", "b"):
    run("start", "--slug", slug, "--archive")
    run("claim", "--task", "T1")
    if slug == "a":
        listed = board()["items"][0]
out = run("board", "--card", listed["marker"], "--stage", "doing", "--ref", "K-1")
check("a record by marker, made after the archive, lands in the delivery it was listed for", out.returncode == 0
      and lines(archived("a"))[-1].get("ref") == "K-1" and [(i["item"], i["ledger"]) for i in board()["items"]]
      == [("delivery", os.path.abspath(MAIN))], out.stderr + str(board()))
check("a marker of no delivery is refused", run("board", "--card", "foreman:x/y/z#T1", "--stage", "gone").returncode != 0)
fresh()
run("start", "--slug", "a")
run("start", "--slug", "b", "--next")
run("plan", "--path", "docs/plano.md", ledger=prepared)
listed = board()["items"][0]
run("start", "--slug", "b", "--archive")
check("and one listed in a preparation, after its promotion", run("board", "--card", listed["marker"], "--stage", "planned",
      "--ref", "K-2").returncode == 0 and names(board()) == [], board())

# a deferred item carried on
fresh()
run("start", "--slug", "a")
run("defer", "--text", "achado um", "--recommend", "x", "--bug")
run("resolve", "--id", "D1", "--decision", "moved to b: depois")
origin = board()["items"]
check("defer --bug: a bug in the backlog", [(i["type"], i["stage"]) for i in origin] == [("bug", "backlog")], origin)
run("start", "--slug", "c", "--next")
run("board", "--card", "D1", "--stage", "backlog", "--ref", "A-1", ledger=MAIN)
moved_report("achado um", "b")
put(".superpowers/ledger-ruim.jsonl", "{\n")
out = run("start", "--slug", "b", "--archive")
check("a corrupt archived ledger does not lose the carried items", out.returncode == 0 and "carried 1" in out.stdout,
      out.stdout + out.stderr)
run("defer", "--text", "outro", "--recommend", "x")
carried = [entry for entry in lines() if entry["type"] == "defer"][0]
check("the carried item keeps its marker and bug", carried.get("marker") == origin[0]["marker"] and carried.get("bug"), carried)
check("undecided here: nobody lists it, no orphan, status owes nothing", names(board()) == [] and board()["orphans"] == []
      and status()["board"]["due"] == 0, board())
out = run("board", "--card", "D1", "--stage", "backlog", "--ref", "A-1", ledger=archived("a"))
check("a record through the origin ledger lands in the one that holds it now", out.returncode == 0
      and lines()[-1].get("ref") == "A-1" and lines()[-1].get("marker") == origin[0]["marker"], out.stderr)
run("resolve", "--id", "D1", "--decision", "moved to c: depois")
check("moved again with its card recorded: nothing is due", names(board()) == [] and status()["board"]["due"] == 0, board())
moved_report("achado um (moved here by docs/quality-reports/2026-01-01-x.md)", "c", 2)
run("start", "--slug", "c", "--archive")
carried = [entry for entry in lines() if entry["type"] == "defer"][0]
check("through an intermediate delivery the marker stays", carried.get("marker") == origin[0]["marker"], carried)
git(repo, "checkout", "-q", "-B", "feat/c")
run("resolve", "--id", "D1", "--decision", "moved to d: depois")
run("board", "--card", "D1", "--stage", "gone")
check("the last to start holds it, though prepared before the other", lines()[-1].get("stage") == "gone"
      and names(board()) == [], lines()[-1])
fresh()
run("start", "--slug", "a")
run("defer", "--text", "achado dois", "--recommend", "x")
run("resolve", "--id", "D1", "--decision", "moved to a próxima entrega (b): depois")
mark = board()["items"][0]["marker"]
run("board", "--card", "D1", "--stage", "backlog", "--ref", "A-2")
moved_report("achado dois", "a próxima entrega (b)")
run("start", "--slug", "b", "--archive")
carried = [entry for entry in lines() if entry["type"] == "defer"][0]
check("moved to a delivery named in prose: the carried item keeps its marker and card", carried.get("marker") == mark
      and lines()[-1].get("ref") == "A-2" and lines()[-1].get("marker") == mark, lines())
run("resolve", "--id", "D1", "--decision", "moved to c: depois")
check("and moving it on asks for no second card", names(board()) == [], board())
fresh()
for slug, target, card in (("z", "some day", "Z-1"), ("a", "b: y", "A-1")):
    run("start", "--slug", slug, "--archive")
    run("defer", "--text", "igual", "--recommend", "x")
    run("resolve", "--id", "D1", "--decision", f"moved to {target}")
    mark = board()["items"][0]["marker"] if slug == "z" else [i for i in board()["items"] if "/a/" in i["marker"]][0]["marker"]
    run("board", "--card", mark, "--stage", "backlog", "--ref", card)
moved_report("igual", "b")
run("start", "--slug", "b", "--archive")
check("a delivery named by slug wins over the same text moved in prose", lines()[-1].get("ref") == "A-1"
      and lines()[-1].get("marker") == mark, lines()[-1])
fresh()
for slug in ("a", "b"):
    run("start", "--slug", slug, "--archive")
    run("defer", "--text", "igual", "--recommend", "x")
    run("resolve", "--id", "D1", "--decision", "moved to z: depois")
moved_report("igual", "z")
run("start", "--slug", "z", "--archive")
check("two origins with the same text: a marker of its own", "marker" not in [
    entry for entry in lines() if entry["type"] == "defer"][0])

# status
fresh()
put("CLAUDE.md", "# App\n")
run("start", "--slug", "a", "--plan", "docs/plano.md")
run("scope", "--cycle", "1", "--tasks", "T1,T2")
plain = status()
check("status: unanswered, named once", plain["board"] == {"state": "unanswered", "unfilled": [
    {"file": "CLAUDE.md", "line": None}], "due": 0, "last_failure": None}
    and len(re.findall(r"^board:", run("status").stdout, re.M)) == 1, plain["board"])
put("CLAUDE.md", SECTION)
put("CLAUDE.local.md", "# Local\n")
shown = re.findall(r"^board:.*$", run("status").stdout, re.M)[0]
check("a new machine is asked only for its own lines", "has a task board" not in shown and "Servidor" in shown, shown)
put("CLAUDE.local.md", LOCAL)
got = status()
check("status: the count of the current delivery", got["board"]["state"] == "on" and got["board"]["due"] == 3, got["board"])
check("status: one line", re.findall(r"^board:.*$", run("status").stdout, re.M) != []
      and "3" in re.findall(r"^board:.*$", run("status").stdout, re.M)[0], run("status").stdout)
check("the board never enters pending, steps, the gate or the parallel settings", all(
    got[key] == plain[key] for key in ("pending", "steps", "ready_for_gate"))
    and all(got["settings"][key] == plain["settings"][key] for key in ("together", "idle")), got["pending"])

# a worktree that does not integrate
tree = os.path.join(worktrees, "frente")
git(repo, "worktree", "add", "-q", tree)
for name in ("CLAUDE.md", "CLAUDE.local.md"):
    shutil.copy(os.path.join(repo, name), tree)
other = os.path.join(tree, ".superpowers", "ledger.jsonl")
run("start", "--slug", "frente", ledger=other, cwd=tree)
check("a ledger outside the main worktree: the integrating session syncs", ids(other) == []
      and json.loads(run("status", "--json", ledger=other, cwd=tree).stdout)["board"]["state"] == "elsewhere"
      and "elsewhere" in run("board", "--json", ledger=other, cwd=tree).stdout)
git(repo, "worktree", "remove", "--force", tree)

# an older ledger
fresh()
for args in (("status",), ("board",), ("history", LEGACY)):
    out = run(*args, ledger=LEGACY)
    check(f"a ledger with no board entry still reads: {args[0]}", out.returncode == 0, out.stderr)

# one sync at a time
SYNC = os.path.join(FOLDER, "board-sync.json")


def begin():
    return run("board", "--begin")


def stale(text=None):
    put(".superpowers/board-sync.json", text or json.dumps({"at": "2026-01-01T00:00:00+00:00", "token": "velho"}))


fresh()
check("--begin with no delivery is refused", begin().returncode != 0 and not os.path.exists(SYNC))
run("start", "--slug", "a", "--plan", "docs/plano.md")
token = begin().stdout.strip()
check("--begin prints a token", re.fullmatch(r"[0-9a-f]{12}", token), token)
check("board says a sync is open", board().get("open") is True, board())
check("a second --begin is refused", begin().returncode != 0)
run("start", "--slug", "b", "--archive", "--plan", "docs/plano.md")
check("still refused after an archive", begin().returncode != 0)
check("--end with another token is refused", run("board", "--end", "outro").returncode != 0 and os.path.exists(SYNC))
check("--end closes it and records the tokens", run("board", "--end", token, "--tokens", "500").returncode == 0
      and not os.path.exists(SYNC) and lines()[-1].get("tokens") == 500 and board().get("open") is False, lines()[-1])
check("--end twice is refused", run("board", "--end", token).returncode != 0)
token = begin().stdout.strip()
check("a reason out of the list is refused", run("board", "--failed", "o conector caiu", "--token", token).returncode != 0
      and os.path.exists(SYNC))
check("--failed needs the token", run("board", "--failed", "login").returncode != 0 and os.path.exists(SYNC))
check("--failed closes it", run("board", "--failed", "login", "--token", token).returncode == 0 and not os.path.exists(SYNC))
check("the failure shows in status and in board", status()["board"]["last_failure"] == "login"
      and "login" in run("status").stdout and board()["last_failure"] == "login", status()["board"])
token = begin().stdout.strip()
run("board", "--end", token)
check("a sync that worked clears it", status()["board"]["last_failure"] is None, status()["board"])
for name, text in (("after 15 minutes", None), ("with a corrupt mark", "{"), ("with a mark of another shape", "[]")):
    stale(text)
    out = begin()
    check(f"--begin is taken {name}", out.returncode == 0, out.stderr)
check("the --end of the sync that lost its mark is refused and keeps the new one",
      run("board", "--end", "velho").returncode != 0 and os.path.exists(SYNC))
for name, prepare in (("no mark", lambda: os.remove(SYNC)), ("an expired mark", stale)):
    prepare()
    racing = [subprocess.Popen([sys.executable, LEDGER, "board", "--begin"], cwd=repo, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL) for _ in range(4)]
    codes = [process.wait() for process in racing]
    check(f"four at once with {name}: one passes", codes.count(0) == 1, codes)
os.remove(SYNC)
run("pause", "--text", "volto já")
out = begin()
check("refused while paused, saying so", out.returncode != 0 and "paused" in out.stderr, out.stderr)
run("resume")
run("mode", "autonomous")
out = begin()
check("refused in autonomous mode, saying so", out.returncode != 0 and "autonomous" in out.stderr and not os.path.exists(SYNC),
      out.stderr)

# the numbers
run("start", "--slug", "c", "--archive")
check("in autonomous mode nothing counts as late", lines()[0].get("board_late") == 0, lines()[0])
run("plan", "--path", "docs/plano.md")
put(".superpowers/ledger-ruim.jsonl", "{\n")
run("start", "--slug", "d", "--archive")
check("start counts the cards the earlier deliveries owe, a corrupt one aside", lines()[0].get("board_late") == 3, lines()[0])
run("start", "--slug", "e", "--next")
run("start", "--slug", "e", "--archive")
check("a promoted start counts them too", lines()[0].get("board_late") == 3, lines()[0])
add("dev", "DONE", "T1")
run("board", "--failed", "other", "--token", begin().stdout.strip())
run("board", "--end", begin().stdout.strip(), "--tokens", "70")
run("board", "--end", begin().stdout.strip(), "--tokens", "30")
out = json.loads(run("history", "--json", MAIN, LEGACY).stdout)
check("history sums them by version, zero for an older ledger", sorted(
    (group["board"] for group in out["versions"].values()), key=str) == [
    {"late": 0, "failed": 0, "tokens": 0}, {"late": 3, "failed": 1, "tokens": 100}], out)
check("history prints them", "board: 3 cards late, 1 sync failed, 100 tokens" in run("history", MAIN).stdout,
      run("history", MAIN).stdout)

# the text that leaves
fresh()
put("termos", "Fulano Ltda\nprojeto-termo\n")
git(repo, "config", "foreman.terms", os.path.join(repo, "termos"))
KEY, HOME = "AKIA" + "ABCDEFGHIJKLMNOP", "C:/Users/" + "fulano/projetos"
put("docs/projeto-termo.md", f"# Plano\n\n### T1\n\nGoal: usar {KEY}\n\n### T2\n\nGoal: para a Fulano Ltda\n\n### T3\n\n"
    f"Goal: ler {HOME}\n\n### T4\n\nGoal: entrar\n")
run("start", "--slug", "projeto-termo", "--plan", os.path.join(repo, "docs", "projeto-termo.md"))
run("scope", "--cycle", "1", "--tasks", "T1,T2,T3,T4")
out = run("board", "--json")
got = json.loads(out.stdout)
check("a secret, an owner term and a home path are held, each with its reason", [(h["item"], h["why"]) for h in got["held"]]
      == [("T1", "secret"), ("T2", "owner term"), ("T3", "home path")], got["held"])
check("a term that is only in the slug holds nothing, nor does a plan recorded with its full path",
      names(got) == [("epic", "planned"), ("T4", "planned")]
      and "Origem: docs/projeto-termo.md, T4" in got["items"][1]["text"], got["items"])
shown = out.stdout + run("board").stdout
check("what is held is never printed", not any(text in shown for text in (KEY, "Fulano Ltda", HOME)), shown)
run("defer", "--text", "achado", "--recommend", "x")
run("resolve", "--id", "D1", "--decision", "moved to b: depois")
check("held cards count as late in status", status()["board"]["due"] == 6, status()["board"])
put("termos", "segunda-termo\n")
moved_report("achado", "segunda-termo")
run("start", "--slug", "segunda-termo", "--archive")
run("resolve", "--id", "D1", "--decision", "moved to c: depois")
got = board()
check("nor does the slug of the delivery that carries the item on", ("D1", "backlog") in names(got), got)

print("ALL PASS" if all(results) else f"{results.count(False)} FAILED")
sys.exit(0 if all(results) else 1)
