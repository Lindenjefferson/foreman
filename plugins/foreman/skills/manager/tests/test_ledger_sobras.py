# copies left over, the free disk, what the project leaves on the machine, preparations; ledger_testlib.py has what every file shares.
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ledger_testlib import *  # noqa: E402,F403


# Copies left after their task was integrated: worktrees, folders and branches status asks to tear down.
left_root = tempfile.mkdtemp(prefix="ledger_left_")
atexit.register(shutil.rmtree, left_root, True)
proj = os.path.join(left_root, "proj")
copies = os.path.join(left_root, "_temp", "proj-worktrees")
os.makedirs(proj)
os.makedirs(copies)
for args in (("init", "-q", "-b", "main"), ("config", "user.email", "t@t.com"), ("config", "user.name", "t"),
             ("commit", "-q", "--allow-empty", "-m", "base"), ("switch", "-q", "-c", "feat/x")):
    git(proj, *args)
git(proj, "branch", "old-merged")
run("start", "--slug", "left", cwd=proj)
done_tree, open_tree, held_tree = (os.path.join(copies, name) for name in ("done", "open", "held"))
inner_tree = os.path.join(proj, ".claude", "worktrees", "agent-1")
git(proj, "worktree", "add", "-q", "-b", "task-done", done_tree)
git(done_tree, "commit", "-q", "--allow-empty", "-m", "done task")
git(proj, "merge", "-q", "--ff-only", "task-done")
git(proj, "worktree", "add", "-q", "-b", "task-open", open_tree)
git(open_tree, "commit", "-q", "--allow-empty", "-m", "open task")
git(proj, "worktree", "add", "-q", "--detach", held_tree)
git(proj, "worktree", "add", "-q", "--detach", inner_tree)
run("claim", "--task", "H1", "--worktree", held_tree, "--origin", "HEAD", cwd=proj)
os.makedirs(os.path.join(copies, "half", "node_modules"))
os.makedirs(os.path.join(copies, "held-saida", "test-results"))
os.makedirs(os.path.join(copies, "open-saida-logs"))
prep_tree = os.path.join(copies, "prep")
git(proj, "worktree", "add", "-q", "-b", "feat/prep", prep_tree)
with open(os.path.join(prep_tree, "plan.md"), "w", encoding="utf-8") as handle:
    handle.write("plano da entrega seguinte, ainda sem commit\n")
part_tree = os.path.join(copies, "partes", "parte-1")  # a project's script keeps its copies one folder down
git(proj, "worktree", "add", "-q", "--detach", part_tree)
with open(os.path.join(part_tree, "running.log"), "w", encoding="utf-8") as handle:
    handle.write("e2e em andamento\n")
r = run("status", "--json", cwd=proj)
left = json.loads(r.stdout).get("leftovers") if r.returncode == 0 else None
norm = lambda path: os.path.normcase(os.path.realpath(path))
found = {(item["kind"], norm(item["path"]) if item.get("path") else item.get("branch")) for item in left or []}
check("status lists an integrated worktree of the copies folder, one in .claude/worktrees, a copy folder with no .git "
      "and the integrated branch, and nothing else",
      found == {("worktree", norm(done_tree)), ("worktree", norm(inner_tree)), ("folder", norm(os.path.join(copies, "half"))),
                ("branch", "task-done")}, left)
check("a claimed worktree, a task not integrated, the delivery branch and a branch older than the base are no leftover",
      not any(item.get("branch") in ("task-open", "feat/x", "main", "old-merged") or
              norm(item.get("path") or "") in (norm(open_tree), norm(held_tree)) for item in left or []), left)
check("the output folder of a copy still there (<copy>-saida, as the kickoff template names it) is no leftover",
      not any(os.path.basename(item.get("path") or "").startswith(("held-saida", "open-saida")) for item in left or []),
      left)
check("a folder that holds a worktree is no leftover folder", not any(
    norm(item.get("path") or "") == norm(os.path.join(copies, "partes")) for item in left or []), left)
check("a worktree with files not yet committed (the next delivery's spec and plan) and its branch are no leftover, "
      "even with no commit past the head",
      not any(item.get("branch") == "feat/prep" or norm(item.get("path") or "") == norm(prep_tree)
              for item in left or []), left)
state = json.loads(r.stdout) if r.returncode == 0 else {"pending": [], "steps": []}
check("each leftover is pending, with the action, so the gate is not ready",
      any("leftover" in item and "done" in item and "remove" in item for item in state["pending"])
      and any(item["step"] == "leftover" for item in state["steps"]) and not state.get("ready_for_gate", True),
      state["pending"])
check("status --check exits 1 while a copy is left", run("status", "--check", cwd=proj).returncode == 1)
git(proj, "worktree", "remove", "--force", done_tree)
git(proj, "worktree", "remove", "--force", inner_tree)
git(proj, "branch", "-D", "task-done")
shutil.rmtree(os.path.join(copies, "half"))
check("once the copies are torn down and the branch deleted, nothing is left over",
      json.loads(run("status", "--json", cwd=proj).stdout).get("leftovers") == [])
# an agent that runs on the main worktree has no copy, so its output folder has no owner: it is that agent's until its
# add is in, and only then a leftover (the gate still waits for it)
named = lambda: [name for name in (os.path.basename(item["path"] or "") for item in json.loads(
    run("status", "--json", cwd=proj).stdout)["leftovers"]) if "-saida" in name]
os.makedirs(os.path.join(copies, "qa-c1-saida"))
check("the output folder of a copy gone is no leftover while a dev is in flight", named() == [], named())
run("release", "--task", "H1", cwd=proj)
check("once nothing is in flight and no qa is due, that output folder is a leftover", named() == ["qa-c1-saida"], named())
run("claim", "--task", "H2", cwd=proj)
run("add", "--agent", "dev", "--verdict", "DONE", "--task", "H2", cwd=proj)
check("while the cycle's qa is due, its output folder is no leftover",
      named() == [] and "qa" in [step["step"] for step in json.loads(run("status", "--json", cwd=proj).stdout)["steps"]],
      run("status", "--json", cwd=proj).stdout[:400])
shutil.rmtree(os.path.join(copies, "qa-c1-saida"))
# the default branch moving after the start (an earlier delivery merged into it, then into this stacked one) holds a
# commit of the head that is not in the base: it is still no leftover, by the name given to --base or by origin/HEAD
BASED = os.path.join(proj, ".superpowers", "based.jsonl")
run("start", "--slug", "based", "--base", "main", ledger=BASED, cwd=proj)
OLD_BASE = os.path.join(proj, ".superpowers", "old-base.jsonl")
with open(OLD_BASE, "w", encoding="utf-8") as handle:
    handle.write(json.dumps({"type": "start", "slug": "old", "base": git(proj, "rev-parse", "main")}) + "\n")
git(proj, "switch", "-q", "main")
git(proj, "commit", "-q", "--allow-empty", "-m", "an earlier delivery merged")
git(proj, "switch", "-q", "feat/x")
git(proj, "merge", "-q", "--no-edit", "main")
branches = lambda ledger: [item.get("branch") for item in json.loads(run("status", "--json", ledger=ledger, cwd=proj)
                                                                    .stdout).get("leftovers") or []]
check("the branch named by start --base is no leftover after it moved", "main" not in branches(BASED), branches(BASED))
git(proj, "update-ref", "refs/remotes/origin/main", "main")
git(proj, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")
check("a ledger that kept only the base's commit leaves out the remote's default branch (origin/HEAD)",
      "main" not in branches(OLD_BASE), branches(OLD_BASE))

# The free disk against the delivery's highest reading and the declared floor: advice in status, never pending.
disk_root = tempfile.mkdtemp(prefix="ledger_disk_")
atexit.register(shutil.rmtree, disk_root, True)
os.makedirs(os.path.join(disk_root, ".superpowers"))
DISK = os.path.join(disk_root, ".superpowers", "ledger.jsonl")
with open(DISK, "w", encoding="utf-8") as handle:
    handle.write(json.dumps({"type": "start", "slug": "disk", "base": "abc"}) + "\n")
with open(os.path.join(disk_root, "CLAUDE.local.md"), "w", encoding="utf-8") as handle:
    handle.write("# p\n\n## Execução em paralelo\n\n- Quanto uma cópia ocupa no pico: memória `4` GB, disco `5` GB\n"
                 "- Disco livre mínimo: `20`\n")


def disk_at(free):
    env = {k: v for k, v in os.environ.items() if not k.startswith("FOREMAN_CAPACITY")}
    env["FOREMAN_CAPACITY_DISK_GB"] = free
    result = subprocess.run([sys.executable, LEDGER, "--ledger", DISK, "status", "--json"], capture_output=True,
                            text=True, encoding="utf-8", env=env, cwd=disk_root)
    text = subprocess.run([sys.executable, LEDGER, "--ledger", DISK, "status"], capture_output=True, text=True,
                          encoding="utf-8", env=env, cwd=disk_root).stdout
    return (json.loads(result.stdout) if result.returncode == 0 else {}), text


def disk_of(state):
    return state.get("disk") or {}


state, _ = disk_at("100")
check("status gives the free disk and the delivery's highest reading, with no warning at the first one",
      disk_of(state).get("free_gb") == 100 and disk_of(state).get("high_gb") == 100
      and disk_of(state).get("warning") is None, state.get("disk"))
state, text = disk_at("97")
check("a drop within one copy's disk peak is no warning", disk_of(state).get("warning") is None, disk_of(state))
state, text = disk_at("90")
check("a drop since the highest reading larger than the copies in flight (at least one) times the disk peak warns, "
      "pointing at what verification writes outside the worktree",
      disk_of(state).get("dropped_gb") == 10 and "outside the worktree" in (disk_of(state).get("warning") or "")
      and "disk:" in text, (disk_of(state), text))
check("the disk warning says the free disk is the machine's, so another project may have used it",
      "the machine's" in (disk_of(state).get("warning") or ""), disk_of(state))
machine_file = os.environ["FOREMAN_MEMORIA"]
sys.path.insert(0, os.path.dirname(LEDGER))
import memoria as memoria_module  # noqa: E402  the key the ledger gives this project
memoria_of_disk = memoria_module.key(disk_root)
os.makedirs(os.path.dirname(machine_file), exist_ok=True)
saved_machine = open(machine_file, encoding="utf-8").read() if os.path.exists(machine_file) else None
fresh = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
with open(machine_file, "w", encoding="utf-8") as handle:
    json.dump({"reservas": [{"projeto": "c:/outro", "nome": "outro-app", "rotulo": "build", "gb": 4, "desde": fresh,
                             "renovada": fresh},
                            {"projeto": memoria_of_disk, "nome": "este-projeto", "rotulo": "T1", "gb": 4,
                             "desde": fresh, "renovada": fresh}], "pedidos": [], "prioridades": {}}, handle)
state, text = disk_at("89")
check("the disk warning names the other projects that hold memory on this machine, to check before this one",
      "outro-app" in (disk_of(state).get("warning") or "") and "outro-app" in text
      and "este-projeto" not in (disk_of(state).get("warning") or ""), (disk_of(state), text))
with open(machine_file, "w", encoding="utf-8") as handle:
    handle.write("{broken")
state, _ = disk_at("88")
check("an unreadable machine file still gives the disk warning, with no names",
      "the machine's" in (disk_of(state).get("warning") or "") and "among them" not in disk_of(state)["warning"],
      disk_of(state))
if saved_machine is None:
    os.remove(machine_file)
else:
    open(machine_file, "w", encoding="utf-8").write(saved_machine)
check("the disk warning is advice, never pending", not any("disk" in item for item in state.get("pending", [])), state.get("pending", []))
state, _ = disk_at("15")
check("below the declared disk floor, status warns naming it", "floor 20" in (disk_of(state).get("warning") or ""),
      disk_of(state))
with open(DISK, "w", encoding="utf-8") as handle:
    handle.write(json.dumps({"type": "start", "slug": "next", "base": "abc"}) + "\n")
state, _ = disk_at("50")
check("a new delivery starts its own highest reading", disk_of(state).get("high_gb") == 50, disk_of(state))
os.remove(os.path.join(disk_root, "CLAUDE.local.md"))
state, _ = disk_at("30")
check("with no disk peak nor floor declared, the reading is kept and nothing warns",
      disk_of(state).get("warning") is None and disk_of(state).get("high_gb") == 50, disk_of(state))

# What the project leaves on this machine: declared in CLAUDE.local.md, measured by footprint and listed by the disk warning.
avd = os.path.join(disk_root, "out", "emu-a.avd")
os.makedirs(os.path.join(avd, "snapshots"))
with open(os.path.join(avd, "userdata.img"), "wb") as handle:
    handle.write(b"x" * 3000)
with open(os.path.join(avd, "snapshots", "boot.img"), "wb") as handle:
    handle.write(b"x" * 2000)
with open(os.path.join(disk_root, "out", "build.log"), "wb") as handle:
    handle.write(b"x" * 100)
lister = f'"{sys.executable}" -c "print(\'stack_a 1kB (virtual 3MB)\'); print(\'stack_b 0.5 kB\'); print(\'no size here\')"'
with open(os.path.join(disk_root, "CLAUDE.local.md"), "w", encoding="utf-8") as handle:
    handle.write("# p\n\n## Execução em paralelo\n\n- Quanto uma cópia ocupa no pico: memória `4` GB, disco `5` GB\n"
                 "\n## O que o projeto deixa na máquina\n\n"
                 "- `out/*.avd` emuladores do projeto\n- `out/build.log`: log da build\n- `nada-*`: sem nada\n"
                 "- _(um caminho ou glob por linha)_\n- uma crase solta ` aqui\n"
                 f"- Comando: `{lister}`\n")


def footprint(*extra):
    env = {k: v for k, v in os.environ.items() if not k.startswith("FOREMAN_CAPACITY")}
    return subprocess.run([sys.executable, LEDGER, "--ledger", DISK, "footprint", *extra], capture_output=True,
                          text=True, encoding="utf-8", env=env, cwd=disk_root)


r = footprint("--json")
got = json.loads(r.stdout) if r.returncode == 0 else {}
items = got.get("items", [])
check("footprint measures each declared path and the project command's lines, largest first",
      [(os.path.basename(i["path"]), i["bytes"]) for i in items] == [("emu-a.avd", 5000), ("stack_a", 1000),
                                                                       ("stack_b", 500), ("build.log", 100)]
      and items[0]["item"] == "emuladores do projeto" and items[3]["item"] == "log da build"
      and items[1]["item"] == "comando" and items[0]["written"], (r.stdout, r.stderr))
check("footprint names a declared path that matches nothing, and skips placeholders, a stray backtick and lines with "
      "no size", got.get("missing") == ["nada-*"] and len(items) == 4 and not got.get("errors"), got)
r = footprint()
check("footprint prints each item with its size and the total", r.returncode == 0 and "emu-a.avd" in r.stdout
      and "stack_a" in r.stdout and "total" in r.stdout, (r.stdout, r.stderr))
state, text = disk_at("100")
state, text = disk_at("80")
check("the disk warning asks for ledger.py footprint and the user's yes before anything goes, without measuring",
      "ledger.py footprint" in (disk_of(state).get("warning") or "") and "yes" in text and "emu-a.avd" not in text, text)
with open(os.path.join(disk_root, "CLAUDE.local.md"), "w", encoding="utf-8") as handle:
    handle.write("# p\n\n## Execução em paralelo\n\n- Quanto uma cópia ocupa no pico: memória `4` GB, disco `5` GB\n"
                 "\n## O que o projeto deixa na máquina\n\n- Comando: `exit 3`\n")
r = footprint("--json")
got = json.loads(r.stdout) if r.returncode == 0 else {}
check("a failing project command is reported, not a crash", r.returncode == 0 and got.get("errors"), (r.stdout, r.stderr))
with open(os.path.join(disk_root, "CLAUDE.local.md"), "w", encoding="utf-8") as handle:
    handle.write("## O que o projeto deixa na máquina\n\n- Comando: `echo 1.5G out`\n")
got = json.loads(footprint("--json").stdout or "{}")
check("a project command whose lines end in no size is reported", got.get("errors") and not got.get("items"), got)
with open(os.path.join(disk_root, "CLAUDE.local.md"), "w", encoding="utf-8") as handle:
    handle.write("## Ambiente\n\n- Ambiente dos comandos: `export FP_SIZE=3kB`\n\n## O que o projeto deixa na máquina\n\n"
                 "- Comando: `printf 'stack_c 2kB\\n' | grep stack; echo \"stack_d $FP_SIZE\"`\n")
got = json.loads(footprint("--json").stdout or "{}")
check("the project command runs in the gate's shell (Git Bash on Windows), after the Ambiente dos comandos prefix",
      sorted((i["path"], i["bytes"]) for i in got.get("items", [])) == [("stack_c", 2000), ("stack_d", 3000)], got)
os.remove(os.path.join(disk_root, "CLAUDE.local.md"))
r = footprint()
check("with nothing declared, footprint says where to declare it", r.returncode == 0
      and "O que o projeto deixa na máquina" in r.stdout, (r.stdout, r.stderr))
with open(os.path.join(disk_root, "CLAUDE.local.md"), "w", encoding="utf-8") as handle:
    handle.write("# p\n\n## Execução em paralelo\n\n- Quanto uma cópia ocupa no pico: memória `4` GB, disco `5` GB\n")
state, text = disk_at("200")
state, text = disk_at("150")
check("with nothing declared, the disk warning says where to declare it",
      "O que o projeto deixa na máquina" in (disk_of(state).get("warning") or ""), disk_of(state))
os.remove(os.path.join(disk_root, "CLAUDE.local.md"))

QUEUE = ".superpowers/queue/ledger.jsonl"
NEXT = ".superpowers/queue/next-seguinte.jsonl"
run("start", "--slug", "atual", ledger=QUEUE)
r = run("start", "--slug", "seguinte", "--next", ledger=QUEUE)
check("start --next opens the next delivery in its own file beside the ledger, naming it for --ledger",
      r.returncode == 0 and os.path.exists(os.path.join(repo, NEXT)) and "--ledger" in r.stdout
      and status(QUEUE)["slug"] == "atual", (r.stdout, r.stderr))
check("start --next twice for one slug is refused",
      run("start", "--slug", "seguinte", "--next", ledger=QUEUE).returncode != 0)
check("a delivery in preparation takes a plan review round", add("reviewer", "FAIL", "plan", 1, ledger=NEXT).returncode == 0)
run("note", "--text", "PD-1 da seguinte", "--validar", "--recommend", "manter", ledger=NEXT)
upcoming = (status(QUEUE).get("next") or [{}])[0]
text = run("status", ledger=QUEUE).stdout
check("the current delivery's status lists the open VALIDAR items of the delivery in preparation",
      [(item["id"], item["text"], item["decision"]) for item in upcoming.get("validar", [])] == [("V1", "PD-1 da seguinte", None)]
      and "VALIDAR V1" in text and NEXT.split("/")[-1] in text, (upcoming, text))
run("validate", "--id", "V1", "--decision", "confirmed by the user", ledger=NEXT)
check("a VALIDAR item validated in the preparation's ledger leaves the current delivery's list",
      (status(QUEUE).get("next") or [{}])[0].get("validar") == [], status(QUEUE).get("next"))
r = run("claim", "--task", "T1", ledger=NEXT)
check("a delivery in preparation refuses a claim: code starts once it is promoted",
      r.returncode != 0 and "start --slug seguinte --archive" in r.stderr, r.stderr)
check("a delivery in preparation refuses a dev run and a cycle review",
      add("dev", "DONE", "T1", ledger=NEXT).returncode != 0 and add("reviewer", "PASS", ledger=NEXT).returncode != 0)
state = status(QUEUE)
queued = state.get("next") or []
check("the current delivery's status lists the next one and what its preparation still needs, as advice",
      [item["slug"] for item in queued] == ["seguinte"] and any("plan review round 1 FAIL" in text
                                                                 for text in queued[0]["pending"])
      and not any("seguinte" in text for text in state["pending"]), state.get("next"))
state = status(NEXT)
check("the preparation's own status is never ready for the gate", not state["ready_for_gate"]
      and any("start --slug seguinte --archive" in text for text in state["pending"]), state["pending"])
QUEUE_TREE = os.path.join(repo, "..", "_temp", os.path.basename(repo) + "-worktrees", "queue-T9")
subprocess.run(["git", "worktree", "add", "-q", "-b", "wt/queue-T9", QUEUE_TREE], cwd=repo, capture_output=True)
state = status(NEXT)
check("the preparation leaves the copies and the disk to the current delivery: none of its worktrees is a leftover there",
      state["leftovers"] == [] and state["disk"] is None, (state["leftovers"], state["disk"]))
subprocess.run(["git", "worktree", "remove", "--force", QUEUE_TREE],
               cwd=repo, capture_output=True)
subprocess.run(["git", "branch", "-D", "wt/queue-T9"], cwd=repo, capture_output=True)
# the preparation's own worktree, made from the delivery head with nothing written yet, is no leftover of the
# current delivery once start --next names it (also given after the preparation opened)
PREP_TREE = os.path.join(repo, "..", "_temp", os.path.basename(repo) + "-worktrees", "seguinte-prep")
subprocess.run(["git", "worktree", "add", "-q", "-b", "docs/seguinte-prep", PREP_TREE], cwd=repo, capture_output=True)
prep_left = lambda: [item for item in status(QUEUE)["leftovers"]
                     if item.get("branch") == "docs/seguinte-prep" or os.path.normcase(os.path.realpath(
                         item.get("path") or "")) == os.path.normcase(os.path.realpath(PREP_TREE))]
check("a clean worktree no preparation names is a leftover", [item["kind"] for item in prep_left()] == ["worktree"],
      prep_left())
r = run("start", "--slug", "seguinte", "--next", "--worktree", PREP_TREE, ledger=QUEUE)
check("start --next --worktree on an open preparation records its worktree", r.returncode == 0, r.stderr)
check("the worktree a preparation names, clean and with no commit past the head, and its branch are no leftover",
      prep_left() == [], prep_left())
check("start --next --worktree is refused once the preparation has a worktree",
      run("start", "--slug", "seguinte", "--next", "--worktree", PREP_TREE, ledger=QUEUE).returncode != 0)
subprocess.run(["git", "worktree", "remove", "--force", PREP_TREE], cwd=repo, capture_output=True)
subprocess.run(["git", "branch", "-D", "docs/seguinte-prep"], cwd=repo, capture_output=True)
shutil.rmtree(os.path.join(repo, "..", "_temp", os.path.basename(repo) + "-worktrees"), ignore_errors=True)
add("reviewer", "PASS", "plan", ledger=NEXT, seconds=60)
run("defer", "--text", "item da preparação", "--recommend", "deixar", ledger=NEXT)
r = run("start", "--slug", "seguinte", "--archive", ledger=QUEUE)
state = status(QUEUE)
check("start of the queued slug promotes its preparation with its review rounds and deferred items",
      r.returncode == 0 and "promoted" in r.stdout and not os.path.exists(os.path.join(repo, NEXT))
      and state["slug"] == "seguinte" and state["metrics"]["reviews"]["plan"]["rounds"] == 2
      and [item["id"] for item in state["deferred"]] == ["D1"] and not state.get("next"), (r.stdout, r.stderr, state))
check("the promoted delivery takes claims", run("claim", "--task", "T1", ledger=QUEUE).returncode == 0)
QUEUED_CLOCK = os.path.join(repo, ".superpowers", "clock", "ledger.jsonl")
os.makedirs(os.path.dirname(QUEUED_CLOCK), exist_ok=True)
with open(QUEUED_CLOCK, "w", encoding="utf-8") as handle:
    for entry in ({"type": "start", "slug": "c", "base": head(), "at": "2026-10-30T00:00:00+00:00",
                   "promoted": "2026-10-30T01:00:00+00:00"},
                  {"type": "run", "agent": "reviewer", "task": "plan", "verdict": "PASS", "seconds": 600,
                   "at": "2026-10-30T00:10:00+00:00"},
                  {"type": "run", "agent": "dev", "task": "T1", "verdict": "DONE", "seconds": 600,
                   "at": "2026-10-30T01:10:00+00:00"}):
        handle.write(json.dumps(entry) + "\n")
clock = status(QUEUED_CLOCK)["metrics"]["time"]["delivery"]
check("the wait in the queue, from the last preparation entry to the promotion, is left out of the delivery's clock",
      clock["elapsed"] == 1200 and clock["queued"] == 3000 and clock["share"] == 1.0, clock)

# A task of the next delivery's approved plan that collides with nothing of the current one starts before the promotion
AHEAD = ".superpowers/early/ledger.jsonl"
AHEAD_NEXT = ".superpowers/early/next-b.jsonl"
for name, text in (("plan-a.md", "# a\n### T1\n- Touches: `src/a.txt`\n### T2\n- Touches: `src/shared.txt`, schema\n"),
                   ("plan-b.md", "# b\n### B1\n- Touches: `src/b.txt`\n### B2\n- Touches: `src/a.txt`\n"
                                 "### B3\n- Touches: `src/shared.txt`\n### B4\n- Goal: no touches line\n"
                                 "### B5\n- Touches: `src/`\n")):
    with open(os.path.join(repo, name), "w", encoding="utf-8") as handle:
        handle.write(text)
run("start", "--slug", "a", "--plan", "plan-a.md", ledger=AHEAD)
run("scope", "--cycle", "1", "--tasks", "T1,T2", ledger=AHEAD)
os.makedirs(os.path.join(repo, "src"), exist_ok=True)
with open(os.path.join(repo, "src", "a.txt"), "w", encoding="utf-8") as handle:
    handle.write("a\n")
subprocess.run(["git", "add", "src/a.txt"], cwd=repo, check=True)
subprocess.run(["git", "commit", "-q", "-m", "T1"], cwd=repo, check=True)
add("dev", "DONE", "T1", ledger=AHEAD)
run("start", "--slug", "b", "--next", ledger=AHEAD)
r = run("claim", "--task", "B1", ledger=AHEAD_NEXT)
check("before its plan is approved (plan --path), a preparation still refuses a claim",
      r.returncode != 0 and "plan --path" in r.stderr, r.stderr)
run("plan", "--path", "plan-b.md", ledger=AHEAD_NEXT)
r = run("claim", "--task", "B1", ledger=AHEAD_NEXT)
check("a task of the approved next plan whose Touches: cross nothing of the current delivery is claimed",
      r.returncode == 0, r.stderr)
r = run("claim", "--task", "B2", ledger=AHEAD_NEXT)
check("a task touching a file the current delivery changed is refused, naming it",
      r.returncode != 0 and "src/a.txt" in r.stderr, r.stderr)
r = run("claim", "--task", "B3", ledger=AHEAD_NEXT)
check("a task touching what a task of the current delivery still to do touches is refused, naming both",
      r.returncode != 0 and "src/shared.txt" in r.stderr and "T2" in r.stderr, r.stderr)
r = run("claim", "--task", "B5", ledger=AHEAD_NEXT)
check("a folder in Touches: collides with a file inside it", r.returncode != 0 and "src/" in r.stderr, r.stderr)
r = run("claim", "--task", "B4", ledger=AHEAD_NEXT)
check("a task with no Touches: line is refused: nothing says it does not collide",
      r.returncode != 0 and "Touches:" in r.stderr, r.stderr)
upcoming = (status(AHEAD).get("next") or [{}])[0]
check("the current delivery's status lists the claims of the next one", upcoming.get("claims") == ["B1"], upcoming)
check("a dev run of the preparation needs its claim",
      add("dev", "DONE", "B9", ledger=AHEAD_NEXT).returncode != 0)
r = add("dev", "DONE", "B1", ledger=AHEAD_NEXT)
check("the claimed task's dev run goes in the preparation", r.returncode == 0, r.stderr)
check("a cycle review still waits for the promotion", add("reviewer", "PASS", ledger=AHEAD_NEXT).returncode != 0)
r = run("start", "--slug", "b", "--archive", ledger=AHEAD)
state = status(AHEAD)
check("the promotion keeps the task done before it", r.returncode == 0 and state["slug"] == "b"
      and state["tasks"].get("B1") == "DONE", (r.stderr, state["tasks"]))

print("ALL PASS" if all(results) else "SOME FAILED", f"({sum(results)}/{len(results)})")
sys.exit(0 if all(results) else 1)
