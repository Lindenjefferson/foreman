import json, os, subprocess, sys, tempfile

HOOKS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SCRIPT = os.path.join(HOOKS, "stop-guard.py")
LEDGER = os.path.join(HOOKS, "..", "skills", "manager", "ledger.py")
results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {detail[-300:]}")


def run(cwd, active=False, raw=None):
    stdin = raw if raw is not None else json.dumps({"hook_event_name": "Stop", "cwd": cwd, "stop_hook_active": active})
    return subprocess.run([sys.executable, SCRIPT], cwd=tempfile.gettempdir(), input=stdin, capture_output=True,
                          text=True, encoding="utf-8", errors="replace")


def ledger(*args):
    return subprocess.run([sys.executable, LEDGER, *args], cwd=project, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


project = tempfile.mkdtemp(prefix="stopguard_")
r = run(project)
check("no ledger: the turn ends, nothing printed", r.returncode == 0 and r.stdout == "" and r.stderr == "",
      r.stdout + r.stderr)
r = run(project, raw="not json")
check("a broken payload never blocks", r.returncode == 0, r.stderr)

for args in (("init", "-q", "-b", "main"), ("config", "user.email", "t@t.com"), ("config", "user.name", "t"),
             ("commit", "-q", "--allow-empty", "-m", "base")):
    subprocess.run(["git", *args], cwd=project, check=True, capture_output=True)
with open(os.path.join(project, "CLAUDE.md"), "w", encoding="utf-8", newline="\n") as handle:
    handle.write("# p\n\n## Execução em paralelo\n\n- Como rodar N cópias ao mesmo tempo: `PORT`\n")
with open(os.path.join(project, "plan.md"), "w", encoding="utf-8", newline="\n") as handle:
    handle.write("# Plan\n\n### A1\n- Depends on: none\n- Touches: `a.txt`\n\n### A2\n- Depends on: none\n"
                 "- Touches: `b.txt`\n")
ledger("start", "--slug", "stop", "--plan", "plan.md")
ledger("scope", "--cycle", "1", "--tasks", "A1,A2")
ledger("claim", "--task", "A1")
r = run(project)
check("a task ready and not dispatched blocks the end of the turn (exit 2), naming it and saying to dispatch it",
      r.returncode == 2 and "A2" in r.stderr and "dispatch" in r.stderr, (r.returncode, r.stderr))
check("the reason tells a session that does not run the delivery to end the turn", "does not" in r.stderr, r.stderr)
ledger_file = os.path.join(project, ".superpowers", "ledger.jsonl")
saved = open(ledger_file, encoding="utf-8").read()
with open(ledger_file, "a", encoding="utf-8", newline="\n") as handle:
    handle.write("{not json\n")
failing = ledger("status", "--json").returncode
r = run(project)
check("a ledger.py that fails never blocks", failing != 0 and r.returncode == 0, (failing, r.returncode, r.stderr))
with open(ledger_file, "w", encoding="utf-8", newline="\n") as handle:
    handle.write(saved)
r = run(project, active=True)
check("once the turn already went on from this hook, it ends: one nudge per stop", r.returncode == 0, r.stderr)
ledger("pause", "--text", "back tomorrow")
r = run(project)
check("a paused delivery never blocks", r.returncode == 0, r.stderr)
ledger("resume")
ledger("claim", "--task", "A2")
r = run(project)
check("with nothing ready to dispatch, the turn ends", r.returncode == 0 and r.stderr == "", r.stderr)

with open(os.path.join(HOOKS, "hooks.json"), encoding="utf-8") as handle:
    config = json.load(handle)
stop = config["hooks"].get("Stop") or []
check("hooks.json registers stop-guard.py on Stop", len(stop) == 1
      and "${CLAUDE_PLUGIN_ROOT}/hooks/stop-guard.py" in stop[0]["hooks"][0]["command"], json.dumps(config))

print("ALL PASS" if all(results) else "SOME FAILED", f"({sum(results)}/{len(results)})")
sys.exit(0 if all(results) else 1)
