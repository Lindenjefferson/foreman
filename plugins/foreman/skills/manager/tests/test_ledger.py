# the ledger itself: start, add, cycles, claims, measures and reports, and the account usage; ledger_testlib.py has what every file shares.
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ledger_testlib import *  # noqa: E402,F403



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


def at(seconds, message, kind="assistant"):
    moment = (now + datetime.timedelta(seconds=seconds - 9000)).isoformat().replace("+00:00", "Z")
    return {"type": kind, "timestamp": moment, "message": message}


def handback(text):
    return {"role": "assistant", "content": [{"type": "tool_use", "name": "SubagentHandback", "input": {"message": text}}]}


delivered = {"role": "user", "content": [{"type": "tool_result", "content": "Report delivered to your caller."}]}
with open(os.path.join(transcripts, "agent-w1x2y3.jsonl"), "w", encoding="utf-8") as handle:
    for line in (at(0, {"role": "user", "content": "go"}, "user"), at(240, handback("part 1")),
                 at(240, delivered, "user"), at(3000, None, "attachment"), at(7440, {"role": "user", "content": "continue"}, "user"),
                 at(7560, {"role": "assistant", "content": [{"type": "text", "text": "waiting"}],
                           "stop_reason": "end_turn"}),
                 at(8000, {"role": "user", "content": "finish"}, "user"), at(8180, handback("DONE")),
                 at(8180, delivered, "user")):
        handle.write(json.dumps(line) + "\n")
r = run("add", "--agent", "dev", "--task", "T5", "--verdict", "DONE", "--from-agent", "w1x2y3", ledger=REPORTS)
check("an agent resumed with no run added in between is measured by its work, never by the waits after a delivered "
      "report or an ended turn", r.returncode == 0 and last_run(REPORTS).get("seconds") == 540,
      (r.stderr, last_run(REPORTS)))
own = {"role": "user", "content": "[SYSTEM NOTIFICATION - NOT USER INPUT]\nbackground-task event"}
with open(os.path.join(transcripts, "agent-w4x5y6.jsonl"), "w", encoding="utf-8") as handle:
    for line in (at(0, {"role": "user", "content": "go"}, "user"),
                 at(60, {"role": "assistant", "content": [{"type": "text", "text": "suite"}], "stop_reason": "end_turn"}),
                 at(480, own, "user"), at(500, {"role": "assistant", "content": [{"type": "text", "text": "late"}]}),
                 at(400, {"role": "assistant", "content": [{"type": "text", "text": "written late"}]}),
                 at(520, handback("part")), at(520, delivered, "user"),
                 at(530, {"role": "assistant", "content": [{"type": "text", "text": "one more"}]})):
        handle.write(json.dumps(line) + "\n")
r = run("add", "--agent", "dev", "--task", "T4", "--verdict", "BLOCKED", "--from-agent", "w4x5y6", ledger=REPORTS)
check("a turn ended waiting for the agent's own background task still counts, as does an agent that goes on by "
      "itself after a report, and a line written late counts once", r.returncode == 0
      and last_run(REPORTS).get("seconds") == 530, (r.stderr, last_run(REPORTS)))
with open(os.path.join(transcripts, "agent-w4x5y6.jsonl"), "a", encoding="utf-8") as handle:
    for line in (at(530, handback("again")), at(531, delivered, "user"), at(3000, None, "attachment"),
                 at(7440, {"role": "user", "content": "finish"}, "user"), at(7500, handback("DONE"))):
        handle.write(json.dumps(line) + "\n")
r = run("add", "--agent", "dev", "--task", "T4", "--verdict", "DONE", "--from-agent", "w4x5y6", ledger=REPORTS)
check("a resumed run starts at the coordinator's message, not at a line with no message during the wait",
      r.returncode == 0 and last_run(REPORTS).get("seconds") == 60, (r.stderr, last_run(REPORTS)))
with open(os.path.join(transcripts, "agent-z1z2z3.jsonl"), "w", encoding="utf-8") as handle:
    for line in (at(0, None, "attachment"), at(5, None, "api-request"), at(8000, {"role": "user", "content": "go"}, "user"),
                 at(8100, None, "api-request"), at(8300, handback("DONE")), at(8300, delivered, "user")):
        handle.write(json.dumps(line) + "\n")
r = run("add", "--agent", "dev", "--task", "T8", "--verdict", "DONE", "--from-agent", "z1z2z3", ledger=REPORTS)
check("a new agent is measured from its first message, not from the lines with no message stamped when the "
      "coordinator's session began", r.returncode == 0 and last_run(REPORTS).get("seconds") == 300,
      (r.stderr, last_run(REPORTS)))
with open(os.path.join(transcripts, "agent-z4z5z6.jsonl"), "w", encoding="utf-8") as handle:
    for line in (at(8000, {"role": "user", "content": "go"}, "user"),
                 at(8100, {"role": "assistant", "content": [{"type": "text", "text": "cut"}]}),
                 at(0, None, "attachment"), at(8200, {"role": "user", "content": "go on"}, "user"),
                 at(8300, handback("DONE")), at(8300, delivered, "user")):
        handle.write(json.dumps(line) + "\n")
r = run("add", "--agent", "dev", "--task", "T9", "--verdict", "DONE", "--from-agent", "z4z5z6", ledger=REPORTS)
check("a line with no message stamped before the agent's latest line never pulls its measure back (an interrupted "
      "agent resumed with the session's attachment)", r.returncode == 0 and last_run(REPORTS).get("seconds") == 300,
      (r.stderr, last_run(REPORTS)))
del os.environ["CLAUDE_CONFIG_DIR"]
add("dev", "DONE", "fix-1", ledger=REPORTS)
check("a run without --report has no report key", "report" not in status(REPORTS)["runs"][0]
      and not any("report" in step for step in status(REPORTS)["steps"]), status(REPORTS)["steps"])
for flag in ("--seconds", "--tokens"):
    r = run("add", "--agent", "dev", "--task", "T3", "--verdict", "DONE", flag, "0", ledger=REPORTS)
    check(f"{flag} 0 is refused: leave it out when unmeasured", r.returncode != 0 and "leave it out" in r.stderr, r.stderr)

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

print("ALL PASS" if all(results) else "SOME FAILED", f"({sum(results)}/{len(results)})")
sys.exit(0 if all(results) else 1)
