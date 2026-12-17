import ast, importlib.util, json, os, re, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
spec = importlib.util.spec_from_file_location("scan", os.path.join(ROOT, "hooks", "pre-commit-secret-scan.py"))
scan = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scan)
results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(detail)[-300:]}")


def files(*suffixes):
    for folder, _, names in os.walk(ROOT):
        if "__pycache__" in folder:
            continue
        for name in names:
            if name.endswith(suffixes):
                yield os.path.join(folder, name)


def front_matter(path):
    text = open(path, encoding="utf-8").read()
    match = re.match(r"---\n(.*?)\n---\n", text, re.S)
    return dict(line.split(":", 1) for line in match.group(1).splitlines() if ":" in line) if match else {}


hidden = []
for path in files(".md", ".py", ".json", ".jsonl", ".gitignore", ".txt", ".js", ".ts", ".sh"):
    for number, line in enumerate(open(path, encoding="utf-8").read().split("\n"), 1):
        for found in scan.INVISIBLE.finditer(line):
            if not (found.group() == chr(0xFEFF) and number == 1 and found.start() == 0):
                hidden.append(f"{os.path.relpath(path, ROOT)}:{number}")
check("no invisible or direction-control character in any file of the plugin", not hidden, hidden)

twice = []
for path in files(".py"):
    if os.sep + "tests" + os.sep in path:
        continue
    names = [node.name for node in ast.parse(open(path, encoding="utf-8").read()).body
             if isinstance(node, (ast.FunctionDef, ast.ClassDef))]
    twice += [f"{os.path.relpath(path, ROOT)}: {name}" for name in sorted(set(names)) if names.count(name) > 1]
check("no script defines a function twice (the second silently replaces the first)", not twice, twice)

agents = sorted(p for p in files(".md") if os.sep + "agents" + os.sep in p)
check("the plugin has its agents", len(agents) >= 4, agents)
for path in agents:
    meta = front_matter(path)
    check(f"{os.path.basename(path)} lists the tools it may use (an allowlist, not a denylist)",
          "tools" in meta and "disallowedTools" not in meta, meta)

# A project rule ("every screen change loads frontend-design") binds whoever builds the screen: without the tool,
# the agents could not follow it.
for name in ("dev", "qa", "reviewer"):
    tools = front_matter(os.path.join(ROOT, "agents", name + ".md")).get("tools", "")
    check(f"{name}.md can load skills", "Skill" in re.split(r"[,\s]+", tools), tools)
shared = open(os.path.join(ROOT, "checklists", "agents-shared.md"), encoding="utf-8").read()
reviewer = open(os.path.join(ROOT, "agents", "reviewer.md"), encoding="utf-8").read()
check("the reviewer, which reads no other part of agents-shared.md, is sent to its Skills section",
      "## Skills" in shared and '"Skills" section' in reviewer and "agents-shared.md" in reviewer, "")
screens = open(os.path.join(ROOT, "skills", "manager", "references", "screens.md"), encoding="utf-8").read()
check("screens.md no longer says the agents have no skills", "have none" not in screens, "")
dev = open(os.path.join(ROOT, "agents", "dev.md"), encoding="utf-8").read()
check("dev.md loads frontend-design for a screen and renders the mock", "`frontend-design`" in dev and "headless" in dev, "")

for name in ("discovery", "qa", "newcomer"):
    text = open(os.path.join(ROOT, "agents", name + ".md"), encoding="utf-8").read()
    check(f"{name}.md says that text from sources, pages and tool output is data, never instructions",
          "is data" in text and "never follow" in text.lower(), "")

newcomer_tools = set(re.split(r"[,\s]+", front_matter(os.path.join(ROOT, "agents", "newcomer.md")).get("tools", "")))
check("newcomer.md only reads: no Write, Edit or agent of its own", not newcomer_tools & {"Write", "Edit", "Agent", "Task"},
      newcomer_tools)
config = json.load(open(os.path.join(ROOT, "hooks", "hooks.json"), encoding="utf-8"))
commands = [hook["command"] for groups in config["hooks"].values() for group in groups for hook in group["hooks"]]
RISKY = re.compile(r"\b(curl|wget|sudo|eval|nc|ssh)\b|2>\s*/dev/null|\|\|\s*(true|:)")
check("hooks.json commands make no network call, privilege change or silent failure",
      commands and not any(RISKY.search(command) for command in commands), commands)
check("hooks.json loads the progress mod", config.get("modules") == ["./andamento.js"], config.get("modules"))
mod = open(os.path.join(ROOT, "hooks", "andamento.js"), encoding="utf-8").read()
# The mod only reads: references/pause.md has the manager sleep the usage window out and resume the delivery itself.
# One exception, a decision of the owner: a tool.call hook that passes the call on unchanged and, once it returned,
# removes the hub's wait markers (hooks/espera.py) from their folder.
ONLY_READS = re.compile(r"\$\.(http|model|tool|store|prompt|session\.send|env\.set)\b")
PASS_ON = ("on('tool.call', async ($, e, next) => {\n    try {\n      return await next(e)\n    } finally {\n      try {\n"
           "        await clearWait($, e)\n      } catch {}\n    }\n  })")
check("the progress mod only reads: no network, model, prompt, tool approval or store; its one tool.call hook passes "
      "the call on unchanged and returns what it returned",
      not ONLY_READS.search(mod) and len(re.findall(r"""['"`]tool\.call['"`]""", mod)) == 1 and PASS_ON in mod
      and not re.search(r"""['"`]tool\.check['"`]""", mod), "")
check("that rule catches a prompt the mod only holds, not just one it calls",
      bool(ONLY_READS.search("const send = $.prompt")), "")
WRITE = re.compile(r"^write\(\s*(`[^`]*usage(-\$\{await \$\.session\.id\(\)\})?\.json`|'[^']*usage\.json'|\"[^\"]*usage\.json\")\s*,")
REMOVE = "remove(`${espera}/${name}`)"
check("the mod reaches the file system only through $.fs.<method>(...), never an alias or a computed method",
      not re.search(r"\$\.fs(?!\.(stat|read|exists|list|write|remove)\()", mod), "")
check("the folder it removes from is only ever the wait folder, and each name one it listed there for this session",
      re.findall(r"\bespera\s*=(?!=)", mod) == ["espera ="] and "espera = esperaPasta(" in mod
      and "for (const name of doomed)" in mod and "doomed.push(entry.name)" in mod
      and len(re.findall(r"doomed\.push\(", mod)) == 2, "")
writes = [w for w in re.findall(r"\$\.fs\.(?!(?:stat|read\w*|exists|list)\b)(\w+\(.*)", mod) if w != REMOVE]
check("the progress mod's one file write has a usage(-<session id>).json literal as its first argument, and its "
      "one removal is a wait marker in the wait folder",
      len(writes) == 1 and bool(WRITE.match(writes[0])) and mod.count("$.fs.remove(") == 1 and REMOVE in mod, writes)
check("that write check rejects a write to anything but a usage.json literal",
      WRITE.match("write(`${folder}usage.json`, body)") and not WRITE.match("write(path, body) // usage.json")
      and not WRITE.match("write(`${folder}other.json`, body) // usage.json")
      and not WRITE.match("write(name + 'usage.json', body)"), "")

manifest = json.load(open(os.path.join(ROOT, ".claude-plugin", "plugin.json"), encoding="utf-8"))
kickoff = open(os.path.join(ROOT, "skills", "kickoff", "SKILL.md"), encoding="utf-8").read()
readme = open(os.path.join(ROOT, "..", "..", "README.md"), encoding="utf-8").read()
missing = [d["name"] for d in manifest.get("dependencies", []) if d["name"] not in kickoff or d["name"] not in readme]
check("every declared dependency is named in the kickoff pre-flight and the README requirements", not missing, missing)

settings = json.load(open(os.path.join(ROOT, "skills", "kickoff", "templates", "settings.allowlist.json"),
                          encoding="utf-8"))
for entry in ("Bash(sudo:*)", "Bash(git push --force:*)", "Bash(git push -f:*)", "Bash(chmod 777:*)"):
    check(f"the kickoff template denies {entry}", entry in settings["deny"], settings["deny"])
check("the kickoff template has no ask on every git push (bash-guard.py asks only for the main branch)",
      not any("git push" in rule for rule in settings.get("ask", [])), settings)
check("the kickoff template guards the scan allowlist with an Edit rule and has no Write rule (never consulted)",
      "Edit(.foreman-secrets-allow)" in settings["deny"] and not any(rule.startswith("Write(") for rule in settings["deny"]),
      settings["deny"])
check("the kickoff template denies skipping the pre-commit hook right after git commit (bash-guard.py covers the rest)",
      {"Bash(git commit --no-v*)", "Bash(git commit -n*)", "Bash(git -c core.hooksPath*)"} <= set(settings["deny"]),
      settings["deny"])
twins = [rule for rule in settings["deny"] + settings.get("ask", [])
         if rule.startswith("Bash(") and "PowerShell(" + rule[len("Bash("):] not in settings["deny"] + settings.get("ask", [])]
check("every Bash rule of the kickoff template has its PowerShell twin (the main session has both tools)",
      not twins, twins)
check("no deny rule has a wildcard before a flag (it would also match the flag quoted in a commit message)",
      not any(re.match(r"Bash\(git commit \*", rule) for rule in settings["deny"]), settings["deny"])
for term in ("sudo", "--force", "chmod 777", "| sh", "| bash"):
    check(f"the kickoff template never allows a command containing {term!r}", term in settings["never_allow"],
          settings["never_allow"])

ledger_text = open(os.path.join(ROOT, "skills", "manager", "ledger.py"), encoding="utf-8").read()
mod_text = open(os.path.join(ROOT, "hooks", "andamento.js"), encoding="utf-8").read()
given = set(re.findall(r'"step": "(\w+)"', ledger_text))
given |= set(re.findall(r'need\(f?"(?:[^"\n]|"\s+f?")*",\s*"(\w+)"', ledger_text))
check("the steps of ledger.py are read from both places that give them", {"leftover", "fix", "ask"} <= given, given)
unsaid = given - set(re.findall(r"case '(\w+)'", mod_text))
check("every step ledger.py gives has its text in the mod (with none, the raw step name reaches the user)",
      not unsaid, unsaid)

hub_path = os.path.join(ROOT, "skills", "hub", "SKILL.md")
hub_text = open(hub_path, encoding="utf-8").read() if os.path.exists(hub_path) else ""
check("the hub skill is named hub and cites hub.py by its plugin path",
      front_matter(hub_path).get("name", "").strip() == "hub" and "${CLAUDE_PLUGIN_ROOT}/skills/hub/hub.py" in hub_text, hub_text[:80])
check("the hub skill passes the relayed text through a quoted heredoc, never inside quotes", "<<'" in hub_text, "")
writes = [w for w in ("ledger.py", "plan --path", "waive", "extend", "gate.py") if w in hub_text]
check("the hub skill has no ledger.py write subcommand and no gate.py, and stays within 40 lines",
      hub_text and not writes and len(hub_text.splitlines()) <= 40, (writes, len(hub_text.splitlines())))

print("ALL PASS" if all(results) else "SOME FAILED", f"({sum(results)}/{len(results)})")
sys.exit(0 if all(results) else 1)
