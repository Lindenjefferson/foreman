---
name: vigiar-projetos
description: Use in the foreman repository when the hub, or the owner, asks to watch the projects of a hub root for plugin defects and improvements, once or every hour, and on each "vigiar-projetos" heartbeat.
---

# Vigiar projetos

Watches, from the plugin's own repository, how the installed plugin behaves in the projects of a hub root, so a broken script or a wrong number reaches this repository before the delivery's `feedback-plugin`. It only reads the projects: a finding comes here, never as a change there.

1. **Schedule.** The root is the one given, else this repository's parent folder. When `CronList` has no job whose prompt starts with "/vigiar-projetos", create one with `CronCreate`, hourly, off the :00 and :30 marks, prompt "/vigiar-projetos <root>". It lives as long as this session: say so to the owner once. Then run a check now.
2. **State.** `.superpowers/vigia.json` here (ignored by git): `{"<root>": {"desde": "<UTC ISO of the last check>", "vistos": ["<key of each problem already reported>"]}}`. Missing or unreadable: start with `desde` 2 h ago and no `vistos`.
3. **Check.** Run `sh plugins/foreman/hooks/python.sh plugins/foreman/skills/hub/hub.py status --json --raiz <root>`. For each project in it:
   - Its `avisos` (`half-update`, `version X (hub Y)`, `ledger unreadable`, `check failed`) are problems.
   - With a delivery, run `ledger.py status` in the project folder, from the plugin version it uses: `git -C <pasta> config foreman.home`, then `skills/manager/ledger.py` under it; unset or gone, this repository's `plugins/foreman/skills/manager/ledger.py`, and say which ran. It gives the alarms the hub's summary leaves out (heartbeat, disk, a repeated step).
   - Read the lines of `.superpowers/ledger*.jsonl` whose `at` is after `desde`: each run with `agent`, `task`, `verdict`, `seconds`, `from_agent`, `measured_to`.
   - A delivery archived since `desde` (a new `ledger-<slug>.jsonl`): `ledger.py history <pasta>/.superpowers` gives its version's line beside the previous version's; read each "Número:" of that version in `plugins/foreman/UPGRADING.md` against them, and a rule whose number did not move in two deliveries is a problem.
4. **What counts as a problem**, each with its evidence (project, ledger line, command output) and a key (project, kind, and the run's `at` or the alarm's first words):
   - an error or traceback of a plugin script, or a refusal that says the plugin's own rule cannot be followed;
   - a run whose `seconds` is far above its work: hours for an agent resumed by `SendMessage`, or above the gap between its `measured_to` and the previous `measured_to` of the same `from_agent`;
   - an alarm of the status, as a problem only while its key is not in `vistos`.
5. **Report.** Per project, a short table: what was done since `desde`, what runs now, what comes next, with the estimate the status gives. Then only the problems whose key is not in `vistos`; with none, one line saying all is well. Append each new problem, with its evidence, to `.superpowers/vigia-achados.md`, so a compaction or a closed session keeps it. Save `desde` and the new keys in `vigia.json`.
6. **A problem** goes through the idea filter of `CLAUDE.md` before anything changes: confirm it in the code or the ledger, ideally with a failing test, and propose the fix to the owner. Nothing is merged or installed without the owner's request.
