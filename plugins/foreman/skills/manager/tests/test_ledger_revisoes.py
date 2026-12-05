# reviews of the spec and the plan, pauses, heads gone and the full qa; ledger_testlib.py has what every file shares.
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ledger_testlib import *  # noqa: E402,F403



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

print("ALL PASS" if all(results) else "SOME FAILED", f"({sum(results)}/{len(results)})")
sys.exit(0 if all(results) else 1)
