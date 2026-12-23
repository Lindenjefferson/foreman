# capacity, task size, measuring runs, the interface, the plan, security and the clock; ledger_testlib.py has what every file shares.
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ledger_testlib import *  # noqa: E402,F403


# capacity: the measure, the CLAUDE.local.md lines and the decision
capacity_root = tempfile.mkdtemp(prefix="capacity_")
atexit.register(shutil.rmtree, capacity_root, True)
capacity_count = [0]




def capacity(local_text=None, memory="10", disk="500", autonomous=False, started=True, extra=()):
    capacity_count[0] += 1
    folder = os.path.join(capacity_root, f"p{capacity_count[0]}")
    os.makedirs(os.path.join(folder, ".superpowers"))
    if local_text is not None:
        with open(os.path.join(folder, "CLAUDE.local.md"), "w", encoding="utf-8") as handle:
            handle.write(local_text)
    path = os.path.join(folder, ".superpowers", "ledger.jsonl")
    if started:
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(json.dumps({"type": "start", "slug": "x", "base": "abc"}) + "\n")
            if autonomous:
                handle.write(json.dumps({"type": "mode", "mode": "autonomous"}) + "\n")
    env = {k: v for k, v in os.environ.items() if not k.startswith("FOREMAN_CAPACITY")}
    for key, value in (("MEMORY", memory), ("DISK", disk)):
        if value is not None:
            env[f"FOREMAN_CAPACITY_{key}_GB"] = value
    return subprocess.run([sys.executable, LEDGER, "--ledger", path, "capacity", *extra], capture_output=True,
                          text=True, encoding="utf-8", env=env)


def capacity_json(*args, **kwargs):
    result = capacity(*args, extra=("--json",), **kwargs)
    return json.loads(result.stdout) if result.stdout.strip().startswith("{") else {"error": result.stderr}


got = capacity_json(parallel(peak="`5.3`"))
check("capacity peak in backticks", got.get("peak_gb") == 5.3, got)
got = capacity_json(parallel(peak="~5,3 GB no pico"))
check("capacity peak in free text with a comma and ~", got.get("peak_gb") == 5.3, got)
got = capacity_json(parallel(peak="5.3 G"))
check("capacity peak with G and a dot", got.get("peak_gb") == 5.3, got)
got = capacity_json(parallel(peak="~5,3 GB; Disco: 4 GB"))
check("capacity line with a memory peak and a disk peak", got.get("peak_gb") == 5.3 and got.get("disk_peak_gb") == 4, got)
got = capacity_json(parallel(peak="Disco: 4 GB"))
check("capacity line with only a disk peak leaves the memory peak unknown",
      got.get("peak_gb") is None and got.get("disk_peak_gb") == 4, got)
got = capacity_json(parallel(peak='_(memória e disco; ou "a medir")_'))
check("capacity placeholder peak is unknown", got.get("peak_gb") is None and got.get("copies") is None, got)
got = capacity_json(parallel(peak="a medir"))
check("capacity 'a medir' peak is unknown", got.get("peak_gb") is None and got.get("copies") is None, got)
got = capacity_json(parallel(peak="`5`", floor="`2.5`"))
check("capacity floor in backticks", got.get("floor_gb") == 2.5, got)
got = capacity_json(parallel(peak="`5`", floor="_(GB; abaixo disso o manager espera)_"))
check("capacity placeholder floor is missing", got.get("floor_gb") is None, got)
got = capacity_json(parallel(peak="`5`"))
check("capacity missing floor is null", got.get("floor_gb") is None, got)
for text, want in (("`2`", 2), ("uma", 1), ("Duas cópias", 2), ("three", 3), ("quatro", 4), ("2 cópias, e 1 GB livre", 2)):
    got = capacity_json(parallel(peak="`1`", heavy=text))
    check(f"capacity heavy limit from {text!r}", got.get("heavy_limit") == want, got)
got = capacity_json(parallel(peak="`1`", heavy="_(quantas cópias pesadas ao mesmo tempo)_"))
check("capacity placeholder heavy limit is missing", got.get("heavy_limit") is None, got)
got = capacity_json(parallel(peak="`1`"))
check("capacity missing heavy limit is null", got.get("heavy_limit") is None, got)

got = capacity_json(parallel(peak="`2`", floor="`0`"), memory="6")
check("capacity copies just fit (6 - 2n >= 2 gives 2)", got.get("copies") == 2 and got.get("dispatch") is True, got)
got = capacity_json(parallel(peak="`2`", floor="`0`"), memory="5.99")
check("capacity copies just do not fit", got.get("copies") == 1, got)
got = capacity_json(parallel(peak="`2`", floor="`0`"), memory="1.9")
check("capacity copies never negative", got.get("copies") == 0, got)
got = capacity_json(parallel(peak="`2`", floor="`3`"), memory="7")
check("capacity floor above the peak keeps the floor free (7 - 2n >= 3 gives 2)", got.get("copies") == 2, got)
got = capacity_json(parallel(peak="`2`", floor="`3`"), memory="6.9")
check("capacity floor above the peak, just short", got.get("copies") == 1, got)
got = capacity_json(parallel(peak="`5.3`", floor="`2.5`"), memory="4.5")
check("capacity example: no parallel copy, one dispatch fits",
      got.get("copies") == 0 and got.get("dispatch") is True and "no parallel copy" in got.get("reason", ""), got)
got = capacity_json(parallel(peak="`1`", floor="`2`"), memory="2")
check("capacity free memory equal to the floor dispatches", got.get("dispatch") is True, got)
got = capacity_json(parallel(peak="`1`", floor="`0`"), disk="7")
check("capacity without a disk peak ignores the disk", got.get("copies") == 9, got)
got = capacity_json(parallel(peak="`1` GB; disco 4 GB", floor="`0`"), memory="100", disk="12")
check("capacity disk cap (12 - 4n >= 4 gives 2)", got.get("copies") == 2, got)
got = capacity_json(parallel(peak="`1` GB; disco 4 GB", floor="`0`"), memory="100", disk="11.9")
check("capacity disk cap, just short", got.get("copies") == 1, got)
got = capacity_json(parallel(peak="`1`", floor="`0`", heavy="`2`"), memory="100")
check("capacity supervised mode caps by the heavy limit", got.get("copies") == 2 and got.get("autonomous") is False, got)
got = capacity_json(parallel(peak="`1`", floor="`0`", heavy="`2`"), memory="100", autonomous=True)
check("capacity autonomous mode ignores the heavy limit", got.get("copies") == 99 and got.get("autonomous") is True, got)
got = capacity_json(parallel(peak="`1`", floor="`0`", heavy="`2`"), memory="100", started=False)
check("capacity with no ledger is supervised", got.get("autonomous") is False and got.get("copies") == 2, got)
got = capacity_json(parallel(peak="`1`", floor="`0`", heavy="`5`"), memory="3.5")
check("capacity heavy limit above what memory allows does not raise it", got.get("copies") == 2, got)

for value in ("", "abc", "-1"):
    got = capacity_json(parallel(peak="`1`", floor="`2`"), memory=value)
    result = capacity(parallel(peak="`1`", floor="`2`"), memory=value)
    check(f"capacity memory override {value!r} is unknown",
          got.get("memory_free_gb") is None and got.get("dispatch") is None and got.get("copies") is None
          and result.returncode == 0, (got, result.stderr))
got = capacity_json(None, memory="8", started=False)
check("capacity with no ledger and no CLAUDE.local.md",
      got.get("peak_gb") is None and got.get("floor_gb") is None and got.get("heavy_limit") is None
      and got.get("dispatch") is None and got.get("copies") is None and "floor unknown" in got.get("reason", ""), got)
result = capacity(parallel(peak="`1`", floor="`2.5`"), memory="2.4")
check("capacity below the floor exits 1", result.returncode == 1 and result.stdout.startswith("capacity:"), result)
got = capacity_json(parallel(peak="`1`", floor="`2.5`"), memory="2.4")
check("capacity below the floor: dispatch false, no copies", got.get("dispatch") is False and got.get("copies") == 0, got)
result = capacity(parallel(peak="`1`", floor="`2.5`"), memory="2.5")
check("capacity at the floor exits 0 with a single capacity line",
      result.returncode == 0 and result.stdout.startswith("capacity:") and len(result.stdout.splitlines()) == 1, result)
got = capacity_json(parallel(peak="`1`"), memory="4", disk="9")
check("capacity JSON shape", sorted(got) == sorted(["memory_free_gb", "disk_free_gb", "peak_gb", "disk_peak_gb", "floor_gb",
                                                    "heavy_limit", "autonomous", "dispatch", "copies", "reason", "reserved",
                                                    "others_gb"])
      and got["memory_free_gb"] == 4 and got["disk_free_gb"] == 9 and isinstance(got["reason"], str), got)
# the real CLAUDE.local.md of Controle Financeiro: the floor and the heavy limit live in free text
CF_LOCAL = """# Controle Financeiro — este computador

## Execução em paralelo

- Quanto uma cópia ocupa no pico, com a preparação, o armazenamento de dados e a verificação (build e suíte): a suíte e2e inteira com 3 workers chegou a ~5,3 GB (node 2,1 GB, WSL/Docker 1,9 GB, Chromium headless 1,3 GB); a pilha de cópia do Supabase soma ao WSL. Disco: medir. A memória livre desta máquina oscila entre 2 e 5 GB, então um despacho novo só sai com mais de ~2 GB livres, e no máximo duas tarefas com pilha, build e Playwright ao mesmo tempo.
- O Lenovo Vantage (`MachineFixSystemAddin`) já chegou a ocupar ~3,9 GB; com a memória baixa e nada da entrega rodando, conferir esse processo primeiro.
- O dono usa a máquina ao mesmo tempo (Chrome, Discord e outros abertos), o que tira de 1 a 2 GB da memória livre. Com o dono presente, rodar uma cópia pesada por vez (pilha, build e Playwright) e tratar menos de ~1 GB livre como falta de recurso.
"""
result = capacity(CF_LOCAL, memory="0.7")
got = capacity_json(CF_LOCAL, memory="0.7")
check("capacity CF lines: 0.7 GB free is below the free-text floor of 2",
      got.get("dispatch") is False and got.get("floor_gb") == 2 and result.returncode == 1, (got, result.stdout))
got = capacity_json(CF_LOCAL, memory="12", disk="9")
check("capacity CF lines: no bogus disk peak from the memory sentence",
      got.get("disk_peak_gb") is None and got.get("peak_gb") == 5.3 and got.get("copies") == 1, got)
got = capacity_json(CF_LOCAL, memory="100")
check("capacity CF lines: heavy limit 1 from 'uma cópia pesada por vez' caps supervised copies",
      got.get("heavy_limit") == 1 and got.get("copies") == 1, got)
got = capacity_json(CF_LOCAL, memory="100", autonomous=True)
check("capacity CF lines: autonomous ignores the free-text heavy limit", got.get("copies") == 17, got)
got = capacity_json(parallel(peak="`1`", floor="`3`", heavy="`2`")
                    + "- Um despacho só sai com mais de ~9 GB livres; uma cópia pesada por vez." + chr(10), memory="100")
check("capacity template labels win over free text", got.get("floor_gb") == 3 and got.get("heavy_limit") == 2, got)
result = capacity(parallel(peak="`1`"), memory="8")
got = capacity_json(parallel(peak="`1`"), memory="8")
check("capacity unknown floor: dispatch null, exit 0, says what to fill",
      got.get("dispatch") is None and result.returncode == 0 and "floor 0" not in got.get("reason", "")
      and 'floor unknown: fill the "Memória livre mínima para despachar" line of CLAUDE.local.md' in got.get("reason", ""), got)
got = capacity_json(parallel(peak="`1`", heavy="Duas cópias, e 1 GB livre"))
check("capacity heavy limit: the word before the digit wins", got.get("heavy_limit") == 2, got)
got = capacity_json(parallel(peak="`1`", floor="`0`", heavy="`0`"), memory="100")
check("capacity heavy limit 0 is unknown, no cap", got.get("heavy_limit") is None and got.get("copies") == 99, got)
got = capacity_json(parallel(peak="`1`", floor="`0`"), memory="8")
check("capacity reason names the memory override", "memory from FOREMAN_CAPACITY_MEMORY_GB" in got.get("reason", ""), got)
got = capacity_json(parallel(peak="~5 GB. Disco: medir. Oscila entre 2 e 5 GB; ou 4.5 GB", floor="`1`"), memory="100")
check("capacity disk 'medir' is unknown", got.get("disk_peak_gb") is None, got)
got = capacity_json(parallel(peak="`1` GB; disco 4.5 GB. Outra frase 9 GB", floor="`1`"), memory="100")
check("capacity disk peak stops at the sentence end and keeps a decimal dot", got.get("disk_peak_gb") == 4.5, got)

result = subprocess.run([sys.executable, LEDGER, "--ledger", os.path.join(capacity_root, "p1", ".superpowers", "ledger.jsonl"),
                         "capacity"], capture_output=True, text=True, encoding="utf-8")
check("capacity measures the machine without overrides",
      result.stdout.startswith("capacity:") and result.returncode in (0, 1), result)


# diff size of each dev task
SIZE = ".superpowers/size.jsonl"
size_tree = os.path.join(worktrees, "size")


def put(cwd, name, text, message):
    with open(os.path.join(cwd, name), "wb") as handle:
        handle.write(text if isinstance(text, bytes) else text.encode("utf-8"))
    git(cwd, "add", name)
    git(cwd, "commit", "-q", "-m", message)


def ledger_entries(ledger):
    with open(os.path.join(repo, ledger), encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def diff_of(ledger, task):
    found = [entry for entry in ledger_entries(ledger) if entry.get("agent") == "dev" and entry.get("task") == task]
    return found[-1].get("diff") if found else "no run"


run("start", "--slug", "size", ledger=SIZE)
put(repo, "s1.txt", "a\nb\nc\n", "S1")
add("dev", "DONE", "S1", ledger=SIZE)
check("a sequential task with no previous run is measured from the delivery base",
      diff_of(SIZE, "S1") == {"files": 1, "added": 3, "removed": 0}, diff_of(SIZE, "S1"))
put(repo, "s1.txt", "a\nb\nX\nY\n", "S2")
add("dev", "DONE", "S2", ledger=SIZE)
check("a sequential task is measured from the head the previous run stored",
      diff_of(SIZE, "S2") == {"files": 1, "added": 2, "removed": 1}, diff_of(SIZE, "S2"))
put(repo, "bin.dat", b"\x00\x01\x02\xff" * 50, "binary")
put(repo, "s3.txt", "one\n", "S3 text")
add("dev", "DONE", "S3", ledger=SIZE)
check("a binary file counts as one file and no lines",
      diff_of(SIZE, "S3") == {"files": 2, "added": 1, "removed": 0}, diff_of(SIZE, "S3"))
add("reviewer", "PASS", ledger=SIZE)
put(repo, "s4.txt", "x\ny\n", "S4")
add("dev", "DONE_WITH_CONCERNS", "fix-1", ledger=SIZE)
check("the previous run of any agent sets the start",
      diff_of(SIZE, "fix-1") == {"files": 1, "added": 2, "removed": 0}, diff_of(SIZE, "fix-1"))

git(repo, "worktree", "add", "-q", "--detach", size_tree)
origin = git(size_tree, "rev-parse", "HEAD")
run("claim", "--task", "W1", "--worktree", size_tree, "--origin", origin, ledger=SIZE)
put(size_tree, "w1.txt", "1\n2\n3\n4\n", "W1 commit")
put(repo, "other.txt", "o\n" * 10, "another task integrated")
r = add("dev", "DONE", "W1", ledger=SIZE)
check("a worktree task counts only its own commits, though the main head moved",
      r.returncode == 0 and diff_of(SIZE, "W1") == {"files": 1, "added": 4, "removed": 0},
      (r.stderr, diff_of(SIZE, "W1")))

def at_head(ledger, task):
    return [entry for entry in ledger_entries(ledger) if entry["type"] == "claim" and entry["task"] == task][-1]


SEQ = ".superpowers/seq.jsonl"
run("start", "--slug", "seq", ledger=SEQ)
put(repo, "plan.md", "p\n" * 200, "docs: plan")
run("claim", "--task", "Q1", ledger=SEQ)
check("claim stores the delivery head at dispatch", at_head(SEQ, "Q1").get("head") == git(repo, "rev-parse", "HEAD"),
      at_head(SEQ, "Q1"))
put(repo, "q1.txt", "one\n", "Q1 commit")
add("dev", "DONE", "Q1", ledger=SEQ)
check("a sequential T1 after a plan commit counts only its own lines",
      diff_of(SEQ, "Q1") == {"files": 1, "added": 1, "removed": 0}, diff_of(SEQ, "Q1"))
put(repo, "errata.md", "e\n" * 5, "docs: errata")
run("claim", "--task", "Q2", ledger=SEQ)
put(repo, "q2.txt", "a\nb\n", "Q2 commit")
add("dev", "DONE", "Q2", ledger=SEQ)
check("an errata commit between runs is not charged to the next task",
      diff_of(SEQ, "Q2") == {"files": 1, "added": 2, "removed": 0}, diff_of(SEQ, "Q2"))

BARE = ".superpowers/bare-claim.jsonl"
run("start", "--slug", "bare-claim", ledger=BARE)
put(repo, "plan2.md", "p\n" * 7, "docs: plan 2")
with open(os.path.join(repo, BARE), "a", encoding="utf-8", newline="\n") as handle:
    handle.write(json.dumps({"type": "claim", "task": "O1", "at": "2026-10-01T10:00:00+00:00"}) + "\n")
put(repo, "o1.txt", "x\n", "O1 commit")
add("dev", "DONE", "O1", ledger=BARE)
check("a claim without head (an old ledger) falls back to the delivery base",
      diff_of(BARE, "O1") == {"files": 2, "added": 8, "removed": 0}, diff_of(BARE, "O1"))
put(repo, "o2.txt", "y\n", "O2 commit")
with open(os.path.join(repo, BARE), "a", encoding="utf-8", newline="\n") as handle:
    handle.write(json.dumps({"type": "claim", "task": "O2", "at": "2026-10-01T10:00:00+00:00"}) + "\n")
add("dev", "DONE", "O2", ledger=BARE)
check("a claim without head falls back to the head the previous run stored",
      diff_of(BARE, "O2") == {"files": 1, "added": 1, "removed": 0}, diff_of(BARE, "O2"))

REBASE = ".superpowers/rebase.jsonl"
rebase_tree = os.path.join(worktrees, "rebase")
run("start", "--slug", "rebase", ledger=REBASE)
git(repo, "worktree", "add", "-q", "--detach", rebase_tree)
run("claim", "--task", "R1", "--worktree", rebase_tree, "--origin", git(rebase_tree, "rev-parse", "HEAD"), ledger=REBASE)
put(rebase_tree, "r1.txt", "1\n2\n", "R1 commit")
put(repo, "integrated.txt", "i\n" * 50, "another task integrated")
git(rebase_tree, "rebase", "-q", git(repo, "rev-parse", "HEAD"))
r = add("dev", "DONE", "R1", ledger=REBASE)
check("a rebased worktree counts only its own lines, not the integration it was rebased onto",
      r.returncode == 0 and diff_of(REBASE, "R1") == {"files": 1, "added": 2, "removed": 0}, (r.stderr, diff_of(REBASE, "R1")))

NOORIGIN = ".superpowers/noorigin.jsonl"
noorigin_tree = os.path.join(worktrees, "noorigin")
run("start", "--slug", "noorigin", ledger=NOORIGIN)
git(repo, "worktree", "add", "-q", "--detach", noorigin_tree)
run("claim", "--task", "N1", "--worktree", noorigin_tree, ledger=NOORIGIN)
put(noorigin_tree, "n1.txt", "1\n2\n3\n", "N1 commit")
put(repo, "integrated2.txt", "i\n" * 20, "another task integrated")
r = add("dev", "DONE", "N1", ledger=NOORIGIN)
check("a worktree claim made without --origin is measured from the merge-base",
      r.returncode == 0 and diff_of(NOORIGIN, "N1") == {"files": 1, "added": 3, "removed": 0}, (r.stderr, diff_of(NOORIGIN, "N1")))

FASTFWD = ".superpowers/fastfwd.jsonl"
fastfwd_tree = os.path.join(worktrees, "fastfwd")
run("start", "--slug", "fastfwd", ledger=FASTFWD)
git(repo, "worktree", "add", "-q", "--detach", fastfwd_tree)
run("claim", "--task", "F1", "--worktree", fastfwd_tree, "--origin", git(fastfwd_tree, "rev-parse", "HEAD"), ledger=FASTFWD)
put(fastfwd_tree, "f1.txt", "1\n2\n3\n4\n5\n", "F1 commit")
git(repo, "merge", "-q", "--ff-only", git(fastfwd_tree, "rev-parse", "HEAD"))
r = add("dev", "DONE", "F1", ledger=FASTFWD)
check("a worktree task integrated by fast-forward before its add is measured from the claim's origin",
      r.returncode == 0 and diff_of(FASTFWD, "F1") == {"files": 1, "added": 5, "removed": 0}, (r.stderr, diff_of(FASTFWD, "F1")))

WIP = ".superpowers/wip.jsonl"
wip_tree = os.path.join(worktrees, "wip")
run("start", "--slug", "wip", ledger=WIP)
git(repo, "worktree", "add", "-q", "--detach", wip_tree)
run("claim", "--task", "P1", "--worktree", wip_tree, "--origin", git(wip_tree, "rev-parse", "HEAD"), ledger=WIP)
put(wip_tree, "p1.txt", "1\n2\n3\n", "wip: P1 first part")
add("dev", "NEEDS_CONTEXT", "P1", ledger=WIP)
first = [e for e in ledger_entries(WIP) if e.get("agent") == "dev"][-1]
check("a worktree run stores the tip it was measured at",
      first.get("tip") == git(wip_tree, "rev-parse", "HEAD") and first["diff"]["added"] == 3, first)
run("claim", "--task", "P1", "--worktree", wip_tree, "--origin", git(wip_tree, "rev-parse", "HEAD"), ledger=WIP)
put(wip_tree, "p1b.txt", "a\nb\n", "P1 second part")
add("dev", "NEEDS_CONTEXT", "P1", ledger=WIP)
check("a re-claimed task does not count its wip lines twice",
      diff_of(WIP, "P1") == {"files": 1, "added": 2, "removed": 0}
      and status(WIP)["metrics"]["lines"]["tasks"] == {"P1": 5}, (diff_of(WIP, "P1"), status(WIP)["metrics"]["lines"]))
run("claim", "--task", "P1", "--worktree", wip_tree, "--origin", git(wip_tree, "rev-parse", "HEAD"), ledger=WIP)
git(wip_tree, "reset", "-q", "--hard", first["tip"])
put(wip_tree, "p2.txt", "q\n", "P1 redone")
add("dev", "DONE_WITH_CONCERNS", "P1", ledger=WIP)
check("a stored tip that is not an ancestor of the tip is ignored",
      diff_of(WIP, "P1") == {"files": 2, "added": 4, "removed": 0}, diff_of(WIP, "P1"))

SIMP = ".superpowers/simpler.jsonl"
run("start", "--slug", "simpler", ledger=SIMP)
r = run("add", "--agent", "dev", "--verdict", "NEEDS_CONTEXT", "--simpler", "--task", "S1", ledger=SIMP)
check("--simpler is gone: add refuses it and writes nothing", r.returncode != 0 and ledger_lines(SIMP) == 1, r.stderr)
with open(os.path.join(repo, SIMP), "a", encoding="utf-8", newline="\n") as handle:
    handle.write(json.dumps({"type": "run", "agent": "dev", "task": "S1", "verdict": "NEEDS_CONTEXT", "open": 0,
                             "head": "", "simpler": True, "at": "2026-10-01T10:00:00+00:00"}) + "\n")
add("dev", "NEEDS_CONTEXT", "S2", ledger=SIMP)
add("dev", "BLOCKED", "S3", ledger=SIMP)
add("dev", "NEEDS_CONTEXT", "S4", ledger=SIMP)
add("dev", "DONE", "S5", ledger=SIMP)
found = status(SIMP)["metrics"].get("verdicts")
check("metrics.verdicts counts the questions and the blocks over the dev runs; an older simpler run is a question",
      found == {"needs_context": 3, "blocked": 1}, found)

BROKEN = ".superpowers/broken.jsonl"
run("start", "--slug", "broken", ledger=BROKEN)
with open(os.path.join(repo, BROKEN), encoding="utf-8") as handle:
    text = handle.read().replace(git(repo, "rev-parse", "HEAD"), "0" * 40)
with open(os.path.join(repo, BROKEN), "w", encoding="utf-8", newline="\n") as handle:
    handle.write(text)
r = add("dev", "DONE", "B1", ledger=BROKEN)
check("a git failure stores no diff and the add still succeeds",
      r.returncode == 0 and "0" * 40 in text and "diff" not in ledger_entries(BROKEN)[-1],
      (r.stderr, ledger_entries(BROKEN)[-1]))

LINES = ".superpowers/lines.jsonl"
at = "2026-10-01T10:00:00+00:00"
with open(os.path.join(repo, LINES), "w", encoding="utf-8", newline="\n") as handle:
    handle.write(json.dumps({"type": "start", "slug": "lines", "base": "abc", "at": at}) + "\n")
    for task, verdict, diff in (("T1", "NEEDS_CONTEXT", {"files": 1, "added": 5, "removed": 5}),
                                ("T1", "DONE", {"files": 3, "added": 90, "removed": 20}),
                                ("T2", "DONE", {"files": 1, "added": 40, "removed": 0}),
                                ("T3", "DONE", None),
                                ("fix-1", "DONE", {"files": 1, "added": 20, "removed": 10}),
                                ("cleanup", "DONE", {"files": 2, "added": 2, "removed": 10})):
        entry = {"type": "run", "agent": "dev", "task": task, "verdict": verdict, "open": 0, "head": "", "at": at}
        handle.write(json.dumps({**entry, **({"diff": diff} if diff else {})}) + "\n")
lines = status(LINES)["metrics"].get("lines")
check("metrics.lines sums the lines per task over its dev runs, the total and the unmeasured runs",
      lines and lines["tasks"] == {"T1": 120, "T2": 40, "fix-1": 30, "cleanup": 12} and lines["total"] == 202
      and lines["unmeasured"] == 1, lines)
check("metrics.lines gives the follow-up lines (fix-N and cleanup) and their share, to 2 decimals",
      lines and lines["follow_up"] == 42 and lines["share"] == 0.21, lines)
old = status(".superpowers/legacy.jsonl")["metrics"].get("lines")
check("an old ledger without diff counts every dev run as unmeasured, total 0 and share null",
      old == {"tasks": {}, "total": 0, "follow_up": 0, "share": None, "unmeasured": 2}, old)

IDLE = ".superpowers/idle.jsonl"
run("start", "--slug", "idle", ledger=IDLE)
run("claim", "--task", "I1", ledger=IDLE)
state = status(IDLE)
check("a claim in flight says how long it has been waiting, and that nothing is committed yet",
      state["claims"][0]["waiting_minutes"] == 0 and state["claims"][0]["committed"] is False, state["claims"])
check("the claim's text line names the waiting time and does not tell the manager to wait for a notification",
      "waiting 0m" in run("status", ledger=IDLE).stdout
      and "notification" not in run("status", ledger=IDLE).stdout, run("status", ledger=IDLE).stdout)
subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", "dev work"], cwd=repo, check=True, capture_output=True)
state = status(IDLE)
check("a claim with no worktree whose branch head moved is flagged: the dev's work may already be committed",
      state["claims"][0]["committed"] is True, state["claims"])
check("status then tells the manager to add it and go on, instead of leaving the claim open",
      "add it and go on" in run("status", ledger=IDLE).stdout, run("status", ledger=IDLE).stdout)
r = run("claim", "--task", "I2", "--worktree", repo, "--origin", "HEAD", ledger=IDLE)
state = status(IDLE)
by_task = {claim["task"]: claim for claim in state["claims"]}
check("a claim in a worktree is never flagged as committed: the delivery head moves with every integration",
      r.returncode == 0 and by_task["I2"]["committed"] is False, state["claims"])

UNMEASURED = ".superpowers/unmeasured.jsonl"
at = ["2026-10-01T10:00:00+00:00", "2026-10-01T10:05:00+00:00", "2026-10-01T11:05:00+00:00"]
with open(os.path.join(repo, UNMEASURED), "w", encoding="utf-8", newline="\n") as handle:
    handle.write(json.dumps({"type": "start", "slug": "unmeasured", "base": "abc", "at": at[0]}) + "\n")
    for task, when in (("T1", at[1]), ("T2", at[2])):
        handle.write(json.dumps({"type": "run", "agent": "dev", "task": task, "verdict": "DONE", "open": 0,
                                 "head": "", "at": when}) + "\n")
cycle = status(UNMEASURED)["metrics"]["cycles"][0]
check("a cycle whose runs carry no --seconds still reports its wall-clock elapsed, from the run timestamps",
      cycle["seconds"] == 0 and cycle["elapsed"] == 3600, cycle)

check("an old ledger counts its needs-context runs",
      status(LINES)["metrics"].get("verdicts") == {"needs_context": 1, "blocked": 0},
      status(LINES)["metrics"].get("verdicts"))

MEASURE = ".superpowers/measure.jsonl"
run("start", "--slug", "measure", ledger=MEASURE)
add("dev", "DONE", "M1", ledger=MEASURE)
add("reviewer", "PASS", ledger=MEASURE)
check("a run added before its completion notification arrived counts as unmeasured",
      status(MEASURE)["metrics"]["time"]["unmeasured"] == 2, status(MEASURE)["metrics"]["time"])
r = run("measure", "--agent", "dev", "--task", "M1", "--seconds", "2m", "--tokens", "50000", ledger=MEASURE)
clocked, tokens = status(MEASURE)["metrics"]["time"], status(MEASURE)["metrics"]["tokens"]
check("measure fills the numbers of a run already added, so a late notification is never waited for",
      r.returncode == 0 and clocked["agents"] == {"dev": 120} and clocked["tasks"] == {"M1": 120}
      and tokens["agents"] == {"dev": 50000} and clocked["unmeasured"] == 1, (r.stderr, clocked, tokens))
check("the measure is a line of its own: the ledger stays append-only",
      [entry["type"] for entry in ledger_entries(MEASURE)] == ["start", "run", "run", "measure"],
      [entry["type"] for entry in ledger_entries(MEASURE)])
r = run("measure", "--agent", "dev", "--task", "M1", "--seconds", "3m", ledger=MEASURE)
check("measuring the same number twice is refused: it comes from the notification, never an estimate",
      r.returncode != 0 and "already measured" in r.stderr, r.stderr)
r = run("measure", "--agent", "reviewer", "--tokens", "9000", ledger=MEASURE)
check("measure takes one number alone, for a notification that gives only that one",
      r.returncode == 0 and status(MEASURE)["metrics"]["tokens"]["agents"] == {"dev": 50000, "reviewer": 9000},
      (r.stderr, status(MEASURE)["metrics"]["tokens"]))
r = run("measure", "--agent", "qa", "--seconds", "60", ledger=MEASURE)
check("measure is refused when that agent has no run to complete", r.returncode != 0 and "no qa run" in r.stderr,
      r.stderr)
r = run("measure", "--agent", "dev", "--task", "M1", ledger=MEASURE)
check("measure with neither number is refused", r.returncode != 0, r.stderr)
r = run("measure", "--agent", "dev", "--task", "M1", "--seconds", "0", ledger=MEASURE)
check("measure keeps the rule that 0 is no measurement", r.returncode != 0, r.stderr)

SPAN = ".superpowers/span.jsonl"
run("start", "--slug", "span", ledger=SPAN)
add("dev", "DONE", "S1", ledger=SPAN)
check("a cycle of one unmeasured run has no elapsed: a zero span is not a measurement",
      status(SPAN)["metrics"]["cycles"][0]["elapsed"] is None, status(SPAN)["metrics"]["cycles"][0])

BATCH = ".superpowers/batch.jsonl"
run("start", "--slug", "batch", ledger=BATCH)
add("reviewer", "FAIL", open_count=2, ledger=BATCH)
add("dev", "DONE", "fix-1", ledger=BATCH)
time.sleep(1)  # at is stamped to the second, and these two reviewer runs have to be told apart
add("reviewer", "PASS", ledger=BATCH)
rounds = [entry for entry in ledger_entries(BATCH) if entry["type"] == "run" and entry["agent"] == "reviewer"]
r = run("measure", "--agent", "reviewer", "--seconds", "300", ledger=BATCH)
check("with two runs of that agent unmeasured, measure refuses to guess which one the notification completes",
      r.returncode != 0 and "--at" in r.stderr and all(entry["at"] in r.stderr for entry in rounds), r.stderr)
r = run("measure", "--agent", "reviewer", "--at", rounds[1]["at"], "--seconds", "300", "--tokens", "9000", ledger=BATCH)
check("--at names the run the notification completes, and nothing else is touched",
      r.returncode == 0 and status(BATCH)["metrics"]["time"]["agents"]["reviewer"] == 300
      and status(BATCH)["metrics"]["time"]["unmeasured"] == 2, (r.stderr, status(BATCH)["metrics"]["time"]))
r = run("measure", "--agent", "reviewer", "--at", rounds[0]["at"], "--seconds", "60", "--tokens", "1000", ledger=BATCH)
check("the notification of the earlier run fills that run: a batch of them lands one per run",
      r.returncode == 0 and status(BATCH)["metrics"]["time"]["agents"]["reviewer"] == 360,
      (r.stderr, status(BATCH)["metrics"]["time"]))
r = run("measure", "--agent", "reviewer", "--at", "2020-01-01T00:00:00+00:00", "--seconds", "60", ledger=BATCH)
check("--at that names no run of that agent is refused instead of landing somewhere",
      r.returncode != 0 and "no reviewer run at" in r.stderr, r.stderr)
r = run("measure", "--agent", "reviewer", "--at", rounds[1]["at"], "--seconds", "90", ledger=BATCH)
check("a run already measured is refused even when --at names it",
      r.returncode != 0 and "already measured" in r.stderr, r.stderr)

LOST = ".superpowers/lost.jsonl"
run("start", "--slug", "lost", ledger=LOST)
add("dev", "DONE", "L1", ledger=LOST)
add("qa", "FAIL", open_count=1, ledger=LOST)
add("dev", "DONE", "fix-1", ledger=LOST)
time.sleep(1)
add("qa", "PASS", ledger=LOST)
lost = [entry for entry in ledger_entries(LOST) if entry["type"] == "run" and entry["agent"] == "qa"]
r = run("measure", "--agent", "qa", "--at", lost[1]["at"], "--seconds", "120", ledger=LOST)
qa_runs = [entry for entry in status(LOST)["runs"] if entry["agent"] == "qa"]
check("a notification that never arrived for an earlier run does not shift the later ones",
      r.returncode == 0 and qa_runs[1].get("seconds") == 120 and qa_runs[0].get("seconds") is None,
      [(entry["verdict"], entry.get("seconds")) for entry in qa_runs])

OLD = ".superpowers/old.jsonl"
run("start", "--slug", "old", ledger=OLD)
add("reviewer", "FAIL", open_count=1, ledger=OLD)
add("dev", "DONE", "fix-1", ledger=OLD)
add("reviewer", "PASS", ledger=OLD)
with open(os.path.join(repo, OLD), "a", encoding="utf-8", newline="\n") as handle:
    handle.write(json.dumps({"type": "measure", "agent": "reviewer", "task": "", "seconds": 240,
                             "at": "2026-10-18T12:00:00+00:00"}) + "\n")
old_rounds = [entry for entry in status(OLD)["runs"] if entry["agent"] == "reviewer"]
check("an older measure line, which names no run, still fills the latest one, so those ledgers read the same",
      old_rounds[-1].get("seconds") == 240 and old_rounds[0].get("seconds") is None,
      [(entry["verdict"], entry.get("seconds")) for entry in old_rounds])

TIE = ".superpowers/tie.jsonl"
run("start", "--slug", "tie", ledger=TIE)
SAME = "2026-10-18T12:00:00+00:00"
with open(os.path.join(repo, TIE), "a", encoding="utf-8", newline="\n") as handle:
    for _ in range(2):
        handle.write(json.dumps({"type": "run", "agent": "reviewer", "task": "", "verdict": "PASS", "open": 0,
                                 "critical": 0, "important": 0, "minor": 0, "origin": {}, "head": "",
                                 "at": SAME}) + "\n")
r = run("measure", "--agent", "reviewer", "--at", SAME, "--seconds", "60", ledger=TIE)
check("two runs stamped in the same second are left unmeasured, not measured on a guess",
      r.returncode != 0 and "tells them apart" in r.stderr, r.stderr)

SPLIT = ".superpowers/split.jsonl"
run("start", "--slug", "split", ledger=SPLIT)
add("reviewer", "FAIL", open_count=1, seconds=60, ledger=SPLIT)
add("dev", "DONE", "fix-1", ledger=SPLIT)
time.sleep(1)
add("reviewer", "PASS", ledger=SPLIT)
split = [entry for entry in ledger_entries(SPLIT) if entry["type"] == "run" and entry["agent"] == "reviewer"]
run("measure", "--agent", "reviewer", "--at", split[1]["at"], "--seconds", "100", "--tokens", "5000", ledger=SPLIT)
rounds = [entry for entry in status(SPLIT)["runs"] if entry["agent"] == "reviewer"]
check("one notification fills one run: its two numbers never split between two runs",
      rounds[0].get("tokens") is None and rounds[1].get("seconds") == 100 and rounds[1].get("tokens") == 5000,
      [(entry.get("seconds"), entry.get("tokens")) for entry in rounds])

WAIVED = ".superpowers/waived.jsonl"
run("start", "--slug", "waived", ledger=WAIVED)
add("dev", "DONE", "W1", ledger=WAIVED)
add("qa", "FAIL", open_count=1, ledger=WAIVED)
run("waive", "--agent", "qa", "--reason", "the user accepted it", ledger=WAIVED)
r = run("measure", "--agent", "qa", "--seconds", "120", ledger=WAIVED)
check("the number lands on the run that really ran, never on the waiver the metrics leave out",
      r.returncode == 0 and status(WAIVED)["metrics"]["time"]["agents"].get("qa") == 120,
      (r.stderr, status(WAIVED)["metrics"]["time"]))
r = run("measure", "--agent", "qa", "--seconds", "90", ledger=WAIVED)
check("with the real run measured and only the waiver left, another measure is refused",
      r.returncode != 0 and "already measured" in r.stderr, r.stderr)

CARRY = ".superpowers/carry.jsonl"
QUALITY = os.path.join(repo, "docs", "quality-reports")
os.makedirs(QUALITY, exist_ok=True)
with open(os.path.join(QUALITY, "2026-09-01-a.md"), "w", encoding="utf-8", newline="\n") as handle:
    handle.write("# a\n\n## Deferred\n\n- D1 old thing -> moved to b: later\n")
with open(os.path.join(QUALITY, "2026-10-01-b.md"), "w", encoding="utf-8", newline="\n") as handle:
    handle.write("# b\n\n## Deferred\n\n- D1 export csv -> moved to c: needs the API\n- D2 typo -> fixed in fix-1\n"
                 "- D3 a -> b mapping -> moved to the car test: needs the car\n"
                 "- D4 old csv (moved here by docs/quality-reports/2026-09-01-a.md) -> moved to z-later: not yet\n"
                 "- D5 vague -> moved to backlog\n"
                 "\n## Metrics\n\n- D9 not deferred -> moved to x\n")
r = run("start", "--slug", "c", ledger=CARRY)
state = status(CARRY)
LATEST = "docs/quality-reports/2026-10-01-b.md"
check("start carries the items the latest quality report moved to this delivery or to no named one, each needing "
      "a decision, and passes on, resolved, one moved to another delivery, its chain of reports cut to the last",
      r.returncode == 0 and "carried 3 items moved to a later delivery from " + LATEST in r.stdout
      and "passed on 1 item moved to another delivery" in r.stdout and "- D3 -> z-later: old csv" in r.stdout
      and state["deferred"] == [{"id": "D1", "text": f"export csv (moved here by {LATEST})", "decision": None,
                                 "recommend": "decide whether this delivery takes it: moved to c: needs the API"},
                                {"id": "D2", "text": f"a -> b mapping (moved here by {LATEST})", "decision": None,
                                 "recommend": "decide whether this delivery takes it: moved to the car test: needs the car"},
                                {"id": "D3", "text": f"old csv (moved here by {LATEST})",
                                 "decision": "moved to z-later: not yet", "recommend": "moved to z-later: not yet"},
                                {"id": "D4", "text": f"vague (moved here by {LATEST})", "decision": None,
                                 "recommend": "decide whether this delivery takes it: moved to backlog"}]
      and {"step": "decide", "id": "D1", "text": f"export csv (moved here by {LATEST})",
           "recommend": "decide whether this delivery takes it: moved to c: needs the API"} in state["steps"],
      (r.stdout, state["deferred"], state["steps"]))
check("a carried item numbers the next deferred item after it",
      "deferred D5" in run("defer", "--text", "x", "--recommend", "y", ledger=CARRY).stdout)
with open(os.path.join(QUALITY, "2026-10-01-zeta.md"), "w", encoding="utf-8", newline="\n") as handle:
    handle.write("# zeta\n\n## Deferred\n\n- D1 stale -> moved to alpha: older\n")
with open(os.path.join(QUALITY, "2026-10-01-alpha.md"), "w", encoding="utf-8", newline="\n") as handle:
    handle.write("# alpha\n\n## Deferred\n\n- D1 thing -> moved to d: map a -> b\n- D2 other -> Moved to d: later\n")
for name in ("2026-10-01-zeta.md", "2026-10-01-alpha.md"):
    subprocess.run(["git", "add", "-f", os.path.join("docs", "quality-reports", name)], cwd=repo, check=True,
                   capture_output=True)
    subprocess.run(["git", "commit", "-q", "-m", f"docs: quality report {name}"], cwd=repo, check=True,
                   capture_output=True)
r = run("start", "--slug", "e", "--archive", ledger=CARRY)
texts = [item["text"] for item in status(CARRY)["deferred"]]
check("the latest report is the one committed last, not the last by name, and an arrow in a reason or a capital "
      "Moved keeps the item", r.returncode == 0
      and texts == ["thing (moved here by docs/quality-reports/2026-10-01-alpha.md)",
                    "other (moved here by docs/quality-reports/2026-10-01-alpha.md)"], (r.stdout, texts))
with open(os.path.join(QUALITY, "2026-10-02-copies.md"), "w", encoding="utf-8", newline="\n") as handle:
    handle.write("# copies\n\n## Deferred\n\n- D1 thing (moved here by docs/quality-reports/x.md) -> moved to f: later\n"
                 "- D2 far (moved here by docs/quality-reports/x.md) -> moved to z: not yet\n"
                 "- D3 thing (moved here by docs/quality-reports/y.md) -> moved to f: later\n"
                 "- D4 thing -> moved to f: later\n- D5 far -> moved to z: not yet\n")
subprocess.run(["git", "add", "-f", os.path.join("docs", "quality-reports", "2026-10-02-copies.md")], cwd=repo,
               check=True, capture_output=True)
subprocess.run(["git", "commit", "-q", "-m", "docs: quality report copies"], cwd=repo, check=True, capture_output=True)
r = run("start", "--slug", "f", "--archive", ledger=CARRY)
COPIES = "docs/quality-reports/2026-10-02-copies.md"
check("copies of one item, the same text but for the (moved here by ...), carry and pass on once",
      r.returncode == 0 and "carried 1 items" in r.stdout and "passed on 1 item " in r.stdout
      and [(item["id"], item["text"]) for item in status(CARRY)["deferred"]]
      == [("D1", f"thing (moved here by {COPIES})"), ("D2", f"far (moved here by {COPIES})")],
      (r.stdout, status(CARRY)["deferred"]))
subprocess.run(["git", "rm", "-q", "-r", os.path.join("docs", "quality-reports")], cwd=repo, check=True,
               capture_output=True)
subprocess.run(["git", "commit", "-q", "-m", "docs: drop reports"], cwd=repo, check=True, capture_output=True)
for name in os.listdir(QUALITY) if os.path.isdir(QUALITY) else []:
    os.remove(os.path.join(QUALITY, name))
r = run("start", "--slug", "d", "--archive", ledger=CARRY)
check("with no quality report, start carries nothing", r.returncode == 0 and "carried" not in r.stdout
      and status(CARRY)["deferred"] == [], (r.stdout, status(CARRY)["deferred"]))

# reports of deliveries that ran in parallel, and the plan of a published delivery
def git_in(*args):
    return subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True, encoding="utf-8").stdout


def quality_report(name, base, *deferred):
    os.makedirs(QUALITY, exist_ok=True)
    with open(os.path.join(QUALITY, name), "w", encoding="utf-8", newline="\n") as handle:
        handle.write(f"# x\n\n2026-11-01 · {base[:7]}..{base[:7]} · v1.0.0\n\n## Deferred\n\n" + "\n".join(deferred) + "\n")
    git_in("add", "-f", "docs/quality-reports/" + name)
    git_in("commit", "-q", "-m", "docs: " + name)


quality_report("2026-11-01-antiga.md", git_in("rev-parse", "HEAD").strip(), "- D1 long decided -> moved to x: later")
FORK = git_in("rev-parse", "HEAD").strip()
quality_report("2026-11-02-irma.md", FORK, "- D1 from the sister -> moved to g: later", "- D2 both -> moved to g: later")
quality_report("2026-11-03-ultima.md", FORK, "- D1 from the last -> moved to g: later", "- D2 both -> moved to g: later")
os.makedirs(os.path.join(repo, "docs", "plans"), exist_ok=True)
for name, text in (("docs/plans/ultima.md", "# p\n"), ("docs/plans/futura.md", "# p\n"), ("docs/plans/g.md", "# p\n"),
                   ("docs/plans/irma.md", "# p\n"), ("docs/leitor.md", "[p](plans/ultima.md)\n")):
    with open(os.path.join(repo, name), "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    git_in("add", "-f", name)
git_in("commit", "-q", "-m", "docs: plans")
run("start", "--slug", "h", "--next", "--plan", "docs/plans/irma.md", ledger=CARRY)
r = run("start", "--slug", "g", "--archive", ledger=CARRY)
check("start also carries what a report the latest one never saw (a parallel delivery) moved on, each item once and "
      "naming its report, and nothing from a report the latest one's base already had",
      r.returncode == 0 and [item["text"] for item in status(CARRY)["deferred"]] == [
          "from the last (moved here by docs/quality-reports/2026-11-03-ultima.md)",
          "both (moved here by docs/quality-reports/2026-11-03-ultima.md)",
          "from the sister (moved here by docs/quality-reports/2026-11-02-irma.md)"], (r.stdout, r.stderr, status(CARRY)["deferred"]))
check("start records the reports read, the ones the gate may remove", status(CARRY)["reports"] == [
    "docs/quality-reports/2026-11-01-antiga.md", "docs/quality-reports/2026-11-02-irma.md",
    "docs/quality-reports/2026-11-03-ultima.md"], status(CARRY)["reports"])
published = [line for line in r.stdout.splitlines() if "git rm" in line]
check("start names the plan of a published delivery, to remove, with the file that cites it, and neither a future plan "
      "nor one a delivery in preparation uses",
      len(published) == 1 and "docs/plans/ultima.md" in published[0] and "futura.md" not in r.stdout
      and "plans/irma.md" not in r.stdout and "docs/leitor.md" in r.stdout, r.stdout)
r = run("start", "--slug", "ultima", "--archive", ledger=CARRY)
check("a delivery restarted under the slug of its own report keeps its plan", r.returncode == 0
      and "docs/plans/ultima.md" not in r.stdout, r.stdout)
quality_report("2026-11-04-solta.md", "0" * 40, "- D1 from the loose one -> moved to g: later")
run("start", "--slug", "j", "--archive", ledger=CARRY)
check("when the latest report's base is not in this clone, only that report counts as read",
      status(CARRY)["reports"] == ["docs/quality-reports/2026-11-04-solta.md"], status(CARRY)["reports"])
git_in("rm", "-q", "-r", "docs/quality-reports", "docs/plans", "docs/leitor.md")
git_in("commit", "-q", "-m", "docs: drop the parallel reports")
r = run("start", "--slug", "i", "--archive", ledger=CARRY)
check("with no published plan left, start names none", r.returncode == 0 and "git rm" not in r.stdout, r.stdout)

# runs with no seconds, listed for measure --at
UNM = ".superpowers/unmeasured-list.jsonl"
run("start", "--slug", "unmeasured", ledger=UNM)
add("dev", "DONE", "T1", ledger=UNM)
add("dev", "DONE", "T2", ledger=UNM, seconds=60)
add("reviewer", "PASS", ledger=UNM)
r = run("status", ledger=UNM)
listed = [line for line in r.stdout.splitlines() if line.startswith("unmeasured:")]
first = status(UNM)["unmeasured"]
check("status lists each run with no seconds, with the measure --at that fills it",
      len(listed) == 2 and listed[0].startswith("unmeasured: dev T1 at ")
      and f"measure --agent dev --task T1 --at {first[0]['at']}" in listed[0]
      and listed[1].startswith("unmeasured: reviewer at ") and "--task" not in listed[1], r.stdout)
check("status --json lists them too, oldest first, and a measured run is not there",
      [(item["agent"], item["task"]) for item in first] == [("dev", "T1"), ("reviewer", "")], first)
run("measure", "--agent", "dev", "--task", "T1", "--seconds", "5m", ledger=UNM)
check("a run measured after its add leaves the list",
      [item["agent"] for item in status(UNM)["unmeasured"]] == ["reviewer"], status(UNM)["unmeasured"])

# a dev running past the limit is asked for a partial report
LONG = ".superpowers/long.jsonl"
run("start", "--slug", "long", ledger=LONG)
old = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=95)).isoformat(timespec="seconds")
with open(os.path.join(repo, LONG), "a", encoding="utf-8", newline="\n") as handle:
    handle.write(json.dumps({"type": "claim", "task": "L1", "at": old}) + "\n")
run("claim", "--task", "L2", ledger=LONG)
r = run("status", ledger=LONG)
state = status(LONG)
check("a dev claim waiting 90 minutes or more asks for a partial report; a recent one does not",
      "dev L1 dispatched" in r.stdout and "partial report" in r.stdout.split("dev L1 dispatched")[1].split("\n")[0]
      and "partial report" not in r.stdout.split("dev L2 dispatched")[1].split("\n")[0]
      and [claim["partial_report"] for claim in state["claims"]] == [True, False], (r.stdout, state["claims"]))
check("the partial-report line says what to do when ListAgents no longer lists the agent (its session fell)",
      "ListAgents" in r.stdout.split("dev L1 dispatched")[1].split("\n")[0], r.stdout)

# the first cycle closes only once qa ran the interface, when the project has a Verificação de interface line
iface = tempfile.mkdtemp(prefix="ledger_iface_", dir=repo)
for args in (("init", "-q", "-b", "main"), ("config", "user.email", "t@t.com"), ("config", "user.name", "t"),
             ("commit", "-q", "--allow-empty", "-m", "base")):
    subprocess.run(["git", *args], cwd=iface, check=True, capture_output=True)
IFACE = os.path.join(iface, ".superpowers", "ledger.jsonl")


def iface_line(value):
    with open(os.path.join(iface, "CLAUDE.md"), "w", encoding="utf-8", newline="\n") as handle:
        handle.write("# p\n\n## Comandos\n\n- Testes: `npm test`\n"
                     f"- Verificação de interface (se houver tela: web): {value}\n\n## Outra\n")


iface_line("_(comando)_")
run("start", "--slug", "iface", ledger=IFACE, cwd=iface)
add("dev", "DONE", "T1", ledger=IFACE)
add("reviewer", "PASS", ledger=IFACE)
add("qa", "PASS", ledger=IFACE)
check("with the interface line still a placeholder, cycle 1 closes on a qa PASS",
      status(IFACE)["ready_for_gate"] is True, status(IFACE)["pending"])
for text in ("não se aplica: sem tela", "nenhuma", "não há; o `npm test` cobre tudo", "` `"):
    iface_line(text)
    add("dev", "DONE", "T1", ledger=IFACE)
    add("reviewer", "PASS", ledger=IFACE)
    add("qa", "PASS", ledger=IFACE)
    check(f"an interface line with no command asks for no interface qa, as in the gate ({text})",
          status(IFACE)["ready_for_gate"] is True, status(IFACE)["pending"])
    os.remove(IFACE)
    iface_line("_(comando)_")
    run("start", "--slug", "iface", ledger=IFACE, cwd=iface)
    add("dev", "DONE", "T1", ledger=IFACE)
    add("reviewer", "PASS", ledger=IFACE)
    add("qa", "PASS", ledger=IFACE)
iface_line("`npx maestro test e2e/`")
state = status(IFACE)
check("a line that appears once cycle 1 closed does not reopen it", state["cycle"] == 1
      and state["ready_for_gate"] is True, state["pending"])
add("dev", "DONE", "T2", ledger=IFACE)
add("reviewer", "PASS", ledger=IFACE)
add("qa", "PASS", ledger=IFACE)
state = status(IFACE)
check("the cycle open when the line appears does not close until a qa ran it, and says the machine is a block",
      state["cycle"] == 2 and state["ready_for_gate"] is False
      and any("interface" in item and "Preparar uma máquina" in item for item in state["pending"])
      and {"step": "qa", "interface": True} in state["steps"], state["pending"])
add("dev", "DONE", "T2b", ledger=IFACE)
check("a dev task added before the interface ran stays in that cycle", status(IFACE)["cycle"] == 2,
      status(IFACE)["cycle"])
r = run("add", "--agent", "reviewer", "--verdict", "PASS", "--interface", ledger=IFACE)
check("--interface is refused on the reviewer", r.returncode != 0 and "--interface" in r.stderr, r.stderr)
add("reviewer", "PASS", ledger=IFACE)
r = run("add", "--agent", "qa", "--verdict", "PASS", "--interface", ledger=IFACE)
state = status(IFACE)
check("a qa added with --interface closes that cycle and is stored on the run",
      r.returncode == 0 and state["ready_for_gate"] is True and state["qa"][0].get("interface") is True,
      (r.stderr, state["pending"]))
add("dev", "DONE", "T3", ledger=IFACE)
add("reviewer", "PASS", ledger=IFACE)
add("qa", "PASS", ledger=IFACE)
state = status(IFACE)
check("a later cycle closes on a qa PASS with no interface run", state["cycle"] == 3 and state["ready_for_gate"] is True,
      state["pending"])
# With the line there from the start, cycle 1 needs it; a run of the next plan cycle held meanwhile is no empty cycle
iface_line("`npx maestro test e2e/`")
IFACE_START = os.path.join(iface, ".superpowers", "start.jsonl")
run("start", "--slug", "iface-start", ledger=IFACE_START, cwd=iface)
add("dev", "DONE", "T1", ledger=IFACE_START)
add("reviewer", "PASS", ledger=IFACE_START)
add("qa", "PASS", ledger=IFACE_START)
check("with the line from the start, cycle 1 does not close until a qa ran the interface",
      status(IFACE_START)["ready_for_gate"] is False, status(IFACE_START)["pending"])
IFACE_HELD = os.path.join(iface, ".superpowers", "held.jsonl")
iface_line("_(comando)_")
run("start", "--slug", "iface-held", ledger=IFACE_HELD, cwd=iface)
run("scope", "--cycle", "1", "--tasks", "T1", ledger=IFACE_HELD)
run("scope", "--cycle", "2", "--tasks", "T11,T12", ledger=IFACE_HELD)
add("dev", "DONE", "T1", ledger=IFACE_HELD)
add("dev", "DONE", "T11", ledger=IFACE_HELD)
add("reviewer", "PASS", ledger=IFACE_HELD)
add("qa", "PASS", ledger=IFACE_HELD)
add("dev", "DONE", "T12", ledger=IFACE_HELD)
add("reviewer", "PASS", ledger=IFACE_HELD)
add("qa", "PASS", ledger=IFACE_HELD)
iface_line("`npx maestro test e2e/`")
state = status(IFACE_HELD)
check("a line created in cycle 2, once closed, reopens no cycle and holds no run",
      state["cycle"] == 2 and state["ready_for_gate"] is True and not any("held" in item for item in state["pending"]),
      (state["cycle"], state["pending"]))
run("add", "--agent", "qa", "--verdict", "PASS", "--interface", ledger=IFACE_HELD)
state = status(IFACE_HELD)
check("a qa of the interface added then opens no cycle with no diff", state["cycle"] == 2
      and state["ready_for_gate"] is True, (state["cycle"], state["pending"]))
# a ledger from before the interface mark (its start entry has no interface key) counts the line from the start
IFACE_OLD = os.path.join(iface, ".superpowers", "old.jsonl")
run("start", "--slug", "iface-old", ledger=IFACE_OLD, cwd=iface)
with open(IFACE_OLD, encoding="utf-8") as handle:
    opening = json.loads(handle.readline())
check("start records whether the interface line was there", opening.get("interface") is True, opening)
opening.pop("interface", None)
with open(IFACE_OLD, "w", encoding="utf-8", newline=chr(10)) as handle:
    handle.write(json.dumps(opening, ensure_ascii=False) + chr(10))
add("dev", "DONE", "T1", ledger=IFACE_OLD)
add("reviewer", "PASS", ledger=IFACE_OLD)
add("qa", "PASS", ledger=IFACE_OLD)
check("an older ledger with the line keeps asking cycle 1 for the interface after the update",
      status(IFACE_OLD)["ready_for_gate"] is False, status(IFACE_OLD)["pending"])
check("an older ledger gets no interface mark",
      not any(json.loads(line).get("type") == "interface" for line in open(IFACE_OLD, encoding="utf-8")))
r = run("add", "--agent", "qa", "--verdict", "MAYBE", ledger=IFACE)
check("a refused add writes no interface mark",
      r.returncode != 0 and sum(json.loads(line).get("type") == "interface" for line in open(IFACE, encoding="utf-8"))
      == 1)
IFACE_FULL = os.path.join(iface, ".superpowers", "full.jsonl")
run("start", "--slug", "iface-full", ledger=IFACE_FULL, cwd=iface)
add("dev", "DONE", "T1", ledger=IFACE_FULL)
add("reviewer", "PASS", ledger=IFACE_FULL)
run("add", "--agent", "qa", "--verdict", "PASS", "--full", ledger=IFACE_FULL)
check("a qa of the full suite counts as the interface run", status(IFACE_FULL)["ready_for_gate"] is True,
      status(IFACE_FULL)["pending"])

# each task of the plan with its Goal, Depends on and state, for the progress table
PLANNED = ".superpowers/planned.jsonl"
os.makedirs(os.path.join(repo, "docs", "plans"), exist_ok=True)
with open(os.path.join(repo, "docs", "plans", "planned.md"), "w", encoding="utf-8", newline="\n") as handle:
    handle.write("# Plano\n\n## Ciclo 1\n\n### T1 — Primeira\n- **Goal:** spec §1: a pessoa entra.\n"
                 "- **Depends on:** none.\n- **AC-T1-1** given a.\n\n## T2: Segunda\n\n**Goal:** spec §2: vê o painel.\n\n"
                 "**Depends on:** T1.\n\n### T3 — Terceira\nGoal: a terceira.\nDepends on: T1, T2 (a tela).\n\n"
                 "## Errata\n")
run("start", "--slug", "planned", ledger=PLANNED)
run("plan", "--path", "docs/plans/planned.md", ledger=PLANNED)
run("scope", "--cycle", "1", "--tasks", "T1,T2", ledger=PLANNED)
run("scope", "--cycle", "2", "--tasks", "T3,T4", ledger=PLANNED)
scope = status(PLANNED)["scope"]
check("scope gives each task with the Goal and Depends on read from the plan, and its state",
      scope["tasks"] == [
          {"task": "T1", "cycle": "1", "goal": "spec §1: a pessoa entra.", "depends": "none.", "state": "todo"},
          {"task": "T2", "cycle": "1", "goal": "spec §2: vê o painel.", "depends": "T1.", "state": "blocked"},
          {"task": "T3", "cycle": "2", "goal": "a terceira.", "depends": "T1, T2 (a tela).", "state": "blocked"},
          {"task": "T4", "cycle": "2", "goal": None, "depends": None, "state": "todo"}]
      and scope["median_task_seconds"] is None, scope)
add("dev", "DONE", "T1", ledger=PLANNED, seconds=600)
run("claim", "--task", "T2", ledger=PLANNED)
scope = status(PLANNED)["scope"]
check("a done task, a running one with its minutes, and the median of the measured tasks",
      [(item["task"], item["state"]) for item in scope["tasks"]]
      == [("T1", "done"), ("T2", "running"), ("T3", "blocked"), ("T4", "todo")]
      and scope["tasks"][1]["minutes"] == 0 and scope["median_task_seconds"] == 600, scope)
# reviewer and qa run once on the cycle's tasks: none is due while a task of the cycle's scope is in flight or not begun
state = status(PLANNED)
check("a task of the cycle in flight holds reviewer and qa back, and the next step waits on its dev",
      not any(step["step"] in ("reviewer", "qa") for step in state["steps"])
      and state["pending"][0].startswith("dev T2 dispatched"), (state["steps"], state["pending"]))
run("release", "--task", "T2", ledger=PLANNED)
state = status(PLANNED)
check("a task of the cycle not begun is the next step, before reviewer and qa",
      [step for step in state["steps"] if step["step"] in ("dev", "reviewer", "qa")] == [{"step": "dev", "tasks": ["T2"]}]
      and "T2" in state["pending"][0], (state["steps"], state["pending"]))
add("dev", "DONE", "T2", ledger=PLANNED)
check("with every task of the cycle in, reviewer and qa are due",
      {"reviewer", "qa"} <= {step["step"] for step in status(PLANNED)["steps"]}, status(PLANNED)["steps"])

# the security scan, one review loop counted apart
SEC = ".superpowers/security.jsonl"
run("start", "--slug", "security", ledger=SEC)
add("dev", "DONE", "T1", ledger=SEC)
add("reviewer", "PASS", ledger=SEC)
add("qa", "PASS", ledger=SEC)
SCAN = report_file("security-1.md")
r = run("add", "--agent", "reviewer", "--task", "security", "--verdict", "FAIL", "--important", "1", "--origin",
        "execution=1", "--report", SCAN, ledger=SEC)
state = status(SEC)
check("a security scan is a review loop: its FAIL asks for the next round on the corrections only",
      r.returncode == 0 and state["ready_for_gate"] is False
      and any(step.get("step") == "review" and step.get("task") == "security" for step in state["steps"])
      and state["cycle"] == 1 and state["metrics"]["reviews"]["security"]["important"] == 1, (r.stderr, state["steps"]))
r = run("waive", "--agent", "reviewer", "--task", "security", "--reason", "fixed in fix-1, reviewed", ledger=SEC)
check("waive --task security closes the loop", r.returncode == 0 and status(SEC)["ready_for_gate"] is True,
      (r.stderr, status(SEC)["pending"]))

SENS = ".superpowers/sensitive.jsonl"
run("start", "--slug", "sensitive", ledger=SENS)
check("sensitive needs a reason", run("sensitive", ledger=SENS).returncode != 0)
r = run("sensitive", "--reason", "writes money", ledger=SENS)
add("dev", "DONE", "T1", ledger=SENS)
check("the scan is no step while the cycle is open", not any(step["step"] == "security" for step in status(SENS)["steps"]),
      status(SENS)["steps"])
add("reviewer", "PASS", ledger=SENS)
add("qa", "PASS", ledger=SENS)
state = status(SENS)
check("a delivery marked sensitive is not ready for the gate until its security scan ran",
      r.returncode == 0 and state["ready_for_gate"] is False
      and any("security scan" in item and "writes money" in item for item in state["pending"])
      and {"step": "security", "reason": "writes money"} in state["steps"], (r.stderr, state["pending"], state["steps"]))
run("mode", "autonomous", ledger=SENS)
state = status(SENS)
for until in ("abc", "2", "1.30", "1.2.x", "1.2.3-rc1", "١.٢.٣", "9" * 5000 + ".0.0"):
    r = run("approve", "--until", until, "--conditions", "gate READY", ledger=SENS)
    check(f"approve refuses a version that is not x.y.z ({until[:12]})", r.returncode != 0 and "--until <x.y.z>" in r.stderr
          and status(SENS)["approval"] is None, r.stdout + r.stderr)
with open(os.path.join(repo, os.path.dirname(SENS), "approval.json"), "w", encoding="utf-8") as handle:
    json.dump({"until": "abc", "conditions": "x", "at": "2026-01-01T00:00:00+00:00"}, handle)
check("one recorded with no valid version approves nothing", status(SENS)["approval"] is None, status(SENS)["approval"])
run("approve", "--until", " v9.9.9", "--conditions", "gate READY", ledger=SENS)
check("a valid one is read back as x.y.z", (status(SENS)["approval"] or {}).get("until") == "9.9.9", status(SENS)["approval"])
state = status(SENS)
check("in autonomous mode the scan waits for the user even with a standing approval (its cost question is theirs)",
      {"step": "security", "reason": "writes money"} in state["steps"]
      and any("security scan" in item and "note --validar" in item and "PushNotification" in item
              for item in state["pending"]), (state["pending"], state["steps"]))
aged = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=95)).isoformat(timespec="seconds")
lines = open(os.path.join(repo, SENS), encoding="utf-8").read().splitlines()
open(os.path.join(repo, SENS), "w", encoding="utf-8", newline="\n").write("\n".join(
    json.dumps({**json.loads(line), "at": aged}) if json.loads(line)["type"] == "mode" else line for line in lines) + "\n")
check("autonomous, only the user's security scan left: no heartbeat warning (nothing moves without them)",
      status(SENS)["heartbeat"] is None, status(SENS)["heartbeat"])
run("approve", "--revoke", ledger=SENS)
run("mode", "supervised", ledger=SENS)
run("add", "--agent", "reviewer", "--task", "security", "--verdict", "PASS", "--report", report_file("scan.md"),
    ledger=SENS)
check("its security scan's PASS makes it ready", status(SENS)["ready_for_gate"] is True, status(SENS)["pending"])

# A qa report is checked on add, and a qa that tested a commit before the fix does not count as its re-run
EARLY = ".superpowers/early.jsonl"
run("start", "--slug", "early", ledger=EARLY)
subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", "E1"], cwd=repo, check=True, capture_output=True)
add("dev", "DONE", "E1", ledger=EARLY)
for name, lines, words in (
        ("no-interface.md", ["Verdict: PASS", f"Commit: {head()[:7]}", "Processes: none left running"], "Interface:"),
        ("no-lines.md", ["all good, 12 passed"], "Verdict:"),
        ("other-verdict.md", ["Verdict: FAIL", f"Commit: {head()[:7]}", "Interface: n/a", "Processes: ports: none"],
         "FAIL"),
        ("no-commit.md", ["Verdict: PASS", "Commit: zzzzzzz", "Interface: n/a", "Processes: ports: none"], "zzzzzzz"),
        ("no-ports.md", ["Verdict: PASS", f"Commit: {head()[:7]}", "Interface: n/a", "Processes: none left running"],
         "ports:")):
    r = run("add", "--agent", "qa", "--verdict", "PASS", "--report", report_file(name, lines=lines), ledger=EARLY)
    check(f"add --agent qa --report refuses a report that lacks what qa.md asks ({name})",
          r.returncode != 0 and words in r.stderr and not status(EARLY)["qa"], r.stderr)
# a server the qa started and left up: the port it names still takes connections, so its report is refused
import socket
server = socket.socket()
server.bind(("127.0.0.1", 0))
server.listen()
port = server.getsockname()[1]
up = report_file("port-up.md", lines=["Verdict: PASS.", f"Commit: {head()[:7]}", "Interface: n/a",
                                      f"Processes: none left running; ports: {port}"])
r = run("add", "--agent", "qa", "--verdict", "PASS", "--report", up, ledger=EARLY)
check("add --agent qa refuses a report whose ports: line names a port that still accepts connections",
      r.returncode != 0 and str(port) in r.stderr and "PID" in r.stderr and not status(EARLY)["qa"], r.stderr)
server.close()
r = run("add", "--agent", "qa", "--verdict", "PASS", "--report", up, ledger=EARLY)
check("once that server is stopped, the same report is added (its Verdict: PASS. ends in a period)", r.returncode == 0 and len(status(EARLY)["qa"]) == 1,
      r.stderr)
run("add", "--agent", "reviewer", "--verdict", "FAIL", "--important", "1", "--origin", "execution=1", ledger=EARLY)
before = head()
subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", "fix-1"], cwd=repo, check=True, capture_output=True)
add("dev", "DONE", "fix-1", ledger=EARLY)
r = run("add", "--agent", "qa", "--verdict", "PASS", "--report", report_file("early-qa.md", commit=before),
        ledger=EARLY)
state = status(EARLY)
check("a qa that tested the commit before the fix is stored as such and does not count as the fix's re-run",
      r.returncode == 0 and state["qa"][0].get("tested", "").startswith(before[:7]) and state["qa"][0].get("stale")
      and "qa has not re-run the scenarios the fix touched" in state["pending"], (r.stderr, state["pending"]))
run("add", "--agent", "qa", "--verdict", "PASS", "--report", report_file("early-qa-2.md"), ledger=EARLY)
check("a qa that tested the fix's commit counts as its re-run",
      "qa has not re-run the scenarios the fix touched" not in status(EARLY)["pending"], status(EARLY)["pending"])

# A dev run held for the next plan cycle is out of this cycle: a qa of this cycle's fix is not stale because of it
HELDQA = ".superpowers/held-qa.jsonl"
run("start", "--slug", "held-qa", ledger=HELDQA)
run("scope", "--cycle", "1", "--tasks", "H1", ledger=HELDQA)
run("scope", "--cycle", "2", "--tasks", "H5", ledger=HELDQA)
add("dev", "DONE", "H1", ledger=HELDQA)
run("add", "--agent", "reviewer", "--verdict", "FAIL", "--important", "1", "--origin", "execution=1", ledger=HELDQA)
subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", "held-qa fix-1"], cwd=repo, check=True,
               capture_output=True)
add("dev", "DONE", "fix-1", ledger=HELDQA)
fixed = head()
add("reviewer", "PASS", ledger=HELDQA)
subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", "H5 of the next cycle"], cwd=repo, check=True,
               capture_output=True)
add("dev", "DONE", "H5", ledger=HELDQA)
r = run("add", "--agent", "qa", "--verdict", "PASS", "--report", report_file("held-qa.md", commit=fixed),
        ledger=HELDQA)
state = status(HELDQA)
with open(os.path.join(repo, HELDQA), encoding="utf-8") as handle:
    qa_runs = [entry for entry in map(json.loads, handle) if entry.get("agent") == "qa"]
check("a qa of the fix added after a held dev run of the next cycle is not stale: it closes the cycle, and the held "
      "run opens the next", r.returncode == 0 and not qa_runs[-1].get("stale") and state["cycle"] == 2
      and "H5" in state["tasks"], (r.stderr, qa_runs, state["cycle"], state["pending"]))
check("the qa that closes the cycle names its own cycle, not the one the held run opens", "(cycle 1)" in r.stdout,
      r.stdout)

LATE = ".superpowers/late-qa.jsonl"
run("start", "--slug", "late-qa", ledger=LATE)
add("dev", "DONE", "L1", ledger=LATE)
run("add", "--agent", "reviewer", "--verdict", "FAIL", "--important", "1", "--origin", "execution=1", ledger=LATE)
before = head()
subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", "fix-1 of the reviewer's findings"], cwd=repo, check=True,
               capture_output=True)
add("dev", "DONE", "fix-1", ledger=LATE)
run("add", "--agent", "qa", "--verdict", "FAIL", "--important", "2", "--origin", "execution=2", "--report",
    report_file("late-qa.md", "FAIL", commit=before), ledger=LATE)
state = status(LATE)
check("qa's FAIL arriving after the fix began asks for the second part of the same fix round",
      {"step": "fix", "agent": "qa", "open": 2, "report": ".superpowers/reports/late-qa.md"} in state["steps"]
      and not any(item.startswith("qa still fails") for item in state["pending"]), (state["steps"], state["pending"]))

# The delivery's own clock: wall-clock with the pauses left out, against the time some agent was running
CLOCK = ".superpowers/clock.jsonl"
with open(os.path.join(repo, CLOCK), "w", encoding="utf-8", newline="\n") as handle:
    for entry in ({"type": "start", "slug": "clock", "base": "abc", "at": "2026-10-01T10:00:00+00:00"},
                  {"type": "run", "agent": "dev", "task": "T1", "verdict": "DONE", "open": 0, "head": "",
                   "seconds": 1200, "at": "2026-10-01T10:30:00+00:00"},
                  {"type": "pause", "text": "window", "at": "2026-10-01T10:40:00+00:00"},
                  {"type": "resume", "at": "2026-10-01T11:40:00+00:00"},
                  {"type": "run", "agent": "qa", "verdict": "PASS", "open": 0, "head": "", "seconds": 900,
                   "at": "2026-10-01T12:00:00+00:00"},
                  {"type": "run", "agent": "reviewer", "verdict": "PASS", "open": 0, "head": "", "seconds": 600,
                   "at": "2026-10-01T12:00:00+00:00"}):
        handle.write(json.dumps(entry) + "\n")
delivery = status(CLOCK)["metrics"]["time"].get("delivery")
check("metrics.time.delivery gives the elapsed time with the pauses out and the union of the agents' runs",
      delivery == {"elapsed": 3600, "paused": 3600, "queued": 0, "agents": 2100, "share": 0.58}, delivery)

# The time the user is back (mode autonomous --until): what still fits before it, and when the night is over
NIGHT = ".superpowers/night.jsonl"
past = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=3)).isoformat(timespec="seconds")
with open(os.path.join(repo, NIGHT), "w", encoding="utf-8", newline="\n") as handle:
    for entry in ({"type": "start", "slug": "night", "base": "abc", "at": past},
                  {"type": "run", "agent": "dev", "task": "T1", "verdict": "DONE", "open": 0, "head": "",
                   "seconds": 600, "at": past},
                  {"type": "run", "agent": "dev", "task": "T2", "verdict": "DONE", "open": 0, "head": "",
                   "seconds": 1200, "at": past},
                  {"type": "run", "agent": "reviewer", "verdict": "PASS", "open": 0, "head": "", "seconds": 120,
                   "at": past},
                  {"type": "run", "agent": "qa", "verdict": "PASS", "open": 0, "head": "", "seconds": 3000,
                   "at": past},
                  {"type": "run", "agent": "qa", "verdict": "PASS", "open": 0, "head": "", "seconds": 7200,
                   "full": True, "at": past}):
        handle.write(json.dumps(entry) + "\n")
check("without --until, autonomous mode has no night", run("mode", "autonomous", ledger=NIGHT).returncode == 0
      and status(NIGHT)["night"] is None, status(NIGHT).get("night"))
bare = os.path.join(repo, "u", "bare")
os.makedirs(os.path.join(bare, ".superpowers"), exist_ok=True)
BARE = "u/bare/.superpowers/ledger.jsonl"
run("start", "--slug", "bare", ledger=BARE)
r = run("mode", "autonomous", ledger=BARE)
check("with no usage recorded, mode autonomous without --until is refused: nothing would bound the fix rounds",
      r.returncode != 0 and "--until" in r.stderr and status(BARE)["autonomous"] is False, r.stderr)
r = run("mode", "autonomous", "--until", (datetime.datetime.now() + datetime.timedelta(hours=8)).strftime("%H:%M"),
        ledger=BARE)
check("with no usage recorded, mode autonomous with --until is accepted",
      r.returncode == 0 and status(BARE)["autonomous"] is True, r.stderr)
check("mode supervised never needs --until", run("mode", "supervised", ledger=BARE).returncode == 0)
check("--until is refused in supervised mode", run("mode", "supervised", "--until", "08:30", ledger=NIGHT).returncode != 0)
check("an --until that is no time is refused", run("mode", "autonomous", "--until", "soon", ledger=NIGHT).returncode != 0)
check("an --until already past is refused", run("mode", "autonomous", "--until", past, ledger=NIGHT).returncode != 0)
back = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=1)
r = run("mode", "autonomous", "--until", back.isoformat(timespec="seconds"), ledger=NIGHT)
add("dev", "DONE", "T3", ledger=NIGHT, seconds=300)
night, after = status(NIGHT)["night"], status(NIGHT)
check("mode autonomous --until records the time the user is back",
      r.returncode == 0 and night and datetime.datetime.fromisoformat(night["until"]) == back.replace(microsecond=0),
      (r.stdout, r.stderr, night))
check("night gives the seconds left and each agent's expected time, from this delivery's measured runs",
      night and 3400 <= night["seconds_left"] <= 3600
      and night["expected"] == {"dev": 600, "reviewer": 120, "qa": 3000, "qa_full": 7200}, night)
check("night says which runs fit before the user is back",
      night and night["fits"] == {"dev": True, "reviewer": True, "qa": True, "qa_full": False} and not night["over"],
      night)
check("night counts what was done since the time was set, for the morning summary",
      night and night["done_since"] == {"tasks": ["T3"], "runs": 1}, night)
DAY = ".superpowers/day.jsonl"
with open(os.path.join(repo, NIGHT), encoding="utf-8") as source:
    rows = [json.loads(row) for row in source]
with open(os.path.join(repo, DAY), "w", encoding="utf-8", newline="\n") as handle:
    for entry in rows:
        entry.pop("until", None)
        handle.write(json.dumps(entry) + "\n")
day = status(DAY)
check("the night is advice, never pending", after["pending"] == day["pending"] and after["steps"] == day["steps"]
      and after["ready_for_gate"] == day["ready_for_gate"], (day["pending"], after["pending"]))
text = run("status", ledger=NIGHT).stdout
line = next((row for row in text.splitlines() if row.startswith("night:")), "")
check("status names the run that does not fit and says not to dispatch it",
      "does not fit" in line and "qa --full" in line.split("does not fit")[1]
      and "qa --full" not in line.split("does not fit")[0] and "do not dispatch" in line, text)
hhmm = (datetime.datetime.now() - datetime.timedelta(minutes=2)).strftime("%H:%M")
run("mode", "autonomous", "--until", hhmm, ledger=NIGHT)
left = status(NIGHT)["night"]["seconds_left"]
check("an --until of HH:MM already past today is tomorrow at that time", 23 * 3600 < left <= 24 * 3600, left)
with open(os.path.join(repo, NIGHT), "a", encoding="utf-8", newline="\n") as handle:
    soon = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=90)).isoformat(timespec="seconds")
    handle.write(json.dumps({"type": "mode", "mode": "autonomous", "until": soon, "at": past}) + "\n")
night = status(NIGHT)["night"]
check("when no run fits before the user is back, the night is over", night["over"] and not any(night["fits"].values()),
      night)
with open(os.path.join(repo, NIGHT), "a", encoding="utf-8", newline="\n") as handle:
    handle.write(json.dumps({"type": "mode", "mode": "autonomous", "until": past, "at": past}) + "\n")
night, text = status(NIGHT)["night"], run("status", ledger=NIGHT).stdout
check("past the time the user is back, the night is over and status says to pause with the morning summary",
      night["over"] and night["seconds_left"] == 0 and "night over" in text and "pause" in text.split("night over")[1],
      text)
run("mode", "supervised", ledger=NIGHT)
check("mode supervised ends the night", status(NIGHT)["night"] is None)

# The settings that change speed or cost, still a template placeholder, are listed for the user
cfg = tempfile.mkdtemp(prefix="ledger_cfg_", dir=repo)
for args in (("init", "-q", "-b", "main"), ("config", "user.email", "t@t.com"), ("config", "user.name", "t"),
             ("commit", "-q", "--allow-empty", "-m", "base")):
    subprocess.run(["git", *args], cwd=cfg, check=True, capture_output=True)
CFG = os.path.join(cfg, ".superpowers", "ledger.jsonl")


def cfg_files(parallel):
    with open(os.path.join(cfg, "CLAUDE.md"), "w", encoding="utf-8", newline="\n") as handle:
        handle.write("# p\n\n## Execução em paralelo\n\nText.\n\n"
                     + ("- Como rodar N cópias ao mesmo tempo: `PORT`\n- Pasta de saída dos testes: `OUT`\n" if parallel
                        else "- Como rodar N cópias ao mesmo tempo: _(porta)_\n- Pasta de saída dos testes: `OUT`\n")
                     + "\n## Outra\n\n- Algo: _(x)_\n")
    with open(os.path.join(cfg, "CLAUDE.local.md"), "w", encoding="utf-8", newline="\n") as handle:
        handle.write("# p\n\n## Execução em paralelo\n\n- Memória livre mínima para despachar uma cópia ou um `qa`: "
                     "_(GB)_\n\n## Uso da conta\n\n- Economia a partir de quanto uso, em %: `70`\n"
                     "- Sempre econômico: _(padrão não)_\n")


cfg_files(parallel=False)
run("start", "--slug", "cfg", ledger=CFG, cwd=cfg)
run("scope", "--cycle", "1", "--tasks", "A1,A2,A3", ledger=CFG, cwd=cfg)
settings = status(CFG)["settings"]
check("status lists each line of the speed and cost sections still holding a placeholder, in file order",
      settings["unfilled"] == [
          {"file": "CLAUDE.md", "section": "Execução em paralelo", "line": "Como rodar N cópias ao mesmo tempo"},
          {"file": "CLAUDE.local.md", "section": "Execução em paralelo",
           "line": "Memória livre mínima para despachar uma cópia ou um `qa`"},
          {"file": "CLAUDE.local.md", "section": "Uso da conta", "line": "Sempre econômico"}], settings)
check("with the parallel section of CLAUDE.md unfilled, status counts the tasks of the cycle that could run together",
      settings["together"] == 3, settings)
text = run("status", ledger=CFG, cwd=cfg).stdout
check("the text asks to take the unfilled settings to the user now, and says the tasks run one at a time",
      "settings:" in text and "ask the user" in text and "3 tasks could run together" in text, text)
check("the settings are advice, never pending",
      not any("settings" in item or "Execução" in item for item in status(CFG)["pending"]), status(CFG)["pending"])
cfg_files(parallel=True)
settings = status(CFG)["settings"]
check("the parallel section filled: no count of tasks together, and its lines leave the list",
      settings["together"] is None and all(item["file"] == "CLAUDE.local.md" for item in settings["unfilled"]), settings)
with open(os.path.join(cfg, "cfg-plan.md"), "w", encoding="utf-8", newline="\n") as handle:
    handle.write("# Plan\n\n### A1\n- Depends on: none\n- Touches: `a.txt`\n\n### A2\n- Depends on: none\n"
                 "- Touches: `b.txt`\n\n### A3\n- Depends on: none\n- Touches: `a.txt`\n\n### A4\n- Depends on: A1\n"
                 "- Touches: `d.txt`\n\n### A5\n- Depends on: none\n\n### A6\n- Depends on: none\n- Touches: `b.txt`\n")
run("plan", "--path", "cfg-plan.md", ledger=CFG, cwd=cfg)
run("scope", "--cycle", "1", "--tasks", "A1,A2,A3,A4,A5,A6", ledger=CFG, cwd=cfg)
run("claim", "--task", "A1", ledger=CFG, cwd=cfg)
settings = status(CFG)["settings"]
check("the parallel section filled: status lists the tasks ready and not dispatched whose Touches: meet nothing in "
      "flight nor each other (not one that waits for a dependency, collides or has no Touches:)",
      settings["idle"] == ["A2"], settings)
text = run("status", ledger=CFG, cwd=cfg).stdout
check("the text says to dispatch them now, and to tell the user when a setting holds them",
      "A2" in text and "dispatch" in text and "user" in text, text)
check("the tasks ready are advice, never pending",
      not any("A2" in item for item in status(CFG)["pending"]), status(CFG)["pending"])
run("claim", "--task", "A5", ledger=CFG, cwd=cfg)
check("a task in flight with no Touches: may meet anything: the list is empty",
      status(CFG)["settings"]["idle"] == [], status(CFG)["settings"])
run("release", "--task", "A5", ledger=CFG, cwd=cfg)
run("claim", "--task", "A2", ledger=CFG, cwd=cfg)
check("with nothing more that can run, the list is empty", status(CFG)["settings"]["idle"] == [], status(CFG)["settings"])
r = run("claim", "--task", "A3", ledger=CFG, cwd=cfg)
check("a task whose Touches: meet a task in flight is refused, naming the task and the file",
      r.returncode != 0 and "A1" in r.stderr and "a.txt" in r.stderr
      and "A3" not in [item["task"] for item in status(CFG)["claims"]], r.stderr)
run("release", "--task", "A1", ledger=CFG, cwd=cfg)
check("once the task in flight is released, the same claim passes",
      run("claim", "--task", "A3", ledger=CFG, cwd=cfg).returncode == 0)
os.remove(os.path.join(cfg, "CLAUDE.local.md"))
check("a missing CLAUDE.local.md is listed once, as missing",
      {"file": "CLAUDE.local.md", "section": None, "line": None} in status(CFG)["settings"]["unfilled"],
      status(CFG)["settings"])

print("ALL PASS" if all(results) else "SOME FAILED", f"({sum(results)}/{len(results)})")
sys.exit(0 if all(results) else 1)
