# heads, the gate, processes, the full qa, memory between projects, fix rounds; ledger_testlib.py has what every file shares.
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ledger_testlib import *  # noqa: E402,F403


# The head of a run is the one its report reviewed or tested, not whatever the ledger's checkout holds
TRACE = ".superpowers/trace.jsonl"
run("start", "--slug", "trace", ledger=TRACE)
reviewed = head()
subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", "another delivery's commit"], cwd=repo, check=True)
add("dev", "DONE", "T1", ledger=TRACE)
REVIEWED = report_file("trace-reviewer.md", lines=["Verdict: PASS", f"Range: {reviewed[:7]}..{reviewed[:7]}", "Counts: 0"])
r = run("add", "--agent", "reviewer", "--verdict", "PASS", "--report", REVIEWED, ledger=TRACE)
check("a reviewer run takes its head from the Range: of its report", r.returncode == 0
      and status(TRACE)["reviewer"][0]["head"] == reviewed, (r.stderr, status(TRACE)["reviewer"]))
r = run("add", "--agent", "qa", "--verdict", "PASS", "--report", report_file("trace-qa.md", commit=reviewed),
        ledger=TRACE)
check("a qa run takes its head from the Commit: of its report", r.returncode == 0
      and status(TRACE)["qa"][0]["head"] == reviewed, (r.stderr, status(TRACE)["qa"]))
r = run("add", "--agent", "reviewer", "--verdict", "PASS", "--head", reviewed[:7], ledger=TRACE)
check("add --head names the run's head", r.returncode == 0 and status(TRACE)["reviewer"][0]["head"] == reviewed,
      r.stderr)
check("add --head that is no commit is refused",
      run("add", "--agent", "reviewer", "--verdict", "PASS", "--head", "nope", ledger=TRACE).returncode != 0)

# The heartbeat leaves a tick, and a silent one is named in autonomous mode
r = run("status", "--tick", ledger=TRACE)
ticks = [json.loads(line) for line in open(os.path.join(repo, TRACE), encoding="utf-8") if '"tick"' in line]
check("status --tick records a tick and prints the status", r.returncode == 0 and len(ticks) == 1
      and "delivery trace" in r.stdout, r.stdout + r.stderr)
check("a tick is no run and no pending item", not any(entry["type"] == "tick" for entry in status(TRACE)["runs"])
      and not any("tick" in item for item in status(TRACE)["pending"]), status(TRACE)["pending"])
run("mode", "autonomous", ledger=TRACE)
check("autonomous with a recent tick or mode entry: no heartbeat warning",
      status(TRACE)["heartbeat"] is None, status(TRACE)["heartbeat"])
old = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=95)).isoformat(timespec="seconds")
lines = open(os.path.join(repo, TRACE), encoding="utf-8").read().splitlines()
aged = [json.dumps({**json.loads(line), "at": old}) if json.loads(line)["type"] in ("tick", "mode") else line
        for line in lines]
open(os.path.join(repo, TRACE), "w", encoding="utf-8", newline="\n").write("\n".join(aged) + "\n")
beat = status(TRACE)["heartbeat"]
check("autonomous, no tick for over 30 minutes: status names the silence and the CronList check",
      beat and beat["minutes"] >= 90 and "CronList" in run("status", ledger=TRACE).stdout, beat)
check("the heartbeat warning also asks whether a live job's prompt runs status --tick (a job without it leaves "
      "no tick while it looks alive)", "--tick" in run("status", ledger=TRACE).stdout
      and "CronDelete" in run("status", ledger=TRACE).stdout, run("status", ledger=TRACE).stdout)
run("pause", "--text", "night over: morning summary", ledger=TRACE)
check("a paused delivery gives no heartbeat warning (the night over deletes the heartbeat)",
      status(TRACE)["heartbeat"] is None and "CronList" not in run("status", ledger=TRACE).stdout,
      status(TRACE)["heartbeat"])
run("resume", ledger=TRACE)
run("note", "--text", "waits on the owner", "--validar", "--recommend", "accept", ledger=TRACE)
check("a delivery stopped on a VALIDAR note, nothing in flight: no heartbeat warning (the rule deletes the heartbeat)",
      status(TRACE)["heartbeat"] is None, status(TRACE)["heartbeat"])
run("status", "--tick", ledger=TRACE)
# nothing in flight and nothing left but the user (the gate READY, approval 2): autonomous.md deletes the heartbeat
IDLE = ".superpowers/idle.jsonl"
run("start", "--slug", "idle", ledger=IDLE)
run("mode", "autonomous", ledger=IDLE)
add("dev", "DONE", "T1", ledger=IDLE)
add("reviewer", "PASS", ledger=IDLE)
add("qa", "PASS", ledger=IDLE)
run("gate", "--verdict", "READY", ledger=IDLE)
lines = open(os.path.join(repo, IDLE), encoding="utf-8").read().splitlines()
open(os.path.join(repo, IDLE), "w", encoding="utf-8", newline="\n").write("\n".join(
    json.dumps({**json.loads(line), "at": old}) if json.loads(line)["type"] in ("tick", "mode") else line
    for line in lines) + "\n")
state = status(IDLE)
check("the gate READY with nothing in flight: no heartbeat warning, in the status nor in its text",
      state["ready_for_gate"] is True and state["heartbeat"] is None and "CronList" not in run("status", ledger=IDLE).stdout,
      (state["ready_for_gate"], state["pending"], state["heartbeat"]))
run("claim", "--task", "fix-1", "--why", "user", ledger=IDLE)
check("a fix in flight after the gate still asks for the heartbeat", status(IDLE)["heartbeat"] is not None,
      status(IDLE)["heartbeat"])

# The gate's verdict goes in the ledger
r = run("gate", "--verdict", "NOT_READY", "--failed", "Ledger,Docs", ledger=TRACE)
run("gate", "--verdict", "READY", ledger=TRACE)
check("gate records each verdict with its failed checks; status --json gives them",
      r.returncode == 0 and [(g["verdict"], g["failed"]) for g in status(TRACE)["gates"]]
      == [("NOT_READY", ["Ledger", "Docs"]), ("READY", [])], status(TRACE).get("gates"))

# a server a dev started in its worktree and left up holds the copy, listening or not (Windows then refuses to remove
# the folder): the dev's add is refused naming its PID, and a leftover copy names the process that holds it
HOLD = ".superpowers/hold.jsonl"
same = lambda one, other: os.path.normcase(os.path.realpath(one)) == os.path.normcase(os.path.realpath(other))
run("start", "--slug", "hold", ledger=HOLD)
hold_tree = os.path.normpath(os.path.join(repo, "..", "_temp", os.path.basename(repo) + "-worktrees", "hold"))
git(repo, "worktree", "add", "-q", "--detach", hold_tree)
run("claim", "--task", "H1", "--worktree", hold_tree, "--origin", "HEAD", ledger=HOLD)
stray = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)", os.path.join(hold_tree, "server.js")])
try:
    r = add("dev", "DONE", "H1", ledger=HOLD)
    check("add --agent dev is refused while a process still runs from the task's worktree, naming its PID",
          r.returncode != 0 and str(stray.pid) in r.stderr and status(HOLD)["claims"], r.stderr)
    r = add("dev", "BLOCKED", "H1", ledger=HOLD)
    check("a dev that did not finish still records its run: only a DONE one waits for the worktree to be free",
          r.returncode == 0, r.stderr)
    run("claim", "--task", "H1", "--worktree", hold_tree, "--origin", "HEAD", ledger=HOLD)
finally:
    stray.kill()
    stray.wait()
wrapper = f"# {hold_tree}\nimport subprocess, sys\nsys.exit(subprocess.run(sys.argv[1:]).returncode)"
r = subprocess.run([sys.executable, "-c", wrapper, sys.executable, LEDGER, "--ledger", HOLD, "add", "--agent", "dev",
                    "--verdict", "DONE", "--task", "H1"], cwd=repo, capture_output=True, text=True, encoding="utf-8")
check("the add's own shell naming the worktree does not hold it: once the server is stopped, the run is added",
      r.returncode == 0 and not status(HOLD)["claims"], r.stderr)
# Git Bash on Windows: the parent of the sh that runs python.sh is gone, so the walk up never reaches the shell that
# called the ledger, whose command line names the worktree: naming the ledger is what tells it from a server
run("claim", "--task", "H2", "--worktree", hold_tree, "--origin", "HEAD", ledger=HOLD)
caller = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)", hold_tree, LEDGER, "add"])
try:
    r = add("dev", "DONE", "H2", ledger=HOLD)
    check("a shell out of the ancestors that names the worktree and the ledger does not hold it",
          r.returncode == 0 and not status(HOLD)["claims"], r.stderr)
finally:
    caller.kill()
    caller.wait()
for server in ("src/ledger.py", "tests/test_ledger.py"):
    stray = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)",
                              os.path.join(hold_tree, server)])
    try:
        run("claim", "--task", "H3", "--worktree", hold_tree, "--origin", "HEAD", ledger=HOLD)
        r = add("dev", "DONE", "H3", ledger=HOLD)
        check(f"a process of the product named like the ledger ({server}) still holds the copy",
              r.returncode != 0 and str(stray.pid) in r.stderr, r.stderr)
    finally:
        stray.kill()
        stray.wait()
r = add("dev", "DONE", "H3", ledger=HOLD)
check("with those stopped, the run is added", r.returncode == 0, r.stderr)
stray = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)",
                          os.path.join(os.path.realpath(hold_tree), "server.js")])
try:
    left = [item for item in status(HOLD)["leftovers"] if item["kind"] == "worktree" and same(item["path"], hold_tree)]
    check("a leftover copy's action names the PID of the process that still runs from it",
          left and str(stray.pid) in left[0]["action"], left)
finally:
    stray.kill()
    stray.wait()
left = [item for item in status(HOLD)["leftovers"] if item["kind"] == "worktree" and same(item["path"], hold_tree)]
check("with nothing running from it, the leftover's action is the plain one",
      left and "PID" not in left[0]["action"], left)
git(repo, "worktree", "remove", "--force", hold_tree)
shutil.rmtree(os.path.join(repo, "..", "_temp", os.path.basename(repo) + "-worktrees"), ignore_errors=True)

import importlib.util
spec = importlib.util.spec_from_file_location("ledger_module", LEDGER)
ledger_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ledger_module)
base = os.path.realpath(tempfile.mkdtemp(prefix="ledger_holders_"))
atexit.register(shutil.rmtree, base, True)
tree = os.path.join(base, "T1")
me, top = os.getpid(), 10 ** 9
check("a multi-line shell calling the ledger, as /proc gives it, does not hold the copy", ledger_module.holders(
    tree, [(top + 3, 0, f"bash -c cd {tree}\nD=/p/skills/manager\nsh $D/ledger.py add")]) == [])
found = [(me, top + 1, f"python {tree}"), (top + 1, top + 2, f"sh -c 'cd {tree}'"), (top + 2, 0, f"bash {tree}"),
         (top + 3, me, f"node {tree}{os.sep}server.js"), (top + 4, 0, f"node {tree}0{os.sep}server.js"),
         (top + 5, 0, f"node {tree}-x{os.sep}a.js"), (top + 6, 0, f"node x{tree}{os.sep}a.js"),
         (top + 7, 0, f'node "{tree}"')]
held = [line.split()[1] for line in ledger_module.holders(tree, found)]
check("holders names the processes whose command line is in the folder, never this one nor its ancestors, nor a "
      "sibling folder that starts with the same name or a path that only ends with it",
      held == [str(top + 3), str(top + 7)], held)
if os.name == "nt":
    bash_form = "/" + tree[0].lower() + tree[2:].replace("\\", "/")
    held = ledger_module.holders(tree, [(top + 8, 0, f"node {bash_form}/server.js")])
    check("holders also reads the Git Bash form of a Windows path", len(held) == 1, held)

# A bold label with its list in sub-items below: the value is the sub-items, never the closing asterisk.
listed = ("### T1 — a\n\n- **Touches:**\n  - `src/A.java`: what changes\n  - `src/B.java`: what changes\n"
          "- **Depends on:**\n  - none\n\n### T2 — b\n\n- **Touches:** `src/C.java`\n- **Goal:**\n\n### T3\n")
touched = ledger_module.touch_items(ledger_module.plan_field(listed, "T1", "Touches"))
check("Touches: in bold with its paths in sub-items reads each quoted path, not '*'",
      touched == ["src/A.java", "src/B.java"], touched)
prose = ledger_module.touch_items("os specs que `e2e:afetados` listar; `src/a.ts` e `src/b.ts`, migration 0039")
check("a phrase in Touches: keeps only its quoted paths: no prose item, no quoted word that is no path",
      prose == ["src/a.ts", "src/b.ts", "migration 0039"], prose)
check("a sub-item with no quoted path is read whole",
      ledger_module.plan_field(listed, "T1", "Depends on") == "none", ledger_module.plan_field(listed, "T1", "Depends on"))
check("a bold label with a value on its line still reads it", ledger_module.plan_field(listed, "T2", "Touches")
      == "`src/C.java`", ledger_module.plan_field(listed, "T2", "Touches"))
check("a bold label with no value and no sub-items reads as no line",
      ledger_module.plan_field(listed, "T2", "Goal") is None, ledger_module.plan_field(listed, "T2", "Goal"))

# Tasks that share only a module doc run together (references/parallel.md: "module docs aside").
shared = "### T1\n- Touches: `src/a.kt`, `docs/modulos/02-x.md`\n### T2\n- Touches: `src/b.kt`, `docs/modulos/02-x.md`\n"
crossed = ledger_module.crossings(["src/b.kt", "docs/modulos/02-x.md"], shared, ["T1"])
check("two tasks that cross only in a module doc do not collide", crossed == [], crossed)
check("a module doc still collides with nothing else, and other files still collide",
      ledger_module.crossings(["src/a.kt"], shared, ["T1"]) == ["src/a.kt (T1 touches src/a.kt)"],
      ledger_module.crossings(["src/a.kt"], shared, ["T1"]))

# What a task keeps apart goes in Isolates:, which the claim does not read: the same note in two tasks is no collision
isolated = ("### T1\n- Touches: `src/a.kt`\n- Isolates: Pilha: cópia própria. Sem banco.\n"
            "### T2\n- Touches: `src/b.kt`\n- Isolates: Pilha: cópia própria. Sem banco.\n")
mine = ledger_module.touch_items(ledger_module.plan_field(isolated, "T2", "Touches"))
crossed = ledger_module.crossings(mine, isolated, ["T1"])
check("an Isolates: line shared by two tasks is no collision: only Touches: is read", mine == ["src/b.kt"]
      and crossed == [], (mine, crossed))

# The newcomer's reading goes in the ledger; a delivery runs its full suite once, after what changes its head
one = os.path.join(repo, "one-cycle")
os.makedirs(one)
for args in (("init", "-q", "-b", "main"), ("config", "user.email", "t@t.com"), ("config", "user.name", "t")):
    subprocess.run(["git", *args], cwd=one, check=True, capture_output=True)


def in_one(*args):
    return run(*args, cwd=one)


def commit_one(name, text):
    with open(os.path.join(one, name), "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    for args in (("add", name), ("commit", "-q", "-m", name)):
        subprocess.run(["git", *args], cwd=one, check=True, capture_output=True)


commit_one("CLAUDE.md", "# p\n\n## Comandos\n\n- Versão: `VERSION`\n")
commit_one("VERSION", "1.0.0\n")
commit_one("plan.md", "# plan\n\n### T1\n- Goal: a\n")
in_one("start", "--slug", "one", "--base", "main", "--plan", "plan.md")
in_one("scope", "--cycle", "1", "--tasks", "T1")
for agent, verdict, task in (("dev", "DONE", "T1"), ("reviewer", "PASS", ""), ("qa", "PASS", "")):
    in_one("add", "--agent", agent, "--verdict", verdict, *(["--task", task] if task else []))
check("the newcomer's verdict is PASS or FAIL", in_one("add", "--agent", "newcomer", "--verdict", "DONE").returncode != 0)
r = in_one("add", "--agent", "newcomer", "--verdict", "FAIL")
state = json.loads(in_one("status", "--json").stdout)
check("a newcomer run is recorded and opens no pending item of the cycle", r.returncode == 0 and state["ready_for_gate"]
      and any(entry["agent"] == "newcomer" for entry in state["runs"]), (r.stderr, state["pending"]))
in_one("defer", "--text", "a minor", "--recommend", "fix it")
blockers = json.loads(in_one("status", "--json").stdout)["full_qa_blockers"]
check("in a one-cycle delivery, status names what must come before the full qa: version, cleanup, deferred items",
      len(blockers) == 3 and any("version" in item for item in blockers) and any("cleanup" in item for item in blockers)
      and any("D1" in item for item in blockers), blockers)
line = next((text for text in in_one("status").stdout.splitlines() if text.startswith("before the full qa")), "")
check("the printed line leaves out the deferred items, which status already lists",
      "version" in line and "cleanup" in line and "D1" not in line, line)
r = in_one("add", "--agent", "qa", "--verdict", "PASS", "--full")
check("add --full is refused while any of them is missing, naming each", r.returncode != 0 and "cleanup" in r.stderr
      and "version" in r.stderr, r.stderr)
commit_one("VERSION", "1.1.0\n")
in_one("resolve", "--id", "D1", "--decision", "discarded: no user sees it")
in_one("note", "--text", "cleanup skipped: nothing left duplicated or dead")
in_one("add", "--agent", "reviewer", "--verdict", "PASS")
check("once the version rose (and the reviewer PASSed that commit), the cleanup was noted as skipped and every "
      "deferred item decided, nothing blocks it",
      json.loads(in_one("status", "--json").stdout)["full_qa_blockers"] == [] and
      in_one("add", "--agent", "qa", "--verdict", "PASS", "--full").returncode == 0)
in_one("add", "--agent", "dev", "--verdict", "DONE", "--task", "T2")
in_one("scope", "--cycle", "2", "--tasks", "T2,T3")
state = json.loads(in_one("status", "--json").stdout)
r = in_one("add", "--agent", "qa", "--verdict", "PASS", "--full")
check("with a planned task left, status shows no full_qa_blockers, and add --full is still refused until the reviewer's "
      "PASS after the latest dev run", state["full_qa_blockers"] == [] and state["scope"]["cycles_left"] == 1
      and "before the full qa" not in in_one("status").stdout and r.returncode != 0 and "reviewer" in r.stderr,
      (state["full_qa_blockers"], r.stderr))
in_one("add", "--agent", "dev", "--verdict", "DONE", "--task", "T3")
state = json.loads(in_one("status", "--json").stdout)
check("once no planned task is left, status lists the reviewer's missing PASS even with the cycle still open",
      any("reviewer" in item for item in state["full_qa_blockers"]), state["full_qa_blockers"])
in_one("add", "--agent", "reviewer", "--verdict", "FAIL", "--important", "1", "--origin", "execution=1")
r = in_one("add", "--agent", "qa", "--verdict", "PASS", "--full")
check("a reviewer FAIL after the latest dev run still blocks the full qa", r.returncode != 0 and "reviewer" in r.stderr,
      r.stderr)
in_one("add", "--agent", "dev", "--verdict", "DONE", "--task", "fix-1")
in_one("add", "--agent", "reviewer", "--verdict", "PASS")
in_one("add", "--agent", "qa", "--verdict", "PASS")
os.makedirs(os.path.join(one, "docs"), exist_ok=True)
commit_one("docs/lessons.md", "- a lesson\n")
commit_one("plan.md", "# plan\n\n### T1\n- Goal: a\n\n## Errata\n- a line\n")
check("a commit of only the plan or docs/lessons.md after the reviewer's PASS does not block the full qa",
      json.loads(in_one("status", "--json").stdout)["full_qa_blockers"] == [])
commit_one("src.txt", "late\n")
blockers = json.loads(in_one("status", "--json").stdout)["full_qa_blockers"]
r = in_one("add", "--agent", "qa", "--verdict", "PASS", "--full")
check("with no cycle left, a commit of another file after the reviewer's PASS blocks the full qa, as the gate's "
      "Reviewed check would", any("src.txt" in item and "reviewed head" in item for item in blockers)
      and r.returncode != 0 and "src.txt" in r.stderr and "src.txt" in in_one("status").stdout, (blockers, r.stderr))
in_one("add", "--agent", "reviewer", "--verdict", "PASS")
check("once the reviewer PASSed the fix, nothing blocks the full qa at the final head",
      json.loads(in_one("status", "--json").stdout)["full_qa_blockers"] == []
      and in_one("add", "--agent", "qa", "--verdict", "PASS", "--full").returncode == 0)

QUIET = ".superpowers/no-dev.jsonl"
run("start", "--slug", "no-dev", ledger=QUIET)
check("a delivery with no dev run has no reviewer blocker",
      not any("reviewer" in item for item in status(QUIET)["full_qa_blockers"]), status(QUIET)["full_qa_blockers"])
WAIVED = ".superpowers/waived.jsonl"
run("start", "--slug", "waived", ledger=WAIVED)
add("dev", "DONE", "T1", ledger=WAIVED)
add("reviewer", "FAIL", open_count=1, ledger=WAIVED)
r = run("waive", "--agent", "reviewer", "--reason", "the finding is wrong", ledger=WAIVED)
check("a waived reviewer FAIL unblocks the full qa", r.returncode == 0
      and not any("review" in item for item in status(WAIVED)["full_qa_blockers"]), (r.stderr, status(WAIVED)))

# A ledger of an earlier version whose last cycle ran qa --full before the reviewer: status and the gate still read
# it, and the gate asks for the full qa again once the head moved past it
old = os.path.join(repo, "old-full")
os.makedirs(os.path.join(old, ".superpowers"))
for args in (("init", "-q", "-b", "main"), ("config", "user.email", "t@t.com"), ("config", "user.name", "t")):
    subprocess.run(["git", *args], cwd=old, check=True, capture_output=True)


def commit_old(name, text):
    with open(os.path.join(old, name), "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    for args in (("add", name), ("commit", "-q", "-m", name)):
        subprocess.run(["git", *args], cwd=old, check=True, capture_output=True)
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=old, capture_output=True, text=True).stdout.strip()


ok_cmd, ui_cmd = (f"`{sys.executable} -c \"print('{word}')\"`" for word in ("ok", "ui"))
commit_old("CLAUDE.md", f"# p\n\n## Comandos\n\n- Testes: {ok_cmd}\n- Verificação de interface: {ui_cmd}\n")
commit_old(".gitignore", ".superpowers/\n")
subprocess.run(["git", "switch", "-q", "-c", "feat/old"], cwd=old, check=True, capture_output=True)
tip = commit_old("src.txt", "a\n")
with open(os.path.join(old, ".superpowers", "ledger.jsonl"), "w", encoding="utf-8", newline="\n") as handle:
    for entry in ({"type": "start", "slug": "old", "base": "main"},
                  {"type": "run", "agent": "dev", "task": "T1", "verdict": "DONE", "open": 0, "head": tip},
                  {"type": "run", "agent": "reviewer", "verdict": "PASS", "open": 0, "head": tip},
                  {"type": "run", "agent": "qa", "verdict": "PASS", "open": 0, "head": tip, "interface": True},
                  {"type": "run", "agent": "dev", "task": "T2", "verdict": "DONE", "open": 0, "head": tip},
                  {"type": "run", "agent": "qa", "verdict": "PASS", "open": 0, "head": tip, "full": True},
                  {"type": "run", "agent": "reviewer", "verdict": "PASS", "open": 0, "head": tip}):
        handle.write(json.dumps({**entry, "at": "2026-01-01T00:00:00+00:00"}) + "\n")
r = run("status", "--json", cwd=old)
state = json.loads(r.stdout) if r.returncode == 0 else {}
check("an older ledger with a last-cycle qa --full before the reviewer still reads: full_qa is that run",
      (state.get("full_qa") or {}).get("head") == tip and state.get("cycle") == 2 and state.get("ready_for_gate")
      and state.get("full_qa_blockers") == [], (r.stderr, state))
GATE = os.path.join(os.path.dirname(LEDGER), "gate.py")
r = subprocess.run([sys.executable, GATE, "--base", "main"], cwd=old, capture_output=True, text=True, encoding="utf-8")
check("the gate takes that last-cycle full qa while the head has not moved",
      re.search(r"Full suite:\s+PASS", r.stdout) and "Traceback" not in r.stderr, r.stdout + r.stderr)
commit_old("src.txt", "b\n")
r = subprocess.run([sys.executable, GATE, "--base", "main"], cwd=old, capture_output=True, text=True, encoding="utf-8")
check("once a commit follows it, the gate asks for the full qa again at the final head",
      re.search(r"Full suite:\s+FAIL", r.stdout) and "changed after the full qa" in r.stdout, r.stdout + r.stderr)

# The text status opens with the next action, and runs held or items deferred show as one line per type with a count
PAUSED = ".superpowers/paused-order.jsonl"
run("start", "--slug", "paused-order", ledger=PAUSED)
run("scope", "--cycle", "1", "--tasks", "O1", ledger=PAUSED)
run("scope", "--cycle", "2", "--tasks", "O2,O3", ledger=PAUSED)
for task in ("O1", "O2", "O3"):
    add("dev", "DONE", task, ledger=PAUSED)
for text in ("first item", "second item", "third item"):
    run("defer", "--text", text, "--recommend", "later", ledger=PAUSED)
run("pause", "--text", "back tomorrow", ledger=PAUSED)
lines = run("status", ledger=PAUSED).stdout.splitlines()
state = status(PAUSED)
check("the text status opens with the next action in one line",
      lines and lines[0].startswith("next step: delivery paused") and "back tomorrow" in lines[0], lines[:3])
check("held runs and deferred items show as one line each, with their count and ids",
      sum("held" in line for line in lines) == 1 and any("held (2)" in line and "O2" in line and "O3" in line
                                                         for line in lines)
      and any("deferred with no decision (3)" in line and "D1" in line and "D3" in line for line in lines)
      and not any("second item" in line for line in lines), lines)
check("status --json still lists each pending item", sum("held" in item for item in state["pending"]) == 2
      and sum(item.startswith("deferred ") for item in state["pending"]) == 3, state["pending"])

# A note in parentheses beside a path is no Touches: item, so two tasks that each note "(novo)" do not collide;
# parentheses inside a path (a route group) stay part of it
noted = "### T2\n- Touches: `src/a.ts` (novo), `src/b.ts`\n### T7\n- Touches: `src/c.ts` (novo), app/(tabs)/x.tsx (novo)\n"
mine = ledger_module.touch_items(ledger_module.plan_field(noted, "T7", "Touches"))
check("a parenthesized note beside a path is no Touches: item, and a path with parentheses keeps them",
      mine == ["src/c.ts", "app/(tabs)/x.tsx"] and ledger_module.crossings(mine, noted, ["T2"]) == [], mine)

# A preparation's plan, given by a relative path, is read in the worktree start --next named
prep = tempfile.mkdtemp(prefix="prep_")
os.makedirs(os.path.join(prep, "docs", "plans"))
with open(os.path.join(prep, "docs", "plans", "so-na-preparacao.md"), "w", encoding="utf-8") as plan_file:
    plan_file.write("### T2\n- Touches: `src/x.ts`\n")
found = ledger_module.plan_text([{"type": "start", "worktree": prep},
                                 {"type": "plan", "plan": "docs/plans/so-na-preparacao.md"}],
                                os.path.join(repo, ".superpowers", "next-x.jsonl"))
check("a relative plan path of a preparation is read in its worktree", "src/x.ts" in found, found)

# qa that writes ports: on the line right below Processes: is read as giving them
PORTS = ".superpowers/ports.jsonl"
run("start", "--slug", "ports", ledger=PORTS)
add("dev", "DONE", "P1", ledger=PORTS)
below = report_file("ports-below.md", lines=["Verdict: PASS", f"Commit: {head()[:7]}", "Interface: n/a",
                                             "Processes: none left running", "ports: none"])
r = run("add", "--agent", "qa", "--verdict", "PASS", "--report", below, ledger=PORTS)
check("add --agent qa reads ports: on the line right below Processes:", r.returncode == 0, r.stderr)

# memory mediation between projects: capacity --rotulo reserves in the machine's file, add/release/liberar free it
mem_root = tempfile.mkdtemp(prefix="memoria_")
atexit.register(shutil.rmtree, mem_root, True)
MEM_FILE = os.path.join(mem_root, "maquina", "memoria.json")


def mem_project(name, peak="`4`", floor="`4`"):
    folder = os.path.join(mem_root, name)
    os.makedirs(os.path.join(folder, ".superpowers"))
    with open(os.path.join(folder, "CLAUDE.local.md"), "w", encoding="utf-8") as handle:
        handle.write(parallel(peak=peak, floor=floor))
    path = os.path.join(folder, ".superpowers", "ledger.jsonl")
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(json.dumps({"type": "start", "slug": "x", "base": "abc"}) + "\n")
        handle.write(json.dumps({"type": "mode", "mode": "autonomous"}) + "\n")
    return path


def mem_env(memory="12", **extra):
    env = {k: v for k, v in os.environ.items() if not k.startswith("FOREMAN_")}
    env.update({"FOREMAN_MEMORIA": MEM_FILE, "FOREMAN_CAPACITY_MEMORY_GB": memory, "FOREMAN_CAPACITY_DISK_GB": "500",
                "FOREMAN_MEMORIA_AGORA": "2030-01-01T00:00:00Z", **extra})
    return env


def mem_run(ledger, *args, memory="12", **extra):
    return subprocess.run([sys.executable, LEDGER, "--ledger", ledger, *args], capture_output=True, text=True,
                          encoding="utf-8", env=mem_env(memory, **extra))


def mem_json(ledger, *labels, memory="12"):
    r = mem_run(ledger, "capacity", "--json", *[x for label in labels for x in ("--rotulo", label)], memory=memory)
    return r, (json.loads(r.stdout) if r.stdout.strip().startswith("{") else {})


def mem_saved():
    with open(MEM_FILE, encoding="utf-8") as handle:
        return json.load(handle)


ma, mb = mem_project("app"), mem_project("site")
r, got = mem_json(ma, "T1", "T2", "T3")
check("capacity --rotulo reserves the labels that fit, in order", r.returncode == 0 and got.get("reserved") == ["T1", "T2"]
      and got.get("copies") == 2, (r.stderr, got))
r, got = mem_json(mb, "X", memory="10")
check("another project that does not fit beside the reservations gets none, exits 1 and names them",
      r.returncode == 1 and got.get("reserved") == [] and "app 4 GB (T1)" in got.get("reason", ""), (r.stderr, got))
r, got = mem_json(mb, memory="10")
check("plain capacity takes the other projects' reservations off the free memory", got.get("dispatch") is False
      and got.get("others_gb") == 8, got)
r = mem_run(ma, "liberar", "--rotulo", "T1")
check("liberar frees that label only", r.returncode == 0 and [x["rotulo"] for x in mem_saved()["reservas"]] == ["T2"],
      (r.stdout, r.stderr))
with open(ma, "a", encoding="utf-8") as handle:
    handle.write(json.dumps({"type": "claim", "task": "T2", "head": "", "at": "2030-01-01T00:00:00+00:00"}) + "\n")
r = mem_run(ma, "release", "--task", "T2")
check("release of a claim frees its task's reservation", r.returncode == 0 and mem_saved()["reservas"] == [], r.stderr)
mem_json(ma, "T5")
mem_run(ma, "note", "--text", "x", FOREMAN_MEMORIA_AGORA="2030-01-01T01:30:00Z")
r = mem_run(mb, "capacity", "--json", "--rotulo", "X", memory="6", FOREMAN_MEMORIA_AGORA="2030-01-01T03:00:00Z")
got = json.loads(r.stdout)
check("any ledger command renews the project's reservations", got.get("reserved") == [] and r.returncode == 1, got)
r = mem_run(ma, "status", "--json", FOREMAN_MEMORIA_AGORA="2030-01-01T03:20:00Z")
r = mem_run(mb, "capacity", "--rotulo", "X", memory="6", FOREMAN_MEMORIA_AGORA="2030-01-01T03:31:00Z")
check("status --json (the mod's and the hub's read) does not renew, so the reservation expires after 2 h", r.returncode == 0
      and "reserved X" in r.stdout, (r.stdout, r.stderr))
mem_run(mb, "liberar", "--rotulo", "X")
r, got = mem_json(mb, "X", memory="2")
check("a job that would not fit even with the others released is refused", r.returncode == 1 and "even with" in
      got.get("reason", ""), got)
mem_json(ma, "big", memory="12")  # app holds 4
waiter = subprocess.Popen([sys.executable, LEDGER, "--ledger", mb, "capacity", "--rotulo", "X", "--esperar"],
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8",
                          env=mem_env("6", FOREMAN_MEMORIA_INTERVALO="0.2", FOREMAN_MEMORIA_TETO="20"))
time.sleep(1.5)
queued = [x["projeto"] for x in mem_saved()["pedidos"]]
mem_run(ma, "liberar", "--rotulo", "big")
out, err = waiter.communicate(timeout=30)
check("--esperar queues a request, then reserves once the other project frees its memory", waiter.returncode == 0
      and "reserved X" in out and len(queued) == 1 and mem_saved()["pedidos"] == [], (out, err, queued))
mem_run(mb, "liberar", "--rotulo", "X")
waiter = mem_run(mb, "capacity", "--rotulo", "X", "--esperar", memory="2.5",
                 FOREMAN_MEMORIA_INTERVALO="0.1", FOREMAN_MEMORIA_TETO="0.5")
check("--esperar gives up at its ceiling and leaves no request", waiter.returncode == 1
      and mem_saved()["pedidos"] == [], (waiter.stdout, waiter.stderr))
with open(MEM_FILE, "w", encoding="utf-8") as handle:
    handle.write("[]")
r, got = mem_json(ma, "T1")
check("an unreadable memory file is named, left untouched, and capacity decides alone", r.returncode == 0
      and "unreadable" in got.get("reason", "") and open(MEM_FILE).read() == "[]", got)
os.remove(MEM_FILE)

# review fixes: holder never queued behind a waiter, one key per repository, labels, errors
mc, md = mem_project("holder", peak="`8`", floor="`4`"), mem_project("waiter", peak="`8`", floor="`4`")
mem_json(mc, "t1", memory="20")
waiting = mem_run(md, "capacity", "--rotulo", "w", "--esperar", memory="11", FOREMAN_MEMORIA_INTERVALO="0.1",
                  FOREMAN_MEMORIA_TETO="0.3")
with open(MEM_FILE, encoding="utf-8") as handle:
    data = json.load(handle)
data["pedidos"] = [{"projeto": [x for x in data["reservas"] if x["rotulo"] == "t1"][0]["projeto"].replace("holder", "waiter"),
                    "nome": "waiter", "gb": 8, "copias": 1, "desde": "2029-01-01T00:00:00+00:00",
                    "renovado": "2030-01-01T00:00:00+00:00"}]
with open(MEM_FILE, "w", encoding="utf-8") as handle:
    json.dump(data, handle)
r, got = mem_json(mc, "manager:t1", memory="12")
check("a project that already holds memory is not queued behind a waiter (it would never free it)",
      got.get("reserved") == ["manager:t1"], got)
r, got = mem_json(mc, "t2", memory="30")
check("a project holding memory still waits behind the queue for a new job", got.get("reserved") == []
      and "waits for waiter" in got.get("reason", ""), got)
with open(MEM_FILE, encoding="utf-8") as handle:
    data = json.load(handle)
own = dict(data["pedidos"][0], nome="holder", projeto=data["reservas"][0]["projeto"])
data["pedidos"].append(own)
with open(MEM_FILE, "w", encoding="utf-8") as handle:
    json.dump(data, handle)
r = mem_run(mc, "capacity", "--rotulo", "other", memory="1")
check("a call without --esperar leaves the project's waiting request in place",
      sorted(x["nome"] for x in mem_saved()["pedidos"]) == ["holder", "waiter"], mem_saved())
mem_run(mc, "liberar", "--rotulo", "t1")
mem_run(mc, "liberar", "--rotulo", "manager:t1")
r = mem_run(mc, "capacity", "--rotulo", "bad label;rm", memory="20")
check("a label outside [A-Za-z0-9._:-] is refused", r.returncode != 0 and "label" in r.stderr, r.stderr)
r, got = mem_json(mb, "far", memory="1")
check("with no room the reason never shows a negative free memory", "-" not in got.get("reason", "").split(" GB")[0], got)
r, got = mem_json(mb, memory="1")
check("plain capacity never shows a negative free memory", not str(got.get("reason", "")).startswith("-"), got)

wt_repo = os.path.join(mem_root, "repo")
os.makedirs(wt_repo)
for args in (("init", "-q", "-b", "main"), ("config", "user.email", "t@t.com"), ("config", "user.name", "t"),
             ("commit", "-q", "--allow-empty", "-m", "x"), ("worktree", "add", "-q", os.path.join(mem_root, "front"))):
    subprocess.run(["git", *args], cwd=wt_repo, capture_output=True)
main_ledger = os.path.join(wt_repo, ".superpowers", "ledger.jsonl")
front_ledger = os.path.join(mem_root, "front", ".superpowers", "ledger.jsonl")
for path in (main_ledger, front_ledger):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(json.dumps({"type": "start", "slug": "x", "base": "abc"}) + "\n")
with open(os.path.join(wt_repo, "CLAUDE.local.md"), "w", encoding="utf-8") as handle:
    handle.write(parallel(peak="`1`", floor="`1`"))
mem_json(main_ledger, "F1", memory="20")
r = mem_run(front_ledger, "liberar", "--rotulo", "F1")
check("a front's own ledger in a worktree is the same project as the main worktree", r.returncode == 0
      and not [x for x in mem_saved()["reservas"] if x["rotulo"] == "F1"], (r.stdout, r.stderr, mem_saved()))

with open(MEM_FILE, "w", encoding="utf-8") as handle:
    json.dump({"reservas": [{"projeto": "x", "nome": "x", "rotulo": "a", "gb": "4", "desde": "", "renovada": ""}]},
              handle)
r, got = mem_json(ma, "T1")
check("a reservation whose gb is not a number makes the file unreadable, never a crash", r.returncode == 0
      and "unreadable" in got.get("reason", ""), (r.stderr, got))
r = mem_run(ma, "liberar", "--rotulo", "T1")
check("liberar on an unreadable file is a message, not a traceback", r.returncode == 1 and "Traceback" not in r.stderr
      and "unreadable" in r.stderr, r.stderr)
os.remove(MEM_FILE)

# night 1: the round a review add reports, and a review over the dev's own tip recorded before the dev's add
night = tempfile.mkdtemp(prefix="night_")
atexit.register(shutil.rmtree, night, True)
night_ledger = os.path.join(night, ".superpowers", "ledger.jsonl")
os.makedirs(os.path.dirname(night_ledger))
with open(night_ledger, "w", encoding="utf-8") as handle:
    for entry in ({"type": "start", "slug": "n", "base": head()},
                  {"type": "run", "agent": "reviewer", "task": "spec", "verdict": "FAIL", "open": 3, "critical": 0,
                   "important": 3, "minor": 0, "origin": {"design": 3}, "head": head(), "at": "2030-01-01T00:00:00+00:00"}):
        handle.write(json.dumps(entry) + "\n")
r = run("add", "--agent", "reviewer", "--task", "spec", "--verdict", "PASS", ledger=night_ledger)
check("the PASS that closes a review loop reports its own round, not 0", "(round 2)" in r.stdout, (r.stdout, r.stderr))
tip_ledger = os.path.join(night, "tip.jsonl")
with open(tip_ledger, "w", encoding="utf-8") as handle:
    for entry in ({"type": "start", "slug": "t", "base": head()},
                  {"type": "run", "agent": "reviewer", "task": "", "verdict": "PASS", "open": 0, "critical": 0,
                   "important": 0, "minor": 0, "origin": {}, "head": "7aba353c9e3daae130958b0c0706c59a313cbbb9",
                   "at": "2030-01-01T00:01:00+00:00"},
                  {"type": "run", "agent": "dev", "task": "fix-4", "verdict": "DONE", "open": 0, "critical": 0,
                   "important": 0, "minor": 0, "origin": {}, "head": head(),
                   "tip": "7aba353c9e3daae130958b0c0706c59a313cbbb9", "at": "2030-01-01T00:02:00+00:00"}):
        handle.write(json.dumps(entry) + "\n")
check("a review of the dev's own tip, recorded before the dev's add, still counts",
      "reviewer has not reviewed the latest changes" not in status(tip_ledger)["pending"], status(tip_ledger)["pending"])
check("nor does it block the full qa, as status's next step already agrees",
      not any("has not PASSed" in item for item in status(tip_ledger)["full_qa_blockers"]), status(tip_ledger)["full_qa_blockers"])
two_ledger = os.path.join(night, "two.jsonl")
with open(two_ledger, "w", encoding="utf-8") as handle:
    for entry in ({"type": "start", "slug": "t", "base": head()},
                  {"type": "run", "agent": "reviewer", "task": "", "verdict": "PASS", "open": 0, "critical": 0,
                   "important": 0, "minor": 0, "origin": {}, "head": "a" * 40, "at": "2030-01-01T00:01:00+00:00"},
                  {"type": "run", "agent": "dev", "task": "B", "verdict": "DONE", "open": 0, "critical": 0,
                   "important": 0, "minor": 0, "origin": {}, "head": head(), "tip": "b" * 40,
                   "at": "2030-01-01T00:02:00+00:00"},
                  {"type": "run", "agent": "dev", "task": "A", "verdict": "DONE", "open": 0, "critical": 0,
                   "important": 0, "minor": 0, "origin": {}, "head": head(), "tip": "a" * 40,
                   "at": "2030-01-01T00:03:00+00:00"}):
        handle.write(json.dumps(entry) + "\n")
check("a dev run between that review and the last dev still asks for a review",
      "reviewer has not reviewed the latest changes" in status(two_ledger)["pending"], status(two_ledger)["pending"])
check("and still blocks the full qa", any("has not PASSed" in item for item in status(two_ledger)["full_qa_blockers"]),
      status(two_ledger)["full_qa_blockers"])

# night 2: the reason of a mediated capacity shows the free memory after the other projects' reservations
me, mf = mem_project("reason-a", peak="`4`", floor="`4`"), mem_project("reason-b", peak="`2.5`", floor="`4`")
mem_json(me, "A1", "A2", memory="12")
r, got = mem_json(mf, "B1", "B2", "B3", "B4", memory="12.3")
check("a mediated capacity's reason counts the other projects' reservations", got.get("reserved") == ["B1"]
      and got.get("reason", "").startswith("4.3 GB free") and "no parallel copy" in got.get("reason", ""), got)
mem_run(me, "liberar", "--rotulo", "A1")
mem_run(me, "liberar", "--rotulo", "A2")
mem_run(mf, "liberar", "--rotulo", "B1")

# night 3: a qa's add frees every qa label of the project (qa, qa-<n>, qa:<n>), not only "qa"
qa_repo = os.path.join(mem_root, "qa-repo")
os.makedirs(os.path.join(qa_repo, ".superpowers"))
for args in (("init", "-q", "-b", "main"), ("config", "user.email", "t@t.com"), ("config", "user.name", "t"),
             ("commit", "-q", "--allow-empty", "-m", "x")):
    subprocess.run(["git", *args], cwd=qa_repo, capture_output=True)
qa_head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=qa_repo, capture_output=True, text=True).stdout.strip()
with open(os.path.join(qa_repo, "CLAUDE.local.md"), "w", encoding="utf-8") as handle:
    handle.write(parallel(peak="`1`", floor="`1`"))
with open(os.path.join(qa_repo, "qa.md"), "w", encoding="utf-8") as handle:
    handle.write(f"Verdict: PASS\nCommit: {qa_head[:7]}\nInterface: n/a\nProcesses: none left running; ports: none\n")
qa_ledger = os.path.join(qa_repo, ".superpowers", "ledger.jsonl")
with open(qa_ledger, "w", encoding="utf-8") as handle:
    for entry in ({"type": "start", "slug": "q", "base": qa_head},
                  {"type": "run", "agent": "dev", "task": "Q1", "verdict": "DONE", "open": 0, "critical": 0,
                   "important": 0, "minor": 0, "origin": {}, "head": qa_head, "at": "2030-01-01T00:00:00+00:00"}):
        handle.write(json.dumps(entry) + "\n")
for label in ("qa-full-1", "qa:ciclo6", "qa", "qadir"):
    mem_run(qa_ledger, "capacity", "--rotulo", label, memory="100")
r = subprocess.run([sys.executable, LEDGER, "--ledger", qa_ledger, "add", "--agent", "qa", "--verdict", "PASS",
                    "--report", "qa.md"], cwd=qa_repo, capture_output=True, text=True, encoding="utf-8",
                   env=mem_env("100"))
left = sorted(x["rotulo"] for x in mem_saved()["reservas"] if x["nome"] == "qa-repo")
check("a qa's add frees qa, qa-<n> and qa:<n>, and keeps another label", r.returncode == 0 and left == ["qadir"],
      (r.stdout, r.stderr, left))
mem_run(qa_ledger, "liberar", "--rotulo", "qadir")

# night 4: the full qa's checks read the delivery's worktree the command runs in, not the ledger's main worktree
fq = os.path.join(mem_root, "fq-repo")
os.makedirs(fq)
for args in (("init", "-q", "-b", "main"), ("config", "user.email", "t@t.com"), ("config", "user.name", "t"),
             ("commit", "-q", "--allow-empty", "-m", "base")):
    subprocess.run(["git", *args], cwd=fq, capture_output=True)
fq_base = subprocess.run(["git", "rev-parse", "HEAD"], cwd=fq, capture_output=True, text=True).stdout.strip()
fq_tree = os.path.join(mem_root, "fq-delivery")
subprocess.run(["git", "worktree", "add", "-q", "-b", "feat/x", fq_tree], cwd=fq, capture_output=True)
subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", "work"], cwd=fq_tree, capture_output=True)
fq_head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=fq_tree, capture_output=True, text=True).stdout.strip()
fq_ledger = os.path.join(fq, ".superpowers", "ledger.jsonl")
os.makedirs(os.path.dirname(fq_ledger))
with open(fq_ledger, "w", encoding="utf-8") as handle:
    for entry in ({"type": "start", "slug": "f", "base": fq_base},
                  {"type": "run", "agent": "dev", "task": "F1", "verdict": "DONE", "open": 0, "critical": 0,
                   "important": 0, "minor": 0, "origin": {}, "head": fq_base, "at": "2030-01-01T00:00:00+00:00"},
                  {"type": "run", "agent": "reviewer", "task": "", "verdict": "PASS", "open": 0, "critical": 0,
                   "important": 0, "minor": 0, "origin": {}, "head": fq_head, "at": "2030-01-01T00:01:00+00:00"}):
        handle.write(json.dumps(entry) + "\n")
r = subprocess.run([sys.executable, LEDGER, "--ledger", fq_ledger, "status", "--json"], cwd=fq_tree,
                   capture_output=True, text=True, encoding="utf-8")
blockers = json.loads(r.stdout).get("full_qa_blockers", []) if r.stdout.strip().startswith("{") else [r.stderr]
check("the full qa's Reviewed check reads the worktree it runs in", not any("not in this history" in b for b in blockers),
      blockers)

# night 5: the delivery worktree is read only when the ledger is the main worktree's and the cwd is no task worktree
claim_tree = os.path.join(mem_root, "fq-task")
subprocess.run(["git", "worktree", "add", "-q", "-b", "task/t", claim_tree, fq_head], cwd=fq, capture_output=True)
with open(fq_ledger, "a", encoding="utf-8") as handle:
    handle.write(json.dumps({"type": "claim", "task": "F2", "worktree": claim_tree, "head": fq_base,
                             "at": "2030-01-01T00:02:00+00:00"}) + "\n")
r = subprocess.run([sys.executable, LEDGER, "--ledger", fq_ledger, "status", "--json"], cwd=claim_tree,
                   capture_output=True, text=True, encoding="utf-8")
blockers = json.loads(r.stdout).get("full_qa_blockers", []) if r.stdout.strip().startswith("{") else [r.stderr]
check("from a claimed task's worktree the checks read the ledger's root, not the task tip",
      any("not in this history" in b for b in blockers), blockers)
front_ledger2 = os.path.join(fq_tree, ".superpowers", "ledger.jsonl")
os.makedirs(os.path.dirname(front_ledger2), exist_ok=True)
with open(front_ledger2, "w", encoding="utf-8") as handle:
    for entry in ({"type": "start", "slug": "g", "base": fq_base},
                  {"type": "run", "agent": "dev", "task": "G1", "verdict": "DONE", "open": 0, "critical": 0,
                   "important": 0, "minor": 0, "origin": {}, "head": fq_base, "at": "2030-01-01T00:00:00+00:00"},
                  {"type": "run", "agent": "reviewer", "task": "", "verdict": "PASS", "open": 0, "critical": 0,
                   "important": 0, "minor": 0, "origin": {}, "head": fq_head, "at": "2030-01-01T00:01:00+00:00"}):
        handle.write(json.dumps(entry) + "\n")
r = subprocess.run([sys.executable, LEDGER, "--ledger", front_ledger2, "status", "--json"], cwd=fq,
                   capture_output=True, text=True, encoding="utf-8")
blockers = json.loads(r.stdout).get("full_qa_blockers", []) if r.stdout.strip().startswith("{") else [r.stderr]
check("a front's own ledger is read in that front even from the main worktree",
      not any("not in this history" in b for b in blockers), blockers)
for label in ("qa-e2e", "qa-full-9"):
    mem_run(qa_ledger, "capacity", "--rotulo", label, memory="100")
with open(qa_ledger, "a", encoding="utf-8") as handle:
    handle.write(json.dumps({"type": "claim", "task": "qa-e2e", "head": qa_head, "at": "2030-01-01T00:05:00+00:00"})
                 + "\n")
r = subprocess.run([sys.executable, LEDGER, "--ledger", qa_ledger, "add", "--agent", "qa", "--verdict", "PASS",
                    "--report", "qa.md"], cwd=qa_repo, capture_output=True, text=True, encoding="utf-8",
                   env=mem_env("100"))
left = sorted(x["rotulo"] for x in mem_saved()["reservas"] if x["nome"] == "qa-repo")
check("a qa's add keeps a dev task's reservation whose id looks like a qa label", left == ["qa-e2e"], (r.stderr, left))
mem_run(qa_ledger, "liberar", "--rotulo", "qa-e2e")

# night 6: a preparation's worktree (recorded in next-<slug>.jsonl) also keeps the ledger's root
prep_tree = os.path.join(mem_root, "fq-next")
subprocess.run(["git", "worktree", "add", "-q", "-b", "feat/next", prep_tree, fq_head], cwd=fq, capture_output=True)
with open(os.path.join(fq, ".superpowers", "next-nx.jsonl"), "w", encoding="utf-8") as handle:
    handle.write(json.dumps({"type": "start", "slug": "nx", "next": True, "worktree": prep_tree,
                             "at": "2030-01-01T00:03:00+00:00"}) + "\n")
r = subprocess.run([sys.executable, LEDGER, "--ledger", fq_ledger, "status", "--json"], cwd=prep_tree,
                   capture_output=True, text=True, encoding="utf-8")
blockers = json.loads(r.stdout).get("full_qa_blockers", []) if r.stdout.strip().startswith("{") else [r.stderr]
check("from a preparation's worktree the checks read the ledger's root", any("not in this history" in b for b in blockers),
      blockers)

# night 7: a closed claim that named the delivery's own worktree (a fix-N run there) does not hide that worktree
os.remove(os.path.join(fq, ".superpowers", "next-nx.jsonl"))
with open(fq_ledger, "a", encoding="utf-8") as handle:
    for entry in ({"type": "release", "task": "F2", "at": "2030-01-01T00:04:00+00:00"},
                  {"type": "claim", "task": "fix-1", "worktree": fq_tree, "head": fq_head, "at": "2030-01-01T00:05:00+00:00"},
                  {"type": "run", "agent": "dev", "task": "fix-1", "verdict": "DONE", "open": 0, "critical": 0,
                   "important": 0, "minor": 0, "origin": {}, "head": fq_base, "at": "2030-01-01T00:06:00+00:00"},
                  {"type": "run", "agent": "reviewer", "task": "", "verdict": "PASS", "open": 0, "critical": 0,
                   "important": 0, "minor": 0, "origin": {}, "head": fq_head, "at": "2030-01-01T00:07:00+00:00"}):
        handle.write(json.dumps(entry) + "\n")
r = subprocess.run([sys.executable, LEDGER, "--ledger", fq_ledger, "status", "--json"], cwd=fq_tree,
                   capture_output=True, text=True, encoding="utf-8")
blockers = json.loads(r.stdout).get("full_qa_blockers", []) if r.stdout.strip().startswith("{") else [r.stderr]
check("a closed claim on the delivery's worktree keeps it read", not any("not in this history" in b for b in blockers),
      blockers)

# night 8: a front's ledger in its own worktree never lists that worktree nor its branch as leftovers
lo = os.path.join(mem_root, "lo-repo")
os.makedirs(lo)
for args in (("init", "-q", "-b", "main"), ("config", "user.email", "t@t.com"), ("config", "user.name", "t"),
             ("commit", "-q", "--allow-empty", "-m", "base")):
    subprocess.run(["git", *args], cwd=lo, capture_output=True)
with open(os.path.join(lo, ".git", "info", "exclude"), "a", encoding="utf-8") as handle:
    handle.write(".superpowers/\n")  # as in a project: the ledger never makes the front's tree dirty
lo_base = subprocess.run(["git", "rev-parse", "HEAD"], cwd=lo, capture_output=True, text=True).stdout.strip()
lo_tree = os.path.join(mem_root, "_temp", "lo-repo-worktrees", "frente")
subprocess.run(["git", "worktree", "add", "-q", "-b", "feat/frente", lo_tree], cwd=lo, capture_output=True)
subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", "work"], cwd=lo_tree, capture_output=True)
lo_ledger = os.path.join(lo_tree, ".superpowers", "ledger.jsonl")
os.makedirs(os.path.dirname(lo_ledger))
with open(lo_ledger, "w", encoding="utf-8") as handle:
    handle.write(json.dumps({"type": "start", "slug": "frente", "base": lo_base}) + "\n")
r = subprocess.run([sys.executable, LEDGER, "--ledger", lo_ledger, "status"], cwd=lo_tree,
                   capture_output=True, text=True, encoding="utf-8")
check("a front's own worktree and branch are no leftovers", "leftover" not in r.stdout and r.returncode == 0,
      (r.stdout, r.stderr))

# night 9: a dev run claimed on the delivery's own worktree, with the ledger's worktree on a main that moved on,
# records main's head; a qa that tested the dev's tip is still not stale
subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", "main moves on"], cwd=fq, capture_output=True)
subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", "fix-2"], cwd=fq_tree, capture_output=True)
fix_head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=fq_tree, capture_output=True, text=True).stdout.strip()
with open(fq_ledger, "a", encoding="utf-8") as handle:
    handle.write(json.dumps({"type": "claim", "task": "fix-2", "worktree": fq_tree, "head": fq_head,
                             "at": "2030-01-01T00:08:00+00:00"}) + "\n")
r = subprocess.run([sys.executable, LEDGER, "--ledger", fq_ledger, "add", "--agent", "dev", "--task", "fix-2",
                    "--verdict", "DONE"], cwd=fq_tree, capture_output=True, text=True, encoding="utf-8")
os.makedirs(os.path.join(fq, ".superpowers", "reports"), exist_ok=True)
with open(os.path.join(fq, ".superpowers", "reports", "qa-fix-2.md"), "w", encoding="utf-8") as handle:
    handle.write(f"Verdict: PASS\nCommit: {fix_head[:7]}\nInterface: n/a\nProcesses: none left running; ports: none\n")
r2 = subprocess.run([sys.executable, LEDGER, "--ledger", fq_ledger, "add", "--agent", "qa", "--verdict", "PASS",
                     "--report", ".superpowers/reports/qa-fix-2.md"], cwd=fq_tree, capture_output=True, text=True,
                    encoding="utf-8")
recorded = [json.loads(line) for line in open(fq_ledger, encoding="utf-8")][-1]
check("a qa that tested the dev's tip in the delivery's own worktree is not stale",
      r.returncode == 0 and r2.returncode == 0 and recorded.get("agent") == "qa" and not recorded.get("stale"),
      (r.stderr, r2.stderr, recorded))

# the ledger in the main folder, back on main, and the delivery branch in a worktree of its own: start records the
# branch, and the runs read its head, not main's
bh = os.path.join(repo, "branch-head")
bh_tree = os.path.join(repo, "branch-head-tree")
for command in (["init", "-q", "-b", "main", bh], ["-C", bh, "commit", "-q", "--allow-empty", "-m", "base"],
                ["-C", bh, "switch", "-q", "-c", "feat/bh"]):
    subprocess.run(["git", *command], check=True, capture_output=True)
bh_ledger = os.path.join(bh, ".superpowers", "ledger.jsonl")
r = subprocess.run([sys.executable, LEDGER, "--ledger", bh_ledger, "start", "--slug", "bh", "--base", "main"], cwd=bh,
                   capture_output=True, text=True, encoding="utf-8")
for command in (["-C", bh, "switch", "-q", "main"], ["-C", bh, "worktree", "add", "-q", bh_tree, "feat/bh"],
                ["-C", bh, "commit", "-q", "--allow-empty", "-m", "main moves on"],
                ["-C", bh_tree, "commit", "-q", "--allow-empty", "-m", "T1"]):
    subprocess.run(["git", *command], check=True, capture_output=True)
tip = subprocess.run(["git", "rev-parse", "feat/bh"], cwd=bh, capture_output=True, text=True).stdout.strip()
r2 = subprocess.run([sys.executable, LEDGER, "--ledger", bh_ledger, "add", "--agent", "dev", "--task", "T1",
                     "--verdict", "DONE"], cwd=bh, capture_output=True, text=True, encoding="utf-8")
written = [json.loads(line) for line in open(bh_ledger, encoding="utf-8")]
check("start records the delivery branch, and a run read from the main folder on main takes the branch's head",
      r.returncode == 0 and written[0].get("branch") == "feat/bh" and written[-1].get("head") == tip,
      (r.stderr, r2.stderr, written[0], written[-1]))

# Fix rounds: a fix-N says why it opens, and one opened for a finding needs a FAIL still open
rounds_dir = tempfile.mkdtemp(prefix="ledger_rounds_", dir=repo)
for args in (("init", "-q", "-b", "main"), ("config", "user.email", "t@t.com"), ("config", "user.name", "t"),
             ("commit", "-q", "--allow-empty", "-m", "base")):
    subprocess.run(["git", *args], cwd=rounds_dir, check=True, capture_output=True)
ROUNDS = os.path.join(rounds_dir, ".superpowers", "ledger.jsonl")
run("start", "--slug", "rounds", ledger=ROUNDS, cwd=rounds_dir)
check("a regular task is claimed with no --why", run("claim", "--task", "T1", ledger=ROUNDS).returncode == 0)
add("dev", "DONE", "T1", ledger=ROUNDS)
add("reviewer", "PASS", ledger=ROUNDS)
add("qa", "PASS", ledger=ROUNDS)
r = run("claim", "--task", "fix-1", ledger=ROUNDS)
check("a fix-N claim with no --why is refused, naming the reasons", r.returncode != 0 and "--why" in r.stderr, r.stderr)
r = run("claim", "--task", "fix-1", "--why", "finding", ledger=ROUNDS)
check("a fix-N for a finding with no FAIL open is refused: Minors wait for the finishing fix",
      r.returncode != 0 and "finishing" in r.stderr, r.stderr)
r = run("claim", "--task", "fix-1", "--why", "finishing", ledger=ROUNDS)
written = [json.loads(line) for line in open(ROUNDS, encoding="utf-8")]
check("a finishing fix-N is claimed with no FAIL open, and the claim keeps its reason",
      r.returncode == 0 and written[-1].get("why") == "finishing", (r.stderr, written[-1]))
add("dev", "DONE", "fix-1", ledger=ROUNDS)
add("reviewer", "PASS", ledger=ROUNDS)
add("dev", "DONE", "T2", ledger=ROUNDS)
add("reviewer", "FAIL", open_count=1, ledger=ROUNDS)
add("qa", "PASS", ledger=ROUNDS)
r = run("claim", "--task", "fix-2", "--why", "finding", ledger=ROUNDS)
check("a fix-N for a finding is claimed while a FAIL is open", r.returncode == 0, r.stderr)
fix_steps = [step for step in status(ROUNDS)["steps"] if step["step"] == "fix"]
check("the first FAIL of a cycle asks for a plain fix", fix_steps and not fix_steps[0].get("rethink"), fix_steps)
add("dev", "DONE", "fix-2", ledger=ROUNDS)
add("reviewer", "FAIL", open_count=1, ledger=ROUNDS)
state = status(ROUNDS)
fix_steps = [step for step in state["steps"] if step["step"] == "fix"]
check("the second FAIL of the same agent in a cycle asks the dev to rethink, not to apply the one-line Fix",
      fix_steps and fix_steps[0].get("rethink") is True and any("rethink" in item for item in state["pending"]),
      (state["pending"], fix_steps))

# A reviewer FAIL recorded from 1.26.1 on stays open after a PASS on another head: only a fix-N or cleanup after it, a
# review of its own head (a re-review, a waiver) closes it; an older ledger keeps reading only the latest review
apart_dir = tempfile.mkdtemp(prefix="ledger_apart_", dir=repo)
for args in (("init", "-q", "-b", "main"), ("config", "user.email", "t@t.com"), ("config", "user.name", "t"),
             ("commit", "-q", "--allow-empty", "-m", "base")):
    subprocess.run(["git", *args], cwd=apart_dir, check=True, capture_output=True)


def mark(message):
    subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", message], cwd=apart_dir, check=True,
                   capture_output=True)
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=apart_dir, capture_output=True, text=True).stdout.strip()


def review(verdict, head, ledger):
    found = ["--important", "1", "--origin", "execution=1"] if verdict == "FAIL" else []
    return run("add", "--agent", "reviewer", "--verdict", verdict, "--head", head, *found, ledger=ledger)


def fixing(ledger):
    return [step for step in status(ledger)["steps"] if step["step"] == "fix" and step.get("agent") == "reviewer"]


def apart(name, *flow):
    ledger = os.path.join(apart_dir, ".superpowers", f"{name}.jsonl")
    run("start", "--slug", name, ledger=ledger, cwd=apart_dir)
    heads = {}
    for step in flow:
        if step[0] == "dev":
            heads[step[1]] = mark(step[1])
            add("dev", "DONE", step[1], ledger=ledger)
        else:
            review(step[0], heads[step[1]], ledger)
    return ledger, heads


APART, apart_heads = apart("apart", ("dev", "T1"), ("dev", "T2"), ("FAIL", "T1"), ("PASS", "T2"))
state = status(APART)
r = run("claim", "--task", "fix-1", "--why", "finding", ledger=APART)
check("a reviewer PASS on another head does not close an earlier FAIL: the fix step stays and the claim is taken",
      fixing(APART) and r.returncode == 0, (state["steps"], r.stderr))
check("the full qa waits for that FAIL too", any("reviewer" in item for item in status(APART)["full_qa_blockers"]),
      status(APART)["full_qa_blockers"])
add("dev", "DONE", "fix-1", ledger=APART)
review("PASS", mark("fix-1"), APART)
check("a fix-N after it and the reviewer's PASS close it", not fixing(APART), status(APART)["steps"])
SAME, same_heads = apart("same", ("dev", "T1"), ("FAIL", "T1"), ("PASS", "T1"))
check("a re-review of the same head that PASSes closes the FAIL, as before", not fixing(SAME), status(SAME)["steps"])
EARLY, _ = apart("early", ("dev", "T1"), ("dev", "T2"), ("FAIL", "T2"), ("PASS", "T1"))
check("a FAIL of one task under a PASS of an earlier task stays open too", fixing(EARLY), status(EARLY)["steps"])
WAIVED, waived_heads = apart("waived", ("dev", "T1"), ("dev", "T2"), ("FAIL", "T1"), ("PASS", "T2"))
r = run("waive", "--agent", "reviewer", "--reason", "accepted risk", ledger=WAIVED)
check("waive reaches the open FAIL under a later PASS, and closes it", r.returncode == 0 and not fixing(WAIVED),
      (r.stderr, status(WAIVED)["steps"]))
check("that waiver keeps the later PASS's head, so the gate's Reviewed check asks no review of what that PASS read",
      status(WAIVED)["reviewer"][-1]["head"] == waived_heads["T2"], status(WAIVED)["reviewer"])
STUCK, stuck_heads = apart("stuck", ("dev", "T1"), ("FAIL", "T1"))
run("claim", "--task", "fix-1", "--why", "finding", ledger=STUCK)
add("dev", "BLOCKED", "fix-1", ledger=STUCK)
r = run("claim", "--task", "fix-1", "--why", "finding", ledger=STUCK)
check("a fix-N that came back BLOCKED is claimed again for the same finding: it fixed nothing, so the FAIL is open",
      r.returncode == 0, r.stderr)
QA_STUCK, _ = apart("qa-stuck", ("dev", "T1"), ("PASS", "T1"))
add("qa", "FAIL", open_count=1, ledger=QA_STUCK)
run("claim", "--task", "fix-1", "--why", "finding", ledger=QA_STUCK)
add("dev", "BLOCKED", "fix-1", ledger=QA_STUCK)
r = run("claim", "--task", "fix-1", "--why", "finding", ledger=QA_STUCK)
check("the same holds for a qa FAIL: a BLOCKED fix-N is claimed again for it", r.returncode == 0, r.stderr)
ANSWERED, _ = apart("answered", ("dev", "T1"), ("FAIL", "T1"))
run("claim", "--task", "fix-1", "--why", "finding", ledger=ANSWERED)
add("dev", "DONE", "fix-1", ledger=ANSWERED)
run("claim", "--task", "fix-2", "--why", "user", ledger=ANSWERED)
add("dev", "BLOCKED", "fix-2", ledger=ANSWERED)
r = run("claim", "--task", "fix-2", "--why", "finding", ledger=ANSWERED)
check("a FAIL a DONE fix-N already answered takes no finding claim, even after a later fix-N came back BLOCKED",
      r.returncode != 0, r.stderr)
OTHER_ID, _ = apart("other-id", ("dev", "T1"), ("FAIL", "T1"))
run("claim", "--task", "fix-1", "--why", "finding", ledger=OTHER_ID)
add("dev", "BLOCKED", "fix-1", ledger=OTHER_ID)
r = run("claim", "--task", "fix-2", "--why", "finding", ledger=OTHER_ID)
check("the retry of a BLOCKED fix-N may take another id for the same open FAIL", r.returncode == 0, r.stderr)
HIDDEN, _ = apart("hidden", ("dev", "T1"))
add("dev", "BLOCKED", "T2", ledger=HIDDEN)
review("FAIL", mark("T1 again"), HIDDEN)
r = run("claim", "--task", "fix-1", "--why", "finding", ledger=HIDDEN)
check("a BLOCKED regular task does not hide an open FAIL from a finding claim", r.returncode == 0, r.stderr)
WAIVE_STUCK, _ = apart("waive-stuck", ("dev", "T1"), ("FAIL", "T1"))
run("claim", "--task", "fix-1", "--why", "finding", ledger=WAIVE_STUCK)
add("dev", "BLOCKED", "fix-1", ledger=WAIVE_STUCK)
r = run("waive", "--agent", "reviewer", "--reason", "accepted risk", ledger=WAIVE_STUCK)
check("a BLOCKED fix-N changed nothing to review, so the FAIL it left may still be waived", r.returncode == 0, r.stderr)
QA_PARALLEL, _ = apart("qa-parallel", ("dev", "T1"), ("PASS", "T1"))
add("qa", "FAIL", open_count=1, ledger=QA_PARALLEL)
run("claim", "--task", "fix-1", "--why", "finding", ledger=QA_PARALLEL)
add("dev", "BLOCKED", "fix-1", ledger=QA_PARALLEL)
add("dev", "DONE", "T2", ledger=QA_PARALLEL)
r = run("claim", "--task", "fix-1", "--why", "finding", ledger=QA_PARALLEL)
check("a regular task landing after a qa FAIL does not answer it: the blocked fix-N is claimed again",
      r.returncode == 0, r.stderr)
LATER, later_heads = apart("later", ("dev", "T1"), ("dev", "T2"), ("FAIL", "T1"))
run("claim", "--task", "fix-1", "--why", "finding", ledger=LATER)
add("dev", "BLOCKED", "fix-1", ledger=LATER)
add("dev", "DONE", "fix-1", ledger=LATER)
review("PASS", mark("T2 again"), LATER)
check("a BLOCKED fix-N does not answer an earlier FAIL either; the DONE one that follows does",
      not fixing(LATER), status(LATER)["steps"])
EMPTY, _ = apart("empty", ("dev", "T1"), ("dev", "T2"), ("FAIL", "T1"))
run("claim", "--task", "fix-1", "--why", "finding", ledger=EMPTY)
add("dev", "BLOCKED", "fix-1", ledger=EMPTY)
review("PASS", mark("T2 again"), EMPTY)
check("a BLOCKED fix-N and a PASS on another head leave the FAIL open",
      any("reviewer" in item for item in status(EMPTY)["full_qa_blockers"]), status(EMPTY)["full_qa_blockers"])
OLD = os.path.join(apart_dir, ".superpowers", "old.jsonl")
with open(OLD, "w", encoding="utf-8") as handle:
    for entry in ({"type": "start", "slug": "old", "base": apart_heads["T1"], "at": "2030-01-01T00:00:00+00:00"},
                  {"type": "run", "agent": "dev", "task": "T1", "verdict": "DONE", "open": 0, "critical": 0,
                   "important": 0, "minor": 0, "origin": {}, "head": apart_heads["T1"], "at": "2030-01-01T00:01:00+00:00"},
                  {"type": "run", "agent": "reviewer", "task": "", "verdict": "FAIL", "open": 1, "critical": 0,
                   "important": 1, "minor": 0, "origin": {"execution": 1}, "head": apart_heads["T1"],
                   "at": "2030-01-01T00:02:00+00:00"},
                  {"type": "run", "agent": "reviewer", "task": "", "verdict": "PASS", "open": 0, "critical": 0,
                   "important": 0, "minor": 0, "origin": {}, "head": apart_heads["T2"], "at": "2030-01-01T00:03:00+00:00"}):
        handle.write(json.dumps(entry) + "\n")
check("a FAIL recorded before 1.26.1 keeps the old reading: the latest review decides, so no cycle regroups",
      not fixing(OLD), status(OLD)["steps"])

# A dev that could not run the interface says so; the cycle then needs an interface run after it, unless the project
# runs the interface only in the final qa
skip_dir = tempfile.mkdtemp(prefix="ledger_skip_", dir=repo)
for args in (("init", "-q", "-b", "main"), ("config", "user.email", "t@t.com"), ("config", "user.name", "t"),
             ("commit", "-q", "--allow-empty", "-m", "base")):
    subprocess.run(["git", *args], cwd=skip_dir, check=True, capture_output=True)


def skip_claude(final_only):
    with open(os.path.join(skip_dir, "CLAUDE.md"), "w", encoding="utf-8", newline="\n") as handle:
        handle.write("# p\n\n## Comandos\n\n- Testes: `npm test`\n- Verificação de interface: `npx maestro test e2e/`\n"
                     + ("- Interface no qa final: sim (o dev e o qa do ciclo não rodam a interface)\n"
                        if final_only else "") + "\n## Outra\n")


skip_claude(False)
SKIP = os.path.join(skip_dir, ".superpowers", "ledger.jsonl")
run("start", "--slug", "skip", ledger=SKIP, cwd=skip_dir)
add("dev", "DONE", "T1", ledger=SKIP)
add("reviewer", "PASS", ledger=SKIP)
run("add", "--agent", "qa", "--verdict", "PASS", "--interface", ledger=SKIP)
r = run("add", "--agent", "qa", "--verdict", "PASS", "--interface-skipped", ledger=SKIP)
check("--interface-skipped is refused on a qa run", r.returncode != 0 and "--interface-skipped" in r.stderr, r.stderr)
r = run("add", "--agent", "dev", "--task", "T2", "--verdict", "DONE", "--interface-skipped", ledger=SKIP)
add("reviewer", "PASS", ledger=SKIP)
add("qa", "PASS", ledger=SKIP)
state = status(SKIP)
check("a cycle whose dev skipped the interface needs a qa --interface after it, naming the task",
      r.returncode == 0 and state["ready_for_gate"] is False
      and any("T2" in item and "interface" in item for item in state["pending"]), (r.stderr, state["pending"]))
run("add", "--agent", "qa", "--verdict", "PASS", "--interface", ledger=SKIP)
check("a qa --interface after the skipped task closes the cycle", status(SKIP)["ready_for_gate"] is True,
      status(SKIP)["pending"])
run("add", "--agent", "qa", "--verdict", "PASS", "--full", ledger=SKIP)
run("add", "--agent", "dev", "--task", "fix-1", "--verdict", "DONE", "--interface-skipped", ledger=SKIP)
add("reviewer", "PASS", ledger=SKIP)
state = status(SKIP)
check("after a full qa, the re-run of a fix that skipped the interface is asked with --after-full, as the gate reads it",
      any("fix-1" in item and "--after-full" in item for item in state["pending"])
      and any(step.get("after_full") for step in state["steps"]), (state["pending"], state["steps"]))
run("add", "--agent", "qa", "--verdict", "FAIL", "--important", "1", "--origin", "execution=1", "--interface",
    "--after-full", ledger=SKIP)
run("add", "--agent", "dev", "--task", "fix-2", "--verdict", "DONE", ledger=SKIP)
add("reviewer", "PASS", ledger=SKIP)
state = status(SKIP)
check("after a full qa, the re-run of a fix of a qa FAIL is asked with --after-full too",
      any("re-run" in item and "--after-full" in item for item in state["pending"]), state["pending"])
CROSS = os.path.join(skip_dir, ".superpowers", "cross.jsonl")
run("start", "--slug", "cross", ledger=CROSS, cwd=skip_dir)
add("dev", "DONE", "T1", ledger=CROSS)
add("reviewer", "PASS", ledger=CROSS)
run("add", "--agent", "qa", "--verdict", "PASS", "--full", "--interface", ledger=CROSS)
add("dev", "DONE", "T2", ledger=CROSS)
add("reviewer", "PASS", ledger=CROSS)
add("qa", "FAIL", open_count=1, ledger=CROSS)
add("dev", "DONE", "fix-1", ledger=CROSS)
add("reviewer", "PASS", ledger=CROSS)
state = status(CROSS)
check("a full qa of an earlier cycle still makes the re-run ask for --after-full, as the gate's Full suite reads it",
      state["cycle"] > 1 and any("re-run" in item and "--after-full" in item for item in state["pending"]),
      (state["cycle"], state["pending"]))
skip_claude(True)
FINAL = os.path.join(skip_dir, ".superpowers", "final.jsonl")
run("start", "--slug", "final", ledger=FINAL, cwd=skip_dir)
run("add", "--agent", "dev", "--task", "T1", "--verdict", "DONE", "--interface-skipped", ledger=FINAL)
add("reviewer", "PASS", ledger=FINAL)
add("qa", "PASS", ledger=FINAL)
state = status(FINAL)
check("with Interface no qa final, no cycle asks for an interface run: the final full qa runs it",
      state["ready_for_gate"] is True, state["pending"])

# A minor raised before the gate asks for the newcomer in status, as the gate's Newcomer check does
nc_dir = tempfile.mkdtemp(prefix="ledger_nc_", dir=repo)
for args in (("init", "-q", "-b", "main"), ("config", "user.email", "t@t.com"), ("config", "user.name", "t")):
    subprocess.run(["git", *args], cwd=nc_dir, check=True, capture_output=True)


def nc_commit(version, message):
    with open(os.path.join(nc_dir, "VERSION"), "w", encoding="utf-8", newline="\n") as handle:
        handle.write(version + "\n")
    with open(os.path.join(nc_dir, "CLAUDE.md"), "w", encoding="utf-8", newline="\n") as handle:
        handle.write("# p\n\n## Comandos\n\n- Testes: `npm test`\n- Versão: `VERSION`\n")
    for args in (("add", "VERSION", "CLAUDE.md"), ("commit", "-q", "-m", message)):
        subprocess.run(["git", *args], cwd=nc_dir, check=True, capture_output=True)


nc_commit("1.0.0", "base")
NC = os.path.join(nc_dir, ".superpowers", "ledger.jsonl")
run("start", "--slug", "nc", ledger=NC, cwd=nc_dir)
add("dev", "DONE", "T1", ledger=NC)
add("reviewer", "PASS", ledger=NC)
add("qa", "PASS", ledger=NC)
check("a patch needs no newcomer: ready for gate", status(NC)["ready_for_gate"] is True, status(NC)["pending"])
nc_commit("1.1.0", "chore: version 1.1.0")
state = status(NC)
check("a minor with no newcomer reading is pending in status, with a newcomer step, before the gate says so",
      state["ready_for_gate"] is False and any("newcomer" in item for item in state["pending"])
      and any(step["step"] == "newcomer" for step in state["steps"]), (state["pending"], state["steps"]))
add("newcomer", "PASS", ledger=NC)
check("the newcomer's PASS clears it", status(NC)["ready_for_gate"] is True, status(NC)["pending"])
with open(os.path.join(nc_dir, "CLAUDE.md"), "w", encoding="utf-8", newline="\n") as handle:
    handle.write("# p\n\n## Comandos\n\n- Testes: `npm test`\n- Versão: ` `\n")
r = run("status", "--json", ledger=NC)
check("a Versão line the gate cannot read leaves status working: the gate reports it", r.returncode == 0, r.stderr)

# The dev's interface run is recorded, so a line like "Interface no qa final" is decided by the number
yield_dir = tempfile.mkdtemp(prefix="ledger_yield_", dir=repo)
for args in (("init", "-q", "-b", "main"), ("config", "user.email", "t@t.com"), ("config", "user.name", "t"),
             ("commit", "-q", "--allow-empty", "-m", "base")):
    subprocess.run(["git", *args], cwd=yield_dir, check=True, capture_output=True)
YIELD = os.path.join(yield_dir, ".superpowers", "ledger.jsonl")
run("start", "--slug", "yield", ledger=YIELD, cwd=yield_dir)
r = run("add", "--agent", "dev", "--task", "T1", "--verdict", "DONE", "--interface-ran", "12m",
        "--interface-caught", ledger=YIELD)
r2 = run("add", "--agent", "dev", "--task", "T2", "--verdict", "DONE", "--interface-ran", "8m", ledger=YIELD)
run("add", "--agent", "dev", "--task", "T3", "--verdict", "DONE", "--interface-skipped", ledger=YIELD)
add("dev", "DONE", "T4", ledger=YIELD)
dev_yield = status(YIELD)["metrics"].get("interface_dev")
check("the dev's interface runs are counted: ran, caught a failure, minutes, skipped and not reported",
      r.returncode == 0 and r2.returncode == 0
      and dev_yield == {"ran": 2, "caught": 1, "seconds": 1200, "skipped": 1, "unreported": 1},
      (r.stderr, r2.stderr, dev_yield))
r = run("add", "--agent", "dev", "--task", "T5", "--verdict", "DONE", "--interface-caught", ledger=YIELD)
check("--interface-caught needs --interface-ran", r.returncode != 0 and "--interface-ran" in r.stderr, r.stderr)
r = run("add", "--agent", "dev", "--task", "T5", "--verdict", "DONE", "--interface-ran", "5m",
        "--interface-skipped", ledger=YIELD)
check("--interface-ran and --interface-skipped are exclusive", r.returncode != 0, r.stderr)
r = run("add", "--agent", "qa", "--verdict", "PASS", "--interface-ran", "5m", ledger=YIELD)
check("--interface-ran is refused on a qa run", r.returncode != 0 and "--interface-ran" in r.stderr, r.stderr)

# With "Interface no qa final: sim", a fix that touches a global file is run on the interface by its own dev: the add
# says how (--interface-ran or --interface-skipped), so no try reaches the device only at the next qa round
wide_dir = tempfile.mkdtemp(prefix="ledger_wide_", dir=repo)
for args in (("init", "-q", "-b", "main"), ("config", "user.email", "t@t.com"), ("config", "user.name", "t"),
             ("commit", "-q", "--allow-empty", "-m", "base")):
    subprocess.run(["git", *args], cwd=wide_dir, check=True, capture_output=True)


def wide_commit(path, final_only=True):
    with open(os.path.join(wide_dir, "CLAUDE.md"), "w", encoding="utf-8", newline="\n") as handle:
        handle.write("# p\n\n## Comandos\n\n- Testes: `npm test`\n- Verificação de interface: `npx maestro test e2e/`\n"
                     "- Arquivos globais (globs dos arquivos que toda tela herda: tema, navegação): `src/ui/** app.json`\n"
                     + ("- Interface no qa final: sim\n" if final_only else "") + "\n## Outra\n")
    os.makedirs(os.path.dirname(os.path.join(wide_dir, path)) or wide_dir, exist_ok=True)
    with open(os.path.join(wide_dir, path), "a", encoding="utf-8") as handle:
        handle.write("x\n")
    for args in (("add", "-A"), ("commit", "-q", "-m", f"change {path}")):
        subprocess.run(["git", *args], cwd=wide_dir, check=True, capture_output=True)


WIDE = os.path.join(wide_dir, ".superpowers", "ledger.jsonl")
wide_commit("README.md")
run("start", "--slug", "wide", ledger=WIDE, cwd=wide_dir)
wide_commit("src/ui/partes.tsx")
r = run("add", "--agent", "dev", "--task", "T1", "--verdict", "DONE", ledger=WIDE, cwd=wide_dir)
check("a planned task that touches a global file is not asked for the interface (its Global: mark decides)",
      r.returncode == 0, r.stderr)
wide_commit("src/ui/partes.tsx")
r = run("add", "--agent", "dev", "--task", "fix-1", "--verdict", "DONE", ledger=WIDE, cwd=wide_dir)
check("with Interface no qa final, a fix that touches a global file needs --interface-ran or --interface-skipped",
      r.returncode != 0 and "--interface-ran" in r.stderr and "src/ui/partes.tsx" in r.stderr, (r.returncode, r.stderr))
r = run("add", "--agent", "dev", "--task", "fix-1", "--verdict", "DONE", "--interface-ran", "9m", ledger=WIDE,
        cwd=wide_dir)
check("the same fix with --interface-ran is added", r.returncode == 0, r.stderr)
wide_commit("src/dados.ts")
r = run("add", "--agent", "dev", "--task", "fix-2", "--verdict", "DONE", ledger=WIDE, cwd=wide_dir)
check("a fix that touches no global file is added with no interface flag", r.returncode == 0, r.stderr)
wide_commit("app.json", final_only=False)
r = run("add", "--agent", "dev", "--task", "fix-3", "--verdict", "DONE", ledger=WIDE, cwd=wide_dir)
check("without Interface no qa final, the fix's dev already runs its flows and no flag is asked",
      r.returncode == 0, r.stderr)
wide_commit("src/ui/navegação.tsx")
r = run("add", "--agent", "dev", "--task", "fix-4", "--verdict", "DONE", ledger=WIDE, cwd=wide_dir)
check("a global file with an accented name is seen (git quotes it unless told not to)",
      r.returncode != 0 and "navegação.tsx" in r.stderr, (r.returncode, r.stderr))
run("add", "--agent", "dev", "--task", "fix-4", "--verdict", "DONE", "--interface-skipped", ledger=WIDE, cwd=wide_dir)
with open(os.path.join(wide_dir, "CLAUDE.md"), "w", encoding="utf-8", newline="\n") as handle:
    handle.write("# p\n\n## Comandos\n\n- Testes: `npm test`\n- Arquivos globais: `src/ui/**` README.md e o resto\n"
                 "- Interface no qa final: sim\n")
with open(os.path.join(wide_dir, "README.md"), "a", encoding="utf-8") as handle:
    handle.write("y\n")
for args in (("add", "-A"), ("commit", "-q", "-m", "readme")):
    subprocess.run(["git", *args], cwd=wide_dir, check=True, capture_output=True)
r = run("add", "--agent", "dev", "--task", "fix-5", "--verdict", "DONE", ledger=WIDE, cwd=wide_dir)
check("the Arquivos globais globs are read as the gate reads them: the backticked value, never the prose after it",
      r.returncode == 0, r.stderr)


# A delivery whose branch is already in the base branch: status says to open the next one, not to run the gate, and the
# files the base branch received after the full qa are never the delivery's
landed = tempfile.mkdtemp(prefix="ledger_landed_", dir=repo)
for args in (("init", "-q", "-b", "main"), ("config", "user.email", "t@t.com"), ("config", "user.name", "t"),
             ("commit", "-q", "--allow-empty", "-m", "base"), ("checkout", "-q", "-b", "feat/landed")):
    git(landed, *args)
landed_base = git(landed, "rev-parse", "HEAD")
open(os.path.join(landed, "a.txt"), "w").write("a\n")
git(landed, "add", "a.txt")
git(landed, "commit", "-q", "-m", "the delivery")
landed_head = git(landed, "rev-parse", "HEAD")
LANDED = os.path.join(landed, ".superpowers", "ledger.jsonl")
os.makedirs(os.path.dirname(LANDED))
with open(LANDED, "w", encoding="utf-8", newline="\n") as handle:
    for entry in ({"type": "start", "slug": "landed", "base": landed_base, "base_ref": "main", "branch": "feat/landed"},
                  {"type": "run", "agent": "dev", "task": "T1", "verdict": "DONE", "open": 0, "head": landed_head},
                  {"type": "run", "agent": "reviewer", "task": "", "verdict": "PASS", "open": 0, "head": landed_head},
                  {"type": "run", "agent": "qa", "task": "", "verdict": "PASS", "open": 0, "head": landed_head,
                   "full": True},
                  {"type": "gate", "verdict": "READY", "failed": []}):
        handle.write(json.dumps({"summary": "", "at": "2026-11-01T10:00:00+00:00", **entry}) + "\n")
git(landed, "checkout", "-q", "main")
open(os.path.join(landed, "b.txt"), "w").write("b\n")
git(landed, "add", "b.txt")
git(landed, "commit", "-q", "-m", "another delivery on main")
got = json.loads(run("status", "--json", ledger=LANDED, cwd=landed).stdout)
check("the ledger's folder on main, the delivery not merged: no integrated, and the full qa compares the delivery's head, "
      "not main's", got.get("integrated") is None and got["after_full_qa"] is None, (got.get("integrated"),
                                                                                   got["after_full_qa"]))
git(landed, "merge", "-q", "--no-ff", "-m", "merge", "feat/landed")
open(os.path.join(landed, "c.txt"), "w").write("c\n")
git(landed, "add", "c.txt")
git(landed, "commit", "-q", "-m", "main moves on")
got = json.loads(run("status", "--json", ledger=LANDED, cwd=landed).stdout)
text = run("status", ledger=LANDED, cwd=landed).stdout
check("a READY delivery whose head is in its base branch is integrated, and nothing changed after its full qa",
      got.get("integrated") == "main" and got["after_full_qa"] is None, (got.get("integrated"), got["after_full_qa"]))
check("the text of an integrated delivery opens with the next delivery, not the gate",
      text.splitlines()[0].startswith("next step: integrated into main") and "start --slug" in text.splitlines()[0]
      and "the gate" not in text.splitlines()[0], text)
with open(LANDED, "a", encoding="utf-8", newline="\n") as handle:
    handle.write(json.dumps({"type": "gate", "verdict": "NOT READY", "failed": ["Ledger"], "at": "2026-11-01T11:00:00+00:00"})
                 + "\n")
check("the latest gate NOT READY: no integrated, whatever the branch holds",
      json.loads(run("status", "--json", ledger=LANDED, cwd=landed).stdout).get("integrated") is None)


def landed_ledger(name, start, tail, cwd):
    """A ledger beside the landed repo: a start, a dev, reviewer and full qa at the given head, then the tail entries."""
    path = os.path.join(cwd, ".superpowers", f"{name}.jsonl")
    head = start.pop("head")
    rows = [{"type": "start", "slug": name, "base": landed_base, **start},
            {"type": "run", "agent": "dev", "task": "T1", "verdict": "DONE", "open": 0, "head": head},
            {"type": "run", "agent": "reviewer", "task": "", "verdict": "PASS", "open": 0, "head": head},
            {"type": "run", "agent": "qa", "task": "", "verdict": "PASS", "open": 0, "head": head, "full": True}] + tail
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        for entry in rows:
            handle.write(json.dumps({"summary": "", "at": "2026-11-01T10:00:00+00:00", **entry}) + "\n")
    return json.loads(run("status", "--json", ledger=path, cwd=cwd).stdout)


READY = {"type": "gate", "verdict": "READY", "failed": []}
main_head = git(landed, "rev-parse", "main")
got = landed_ledger("on-main", {"branch": "main", "head": main_head}, [READY], landed)
check("a delivery worked on the base branch itself is never integrated", got.get("integrated") is None, got.get("integrated"))
got = landed_ledger("stale", {"base_ref": "main", "branch": "feat/landed", "head": landed_head},
                    [READY, {"type": "run", "agent": "dev", "task": "fix-1", "verdict": "DONE", "open": 0,
                             "head": landed_head}], landed)
check("a run after the READY gate: no integrated, the fix still goes through its steps",
      got.get("integrated") is None and got["pending"], (got.get("integrated"), got["pending"]))
git(landed, "checkout", "-q", "-b", "feat/later", "main")
open(os.path.join(landed, "d.txt"), "w").write("d\n")
git(landed, "add", "d.txt")
git(landed, "commit", "-q", "-m", "a commit with no run")
later_head = git(landed, "rev-parse", "HEAD")
git(landed, "checkout", "-q", "main")
got = landed_ledger("later", {"base_ref": "main", "branch": "feat/later", "head": main_head}, [READY], landed)
check("the branch got a commit after the merge: no integrated", got.get("integrated") is None, got.get("integrated"))
git(landed, "checkout", "-q", "-b", "feat/squash", "main")
open(os.path.join(landed, "e.txt"), "w").write("e\n")
git(landed, "add", "e.txt")
git(landed, "commit", "-q", "-m", "squashed away")
squash_head = git(landed, "rev-parse", "HEAD")
git(landed, "checkout", "-q", "main")
git(landed, "merge", "-q", "--squash", "feat/squash")
git(landed, "commit", "-q", "-m", "squash")
git(landed, "branch", "-q", "-D", "feat/squash")
open(os.path.join(landed, "f.txt"), "w").write("f\n")
git(landed, "add", "f.txt")
git(landed, "commit", "-q", "-m", "main moves on again")
got = landed_ledger("squash", {"base_ref": "main", "branch": "feat/squash", "head": squash_head}, [READY], landed)
check("squash-merged and its branch deleted after a READY gate: integrated, and main's files are not the delivery's",
      got.get("integrated") == "main" and got["after_full_qa"] is None, (got.get("integrated"), got["after_full_qa"]))
git(landed, "checkout", "-q", "-b", "feat/remote", "main")
open(os.path.join(landed, "g.txt"), "w").write("g\n")
git(landed, "add", "g.txt")
git(landed, "commit", "-q", "-m", "merged on the remote")
remote_head = git(landed, "rev-parse", "HEAD")
git(landed, "checkout", "-q", "--detach", "main")
git(landed, "merge", "-q", "--no-ff", "-m", "pull request", "feat/remote")
git(landed, "update-ref", "refs/remotes/origin/main", "HEAD")
git(landed, "checkout", "-q", "main")
got = landed_ledger("remote", {"base_ref": "main", "branch": "feat/remote", "head": remote_head}, [READY], landed)
check("merged on the remote and fetched, not pulled: integrated", got.get("integrated") == "main", got.get("integrated"))

print("ALL PASS" if all(results) else "SOME FAILED", f"({sum(results)}/{len(results)})")
sys.exit(0 if all(results) else 1)
