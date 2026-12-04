# the plugin version each entry was written with, and history: the metrics of the archived ledgers by version;
# ledger_testlib.py has what every file shares.
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ledger_testlib import *  # noqa: E402,F403

with open(os.path.join(os.path.dirname(LEDGER), "..", "..", ".claude-plugin", "plugin.json"), encoding="utf-8") as handle:
    VERSION = json.load(handle)["version"]
folder = tempfile.mkdtemp(prefix="history_", dir=repo)
CURRENT = os.path.join(folder, "ledger.jsonl")
run("start", "--slug", "now", ledger=CURRENT)
add("dev", "DONE", "T1", ledger=CURRENT, seconds=600)
add("reviewer", "FAIL", open_count=2, ledger=CURRENT, seconds=300)
entries = [json.loads(line) for line in open(CURRENT, encoding="utf-8")]
check("start and every run record the plugin version that wrote them",
      [entry.get("plugin") for entry in entries if entry["type"] in ("start", "run")] == [VERSION] * 3, entries)


def archived(name, plugin, cycles):
    """An archived ledger: per cycle a dev, a reviewer FAIL with one plan finding, a fix-N and a reviewer PASS."""
    stamp = "2026-11-01T10:00:00+00:00"
    lines = [{"type": "start", "slug": name, "base": "abc"}]
    for _ in range(cycles):
        lines += [{"type": "run", "agent": "dev", "task": "T1", "verdict": "DONE", "open": 0, "seconds": 3600},
                  {"type": "run", "agent": "reviewer", "task": "", "verdict": "FAIL", "open": 1, "important": 1,
                   "origin": {"plan": 1}, "seconds": 1800},
                  {"type": "run", "agent": "dev", "task": "fix-1", "verdict": "DONE", "open": 0, "seconds": 1800},
                  {"type": "run", "agent": "reviewer", "task": "", "verdict": "PASS", "open": 0, "seconds": 900},
                  {"type": "run", "agent": "qa", "task": "", "verdict": "PASS", "open": 0, "seconds": 900}]
    with open(os.path.join(folder, f"ledger-{name}.jsonl"), "w", encoding="utf-8", newline="\n") as handle:
        for entry in lines:
            extra = {"plugin": plugin} if plugin and entry["type"] in ("start", "run") else {}
            handle.write(json.dumps({"head": "", "summary": "", "at": stamp, **entry, **extra}) + "\n")


archived("old", None, 1)
archived("mid-a", "1.24.0", 1)
archived("mid-b", "1.24.0", 2)
with open(os.path.join(folder, "next-later.jsonl"), "w", encoding="utf-8") as handle:
    handle.write(json.dumps({"type": "start", "slug": "later", "base": "abc", "at": "2026-11-01T10:00:00+00:00"}) + "\n")
with open(os.path.join(folder, "ledger-broken.jsonl"), "w", encoding="utf-8") as handle:
    handle.write("not json\n")
with open(os.path.join(folder, "ledger-empty.jsonl"), "w", encoding="utf-8") as handle:
    handle.write(json.dumps({"type": "start", "slug": "empty", "base": "abc", "plugin": "1.24.0",
                             "at": "2026-11-01T10:00:00+00:00"}) + "\n")
with open(os.path.join(folder, "ledger-odd.jsonl"), "w", encoding="utf-8") as handle:
    for entry in ({"type": "start", "slug": "odd", "base": "abc", "plugin": 125},
                  {"type": "run", "agent": "dev", "task": "T1", "verdict": "DONE", "open": 0, "plugin": ["1"]}):
        handle.write(json.dumps({**entry, "head": "", "summary": "", "at": "2026-11-01T10:00:00+00:00"}) + "\n")
r = run("history", "--json", folder)
got = json.loads(r.stdout) if r.returncode == 0 else {}
slugs = sorted(item["slug"] for item in got.get("deliveries", []))
check("history reads the archived ledger-*.jsonl of a folder, never its current ledger.jsonl nor a preparation, and a "
      "delivery with no run is no delivery", slugs == ["mid-a", "mid-b", "odd", "old"], (r.stderr, slugs))
check("a version that is no text is read as text, never fatal", r.returncode == 0
      and [item["plugin"] for item in got["deliveries"] if item["slug"] == "odd"] == ["['1']"], r.stderr)
check("a ledger it cannot read is listed and the rest still counts",
      [os.path.basename(path) for path in got.get("unreadable", [])] == ["ledger-broken.jsonl"], got.get("unreadable"))
mid = got.get("versions", {}).get("1.24.0", {})
check("per version: deliveries, cycles, fix rounds per cycle, findings per origin per cycle and hours per agent",
      mid.get("deliveries") == 2 and mid.get("cycles") == 3 and mid.get("fix_rounds_per_cycle") == 1.0
      and mid.get("findings_per_cycle", {}).get("plan") == 1.0
      and mid.get("hours", {}) == {"dev": 4.5, "reviewer": 2.25, "qa": 0.75}, mid)
check("a ledger from before the version was recorded counts as unknown",
      got.get("versions", {}).get("unknown", {}).get("deliveries") == 1, sorted(got.get("versions", {})))
given = json.loads(run("history", "--json", CURRENT).stdout)
check("the current delivery, given as a file, counts under the version that wrote it",
      given["versions"].get(VERSION, {}).get("deliveries") == 1
      and given["versions"][VERSION]["findings_per_cycle"].get("execution") == 2.0, given["versions"])
other = tempfile.mkdtemp(prefix="history_other_", dir=repo)
shutil.copy(os.path.join(folder, "ledger-mid-a.jsonl"), os.path.join(other, "ledger-elsewhere.jsonl"))
both = json.loads(run("history", "--json", folder, os.path.join(other, "ledger-elsewhere.jsonl")).stdout)
check("history takes several folders and ledger files, as a hub's projects", both["versions"]["1.24.0"]["deliveries"] == 3,
      both["versions"]["1.24.0"])
text = run("history", folder).stdout
check("the text gives one line per version, unknown first, then by version",
      [line.split(":")[0] for line in text.splitlines() if line.startswith(("unknown", "1."))] == ["unknown", "1.24.0"],
      text)
check("history with no folder reads the ledger's own", json.loads(run("history", "--json", ledger=CURRENT).stdout)
      ["versions"].get("1.24.0", {}).get("deliveries") == 2)

print("ALL PASS" if all(results) else "SOME FAILED", f"({sum(results)}/{len(results)})")
sys.exit(0 if all(results) else 1)
