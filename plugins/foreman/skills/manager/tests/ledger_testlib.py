"""What every test_ledger*.py file shares: a git repository of its own, the ledger runner and the checks."""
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


worktrees = tempfile.mkdtemp(prefix="ledger_wt_")
atexit.register(shutil.rmtree, worktrees, True)


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()


def ledger_lines(ledger):
    with open(os.path.join(repo, ledger), encoding="utf-8") as handle:
        return len(handle.readlines())


def parallel(peak=None, floor=None, heavy=None):
    rows = [("Quanto uma cópia ocupa no pico, com a preparação e a verificação", peak),
            ("Memória livre mínima para despachar uma cópia ou um `qa`", floor),
            ("Com o usuário usando a máquina", heavy)]
    return "# Local\n\n## Execução em paralelo\n\n" + "".join(f"- {k}: {v}\n" for k, v in rows if v is not None)


# The mod records the account's usage beside the ledger, which bounds an autonomous night with no --until
os.makedirs(os.path.join(repo, ".superpowers"), exist_ok=True)
with open(os.path.join(repo, ".superpowers", "usage.json"), "w", encoding="utf-8") as handle:
    reset = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=2)).isoformat(timespec="seconds")
    json.dump({"windows": {"five_hour": {"percent": 1, "resets_at": reset},
                           "seven_day": {"percent": 1, "resets_at": reset}}}, handle)

# a ledger of an early version: no claims, heads or measures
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
