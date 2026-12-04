import atexit, datetime, json, os, re, shutil, stat, subprocess, sys, tempfile, time

LEDGER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ledger.py")
repo = tempfile.mkdtemp(prefix="ledger_")
os.environ["FOREMAN_MEMORIA"] = os.path.join(repo, "maquina", "memoria.json")  # never the real machine file


def cleanup():
    def retry(func, path, _):
        try:
            os.chmod(path, stat.S_IWRITE)
            func(path)
        except OSError:
            pass
    shutil.rmtree(repo, onerror=retry)


atexit.register(cleanup)
results = []


def run(*args, ledger=None, cwd=None):
    prefix = ["--ledger", ledger] if ledger else []
    return subprocess.run([sys.executable, LEDGER, *prefix, *args], cwd=cwd or repo, capture_output=True, text=True,
                          encoding="utf-8")


def add(agent, verdict, task=None, open_count=0, ledger=None, seconds=None):
    args = ["add", "--agent", agent, "--verdict", verdict]
    if open_count:
        args += ["--important", str(open_count), "--origin", f"execution={open_count}"]
    if seconds is not None:
        args += ["--seconds", str(seconds)]
    return run(*(args + (["--task", task] if task else [])), ledger=ledger)


def head():
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True).stdout.strip()


def report_file(name, verdict="PASS", commit=None, lines=None):
    """A saved report; a qa report needs these lines, so every one written here has them unless lines says otherwise."""
    path = f".superpowers/reports/{name}"
    os.makedirs(os.path.join(repo, ".superpowers", "reports"), exist_ok=True)
    body = lines if lines is not None else [f"Verdict: {verdict}", f"Commit: {(commit or head())[:7]}",
                                            "Interface: n/a", "Processes: none left running; ports: none"]
    with open(os.path.join(repo, path), "w", encoding="utf-8") as handle:
        handle.write("\n".join(body) + "\n")
    return path


def check(name, ok, detail=""):
    results.append(bool(ok))
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(detail)[-300:]}")


def status(ledger=None):
    return json.loads(run("status", "--json", ledger=ledger).stdout)


for args in (("init", "-q", "-b", "main"), ("config", "user.email", "t@t.com"), ("config", "user.name", "t"),
             ("commit", "-q", "--allow-empty", "-m", "base")):
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)

# The mod records the account's usage beside the ledger, which bounds an autonomous night with no --until
os.makedirs(os.path.join(repo, ".superpowers"), exist_ok=True)
with open(os.path.join(repo, ".superpowers", "usage.json"), "w", encoding="utf-8") as handle:
    reset = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=2)).isoformat(timespec="seconds")
    json.dump({"windows": {"five_hour": {"percent": 1, "resets_at": reset},
                           "seven_day": {"percent": 1, "resets_at": reset}}}, handle)

check("add before start is refused", add("dev", "DONE", "T1").returncode != 0)
r = run("start", "--slug", "feature")
check("start records the base", r.returncode == 0 and "started feature" in r.stdout, r.stderr)
r = run("start", "--slug", "again")
check("start twice is refused and points to --archive", r.returncode != 0 and "--archive" in r.stderr, r.stderr)
check("unknown verdict is refused", add("dev", "PASS", "T1").returncode != 0)
check("dev needs a task", add("dev", "DONE").returncode != 0)
check("reviewer FAIL without open findings is refused", add("reviewer", "FAIL").returncode != 0)
check("reviewer PASS with open findings is refused", add("reviewer", "PASS", open_count=1).returncode != 0)

add("dev", "DONE", "T1")
add("dev", "DONE", "T2")
check("dev tasks do not need a review each: one review for the cycle",
      status()["pending"][0] == "reviewer has not reviewed the latest changes")
add("dev", "NEEDS_CONTEXT", "T3")
check("an unfinished dev task blocks the cycle", status()["pending"] == ["dev T3: NEEDS_CONTEXT"])
add("dev", "DONE", "T3")
check("reviewer and qa run in parallel: both pending after the tasks",
      status()["pending"] == ["reviewer has not reviewed the latest changes", "qa has not run on the cycle's tasks"],
      status()["pending"])
add("reviewer", "FAIL", open_count=3)
add("qa", "PASS")
check("reviewer FAIL sends one batch back to dev while qa already passed",
      len(status()["pending"]) == 1 and "one batch" in status()["pending"][0], status()["pending"])
add("dev", "DONE", "fix-1")
check("the fix of a blocking finding needs the reviewer and qa on the scenarios it touched",
      status()["pending"] == ["reviewer has not reviewed the latest changes",
                              "qa has not re-run the scenarios the fix touched"], status()["pending"])
add("reviewer", "PASS")
check("after the fix review, qa still re-runs the touched scenarios",
      status()["pending"] == ["qa has not re-run the scenarios the fix touched"], status()["pending"])
check("status --check exits 1 while the cycle is open", run("status", "--check").returncode == 1)
add("qa", "PASS")
check("qa PASS closes the cycle: ready for gate", status()["ready_for_gate"] is True)
check("status --check exits 0 when ready", run("status", "--check").returncode == 0)

add("dev", "DONE", "T4")
state = status()
check("the next dev run opens cycle 2", state["cycle"] == 2 and list(state["tasks"]) == ["T4"])
add("reviewer", "FAIL", open_count=1)
add("dev", "DONE", "fix-1")
add("reviewer", "FAIL", open_count=1)
check("a second failed review asks the user", any("ask the user" in item for item in status()["pending"]))

run("note", "--text", "minor deferred")
check("notes are listed", status()["notes"] == ["minor deferred"])
check("text status names pending items", "pending:" in run("status").stdout)

MINORS = ".superpowers/minors.jsonl"
run("start", "--slug", "minors", ledger=MINORS)
for agent, verdict, task in (("dev", "DONE", "T1"), ("reviewer", "PASS", None), ("qa", "PASS", None)):
    add(agent, verdict, task, ledger=MINORS)
add("dev", "DONE", "fix-1", ledger=MINORS)
state = status(MINORS)
check("a fix round after a closed cycle stays in that cycle", state["cycle"] == 1 and "fix-1" in state["tasks"], state)
check("the fix needs a reviewer pass on it",
      state["pending"] == ["reviewer has not reviewed the latest changes"], state["pending"])
add("reviewer", "PASS", ledger=MINORS)
state = status(MINORS)
check("qa passed before the fix: the reviewer pass on the fix closes the cycle",
      state["ready_for_gate"] is True and state["cycle"] == 1, state)
add("dev", "DONE", "T2", ledger=MINORS)
check("a regular task after the closed cycle opens the next cycle", status(MINORS)["cycle"] == 2)

QA = ".superpowers/qa.jsonl"
run("start", "--slug", "qa", ledger=QA)
for agent, verdict, task, count in (("dev", "DONE", "T1", 0), ("reviewer", "PASS", None, 0), ("qa", "FAIL", None, 2),
                                    ("dev", "DONE", "fix-1", 0)):
    add(agent, verdict, task, count, ledger=QA)
check("the fix round stays in the cycle after a qa FAIL", status(QA)["cycle"] == 1)
add("reviewer", "PASS", ledger=QA)
pending = status(QA)["pending"]
check("qa failed in the cycle: after the fix review, qa re-runs the failed scenarios",
      pending == ["qa has not re-run the scenarios the fix touched"], pending)
add("qa", "PASS", ledger=QA)
check("qa PASS after the fix closes the cycle", status(QA)["ready_for_gate"] is True)

FIRST = ".superpowers/first.jsonl"
run("start", "--slug", "first", ledger=FIRST)
for agent, verdict, task, count in (("dev", "DONE", "T1", 0), ("reviewer", "FAIL", None, 1),
                                    ("dev", "DONE", "fix-1", 0), ("reviewer", "PASS", None, 0)):
    add(agent, verdict, task, count, ledger=FIRST)
check("no qa yet in the cycle: qa still runs on the cycle's tasks",
      status(FIRST)["pending"] == ["qa has not run on the cycle's tasks"], status(FIRST)["pending"])

PAUSED = ".superpowers/paused-order.jsonl"
run("start", "--slug", "paused-order", ledger=PAUSED)
for agent, verdict, task in (("dev", "DONE", "T1"), ("qa", "PASS", None), ("reviewer", "PASS", None)):
    add(agent, verdict, task, ledger=PAUSED)
check("qa may finish before the reviewer", status(PAUSED)["ready_for_gate"] is True, status(PAUSED)["pending"])
for agent, verdict, task, count in (("dev", "DONE", "T2", 0), ("reviewer", "FAIL", None, 1), ("qa", "PASS", None, 0),
                                    ("dev", "DONE", "fix-1", 0), ("reviewer", "PASS", None, 0),
                                    ("qa", "PASS", None, 0), ("dev", "DONE", "fix-2", 0)):
    add(agent, verdict, task, count, ledger=PAUSED)
check("a later fix of Minors only needs the reviewer, not qa",
      status(PAUSED)["pending"] == ["reviewer has not reviewed the latest changes"], status(PAUSED)["pending"])
add("dev", "DONE", "cleanup", ledger=PAUSED)
add("reviewer", "PASS", ledger=PAUSED)
state = status(PAUSED)
check("the cleanup task stays in the cycle and needs only the reviewer",
      state["cycle"] == 2 and "cleanup" in state["tasks"] and state["ready_for_gate"] is True, state)
check("cleanup is not a fix round", state["metrics"]["cycles"][1]["fix_rounds"] == 2, state["metrics"])

ARCHIVE = ".superpowers/archive/ledger.jsonl"
run("start", "--slug", "old/one", ledger=ARCHIVE)
add("dev", "DONE", "T1", ledger=ARCHIVE)
r = run("start", "--slug", "next", "--archive", ledger=ARCHIVE)
archived = os.path.join(repo, ".superpowers", "archive", "ledger-old-one.jsonl")
check("start --archive moves the old delivery next to the ledger and starts fresh",
      r.returncode == 0 and os.path.exists(archived) and status(ARCHIVE)["slug"] == "next"
      and status(ARCHIVE)["tasks"] == {}, r.stderr)
run("start", "--slug", "old/one", "--archive", ledger=ARCHIVE)
run("start", "--slug", "third", "--archive", ledger=ARCHIVE)
r = run("start", "--slug", "fourth", "--archive", ledger=ARCHIVE)
folder = sorted(name for name in os.listdir(os.path.join(repo, ".superpowers", "archive"))
                if name.endswith(".jsonl"))
check("archiving never overwrites an earlier archive",
      r.returncode == 0 and folder == ["ledger-next.jsonl", "ledger-old-one-2.jsonl", "ledger-old-one.jsonl",
                                       "ledger-third.jsonl", "ledger.jsonl"], folder)

METRICS = ".superpowers/metrics.jsonl"
run("start", "--slug", "metrics", ledger=METRICS)
add("dev", "DONE", "T1", ledger=METRICS)
r = run("add", "--agent", "reviewer", "--verdict", "FAIL", "--critical", "1", "--important", "2", "--minor", "3",
        ledger=METRICS)
check("findings without an origin are refused", r.returncode != 0 and "--origin" in r.stderr, r.stderr)
r = run("add", "--agent", "reviewer", "--verdict", "FAIL", "--critical", "1", "--important", "2", "--minor", "3",
        "--origin", "design=2,plan=1", ledger=METRICS)
check("origins that do not add up to the findings are refused", r.returncode != 0, r.stderr)
r = run("add", "--agent", "reviewer", "--verdict", "FAIL", "--critical", "1", "--important", "2", "--minor", "3",
        "--origin", "design=5,luck=1", ledger=METRICS)
check("an unknown origin is refused", r.returncode != 0 and "luck" in r.stderr, r.stderr)
r = run("add", "--agent", "reviewer", "--verdict", "FAIL", "--critical", "1", "--important", "2", "--minor", "3",
        "--origin", "design=3,assumption=1,plan=1,execution=1", "--seconds", "4m", ledger=METRICS)
check("findings split by severity and origin are recorded", r.returncode == 0, r.stderr)
add("dev", "DONE", "fix-1", ledger=METRICS, seconds="10m30s")
run("add", "--agent", "reviewer", "--verdict", "PASS", "--minor", "1", "--origin", "environment=1", "--seconds", "60",
    ledger=METRICS)
add("qa", "FAIL", open_count=1, ledger=METRICS)
add("dev", "DONE", "fix-2", ledger=METRICS)
add("reviewer", "PASS", ledger=METRICS)
add("qa", "PASS", ledger=METRICS)
add("dev", "DONE", "T2", ledger=METRICS)
add("reviewer", "PASS", ledger=METRICS)
add("qa", "PASS", ledger=METRICS)
run("lesson", "--text", "lock the parent row before checking it", "--check", "tests/race.sql", ledger=METRICS)
run("lesson", "--text", "name buttons with a verb", ledger=METRICS)
metrics = status(METRICS)["metrics"]
cycle_counts = [{key: cycle[key] for key in ("cycle", "critical", "important", "minor", "open", "fix_rounds")}
                for cycle in metrics["cycles"]]
check("metrics count findings and fix rounds per cycle",
      cycle_counts == [{"cycle": 1, "critical": 1, "important": 3, "minor": 4, "open": 4, "fix_rounds": 2},
                       {"cycle": 2, "critical": 0, "important": 0, "minor": 0, "open": 0, "fix_rounds": 0}],
      metrics)
check("metrics classify findings by origin",
      metrics["origins"] == {"design": 3, "assumption": 1, "plan": 1, "execution": 2, "environment": 1,
                             "unclassified": 0}, metrics["origins"])
clocked = metrics["time"]
check("metrics add up measured time per agent, task and cycle",
      clocked["agents"] == {"reviewer": 300, "dev": 630} and clocked["tasks"] == {"fix-1": 630}
      and metrics["cycles"][0]["seconds"] == 930 and clocked["unmeasured"] == 8, clocked)
r = add("dev", "DONE", "T9", ledger=METRICS, seconds="soon")
check("an unreadable duration is refused", r.returncode != 0, r.stderr)
check("metrics list lessons, automated or written",
      metrics["lessons"] == [{"text": "lock the parent row before checking it", "check": "tests/race.sql"},
                             {"text": "name buttons with a verb", "check": ""}], metrics)

DEFER = ".superpowers/defer.jsonl"
run("start", "--slug", "defer", "--plan", "docs/plans/defer.md", ledger=DEFER)
check("start records the plan path", status(DEFER)["plan"] == "docs/plans/defer.md", status(DEFER))
for agent, verdict, task in (("dev", "DONE", "T1"), ("reviewer", "PASS", None), ("qa", "PASS", None)):
    add(agent, verdict, task, ledger=DEFER)
r = run("defer", "--text", "long names wrap badly at the smallest width", ledger=DEFER)
check("defer without --recommend is refused: a decision that waits for the user says what I would do",
      r.returncode != 0 and "--recommend" in r.stderr, r.stderr)
r = run("defer", "--text", "long names wrap badly at the smallest width", "--recommend",
        "truncate with an ellipsis: the full name is already in the tooltip", ledger=DEFER)
check("defer gives the item an id", r.returncode == 0 and "D1" in r.stdout, r.stdout + r.stderr)
state = status(DEFER)
check("an undecided deferred item blocks the gate",
      state["ready_for_gate"] is False and any("D1" in item for item in state["pending"])
      and run("status", "--check", ledger=DEFER).returncode == 1, state)
check("the deferred item and its decide step carry the recommendation",
      state["deferred"][0]["recommend"] == "truncate with an ellipsis: the full name is already in the tooltip"
      and state["steps"][-1] == {"step": "decide", "id": "D1", "text": "long names wrap badly at the smallest width",
                                 "recommend": "truncate with an ellipsis: the full name is already in the tooltip"},
      (state["deferred"], state["steps"]))
check("the pending text of a deferred item names the recommendation",
      "recommend: truncate with an ellipsis" in run("status", ledger=DEFER).stdout, run("status", ledger=DEFER).stdout)
check("resolve refuses an unknown id",
      run("resolve", "--id", "D7", "--decision", "x", ledger=DEFER).returncode != 0)
run("resolve", "--id", "D1", "--decision", "user: backlog item 12", ledger=DEFER)
state = status(DEFER)
check("a decided deferred item no longer blocks and keeps its decision",
      state["ready_for_gate"] is True and state["deferred"] == [
          {"id": "D1", "text": "long names wrap badly at the smallest width", "decision": "user: backlog item 12",
           "recommend": "truncate with an ellipsis: the full name is already in the tooltip"}],
      state)

LEGACY = os.path.join(repo, ".superpowers", "legacy.jsonl")
with open(LEGACY, "w", encoding="utf-8", newline="\n") as handle:
    for entry in ({"type": "start", "slug": "old", "base": "abc"},
                  {"type": "run", "agent": "dev", "task": "T1", "verdict": "DONE", "open": 0},
                  {"type": "run", "agent": "reviewer", "task": "", "verdict": "FAIL", "open": 2, "critical": 1,
                   "important": 1, "minor": 1},
                  {"type": "run", "agent": "dev", "task": "fix-1", "verdict": "DONE", "open": 0},
                  {"type": "run", "agent": "reviewer", "task": "", "verdict": "PASS", "open": 0},
                  {"type": "run", "agent": "qa", "task": "", "verdict": "PASS", "open": 0}):
        handle.write(json.dumps({**entry, "head": "", "summary": "", "at": "2026-10-01T10:00:00+00:00"}) + "\n")
state = status(".superpowers/legacy.jsonl")
check("a 1.2 ledger is still read: closed cycle, findings unclassified, time unmeasured",
      state["ready_for_gate"] is True and state["metrics"]["origins"]["unclassified"] == 3
      and state["metrics"]["time"]["unmeasured"] == 5 and state["plan"] is None and state["deferred"] == []
      and state["autonomous"] is False and state["validar"] == [], state)

AUTO = ".superpowers/auto.jsonl"
check("mode before start is refused", run("mode", "autonomous", ledger=AUTO).returncode != 0)
run("start", "--slug", "auto", ledger=AUTO)
check("a delivery starts supervised", status(AUTO)["autonomous"] is False, status(AUTO))
check("an unknown mode is refused", run("mode", "yolo", ledger=AUTO).returncode != 0)
r = run("mode", "autonomous", ledger=AUTO)
check("mode autonomous is recorded and status says so",
      r.returncode == 0 and status(AUTO)["autonomous"] is True and "autonomous" in run("status", ledger=AUTO).stdout,
      r.stderr)
for agent, verdict, task, count in (("dev", "DONE", "T1", 0), ("reviewer", "FAIL", None, 1),
                                    ("dev", "DONE", "fix-1", 0), ("reviewer", "FAIL", None, 1)):
    add(agent, verdict, task, count, ledger=AUTO)
pending = status(AUTO)["pending"]
check("autonomous: a second failed review does not stop for the user, the fix rounds go on",
      not any("ask the user" in item for item in pending) and any("one batch" in item for item in pending), pending)
run("mode", "supervised", ledger=AUTO)
check("back to supervised: the same cycle asks the user again",
      any("ask the user" in item for item in status(AUTO)["pending"]), status(AUTO)["pending"])
r = run("note", "--text", "page size 50", "--validar", ledger=AUTO)
check("note --validar without --recommend is refused", r.returncode != 0 and "--recommend" in r.stderr, r.stderr)
r = run("note", "--text", "ruled out a finding", "--recommend", "keep it", ledger=AUTO)
check("--recommend without --validar is refused: a plain note waits for nobody",
      r.returncode != 0 and "--validar" in r.stderr, r.stderr)
run("note", "--text", "page size 50", "--validar", "--recommend", "confirm: 50 fits the smallest screen", ledger=AUTO)
run("note", "--text", "ruled out a finding", ledger=AUTO)
state = status(AUTO)
check("note --validar goes to the VALIDAR list with an id and its recommendation, apart from plain notes",
      state["validar"] == [{"id": "V1", "text": "page size 50", "decision": None,
                            "recommend": "confirm: 50 fits the smallest screen"}]
      and state["notes"] == ["ruled out a finding"], state)
text = run("status", ledger=AUTO).stdout
check("text status shows the VALIDAR list with ids and the recommendation",
      "VALIDAR V1: page size 50" in text and "recommend: confirm: 50 fits the smallest screen" in text, text)
run("note", "--text", "sort by date", "--validar", "--recommend", "confirm", ledger=AUTO)
r = run("validate", "--id", "V2", "--decision", "user: sort by name", ledger=AUTO)
state = status(AUTO)
check("validate records the user's decision on a VALIDAR item",
      r.returncode == 0 and state["validar"][1] == {"id": "V2", "text": "sort by date", "decision": "user: sort by name",
                                                    "recommend": "confirm"}
      and state["validar"][0]["decision"] is None, (r.stderr, state["validar"]))
text = run("status", ledger=AUTO).stdout
check("text status lists only the pending VALIDAR items, and the decided ones apart",
      "VALIDAR V1: page size 50" in text and "VALIDAR V2" not in text
      and "validated V2: sort by date -> user: sort by name" in text, text)
check("validate with an empty decision is refused",
      run("validate", "--id", "V1", "--decision", "  ", ledger=AUTO).returncode != 0
      and status(AUTO)["validar"][0]["decision"] is None)
check("validate of an unknown id is refused",
      run("validate", "--id", "V9", "--decision", "x", ledger=AUTO).returncode != 0)
r = run("resolve", "--id", "V1", "--decision", "x", ledger=AUTO)
check("resolve of a VALIDAR id is refused and names validate, which answers it",
      r.returncode != 0 and "validate --id V1" in r.stderr and status(AUTO)["validar"][0]["decision"] is None, r.stderr)
r = run("note", "--text", "deploy the approved release", "--blocked", "npm run deploy", ledger=AUTO)
blocked = status(AUTO)["validar"][-1]
check("note --blocked records an approved action the permission mode refused as a VALIDAR item with its exact "
      "command, recommending that the user run it",
      r.returncode == 0 and "noted (VALIDAR)" in r.stdout and blocked == {"id": "V3", "text": "deploy the approved release", "decision": None,
                                        "blocked": "npm run deploy",
                                        "recommend": "the user runs it: npm run deploy"}, (r.stderr, blocked))
check("text status shows the blocked command with the item",
      "VALIDAR V3: deploy the approved release (blocked: npm run deploy)" in run("status", ledger=AUTO).stdout)
for extra in (["--recommend", "skip it"], ["--validar"]):
    r = run("note", "--text", "deploy", "--blocked", "npm run deploy", *extra, ledger=AUTO)
    check(f"--blocked with {extra[0]} is refused: the item always recommends running the command",
          r.returncode != 0 and "--blocked" in r.stderr and len(status(AUTO)["validar"]) == 3, r.stderr)
r = run("note", "--text", "try the deploy again", "--blocked", "  npm run deploy ", ledger=AUTO)
check("the same command blocked again while its item waits is refused: never retried, it waits for the user",
      r.returncode != 0 and "V3" in r.stderr and len(status(AUTO)["validar"]) == 3, r.stderr)
run("validate", "--id", "V3", "--decision", "user: ran it", ledger=AUTO)
check("once the user decided the item, the same command can be recorded again",
      run("note", "--text", "next release", "--blocked", "npm run deploy", ledger=AUTO).returncode == 0)
run("mode", "autonomous", ledger=AUTO)
text = run("status", ledger=AUTO).stdout
check("text status says autonomous mode never merges into nor pushes the default branch",
      "never merge into or push the default branch" in text, text)

CLAIMS = ".superpowers/claims.jsonl"
run("start", "--slug", "claims", ledger=CLAIMS)
check("claim before start is refused", run("claim", "--task", "T1", ledger=".superpowers/none.jsonl").returncode != 0)
r = run("claim", "--task", "T1", ledger=CLAIMS)
check("claim records the dispatch", r.returncode == 0 and "T1" in r.stdout, r.stderr)
r = run("claim", "--task", "T1", ledger=CLAIMS)
check("a second claim on the same task fails and says how to release", r.returncode != 0
      and "already claimed" in r.stderr and "release --task T1" in r.stderr, r.stderr)
check("another task can be claimed in parallel", run("claim", "--task", "T2", ledger=CLAIMS).returncode == 0)
state = status(CLAIMS)
check("status --json gives the dispatch time of each task in flight",
      sorted(state["dispatched"]) == ["T1", "T2"] and all(state["dispatched"].values()), state)
check("status lists what is in flight and the gate waits", sorted(state["in_flight"]) == ["T1", "T2"]
      and state["ready_for_gate"] is False and any("T1" in item and "no report" in item for item in state["pending"]), state)
check("status --check fails while something is in flight", run("status", "--check", ledger=CLAIMS).returncode == 1)
add("dev", "DONE", "T1", ledger=CLAIMS)
state = status(CLAIMS)
check("add on the task releases its claim", state["in_flight"] == ["T2"], state)
r = run("claim", "--task", "T1", ledger=CLAIMS)
check("a task already done in the cycle cannot be claimed again", r.returncode != 0 and "already done" in r.stderr,
      r.stderr)
r = run("release", "--task", "T2", ledger=CLAIMS)
check("release frees a lost run", r.returncode == 0 and status(CLAIMS)["in_flight"] == [], r.stderr)
check("release without a claim is refused", run("release", "--task", "T2", ledger=CLAIMS).returncode != 0)
run("claim", "--task", "T3", ledger=CLAIMS)
add("dev", "NEEDS_CONTEXT", "T3", ledger=CLAIMS)
check("a task that came back NEEDS_CONTEXT can be claimed again", run("claim", "--task", "T3", ledger=CLAIMS).returncode == 0)
check("an old ledger without claims has an empty in-flight list", status(".superpowers/legacy.jsonl")["in_flight"] == [])

WAIVE = ".superpowers/waive.jsonl"
run("start", "--slug", "waive", ledger=WAIVE)
for agent, verdict, task, count in (("dev", "DONE", "T1", 0), ("reviewer", "FAIL", None, 1), ("qa", "PASS", None, 0)):
    add(agent, verdict, task, count, ledger=WAIVE)
r = run("waive", "--agent", "qa", "--reason", "x", ledger=WAIVE)
check("waive refuses an agent whose latest run is not a FAIL", r.returncode != 0 and "FAIL" in r.stderr, r.stderr)
check("waive needs a reason", run("waive", "--agent", "reviewer", ledger=WAIVE).returncode != 0)
unmeasured = status(WAIVE)["metrics"]["time"]["unmeasured"]
failed_head = status(WAIVE)["reviewer"][0]["head"]
subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", "after the review"], cwd=repo, check=True,
               capture_output=True)
r = run("waive", "--agent", "reviewer", "--reason", "the finding is wrong: the caller validates", ledger=WAIVE)
state = status(WAIVE)
check("waive accepts the open findings of the latest FAIL: the cycle closes and the ruling is a note",
      r.returncode == 0 and state["ready_for_gate"] is True
      and state["notes"] == ["waived reviewer FAIL: the finding is wrong: the caller validates"], (r.stderr, state))
check("a waiver is not an agent run in the time metrics",
      state["metrics"]["time"]["unmeasured"] == unmeasured, state["metrics"]["time"])
check("a waiver keeps the head the agent reviewed",
      state["reviewer"][0].get("waived") and state["reviewer"][0]["head"] == failed_head, state["reviewer"])
WAIVE2 = ".superpowers/waive2.jsonl"
run("start", "--slug", "waive2", ledger=WAIVE2)
for agent, verdict, task, count in (("dev", "DONE", "T1", 0), ("reviewer", "FAIL", None, 1), ("dev", "DONE", "fix-1", 0)):
    add(agent, verdict, task, count, ledger=WAIVE2)
r = run("waive", "--agent", "reviewer", "--reason", "x", ledger=WAIVE2)
check("waive refuses a FAIL that a later dev run already answered: the fix needs its review",
      r.returncode != 0 and "review" in r.stderr, r.stderr)
run("mode", "autonomous", ledger=WAIVE2)
add("reviewer", "FAIL", None, 1, ledger=WAIVE2)
run("waive", "--agent", "reviewer", "--reason", "ruled out", ledger=WAIVE2)
check("in autonomous mode a waiver goes to the VALIDAR list",
      [item["text"] for item in status(WAIVE2)["validar"]] == ["waived reviewer FAIL: ruled out"], status(WAIVE2))

CAP = ".superpowers/cap.jsonl"
run("start", "--slug", "cap", ledger=CAP)
run("mode", "autonomous", ledger=CAP)
add("dev", "DONE", "T1", ledger=CAP)
add("reviewer", "FAIL", None, 1, ledger=CAP)
for number in range(1, 6):
    add("dev", "DONE", f"fix-{number}", ledger=CAP)
    add("reviewer", "FAIL", None, 1, ledger=CAP)
state = status(CAP)
check("autonomous: the fix rounds go on with no limit, so the delivery never waits for the user's return",
      not any(step["step"] in ("stop", "ask") for step in state["steps"])
      and any("one batch" in item for item in state["pending"]), state["pending"])
check("autonomous: extend is refused, there is no limit to go past",
      run("extend", "--reason", "x", ledger=CAP).returncode != 0)
run("mode", "supervised", ledger=CAP)
check("supervised: the same cycle asks the user", any(step["step"] == "ask" for step in status(CAP)["steps"]),
      status(CAP)["steps"])
add("dev", "DONE", "fix-6", ledger=CAP)
check("a fix the user asked for past the limit leaves the question in place until extend",
      any(step["step"] == "ask" for step in status(CAP)["steps"]), status(CAP)["steps"])
r = run("extend", "--reason", "the user lets the fixes go on", ledger=CAP)
state = status(CAP)
check("extend records the user's decision to go on past the fix round: no question, the review of the fix is next",
      r.returncode == 0 and not any(step["step"] in ("stop", "ask") for step in state["steps"])
      and state["pending"][0] == "reviewer has not reviewed the latest changes", (r.stderr, state["pending"]))
add("reviewer", "FAIL", None, 1, ledger=CAP)
check("extend gives one more round: still failing after it asks again, counting every fix round",
      any(step["step"] == "ask" and step["rounds"] == 6 for step in status(CAP)["steps"]), status(CAP)["steps"])
run("mode", "autonomous", ledger=CAP)
check("back to autonomous: the same cycle goes on, the extend no longer limits it",
      not any(step["step"] in ("stop", "ask") for step in status(CAP)["steps"]), status(CAP)["steps"])
run("mode", "supervised", ledger=CAP)
run("extend", "--reason", "one more", ledger=CAP)
add("dev", "DONE", "fix-7", ledger=CAP)
add("reviewer", "PASS", ledger=CAP)
add("qa", "PASS", ledger=CAP)
check("a cycle that passes after an extend closes", status(CAP)["ready_for_gate"] is True, status(CAP)["pending"])
check("extend within the fix rounds is refused",
      run("extend", "--reason", "x", ledger=CAP).returncode != 0)
add("dev", "DONE", "T2", ledger=CAP)
add("reviewer", "FAIL", None, 1, ledger=CAP)
check("an extend of an earlier cycle does not stretch the next one: its first fix round is still due",
      not any(step["step"] in ("stop", "ask") for step in status(CAP)["steps"]), status(CAP)["pending"])
add("dev", "DONE", "fix-8", ledger=CAP)
add("reviewer", "FAIL", None, 1, ledger=CAP)
check("and the next cycle asks after its own fix round",
      any(step["step"] == "ask" for step in status(CAP)["steps"]), status(CAP)["steps"])

NEXT = ".superpowers/next.jsonl"
run("start", "--slug", "next", ledger=NEXT)
run("scope", "--cycle", "R", "--tasks", "TR.1", ledger=NEXT)
run("scope", "--cycle", "3", "--tasks", "T3.1,T3.2", ledger=NEXT)
add("dev", "DONE", "TR.1", ledger=NEXT)
add("reviewer", "FAIL", None, 1, ledger=NEXT)
add("qa", "PASS", ledger=NEXT)
add("dev", "DONE", "fix-1", ledger=NEXT)
r = run("claim", "--task", "T3.2", ledger=NEXT)
state = status(NEXT)
check("a task of the next plan cycle can start while the fix round of this one runs",
      r.returncode == 0 and state["in_flight"] == ["T3.2"], r.stderr)
check("while this cycle is open, the progress stays on its plan cycle",
      state["scope"]["current"] == "R" and state["scope"]["cycles_left"] == 2, state["scope"])
check("status says the next cycle's task is added once this cycle closes",
      any("T3.2" in item and "once this cycle closes" in item for item in state["pending"]), state["pending"])
r = add("dev", "DONE", "T3.2", ledger=NEXT, seconds=300)
state = status(NEXT)
check("add of a task of a later plan cycle goes in at once while this cycle is open, held out of it",
      r.returncode == 0 and "held" in r.stdout and state["cycle"] == 1 and "T3.2" not in state["tasks"]
      and state["in_flight"] == [] and state["scope"]["current"] == "R", (r.stdout, r.stderr, state["tasks"]))
check("status says the held run is integrated once this cycle closes",
      any("T3.2" in item and "held" in item and "once this cycle closes" in item for item in state["pending"]),
      state["pending"])
check("the held run's time counts in the delivery's clock from when it ran",
      state["metrics"]["time"]["agents"].get("dev", 0) >= 300, state["metrics"]["time"])
add("reviewer", "PASS", ledger=NEXT)
add("qa", "PASS", ledger=NEXT)
closing = head()
state = status(NEXT)
check("once the cycle closes, the held run opens the next cycle from the closing head",
      state["cycle"] == 2 and state["from"] == closing and state["scope"]["current"] == "3"
      and "T3.2" in state["tasks"] and not any("held" in item for item in state["pending"]),
      (state["cycle"], state["scope"], state["tasks"], state["pending"]))
check("a task of the same plan cycle is still added while its cycle is open",
      add("dev", "DONE", "T3.1", ledger=NEXT).returncode == 0)

MERGED = ".superpowers/merged.jsonl"
run("start", "--slug", "merged", ledger=MERGED)
run("scope", "--cycle", "2", "--tasks", "T2.1", ledger=MERGED)
run("scope", "--cycle", "3", "--tasks", "T3.1", ledger=MERGED)
add("dev", "DONE", "T2.1", ledger=MERGED)
add("dev", "DONE", "T3.1", ledger=MERGED)
run("scope", "--cycle", "2", "--tasks", "T2.1,T3.1", ledger=MERGED)
run("scope", "--cycle", "3", "--tasks", "", ledger=MERGED)
state = status(MERGED)
check("a run held for a plan cycle later merged into the open one joins it: the scope read now wins",
      "T3.1" in state["tasks"] and not any("held" in item for item in state["pending"]),
      (state["tasks"], state["pending"]))

EXTEND = ".superpowers/extend.jsonl"
run("start", "--slug", "extend", ledger=EXTEND)
add("dev", "DONE", "T1", ledger=EXTEND)
add("reviewer", "FAIL", None, 1, ledger=EXTEND)
add("dev", "DONE", "fix-1", ledger=EXTEND)
add("reviewer", "FAIL", None, 1, ledger=EXTEND)
run("extend", "--reason", "the user asked for one more round", ledger=EXTEND)
state = status(EXTEND)
check("supervised: extend stops asking the user and keeps the decision as a plain note",
      not any(step["step"] == "ask" for step in state["steps"])
      and state["notes"][-1:] == ["extra fix round: the user asked for one more round"], state)

PLAN = ".superpowers/plan.jsonl"
check("plan before start is refused", run("plan", "--path", "x.md", ledger=PLAN).returncode != 0)
run("start", "--slug", "plan", ledger=PLAN)
check("a delivery started before its plan has no plan yet", status(PLAN)["plan"] is None)
r = run("plan", "--path", "docs/plans/plan.md", ledger=PLAN)
check("plan records the approved plan for the gate", r.returncode == 0 and status(PLAN)["plan"] == "docs/plans/plan.md",
      r.stderr)

INPUT = ".superpowers/input.jsonl"
run("start", "--slug", "input", ledger=INPUT)
add("dev", "DONE", "T1", ledger=INPUT)
r = run("add", "--agent", "reviewer", "--verdict", "PASS", "--critical", "1", "--important", "-1", "--origin",
        "execution=0", ledger=INPUT)
check("a negative finding count is refused", r.returncode != 0, r.stdout)
for text in ("1h30", "12m30", "1h5", "m", "h"):
    check(f"--seconds {text} without the unit of its last number is refused",
          add("dev", "DONE", "T2", ledger=INPUT, seconds=text).returncode != 0)
for text, expected in (("90", 90), ("1h", 3600), ("1h30m", 5400), ("12m30s", 750), ("45s", 45)):
    add("dev", "DONE", f"S{expected}", ledger=INPUT, seconds=text)
check("durations with units are read", status(INPUT)["metrics"]["time"]["tasks"] == {
    "S90": 90, "S3600": 3600, "S5400": 5400, "S750": 750, "S45": 45}, status(INPUT)["metrics"]["time"]["tasks"])
with open(os.path.join(repo, INPUT), "a", encoding="utf-8") as handle:
    handle.write('{"type": "note", "text": "cut sh\n')
r = run("status", ledger=INPUT)
check("a truncated ledger line stops every command with its line number, not a traceback",
      r.returncode != 0 and "Traceback" not in r.stderr and ":8:" in r.stderr, r.stderr)

worktrees = tempfile.mkdtemp(prefix="ledger_wt_")
atexit.register(shutil.rmtree, worktrees, True)
task_tree, front_tree = os.path.join(worktrees, "task"), os.path.join(worktrees, "front")
for tree in (task_tree, front_tree):
    subprocess.run(["git", "worktree", "add", "-q", "--detach", tree], cwd=repo, check=True, capture_output=True)


def slug_at(cwd):
    try:
        return json.loads(run("status", "--json", cwd=cwd).stdout)["slug"]
    except ValueError:
        return None


os.makedirs(os.path.join(repo, "src", "deep"), exist_ok=True)
check("from a subfolder, the ledger of the worktree root is used", slug_at(os.path.join(repo, "src", "deep")) == "feature")
r = run("claim", "--task", "W1", cwd=task_tree)
check("from a task worktree with no ledger, claim writes to the main worktree's ledger",
      r.returncode == 0 and "W1" in status()["in_flight"], r.stderr)
run("release", "--task", "W1", cwd=task_tree)
subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", "task commit"], cwd=task_tree, check=True,
               capture_output=True)
run("add", "--agent", "dev", "--task", "W2", "--verdict", "DONE", cwd=task_tree)
main_head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True).stdout.strip()
check("a run added from a task worktree records the head of the worktree that owns the ledger",
      [entry for entry in map(json.loads, open(os.path.join(repo, ".superpowers", "ledger.jsonl"), encoding="utf-8"))
       if entry.get("task") == "W2"][0]["head"] == main_head)
r = run("start", "--slug", "front", cwd=front_tree)
check("start in a worktree creates that worktree's own ledger",
      r.returncode == 0 and os.path.exists(os.path.join(front_tree, ".superpowers", "ledger.jsonl")), r.stderr)
check("a front worktree with its own ledger keeps using it",
      slug_at(front_tree) == "front" and status()["slug"] == "feature")

run("note", "--text", "decisão não óbvia")
raw = subprocess.run([sys.executable, LEDGER, "status"], cwd=repo, capture_output=True,
                     env={**os.environ, "PYTHONIOENCODING": "latin-1", "PYTHONUTF8": "0"})
try:
    utf8 = "decisão não óbvia" in raw.stdout.decode("utf-8")
except UnicodeDecodeError:
    utf8 = False
check("status prints UTF-8 whatever the console encoding", utf8, raw.stdout[-200:])

TOKENS = ".superpowers/tokens.jsonl"
run("start", "--slug", "tokens", ledger=TOKENS)
r = run("add", "--agent", "dev", "--task", "T1", "--verdict", "DONE", "--seconds", "211", "--tokens", "98357",
        ledger=TOKENS)
run("add", "--agent", "reviewer", "--verdict", "PASS", "--tokens", "40000", ledger=TOKENS)
run("add", "--agent", "dev", "--task", "fix-1", "--verdict", "DONE", ledger=TOKENS)
tokens = status(TOKENS)["metrics"]["tokens"]
check("add --tokens records the tokens of a run, summed per agent, task and cycle",
      r.returncode == 0 and tokens["agents"] == {"dev": 98357, "reviewer": 40000} and tokens["tasks"] == {"T1": 98357}
      and status(TOKENS)["metrics"]["cycles"][0]["tokens"] == 138357 and tokens["unmeasured"] == 1, (r.stderr, tokens))
state = status(TOKENS)
check("status --json gives the ledger's path and the current cycle's runs, for a progress table",
      os.path.samefile(state["ledger"], os.path.join(repo, TOKENS))
      and [(run["agent"], run["task"], run["verdict"], run.get("seconds"), run.get("tokens")) for run in state["runs"]]
      == [("dev", "T1", "DONE", 211, 98357), ("reviewer", "", "PASS", None, 40000), ("dev", "fix-1", "DONE", None, None)],
      state.get("runs"))
for bad in ("-5", "many", "1.5"):
    check(f"--tokens {bad} is refused", run("add", "--agent", "dev", "--task", "T2", "--verdict", "DONE", "--tokens", bad,
                                            ledger=TOKENS).returncode != 0)
legacy = status(".superpowers/legacy.jsonl")
check("an old ledger without tokens reads with no tokens measured",
      legacy["metrics"]["tokens"]["agents"] == {} and legacy["dispatched"] == {}, legacy["metrics"])

STEPS = ".superpowers/steps.jsonl"
run("start", "--slug", "steps", ledger=STEPS)
check("status --json gives the next steps as data: no dev task yet", status(STEPS)["steps"] == [{"step": "dev"}],
      status(STEPS).get("steps"))
add("dev", "NEEDS_CONTEXT", "T1", ledger=STEPS)
check("an unfinished task is a dev step with its verdict",
      status(STEPS)["steps"] == [{"step": "dev", "task": "T1", "verdict": "NEEDS_CONTEXT"}], status(STEPS)["steps"])
add("dev", "DONE", "T1", ledger=STEPS)
check("after the tasks, the steps are the review and qa", status(STEPS)["steps"] == [{"step": "reviewer"}, {"step": "qa"}],
      status(STEPS)["steps"])
add("reviewer", "FAIL", open_count=2, ledger=STEPS)
add("qa", "PASS", ledger=STEPS)
check("a failed review is a fix step with the agent and its open findings",
      status(STEPS)["steps"] == [{"step": "fix", "agent": "reviewer", "open": 2}], status(STEPS)["steps"])
add("dev", "DONE", "fix-1", ledger=STEPS)
check("after a fix of a FAIL, the steps are the review and the qa re-run",
      status(STEPS)["steps"] == [{"step": "reviewer"}, {"step": "qa", "rerun": True}], status(STEPS)["steps"])
add("reviewer", "FAIL", open_count=1, ledger=STEPS)
check("a review still failing after the fix round asks the user (supervised)",
      {"step": "ask", "agent": "reviewer"} in status(STEPS)["steps"], status(STEPS)["steps"])
run("claim", "--task", "T2", ledger=STEPS)
run("defer", "--text", "page size", "--recommend", "50", ledger=STEPS)
steps = status(STEPS)["steps"]
check("a task in flight is no step (the band shows it running), a deferred item with no decision is",
      not any(step.get("task") == "T2" for step in steps)
      and {"step": "decide", "id": "D1", "text": "page size", "recommend": "50"} in steps,
      steps)

OLD = ".superpowers/old-pending.jsonl"
run("start", "--slug", "old-pending", ledger=OLD)
with open(os.path.join(repo, OLD), "a", encoding="utf-8") as handle:
    handle.write(json.dumps({"type": "defer", "id": "D1", "text": "old item", "at": "2026-01-01T00:00:00+00:00"}) + "\n")
    handle.write(json.dumps({"type": "note", "text": "old call", "validar": True,
                             "at": "2026-01-01T00:00:00+00:00"}) + "\n")
state = status(OLD)
check("a ledger of an earlier version, with no recommendation, still reads",
      state["deferred"][0] == {"id": "D1", "text": "old item", "decision": None}
      and state["validar"][0] == {"id": "V1", "text": "old call", "decision": None}
      and {"step": "decide", "id": "D1", "text": "old item"} in state["steps"], state)

SCOPE = ".superpowers/scope.jsonl"
check("scope before start is refused",
      run("scope", "--cycle", "1", "--tasks", "T1", ledger=".superpowers/none.jsonl").returncode != 0)
run("start", "--slug", "scope", ledger=SCOPE)
check("a ledger with no scope has none in status", status(SCOPE)["scope"] is None, status(SCOPE).get("scope"))
for name, tasks in (("1", "T1.1, T1.2"), ("R", "TR.1"), ("2", "T2.1")):
    r = run("scope", "--cycle", name, "--tasks", tasks, ledger=SCOPE)
check("scope records the tasks of one plan cycle", r.returncode == 0 and "2" in r.stdout, r.stderr)
check("status --json gives the plan cycles in order, the tasks left, and where the delivery is",
      {key: value for key, value in status(SCOPE)["scope"].items() if key not in ("tasks", "median_task_seconds")}
      == {"cycles": [{"cycle": "1", "tasks": ["T1.1", "T1.2"], "left": ["T1.1", "T1.2"]},
                                            {"cycle": "R", "tasks": ["TR.1"], "left": ["TR.1"]},
                                            {"cycle": "2", "tasks": ["T2.1"], "left": ["T2.1"]}],
                                 "current": "1", "position": 1, "total": 3, "tasks_left": 4, "cycles_left": 3},
      status(SCOPE)["scope"])
run("scope", "--cycle", "R", "--tasks", "TR.1,TR.2", ledger=SCOPE)
run("scope", "--cycle", "2", "--tasks", "", ledger=SCOPE)
scope = status(SCOPE)["scope"]
check("scope again replaces that cycle in place, and with no tasks removes it",
      [(item["cycle"], item["tasks"]) for item in scope["cycles"]] == [("1", ["T1.1", "T1.2"]), ("R", ["TR.1", "TR.2"])]
      and scope["total"] == 2, scope)
add("dev", "DONE", "T1.1", ledger=SCOPE)
add("dev", "DONE_WITH_CONCERNS", "T1.2", ledger=SCOPE)
scope = status(SCOPE)["scope"]
check("a cycle whose tasks are done still counts as left until its review and qa pass",
      scope["tasks_left"] == 2 and scope["cycles_left"] == 2 and scope["current"] == "1", scope)
add("reviewer", "PASS", ledger=SCOPE)
add("qa", "PASS", ledger=SCOPE)
check("a closed cycle is no longer left", status(SCOPE)["scope"]["cycles_left"] == 1, status(SCOPE)["scope"])
run("claim", "--task", "TR.1", ledger=SCOPE)
scope = status(SCOPE)["scope"]
check("the current cycle is the one of the task in flight or the latest task",
      scope["current"] == "R" and scope["position"] == 2, scope)

REDO = ".superpowers/redo.jsonl"
run("start", "--slug", "redo", ledger=REDO)
add("dev", "BLOCKED", "T1", ledger=REDO)
run("claim", "--task", "T1", ledger=REDO)
redo = status(REDO)
check("a task sent back to the dev and in flight again is no step and no pending verdict",
      redo["in_flight"] == ["T1"] and not any(step.get("task") == "T1" for step in redo["steps"])
      and not any(item.startswith("dev T1: BLOCKED") for item in redo["pending"]), redo)

REPORTS = ".superpowers/reports.jsonl"
run("start", "--slug", "reports", ledger=REPORTS)
add("dev", "DONE", "T1", ledger=REPORTS)
r = run("add", "--agent", "dev", "--task", "T2", "--verdict", "DONE", "--summary", "x", ledger=REPORTS)
check("--summary is gone", r.returncode != 0, r.stdout)
r = run("add", "--agent", "dev", "--task", "T2", "--verdict", "DONE", "--report", "x.md", ledger=REPORTS)
check("a dev run has no report file: --report is refused", r.returncode != 0 and "--report" in r.stderr, r.stderr)
r = run("add", "--agent", "reviewer", "--verdict", "FAIL", "--important", "2", "--origin", "execution=2", "--report",
        "reports/1-reviewer.md", ledger=REPORTS)
check("--report is refused when no file was saved there: the agents cannot write it, the manager does",
      r.returncode != 0 and "no file" in r.stderr and not status(REPORTS)["reviewer"], (r.stderr, status(REPORTS)))
REVIEW_REPORT, QA_REPORT = report_file("1-reviewer.md"), report_file("1-qa.md", "FAIL")
r = run("add", "--agent", "reviewer", "--verdict", "FAIL", "--important", "2", "--origin", "execution=2", "--report",
        REVIEW_REPORT, ledger=REPORTS)
run("add", "--agent", "qa", "--verdict", "FAIL", "--important", "1", "--origin", "execution=1", "--report",
    QA_REPORT, ledger=REPORTS)
state = status(REPORTS)
check("add --report keeps the report path with the run and in its fix step",
      r.returncode == 0 and state["reviewer"][0]["report"] == REVIEW_REPORT
      and state["steps"] == [{"step": "fix", "agent": "reviewer", "open": 2, "report": REVIEW_REPORT},
                             {"step": "fix", "agent": "qa", "open": 1, "report": QA_REPORT}],
      (r.stderr, state["steps"]))
text = run("status", ledger=REPORTS).stdout
check("the pending text names the report of each open FAIL",
      f"reviewer FAIL (2 open, report {REVIEW_REPORT})" in text and "1-qa.md" in text, text)
config = os.path.join(repo, "config")
transcripts = os.path.join(config, "projects", "proj", "session", "subagents")
os.makedirs(transcripts)
with open(os.path.join(transcripts, "agent-a1b2c3.jsonl"), "w", encoding="utf-8") as handle:
    for line in ({"type": "user", "timestamp": "2026-11-04T10:00:00.000Z", "message": {"role": "user", "content": "go"}},
                 {"type": "assistant", "timestamp": "2026-11-04T10:01:00.000Z", "message": {
                     "role": "assistant", "content": [{"type": "text", "text": "draft"}],
                     "usage": {"input_tokens": 5, "output_tokens": 5, "cache_read_input_tokens": 10}}},
                 {"type": "assistant", "timestamp": "2026-11-04T10:12:29.600Z", "message": {
                     "role": "assistant", "content": [
                         {"type": "tool_use", "name": "SubagentHandback",
                          "input": {"message": "Verdict: FAIL\nRange: a..b\nCounts: 0 Critical, 1 Important"}}],
                     "usage": {"input_tokens": 3, "output_tokens": 700, "cache_creation_input_tokens": 300,
                               "cache_read_input_tokens": 41000}}},
                 {"type": "user", "timestamp": "2026-11-04T10:12:30.000Z", "message": {"role": "user", "content": [
                     {"type": "tool_result", "content": "delivered"}]}}):
        handle.write(json.dumps(line) + "\n")
with open(os.path.join(transcripts, "agent-d4e5f6.jsonl"), "w", encoding="utf-8") as handle:
    handle.write(json.dumps({"type": "assistant", "message": {"role": "assistant", "content": [
        {"type": "thinking", "thinking": ""}, {"type": "text", "text": "Verdict: PASS\nlast text"}]}}) + "\n")
os.environ["CLAUDE_CONFIG_DIR"] = config
r = run("add", "--agent", "reviewer", "--verdict", "FAIL", "--important", "1", "--origin", "execution=1",
        "--from-agent", "a1b2c3", ledger=REPORTS)
saved = ".superpowers/reports/reports/reviewer-a1b2c3.md"
check("add --from-agent saves the agent's handback from its transcript and keeps that file as the report",
      r.returncode == 0 and status(REPORTS)["reviewer"][0].get("report") == saved
      and open(os.path.join(repo, saved), encoding="utf-8").read().startswith("Verdict: FAIL\nRange: a..b"),
      (r.stderr, status(REPORTS)["reviewer"][0]))


def last_run(ledger):
    with open(os.path.join(repo, ledger), encoding="utf-8") as handle:
        return [entry for entry in map(json.loads, handle) if entry.get("type") == "run"][-1]


check("add --from-agent measures the run from its transcript: first to last timestamp, and the tokens of its last "
      "message with usage, as the completion notification counts them",
      last_run(REPORTS).get("seconds") == 750 and last_run(REPORTS).get("tokens") == 42003, last_run(REPORTS))
r = run("add", "--agent", "reviewer", "--verdict", "PASS", "--from-agent", "a1b2c3", "--seconds", "5m",
        "--tokens", "9", ledger=REPORTS)
check("--seconds and --tokens given with --from-agent win over the transcript",
      r.returncode == 0 and last_run(REPORTS).get("seconds") == 300 and last_run(REPORTS).get("tokens") == 9,
      (r.stderr, last_run(REPORTS)))
r = run("add", "--agent", "reviewer", "--verdict", "PASS", "--from-agent", "agent-d4e5f6", ledger=REPORTS)
check("a transcript with no timestamps or usage leaves the run unmeasured",
      r.returncode == 0 and "seconds" not in last_run(REPORTS) and "tokens" not in last_run(REPORTS),
      (r.stderr, last_run(REPORTS)))
with open(os.path.join(transcripts, "agent-g7h8i9.jsonl"), "w", encoding="utf-8") as handle:
    for line in ({"type": "user", "timestamp": "2026-11-04T10:00:00Z", "message": {"role": "user", "content": "go"}},
                 {"type": "assistant", "timestamp": "2026-11-04T10:00:30", "message": {
                     "role": "assistant", "content": [{"type": "text", "text": "Verdict: PASS"}],
                     "usage": {"input_tokens": True, "output_tokens": -5, "cache_read_input_tokens": 40}}}):
        handle.write(json.dumps(line) + "\n")
r = run("add", "--agent", "reviewer", "--verdict", "PASS", "--from-agent", "g7h8i9", ledger=REPORTS)
check("a timestamp with no zone reads as UTC, and a token count that is no positive integer is left out",
      r.returncode == 0 and last_run(REPORTS).get("seconds") == 30 and last_run(REPORTS).get("tokens") == 40,
      (r.stderr, last_run(REPORTS)))
check("with no handback, --from-agent takes the agent's last text (the agent- prefix is optional)",
      r.returncode == 0 and "last text" in open(os.path.join(repo, ".superpowers/reports/reports/reviewer-d4e5f6.md"),
                                                encoding="utf-8").read(), r.stderr)
r = run("add", "--agent", "reviewer", "--verdict", "PASS", "--from-agent", "zzz999", ledger=REPORTS)
check("--from-agent with no transcript is refused, naming the fallback", r.returncode != 0
      and "--report" in r.stderr, r.stderr)
shutil.copy(os.path.join(transcripts, "agent-a1b2c3.jsonl"), os.path.join(transcripts, "agent-m1n2o3.jsonl"))
r = run("add", "--agent", "dev", "--task", "T9", "--verdict", "DONE", "--from-agent", "m1n2o3", ledger=REPORTS)
check("a dev run with --from-agent is only measured from its transcript: the dev's report is checked before "
      "integrating, never saved", r.returncode == 0 and last_run(REPORTS).get("agent") == "dev"
      and last_run(REPORTS).get("seconds") == 750 and "report" not in last_run(REPORTS)
      and not os.path.exists(os.path.join(repo, ".superpowers/reports/reports/dev-a1b2c3.md")),
      (r.stderr, last_run(REPORTS)))
r = run("add", "--agent", "dev", "--task", "T9", "--verdict", "DONE", "--from-agent", "zzz999", ledger=REPORTS)
check("a dev --from-agent with no transcript is refused, naming --seconds", r.returncode != 0
      and "--seconds" in r.stderr, r.stderr)
shutil.copy(os.path.join(transcripts, "agent-a1b2c3.jsonl"), os.path.join(transcripts, "agent-j1k2l3.jsonl"))
r = run("add", "--agent", "reviewer", "--verdict", "FAIL", "--important", "1", "--origin", "execution=1",
        "--report", REVIEW_REPORT, "--from-agent", "j1k2l3", ledger=REPORTS)
check("--report with --from-agent keeps the manager's file as the run's report, still saves the agent's own and "
      "measures the run from its transcript (a design review appended to qa's verdict)",
      r.returncode == 0 and last_run(REPORTS).get("report") == REVIEW_REPORT and last_run(REPORTS).get("seconds") == 750
      and open(os.path.join(repo, ".superpowers/reports/reports/reviewer-j1k2l3.md"),
               encoding="utf-8").read().startswith("Verdict: FAIL"), (r.stderr, last_run(REPORTS)))


def stamped(moment, text):
    return {"type": "assistant", "timestamp": moment.isoformat().replace("+00:00", "Z"), "message": {
        "role": "assistant", "content": [{"type": "text", "text": text}], "usage": {"output_tokens": 7}}}


now = datetime.datetime.now(datetime.timezone.utc)
resumed = os.path.join(transcripts, "agent-p1q2r3.jsonl")
with open(resumed, "w", encoding="utf-8") as handle:
    for minutes in (-180, -172):
        handle.write(json.dumps(stamped(now + datetime.timedelta(minutes=minutes), "paused")) + "\n")
r = run("add", "--agent", "dev", "--task", "T8", "--verdict", "BLOCKED", "--from-agent", "p1q2r3", ledger=REPORTS)
check("the first run of an agent is measured from its first timestamp and keeps the agent's id",
      r.returncode == 0 and last_run(REPORTS).get("seconds") == 480 and last_run(REPORTS).get("from_agent") == "p1q2r3",
      (r.stderr, last_run(REPORTS)))
with open(resumed, "a", encoding="utf-8") as handle:
    for seconds in (5, 605):
        handle.write(json.dumps(stamped(now + datetime.timedelta(seconds=seconds), "done")) + "\n")
r = run("add", "--agent", "dev", "--task", "T8", "--verdict", "DONE", "--from-agent", "agent-p1q2r3", ledger=REPORTS)
check("a resumed agent is measured only after the previous add of its run: neither the earlier runs nor the pause "
      "count again", r.returncode == 0 and last_run(REPORTS).get("seconds") == 600, (r.stderr, last_run(REPORTS)))
r = run("add", "--agent", "dev", "--task", "T7", "--verdict", "DONE", "--from-agent", "p1q2r3", ledger=REPORTS)
check("an agent added again with nothing new in its transcript takes neither seconds nor the earlier run's tokens",
      r.returncode == 0 and "seconds" not in last_run(REPORTS) and "tokens" not in last_run(REPORTS),
      (r.stderr, last_run(REPORTS)))
early = os.path.join(transcripts, "agent-s1t2u3.jsonl")
with open(early, "w", encoding="utf-8") as handle:
    for seconds in (-3600, 30):
        handle.write(json.dumps(stamped(now + datetime.timedelta(seconds=seconds), "first")) + "\n")
run("add", "--agent", "dev", "--task", "T6", "--verdict", "BLOCKED", "--from-agent", "s1t2u3", ledger=REPORTS)
with open(early, "a", encoding="utf-8") as handle:
    for seconds in (40, 100):
        handle.write(json.dumps(stamped(now + datetime.timedelta(seconds=seconds), "second")) + "\n")
r = run("add", "--agent", "dev", "--task", "T6", "--verdict", "DONE", "--from-agent", "s1t2u3", ledger=REPORTS)
check("a resumed run starts after the last timestamp the previous run measured, not at its add (an agent resumed "
      "before its paused run was added)", r.returncode == 0 and last_run(REPORTS).get("seconds") == 60,
      (r.stderr, last_run(REPORTS)))
del os.environ["CLAUDE_CONFIG_DIR"]
add("dev", "DONE", "fix-1", ledger=REPORTS)
check("a run without --report has no report key", "report" not in status(REPORTS)["runs"][0]
      and not any("report" in step for step in status(REPORTS)["steps"]), status(REPORTS)["steps"])
for flag in ("--seconds", "--tokens"):
    r = run("add", "--agent", "dev", "--task", "T3", "--verdict", "DONE", flag, "0", ledger=REPORTS)
    check(f"{flag} 0 is refused: leave it out when unmeasured", r.returncode != 0 and "leave it out" in r.stderr, r.stderr)

LOOP = ".superpowers/loop.jsonl"
run("start", "--slug", "loop", ledger=LOOP)
r = run("add", "--agent", "qa", "--task", "plan", "--verdict", "PASS", ledger=LOOP)
check("only the reviewer reviews a plan or a spec", r.returncode != 0 and "--task" in r.stderr, r.stderr)
check("a reviewer task other than spec or plan is refused",
      run("add", "--agent", "reviewer", "--task", "T1", "--verdict", "PASS", ledger=LOOP).returncode != 0)


def review(verdict, task="plan", open_count=0, ledger=LOOP, report=None, critical=0, minor=0):
    args = ["add", "--agent", "reviewer", "--task", task, "--verdict", verdict]
    if open_count:
        args += ["--important", str(open_count)]
    if critical:
        args += ["--critical", str(critical)]
    if minor:
        args += ["--minor", str(minor)]
    if open_count + critical + minor:
        args += ["--origin", f"plan={open_count + critical + minor}"]
    return run(*(args + (["--report", report] if report else [])), "--seconds", "5m", ledger=ledger)


LOOP_HEAD = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True).stdout.strip()
LOOP_REPORT = report_file("loop-1.md")
r = review("FAIL", open_count=2, minor=1, report=LOOP_REPORT)
state = status(LOOP)
check("a plan review FAIL is a review step with its round and the range of the next one, outside the cycles",
      r.returncode == 0 and state["cycle"] == 1 and state["tasks"] == {} and state["reviewer"] == []
      and state["steps"] == [{"step": "review", "task": "plan", "round": 2, "open": 2, "from": LOOP_HEAD,
                              "report": LOOP_REPORT}, {"step": "dev"}]
      and state["pending"][0] == f"plan review round 1 FAIL (2 open, report {LOOP_REPORT}): triage every finding "
                                 "(applied, refused or errata), commit the plan and dispatch the reviewer on "
                                 f"{LOOP_HEAD[:12]}..HEAD, the corrections only", (r.stderr, state["steps"], state["pending"]))
check("status --check fails while the plan review is open", run("status", "--check", ledger=LOOP).returncode == 1)
r = review("FAIL", open_count=1)
check("the next round is added with no triage counts", r.returncode == 0
      and status(LOOP)["metrics"]["reviews"]["plan"]["rounds"] == 2, r.stderr)
check("--triage is gone", run("add", "--agent", "reviewer", "--task", "plan", "--verdict", "PASS", "--triage",
                              "applied=1", ledger=LOOP).returncode != 0)
review("FAIL", open_count=1)
state = status(LOOP)
check("supervised: three rounds with no Critical open go on without asking: carry the open findings and waive",
      state["steps"][0] == {"step": "waive", "task": "plan", "rounds": 3, "open": 1}
      and state["pending"][0] == "plan review still fails after 3 rounds with no Critical: carry each open finding "
                                 "to the plan's Errata and waive --task plan; extend only on the user's word", state)
run("mode", "autonomous", ledger=LOOP)
check("autonomous: the same three rounds and the same waiver, which becomes a VALIDAR item",
      status(LOOP)["steps"][0] == {"step": "waive", "task": "plan", "rounds": 3, "open": 1}, status(LOOP)["steps"])
run("waive", "--agent", "reviewer", "--task", "plan", "--reason", "1 Important carried to the Errata", ledger=LOOP)
state = status(LOOP)
check("the waiver closes the loop and the cycle steps stay",
      state["steps"] == [{"step": "dev"}] and state["pending"] == ["no dev task yet"]
      and state["validar"][-1]["text"] == "waived reviewer plan FAIL: 1 Important carried to the Errata", state)
check("plan reviews are counted in the metrics by rounds, findings and time, apart from the cycles",
      state["metrics"]["reviews"] == {"plan": {"rounds": 3, "critical": 0, "important": 4, "minor": 1,
                                               "seconds": 900, "tokens": 0}}
      and state["metrics"]["time"]["agents"] == {"reviewer": 900} and state["metrics"]["origins"]["plan"] == 5
      and state["metrics"]["cycles"][0]["seconds"] == 0, state["metrics"])
r = review("FAIL", open_count=1)
check("a review after a PASS (a change of scope) is a new loop: its counter starts again at round 1",
      status(LOOP)["steps"][0]["round"] == 2 and "(round 1)" in r.stdout, (r.stdout, status(LOOP)["steps"]))
review("FAIL", task="spec", open_count=1)
check("a spec review has its own loop",
      {step["task"] for step in status(LOOP)["steps"] if step["step"] == "review"} == {"plan", "spec"}, status(LOOP)["steps"])
r = run("waive", "--agent", "reviewer", "--task", "spec", "--reason", "user approved the spec with the finding", ledger=LOOP)
state = status(LOOP)
check("waive --task closes a review loop the user accepted as it is",
      r.returncode == 0 and not any(step.get("task") == "spec" for step in state["steps"])
      and state["validar"][-1]["text"] == "waived reviewer spec FAIL: user approved the spec with the finding",
      (r.stderr, state))
check("waive --task of a review that passed is refused",
      run("waive", "--agent", "reviewer", "--task", "spec", "--reason", "x", ledger=LOOP).returncode != 0)

EXT = ".superpowers/extend-review.jsonl"
run("start", "--slug", "extend-review", ledger=EXT)
r = run("extend", "--task", "plan", "--reason", "x", ledger=EXT)
check("extend --task of a review loop that never failed is refused",
      r.returncode != 0 and "nothing to extend" in r.stderr, r.stderr)
review("FAIL", critical=1, ledger=EXT)
for _ in range(2):
    review("FAIL", critical=1, ledger=EXT)
check("supervised: a Critical still open after three rounds asks the user",
      status(EXT)["steps"][0] == {"step": "ask", "task": "plan", "rounds": 3}
      and status(EXT)["pending"][0] == "plan review still fails after 3 rounds: ask the user", status(EXT)["steps"])
r = run("extend", "--task", "plan", "--reason", "user wants the corrections checked", ledger=EXT)
state = status(EXT)
check("extend --task records the user's extra review round and the loop goes on",
      r.returncode == 0 and state["steps"][0]["step"] == "review" and state["steps"][0]["round"] == 4
      and state["notes"][-1] == "extra plan review round: user wants the corrections checked", (r.stderr, state))
check("a review extension does not extend the cycle's fix rounds",
      run("extend", "--reason", "y", ledger=EXT).returncode != 0)
review("FAIL", critical=1, ledger=EXT)
state = status(EXT)
check("the extra round failing asks the user again, naming it as the extra one",
      state["steps"][0] == {"step": "ask", "task": "plan", "rounds": 4, "extended": True}
      and state["pending"][0] == "plan review still fails after the extra round: ask the user", state)
run("mode", "autonomous", ledger=EXT)
check("in autonomous mode a Critical still open stops the delivery",
      status(EXT)["steps"][0]["step"] == "stop" and "note --validar" in status(EXT)["pending"][0], status(EXT))
r = run("extend", "--task", "plan", "--reason", "one more", ledger=EXT)
check("the user may authorize another round after the extra one",
      r.returncode == 0 and status(EXT)["steps"][0]["step"] == "review", (r.stderr, status(EXT)["steps"]))
check("the note of an extension in autonomous mode is a VALIDAR item",
      status(EXT)["validar"][-1]["text"] == "extra plan review round: one more", status(EXT)["validar"])
review("FAIL", open_count=1, ledger=EXT)
check("the extra round with no Critical left is waived, not asked",
      status(EXT)["steps"][0] == {"step": "waive", "task": "plan", "rounds": 5, "open": 1, "extended": True},
      status(EXT)["steps"])
r = run("extend", "--task", "plan", "--reason", "the user overrules the waiver", ledger=EXT)
check("extend --task also lets the user overrule the waiver with one more round",
      r.returncode == 0 and status(EXT)["steps"][0]["step"] == "review", (r.stderr, status(EXT)["steps"]))
r = run("extend", "--task", "spec", "--reason", "x", ledger=EXT)
check("extend --task names the review loop that ran out, not another",
      r.returncode != 0 and "spec" in r.stderr, r.stderr)

FROM = ".superpowers/from.jsonl"
base_head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True).stdout.strip()
run("start", "--slug", "from", ledger=FROM)
check("cycle 1 starts at the base", status(FROM)["from"] == base_head, status(FROM).get("from"))
subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", "T1"], cwd=repo, check=True, capture_output=True)
add("dev", "DONE", "T1", ledger=FROM)
add("reviewer", "PASS", ledger=FROM)
add("qa", "PASS", ledger=FROM)
closing_head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True).stdout.strip()
check("a closed cycle still reports its own from", status(FROM)["from"] == base_head)
subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", "T2"], cwd=repo, check=True, capture_output=True)
add("dev", "DONE", "T2", ledger=FROM)
check("the next cycle starts at the head recorded by the run that closed the previous one",
      status(FROM)["from"] == closing_head, status(FROM).get("from"))
check("text status names the cycle's from", f"from {closing_head[:12]}" in run("status", ledger=FROM).stdout)
check("an old ledger without heads has no from for a later cycle",
      status(".superpowers/legacy.jsonl").get("from") == "abc")


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()


def ledger_lines(ledger):
    with open(os.path.join(repo, ledger), encoding="utf-8") as handle:
        return len(handle.readlines())


PAUSE = ".superpowers/pause.jsonl"
run("start", "--slug", "pause", ledger=PAUSE)
pause_tree = os.path.join(worktrees, "pause")
git(repo, "worktree", "add", "-q", "--detach", pause_tree)
r = run("claim", "--task", "P1", "--worktree", os.path.join(worktrees, "missing"), ledger=PAUSE)
check("claim refuses a worktree that is no directory", r.returncode != 0 and "worktree" in r.stderr, r.stderr)
r = run("claim", "--task", "P1", "--origin", "no-such-rev", ledger=PAUSE)
check("claim refuses an origin that is no commit", r.returncode != 0 and "no-such-rev" in r.stderr, r.stderr)
check("a refused claim writes nothing", status(PAUSE)["in_flight"] == [] and ledger_lines(PAUSE) == 1)
origin = git(pause_tree, "rev-parse", "HEAD")
r = run("claim", "--task", "P1", "--worktree", pause_tree, "--origin", "HEAD", ledger=PAUSE)
state = status(PAUSE)
check("claim stores the worktree (absolute) and the origin as a full hash, resolved in the worktree",
      r.returncode == 0 and len(state["claims"]) == 1 and state["claims"][0]["task"] == "P1"
      and state["claims"][0]["worktree"] == os.path.abspath(pause_tree) and state["claims"][0]["origin"] == origin
      and state["claims"][0]["at"] and state["claims"][0]["head_moved"] is False, (r.stderr, state.get("claims")))
check("in_flight and dispatched keep their shape", state["in_flight"] == ["P1"]
      and list(state["dispatched"]) == ["P1"] and isinstance(state["dispatched"]["P1"], str), state)
text = run("status", ledger=PAUSE).stdout
check("status text shows the claim's worktree and origin",
      f"in {os.path.abspath(pause_tree)}, from {origin[:12]}" in text and "head moved" not in text, text)
r = run("claim", "--task", "P2", ledger=PAUSE)
claim2 = status(PAUSE)["claims"][1]
check("a claim with neither option is stored without them",
      r.returncode == 0 and claim2 == {"task": "P2", "at": claim2["at"], "worktree": None, "origin": None,
                                       "tip": None, "head_moved": False, "waiting_minutes": 0,
                                       "committed": False, "partial_report": False}, status(PAUSE)["claims"])
run("release", "--task", "P2", ledger=PAUSE)
subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", "delivery moved"], cwd=repo, check=True,
               capture_output=True)
new_head = git(repo, "rev-parse", "HEAD")
state = status(PAUSE)
text = run("status", ledger=PAUSE).stdout
check("a new commit on the delivery branch makes the claim's head_moved true",
      state["claims"][0]["head_moved"] is True, state["claims"])
check("status text names the delivery head as a fact, not an instruction",
      f"; the delivery head is now {new_head[:12]}" in text and "integrate its commits" not in text
      and "head moved" not in text, text)

with open(os.path.join(pause_tree, "wip.txt"), "w", encoding="utf-8") as handle:
    handle.write("half done\n")
lines = ledger_lines(PAUSE)
r = run("pause", "--text", "waiting for the user", ledger=PAUSE)
check("pause is refused while a claimed worktree has an untracked file, and names it",
      r.returncode != 0 and f'P1: uncommitted work in {os.path.abspath(pause_tree)}: commit it there as "wip: P1 '
      in r.stderr, r.stderr)
check("a refused pause writes nothing", ledger_lines(PAUSE) == lines and status(PAUSE)["paused"] is None)
git(pause_tree, "add", "-A")
git(pause_tree, "-c", "user.email=t@t.com", "-c", "user.name=t", "commit", "-q", "-m", "wip: P1 half done")
r = run("pause", "--text", "waiting for the user", ledger=PAUSE)
check("pause passes once the work is committed", r.returncode == 0 and "paused: waiting for the user" in r.stdout,
      r.stderr)
r = run("pause", "--text", "again", ledger=PAUSE)
check("pause twice is refused", r.returncode != 0 and "paused" in r.stderr, r.stderr)
state = status(PAUSE)
check("while paused, the pending line comes first and the resume step too",
      state["pending"][0] == f"delivery paused since {state['paused']['at']}: waiting for the user "
                             "(resume when work restarts)"
      and state["steps"][0] == {"step": "resume", "text": "waiting for the user", "at": state["paused"]["at"]}
      and state["ready_for_gate"] is False, (state["pending"], state["steps"]))
check("while paused, paused is {text, at} in the JSON",
      sorted(state["paused"]) == ["at", "text"] and state["paused"]["text"] == "waiting for the user", state["paused"])
check("while paused, status --check exits 1", run("status", "--check", ledger=PAUSE).returncode == 1)
check("the claim stays held through the pause", state["in_flight"] == ["P1"], state["in_flight"])
subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", "work done while paused"], cwd=repo, check=True,
               capture_output=True)
state = status(PAUSE)
check("a commit on the delivery branch during the pause shows in the paused line, asking to resume and record it",
      "1 commit on the delivery branch since the pause, none recorded" in state["pending"][0]
      and "resume" in state["pending"][0] and sorted(state["paused"]) == ["at", "text"], state["pending"])
r = run("note", "--text", "did a fix", ledger=PAUSE)
check("a note while paused is written and reminds to resume when work restarted",
      r.returncode == 0 and "noted" in r.stdout and "paused" in r.stdout and "resume" in r.stdout, r.stdout)
r = run("resume", ledger=PAUSE)
tip = git(pause_tree, "rev-parse", "HEAD")
check("resume prints resumed and one line per claim in flight, with its worktree and the tip to continue from",
      r.returncode == 0 and r.stdout.splitlines()[0] == "resumed" and tip != origin
      and f"- P1 in {os.path.abspath(pause_tree)} at {tip[:12]}" in r.stdout.splitlines(), (r.stdout, r.stderr))
state = status(PAUSE)
check("status --json gives each claim's tip (the worktree HEAD after the wip commit) and keeps the origin",
      state["claims"][0]["tip"] == tip and state["claims"][0]["origin"] == origin, state["claims"])
check("the pause text stays in the notes after resume, in ledger order, as paused: <text>",
      state["notes"] == ["paused: waiting for the user", "did a fix"]
      and "note: paused: waiting for the user" in run("status", ledger=PAUSE).stdout, state["notes"])
check("after resume, paused is null and the claim is still in flight",
      state["paused"] is None and state["in_flight"] == ["P1"]
      and not any("paused" in item for item in state["pending"]), state)
r = run("resume", ledger=PAUSE)
check("resume when not paused is refused", r.returncode != 0 and "not paused" in r.stderr, r.stderr)
with open(os.path.join(pause_tree, "wip.txt"), "a", encoding="utf-8") as handle:
    handle.write("more\n")
check("pause is refused with a modified tracked file too",
      run("pause", "--text", "x", ledger=PAUSE).returncode != 0)
check("pause before start is refused",
      run("pause", "--text", "x", ledger=".superpowers/none.jsonl").returncode != 0)

OLD = ".superpowers/nohead.jsonl"
with open(os.path.join(repo, OLD), "w", encoding="utf-8", newline="\n") as handle:
    for entry in ({"type": "start", "slug": "old", "base": "abc", "at": "2026-10-01T10:00:00+00:00"},
                  {"type": "claim", "task": "L1", "at": "2026-10-01T10:01:00+00:00"}):
        handle.write(json.dumps(entry) + "\n")
state = status(OLD)
check("a claim written in the old shape still works: no worktree, no origin, head not moved, nothing committed",
      state["in_flight"] == ["L1"] and len(state["claims"]) == 1
      and {key: value for key, value in state["claims"][0].items() if key != "waiting_minutes"}
      == {"task": "L1", "at": "2026-10-01T10:01:00+00:00", "worktree": None, "origin": None, "tip": None,
          "head_moved": False, "committed": False, "partial_report": True}
      and state["claims"][0]["waiting_minutes"] > 0
      and state["paused"] is None and state["full_qa"] is None, state)
check("the old claim's text line has no place suffix, and says how long it has been waiting",
      re.search(r"dev L1 dispatched at 2026-10-01T10:01:00\+00:00, waiting \d+m, no report yet",
                run("status", ledger=OLD).stdout) is not None, run("status", ledger=OLD).stdout)
run("pause", "--text", "stop here", ledger=OLD)
r = run("resume", ledger=OLD)
check("pause and resume work on a claim with no worktree: the line is just the task",
      r.returncode == 0 and "- L1" in r.stdout.splitlines(), r.stdout + r.stderr)

GONE = ".superpowers/gone.jsonl"
run("start", "--slug", "gone", ledger=GONE)
gone_tree = os.path.join(worktrees, "gone")
git(repo, "worktree", "add", "-q", "-b", "gone-branch", gone_tree)
git(gone_tree, "-c", "user.email=t@t.com", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "only here")
only_here = git(gone_tree, "rev-parse", "HEAD")
r = run("claim", "--task", "G1", "--worktree", gone_tree, "--origin", "HEAD", ledger=GONE)
check("claim --origin HEAD is resolved in the worktree: a commit that exists only there",
      r.returncode == 0 and status(GONE)["claims"][0]["origin"] == only_here
      and only_here != git(repo, "rev-parse", "HEAD"), (r.stderr, status(GONE)["claims"]))
shutil.rmtree(gone_tree, onerror=lambda func, path, _: (os.chmod(path, stat.S_IWRITE), func(path)))
r = run("pause", "--text", "folder is gone", ledger=GONE)
state = status(GONE)
check("pause is not refused for a claimed worktree whose folder was removed; its tip is null",
      r.returncode == 0 and state["paused"]["text"] == "folder is gone" and state["claims"][0]["tip"] is None,
      (r.stderr, state["claims"]))
r = run("resume", ledger=GONE)
check("resume prints the claim with its worktree and no tip when the folder is gone",
      f"- G1 in {os.path.abspath(gone_tree)}" in r.stdout.splitlines(), r.stdout)

FULL = ".superpowers/full.jsonl"
run("start", "--slug", "full", ledger=FULL)
add("dev", "DONE", "T1", ledger=FULL)
check("a ledger with no full qa run has full_qa null", status(FULL)["full_qa"] is None)
r = run("add", "--agent", "qa", "--verdict", "PASS", "--after-full", ledger=FULL)
check("--after-full is refused with no full qa before it", r.returncode != 0 and "--full" in r.stderr, r.stderr)
r = run("add", "--agent", "reviewer", "--verdict", "PASS", "--after-full", ledger=FULL)
check("--after-full is refused on the reviewer", r.returncode != 0 and "--after-full" in r.stderr, r.stderr)
check("a ledger with no partial qa has after_full_run null", status(FULL)["after_full_run"] is None)
r = run("add", "--agent", "reviewer", "--verdict", "PASS", "--full", ledger=FULL)
check("--full is refused on the reviewer", r.returncode != 0 and "--full" in r.stderr, r.stderr)
r = run("add", "--agent", "dev", "--task", "T2", "--verdict", "DONE", "--full", ledger=FULL)
check("--full is refused on the dev", r.returncode != 0 and "--full" in r.stderr, r.stderr)
check("refused --full runs write nothing", len(status(FULL)["runs"]) == 1)
FIRST, PLAIN, SECOND = report_file("first.md"), report_file("plain.md"), report_file("second.md")
add("reviewer", "PASS", ledger=FULL)
r = run("add", "--agent", "qa", "--verdict", "PASS", "--full", "--report", FIRST, ledger=FULL)
state = status(FULL)
check("--full on qa is stored on the run and shows as full_qa",
      r.returncode == 0 and state["qa"][0].get("full") is True and state["full_qa"] == state["qa"][0]
      and state["full_qa"]["head"], (r.stderr, state["full_qa"]))
run("add", "--agent", "qa", "--verdict", "PASS", "--report", PLAIN, ledger=FULL)
state = status(FULL)
check("a qa run without --full has no full key and does not replace full_qa",
      "full" not in state["qa"][0] and state["full_qa"]["report"] == FIRST, state["full_qa"])
add("dev", "DONE", "T3", ledger=FULL)
add("reviewer", "PASS", ledger=FULL)
run("add", "--agent", "qa", "--verdict", "PASS", "--full", "--report", SECOND, ledger=FULL)
add("dev", "DONE", "T4", ledger=FULL)
state = status(FULL)
check("full_qa is the latest full qa run across the whole delivery, even from an earlier cycle",
      state["cycle"] > 1 and state["full_qa"]["report"] == SECOND, state["full_qa"])
check("no commit after the full qa: no warning", status(FULL)["after_full_qa"] is None, status(FULL)["after_full_qa"])
r = run("add", "--agent", "qa", "--verdict", "PASS", "--full", "--after-full", ledger=FULL)
check("--full and --after-full together are refused", r.returncode != 0, r.stderr)
r = run("add", "--agent", "qa", "--verdict", "PASS", "--after-full", ledger=FULL)
check("--after-full is refused before the reviewer's PASS on the fix", r.returncode != 0 and "reviewer" in r.stderr,
      r.stderr)
add("reviewer", "PASS", ledger=FULL)
r = run("add", "--agent", "qa", "--verdict", "PASS", "--after-full", ledger=FULL)
state = status(FULL)
check("--after-full after a full qa is stored and shows as after_full_run, full_qa unchanged",
      r.returncode == 0 and state["after_full_run"] and state["after_full_run"].get("after_full") is True
      and state["full_qa"]["report"] == SECOND, (r.stderr, state["after_full_run"]))
with open(os.path.join(repo, "docs-after.md"), "w", encoding="utf-8", newline="\n") as handle:
    handle.write("a doc fixed after the final qa\n")
os.makedirs(os.path.join(repo, "docs", "modulos"), exist_ok=True)
with open(os.path.join(repo, "docs", "modulos", "01-after.md"), "w", encoding="utf-8", newline="\n") as handle:
    handle.write("a module doc after the final qa: the gate does not ask for the full qa over it\n")
subprocess.run(["git", "add", "docs-after.md", "docs"], cwd=repo, check=True, capture_output=True)
subprocess.run(["git", "commit", "-q", "-m", "docs after the full qa"], cwd=repo, check=True, capture_output=True)
state, text = status(FULL), run("status", ledger=FULL).stdout
check("a commit after the full qa is named before the gate, which would ask for the full qa again",
      state["after_full_qa"] == ["docs-after.md"] and "docs-after.md" in text and "defer" in text,
      (state["after_full_qa"], text))

def stamp(hours):
    return (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=hours)).isoformat(timespec="seconds")


def window(percent, hours=2):
    return {"percent": percent, "resets_at": stamp(hours)}


def usage_case(name, windows=None, local=None, raw=None, extra=None, close=False):
    """A ledger in its own folder (repo/u/<name>/.superpowers) so usage.json never leaks into the other cases."""
    root = os.path.join(repo, "u", name)
    os.makedirs(os.path.join(root, ".superpowers"), exist_ok=True)
    if windows is not None or raw is not None:
        with open(os.path.join(root, ".superpowers", "usage.json"), "w", encoding="utf-8") as handle:
            handle.write(raw if raw is not None else json.dumps({"at": stamp(0), "windows": windows, **(extra or {})}))
    if local is not None:
        with open(os.path.join(root, "CLAUDE.local.md"), "w", encoding="utf-8") as handle:
            handle.write(local)
    ledger = f"u/{name}/.superpowers/ledger.jsonl"
    run("start", "--slug", name, ledger=ledger)
    add("dev", "DONE", "T1", ledger=ledger)
    if close:
        add("reviewer", "PASS", ledger=ledger)
        add("qa", "PASS", ledger=ledger)
    return ledger


def advice(name, windows=None, **kwargs):
    return status(usage_case(name, windows, **kwargs))["usage"]


def lines_of(ledger):
    with open(os.path.join(repo, ledger), encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def local(economy=None, five=None, week=None, always=None):
    rows = [("Economia a partir de quanto uso, em %", economy),
            ("Pausa a partir de quanto uso da janela de 5 horas, em %", five),
            ("Pausa a partir de quanto uso da semana, em %", week), ("Sempre econômico", always)]
    return "# Local\n" + "".join(f"- {label}: `{value}`\n" for label, value in rows if value is not None)


ledger = usage_case("none", close=True)
state = status(ledger)
check("no usage.json and no Sempre econômico: usage is null and the cycle is unchanged",
      state["usage"] is None and state["ready_for_gate"] is True and "usage" not in lines_of(ledger)[1],
      state.get("usage"))
check("no usage.json: the text has no usage line", "usage:" not in run("status", ledger=ledger).stdout)
# two accounts in one project: each session's mod writes usage-<session id>.json, and ledger.py reads its own
ledger = usage_case("own-session", {"seven_day": window(8, 100)})
with open(os.path.join(repo, "u", "own-session", ".superpowers", "usage-s-own.json"), "w", encoding="utf-8") as handle:
    handle.write(json.dumps({"at": stamp(0), "windows": {"seven_day": window(55, 100)}}))
own = subprocess.run([sys.executable, LEDGER, "--ledger", ledger, "status"], cwd=repo, capture_output=True, text=True,
                     encoding="utf-8", env={**os.environ, "CLAUDE_CODE_SESSION_ID": "s-own"}).stdout
alone = subprocess.run([sys.executable, LEDGER, "--ledger", ledger, "status"], cwd=repo, capture_output=True,
                       text=True, encoding="utf-8", env={**os.environ, "CLAUDE_CODE_SESSION_ID": "s-new"}).stdout
check("status reads the usage of its own session's file, else usage.json (older mods, a session with none yet)",
      "week 55%" in own and "week 8%" in alone, (own, alone))

got = advice("low", {"five_hour": window(59), "seven_day": window(59)})
check("under every default threshold: windows as read, no economy, no wait",
      got["economy"] is None and got["wait"] is None and got["windows"]["five_hour"]["percent"] == 59
      and set(got["windows"]["seven_day"]) == {"percent", "resets_at"}, got)
got = advice("e5", {"five_hour": window(60)})
check("economy by the 5-hour window at the default 60", got["economy"] == "five_hour at 60%" and got["wait"] is None, got)
got = advice("e7", {"five_hour": window(10), "seven_day": window(61.5, 48)})
check("economy by the weekly window", got["economy"] == "seven_day at 61%", got)
got = advice("w5", {"five_hour": window(84.9)})
check("the 5-hour pause starts at 85, not before", got["wait"] is None, got)
got = advice("w5b", {"five_hour": window(85)})
wait = got["wait"]
check("wait for the 5-hour window at 85", {k: wait[k] for k in ("window", "percent", "margin", "resets_at")} == {
    "window": "five_hour", "percent": 85, "margin": 0, "resets_at": got["windows"]["five_hour"]["resets_at"]}, got)
got = advice("w7", {"five_hour": window(10), "seven_day": window(95, 48)})
check("wait for the week at 95", got["wait"] and got["wait"]["window"] == "seven_day", got)
got = advice("both", {"five_hour": window(90, 4), "seven_day": window(96, 30)})
check("both over the pause: the one that resets later", got["wait"]["window"] == "seven_day", got)
got = advice("both2", {"five_hour": window(90, 6), "seven_day": window(96, 1)})
check("both over the pause: the later reset wins whichever window it is", got["wait"]["window"] == "five_hour", got)

got = advice("past", {"five_hour": window(99, -1), "seven_day": window(10)})
check("a window past its resets_at is ignored", list(got["windows"]) == ["seven_day"] and got["wait"] is None
      and got["economy"] is None, got)
state = status(usage_case("allpast", {"five_hour": window(99, -1)}))
check("every window past: nothing to advise, usage is null", state["usage"] is None, state.get("usage"))
got = advice("missing", {"seven_day": window(70)})
check("either window may be missing", list(got["windows"]) == ["seven_day"] and got["economy"] == "seven_day at 70%", got)
got = advice("extras", {"five_hour": {**window(70), "label": "x"}, "monthly": window(99)}, extra={"version": 3})
check("unknown fields and windows are ignored", list(got["windows"]) == ["five_hour"]
      and set(got["windows"]["five_hour"]) == {"percent", "resets_at"} and got["economy"] == "five_hour at 70%", got)

z = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=2)
got = advice("zform", {"five_hour": {"percent": 90, "resets_at": z.strftime("%Y-%m-%dT%H:%M:%S.123Z")},
                       "spend_limit": {"percent": 99, "resets_at": None}})
check("resets_at as toISOString output (milliseconds and Z) is read; an extra kind is ignored",
      got["wait"] and got["wait"]["window"] == "five_hour" and list(got["windows"]) == ["five_hour"], got)
past = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
check("a Z form in the past is ignored", advice("zpast", {"five_hour": {"percent": 90, "resets_at": past}}) is None)
ledger = usage_case("nullreset", {"five_hour": {"percent": 90, "resets_at": None}, "seven_day": window(10)})
got = status(ledger)["usage"]
text = run("status", ledger=ledger).stdout
check("a null resets_at counts as valid: the window stays and can ask to wait",
      got["windows"]["five_hour"]["resets_at"] is None and got["wait"] == {"window": "five_hour", "percent": 90,
                                                                           "margin": 0, "resets_at": None,
                                                                           "seconds_left": None}, got)
check("the text omits the reset time it does not have",
      re.search(r"^usage: 5h 90%, week 10%$", text, re.M) and "until the window resets" in text, text)
got = advice("nullboth", {"five_hour": {"percent": 90, "resets_at": None}, "seven_day": window(96, 48)})
check("when both are over the pause, a known reset beats an unknown one", got["wait"]["window"] == "seven_day", got)

got = advice("always", {"five_hour": window(5)}, local=local(always="sim"))
check("Sempre econômico turns economy on", got["economy"] == "always (CLAUDE.local.md)", got)
state = status(usage_case("always2", local=local(always="Yes")))
check("Sempre econômico works with no usage.json and shows as an empty usage",
      state["usage"] == {"windows": {}, "economy": "always (CLAUDE.local.md)", "wait": None}, state.get("usage"))
check("Sempre econômico `não` and a placeholder keep it off",
      advice("always3", {"five_hour": window(5)}, local=local(always="não"))["economy"] is None
      and advice("always4", {"five_hour": window(5)}, local=local(always="_(sim ou não)_"))["economy"] is None)

got = advice("custom", {"five_hour": window(40), "seven_day": window(75, 48)},
             local=local(economy=30, five=50, week=70))
check("thresholds come from CLAUDE.local.md",
      got["economy"] == "five_hour at 40%" and got["wait"]["window"] == "seven_day", got)
got = advice("labels", {"five_hour": window(40)}, local="- ECONOMIA A PARTIR DE QUANTO USO, EM %: `30`\n"
                                                         "- pausa a partir de quanto uso da janela de 5 horas, em %: `40`\n")
check("labels match ignoring case and accents", got["economy"] == "five_hour at 40%" and got["wait"] is not None, got)
got = advice("placeholder", {"five_hour": window(70)}, local=local(economy="_(60)_", five="_(85)_"))
check("a placeholder falls back to the defaults", got["economy"] == "five_hour at 70%" and got["wait"] is None, got)
got = advice("placeholder2", {"five_hour": window(40)},
             local="- Economia a partir de quanto uso, em %: _(padrão 60: escreva `30` para economizar antes)_\n"
                   "- Pausa a partir de quanto uso da janela de 5 horas, em %: _(padrão 85: `20`)_\n"
                   "- Sempre econômico: _(sim, entre crases, numa conta Pro, ...; padrão não: `sim`)_\n")
check("a placeholder with a backtick inside is still a placeholder: defaults apply",
      got["economy"] is None and got["wait"] is None, got)
for number, bad in enumerate(("0", "101", "-5", "abc", "")):
    got = advice(f"bad{number}", {"five_hour": window(50), "seven_day": window(50)},
                 local=local(economy=bad, five=bad, week=bad))
    check(f"an invalid threshold ({bad!r}) falls back to the defaults",
          got["economy"] is None and got["wait"] is None, got)
got = advice("edge", {"five_hour": window(99)}, local=local(five=100))
check("100 is a valid threshold", got["wait"] is None, got)

ledger = usage_case("broken", raw="{not json")
r = run("status", ledger=ledger)
check("broken usage.json does not stop status and the text says it once",
      r.returncode == 0 and r.stdout.count("usage.json unreadable") == 1 and "ready for gate" in r.stdout
      and status(ledger)["usage"] is None, (r.stderr, r.stdout))
check("broken usage.json does not stop add", add("reviewer", "PASS", ledger=ledger).returncode == 0
      and "usage" not in lines_of(ledger)[-1])
ledger = usage_case("shape", raw=json.dumps({"windows": {"five_hour": "high", "seven_day": {"percent": "x"}}}))
check("a window of the wrong shape is ignored without a traceback",
      run("status", ledger=ledger).returncode == 0 and status(ledger)["usage"] is None)

text = run("status", ledger=usage_case("text", {"five_hour": window(52.5), "seven_day": window(41, 48)})).stdout
fiveh = [row for row in text.splitlines() if row.startswith("usage: 5h")]
check("text: one usage line with both windows", len(fiveh) == 1 and re.fullmatch(
    r"usage: 5h 52% \(resets \d\d:\d\dZ\), week 41%", fiveh[0]) and "usage: economy" not in text
      and "usage: wait" not in text, text)
text = run("status", ledger=usage_case("text2", {"five_hour": window(90), "seven_day": window(65, 48)})).stdout
check("text: economy and wait lines", "usage: economy (five_hour at 90%): reviewer on sonnet, one copy at a time" in text
      and re.search(r"usage: wait \(five_hour at 90%\): dispatch nothing new; pause at the next safe point until "
                    r"\d{4}-\d\d-\d\dT", text), text)

clean = status(usage_case("ref", close=True))
waiting = status(usage_case("ref2", {"five_hour": window(99), "seven_day": window(99, 48)}, close=True))
check("wait does not change the gate: ready_for_gate, pending and steps stay",
      waiting["usage"]["wait"] is not None and waiting["ready_for_gate"] is True
      and waiting["pending"] == clean["pending"] and waiting["steps"] == clean["steps"], waiting["usage"])
check("status --check ignores wait on a closed cycle",
      run("status", "--check", ledger="u/ref2/.superpowers/ledger.jsonl").returncode == 0)
open_cycle = usage_case("ref3", {"five_hour": window(99)})
check("an open cycle stays pending the same way with a wait",
      status(open_cycle)["pending"] == ["reviewer has not reviewed the latest changes", "qa has not run on the cycle's tasks"]
      and run("status", "--check", ledger=open_cycle).returncode == 1)

ledger = usage_case("snap", {"five_hour": window(82.5), "seven_day": window(41, 48), "monthly": window(1)})
check("add stores the snapshot of the valid windows", lines_of(ledger)[1]["usage"] == {"five_hour": 82.5, "seven_day": 41},
      lines_of(ledger))
ledger = usage_case("snap2", {"five_hour": window(82.5, -1), "seven_day": window(41, 48)})
check("the snapshot leaves out a window past its reset", lines_of(ledger)[1]["usage"] == {"seven_day": 41}, lines_of(ledger))
check("add with no usage.json stores no usage key",
      all("usage" not in entry for entry in lines_of(usage_case("snap3"))))

deep = os.path.join(repo, "u", "custom", "deep")
os.makedirs(deep, exist_ok=True)
with open(os.path.join(deep, "usage.json"), "w", encoding="utf-8") as handle:
    json.dump({"windows": {"five_hour": window(90)}}, handle)
with open(os.path.join(repo, "u", "custom", "usage.json"), "w", encoding="utf-8") as handle:
    json.dump({"windows": {"five_hour": window(10)}}, handle)
with open(os.path.join(repo, "u", "custom", "CLAUDE.local.md"), "w", encoding="utf-8") as handle:
    handle.write(local(five=95))
ledger = "u/custom/deep/ledger.jsonl"
run("start", "--slug", "custom", ledger=ledger)
got = status(ledger)["usage"]
check("--ledger at a custom path reads usage.json from that folder and CLAUDE.local.md from its parent",
      got["windows"]["five_hour"]["percent"] == 90 and got["wait"] is None and got["economy"] == "five_hour at 90%", got)

def set_usage(name, percent, hours=2, seven=None):
    windows = {"five_hour": window(percent, hours)}
    if seven is not None:
        windows["seven_day"] = window(seven, 48)
    with open(os.path.join(repo, "u", name, ".superpowers", "usage.json"), "w", encoding="utf-8") as handle:
        json.dump({"windows": windows}, handle)


def margin_case(name, percents, final, hours=2, seven=None):
    """The first percent is the usage_case snapshot; each further one is a run added at that usage; final is what the mod shows last."""
    ledger = usage_case(name, {"five_hour": window(percents[0])})
    for index, percent in enumerate(percents[1:]):
        set_usage(name, percent)
        add("reviewer" if index % 2 == 0 else "qa", "PASS", ledger=ledger)
    set_usage(name, final, hours, seven)
    return status(ledger)


state = margin_case("mg1", [50, 60, 30, 34], 78)
check("margin is the largest positive delta between snapshots; a reset in between is skipped",
      state["usage"]["wait"] and state["usage"]["wait"]["margin"] == 10, state["usage"])
text = run("status", ledger="u/mg1/.superpowers/ledger.jsonl").stdout
check("wait by margin below the threshold: 78% + 10% >= 85%, and the text says it",
      "usage: wait (five_hour at 78% + 10% per run):" in text, text)
state = margin_case("mg2", [50, 60, 30, 34], 70)
check("no wait when percent + margin stays under the threshold", state["usage"]["wait"] is None, state["usage"])
state = margin_case("mg3", [10], 84)
check("no deltas means margin 0: 84% under 85% is no wait", state["usage"]["wait"] is None, state["usage"])
state = margin_case("mg4", [10], 90)
check("no deltas: wait at the threshold carries margin 0 and the old text",
      state["usage"]["wait"]["margin"] == 0
      and "usage: wait (five_hour at 90%):" in run("status", ledger="u/mg4/.superpowers/ledger.jsonl").stdout)
state = margin_case("mg5", [10, 40, 41, 42, 43, 44, 45], 70)
check("margin looks only at the last 5 positive deltas", state["usage"]["wait"] is None, state["usage"])
state = margin_case("mg6", [10, 40, 41, 41, 30, 32, 33], 83)
check("zero and negative deltas are skipped; the last 5 positive deltas are 1, 1, 2, 1 and 30",
      state["usage"]["wait"]["margin"] == 30, state["usage"])

def usage_margins_of(ledger):
    import importlib.util
    spec = importlib.util.spec_from_file_location("ledger_margins", LEDGER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.usage_margins(module.read(os.path.join(repo, ledger)))


ledger = usage_case("acct", {"seven_day": window(53, 90)})
for percent, hours in ((53, 90), (8, 150), (8, 150), (55, 90)):  # another account's session wrote usage.json between
    with open(os.path.join(repo, "u", "acct", ".superpowers", "usage.json"), "w", encoding="utf-8") as handle:
        json.dump({"windows": {"seven_day": window(percent, hours)}}, handle)
    add("reviewer", "PASS", ledger=ledger)
state = status(ledger)
check("a jump between snapshots of two windows (another account's usage.json in between) is no per-run margin: "
      "53 to 55 of the same window is", state["usage"]["wait"] is None and usage_margins_of(ledger) == {"seven_day": 2},
      (state["usage"], usage_margins_of(ledger)))

state = margin_case("sl1", [10], 90, hours=2.2)
wait = state["usage"]["wait"]
text = run("status", ledger="u/sl1/.superpowers/ledger.jsonl").stdout
check("seconds_left is in the wait JSON, from now", isinstance(wait.get("seconds_left"), int)
      and 7800 < wait["seconds_left"] <= 7920, wait)
check("the wait text ends with the reset and the time left", re.search(r"until \d{4}-\d\d-\d\dT\S+ \(in 2h1\dm\)$", text, re.M),
      text)
ledger = usage_case("sl2", {"five_hour": {"percent": 90, "resets_at": None}})
check("an unknown reset has no seconds_left and no (in ...)",
      status(ledger)["usage"]["wait"]["seconds_left"] is None
      and "until the window resets" in run("status", ledger=ledger).stdout
      and "(in " not in run("status", ledger=ledger).stdout)

import importlib.util, threading, time
spec = importlib.util.spec_from_file_location("ledger_under_test", LEDGER)
ledger_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ledger_module)
retry_root = os.path.join(repo, "u", "retry", ".superpowers")
os.makedirs(retry_root, exist_ok=True)
usage_path = os.path.join(retry_root, "usage.json")
with open(usage_path, "w", encoding="utf-8") as handle:
    handle.write('{"windows": {"five_hour": {"perc')


def finish_write():
    time.sleep(0.08)
    with open(usage_path, "w", encoding="utf-8") as handle:
        json.dump({"windows": {"five_hour": window(40)}}, handle)


thread = threading.Thread(target=finish_write)
thread.start()
got, unreadable = ledger_module.usage_windows(os.path.join(retry_root, "ledger.jsonl"))
thread.join()
check("a file that becomes valid during the retry is read", not unreadable and got["five_hour"]["percent"] == 40,
      (got, unreadable))
with open(usage_path, "w", encoding="utf-8") as handle:
    handle.write("{broken")
check("a file still broken after the retry is unreadable",
      ledger_module.usage_windows(os.path.join(retry_root, "ledger.jsonl")) == ({}, True))

main_super = os.path.join(repo, ".superpowers")
main_local = os.path.join(repo, "CLAUDE.local.md")
recorded = open(os.path.join(main_super, "usage.json"), encoding="utf-8").read()
with open(os.path.join(main_super, "usage.json"), "w", encoding="utf-8") as handle:
    json.dump({"windows": {"five_hour": window(90)}}, handle)
with open(main_local, "w", encoding="utf-8") as handle:
    handle.write(local(five=95))
try:
    got = json.loads(run("status", "--json", cwd=task_tree).stdout)["usage"]
finally:
    with open(os.path.join(main_super, "usage.json"), "w", encoding="utf-8") as handle:
        handle.write(recorded)
    os.remove(main_local)
check("from a task worktree, the default ledger reads the main worktree's usage.json and CLAUDE.local.md",
      got and got["windows"]["five_hour"]["percent"] == 90 and got["wait"] is None
      and got["economy"] == "five_hour at 90%", got)

# capacity: the measure, the CLAUDE.local.md lines and the decision
capacity_root = tempfile.mkdtemp(prefix="capacity_")
atexit.register(shutil.rmtree, capacity_root, True)
capacity_count = [0]


def parallel(peak=None, floor=None, heavy=None):
    rows = [("Quanto uma cópia ocupa no pico, com a preparação e a verificação", peak),
            ("Memória livre mínima para despachar uma cópia ou um `qa`", floor),
            ("Com o usuário usando a máquina", heavy)]
    return "# Local\n\n## Execução em paralelo\n\n" + "".join(f"- {k}: {v}\n" for k, v in rows if v is not None)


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
run("approve", "--until", "9.9.9", "--conditions", "gate READY", ledger=SENS)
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
skip_claude(True)
FINAL = os.path.join(skip_dir, ".superpowers", "final.jsonl")
run("start", "--slug", "final", ledger=FINAL, cwd=skip_dir)
run("add", "--agent", "dev", "--task", "T1", "--verdict", "DONE", "--interface-skipped", ledger=FINAL)
add("reviewer", "PASS", ledger=FINAL)
add("qa", "PASS", ledger=FINAL)
state = status(FINAL)
check("with Interface no qa final, no cycle asks for an interface run: the final full qa runs it",
      state["ready_for_gate"] is True, state["pending"])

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

print("ALL PASS" if all(results) else "SOME FAILED", f"({sum(results)}/{len(results)})")
sys.exit(0 if all(results) else 1)
