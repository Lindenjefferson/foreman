import datetime, json, os, subprocess, sys, tempfile

HOOKS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SCRIPT = os.path.join(HOOKS, "stop-guard.py")
LEDGER = os.path.join(HOOKS, "..", "skills", "manager", "ledger.py")
results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {detail[-300:]}")


def run(cwd, active=False, raw=None, transcript=None):
    stdin = raw if raw is not None else json.dumps({"hook_event_name": "Stop", "cwd": cwd, "stop_hook_active": active,
                                                    **({"transcript_path": transcript} if transcript else {})})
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

# A dev in flight and no heartbeat tick: nothing wakes the session if that dev goes silent
r = run(project)
check("a dev in flight with no heartbeat tick blocks the end of the turn, naming the task, the job and status --tick",
      r.returncode == 2 and "A1" in r.stderr and "CronCreate" in r.stderr and "status --tick" in r.stderr,
      (r.returncode, r.stderr))
ledger("status", "--tick")
r = run(project)
check("with a recent tick and nothing ready to dispatch, the turn ends", r.returncode == 0 and r.stderr == "", r.stderr)


def rewrite(change):
    rows = [json.loads(row) for row in open(ledger_file, encoding="utf-8").read().splitlines()]
    with open(ledger_file, "w", encoding="utf-8", newline="\n") as handle:
        handle.write("".join(json.dumps(change(row), ensure_ascii=False) + "\n" for row in rows))


def ago(minutes):
    return (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=minutes)).isoformat(
        timespec="seconds")


rewrite(lambda row: {**row, "at": ago(25)} if row["type"] == "tick" else row)
r = run(project)
check("a tick one late beat old still counts: the job fires only between turns", r.returncode == 0, r.stderr)
rewrite(lambda row: {**row, "at": ago(40)} if row["type"] == "tick" else row)
r = run(project)
check("a tick older than 35 minutes counts as none: the job is gone", r.returncode == 2 and "CronCreate" in r.stderr,
      (r.returncode, r.stderr))
ledger("pause", "--text", "back tomorrow")
r = run(project)
check("a paused delivery with a dev in flight never blocks", r.returncode == 0, r.stderr)
ledger("resume")

# A reviewer or qa step nobody dispatched: the ledger records no dispatch of them, the session's transcript does
for task in ("A1", "A2"):
    ledger("add", "--agent", "dev", "--task", task, "--verdict", "DONE")
steps = [step["step"] for step in json.loads(ledger("status", "--json").stdout)["steps"]]
check("fixture: the cycle waits for the reviewer and the qa", "reviewer" in steps and "qa" in steps, str(steps))


def transcript(*agents, minutes=0, tool="Agent"):
    path = os.path.join(project, "transcript.jsonl")
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write("{broken line\n" + json.dumps({"type": "assistant", "timestamp": 5, "message": "text"}) + "\n")
        for agent in agents:
            handle.write(json.dumps({"type": "assistant", "timestamp": ago(minutes).replace("+00:00", "Z"), "message": {
                "content": [{"type": "tool_use", "name": tool, "input": {"subagent_type": agent}}]}}) + "\n")
    return path


r = run(project)
check("with no transcript to read, a reviewer or qa step never blocks", r.returncode == 0 and r.stderr == "", r.stderr)
r = run(project, transcript=transcript())
check("a reviewer and a qa step with neither dispatched from this session block, naming both",
      r.returncode == 2 and "reviewer" in r.stderr and "qa" in r.stderr and "dispatch" in r.stderr,
      (r.returncode, r.stderr))
r = run(project, transcript=transcript("foreman:reviewer"))
check("the one already dispatched is not named", r.returncode == 2 and "qa" in r.stderr
      and "reviewer" not in r.stderr, (r.returncode, r.stderr))
r = run(project, transcript=transcript("foreman:reviewer", "qa"))
check("both dispatched after the latest run: the turn ends", r.returncode == 0 and r.stderr == "", r.stderr)
r = run(project, transcript=transcript(), active=True)
check("one nudge per stop for these too", r.returncode == 0, r.stderr)
ledger("add", "--agent", "reviewer", "--verdict", "PASS")
steps = [step["step"] for step in json.loads(ledger("status", "--json").stdout)["steps"]]
r = run(project, transcript=transcript("foreman:qa", minutes=30))
check("the reviewer reported first: the qa dispatched before that run still counts as dispatched",
      steps == ["qa"] and r.returncode == 0, (steps, r.returncode, r.stderr))
ledger("add", "--agent", "dev", "--task", "A1", "--verdict", "DONE")
r = run(project, transcript=transcript("foreman:reviewer", "foreman:qa", minutes=30))
check("a dispatch older than that agent's own latest run does not count", r.returncode == 2
      and "waits for reviewer," in r.stderr, (r.returncode, r.stderr))
r = run(project, transcript=transcript("foreman:reviewer", "foreman:qa", minutes=0.5))
check("a dispatch in the same message as the add, stamped a little before it, counts", r.returncode == 0, r.stderr)
ledger("mode", "autonomous", "--until", ago(-60))
rewrite(lambda row: {**row, "until": ago(5)} if row["type"] == "mode" else row)
night = json.loads(ledger("status", "--json").stdout)["night"]
r = run(project, transcript=transcript())
check("the night over: nothing is asked to be dispatched", night and night.get("over") and r.returncode == 0,
      (night, r.returncode, r.stderr))
ledger("mode", "supervised")
fail = ledger("add", "--agent", "reviewer", "--verdict", "FAIL", "--critical", "1", "--origin", "execution=1")
steps = [step["step"] for step in json.loads(ledger("status", "--json").stdout)["steps"]]
r = run(project, transcript=transcript("foreman:reviewer"))
check("while a fix is due, the qa that waits for it is not asked for", "fix" in steps and r.returncode == 0,
      (steps, r.returncode, r.stderr, fail.stderr))

with open(os.path.join(HOOKS, "hooks.json"), encoding="utf-8") as handle:
    config = json.load(handle)
stop = config["hooks"].get("Stop") or []
check("hooks.json registers stop-guard.py on Stop", len(stop) == 1
      and "${CLAUDE_PLUGIN_ROOT}/hooks/stop-guard.py" in stop[0]["hooks"][0]["command"], json.dumps(config))

print("ALL PASS" if all(results) else "SOME FAILED", f"({sum(results)}/{len(results)})")
sys.exit(0 if all(results) else 1)
