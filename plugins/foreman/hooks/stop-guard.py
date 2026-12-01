#!/usr/bin/env python3
"""Stop hook (see hooks.json): the manager's turn does not end while the delivery has work ready to dispatch.

The premise "no agent left idle" (the plugin's CLAUDE.md): a turn ends only waiting on the user, after dispatching what
could already run. When the session's folder has a delivery ledger, this runs `ledger.py status --json` (8 s at most)
and blocks the stop (exit 2, the reason on stderr, which Claude Code hands back to the model) when settings.idle names
tasks ready and not dispatched, the delivery is not paused, no step asks the user and the account usage does not say
to wait. With stop_hook_active (the turn already went on from this hook) it never blocks: one nudge per stop, so a
manager with a reason to stop is not held. The ledger names no manager session, so any session in the folder gets the
nudge, worded for both. Only the session folder's own ledger counts (a subfolder or a worktree with none is never
nudged). No ledger, a failing or slow ledger.py, or a broken payload: the turn ends."""
import json
import os
import subprocess
import sys

LEDGER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "skills", "manager", "ledger.py")


def reason(payload):
    if payload.get("stop_hook_active"):
        return None
    project = payload.get("cwd") or os.getcwd()
    if not os.path.isfile(os.path.join(project, ".superpowers", "ledger.jsonl")):
        return None
    env = {**os.environ, "CLAUDE_CODE_SESSION_ID": payload.get("session_id") or ""}  # this session's usage file
    done = subprocess.run([sys.executable, LEDGER, "status", "--json"], cwd=project, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=8, env=env)
    report = json.loads(done.stdout) if done.returncode == 0 else {}
    idle = (report.get("settings") or {}).get("idle") or []
    if not idle or report.get("paused") or (report.get("usage") or {}).get("wait"):
        return None
    if any(step.get("step") == "ask" for step in report.get("steps") or []):
        return None
    return (f"ready to dispatch: {', '.join(idle)} (dependencies in, nothing in flight touching them). If this "
            "session runs the delivery, dispatch them before ending the turn, which ends only waiting on the user "
            "(ledger.py status); if it does not, or the user asked to stop, end the turn.")


if __name__ == "__main__":
    try:
        why = reason(json.load(sys.stdin))
    except Exception:
        why = None
    if why:
        sys.stderr.reconfigure(encoding="utf-8")
        print(why, file=sys.stderr)
        sys.exit(2)
