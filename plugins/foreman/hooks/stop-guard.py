#!/usr/bin/env python3
"""Stop hook (see hooks.json): the manager's turn does not end while the delivery has work ready to dispatch, nor with a
dev in flight and nothing set to wake the session.

The premise "no agent left idle" (the plugin's CLAUDE.md): a turn ends only waiting on the user, after dispatching what
could already run. When the session's folder has a delivery ledger, this runs `ledger.py status --json` (8 s at most)
and blocks the stop (exit 2, the reasons on stderr, which Claude Code hands back to the model) unless the delivery is
paused, a step asks the user or the account usage says to wait, when:
- settings.idle names tasks ready and not dispatched;
- the cycle's steps ask for the reviewer or the qa, with no dev or fix due before them, and the session's transcript
  (transcript_path, its last 32 MB) shows no Agent or Task call of that agent, nor any SendMessage, after that agent's
  own latest run in the ledger (less a minute: a call in the same message as an add is stamped before it): the ledger
  records no dispatch of them, so a manager that read only the last line of an add ends the turn with the step undone.
  No transcript to read, the night over, or a run that no longer fits the night: this check is skipped;
- a dev is in flight (in_flight), the delivery is not integrated and the ledger has no tick of the last 35 minutes
  (two beats of the 15-minute job, which fires only between turns): the heartbeat job of the manager's SKILL.md is
  missing, in any mode, and a dev that goes silent would leave the delivery idle until the user asks. A claim nobody
  released nudges every stop until its release.
With stop_hook_active (the turn already went on from this hook) it never blocks: one nudge per stop, so a
manager with a reason to stop is not held. The ledger names no manager session, so any session in the folder gets the
nudge, worded for both. Only the session folder's own ledger counts (a subfolder or a worktree with none is never
nudged). No ledger, a failing or slow ledger.py, or a broken payload: the turn ends."""
import datetime
import json
import os
import subprocess
import sys

LEDGER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "skills", "manager", "ledger.py")


TICK_MINUTES = 35
TAIL = 32 * 1024 * 1024
SLACK = datetime.timedelta(seconds=60)


def rows(path, tail=None):
    """The JSON objects of a .jsonl file (its last `tail` bytes when given), unreadable lines left out."""
    found = []
    try:
        with open(path, "rb") as handle:
            if tail:
                handle.seek(max(0, os.path.getsize(path) - tail))
            for line in handle.read().decode("utf-8", errors="replace").splitlines():
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if isinstance(row, dict):
                    found.append(row)
    except OSError:
        return None
    return found


def moment(text):
    try:
        at = datetime.datetime.fromisoformat(text.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        return None
    return at if at.tzinfo else at.replace(tzinfo=datetime.timezone.utc)


def undispatched(report, entries, transcript):
    """The reviewer and qa steps no call of this session's transcript dispatched after that agent's latest run."""
    kinds = [step.get("step") for step in report.get("steps") or []]
    night = report.get("night") or {}
    wanted = [kind for kind in ("reviewer", "qa") if kind in kinds and (night.get("fits") or {}).get(kind) is not False]
    calls = rows(transcript, TAIL) if transcript else None
    if not wanted or calls is None or night.get("over") or any(kind in ("dev", "fix", "stop") for kind in kinds):
        return []
    since = {}
    for entry in entries:
        if entry.get("type") == "run" and entry.get("agent") in wanted and moment(entry.get("at")):
            since[entry["agent"]] = moment(entry["at"]) - SLACK
    sent = set()
    for row in calls:
        at = moment(row.get("timestamp"))
        message = row.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        if row.get("type") != "assistant" or not isinstance(content, list):
            continue
        for block in content:
            if not isinstance(block, dict) or block.get("type") != "tool_use":
                continue
            if block.get("name") == "SendMessage":
                sent.update(kind for kind in wanted if not since.get(kind) or (at and at >= since[kind]))
            elif block.get("name") in ("Agent", "Task") and isinstance(block.get("input"), dict):
                kind = str(block["input"].get("subagent_type") or "").rpartition(":")[2]
                if not since.get(kind) or (at and at >= since[kind]):
                    sent.add(kind)
    return [kind for kind in wanted if kind not in sent]


def reason(payload):
    if payload.get("stop_hook_active"):
        return None
    project = payload.get("cwd") or os.getcwd()
    ledger = os.path.join(project, ".superpowers", "ledger.jsonl")
    if not os.path.isfile(ledger):
        return None
    env = {**os.environ, "CLAUDE_CODE_SESSION_ID": payload.get("session_id") or ""}  # this session's usage file
    done = subprocess.run([sys.executable, LEDGER, "status", "--json"], cwd=project, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=8, env=env)
    report = json.loads(done.stdout) if done.returncode == 0 else {}
    steps = report.get("steps") or []
    if not report or report.get("paused") or (report.get("usage") or {}).get("wait"):
        return None
    if any(step.get("step") == "ask" for step in steps):
        return None
    entries = rows(ledger) or []
    why = []
    idle = (report.get("settings") or {}).get("idle") or []
    if idle:
        why.append(f"ready to dispatch: {', '.join(idle)} (dependencies in, nothing in flight touching them)")
    missing = undispatched(report, entries, payload.get("transcript_path"))
    if missing:
        why.append(f"the cycle waits for {' and '.join(missing)}, and this session dispatched none since its latest "
                   "run (ledger.py status gives the step; when capacity holds it, say so and end the turn)")
    flying = list(report.get("in_flight") or [])
    ticks = [moment(entry.get("at")) for entry in entries if entry.get("type") == "tick"]
    recent = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=TICK_MINUTES)
    if flying and not report.get("integrated") and not any(tick and tick > recent for tick in ticks):
        why.append(f"dev {', '.join(flying)} in flight and no heartbeat tick in {TICK_MINUTES} minutes, so nothing "
                   "wakes this session if it goes silent: check the heartbeat job (CronList), create it when missing "
                   "(CronCreate, as the manager's SKILL.md says), and run ledger.py status --tick")
    if not why:
        return None
    return ("; ".join(why) + ". If this session runs the delivery, dispatch them before ending the turn, which ends "
            "only waiting on the user (ledger.py status); if it does not, or the user asked to stop, end the turn.")


if __name__ == "__main__":
    try:
        why = reason(json.load(sys.stdin))
    except Exception:
        why = None
    if why:
        sys.stderr.reconfigure(encoding="utf-8")
        print(why, file=sys.stderr)
        sys.exit(2)
