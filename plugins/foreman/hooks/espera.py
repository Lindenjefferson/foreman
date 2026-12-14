#!/usr/bin/env python3
"""Wait marker hook (see hooks.json): tells the hub's session watch (`hub.py vigiar`) that this session waits for the
owner, and when it no longer does.

One file per wait in FOREMAN_ESPERA (default ~/.foreman/espera), written atomically:
<session_id>.<id>.json = {"sessao", "cwd", "tipo", "texto", "em"}, "em" UTC ISO to the second (FOREMAN_ESPERA_AGORA
fixes it in tests), "texto" one line of at most 300 characters. pasta() names the folder; hub.py imports it.
- PreToolUse of AskUserQuestion or ExitPlanMode: tipo "pergunta", id the tool_use_id; the text from the first
  question, or from the plan.
- PermissionRequest: tipo "permissao", id perm-<12 hex of sha1 of the tool name and its input> (the event carries no
  tool_use_id); the text names the tool and its command, path or input, and "ferramenta" and "alvo" (the input's
  command, file_path, path or url, else "") let andamento.js find the marker when that call returns.
- Stop: tipo "vez", id "vez", unless stop_hook_active (a Stop hook kept the turn going) or a SendMessage call since
  the turn's last prompt in the transcript (its last 64 KB; that answer went to the hub already): then the session's
  vez marker is removed instead. The text is last_assistant_message, else the turn's last text block. hub.py leaves
  a vez out while the project's delivery runs (there the owner's wait is the ledger's ask step).
- A PermissionRequest of AskUserQuestion or ExitPlanMode writes nothing: their question marker covers it.
- UserPromptSubmit and SessionEnd: remove every marker of the session. The andamento.js mod removes the marker of a
  tool call once it returns, in process (a hook per tool call would cost a process each).
session_id and the id match [A-Za-z0-9._-]{1,100}, else nothing is written or removed. The hook never blocks and never
prints: any failure exits 0; a write or removal a reader holds on Windows is retried a few times. A write or removal a reader holds on Windows is retried a few times."""
import datetime
import glob
import hashlib
import json
import os
import re
import sys
import tempfile
import time

SAFE = re.compile(r"[A-Za-z0-9._-]{1,100}")
QUESTIONS = ("AskUserQuestion", "ExitPlanMode")
TAIL = 64 * 1024
CAP = 300
RETRIES = 8
TARGETS = ("command", "file_path", "path", "url")  # the input key a permission marker is matched by; andamento.js too


def pasta():
    return os.environ.get("FOREMAN_ESPERA") or os.path.join(os.path.expanduser("~"), ".foreman", "espera")


def agora():
    fixed = os.environ.get("FOREMAN_ESPERA_AGORA")
    if fixed:
        return fixed
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def line(text):
    return " ".join(str(text or "").split())[:CAP]


def turn_blocks(path):
    """The content blocks of the assistant messages since the last prompt that was not only tool results, in order,
    from the transcript's last TAIL bytes."""
    blocks = []
    try:
        with open(path, "rb") as handle:
            handle.seek(0, os.SEEK_END)
            handle.seek(max(0, handle.tell() - TAIL))
            data = handle.read().decode("utf-8", errors="replace")
    except (OSError, TypeError, ValueError):
        return blocks
    for raw in data.splitlines():
        try:
            row = json.loads(raw)
        except ValueError:
            continue
        if not isinstance(row, dict) or row.get("isSidechain"):
            continue
        content = (row.get("message") or {}).get("content")
        if row.get("type") == "user" and (isinstance(content, str) or isinstance(content, list) and any(
                isinstance(block, dict) and block.get("type") != "tool_result" for block in content)):
            blocks = []  # a prompt starts the turn
        elif row.get("type") == "assistant" and isinstance(content, list):
            blocks.extend(block for block in content if isinstance(block, dict))
    return blocks


def write(sessao, ident, payload, tipo, texto, extra=None):
    folder = pasta()
    os.makedirs(folder, exist_ok=True)
    data = {"sessao": sessao, "cwd": str(payload.get("cwd") or ""), "tipo": tipo, "texto": line(texto), "em": agora(),
            **(extra or {})}
    handle, temp = tempfile.mkstemp(dir=folder, prefix=".espera-", suffix=".tmp")
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as out:
            json.dump(data, out, ensure_ascii=False)
        retried(lambda: os.replace(temp, os.path.join(folder, f"{sessao}.{ident}.json")))
    except BaseException:
        if os.path.exists(temp):
            os.remove(temp)
        raise


def retried(action):
    """Runs action, again a few times on PermissionError: on Windows a reader (hub.py) holding the file blocks it."""
    for attempt in range(RETRIES):
        try:
            return action()
        except PermissionError:
            if attempt == RETRIES - 1:
                raise
            time.sleep(0.05)


def remove(path):
    try:
        retried(lambda: os.remove(path))
    except FileNotFoundError:
        pass


def clear(sessao):
    for path in glob.glob(os.path.join(glob.escape(pasta()), f"{sessao}.*.json")):
        remove(path)


def question_text(tool, given):
    if tool == "ExitPlanMode":
        return given.get("plan", "")
    asked = given.get("questions") or []
    first = asked[0] if asked and isinstance(asked[0], dict) else {}
    return first.get("question", "")


def permission(payload):
    tool = str(payload.get("tool_name") or "")
    given = payload.get("tool_input") if isinstance(payload.get("tool_input"), dict) else {}
    ident = "perm-" + hashlib.sha1((tool + json.dumps(given, sort_keys=True)).encode("utf-8")).hexdigest()[:12]
    detail = next((str(given[key]) for key in TARGETS if given.get(key)), None)
    return ident, f"{tool}: {detail if detail is not None else json.dumps(given, ensure_ascii=False)}", {
        "ferramenta": tool, "alvo": detail or ""}


def turn_text(payload):
    """The text of a turn that waits for the owner, or None when it does not."""
    if payload.get("stop_hook_active"):
        return None
    blocks = turn_blocks(payload.get("transcript_path")) if payload.get("transcript_path") else []
    if any(block.get("type") == "tool_use" and block.get("name") == "SendMessage" for block in blocks):
        return None
    if payload.get("last_assistant_message"):
        return payload["last_assistant_message"]
    texts = [block.get("text", "") for block in blocks if block.get("type") == "text"]
    return texts[-1] if texts else ""


def main():
    try:
        payload = json.loads(sys.stdin.read())
        sessao = str(payload.get("session_id") or "")
        if not SAFE.fullmatch(sessao):
            return
        event = payload.get("hook_event_name")
        if event in ("UserPromptSubmit", "SessionEnd"):
            clear(sessao)
        elif event == "PreToolUse" and payload.get("tool_name") in QUESTIONS:
            ident = str(payload.get("tool_use_id") or "")
            given = payload.get("tool_input") if isinstance(payload.get("tool_input"), dict) else {}
            if SAFE.fullmatch(ident):
                write(sessao, ident, payload, "pergunta", question_text(payload["tool_name"], given))
        elif event == "PermissionRequest" and payload.get("tool_name") not in QUESTIONS:
            ident, texto, extra = permission(payload)
            if SAFE.fullmatch(ident):
                write(sessao, ident, payload, "permissao", texto, extra)
        elif event == "Stop":
            texto = turn_text(payload)
            if texto is not None:
                write(sessao, "vez", payload, "vez", texto)
            else:  # a turn that goes on, or answered the hub: no marker left from an earlier stop of it
                remove(os.path.join(pasta(), f"{sessao}.vez.json"))
    except Exception:
        pass


if __name__ == "__main__":
    main()
