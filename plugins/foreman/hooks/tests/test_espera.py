import glob, json, os, subprocess, sys, tempfile

HOOKS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SCRIPT = os.path.join(HOOKS, "espera.py")
NOW = "2026-01-01T00:00:00Z"
results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(detail)[-300:]}")


def run(payload, pasta, raw=None):
    env = {**os.environ, "FOREMAN_ESPERA": pasta, "FOREMAN_ESPERA_AGORA": NOW}
    stdin = raw if raw is not None else json.dumps(payload)
    return subprocess.run([sys.executable, SCRIPT], cwd=tempfile.gettempdir(), input=stdin, capture_output=True,
                          text=True, encoding="utf-8", errors="replace", env=env)


def quiet(r):
    return r.returncode == 0 and r.stdout == ""


def marker(pasta, name):
    path = os.path.join(pasta, name)
    return json.load(open(path, encoding="utf-8")) if os.path.isfile(path) else None


pasta = os.path.join(tempfile.mkdtemp(prefix="espera_"), "espera")
projeto = tempfile.mkdtemp(prefix="espera_projeto_")
long_question = "Qual conta usar?\n" + "x" * 400
r = run({"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": projeto, "tool_name": "AskUserQuestion",
         "tool_use_id": "tu1", "tool_input": {"questions": [{"question": long_question}, {"question": "Outra?"}]}},
        pasta)
m = marker(pasta, "s1.tu1.json")
check("a question writes its marker, the folder created, with the session, folder, kind and time", quiet(r) and m
      and m["sessao"] == "s1" and m["cwd"] == projeto and m["tipo"] == "pergunta" and m["em"] == NOW, (r.stderr, m))
check("the text starts at the first question, one line of at most 300 characters",
      m and m["texto"].startswith("Qual conta usar?") and "\n" not in m["texto"] and len(m["texto"]) <= 300, m)
r = run({"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": projeto, "tool_name": "ExitPlanMode",
         "tool_use_id": "tu2", "tool_input": {"plan": "# Plano\n\n1. fazer"}}, pasta)
m = marker(pasta, "s1.tu2.json")
check("a plan to approve is a question too, its text from the plan", quiet(r) and m and m["tipo"] == "pergunta"
      and "Plano" in m["texto"], (r.stderr, m))
r = run({"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": projeto, "tool_name": "Bash",
         "tool_use_id": "tu3", "tool_input": {"command": "ls"}}, pasta)
check("another tool's PreToolUse writes nothing", quiet(r) and marker(pasta, "s1.tu3.json") is None, r.stderr)

r = run({"hook_event_name": "PermissionRequest", "session_id": "s1", "cwd": projeto, "tool_name": "Bash",
         "tool_use_id": "tu4", "tool_input": {"command": "npm test"}}, pasta)
found = glob.glob(os.path.join(pasta, "s1.perm-*.json"))
m = json.load(open(found[0], encoding="utf-8")) if len(found) == 1 else None
check("a permission writes its marker, naming the tool and the command, and keeps the tool and target to match",
      quiet(r) and m and m["tipo"] == "permissao" and "Bash" in m["texto"] and "npm test" in m["texto"]
      and m["ferramenta"] == "Bash" and m["alvo"] == "npm test", (r.stderr, m))
for path in found:
    os.remove(path)
r = run({"hook_event_name": "PermissionRequest", "session_id": "s1", "cwd": projeto, "tool_name": "Write",
         "tool_input": {"file_path": "C:/p/a.txt", "content": "x"}}, pasta)
found = [os.path.basename(p) for p in glob.glob(os.path.join(pasta, "s1.perm-*.json"))]
check("a permission with no tool_use_id is keyed by a hash of the tool and its input", quiet(r) and len(found) == 1
      and len(found[0]) == len("s1.perm-") + 12 + len(".json"), found)
r = run({"hook_event_name": "Stop", "session_id": "s2", "cwd": projeto, "stop_hook_active": False}, pasta)
m = marker(pasta, "s2.vez.json")
check("a turn that ends outside a delivery writes the vez marker", quiet(r) and m and m["tipo"] == "vez", (r.stderr, m))
if os.path.exists(os.path.join(pasta, "s2.vez.json")):
    os.remove(os.path.join(pasta, "s2.vez.json"))
r = run({"hook_event_name": "Stop", "session_id": "s2", "cwd": projeto, "stop_hook_active": True}, pasta)
check("a turn a Stop hook kept going writes nothing", quiet(r) and marker(pasta, "s2.vez.json") is None, r.stderr)
transcript = os.path.join(projeto, "t.jsonl")
with open(transcript, "w", encoding="utf-8", newline="\n") as handle:
    handle.write(json.dumps({"type": "assistant", "message": {"content": [
        {"type": "tool_use", "name": "SendMessage", "input": {"to": "hub", "message": "pronto"}}]}}) + "\n")
r = run({"hook_event_name": "Stop", "session_id": "s2", "cwd": projeto, "transcript_path": transcript}, pasta)
check("a turn whose last tool was SendMessage answered the hub already: nothing written",
      quiet(r) and marker(pasta, "s2.vez.json") is None, r.stderr)
with open(transcript, "a", encoding="utf-8", newline="\n") as handle:
    handle.write(json.dumps({"type": "user", "message": {"content": [{"type": "tool_result", "content": "sent"}]}})
                 + "\n")
    handle.write(json.dumps({"type": "assistant", "message": {"content": [{"type": "text", "text": "Enviado."}]}})
                 + "\n")
r = run({"hook_event_name": "Stop", "session_id": "s2", "cwd": projeto, "transcript_path": transcript}, pasta)
check("a turn that answered the hub by SendMessage and then said so in text writes nothing",
      quiet(r) and marker(pasta, "s2.vez.json") is None, r.stderr)
with open(transcript, "a", encoding="utf-8", newline="\n") as handle:
    handle.write(json.dumps({"type": "user", "message": {"content": "e agora?"}}) + "\n")
    handle.write(json.dumps({"type": "assistant", "message": {"content": [
        {"type": "text", "text": "Feito. Quer que eu siga?"}]}}) + "\n")
r = run({"hook_event_name": "Stop", "session_id": "s2", "cwd": projeto, "transcript_path": transcript}, pasta)
check("a later turn, after a prompt of the owner, with no SendMessage writes the marker",
      quiet(r) and marker(pasta, "s2.vez.json") is not None, r.stderr)
r = run({"hook_event_name": "Stop", "session_id": "s2", "cwd": projeto, "stop_hook_active": True}, pasta)
check("a turn another Stop hook held goes on: its vez marker is removed", quiet(r)
      and marker(pasta, "s2.vez.json") is None, r.stderr)
entrega = tempfile.mkdtemp(prefix="espera_entrega_")
os.makedirs(os.path.join(entrega, ".superpowers"))
open(os.path.join(entrega, ".superpowers", "ledger.jsonl"), "w").close()
r = run({"hook_event_name": "Stop", "session_id": "s3", "cwd": entrega}, pasta)
check("a folder with a ledger writes the vez marker too: hub.py leaves it out while the delivery runs",
      quiet(r) and marker(pasta, "s3.vez.json") is not None, r.stderr)
r = run({"hook_event_name": "PermissionRequest", "session_id": "s3", "cwd": projeto, "tool_name": "ExitPlanMode",
         "tool_input": {"plan": "x"}}, pasta)
check("the permission dialog of a question tool is the question itself: no permission marker",
      quiet(r) and not glob.glob(os.path.join(pasta, "s3.perm-*.json")), r.stderr)

for name in ("s1.tu1.json", "s1.vez.json", "s9.tu1.json"):
    with open(os.path.join(pasta, name), "w", encoding="utf-8") as handle:
        handle.write("{}")
r = run({"hook_event_name": "UserPromptSubmit", "session_id": "s1", "cwd": projeto, "prompt": "ok"}, pasta)
left = sorted(os.path.basename(p) for p in glob.glob(os.path.join(pasta, "*.json")))
check("the owner's prompt clears every marker of the session and leaves the other sessions'",
      quiet(r) and not any(name.startswith("s1.") for name in left) and "s9.tu1.json" in left, left)
r = run({"hook_event_name": "SessionEnd", "session_id": "s9", "cwd": projeto}, pasta)
left = sorted(os.path.basename(p) for p in glob.glob(os.path.join(pasta, "*.json")))
check("the session's end clears its markers", quiet(r) and not any(name.startswith("s9.") for name in left), left)
with open(os.path.join(pasta, "s2.vez.json"), "w", encoding="utf-8") as handle:
    handle.write("{}")
r = run({"hook_event_name": "SessionEnd", "session_id": "s", "cwd": projeto}, pasta)
check("a session id that prefixes another's clears only its own", quiet(r) and "s2.vez.json" in
      [os.path.basename(p) for p in glob.glob(os.path.join(pasta, "*.json"))], r.stderr)

for bad in ("../x", "a/b", "x" * 101, ""):
    r = run({"hook_event_name": "Stop", "session_id": bad, "cwd": projeto}, pasta)
    check(f"a session id outside the filter writes nothing ({bad[:10]!r})", quiet(r) and not glob.glob(
        os.path.join(pasta, "*x*.vez.json")) and not os.path.exists(os.path.join(os.path.dirname(pasta), "x.vez.json")),
          r.stderr)
r = run({"hook_event_name": "PreToolUse", "session_id": "s4", "cwd": projeto, "tool_name": "AskUserQuestion",
         "tool_use_id": "../../evil", "tool_input": {"questions": [{"question": "q"}]}}, pasta)
check("a tool_use_id outside the filter writes nothing", quiet(r) and not glob.glob(os.path.join(pasta, "s4.*")) and
      not os.path.exists(os.path.join(os.path.dirname(os.path.dirname(pasta)), "evil.json")), r.stderr)
r = run(None, pasta, raw="not json")
check("a payload that is not JSON exits 0, silent", quiet(r), r.stderr)
blocked = os.path.join(tempfile.mkdtemp(prefix="espera_file_"), "arquivo")
open(blocked, "w").close()
r = run({"hook_event_name": "Stop", "session_id": "s5", "cwd": projeto}, blocked)
check("a marker folder that is a file exits 0, silent", quiet(r), r.stderr)

print("ALL PASS" + f" ({len(results)}/{len(results)})" if all(results) else f"FAILED {results.count(False)}")
sys.exit(0 if all(results) else 1)
