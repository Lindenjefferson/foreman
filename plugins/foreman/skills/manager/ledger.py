#!/usr/bin/env python3
"""Delivery ledger: one JSON line per agent run, grouped in cycles, so the manager sees what is pending.

Commands
--------

  start   --slug <slug> [--base <rev>] [--plan <path>] [--archive]       once per delivery
  start   --slug <slug> --next [--base <rev>] [--worktree <path>]   the next delivery's spec and plan, while this one codes
  add     --agent dev --task <id> --verdict <v> [--from-agent <agent id>] [--seconds <duration>] [--tokens N]
  add     --agent reviewer|qa --verdict PASS|FAIL [--critical N --important N --minor N --origin <origin>=N,...]
          [--report <path> | --from-agent <agent id>] [--head <rev>] [--seconds <duration>] [--tokens N]
  add     --agent reviewer --task spec|plan|security --verdict PASS|FAIL ...
                                                              one round of the spec, plan or security review loop
  add     --agent qa ... --full | --after-full | --interface  the qa ran the full test command, re-ran the fix
                                                              after it, or ran the interface
  add     --agent dev ... --interface-skipped                 the dev did not run the interface flows its task changed
  add     --agent dev ... --interface-ran <duration> [--interface-caught]
                                                              the dev ran them, for that long, and caught a failure
  add     --agent newcomer --verdict PASS|FAIL [--report <path> | --from-agent <agent id>]
                                                              the newcomer's reading at closing; status asks for it
                                                              when the gate's Newcomer check would
  claim   --task <id> [--worktree <path>] [--origin <rev>] [--why finding|gate|red|user|finishing|lesson]
                                                        a dev run dispatched; refused if the task is in flight or done
  release --task <id>                                         frees a claim whose run was lost
  pause   --text <text>                                       the delivery stops; the text says what comes on return
  resume                                                      the work restarts; lists the claims still in flight
  measure --agent dev|reviewer|qa [--task <id>] [--at <at>] [--seconds <duration>] [--tokens N]
                                                              numbers of a run added
  note    --text <text> [--validar --recommend <text>]        a decision taken on the user's behalf
  note    --text <text> --blocked <command>                   an approved action the permission mode refused
  validate --id <id> --decision <text>                        the user's decision on a VALIDAR item (V1, V2...)
  waive   --agent reviewer|qa [--task spec|plan] --reason <text>
                                                              accepts the open findings of that agent's latest FAIL
  extend  --reason <text> [--task spec|plan]                  the user lets the fixes, or that review loop, go on
  plan    --path <path>                                       the approved plan, when start ran before it existed
  scope   --cycle <name> --tasks <id,id,...>                  the tasks of one plan cycle, in plan order
  mode    autonomous [--until <HH:MM or ISO time>]|supervised  the user turned autonomous mode on, or is back
  approve --until <x.y.z> --conditions <text> | --revoke
                                                           the user's standing approval to publish, up to that version
  defer   --text <text> --recommend <text> [--bug]            an item left for later; prints its id (D1, D2...)
  sensitive --reason <text>                                   the delivery touches a sensitive domain (step 0)
  resolve --id <id> --decision <text>                         the final decision on a deferred item
  board   [--json]                                            the cards the project's task board is behind on
  board   --card <item or marker> --stage backlog|planned|doing|done|gone [--ref <card>]
                                                              one card done on the board (gone: deleted there)
  board   --begin | --end <token> [--tokens N] | --failed <reason> --token <token>
                                                              one sync of the board at a time: begin prints the token
  board   --drop                                              with --ledger: stops following an archived delivery
  lesson  --text <rule> [--check <test or lint rule>]         a lesson, automated when --check names the check
  status  [--json] [--check] [--tick]                         the current cycle, what it still needs, and metrics
  gate    --verdict READY|NOT_READY [--failed <check,...>] [--version <x.y.z>]
                                                              a gate run's verdict (gate.py records it)
  history [--json] [<folder or ledger> ...]                   the metrics of the archived deliveries by plugin version
  capacity [--json] [--rotulo <label> ...] [--esperar]       free memory and disk, the parallel copies that fit, and
                                                              the machine's memory reservation of each labelled copy
  liberar --rotulo <label>                                    frees this project's memory reservation of that label
  footprint [--json]                                          what the project leaves on this machine, with sizes

Claims, leftover copies and pauses
----------------------------------

A claim is written when the dev is dispatched and freed by the dev's add (or release); status lists the tasks in
flight and the gate waits for them, so a manager resuming after a compaction sees which runs it still owes a report.
claim refuses a task that is in flight or already DONE in the current cycle, so one task never runs twice by mistake,
and one whose Touches: line in the plan meets the Touches: of a task in flight (overlapping as in the preparation
below), naming each collision, so two tasks never change the same file at once (its Isolates: line, what it keeps
apart, is never read); with no plan or no Touches: on either
side (a fix-N task, or a Touches: only an Errata line changes), nothing says they collide and the claim passes.
status lists each copy left over, pending (step leftover, with its action) until it is gone, so the gate waits: a
worktree under ../_temp/<project>-worktrees/ (project being the main worktree's folder) or .claude/worktrees/ with no
claim, its HEAD in the delivery head and nothing uncommitted, a folder of ../_temp/<project>-worktrees/ with no .git
(not <copy>-saida..., the output of a copy still there, which goes with it, nor of one gone while a dev is in flight or
the cycle's qa is due, as the output of a qa on the main worktree, which has no copy),
and a local branch integrated in this delivery (in the head, not in the base) that is neither the current one, the
branch start --base named (kept as base_ref) or the remote's default (origin/HEAD), which move on after the start, nor
the branch of a claimed worktree or of one with uncommitted work (the next delivery's spec and plan before its start);
status --json gives them as leftovers: {kind worktree|folder|branch, path, branch, action}, the action of a worktree
or folder naming first the PID and command line of each process still running from it (its command line naming the path
or a file in it, this command, its ancestors and any process calling this ledger.py left out, since on Windows a Git
Bash parent may be gone and the walk up stop short of the calling shell; one started with a relative path or a Windows
short name is not seen), which keeps
Windows from removing it. A dev's add with a DONE verdict is refused the same way while such a process runs from its
claim's worktree, listening or not; a listing that fails finds nothing. --worktree (an existing
directory) and --origin (a commit, resolved to its hash there) are kept with the claim; status shows them and, when
the delivery head is no longer the origin, names the head (a fact: it moves with every integration). A claim's tip is
its worktree's current HEAD (null with no worktree or folder): resume prints "- <task> in <worktree> at <tip>", the
commit the dev's brief names, since a wip commit moves the work past the origin. pause is refused when it is already
paused or a claimed worktree has uncommitted work (commit it there as "wip: <task> ..."), and until resume status asks
for it, so the gate waits; the claims stay held, as each task continues from its wip commit. Every pause also shows in
notes as "paused: <text>", in ledger order, after resume too. pause records the delivery head; while paused, status
counts the commits on the delivery branch after it, none of them recorded, and note reminds to resume.

The project's task board
------------------------

board.py says what the board should show; board lists what it is behind on (items), for this delivery, the ones in
preparation and the archived ones that still owe a card, each with its ledger. The first start or board that sees the
"Quadro de tarefas" section filled gives the ledger an id (a board entry), which its markers carry; a delivery archived
before it has none and is never listed. An archived one leaves once nothing is owed even after publishing, or with
--drop. Published is landed and, when the gate recorded a version, tagged v<version>; its titles then come from the
plan it shipped (published_plan), which leaves the repository. --card records a card,
named by the marker board listed, which finds its delivery even when it was archived or promoted meanwhile, or by the
item's id in one ledger; it is refused for an item no ledger has, for a --ref already tied to another marker, and, with
no --ledger, for an id two deliveries have. A deferred item moved to the delivery start opens brings, from the ledgers
beside it, its marker, its bug mark and its record, when a single origin has its text; from then on the delivery that
began last answers for it, and a record made through the origin's ledger is written there. Until that delivery decides
it, nobody lists it. orphans are the cards of a task out of the scope or of an item discarded, for the user to decide.
--begin opens a sync for the whole project (board-sync.json, its time and a token), refused while another is open (it
expires after 15 minutes, for an agent that was lost), while paused and in autonomous mode; --end and --failed close
it, only with its token. A failure is one of a fixed list of reasons, never text an agent returned; the next sync that
works clears it from status. start keeps in board_late the cards the earlier deliveries still owed (0 in autonomous
mode, which syncs nothing), and history sums them by plugin version with the failed syncs and their tokens.
A card whose text holds a secret, an owner term or a home path goes to held, with the reason and never the text.
The board never enters pending, steps or the gate; status counts the current delivery only and writes nothing. Outside
the main worktree its state is elsewhere: the session that integrates syncs.

Full and interface qa runs
--------------------------

add --full on a qa run marks a run of the full suite (every test line of Comandos and the entire interface suite);
status --json gives the latest as full_qa. add --after-full on a qa run marks the re-run, after a fix of what the
full qa found, of the flows that failed and those the fix touches (refused with no full qa, with --full, or while
full_qa_blockers lists anything); status --json gives the latest one after full_qa as after_full_run, which the
gate's Full suite check reads. add --interface on a qa run marks one that ran the "Verificação de
interface" command on at least one path. When the CLAUDE.md at the ledger's root gives that line a command (not a
_(...)_ placeholder), the cycle open when the ledger first sees the line (start records whether the line was
there; when it was not, the first add that sees it records an interface entry; a ledger whose start has no such key
counts the line from the start, so for it and for a line there from the start it is cycle 1) closes only once one of its qa runs has --interface or --full: a machine that
cannot run it is a block to make ready, not a VALIDAR. add --interface-skipped on a dev run marks a task whose
interface flows the dev did not run: its cycle closes only once a qa with --interface or --full came after it, and
status names those tasks. With "Interface no qa final: sim" in the same Comandos section, no cycle asks for an
interface run and --interface-skipped asks for nothing: the final full qa runs the interface. There, add refuses
a fix-N dev run (DONE) whose own commits change a file of the "Arquivos globais" line with neither --interface-ran
nor --interface-skipped: its dev runs the flows that failed, as a Global: task does. A cycle closed before the line appeared is never reopened (with
none open, the next cycle needs it), and no cycle needs it once a qa ran it.

The full suite runs once per delivery, at its final head (manager step 6), after what changes that head: once the
plan has no task left (or with no scope), status gives full_qa_blockers, each missing item (the reviewer's PASS
after the latest dev run, a waiver included; a commit after its head that the gate's Reviewed check asks a review
for, the plan and docs/lessons.md exempt as there; the version, as the gate's Version check reads the Versão line
against the base; both read the worktree the command runs in when the ledger is the main worktree's and that worktree is
of the same repository and no task's or preparation's worktree (the delivery branch may live there), else the
ledger's root; with a plan, the cleanup task, or a note that names cleanup; each deferred item
with no decision, which the printed line leaves out since status lists them), and add --full is refused, at any
point, while any is missing. A ledger whose last cycle ran qa --full under an earlier version still reads: that run
is full_qa, as any other.

Cycles and fix rounds
---------------------

A cycle is a few dev tasks followed by one reviewer pass over their diff and one qa pass; the two run in parallel
(the full qa of step 6 waits for the reviewer instead). It closes when the latest reviewer PASS came after the latest
dev run, qa PASSed after the cycle's latest regular task, and qa ran again after every fix of a blocking (FAIL)
finding. The next regular dev run opens the next cycle. A fix
round (task fix-N) and the cleanup task (task cleanup) stay in the current cycle, even a closed one: they need a
reviewer pass, and qa again only when a FAIL came before them.

claim of a fix-N needs --why: finding (refused while the current cycle has no reviewer or qa FAIL open, so Minors
wait for the finishing fix), gate, red (a failure found on integrating), user, finishing or lesson; the claim keeps it.
From the second FAIL of the same agent in a cycle, the fix step carries rethink: the dev lists the states the code
must handle and the test of each before changing the approach, instead of applying the one-line Fix again.

Findings and reports
--------------------

Every finding carries its origin (design, assumption, plan, execution, environment); --report keeps the path of the
file the manager saved the agent's report in, so a FAIL still open names it, and is refused when no file is there (an
agent never saves its own report: the manager saves the report, then adds the run naming it), read from the current
directory or from the ledger's project root. --from-agent <agent id> saves it instead: the agent's final report (its
last SubagentHandback message, else its last text) is read from its transcript,
<config>/projects/*/*/subagents/agent-<id>.jsonl under CLAUDE_CONFIG_DIR and ~/.claude, written to
reports/<slug>/<agent>-<id>.md beside the ledger and kept as the run's --report, so a report the manager's context
lost in a compaction is still on disk; with no transcript it is refused, naming --report. Given with --report (a
design review written beside qa's report), it still saves and measures, and the run keeps the --report file. It
also measures the run from that transcript, as the completion notifications count it (from its first line with a
message to its last timestamp, after the last one measured by the previous run naming that agent when it was resumed, kept as the
run's from_agent and measured_to, less each wait for the coordinator after a delivered report or an ended turn, and the four
token counts of its last message with usage), unless --seconds or --tokens is given; a dev run takes it for that
alone (the dev's report is checked before integrating, never saved), and with no transcript it is refused, naming
--seconds; a qa --report must hold the
Verdict:, Commit:, Interface: and Processes: lines of qa.md's report (Verdict the one given, Commit a commit here,
Processes naming the ports qa started a server on (on that line or the one right below), ports: none when none,
and none of them still accepting
connections, on 127.0.0.1 or ::1),
and the run stores that commit as tested, and stale when it is neither the latest dev run's head or later nor its tip
or later (a run held for
a later plan cycle left out): a qa dispatched before a fix counts only for what came before it, so its FAIL still asks
for the fix and the re-run is still asked for; --seconds takes 90, 12m, 1h5m or 12m30s, and --seconds and --tokens are
optional, from the agent's completion notification when it already arrived, never an estimate (a run without them goes
unmeasured, its span counting from its timestamp in the cycle's elapsed, which is null when that span comes to zero,
and 0 is refused).

Measuring runs
--------------

measure fills the numbers of a run whose completion notification arrived after its add, as its own line naming that
run: with one run of that agent and task still unmeasured it takes them by itself, and with more than one it refuses
and lists their at, which --at then names (a waived run takes none, and a run already measured is refused) - guessing
would move the numbers of every later notification by one run, for the whole delivery. No dispatch ever waits for a
notification. status lists each run still with no seconds (unmeasured: agent, task, at, oldest first, a waived run
left out) with the measure --at that fills it, so a notification that arrived after a compaction is never lost.

status gives each claim in flight its waiting_minutes, partial_report (true from 90 minutes on: its line asks for a
partial report by SendMessage, or, when ListAgents no longer lists the agent, the fallen-session rule) and, for a claim with no worktree whose delivery head moved since, committed: the dev
commits straight on the branch, so its work may be in and its report waiting to be added.

Deferred items and recommendations
----------------------------------

A deferred item with no decision keeps the delivery from the gate. Everything that waits for the user carries
--recommend, what the manager would decide and why, so every list of what waits (status, the pane, validar) recommends
without being asked: defer requires it, note takes it with --validar and refuses it without. An entry of an earlier
version, with no recommendation, reads as before.

Archive and the next delivery
-----------------------------

start --archive moves an existing delivery to ledger-<old-slug>.jsonl next to the ledger first. start --next opens the
next delivery in next-<slug>.jsonl beside the ledger, while the current one is still coding; every command run with
--ledger on that file reads it as in preparation: it takes the spec and plan review rounds (add --task spec|plan,
waive and extend of those loops), a discovery run, measure, note, defer, resolve, validate, plan and sensitive, and
refuses the rest (a cycle's review), naming the promotion. Once its plan is approved (plan --path), it also takes the
claim of a task that collides with nothing of the current delivery (the ledger.jsonl beside it), and that task's dev
run and release: every item of the task's Touches: line (each `quoted` path, and each other comma- or
semicolon-separated item, a note in parentheses after a space such as (novo) left out; a relative plan path is read
from the current folder, the preparation's --worktree, then the ledger's root) must differ from every file the current delivery changed (<its base>..HEAD) and from every
Touches: item of its tasks not done (its scope, and its claims in flight), a folder ending in / colliding with what is
inside it and a module doc (docs/modulos/NN-*.md) with nothing, since the manager merges it on integrating; a task with no Touches: line is refused, and so is each collision, naming it. The run stays in the
preparation and goes with it into the promotion; its own status is never ready for the gate and leaves leftovers and
disk to the current one. Its worktree, named by start --next --worktree <path> (or by that same command once it is
open, when it named none), and the worktrees of its claims are no leftover of the current delivery, nor their
branches, even clean with no commit past the head. The current delivery's status lists each one as advice, never pending (next: {slug, ledger,
pending, validar, claims}: the pending of its review loops, its claims in flight and its open VALIDAR items, validated
with --ledger on its file).

Promotion
---------

start of a slug waiting in next-<slug>.jsonl promotes it: after the archive, that file becomes the ledger with its
rounds, notes and deferred items, its start gets the new --base (and --plan, when given) and the time it was promoted,
and the file goes. metrics.time.delivery.queued is the wait in the queue, from the last entry before the promotion to
the promotion, left out of elapsed like a pause.

Items moved from the quality report
-----------------------------------

start also carries each item the latest quality report (the docs/quality-reports/*.md git added last at the ledger's
project root, else the last by name), and any report that one's base did not have (a delivery that ran in parallel),
moved to a later delivery, a line of its Deferred section whose decision, after
the first arrow, starts with "moved to" in any case, as a deferred item of the new delivery (numbered after the ones a
promoted preparation brought), recommending that decision, so it needs a decision before the gate and is never
forgotten. An item whose decision names another delivery (a slug right after "moved to", then a colon) is passed on
instead: deferred and resolved with that same decision, so the next report carries it on and only the delivery it
names decides it. Its text keeps only the last "(moved here by ...)", and copies of one item (the same text but for
those) carry once, the first of them. The start entry records the reports read (reports), the only ones the gate
removes when it writes this delivery's.

start then names the plan of each delivery whose quality report is there (docs/plans/<slug>.md), to remove in the
branch's first commit, with the files that cite it: the documents say what exists today, and git keeps the rest.

Pending check and fix-round limits
----------------------------------

--check exits 1 while anything is pending, so the gate can rely on it.

A cycle whose reviewer or qa still fails after a fix round asks the user; in autonomous mode the fix rounds go on with
no limit, so the delivery never waits for the user's return (the plan usage and the night end still pause it). extend,
once status asks the user (or stops a review loop), records the user's decision to go on (a note, VALIDAR in
autonomous mode): the current cycle gets one more fix round, and a reviewer or qa FAIL after it asks again; it never
carries to the next cycle. extend --task spec|plan is the same for that review loop, which runs one more round (also
when status says waive: the user overrules it), and each extension is read only by the loop (or the cycle) it was
given to.

Tasks of a later plan cycle
---------------------------

With scope recorded, a task of a later plan cycle may be claimed and added while the current cycle is open: its run is
held ("after": the plan cycle), out of this cycle, and opens the next one once this closes, so the next cycle's range
starts at the head that closed this one. The scope as recorded now decides which runs are held: re-scoping a later
cycle into the open one releases its held runs into it.

Waivers and VALIDAR items
-------------------------

A reviewer FAIL recorded from 1.26.1 on stays open after a PASS on another head (that review read another task's
diff) until a fix-N or cleanup after it finishes (DONE or DONE_WITH_CONCERNS), or a review of its own head (a re-review, a waiver); an older one keeps the
old reading, where the latest review decides, so archived and running ledgers group their cycles as before. status,
the full qa's blockers, the ask after a fix round and waive all read that open FAIL.

waive is refused when a dev run finished (DONE or DONE_WITH_CONCERNS) after that FAIL (the fix needs its review), unless it is that open reviewer FAIL; it
records the reason as a note and counts as that agent's PASS at the head it reviewed (under a later PASS, that PASS's
head, with the FAIL's as waived_head). Notes marked --validar (and waivers in autonomous mode) are
listed apart, numbered V1, V2... in the order written, for the user to confirm on return; validate records the
decision, and status lists the items still waiting apart from the decided ones. A ledger with no mode entry is
supervised. note --blocked records an approved action the permission mode refused as a VALIDAR item carrying the exact
command (whitespace collapsed), recommending that the user run it; the same command again is refused while its item
waits, so a refused action is never retried as that same command.

Run head, heartbeat and gate runs
---------------------------------

A run's head is --head when given, else the end of the Range: line of its report (a reviewer's) or the Commit: its qa
report tested, else the delivery head: the head of the branch start was run on (recorded as branch when it is not
the --base), so a ledger in the main folder, back on the default branch, with the delivery in a worktree of its own,
still reads the delivery; else (older ledgers, the branch gone) the HEAD of the ledger's checkout. Claims and status
read the same delivery head.

status --tick, the heartbeat's call, also records a tick; in autonomous mode, status --json gives heartbeat: {minutes,
since} once the latest tick (or the latest mode entry, before the first tick) is over 30 minutes old, else null, and
the text says to check the heartbeat with CronList, and that its prompt runs status --tick; never while the delivery is paused (the night over deletes the
heartbeat, and a resource pause waits on its background command), nor after a VALIDAR note newer than the latest tick
with nothing in flight, nor while the security scan, which waits for the user, is a step, nor with nothing in flight
and nothing pending (the gate READY, approval 2): the delivery stopped for the user, and autonomous.md deletes the
heartbeat. It is advice, never pending.

gate records a gate.py run (verdict, failed checks); status --json lists them as gates, for the quality report and the
analysis of where the time went.

Standing approval to publish
----------------------------

approve records the user's standing approval of merge and push, across deliveries, in approval.json beside the ledger
({until, conditions, at}; --revoke removes it); status --json gives it as approval, or null. bash-guard.py reads it in
autonomous mode: a publish passes only when the commit it publishes has the tree of the commit that added the
delivery's quality report, that report's head differs from it only in docs/quality-reports/, and its version is at
most --until (the gate writes the report on READY only). The conditions are the user's text, which the manager checks
before publishing and the status shows.

Spec, plan and security review loops
------------------------------------

A reviewer run with --task spec or plan is one round of that review loop, before the code: it is no part of any cycle,
and its findings, time and tokens are counted apart in the metrics. --task security is the security scan of a
sensitive delivery, a loop of the same kind run after the last cycle (its open findings, after the 3rd FAIL, are
deferred with a decision instead of carried to the plan).

While the latest round is a FAIL, status asks for the next round, on the range from the head the failed round recorded
(the corrections only). A loop is the rounds since that review's latest PASS (a waiver included), so a document
reviewed again after a change of scope starts at round 1.

After the 3rd FAIL with no Critical open, in either mode, status says waive (carry the open findings to the plan's
Errata, or to the plan's brief for a spec, and waive --task) without asking the user; with a Critical open it asks the
user, or stops the delivery in autonomous mode. waive --task closes the loop.

sensitive --reason marks a delivery of a sensitive domain: once the cycle is closed and until a security round is
added (or waived), status asks for the scan (step security, with the reason), so the gate waits for it. In autonomous
mode it waits for the user, a standing approval or not: the scan asks them its cost, and nothing else may answer it.

Unfilled settings
-----------------

status --json gives settings: {unfilled, together, idle}. unfilled lists, in file order, each "- " line still holding
a template placeholder _(...)_ in the sections that change speed or cost: Execução em paralelo of CLAUDE.md, and
Execução em paralelo and Uso da conta of CLAUDE.local.md, at the ledger's root ({file, section, line}, line being the
text before its colon); a missing CLAUDE.local.md is one {file, section: null, line: null}, a missing CLAUDE.md
nothing. together, while the parallel section of CLAUDE.md is unfilled, is how many tasks of the current plan cycle
are running or ready (no dependency left), when two or more; else null. idle, once that section is there and filled,
lists the tasks of the current plan cycle ready and not claimed whose Touches: (read from the plan) meet none of the
tasks in flight nor of an earlier task of the list, so all of them can start at once; a task with no Touches: is left
out, and the list is empty while a task in flight has none. Both are advice, never pending.

Status data and plan progress
-----------------------------

The text status opens with the next step, the first pending item, in one line, and gives the runs held for a later
plan cycle and the deferred items with no decision one line per kind, with their count and ids; status --json keeps
each one in pending. status --json also gives the pending items as data and where the delivery is in its plan. claims: one {task, at,
worktree, origin, tip, head_moved} per task in flight; paused: {text, at} or null; full_qa: the latest qa run added
with --full, or null; after_full_run: the latest qa run added with --after-full after it, or null; after_full_qa:
the files changed from its head to the delivery head (docs/ aside), or null, and the text says the gate's Full suite
will ask for a qa re-run over them. integrated: the base branch the delivery is already in, once the latest gate is
READY and the latest run's head is in start's --base branch (else the remote's default, else main), or null; the text
then opens with starting the next delivery, and after_full_qa is null. from: the commit the current cycle's diff starts
at, for the reviewer's and qa's range: the base for cycle 1, else the head the run that closed the previous cycle
recorded (a commit made after it and before this cycle's first task, such as an errata, falls in the range too).

Each start and run records the version of the plugin that wrote it (plugin). history reads the archived
ledger-*.jsonl of each folder given (default: the ledger's own; never its current ledger.jsonl nor a preparation's
next-*.jsonl) and each ledger file given, and sums the deliveries with at least one run by the version of their latest
run, "unknown" for a ledger written before the version was recorded: per version, the deliveries, cycles, fix rounds
per cycle, findings per origin per cycle (the spec and plan reviews' too), hours per agent and tokens, the numbers a
rule's Número: is compared against; a folder or ledger it cannot read is listed, never fatal.

steps: one {"step": resume|dev|reviewer|qa|fix|review|waive|ask| stop|decide|newcomer, ...} per pending item, with its detail
(task and verdict, agent, open findings and the report path, a qa re-run, with after_full once a full qa is recorded,
for add --after-full, a review round with its from and report, a review loop to waive, a deferred id and text, the
pause text); a task in flight is no step. reviewer and qa read the cycle's tasks once: while a task of the cycle is in
flight, or of its scope not begun, neither is a step, and with none in flight the ones not begun are {"step": "dev",
"tasks": [...]}. Once the cycle closes with nothing else pending, the gate's Newcomer check
runs in the delivery's tree (as full_qa_blockers reads it), and what it would still ask for is a newcomer step.

scope: the plan cycles recorded with scope, in the order first recorded (a later scope for a cycle replaces its tasks
in place, an empty one removes it), each with the tasks that have no DONE run yet; the current cycle (the one holding
the task in flight once the open cycle has closed, else the latest task); and how many tasks and cycles are left (a
cycle whose tasks are done counts until it closes). scope.tasks gives each task of the scope, in order, with its
cycle, goal and depends (the Goal: and Depends on: lines of its section in the plan, the heading that names the task
down to the next heading of its level or above; null when the plan or the line is missing) and its state: done,
running (with minutes), blocked (a task of the scope its depends names is not done) or todo; scope.median_task_seconds
is the median time of the regular dev tasks done and measured, null before the first. With no scope recorded, scope is
null.

Autonomous mode until a time
----------------------------

mode autonomous --until records the time the user is back: HH:MM is the next time this machine's clock shows it
(tomorrow when it is past today), or an ISO time with its offset; a time already past, or --until in supervised mode,
is refused. With no valid usage.json beside the ledger, mode autonomous without --until is refused: the fix rounds
have no limit in autonomous mode, and the night end or the usage pause is what bounds them. While the latest mode
entry carries it, status --json gives night: {until, seconds_left, expected, fits,
over, done_since}, else null. expected is each run's expected seconds from this delivery's measured runs, null before
the first: dev is scope's median_task_seconds, reviewer and qa the median of their cycle runs (qa without --full), and
qa_full the latest qa --full; fits says whether it ends before until (null when unknown). over is true once until is
reached or when no run fits; done_since is {tasks, runs}: the dev tasks done and the runs added since that mode entry,
for the morning summary. The text names what does not fit, not to be dispatched, and, once over, says to pause. It is
advice, never pending, like usage.

Account usage
-------------

status also reads usage-<CLAUDE_CODE_SESSION_ID>.json from the ledger's folder, else usage.json (an older mod's, or a
session whose mod wrote none yet), since two accounts may work in one project (the subscription windows the mod
writes for its own session: five_hour and seven_day, each {percent, resets_at}; a window past its resets_at, a missing or broken file and unknown fields are
ignored; a null resets_at counts as valid; a JSON error is retried once after 200 ms, as the mod's write is not
atomic; a file still broken is named once in the text) and the optional thresholds in CLAUDE.local.md at the root of
the ledger's worktree (Economia a partir de quanto uso, em %, default 60; Pausa a partir de quanto uso da janela de 5
horas, em %, default 85; Pausa a partir de quanto uso da semana, em %, default 95; Sempre econômico, default não). A
value counts only when it starts with a backtick and holds a number from 1 to 100 (sim or yes for Sempre econômico); a
placeholder such as _(...)_ keeps the default.

status --json gives usage: {windows, economy, wait} or null: economy is the reason (a window at or above the economy
threshold, or Sempre econômico) or null; wait is the window whose percent plus its margin is at or above its pause
threshold (the one that resets later when both are) or null: {window, percent, margin, resets_at, seconds_left}.

The margin is the largest of the last 5 positive deltas between consecutive usage snapshots of the runs of the same
window, the one that resets at the same time within 10 minutes (a negative delta is a reset, skipped; a snapshot of
another window, such as another account's session writing usage.json in the same folder, is no delta; 0 with none),
the room the next run may use. seconds_left, from now, is null when resets_at is; the text line ends with "until
<resets_at> (in 2h13m)". It is advice for the manager, never pending: pending, steps and ready_for_gate do not change.
Every add records the valid windows' percent as usage and their resets_at as usage_resets.

Diff size and line metrics
--------------------------

add --agent dev also stores diff {files, added, removed}, the size of the task's own commits (git diff --numstat; a
binary file counts as one file and no line). A worktree run is measured from the merge-base of the delivery head and
the worktree's tip (the claim's origin when that fails or is the tip itself, a task integrated by fast-forward before
its add), so a worktree rebased onto later integrations counts only its own commits, to the tip, which the run stores
as tip; the next dev run of the same task starts at that stored tip when it is an ancestor of the new one and later
than the merge-base, so wip commits count once. A run with no worktree (or one that is gone) is measured from the head
its live claim stored at dispatch (claim stores head, the delivery head), so the spec, plan and errata commits are
never charged; with no claim head (an older ledger, or a run with no claim) from the head the previous run of any
agent stored, the delivery base for the first. On any git failure nothing is stored and the add goes on.

status --json gives metrics.lines: tasks {task: added+removed over its dev runs}, total, follow_up (fix-N and
cleanup), share (follow_up/total, 2 decimals, null at 0) and unmeasured (dev runs with no diff, as every run of an
older ledger); metrics.verdicts: {needs_context, blocked} over the dev runs; and metrics.interface_dev: {ran,
caught, seconds, skipped, unreported} over the dev runs (add --interface-ran, --interface-caught, --interface-skipped;
unreported is a dev run with none of them), the number that decides the project's "Interface no qa final" line. It is advice, never pending: pending,
steps and ready_for_gate do not change.

Delivery clock
--------------

metrics.time.delivery is the delivery's clock: {elapsed, from start to the latest measured run with the pauses left
out; paused; agents, the union of the measured runs, the time some agent was running; share, agents over elapsed},
null before the first measured run.

Capacity
--------

capacity answers, before a dispatch that prepares or verifies, how many parallel copies fit: the free memory (Windows
GlobalMemoryStatusEx, Linux MemAvailable; FOREMAN_CAPACITY_MEMORY_GB and FOREMAN_CAPACITY_DISK_GB override the
measure, and an empty or invalid value counts as unknown) and the free disk of the worktree root, against the Execução
em paralelo lines of CLAUDE.local.md (peak of a copy, memory and disk; free-memory floor; heavy copies with the user
on the machine, which caps copies in supervised mode only; 0 is unknown).

The template label wins; else the section's free text: "mais de ~N GB livres" is the floor and "<N> cópia(s)
pesada(s)" the heavy limit; the disk peak stops at the first sentence end and "medir" is unknown. With the floor
unknown, dispatch is null (exit 0) and the reason says which line to fill. The reason names an env override that
replaced a measure.

copies is the largest n with free - n*peak >= max(peak, floor), so one more copy and the floor stay free (null when
the peak or the memory is unknown); dispatch is false below the floor. It needs no delivery, exits 1 when dispatch is
false, and --json gives memory_free_gb, disk_free_gb, peak_gb, disk_peak_gb, floor_gb, heavy_limit, autonomous,
dispatch, copies, reason, reserved and others_gb.

Between the projects of the machine (memoria.py, beside this script, owns the file, its lock and its rules): capacity
takes the other projects' reservations off the free memory (others_gb). With --rotulo, one per copy (a dev task id,
qa, or manager:<task> for the suite the manager runs itself), it reserves the peak (the floor while the peak is
unknown) of each label that fits, in order, and gives them in reserved; copies is then their count, and with none it
exits 1, naming who holds the memory or which request of a higher priority goes first. --esperar keeps trying (every
FOREMAN_MEMORIA_INTERVALO seconds, 30 by default) in turn, until a label is reserved (exit 0) or the ceiling
(FOREMAN_MEMORIA_TETO, 7200 s) passes (exit 1, its request withdrawn). With the floor or the memory unknown, or a
memory file that cannot be read (named in the reason, never overwritten), capacity decides alone, as with no label.
A successful add of a dev run or a release frees its task's reservation, an add of a qa run frees qa and every
qa-<n> or qa:<n> of its copies (not a label that is a task id of the ledger), and liberar
frees any label. A label is 1 to 60 of A-Z a-z 0-9 . _ : -. Every command but status --json (the mod's and the
hub's read) renews the project's reservations, so one a dead session left expires. The project is the repository's
main worktree, so a front's ledger in a worktree reserves and frees as the same project.

Free disk
---------

status --json gives disk: {free_gb, high_gb, dropped_gb, floor_gb, allowed_gb, warning}, or null when the free disk is
unknown (FOREMAN_CAPACITY_DISK_GB overrides it, as in capacity). high_gb is the delivery's highest reading, kept in
disk.json beside the ledger (a new slug starts over); warning names a free disk below the "Disco livre mínimo" line of
CLAUDE.local.md, or a drop from high_gb larger than the claims in flight (at least one) times the disk peak. The free
disk is the machine's, so the warning first names the other projects that hold memory on it now (memoria.py), to check
whether one of them grew, then points at what verification writes outside the worktree and at leftover copies. It is advice, never pending, like usage.
The warning then asks for ledger.py footprint, shown to the user with what can go and deleted only on their yes, or,
with nothing declared, says where to declare it; status itself never measures, so it stays fast in hooks and the mod.

footprint reads the "O que o projeto deixa na máquina" section of CLAUDE.local.md: per bullet a path or glob in
backticks (relative to the project root, ~ and environment variables expanded) followed by what it is, or Comando:
`<command>`, run from the root as gate.py runs the project's commands (Git Bash on Windows, after the Ambiente dos
comandos prefix; 60 s at most), whose lines ending in a size (12kB, 1.5GB, 3 GiB)
are items (a trailing note in parentheses dropped), for what is not a path (a container stack, a volume). It prints each item, largest first, with its size,
last write and what it is, the total, the globs that match nothing and a failed command; --json gives {items: [{path,
item, bytes, written}], missing, errors}. Links and junctions are not followed.

Ledger location
---------------

Without --ledger, the ledger is .superpowers/ledger.jsonl at the root of the current worktree, or of the main worktree
when the current one has none (a task worktree), except for start, which always uses the current one. A line that is
not JSON stops every command with its line number, so a truncated write is never skipped silently."""
import argparse
import contextlib
import datetime
import glob
import json
import os
import re
import shlex
import shutil
import signal
import socket
import stat
import statistics
import subprocess
import sys
import tempfile
import time
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import board  # noqa: E402  what the project's task board should show
import memoria  # noqa: E402  the machine's memory reservations, shared with hub.py

VERDICTS = {
    "discovery": {"DONE", "NEEDS_CONTEXT", "BLOCKED"},
    "dev": {"DONE", "DONE_WITH_CONCERNS", "NEEDS_CONTEXT", "BLOCKED"},
    "reviewer": {"PASS", "FAIL"},
    "qa": {"PASS", "FAIL"},
    "newcomer": {"PASS", "FAIL"},
}
ORIGINS = ("design", "assumption", "plan", "execution", "environment")
SEVERITIES = ("critical", "important", "minor")
REVIEW_ROUNDS = 3
REVIEWS = ("spec", "plan", "security")
PARTIAL_REPORT_MINUTES = 90
# a colon inside the label's parentheses is part of the label, as in gate.py's LABEL
INTERFACE_LINE = re.compile(r"^- Verifica[çc][ãa]o de interface(?:[^:(\n]|\([^)\n]*\))*:[ \t]*(.*)$",
                            re.MULTILINE | re.IGNORECASE)
GLOBAL_FILES_LINE = re.compile(r"^- Arquivos globais(?:[^:(\n]|\([^)\n]*\))*:[ \t]*(.*)$", re.MULTILINE | re.IGNORECASE)
FINAL_ONLY_LINE = re.compile(r"^- Interface no qa final(?:[^:(\n]|\([^)\n]*\))*:[ \t]*(.*)$", re.MULTILINE | re.IGNORECASE)
# Set by main from the project's CLAUDE.md: the cycle open when the line appears closes only once a qa ran it.
NEEDS_INTERFACE = False
# Set by main: the project runs the interface only in the delivery's final full qa, so no cycle asks for it.
INTERFACE_AT_END = False
FIX_REASONS = ("finding", "gate", "red", "user", "finishing", "lesson")
QUALITY_REPORTS = "docs/quality-reports"
MOVED = re.compile(r"- D\d+ (.*?) -> (moved to .*)", re.IGNORECASE)
REPORT_NAME = re.compile(r"\d{4}-\d{2}-\d{2}-(.+)\.md")
REPORT_RANGE = re.compile(r"\b([0-9a-f]{7,40})\.\.[0-9a-f]{7,40}\b")
MOVED_TO = re.compile(r"moved to ([a-z0-9][\w.-]*):", re.IGNORECASE)
MOVED_HERE = re.compile(r"(?:\s*\(moved here by [^)]*\))+$")
DONE = ("DONE", "DONE_WITH_CONCERNS")
FIX_TASK = re.compile(r"fix-\d+", re.IGNORECASE)
FOLLOW_UP = re.compile(r"fix-\d+|cleanup", re.IGNORECASE)
DURATION = re.compile(r"(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?|(\d+)")
LEDGER = os.path.join(".superpowers", "ledger.jsonl")
EARLIEST = datetime.datetime.min.replace(tzinfo=datetime.timezone.utc)
# The lines of qa.md's report that the ledger reads; a report that lacks one was not pasted as qa wrote it.
QA_LINES = ("Verdict", "Commit", "Interface", "Processes")


def git_head(rev="HEAD", ledger=None, tree=None):
    where = os.path.dirname(os.path.abspath(ledger)) if ledger else None
    for cwd in [tree] if tree else ([where] if where and os.path.isdir(where) else []) + [None]:
        result = subprocess.run(["git", "rev-parse", "--verify", "--quiet", rev + "^{commit}"], capture_output=True,
                                text=True, cwd=cwd)
        if result.returncode == 0:
            return result.stdout.strip()
    return None


def delivery_head(entries, ledger):
    """The head of the branch start recorded (the ledger's folder may be back on the default branch, with the delivery
    in a worktree of its own), else the ledger folder's HEAD (older ledgers, a branch gone)."""
    branch = entries[0].get("branch") if entries else None
    return (git_head(f"refs/heads/{branch}", ledger) if branch else None) or git_head(ledger=ledger)


def git_path(*args):
    result = subprocess.run(["git", "rev-parse", *args], capture_output=True, text=True)
    return os.path.abspath(result.stdout.strip()) if result.returncode == 0 and result.stdout.strip() else None


def default_ledger(command):
    top = git_path("--show-toplevel")
    here = os.path.join(top, LEDGER) if top else LEDGER
    common = git_path("--git-common-dir")
    main = os.path.join(os.path.dirname(common), LEDGER) if common else here
    return here if os.path.exists(here) or command == "start" or not os.path.exists(main) else main


def read(path):
    if not os.path.exists(path):
        return []
    entries = []
    with open(path, encoding="utf-8") as handle:
        for number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                entries.append(json.loads(line))
            except ValueError as error:
                sys.exit(f"{path}:{number}: not a ledger entry ({error}); fix or remove that line by hand")
    return folded(entries)


def folded(entries):
    """Every measure entry filled into the one run it names, so a batch of notifications arriving after several runs
    lands one number per run, whichever order they arrive in and even when a run was never measured at all."""
    held, kept = {}, []
    for entry in entries:
        if entry["type"] == "measure":
            target = completes(held.get((entry["agent"], entry.get("task") or ""), []), entry)
            for key in ("seconds", "tokens"):
                if target is not None and entry.get(key) is not None:
                    target[key] = entry[key]
            continue
        if entry["type"] == "run":
            held.setdefault((entry["agent"], entry.get("task") or ""), []).append(entry)
        kept.append(entry)
    return kept


def completes(runs, entry):
    """The run a measure entry completes: the one its at_run names, or, in an older entry that names
    none, the latest of them, as the versions that wrote it did — so those ledgers read as they did."""
    if entry.get("at_run"):
        return next((run for run in runs if run.get("at") == entry["at_run"]), None)
    return runs[-1] if runs else None


def plugin_version():
    """The version of the plugin this ledger.py comes with, or None."""
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".claude-plugin", "plugin.json"),
                  encoding="utf-8") as handle:
            return json.load(handle).get("version")
    except (OSError, ValueError, AttributeError):
        return None


def write(path, entry):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    if entry["type"] in ("start", "run") and "plugin" not in entry and plugin_version():
        entry["plugin"] = plugin_version()
    entry["at"] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    with open(path, "a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False) + "\n")


def is_review(entry):
    return entry["agent"] == "reviewer" and (entry.get("task") or "") in REVIEWS


def runs(entries):
    return [entry for entry in entries if entry["type"] == "run" and not is_review(entry)]


def reviews(entries, task=None):
    return [entry for entry in entries if entry["type"] == "run" and is_review(entry) and task in (None, entry["task"])]


def is_task(entry, pattern):
    return entry["agent"] == "dev" and bool(pattern.fullmatch(entry.get("task") or ""))


def where(entry):
    return f", report {entry['report']}" if entry.get("report") else ""


def saved_report(path, ledger):
    root = os.path.dirname(os.path.dirname(os.path.abspath(ledger)))
    return os.path.isfile(path) or os.path.isfile(os.path.join(root, path))


def transcript(agent_id):
    """The path of a subagent's transcript, or None when none is found."""
    agent_id = agent_id.removeprefix("agent-")
    roots = dict.fromkeys(os.path.abspath(root) for root in (os.environ.get("CLAUDE_CONFIG_DIR"),
                                                             os.path.join(os.path.expanduser("~"), ".claude")) if root)
    for root in roots:
        projects = os.path.join(root, "projects")
        for project in sorted(os.listdir(projects)) if os.path.isdir(projects) else []:
            sessions = os.path.join(projects, project)
            for session in sorted(os.listdir(sessions)) if os.path.isdir(sessions) else []:
                path = os.path.join(sessions, session, "subagents", f"agent-{agent_id}.jsonl")
                if os.path.isfile(path):
                    return path
    return None


def transcript_messages(path):
    """(timestamp, message) of each line of a transcript that parses, message {} when it has none."""
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            try:
                item = json.loads(line)
            except ValueError:
                continue
            if isinstance(item, dict):
                message = item.get("message")
                yield item.get("timestamp"), message if isinstance(message, dict) else {}


def last_report(path):
    """A finished subagent's final report: its last SubagentHandback message, else the text of its last message
    that has any."""
    handback, text = None, None
    for _, message in transcript_messages(path):
        content = message.get("content")
        for block in content if isinstance(content, list) else []:
            if not isinstance(block, dict):
                continue
            if block.get("type") == "tool_use" and block.get("name") == "SubagentHandback":
                handback = (block.get("input") or {}).get("message") or handback
            elif block.get("type") == "text" and block.get("text", "").strip():
                text = block["text"]
    return handback or text


TOKEN_FIELDS = ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")


def moment_of(stamp):
    try:
        moment = datetime.datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except (AttributeError, TypeError, ValueError):
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=datetime.timezone.utc)


def transcript_measure(path, since=None):
    """(seconds, tokens, last) of a finished subagent, as its completion notifications count them: its timestamps
    after since (the last one the previous run of a resumed agent measured), from its first line with a message (an
    attachment carries the coordinator session's start: a line with no message stamped before the latest line counts
    nowhere) to its last, less each wait for
    the coordinator: from a SubagentHandback or a turn ended with end_turn (or since) to the next user message that is
    no tool result and no notification of the agent's own background task; a line written late counts once. Also the
    four token counts of its last message with usage after since, and the last timestamp; each None when lacking."""
    stamps, usage, segments, waiting = [], None, [], since is not None
    for stamp, message in transcript_messages(path):
        moment = moment_of(stamp)
        if (since and (not moment or moment <= since)) or (not message and (
                not stamps or not moment or moment < stamps[-1])):
            continue
        content = message.get("content")
        blocks = [block for block in content if isinstance(block, dict)] if isinstance(content, list) else []
        if moment:
            stamps.append(moment)
            if waiting and message and not any(block.get("type") == "tool_result" for block in blocks):
                text = content if isinstance(content, str) else next(
                    (block.get("text") or "" for block in blocks if block.get("type") == "text"), "")
                if not segments or (message.get("role") == "user"
                                    and not text.startswith("[SYSTEM NOTIFICATION")):
                    floor = segments[-1][1] if segments else moment
                    segments.append([max(moment, floor)] * 2)
                waiting = False
            if not waiting:
                if not segments:
                    segments.append([moment, moment])
                low = min(segments[-1][0], moment)
                segments[-1] = [max(low, segments[-2][1]) if len(segments) > 1 else low, max(segments[-1][1], moment)]
        if isinstance(message.get("usage"), dict):
            usage = message["usage"]
        if message.get("stop_reason") == "end_turn" or any(
                block.get("type") == "tool_use" and block.get("name") == "SubagentHandback" for block in blocks):
            waiting = True
    span = round(sum((high - low).total_seconds() for low, high in segments))
    tokens = sum(value for key in TOKEN_FIELDS if isinstance(value := usage.get(key), int)
                 and not isinstance(value, bool) and value > 0) if usage else None
    return span or None, tokens or None, max(stamps).isoformat() if stamps else None


def save_agent_report(args, entries, path):
    report = last_report(path) if path else None
    if not report:
        sys.exit(f"--from-agent {args.from_agent}: no transcript of that agent with a report was found; save the "
                 "report yourself and add the run with --report")
    folder = os.path.join(os.path.dirname(os.path.abspath(args.ledger)), "reports", entries[0].get("slug") or "delivery")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"{args.agent}-{args.from_agent.removeprefix('agent-')}.md")
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(report.rstrip("\n") + "\n")
    root = os.path.dirname(os.path.dirname(os.path.abspath(args.ledger)))
    return os.path.relpath(path, root).replace("\\", "/")


def advice_of(entry):
    return {"recommend": entry["recommend"]} if entry.get("recommend") else {}


def report_of(entry):
    return {"report": entry["report"]} if entry.get("report") else {}


def comandos_value(ledger, line):
    """The value of that line of the Comandos section of the project's CLAUDE.md, at the ledger's root, or ""."""
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(ledger))), "CLAUDE.md")
    try:
        text = open(path, encoding="utf-8").read()
    except OSError:
        return ""
    section = re.split(r"^## ", text, flags=re.MULTILINE)
    comandos = next((part for part in section if part.lower().startswith("comandos")), "")
    match = line.search(comandos)
    return match.group(1).strip() if match else ""


def interface_line(ledger):
    """True when the project's CLAUDE.md, at the ledger's root, gives a Verificação de interface command, in
    backticks right after the label, as the gate reads it."""
    return bool(re.match(r"`\s*[^`\s][^`]*`", comandos_value(ledger, INTERFACE_LINE)))


def interface_at_end(ledger):
    """True when the project's Comandos say "Interface no qa final: sim": only the final full qa runs the interface."""
    return comandos_value(ledger, FINAL_ONLY_LINE).lower().startswith(("sim", "yes"))


def first(entries, groups):
    """The interface the last of groups needs: when the project has the line, only the cycle open when the ledger
    first saw it (its interface entry, else now), and none once a qa ran it; a cycle closed before stays closed."""
    if not NEEDS_INTERFACE or INTERFACE_AT_END:
        return False
    opening = entries[0] if entries and entries[0]["type"] == "start" else {}
    # an older ledger, or one started with the line, counts it from the start
    marks = [0] if opening.get("interface", True) else [
        index for index, entry in enumerate(entries) if entry["type"] == "interface"]
    position = {id(entry): index for index, entry in enumerate(entries)}

    def closed(group):
        before = [entry for entry in group if position[id(entry)] < (marks or [len(entries)])[0]]
        return bool(before) and cycle_state(before)[1] == []
    return (not any(entry["agent"] == "qa" and (entry.get("interface") or entry.get("full"))
                    for group in groups[:-1] for entry in group)
            and all(closed(group) for group in groups[:-1]) and not closed(groups[-1]))


def cycles(entries):
    """The cycles' runs; a run held for a later plan cycle opens the next cycle once the one open when it was added
    closes, so that cycle's range starts where this one ends. The scope read now decides: a run whose plan cycle was
    since merged into the open one joins it."""
    groups, current, closed, waiting = [], [], False, []
    for entry in runs(entries):
        if entry.get("after") and not closed and later_cycle(entries, current, entry["task"]):
            waiting.append(entry)
            continue
        if closed and entry["agent"] == "dev" and not is_task(entry, FOLLOW_UP):
            groups.append(current)
            current, closed = [], False
        current.append(entry)
        closed = cycle_state(current, interface=first(entries, groups + [current]))[1] == []
        if closed and waiting:
            groups.append(current)
            current, waiting = waiting, []
            closed = cycle_state(current, interface=first(entries, groups + [current]))[1] == []
    groups.append(current)
    return groups


def held_runs(entries):
    """Runs held for a later plan cycle that no cycle took yet: the one open when they were added is still open."""
    placed = {id(entry) for group in cycles(entries) for entry in group}
    return [entry for entry in runs(entries) if entry.get("after") and id(entry) not in placed]


def extension(entries, group, task=None):
    """How many runs of the group (a cycle, or a review loop with its task) came before the latest extend given to it."""
    marks = [index for index, entry in enumerate(entries) if entry["type"] == "extend" and entry.get("task") == task]
    position = {id(entry): index for index, entry in enumerate(entries)}
    if not marks or not group or marks[-1] < position[id(group[0])]:
        return None
    return sum(1 for entry in group if position[id(entry)] < marks[-1])


def covers(review, later):
    """Whether a review covers the dev runs after it: a review of the dev's own tip, added before the dev's add (its
    suite was still running), covers them when every one ends at that tip; in a later cycle the early review closes
    with the cycle before. shortcut: equality only; a review of a later commit that contains the tip still asks again,
    upgrade with git."""
    return all(run.get("tip") and run["tip"] == review.get("head") for run in later if run["agent"] == "dev")


OPEN_FAIL_FROM = (1, 26, 1)  # a reviewer FAIL recorded by an older plugin keeps the old reading: no cycle regroups


def open_fail(cycle):
    """The reviewer FAIL the cycle still owes a fix: the latest review when it FAILed; else, for a FAIL recorded from
    OPEN_FAIL_FROM on, an earlier one that no later fix-N or cleanup answered (DONE or DONE_WITH_CONCERNS: a BLOCKED one
    fixed nothing) and no later review of its own head (a re-review, a waiver) closed, since a PASS on another head
    reviewed another task's diff. None when none is open."""
    reviews = [index for index, entry in enumerate(cycle) if entry["agent"] == "reviewer"]
    if not reviews:
        return None
    if cycle[reviews[-1]]["verdict"] == "FAIL":
        return cycle[reviews[-1]]
    for index in reversed(reviews):
        entry, later = cycle[index], cycle[index + 1:]
        stamp = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", str(entry.get("plugin") or ""))
        if entry["verdict"] != "FAIL" or not stamp or tuple(map(int, stamp.groups())) < OPEN_FAIL_FROM:
            continue
        if not any(is_task(run, FOLLOW_UP) and run["verdict"] in DONE or run["agent"] == "reviewer" and entry.get("head", "") in (
                run.get("head", ""), run.get("waived_head")) for run in later):
            return entry
    return None


def fix_owed(cycle):
    """Whether a reviewer FAIL (open_fail) or the latest qa FAIL of the cycle still waits for a fix: no fix-N or
    cleanup after it finished (DONE or DONE_WITH_CONCERNS; a BLOCKED or NEEDS_CONTEXT one fixed nothing, and a
    regular task fixes no finding)."""
    checks = [entry for entry in cycle if entry["agent"] == "qa"]
    for failed in (open_fail(cycle), checks[-1] if checks and checks[-1]["verdict"] == "FAIL" else None):
        if failed is not None:
            at = next(index for index, entry in enumerate(cycle) if entry is failed)
            if not any(is_task(entry, FOLLOW_UP) and entry["verdict"] in DONE for entry in cycle[at + 1:]):
                return True
    return False


def cycle_state(cycle, autonomous=False, extended=None, interface=False, full_qa=False):
    tasks, reviews, checks = {}, [], []
    work = last_dev = last_review = last_qa = seen_qa = needs_qa = last_screen = -1
    skipped = {}
    for index, entry in enumerate(cycle):
        if entry["agent"] == "dev":
            tasks[entry["task"]] = entry
            if entry.get("interface_skipped") and NEEDS_INTERFACE and not INTERFACE_AT_END:
                skipped[entry["task"]] = index
            if not is_task(entry, FOLLOW_UP):
                work = index
            if any(run["verdict"] == "FAIL" for run in cycle[last_dev + 1:index] if run["agent"] in ("reviewer", "qa")):
                needs_qa = index
            last_dev = index
        elif entry["agent"] == "reviewer":
            reviews.append(entry)
            last_review = index
        elif entry["agent"] == "qa":
            checks.append(entry)
            seen_qa = index
            if entry.get("interface") or entry.get("full"):
                last_screen = index
            # A qa that tested a commit before the latest dev run (dispatched before the fix) covers what came before it.
            last_qa = last_dev - 0.5 if entry.get("stale") else index
    pending, steps = [], []
    # After a full qa (full_qa: one anywhere in the delivery, as the gate's Full suite reads it), the gate reads a
    # re-run only when it is added with --after-full.
    full = {"after_full": True} if full_qa or any(entry.get("full") for entry in checks) else {}
    after = " (add it with --after-full once the reviewer PASSed: a full qa is recorded)" if full else ""
    state = {"tasks": tasks, "reviewer": reviews[-1:], "qa": checks[-1:], "steps": steps}

    def need(text, step, **detail):
        pending.append(text)
        steps.append({"step": step, **detail})

    for task, entry in tasks.items():
        if entry["verdict"] not in DONE:
            need(f"dev {task}: {entry['verdict']}", "dev", task=task, verdict=entry["verdict"])
    if not tasks:
        need("no dev task yet", "dev")
    if pending:
        return state, pending
    failing = open_fail(cycle)
    if last_review < last_dev and not (reviews and covers(reviews[-1], cycle[last_review + 1:])):
        need("reviewer has not reviewed the latest changes", "reviewer")
    elif failing:
        need(f"reviewer FAIL ({failing['open']} open{where(failing)}): {fix_text(cycle, 'reviewer')}",
             "fix", agent="reviewer", open=failing["open"], **report_of(failing), **rethink(cycle, "reviewer"))
    if not checks or last_qa < work:
        need("qa has not run on the cycle's tasks", "qa")
    elif checks[-1]["verdict"] == "FAIL" and seen_qa > last_dev:
        need(f"qa FAIL ({checks[-1]['open']} open{where(checks[-1])}): {fix_text(cycle, 'qa')}",
             "fix", agent="qa", open=checks[-1]["open"], **report_of(checks[-1]), **rethink(cycle, "qa"))
    elif last_qa < needs_qa:
        need("qa has not re-run the scenarios the fix touched" + after, "qa", rerun=True, **full)
    elif interface and not any(entry.get("interface") or entry.get("full") for entry in checks):
        need("this cycle closes only once a qa ran the interface (Verificação de interface) on at least one path: open, "
             "sign in, a screen with data; add it with --interface. A machine that cannot run it is a block, never a "
             "VALIDAR: make it ready (Preparar uma máquina) first", "qa", interface=True)
    elif any(index > last_screen for index in skipped.values()):
        late = [task for task, index in skipped.items() if index > last_screen]
        need(f"the dev did not run the interface of {', '.join(late)} (--interface-skipped): run those flows on the "
             f"integrated head as soon as the wave is in, with qa --interface{' --after-full' if full else ''}, and "
             "send a failure back to that task's dev before the cycle goes on", "qa", interface=True, tasks=late, **full)
    rounds = 1 if extended is None else 0
    for agent, done in (("reviewer", reviews), ("qa", checks)) if not autonomous else ():
        failed = sum(1 for index, entry in enumerate(cycle) if index >= (extended or 0) and entry["agent"] == agent
                     and entry["verdict"] == "FAIL")
        if done and (failing if agent == "reviewer" else done[-1]["verdict"] == "FAIL") and failed > rounds:
            if extended is not None:
                need(f"{agent} still fails after the extra fix round: ask the user", "ask", agent=agent,
                     extended=True, rounds=sum(1 for entry in done if entry["verdict"] == "FAIL") - 1)
            else:
                need(f"{agent} still fails after a fix round: ask the user", "ask", agent=agent)
    return state, pending


def rethink(cycle, agent):
    """From the second FAIL of that agent in the cycle, the fix asks the dev to rethink instead of patching again."""
    return {"rethink": True} if sum(1 for entry in cycle if entry["agent"] == agent
                                    and entry["verdict"] == "FAIL") > 1 else {}


def fix_text(cycle, agent):
    return "dev fixes every finding in one batch" + (
        ", after a rethink (second FAIL in this cycle): the dev first lists the states the code must handle and the "
        "test of each, then changes the approach, instead of applying the one-line Fix again" if rethink(cycle, agent)
        else "")


def review_loop(entries, task):
    """The rounds of that review since its latest PASS (a waiver included): a document reviewed again after a PASS, as
    after a change of scope, starts a new loop at round 1."""
    done = reviews(entries, task)
    passed = [index for index, entry in enumerate(done) if entry["verdict"] == "PASS"]
    return done[passed[-1] + 1:] if passed else done


def review_state(entries, autonomous=False):
    pending, steps = [], []
    for task in REVIEWS:
        loop = review_loop(entries, task)
        if not loop:
            continue
        extended = extension(entries, loop, task)
        last, rounds = loop[-1], len(loop)
        mark = {"extended": True} if extended is not None else {}
        after = "the extra round" if extended is not None else f"{rounds} rounds"
        if rounds < (REVIEW_ROUNDS if extended is None else extended + 1):
            head = last.get("head")
            text = (f"{task} review round {rounds} FAIL ({last['open']} open{where(last)}): "
                    + ("send each finding to the dev as a fix-N or defer it, then scan " if task == "security" else
                       f"triage every finding (applied, refused or errata), commit the {task} and dispatch the "
                       "reviewer on ")
                    + (f"{head[:12]}..HEAD, the corrections only" if head else "the corrections only"))
            steps.append({"step": "review", "task": task, "round": rounds + 1, "open": last["open"],
                          **({"from": head} if head else {}), **report_of(last)})
        elif last.get("critical") == 0:
            text = (f"{task} review still fails after {after} with no Critical: "
                    + ("defer each open finding with a decision" if task == "security" else
                       "carry each open finding to the " + ("plan's Errata" if task == "plan" else "plan's brief"))
                    + f" and waive --task {task}; extend only on the user's word")
            steps.append({"step": "waive", "task": task, "rounds": rounds, "open": last["open"], **report_of(last),
                          **mark})
        else:
            text = f"{task} review still fails after {after}: " + (
                "stop the delivery and record the open findings as note --validar" if autonomous else "ask the user")
            steps.append({"step": "stop" if autonomous else "ask", "task": task, "rounds": rounds, **mark})
        pending.append(text)
    return pending, steps


def newcomer_reading(entries, ledger, cycle):
    """What the gate's Newcomer check would still ask for, read in the delivery's tree as the gate reads it, so status
    never says ready for gate before the newcomer ran; None when it passes, once the delivery is integrated, or when
    the tree cannot be read (advice from the gate's check never breaks status)."""
    import gate
    base, here = entries[0].get("base"), os.getcwd()
    if not base or landed(entries, ledger):
        return None
    try:
        os.chdir(delivery_tree(ledger, entries))
        number, old = gate.version(base)[2:]
        ok, detail = gate.newcomer({"runs": cycle}, base, number, old)
    except Exception:  # noqa: BLE001  a CLAUDE.md the gate itself refuses is the gate's to report
        return None
    finally:
        os.chdir(here)
    return None if ok else detail


def cycle_from(entries, groups):
    previous = groups[-2] if len(groups) > 1 else []
    return (previous[-1].get("head") or None) if previous else entries[0].get("base")


def archive_path(ledger, slug):
    name = "ledger-" + re.sub(r"[^\w.-]+", "-", slug or "delivery")
    stem = os.path.join(os.path.dirname(os.path.abspath(ledger)), name)
    path, number = stem + ".jsonl", 1
    while os.path.exists(path):
        number += 1
        path = f"{stem}-{number}.jsonl"
    return path


def next_path(ledger, slug):
    return os.path.join(os.path.dirname(os.path.abspath(ledger)), "next-" + re.sub(r"[^\w.-]+", "-", slug) + ".jsonl")


def queued(ledger):
    """The deliveries in preparation beside this ledger: [(path, entries)], by file name."""
    folder = os.path.dirname(os.path.abspath(ledger))
    names = sorted(name for name in os.listdir(folder) if name.startswith("next-") and name.endswith(".jsonl")) \
        if os.path.isdir(folder) else []
    return [(path, read(path)) for path in (os.path.join(folder, name) for name in names)]


def preparing(entries):
    return bool(entries) and entries[0]["type"] == "start" and bool(entries[0].get("next"))


def preparation_only(args):
    """A delivery in preparation takes only its spec and plan rounds and what goes with them; no code yet."""
    if args.command in ("start", "capacity", "history"):
        return
    entries = read(args.ledger)
    if not preparing(entries):
        return
    review = getattr(args, "task", "") in ("spec", "plan")
    if args.command in ("measure", "note", "defer", "resolve", "validate", "plan", "sensitive", "status",
                        "board") or (
            args.command in ("waive", "extend") and review) or (
            args.command == "add" and (review and args.agent == "reviewer" or args.agent == "discovery")):
        return
    slug = entries[0].get("slug")
    approved = any(entry["type"] == "plan" for entry in entries)
    if approved and (args.command == "claim" or args.command == "release" or (
            args.command == "add" and args.agent == "dev" and args.task in in_flight(entries))):
        return
    if args.command == "claim" and not approved:
        sys.exit(f"{slug} is in preparation and its plan is not approved yet: record it with plan --path <plan>, then a "
                 f"task that collides with nothing of the current delivery may start; the rest waits for start --slug "
                 f"{slug} --archive")
    sys.exit(f"{slug} is in preparation: only its spec and plan rounds go in {args.ledger}; its code starts once the "
             f"current delivery reaches the gate, with start --slug {slug} --archive")


def start(args):
    base = git_head(args.base, args.ledger)
    if base is None:
        sys.exit(f"not a commit: {args.base}")
    where = os.path.dirname(os.path.abspath(args.ledger))
    named = {"base_ref": args.base} if git_ok(where if os.path.isdir(where) else None, "show-ref", "--verify",
                                              "--quiet", "refs/heads/" + args.base) is not None else {}
    tree = {"worktree": os.path.abspath(args.worktree)} if args.next and args.worktree else {}
    current = git_ok(where if os.path.isdir(where) else None, "branch", "--show-current")
    named.update({"branch": current} if current and current != args.base else {})
    if args.next:
        target = next_path(args.ledger, args.slug)
        if os.path.exists(target):
            with open(target, encoding="utf-8") as handle:
                lines = handle.read().splitlines()
            opening = json.loads(lines[0])
            if not tree or opening.get("worktree"):
                sys.exit(f"{args.slug} is already in preparation in {target}"
                         + (f", in the worktree {opening['worktree']}" if opening.get("worktree") else ""))
            with open(target, "w", encoding="utf-8", newline="\n") as handle:
                handle.write("\n".join([json.dumps({**opening, **tree}, ensure_ascii=False)] + lines[1:]) + "\n")
            print(f"{args.slug} prepares in the worktree {tree['worktree']}: no leftover of this delivery")
            return
        write(target, {"type": "start", "slug": args.slug, "base": base, **named, "plan": args.plan, "next": True,
                       "interface": NEEDS_INTERFACE, **tree})
        if board_config(target)["state"] == "on":
            board_identify(target)
        print(f"preparing {args.slug} in {target}: pass --ledger {target} to its spec and plan rounds (add, measure, "
              f"note, defer); its code starts once this delivery reaches the gate, with start --slug {args.slug} "
              "--archive")
        return
    entries = read(args.ledger)
    if entries and not args.archive:
        sys.exit(f"{args.ledger} already has a delivery ({entries[0].get('slug')}); "
                 "run start --archive to move it to ledger-<slug>.jsonl and start fresh")
    beside = board_ledgers(args.ledger)[0] if os.path.isdir(where) else []  # read before anything is written
    shown = board_config(args.ledger)
    late = {} if shown["state"] != "on" else {"board_late": 0 if autonomous(entries) else sum(
        len(items) for path, _, items, _ in board_owed(beside, shown["types"])
        if not os.path.basename(path).startswith("next-"))}
    if entries:
        target = archive_path(args.ledger, entries[0].get("slug"))
        os.replace(args.ledger, target)
        print(f"archived {entries[0].get('slug')} to {target}")
    carry, read_reports = carried(args.ledger)
    if read_reports:
        late["reports"] = read_reports
    prepared = next_path(args.ledger, args.slug)
    if os.path.exists(prepared):
        with open(prepared, encoding="utf-8") as handle:
            lines = [line for line in handle.read().splitlines() if line.strip()]
        opening = {key: value for key, value in json.loads(lines[0]).items() if key not in ("next", "worktree")}
        opening.pop("base_ref", None)
        opening.pop("branch", None)
        opening.update(base=base, **named, **late, plan=args.plan or opening.get("plan"),
                       promoted=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"))
        os.makedirs(os.path.dirname(os.path.abspath(args.ledger)), exist_ok=True)
        with open(args.ledger, "w", encoding="utf-8", newline="\n") as handle:
            handle.write("\n".join([json.dumps(opening, ensure_ascii=False)] + lines[1:]) + "\n")
        os.remove(prepared)
        print(f"promoted {args.slug} from {prepared} at {base[:12]}, its preparation kept")
    else:
        write(args.ledger, {"type": "start", "slug": args.slug, "base": base, **named, **late, "plan": args.plan,
                         "interface": NEEDS_INTERFACE})
        print(f"started {args.slug} at {base[:12]}")
    if shown["state"] == "on":
        board_identify(args.ledger)
    passed, offset, first = [], len(deferred(read(args.ledger))), {}
    for text, decision, report in carry:
        first.setdefault(MOVED_HERE.sub("", text), (decision, report))
    moved = [(bare, *rest) for bare, rest in first.items()]
    reports = ", ".join(dict.fromkeys(report for _, _, report in moved))
    for number, (bare, decision, report) in enumerate(moved, offset + 1):
        text = f"{bare} (moved here by {report})"
        brought, card = board_origin(beside, bare)
        target = MOVED_TO.match(decision)
        if target and target.group(1).lower() != args.slug.lower():
            write(args.ledger, {"type": "defer", "id": f"D{number}", "text": text, "recommend": decision, **brought})
            write(args.ledger, {"type": "resolve", "id": f"D{number}", "decision": decision})
            passed.append(f"- D{number} -> {target.group(1)}: {bare}")
        else:
            write(args.ledger, {"type": "defer", "id": f"D{number}", "text": text,
                                "recommend": f"decide whether this delivery takes it: {decision}", **brought})
        if card:
            write(args.ledger, {"type": "board", "marker": brought["marker"], **card, "item": f"D{number}"})
    if len(moved) > len(passed):
        print(f"carried {len(moved) - len(passed)} items moved to a later delivery from {reports}: each needs a decision "
              "before the gate (resolve --id)")
    if passed:
        print(f"passed on {len(passed)} item{'' if len(passed) == 1 else 's'} moved to another delivery, resolved as "
              "moved:\n" + "\n".join(passed))
    plans = published_plans(args.ledger, args.slug, read(args.ledger)[0].get("plan"))
    if plans:
        print("plans of published deliveries, to remove in this branch's first commit (each stays in the commit of its "
              "version): git rm " + " ".join(shlex.quote(path) for path, _ in plans))
        for path, citing in plans:
            if citing:
                print(f"- {path} is cited by {', '.join(citing)}: take what still holds to the document that cites it")


def carried(ledger):
    """The items the quality reports moved to a later delivery, [(text, decision, report path)], and the reports read
    or already read by the latest one's delivery, the only ones the gate may remove. The items come from the
    latest report, the one git added last (two reports of one day sort by slug, and a clone keeps no file times), else
    the last by name, then from each report the base in the latest one's header did not have: a delivery that ran in
    parallel, whose items no start read. A decision starts at the first arrow followed by "moved to", in any case."""
    root = project_root(ledger)
    folder = os.path.join(root, *QUALITY_REPORTS.split("/"))
    names = sorted(name for name in os.listdir(folder) if name.endswith(".md")) if os.path.isdir(folder) else []
    if not names:
        return [], []
    listed = git_ok(root, "log", "-1", "--diff-filter=A", "--format=", "--name-only", "-z", "--", QUALITY_REPORTS) or ""
    added = [os.path.basename(path) for path in listed.split("\0")]
    latest = max((name for name in added if name in names), default=names[-1])
    with open(os.path.join(folder, latest), encoding="utf-8") as handle:
        header = REPORT_RANGE.search(handle.read(500))
    seen = git_ok(root, "ls-tree", "--name-only", "-z", header.group(1), QUALITY_REPORTS + "/") if header else None
    seen = None if seen is None else [os.path.basename(path) for path in seen.split("\0")]
    others = [] if seen is None else [name for name in names if name != latest and name not in seen]
    moved = []
    for name in [latest] + others:
        section = False
        with open(os.path.join(folder, name), encoding="utf-8") as handle:
            for line in handle:
                if line.startswith("## "):
                    section = line.strip() == "## Deferred"
                elif section and (match := MOVED.fullmatch(line.strip())):
                    moved.append((*match.groups(), f"{QUALITY_REPORTS}/{name}"))
    return moved, [f"{QUALITY_REPORTS}/{name}" for name in ([latest] if seen is None else names)]


def published_plans(ledger, slug, plan):
    """[(plan, files that cite it)] of the deliveries whose quality report is already there: the report and the plan
    share the slug, so a plan written for a later delivery is not one. The plan of this delivery and those of the
    deliveries in preparation stay."""
    root = project_root(ledger)
    folder = os.path.join(root, *QUALITY_REPORTS.split("/"))
    used = [plan, f"docs/plans/{slug}.md"] + [entry.get("plan") for _, entries in queued(ledger) for entry in entries]
    used = {os.path.normcase(os.path.abspath(os.path.join(root, path))) for path in used if path}
    slugs = {match.group(1) for match in map(REPORT_NAME.fullmatch, os.listdir(folder) if os.path.isdir(folder) else [])
             if match}
    found = []
    for path in sorted(f"docs/plans/{slug}.md" for slug in slugs):
        full = os.path.join(root, path)
        if os.path.isfile(full) and os.path.normcase(os.path.abspath(full)) not in used:
            citing = git_ok(root, "-c", "core.quotePath=false", "grep", "-lF", path[len("docs/"):], "--", ".", ":!docs/plans", ":!" + QUALITY_REPORTS)
            found.append((path, (citing or "").splitlines()))
    return found


def seconds(text):
    match = DURATION.fullmatch(text.strip()) if text and text.strip() else None
    if not match or not any(match.groups()):
        sys.exit(f"--seconds must look like 90, 12m, 1h5m or 12m30s, not {text!r}")
    hours, minutes, rest, bare = (int(part or 0) for part in match.groups())
    total = hours * 3600 + minutes * 60 + rest + bare
    if total == 0:
        sys.exit("--seconds 0 is no measurement: leave it out when the run went unmeasured")
    return total


def tally(flag, names, text, total):
    """<name>=N,... counts that must add up to total, every finding counted once (--origin)."""
    counts = {}
    for item in filter(None, (part.strip() for part in (text or "").split(","))):
        name, _, number = (piece.strip() for piece in item.partition("="))
        if name not in names or not number.isdigit():
            sys.exit(f"{flag} takes <name>=N with name one of {', '.join(names)}, not {item!r}")
        counts[name] = counts.get(name, 0) + int(number)
    if sum(counts.values()) != total:
        sys.exit(f"{flag} must count every finding once: {sum(counts.values())} counted, {total} findings")
    return counts


def usage_files(ledger):
    folder = os.path.dirname(os.path.abspath(ledger))
    # each session's mod writes its own account's windows; usage.json is an older mod's, or a session with none yet
    own = os.path.join(folder, f"usage-{os.environ.get('CLAUDE_CODE_SESSION_ID', '')}.json")
    usage = own if os.environ.get("CLAUDE_CODE_SESSION_ID") and os.path.exists(own) else os.path.join(folder, "usage.json")
    return usage, os.path.join(os.path.dirname(folder), "CLAUDE.local.md")


def usage_settings(path):
    """CLAUDE.local.md thresholds: a value counts only when it starts with a backtick (a placeholder starts with _()."""
    found = {"economy": 60, "five_hour": 85, "seven_day": 95, "always": False}
    labels = {"economia a partir de quanto uso, em %": "economy",
              "pausa a partir de quanto uso da janela de 5 horas, em %": "five_hour",
              "pausa a partir de quanto uso da semana, em %": "seven_day", "sempre economico": "always"}
    try:
        with open(path, encoding="utf-8") as handle:
            rows = handle.read().splitlines()
    except (OSError, ValueError):
        return found
    for row in rows:
        plain = "".join(c for c in unicodedata.normalize("NFD", row.lower()) if not unicodedata.combining(c))
        for label, key in labels.items():
            head, colon, rest = plain.partition(":")
            if colon and head.strip(" -*") == label and rest.strip().startswith("`"):
                value = rest.strip()[1:].partition("`")[0].strip()
                if key == "always":
                    found[key] = value in ("sim", "yes")
                elif re.fullmatch(r"\d+(\.\d+)?", value) and 1 <= float(value) <= 100:
                    found[key] = float(value)
    return found


def usage_windows(ledger):
    """The windows of usage.json still valid, and whether the file was unreadable. Never raises."""
    path = usage_files(ledger)[0]
    if not os.path.exists(path):
        return {}, False
    try:
        try:
            with open(path, encoding="utf-8") as handle:
                data = json.load(handle)
        except ValueError:  # the mod's write is not atomic: a half-written file may be valid a moment later
            time.sleep(0.2)
            with open(path, encoding="utf-8") as handle:
                data = json.load(handle)
        now, valid = datetime.datetime.now(datetime.timezone.utc), {}
        for name in ("five_hour", "seven_day"):
            item = data["windows"].get(name)
            if (not isinstance(item, dict) or isinstance(item.get("percent"), bool)
                    or not isinstance(item.get("percent"), (int, float))):
                continue
            reset = reset_at(item)
            if reset is None or reset > now:
                valid[name] = {"percent": item["percent"], "resets_at": item.get("resets_at")}
        return valid, False
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}, True


def reset_at(item):
    """When the window resets, or None when unknown (null, missing or unreadable): the window then counts as valid.
    Z and any fraction are normalized first, as fromisoformat before Python 3.11 rejects both."""
    text = re.sub(r"\.(\d+)", lambda m: "." + m.group(1)[:6].ljust(6, "0"), str(item.get("resets_at") or ""))
    try:
        reset = datetime.datetime.fromisoformat(re.sub(r"[zZ]$", "+00:00", text.strip()))
    except ValueError:
        return None
    return reset if reset.tzinfo else reset.replace(tzinfo=datetime.timezone.utc)


def usage_margins(entries):
    """Per window, the largest of the last 5 positive deltas between consecutive usage snapshots of the runs of the
    same window, the one resetting at the same time within 10 minutes (a negative delta is a reset in between; a
    snapshot of another account's window is no delta); 0 with none. A run with no usage_resets (older ledgers) pairs
    only with another such run."""
    last, deltas = {}, {}
    for entry in runs(entries):
        resets = entry.get("usage_resets") or {}
        for name, percent in (entry.get("usage") or {}).items():
            if isinstance(percent, bool) or not isinstance(percent, (int, float)):
                continue
            reset = reset_at({"resets_at": resets.get(name)}) if "usage_resets" in entry else "unknown"
            seen = last.setdefault(name, [])
            same = next((pair for pair in reversed(seen) if pair[0] == reset or (
                isinstance(pair[0], datetime.datetime) and isinstance(reset, datetime.datetime)
                and abs((pair[0] - reset).total_seconds()) <= 600)), None)
            if same and percent > same[1]:
                deltas.setdefault(name, []).append(percent - same[1])
            if same:
                seen.remove(same)
            seen.append((reset, percent))
    return {name: max(found[-5:]) for name, found in deltas.items()}


def usage_advice(windows, settings, margins=None):
    margins = margins or {}
    economy = next((f"{name} at {int(item['percent'])}%" for name, item in windows.items()
                    if item["percent"] >= settings["economy"]), None)
    economy = economy or ("always (CLAUDE.local.md)" if settings["always"] else None)
    over = [(name, item) for name, item in windows.items()
            if item["percent"] + margins.get(name, 0) >= settings[name]]
    name, item = max(over, key=lambda pair: reset_at(pair[1]) or EARLIEST) if over else (None, None)
    wait = None
    if name:
        reset = reset_at(item)
        now = datetime.datetime.now(datetime.timezone.utc)
        wait = {"window": name, "percent": item["percent"], "margin": margins.get(name, 0),
                "resets_at": item["resets_at"],
                "seconds_left": max(0, int((reset - now).total_seconds())) if reset else None}
    if not windows and not economy:
        return None
    return {"windows": windows, "economy": economy, "wait": wait}


def diff_size(old, new, cwd):
    if not old or not new:
        return None
    result = subprocess.run(["git", "diff", "--numstat", old, new], capture_output=True, text=True, cwd=cwd)
    if result.returncode != 0:
        return None
    size = {"files": 0, "added": 0, "removed": 0}
    for line in result.stdout.splitlines():
        added, removed = line.split(chr(9))[:2]
        size["files"] += 1
        size["added"] += int(added) if added.isdigit() else 0
        size["removed"] += int(removed) if removed.isdigit() else 0
    return size


def git_ok(cwd, *args):
    result = subprocess.run(["git", *args], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=cwd)
    return result.stdout.strip() if result.returncode == 0 else None


def task_range(entries, task, head, ledger):
    """The task's own commits as (start, end, folder): its worktree's tip when it has one, else the delivery head."""
    held = claims(entries).get(task)
    if held and held.get("worktree") and os.path.isdir(held["worktree"]):
        tree, end = held["worktree"], tip(held)
        start = git_ok(tree, "merge-base", head, end) if head and end else None
        # A tip already in the head (integrated by fast-forward before the add) is its own merge-base: no lines.
        if not start or start == end:
            start = held.get("origin") or start
        stored = [entry["tip"] for entry in entries if entry["type"] == "run" and entry.get("agent") == "dev"
                  and entry.get("task") == task and entry.get("tip")]
        if start and end and stored and git_ok(tree, "merge-base", "--is-ancestor", stored[-1], end) is not None \
                and git_ok(tree, "merge-base", "--is-ancestor", start, stored[-1]) is not None:
            start = stored[-1]
        return start, end, tree
    previous = [entry["head"] for entry in entries if entry["type"] == "run" and entry.get("head")]
    base = [entry.get("base") for entry in entries if entry["type"] == "start"]
    where = os.path.dirname(os.path.abspath(ledger))
    start = (held or {}).get("head") if held and not held.get("worktree") else None
    return start or (previous[-1] if previous else (base[-1] if base else None)), head, \
        where if os.path.isdir(where) else None


def task_diff(entries, task, head, ledger):
    """The size of the task's own commits and, for a worktree, the tip it was measured at."""
    start, end, cwd = task_range(entries, task, head, ledger)
    held = claims(entries).get(task)
    return diff_size(start, end, cwd), (end if held and held.get("worktree") and os.path.isdir(held["worktree"])
                                        else None)


def global_files_unrun(entries, args, head):
    """With "Interface no qa final: sim", the global files a fix's dev changed with no word on its interface run:
    each try at a screen every other screen inherits would otherwise reach the device only at the next qa round."""
    if (args.agent != "dev" or args.verdict not in DONE or not re.fullmatch(r"fix-\d+", args.task or "")
            or not INTERFACE_AT_END or args.interface_ran or args.interface_skipped):
        return []
    value = re.match(r"`([^`]+)`", comandos_value(args.ledger, GLOBAL_FILES_LINE))  # as the gate reads it
    globs = value.group(1).split() if value else []
    start, end, cwd = task_range(entries, args.task, head, args.ledger)
    try:
        names = git_ok(cwd, "-c", "core.quotepath=false", "diff", "--no-renames", "--name-only", start, end) \
            if globs and start and end else None
    except OSError:  # the worktree went away under the add
        names = None
    if not names:
        return []
    import gate  # the same glob reading as the gate's Full suite check
    try:
        patterns = [gate.glob_regex(pattern) for pattern in globs]
    except re.error:
        return names.splitlines()
    return [name for name in names.splitlines() if any(pattern.fullmatch(name) for pattern in patterns)]


def add(args):
    entries = read(args.ledger)
    if not entries:
        sys.exit("no delivery started: run start first")
    if args.verdict not in VERDICTS[args.agent]:
        sys.exit(f"{args.agent} verdict must be one of {', '.join(sorted(VERDICTS[args.agent]))}")
    if args.agent == "dev" and not args.task:
        sys.exit("dev runs need --task")
    if args.agent != "dev" and args.task and not (args.agent == "reviewer" and args.task in REVIEWS):
        sys.exit("--task on a reviewer run is spec, plan or security (one round of that review loop); qa runs take "
                 "none")
    if args.agent == "dev" and args.report:
        sys.exit("--report keeps the file of a reviewer or qa report; the dev's report is checked before integrating")
    if args.from_agent:
        found = transcript(args.from_agent)
        if args.agent == "dev" and not found:
            sys.exit(f"--from-agent {args.from_agent}: no transcript of that agent was found; add the run without "
                     "it, with --seconds and --tokens from its completion notification")
        if args.agent != "dev":
            saved = save_agent_report(args, entries, found)
            args.report = args.report or saved
        args.from_agent = args.from_agent.removeprefix("agent-")
        earlier = [entry for entry in entries if entry["type"] == "run" and entry.get("from_agent") == args.from_agent]
        span, used, args.measured_to = transcript_measure(found, max(
            (moment_of(entry.get("measured_to") or entry["at"]) for entry in earlier), default=None))
        args.seconds = str(span) if args.seconds is None and span else args.seconds
        args.tokens = used if args.tokens is None and used else args.tokens
    named = git_head(args.head, args.ledger) if args.head else None
    if args.head and not named:
        sys.exit(f"--head {args.head} is no commit here")
    if args.report and not saved_report(args.report, args.ledger):
        sys.exit(f"--report {args.report} is no file: an agent never saves its own report, so save it there yourself "
                 "and add the run naming the file you saved")
    if args.full and args.agent != "qa":
        sys.exit("--full marks a qa run of the project's full test command")
    if args.after_full and (args.agent != "qa" or args.full):
        sys.exit("--after-full marks a qa re-run after the full qa (never with --full)")
    if args.after_full and not any(entry["agent"] == "qa" and entry.get("full") for entry in runs(entries)):
        sys.exit("--after-full re-runs a fix after a qa --full: no qa run was added with --full")
    before_full = full_qa_blockers(entries, args.ledger) if args.full or args.after_full else []
    if before_full:
        sys.exit(("a qa re-run after the full qa comes after the fix's review: " if args.after_full else
                  "a delivery runs its full suite once, at its final head: ") + "; ".join(before_full))
    if args.interface and args.agent != "qa":
        sys.exit("--interface marks a qa run that ran the interface (Verificação de interface)")
    if args.interface_skipped and args.agent != "dev":
        sys.exit("--interface-skipped marks a dev run that did not run the interface flows its task changed")
    if args.interface_ran and args.agent != "dev":
        sys.exit("--interface-ran records how long a dev run spent running the interface flows its task changed")
    if args.interface_caught and not args.interface_ran:
        sys.exit("--interface-caught says the dev's interface run caught a failure: give --interface-ran too")
    if args.interface_ran and args.interface_skipped:
        sys.exit("--interface-ran and --interface-skipped exclude each other")
    unrun = global_files_unrun(entries, args, named or delivery_head(entries, args.ledger) or "")
    if unrun:
        sys.exit(f"{args.task} changed global files ({', '.join(unrun)}) and, with \"Interface no qa final: sim\", "
                 "its dev runs the flows that failed, in the format they failed in (none failed: 2 or 3 through what it "
                 "changed, as a Global: task does): add it with "
                 "--interface-ran <duration> from its Interface run: line, or --interface-skipped when it could not "
                 "run here")
    blocking = args.critical + args.important
    if args.agent in ("reviewer", "qa") and (args.verdict == "FAIL") != (blocking > 0):
        sys.exit("FAIL needs open Critical/Important findings (--critical or --important > 0) and PASS none")
    tree = (claims(entries).get(args.task) or {}).get("worktree") if args.agent == "dev" and args.verdict in DONE         else None
    held = holders(tree) if tree and os.path.isdir(tree) else []
    if held:
        sys.exit(f"still running from {tree}: {'; '.join(held)}. The manager stops what the dev started by that PID "
                 "(with its children), or tears the copy down as Execução em paralelo says when it is the copy's own, "
                 "then adds the run again")
    later = None
    if args.agent == "dev" and not FOLLOW_UP.fullmatch(args.task):
        groups = cycles(entries)
        cycle = groups[-1]
        later = later_cycle(entries, cycle, args.task) if cycle_state(cycle, interface=first(entries, groups))[1] else None
    entry = {"type": "run", "agent": args.agent, "task": args.task, "verdict": args.verdict, "open": blocking,
             "critical": args.critical, "important": args.important, "minor": args.minor,
             "origin": tally("--origin", ORIGINS, args.origin, blocking + args.minor),
             "head": named or delivery_head(entries, args.ledger) or ""}
    if later:
        entry["after"] = later
    if args.from_agent:
        entry["from_agent"] = args.from_agent
        if args.measured_to:
            entry["measured_to"] = args.measured_to
    if args.report:
        entry["report"] = args.report
    if args.report and args.agent == "qa":
        entry.update(qa_report(args, entries))
        entry["head"] = named or entry["tested"]
    elif args.report and not named:
        entry["head"] = reviewed_head(args) or entry["head"]
    if args.full:
        entry["full"] = True
    if args.after_full:
        entry["after_full"] = True
    if args.interface:
        entry["interface"] = True
    if args.interface_skipped:
        entry["interface_skipped"] = True
    if args.interface_ran:
        entry["interface_run"] = {"seconds": seconds(args.interface_ran), "caught": bool(args.interface_caught)}
    if args.seconds is not None:
        entry["seconds"] = seconds(args.seconds)
    if args.tokens is not None:
        if args.tokens == 0:
            sys.exit("--tokens 0 is no measurement: leave it out when the run went unmeasured")
        entry["tokens"] = args.tokens
    if args.agent == "dev":
        try:
            size, end = task_diff(entries, args.task, entry["head"], args.ledger)
        except (OSError, ValueError):
            size, end = None, None
        if size:
            entry["diff"] = size
            if end:
                entry["tip"] = end
    windows = usage_windows(args.ledger)[0]
    if windows:
        entry["usage"] = {name: item["percent"] for name, item in windows.items()}
        entry["usage_resets"] = {name: item.get("resets_at") for name, item in windows.items()}
    if NEEDS_INTERFACE and entries[0].get("interface") is False and not any(
            item["type"] == "interface" for item in entries):
        write(args.ledger, {"type": "interface"})  # when the line was first seen: the cycle open then needs it
    # this run's round: the loop before it plus itself (after a PASS the loop is empty again)
    round_number = len(review_loop(read(args.ledger), args.task)) + 1 if is_review(entry) else None
    write(args.ledger, entry)
    label = f"{args.agent}{' ' + args.task if args.task else ''}: {args.verdict}"
    if is_review(entry) or later:
        print(f"{label} (round {round_number})" if is_review(entry)
              else f"{label} (held for plan cycle {later}: integrate it once this cycle closes)")
        return
    written = read(args.ledger)
    # the cycle holding this run: a run that closes a cycle lets a held run open the next one after it
    last = runs(written)[-1] if runs(written) else None
    number = next((n for n, group in enumerate(cycles(written), 1) if any(r is last for r in group)), len(cycles(written)))
    print(f"{label} (cycle {number})")


def reviewed_head(args):
    """The commit at the end of the Range: line of a saved reviewer report, or None."""
    path = args.report if os.path.isfile(args.report) else os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(args.ledger))), args.report)
    try:
        text = open(path, encoding="utf-8", errors="replace").read()
    except OSError:
        return None
    match = re.search(r"(?im)^[ \t>*_-]*Range[*_]*:[*_]*[ \t]*`?[^\s`]*?\.\.([0-9a-f]{4,40})\b", text)
    return git_head(match.group(1), args.ledger) if match else None


HEARTBEAT_MINUTES = 30


def heartbeat(entries, auto):
    """In autonomous mode, how long since the latest tick (or mode entry): {minutes, since} past 30, else None."""
    marks = [entry["at"] for entry in entries if entry["type"] in ("tick", "mode") and entry.get("at")]
    stopped = [entry["at"] for entry in entries if entry["type"] == "note" and entry.get("validar") and entry.get("at")]
    # stopped on a VALIDAR note with nothing in flight: autonomous.md deletes the heartbeat there
    if not auto or not marks or paused(entries) or (stopped and stopped[-1] > marks[-1] and not claims(entries)):
        return None
    try:
        since = datetime.datetime.fromisoformat(marks[-1])
    except ValueError:
        return None
    minutes = int((datetime.datetime.now(datetime.timezone.utc) - since).total_seconds() // 60)
    return {"minutes": minutes, "since": marks[-1]} if minutes > HEARTBEAT_MINUTES else None


def delivery_tree(ledger, entries):
    """Where the gate's checks read the delivery: the worktree the command runs in, when the ledger is the main
    worktree's, that worktree is of the same repository and it is no claim's in flight nor a preparation's worktree (the delivery
    branch may live in a worktree of its own); else the ledger's root, a front's own worktree included."""
    root = project_root(ledger)
    top = git_ok(None, "rev-parse", "--show-toplevel")
    if not top or memoria.key(root) != memoria_key(ledger):
        return root
    common = git_ok(top, "rev-parse", "--path-format=absolute", "--git-common-dir")
    # only claims in flight: a closed one (a fix-N run in the delivery's own worktree) no longer marks a task's tree
    others = {memoria.key(entry["worktree"]) for entry in claims(entries).values() if entry.get("worktree")}
    for _, prepared in queued(ledger):  # a preparation's worktree and its claims' live in next-<slug>.jsonl
        others |= {memoria.key(item["worktree"]) for item in prepared[:1] + list(claims(prepared).values())
                   if item.get("worktree")}
    if common and memoria.key(os.path.dirname(common)) == memoria_key(ledger) and memoria.key(top) not in others:
        return top
    return root


def full_qa_blockers(entries, ledger):
    """What must come before the delivery's only full qa run, at its final head, so the full suite runs once: the
    reviewer's PASS after the latest dev run, with no commit after its head that the gate's Reviewed check would ask a
    review for, the version raised as the gate's Version check wants it, the cleanup run or a note naming it skipped
    (with a plan), and every deferred item decided."""
    if preparing(entries):
        return []
    found = []
    done = runs(entries)
    last_dev = max((index for index, entry in enumerate(done) if entry["agent"] == "dev"), default=-1)
    reviewed = [index for index, entry in enumerate(done) if entry["agent"] == "reviewer"]
    if last_dev >= 0 and (not reviewed or done[reviewed[-1]]["verdict"] != "PASS" or open_fail(cycles(entries)[-1])
                          or not covers(done[reviewed[-1]], done[reviewed[-1] + 1:])):
        found.append("the reviewer has not PASSed after the latest dev run (manager step 6)")
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "foreman_gate", os.path.join(os.path.dirname(os.path.abspath(__file__)), "gate.py"))
    gate = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gate)
    root = delivery_tree(ledger, entries)
    base = entries[0].get("base")
    plans = [entry["plan"] for entry in entries if entry["type"] == "plan"]
    here = os.getcwd()
    try:
        os.chdir(root)
        if reviewed and not found:
            ok, detail = gate.reviewed({"reviewer": [done[reviewed[-1]]],
                                        "plan": plans[-1] if plans else entries[0].get("plan")})
            if not ok:
                found.append(f"reviewed: {detail}")
        if base and os.path.isfile("CLAUDE.md"):
            ok, detail = gate.version(base)[:2]
            if not ok:
                found.append(f"version: {detail}")
    finally:
        os.chdir(here)
    planned = entries[0].get("plan") or any(entry["type"] == "plan" for entry in entries)
    if planned and not any(entry["agent"] == "dev" and entry.get("task") == "cleanup" for entry in runs(entries)) and \
            not any(entry["type"] == "note" and "cleanup" in entry["text"].lower() for entry in entries):
        found.append("the cleanup task has not run and no note says why it was skipped (manager step 5)")
    found += [f"deferred {item['id']} has no decision (manager step 6)" for item in deferred(entries)
              if not item["decision"]]
    return found


def gate_run(args):
    if not read(args.ledger):
        sys.exit("no delivery started: run start first")
    failed = [name.strip() for name in (args.failed or "").split(",") if name.strip()]
    write(args.ledger, {"type": "gate", "verdict": args.verdict, "failed": failed,
                        **({"version": args.version} if args.version else {})})
    print(f"gate {args.verdict}" + (f": {', '.join(failed)}" if failed else ""))


def accepts(port):
    """Whether something on this machine still takes connections on the port, over IPv4 or IPv6."""
    for host in ("127.0.0.1", "::1"):
        try:
            socket.create_connection((host, port), timeout=0.5).close()
            return True
        except (OSError, ValueError, OverflowError):
            continue
    return False


def processes():
    """[(pid, parent pid, command line)] of this machine's processes; [] when they cannot be listed."""
    try:
        if os.name == "nt":
            script = ("[Console]::OutputEncoding = [Text.Encoding]::UTF8; Get-CimInstance Win32_Process | "
                      "ForEach-Object { \"$($_.ProcessId)`t$($_.ParentProcessId)`t"
                      "$($_.CommandLine -replace '[\\r\\n]+', ' ')\" }")
            out = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], timeout=10,
                                 stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
                                 errors="replace").stdout
            rows = [line.rstrip("\r").split("\t", 2) for line in out.splitlines()]
            return [(int(row[0]), int(row[1] or 0), row[2]) for row in rows if len(row) == 3 and row[0].isdigit()]
        if os.path.isdir("/proc"):
            found = []
            for name in filter(str.isdigit, os.listdir("/proc")):
                try:
                    with open(f"/proc/{name}/cmdline", "rb") as handle:
                        command = handle.read().replace(b"\0", b" ").decode("utf-8", "replace")
                    with open(f"/proc/{name}/stat", encoding="utf-8", errors="replace") as handle:
                        parent = int(handle.read().rpartition(")")[2].split()[1])
                except (OSError, ValueError, IndexError):
                    continue
                found.append((int(name), parent, command))
            return found
        out = subprocess.run(["ps", "-axo", "pid=,ppid=,command="], capture_output=True, text=True, timeout=10,
                             stdin=subprocess.DEVNULL).stdout
        rows = [line.split(None, 2) for line in out.splitlines()]
        return [(int(row[0]), int(row[1]), row[2]) for row in rows if len(row) == 3 and row[0].isdigit()]
    except (OSError, ValueError, subprocess.SubprocessError):
        return []


CALLER = re.compile(r"skills/manager.*(?<![\w-])ledger\.py", re.S)


def holders(path, found=None):
    """'PID <pid> (<command>)' for each process (of found, else listed now), other than this one, its ancestors and
    those calling this script, whose command line names path or a file in it: a server left up from a copy, listening
    or not, keeps Windows from
    removing its folder."""
    forms = set()
    for form in {path, os.path.abspath(path), os.path.realpath(path)}:
        form = form.replace("\\", "/").rstrip("/")
        forms.add(form)
        if re.match(r"[A-Za-z]:/", form):
            forms.add("/" + form[0].lower() + form[2:])
    pattern = re.compile(r"(?<![\w.-])(?:" + "|".join(map(re.escape, sorted(forms))) + r")(?![\w.-])",
                         re.IGNORECASE if os.name == "nt" else 0)
    found = processes() if found is None else found
    parents = {pid: parent for pid, parent, _ in found}
    mine, pid = set(), os.getpid()
    while pid and pid not in mine:
        mine.add(pid)
        pid = parents.get(pid)
    return [f"PID {pid} ({command.strip()[:120]})" for pid, _, command in found
            if pid not in mine and pattern.search(command.replace("\\", "/"))
            and not CALLER.search(command.replace("\\", "/"))]


def qa_report(args, entries):
    """The tested commit of a saved qa report, refused when a line of qa.md's report is missing or disagrees; stale
    when it is neither the latest dev run's head or later nor its tip or later (qa was dispatched before that run, as
    before a fix), a run held for a later plan cycle left out."""
    path = args.report if os.path.isfile(args.report) else os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(args.ledger))), args.report)
    text = open(path, encoding="utf-8", errors="replace").read()
    found = {key: value.strip() for key, value in re.findall(
        r"(?im)^[ \t>*_-]*(" + "|".join(QA_LINES) + r")[*_]*:[*_]*[ \t]*(.*)$", text)}
    found = {key.capitalize(): value for key, value in found.items()}
    missing = [key + ":" for key in QA_LINES if key not in found]
    if missing:
        sys.exit(f"{args.report} lacks {', '.join(missing)} of qa.md's report: save the report as qa wrote it, or send "
                 "qa back for the lines it left out")
    said = found["Verdict"].split()[0].strip("*_`.,;:!") if found["Verdict"] else ""
    if said.upper() != args.verdict:
        sys.exit(f"{args.report} says Verdict: {said or '(nothing)'}, not {args.verdict}")
    ports = re.search(r"(?i)\bports:\s*(none\b|\d[\d,\s]*)", found["Processes"]) or re.search(
        r"(?im)^[ \t>*_-]*processes[*_]*:.*\n[ \t>*_-]*ports[*_]*:[*_]*[ \t]*(none\b|\d[\d, \t]*)", text)
    if not ports:
        sys.exit(f"{args.report} gives no ports: in its Processes: line: qa names each port it started a server on, "
                 "or ports: none")
    listening = [port for port in re.findall(r"\d+", ports.group(1)) if accepts(int(port))]
    if listening:
        sys.exit(f"port {', '.join(listening)} named in {args.report} still accepts connections: stop the server qa "
                 "started there by the PID that listens on it (with its children), then add the run again")
    commit = found["Commit"].split()[0].strip("`") if found["Commit"] else ""
    tested = git_head(commit, args.ledger) if commit else None
    if not tested:
        sys.exit(f"{args.report} gives Commit: {commit or '(nothing)'}, which is no commit here")
    held = {id(entry) for entry in held_runs(entries)}
    devs = [entry for entry in runs(entries) if entry["agent"] == "dev" and entry.get("head") and id(entry) not in held]
    where = os.path.dirname(os.path.dirname(os.path.abspath(args.ledger)))
    # a claimed worktree's dev run records the ledger worktree's head, main when the delivery has its own worktree
    stale = bool(devs) and all(subprocess.run(["git", "merge-base", "--is-ancestor", commit, tested],
                                              capture_output=True, cwd=where).returncode == 1
                               for commit in filter(None, (devs[-1]["head"], devs[-1].get("tip"))))
    return {"tested": tested, **({"stale": True} if stale else {})}


def claims(entries):
    held = {}
    for entry in entries:
        if entry["type"] == "claim":
            held[entry["task"]] = entry
        elif entry["type"] == "release" or (entry["type"] == "run" and entry["agent"] == "dev"):
            held.pop(entry.get("task"), None)
    return held


def in_flight(entries):
    return {task: entry["at"] for task, entry in claims(entries).items()}


def place(entry, separator):
    origin = (entry.get("origin") or "")[:12]
    tree = f" in {entry['worktree']}" if entry.get("worktree") else ""
    return tree + (f"{separator if tree else ' '}from {origin}" if origin else "")


def tip(entry):
    tree = entry.get("worktree")
    return git_head(tree=tree) if tree and os.path.isdir(tree) else None


def after_full(full, ledger, rerun=None, head="HEAD"):
    """The files changed from the latest qa --full's head, or from its --after-full re-run's when that PASSed, to the
    delivery head (docs/ aside), or None with none: the gate's Full suite check asks for a qa re-run over them."""
    if not full or not full.get("head"):
        return None
    since = rerun["head"] if rerun and rerun.get("verdict") == "PASS" and rerun.get("head") else full["head"]
    result = subprocess.run(["git", "diff", "--no-renames", "--name-only", since, head], capture_output=True, text=True,
                            cwd=os.path.dirname(os.path.abspath(ledger)))
    changed = [name for name in result.stdout.splitlines()
               if name and not name.startswith("docs/")] if result.returncode == 0 else []
    return changed or None


def landed(entries, ledger):
    """The base branch the delivery is already in, or None. The latest gate is READY and no run came after it, the
    delivery's branch is not the base itself, and either its tip (else the latest run's head) is in the base branch
    (start's --base, else the remote's default, else main), locally or on origin, or the branch is gone (a squash or
    rebase merge, the branch deleted after it)."""
    gates = [index for index, entry in enumerate(entries) if entry["type"] == "gate"]
    ran = [index for index, entry in enumerate(entries) if entry["type"] == "run" and entry.get("head")]
    if not gates or entries[gates[-1]].get("verdict") != "READY" or not ran or ran[-1] > gates[-1]:
        return None
    where = os.path.dirname(os.path.abspath(ledger))
    base = entries[0].get("base_ref") or (git_ok(where, "symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD")
                                          or "/main").partition("/")[2]
    branch = entries[0].get("branch")
    if branch == base:
        return None
    tip = git_head(f"refs/heads/{branch}", ledger) if branch else None
    if branch and tip is None:
        return base
    head = tip or entries[ran[-1]]["head"]
    return base if any(git_ok(where, "merge-base", "--is-ancestor", head, ref) is not None
                       for ref in (f"refs/heads/{base}", f"refs/remotes/origin/{base}")) else None


def moved(entry, head):
    return bool(entry.get("origin") and head and entry["origin"] != head)


def waiting(entry, now=None):
    """Minutes since the claim was written, or None when its timestamp is unreadable."""
    try:
        at = datetime.datetime.fromisoformat(entry["at"])
    except (KeyError, TypeError, ValueError):
        return None
    now = now or datetime.datetime.now(datetime.timezone.utc)
    return max(0, int((now - at).total_seconds() // 60))


def committed(entry, head):
    """True when the delivery head moved since a claim with no worktree: the dev commits straight on the branch."""
    return bool(not entry.get("worktree") and entry.get("head") and head and entry["head"] != head)


STOP_FIRST = "stop what still runs from it (by the PID of its port), then "


def leftovers(entries, ledger, head, testing=False):
    """Copies left after their task was integrated: worktrees and folders of the copies, and their branches.
    testing: an agent may be writing an output folder that has no copy (a qa on the main worktree)."""
    where = os.path.dirname(os.path.abspath(ledger))
    common = git_ok(where, "rev-parse", "--path-format=absolute", "--git-common-dir") if os.path.isdir(where) else None
    if not common or not head:
        return []
    root = os.path.dirname(common)
    norm = lambda path: os.path.normcase(os.path.realpath(path))
    copies = os.path.normpath(os.path.join(os.path.dirname(root), "_temp", os.path.basename(root) + "-worktrees"))
    homes = (norm(copies) + os.sep, norm(os.path.join(root, ".claude", "worktrees")) + os.sep)
    held = {norm(entry["worktree"]) for entry in claims(entries).values() if entry.get("worktree")}
    held.add(norm(os.path.dirname(where)))  # the ledger's own worktree: a front's tree and branch are its delivery
    for _, prepared in queued(ledger):  # a preparation's own worktree and its claims' are its work, even clean
        held |= {norm(item["worktree"]) for item in prepared[:1] + list(claims(prepared).values())
                 if item.get("worktree")}
    integrated = lambda rev: git_ok(root, "merge-base", "--is-ancestor", rev, head) is not None
    found, trees, busy = [], set(), set()
    for block in (git_ok(root, "worktree", "list", "--porcelain") or "").split("\n\n"):
        fields = dict(line.partition(" ")[::2] for line in block.splitlines())
        if "worktree" not in fields:
            continue
        path = norm(fields["worktree"])
        trees.add(path)
        branch = fields.get("branch", "")[11:]
        if path in held:
            busy.add(branch)
        elif path != norm(root) and integrated(fields.get("HEAD", "")):
            if git_ok(fields["worktree"], "status", "--porcelain"):
                busy.add(branch)  # work not committed yet, as the next delivery's spec and plan before its start
            elif path.startswith(homes):
                found.append({"kind": "worktree", "path": os.path.normpath(fields["worktree"]),
                              "branch": branch or None, "action": "tear the copy down as Execução em paralelo says, then git worktree remove it"})
    for name in sorted(os.listdir(copies)) if os.path.isdir(copies) else []:
        path = os.path.join(copies, name)
        owner = os.path.join(copies, name.partition("-saida")[0]) if "-saida" in name else None
        if owner and (testing or norm(owner) in trees):
            continue  # the output folder of a copy still there goes with it; one with no copy, with its agent's add
        inside = norm(path) + os.sep  # a folder holding a worktree (a script's copies one level down) is that work
        if os.path.isdir(path) and norm(path) not in trees and not os.path.exists(os.path.join(path, ".git")) \
                and not any(tree.startswith(inside) for tree in trees):
            found.append({"kind": "folder", "path": path, "branch": None,
                          "action": STOP_FIRST + "delete the folder"})
    running = processes() if found else []
    for item in found:
        held = holders(item["path"], running)
        if held:
            item["action"] = (f"stop {'; '.join(held)}, still running from it, then "
                              + item["action"].removeprefix(STOP_FIRST))
    base = entries[0].get("base")
    current = git_ok(root, "symbolic-ref", "--quiet", "--short", "HEAD")
    remote = (git_ok(root, "symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD") or "").partition("/")[2]
    busy |= {entries[0].get("base_ref"), remote} - {None, ""}  # the base branch and the remote's default may move on
    for line in (git_ok(root, "for-each-ref", "--format=%(refname:short) %(objectname)", "refs/heads") or "").splitlines():
        name, _, commit = line.partition(" ")
        if name != current and name not in busy and integrated(commit) and not (
                base and git_ok(root, "merge-base", "--is-ancestor", commit, base) is not None):
            found.append({"kind": "branch", "path": None, "branch": name, "action": "git branch -d it"})
    return found


def touch_items(line):
    """The items of a Touches: line, comma- or semicolon-separated: a `quoted` item, or one with no quotes, read whole;
    a phrase that quotes inside its words ("the specs `e2e:x` lists", "`a.ts` and `b.ts`") gives only its quoted
    paths (a / or a .), never its words. A note in parentheses after a space ("(novo)") is no item, while parentheses
    inside a path stay."""
    items = []
    for piece in re.split(r"[,;](?=(?:[^`]*`[^`]*`)*[^`]*$)", line or ""):
        quoted = re.findall(r"`([^`]+)`", piece)
        words = re.sub(r"(^|\s)\([^)]*\)", " ", re.sub(r"`[^`]+`", "", piece)).strip(" .")
        items += [words] if not quoted else quoted if not words else [q for q in quoted if re.search(r"[/.]", q)]
    return [item.strip().removeprefix("./") for item in items if item.strip(" .")]


def overlaps(one, other):
    """Two Touches: items meet: the same path, or a folder ending in / and what is inside it. A module doc
    (docs/modulos/NN-*.md) meets nothing: tasks that share one run together, and the manager merges it on integrating."""
    if any(re.fullmatch(r"docs/modulos/\d+-[^/]+\.md", item) for item in (one, other)):
        return False
    return one == other or any(a.endswith("/") and b.startswith(a) for a, b in ((one, other), (other, one)))


def collisions(args, entries):
    """Why a task of a delivery in preparation collides with the current delivery beside it: [text], empty when not."""
    text = plan_text(entries, args.ledger)
    if not text:
        sys.exit("the plan of this preparation is not found from here, the ledger's root or its worktree: give "
                 "plan --path its absolute path")
    touches = touch_items(plan_field(text, args.task, "Touches"))
    if not touches:
        sys.exit(f"{args.task} has no Touches: line in the plan, so nothing says it does not collide with the current "
                 "delivery: it waits for the promotion")
    current = os.path.join(os.path.dirname(os.path.abspath(args.ledger)), os.path.basename(LEDGER))
    present = read(current) if os.path.exists(current) else []
    if not present:
        return []
    slug, root = present[0].get("slug"), os.path.dirname(os.path.dirname(current))
    changed = subprocess.run(["git", "diff", "--name-only", present[0].get("base") or "HEAD", "HEAD"], cwd=root,
                             capture_output=True, text=True)
    found = [f"{item} (changed by {slug}: {name})" for name in changed.stdout.splitlines() if changed.returncode == 0
             for item in touches if overlaps(item, name)]
    done = {entry["task"] for entry in runs(present) if entry["agent"] == "dev" and entry["verdict"] in DONE}
    todo = [task for tasks in plan_cycles(present).values() for task in tasks if task not in done]
    todo += [task for task in in_flight(present) if task not in todo]
    return found + crossings(touches, plan_text(present, current), todo, f" of {slug}")


def crossings(touches, text, tasks, where=""):
    """Each item of touches that meets the Touches: line of one of tasks in the plan text, as "<item> (<task> touches
    <other>)"; a task with no Touches: line meets nothing."""
    return [f"{item} ({task}{where} touches {other})" for task in tasks
            for other in touch_items(plan_field(text, task, "Touches")) for item in touches if overlaps(item, other)]


def claim(args):
    entries = read(args.ledger)
    if not entries:
        sys.exit("no delivery started: run start first")
    if preparing(entries):
        found = collisions(args, entries)
        if found:
            sys.exit(f"{args.task} collides with the current delivery: {'; '.join(found)}; it waits for the promotion")
    held = in_flight(entries)
    if args.task in held:
        sys.exit(f"{args.task} is already claimed ({held[args.task]}): its dev run is in flight; "
                 f"if that run was lost, release --task {args.task}")
    text = plan_text(entries, args.ledger)
    crossed = crossings(touch_items(plan_field(text, args.task, "Touches")), text, held)
    if crossed:
        sys.exit(f"{args.task} collides with a task in flight: {'; '.join(crossed)}; it waits for that task's add")
    groups = cycles(entries)
    state = cycle_state(groups[-1], interface=first(entries, groups))[0]
    done = state["tasks"].get(args.task)
    if done and done["verdict"] in DONE:
        sys.exit(f"{args.task} is already done in cycle {len(groups)}: use a new task id (fix-N for a fix round)")
    where = {}
    if FIX_TASK.fullmatch(args.task):
        if not args.why:
            sys.exit(f"a fix-N says why it opens: --why {'|'.join(FIX_REASONS)}")
        # fix_owed also sees a FAIL that a pending BLOCKED or NEEDS_CONTEXT run hides from the steps
        if args.why == "finding" and not any(step["step"] == "fix" for step in state["steps"]) and not fix_owed(
                groups[-1]):
            sys.exit("no reviewer or qa FAIL is open in this cycle: a Minor or a finding left for later waits for the "
                     "finishing fix of step 5 (--why finishing), or is deferred")
        where["why"] = args.why
    elif args.why:
        sys.exit("--why is for a fix-N")
    if args.worktree:
        if not os.path.isdir(args.worktree):
            sys.exit(f"--worktree {args.worktree} is no directory")
        where["worktree"] = os.path.abspath(args.worktree)
    if args.origin:
        where["origin"] = git_head(args.origin, args.ledger, where.get("worktree"))
        if where["origin"] is None:
            sys.exit(f"--origin is not a commit: {args.origin}")
    write(args.ledger, {"type": "claim", "task": args.task, **where, "head": delivery_head(entries, args.ledger) or ""})
    print(f"claimed {args.task}")


def release(args):
    if args.task not in in_flight(read(args.ledger)):
        sys.exit(f"{args.task} has no claim in flight")
    write(args.ledger, {"type": "release", "task": args.task})
    print(f"released {args.task}")


def paused(entries):
    state = None
    for entry in entries:
        if entry["type"] == "pause":
            state = {"text": entry["text"], "at": entry["at"]}
        elif entry["type"] == "resume":
            state = None
    return state


def since_pause(entries, ledger):
    """Commits on the delivery branch after the head the latest pause recorded (0 for a pause with none, older ledgers)."""
    mark = next((entry.get("head") for entry in reversed(entries) if entry["type"] == "pause"), None)
    head = delivery_head(entries, ledger) if mark else None
    if not head or head == mark:
        return 0
    result = subprocess.run(["git", "rev-list", "--count", f"{mark}..{head}"], capture_output=True, text=True,
                            cwd=os.path.dirname(os.path.abspath(ledger)))
    return int(result.stdout.strip()) if result.returncode == 0 and result.stdout.strip().isdigit() else 0


def uncommitted(held):
    found = []
    for task, entry in held.items():
        tree = entry.get("worktree")
        if not tree or not os.path.isdir(tree):
            continue
        result = subprocess.run(["git", "-C", tree, "status", "--porcelain"], capture_output=True, text=True)
        if result.returncode == 0 and result.stdout.strip():
            found.append(f'{task}: uncommitted work in {tree}: commit it there as "wip: {task} <what is done>" first')
    return found


def pause(args):
    entries = read(args.ledger)
    if not entries:
        sys.exit("no delivery started: run start first")
    if paused(entries):
        sys.exit(f"the delivery is already paused ({paused(entries)['text']}): resume first")
    dirty = uncommitted(claims(entries))
    if dirty:
        sys.exit("\n".join(dirty))
    write(args.ledger, {"type": "pause", "text": args.text, "head": delivery_head(entries, args.ledger)})
    print(f"paused: {args.text}")


def resume(args):
    entries = read(args.ledger)
    if not paused(entries):
        sys.exit("the delivery is not paused")
    write(args.ledger, {"type": "resume"})
    print("resumed")
    for task, entry in claims(entries).items():
        at = tip(entry)
        print(f"- {task}" + (f" in {entry['worktree']}" if entry.get("worktree") else "")
              + (f" at {at[:12]}" if at else ""))


def note(args):
    if not read(args.ledger):
        sys.exit("no delivery started: run start first")
    if args.blocked is not None and (args.validar or args.recommend):
        sys.exit("--blocked goes alone: its item is already VALIDAR and recommends that the user run the command")
    if args.recommend and not args.validar and args.blocked is None:
        sys.exit("--recommend goes with --validar: a plain note records what is already decided and waits for nobody")
    if args.validar and not args.recommend:
        sys.exit("--validar needs --recommend: say what you would decide and why, so the user reads the item and the "
                 "recommendation together")
    entry = {"type": "note", "text": args.text}
    if args.blocked is not None:
        command = " ".join(args.blocked.split())
        if not command:
            sys.exit("--blocked needs the exact command the permission mode refused")
        waiting = next((item for item in validar(read(args.ledger))
                        if item.get("blocked") == command and item["decision"] is None), None)
        if waiting:
            sys.exit(f"{command} is already {waiting['id']}, waiting for the user: never retry nor rephrase it")
        entry.update(validar=True, blocked=command, recommend=f"the user runs it: {command}")
    elif args.validar:
        entry["validar"] = True
        entry["recommend"] = args.recommend
    write(args.ledger, entry)
    print("noted (VALIDAR)" if entry.get("validar") else "noted")
    if paused(read(args.ledger)):
        print("the delivery is paused: if work restarted, resume first, so the clock and the runs record it")


def blocked(item):
    """A VALIDAR item's text, with the command the permission mode refused when it has one."""
    return item["text"] + (f" (blocked: {item['blocked']})" if item.get("blocked") else "")


def validar(entries):
    items, decisions = [], {}
    for entry in entries:
        if entry["type"] == "note" and entry.get("validar"):
            items.append({"id": f"V{len(items) + 1}", "text": entry["text"], "decision": None,
                          **({"blocked": entry["blocked"]} if entry.get("blocked") else {}), **advice_of(entry)})
        elif entry["type"] == "validate":
            decisions[entry["id"]] = entry["decision"]
    for item in items:
        item["decision"] = decisions.get(item["id"])
    return items


def measure(args):
    entries = read(args.ledger)
    if not entries:
        sys.exit("no delivery started: run start first")
    if args.agent == "dev" and not args.task:
        sys.exit("dev runs need --task")
    if args.agent != "dev" and args.task and not (args.agent == "reviewer" and args.task in REVIEWS):
        sys.exit("--task on a reviewer run is spec, plan or security (one round of that review loop); qa runs take none")
    numbers = {}
    if args.seconds is not None:
        numbers["seconds"] = seconds(args.seconds)
    if args.tokens is not None:
        numbers["tokens"] = args.tokens
    if not numbers:
        sys.exit("measure takes --seconds, --tokens or both, from the run's completion notification")
    if 0 in numbers.values():
        sys.exit("0 is no measurement: leave that number out while the run is unmeasured")
    which = f" of {args.task}" if args.task else ""
    # read() already folded the earlier measures in, so a run still missing a number is one no notification filled.
    found = [entry for entry in entries if entry["type"] == "run" and entry["agent"] == args.agent
             and (entry.get("task") or "") == args.task and entry.get("waived") is None]
    if not found:
        sys.exit(f"no {args.agent} run{which} in the ledger to complete")
    if args.at:
        named = [entry for entry in found if entry.get("at") == args.at]
        if not named:
            sys.exit(f"no {args.agent} run at {args.at}: status --json gives the at of each run, and a run the waive "
                     "dispensed takes no numbers")
        if len(named) > 1:
            # at is stamped to the second: runs that share one are indistinguishable here and to whoever reads it.
            sys.exit(f"{len(named)} {args.agent} runs share the at {args.at}: nothing here tells them apart, so leave "
                     "them unmeasured rather than put the numbers on a guess")
        target = named[0]
    else:
        open_runs = [entry for entry in found if any(entry.get(key) is None for key in numbers)]
        if not open_runs:
            sys.exit(f"every {args.agent} run{which} is already measured for {', '.join(numbers)}: the numbers come "
                     "from one completion notification, never a second guess")
        if len(open_runs) > 1:
            # Guessing moves the numbers of every later notification by one run, silently, for the whole delivery.
            sys.exit(f"{len(open_runs)} {args.agent} runs{which} are still missing {', '.join(numbers)}: pass --at "
                     "<timestamp> to name the one this notification completes "
                     f"({', '.join(entry['at'] for entry in open_runs)})")
        target = open_runs[0]
    already = [key for key in numbers if target.get(key) is not None]
    if already:
        sys.exit(f"that {args.agent} run is already measured ({', '.join(f'{key} {target[key]}' for key in already)}"
                 "): the numbers come from one completion notification, never a second guess")
    write(args.ledger, {"type": "measure", "agent": args.agent, "task": args.task, "at_run": target["at"], **numbers})
    print(f"measured {args.agent}{' ' + args.task if args.task else ''}: "
          + ", ".join(f"{key} {value}" for key, value in numbers.items()))


def validate(args):
    entries = read(args.ledger)
    if args.id not in {item["id"] for item in validar(entries)}:
        sys.exit(f"no VALIDAR item {args.id}")
    if not args.decision.strip():
        sys.exit("--decision needs the user's answer, not an empty text")
    write(args.ledger, {"type": "validate", "id": args.id, "decision": args.decision})
    print(f"{args.id} validated")


def waive(args):
    entries = read(args.ledger)
    if not entries:
        sys.exit("no delivery started: run start first")
    if args.task:
        if args.agent != "reviewer":
            sys.exit("--task names a spec, plan or security review loop, which only the reviewer runs")
        done = reviews(entries, args.task)
        if not done or done[-1]["verdict"] != "FAIL":
            sys.exit(f"the latest {args.task} review is not a FAIL: nothing to waive")
        failed = latest = done[-1]
    else:
        cycle = cycles(entries)[-1]
        done = [index for index, entry in enumerate(cycle) if entry["agent"] == args.agent]
        target = open_fail(cycle) if args.agent == "reviewer" else None  # it may sit under a PASS on another head
        at = next((index for index in done if cycle[index] is target), done[-1] if done else None)
        if at is None or cycle[at]["verdict"] != "FAIL":
            sys.exit(f"the latest {args.agent} run of the cycle is not a FAIL: nothing to waive")
        if at == done[-1] and any(entry["agent"] == "dev" and entry["verdict"] in DONE for entry in cycle[at + 1:]):
            sys.exit(f"the dev ran after that {args.agent} FAIL: run the {args.agent} on the fix to review it instead")
        failed = cycle[at]
        latest = cycle[done[-1]]  # under a later PASS the waiver keeps its head, for the gate's Reviewed check
    text = f"waived {args.agent} {args.task + ' ' if args.task else ''}FAIL: {args.reason}"
    write(args.ledger, {"type": "note", "text": text, **({"validar": True} if autonomous(entries) else {})})
    write(args.ledger, {"type": "run", "agent": args.agent, "task": args.task, "verdict": "PASS", "open": 0,
                        "critical": 0, "important": 0, "minor": 0, "origin": {}, "head": latest.get("head", ""),
                        "waived": args.reason, **({"waived_head": failed.get("head", "")} if latest is not failed
                                                  else {})})
    print(text)


def extend(args):
    entries = read(args.ledger)
    if not entries:
        sys.exit("no delivery started: run start first")
    if args.task:
        steps = review_state(entries, autonomous(entries))[1]
        if not any(step["step"] in ("stop", "ask", "waive") and step.get("task") == args.task for step in steps):
            sys.exit(f"the {args.task} review has not run out of rounds: nothing to extend")
        text = f"extra {args.task} review round: {args.reason}"
    else:
        groups = cycles(entries)
        cycle = groups[-1]
        state = cycle_state(cycle, autonomous(entries), extension(entries, cycle), first(entries, groups))[0]
        if not any(step["step"] in ("stop", "ask") for step in state["steps"]):
            sys.exit("the cycle has not run out of fix rounds: nothing to extend")
        text = f"extra fix round: {args.reason}"
    write(args.ledger, {"type": "note", "text": text, **({"validar": True} if autonomous(entries) else {})})
    write(args.ledger, {"type": "extend", **({"task": args.task} if args.task else {}), "reason": args.reason})
    print(text)


def plan(args):
    if not read(args.ledger):
        sys.exit("no delivery started: run start first")
    write(args.ledger, {"type": "plan", "plan": args.path})
    print(f"plan {args.path}")


def scope(args):
    if not read(args.ledger):
        sys.exit("no delivery started: run start first")
    tasks = [task.strip() for task in args.tasks.split(",") if task.strip()]
    write(args.ledger, {"type": "scope", "cycle": args.cycle, "tasks": tasks})
    print(f"cycle {args.cycle}: {len(tasks)} tasks" if tasks else f"cycle {args.cycle} removed from the scope")


def plan_cycles(entries):
    plan = {}
    for entry in entries:
        if entry["type"] == "scope":
            plan[entry["cycle"]] = entry["tasks"]
    return {cycle: tasks for cycle, tasks in plan.items() if tasks}


def later_cycle(entries, cycle, task):
    plan = plan_cycles(entries)
    names = list(plan)

    def position(name):
        return next((index for index, cycle_name in enumerate(names) if name in plan[cycle_name]), None)
    current = [position(entry["task"]) for entry in cycle if entry["agent"] == "dev" and not is_task(entry, FOLLOW_UP)]
    current = [index for index in current if index is not None]
    target = position(task)
    return names[target] if current and target is not None and target > current[-1] else None


def plan_text(entries, ledger):
    plans = [entry["plan"] for entry in entries if entry["type"] == "plan"] or [entries[0].get("plan")]
    roots = [entries[0]["worktree"]] if entries[0].get("worktree") else []  # a preparation's plan lives in its tree
    roots.append(os.path.dirname(os.path.dirname(os.path.abspath(ledger))))
    for path in ([plans[-1]] + [os.path.join(root, plans[-1]) for root in roots] if plans[-1] else []):
        try:
            return open(path, encoding="utf-8").read()
        except OSError:
            continue
    return ""


def plan_field(text, task, name):
    """The task's Goal:, Depends on: or Touches: line, from its heading to the next heading of the same level or above;
    a label with no value on its line takes the sub-items indented below it, each by its `quoted` paths or else whole,
    joined by commas."""
    heading = re.search(r"^(#+)[ \t]+[*_`]*" + re.escape(task) + r"(?![\w-]|\.\w)[^\n]*$", text, re.MULTILINE)
    if not heading:
        return None
    level = len(heading.group(1))
    rest = text[heading.end():]
    end = re.search(r"^#{1,%d}[ \t]" % level, rest, re.MULTILINE)
    section = rest[:end.start()] if end else rest
    field = re.search(r"^([ \t]*)(?:[-*+][ \t]+)?[*_]*" + name + r":[*_]*[ \t]*(.*)$", section, re.MULTILINE)
    if not field:
        return None
    if field.group(2).strip():
        return field.group(2).strip()
    items = []
    for line in section[field.end():].lstrip("\r\n").splitlines():
        item = re.match(r"([ \t]+)[-*+][ \t]+(.+)$", line)
        if not item or len(item.group(1)) <= len(field.group(1)):
            break
        items.append(", ".join(f"`{path}`" for path in re.findall(r"`([^`]+)`", item.group(2))) or item.group(2).strip())
    return ", ".join(items) or None


def plan_tasks(entries, plan, held, ledger):
    """Each task of the scope with its Goal:, Depends on: and state, for the progress table the manager shows."""
    text = plan_text(entries, ledger)
    done = {entry["task"] for entry in runs(entries) if entry["agent"] == "dev" and entry["verdict"] in DONE}
    known = {task for tasks in plan.values() for task in tasks}
    found = claims(entries)
    rows = []
    for cycle, tasks in plan.items():
        for task in tasks:
            depends = plan_field(text, task, "Depends on") if text else None
            row = {"task": task, "cycle": cycle, "goal": plan_field(text, task, "Goal") if text else None,
                   "depends": depends}
            needs = {word.rstrip(".") for word in re.split(r"[^\w.]+", depends or "")} & known
            if task in done:
                row["state"] = "done"
            elif task in held:
                row["state"], row["minutes"] = "running", waiting(found[task])
            else:
                row["state"] = "blocked" if needs - done else "todo"
            rows.append(row)
    return rows


def median_task_seconds(entries):
    spent = {}
    for entry in runs(entries):
        if entry["agent"] == "dev" and not is_task(entry, FOLLOW_UP) and entry.get("seconds") is not None:
            spent[entry["task"]] = spent.get(entry["task"], 0) + entry["seconds"]
    done = {entry["task"] for entry in runs(entries) if entry["agent"] == "dev" and entry["verdict"] in DONE}
    measured = [seconds for task, seconds in spent.items() if task in done]
    return statistics.median(measured) if measured else None


def progress(entries, closed, held, ledger):
    plan = plan_cycles(entries)
    if not plan:
        return None
    done = {entry["task"] for entry in runs(entries) if entry["agent"] == "dev" and entry["verdict"] in DONE}
    waiting = {id(entry) for entry in held_runs(entries)}
    latest = [entry["task"] for entry in runs(entries) if entry["agent"] == "dev" and not is_task(entry, FOLLOW_UP)
              and id(entry) not in waiting]
    names = list(plan)
    current = names[0]
    for task in latest + (list(held) if closed else []):
        current = next((cycle for cycle in names if task in plan[cycle]), current)
    cycles = [{"cycle": cycle, "tasks": tasks, "left": [task for task in tasks if task not in done]}
              for cycle, tasks in plan.items()]
    return {"cycles": cycles, "current": current, "position": names.index(current) + 1, "total": len(names),
            "tasks_left": sum(len(item["left"]) for item in cycles),
            "cycles_left": sum(1 for item in cycles if item["left"] or (item["cycle"] == current and not closed)),
            "tasks": plan_tasks(entries, plan, held, ledger), "median_task_seconds": median_task_seconds(entries)}


def autonomous(entries):
    modes = [entry["mode"] for entry in entries if entry["type"] == "mode"]
    return bool(modes) and modes[-1] == "autonomous"


def until_time(text):
    """--until: HH:MM, the next time this machine's clock shows it, or an ISO time with its offset; never a past one."""
    now = datetime.datetime.now().astimezone()
    clock = re.fullmatch(r"(\d{1,2}):(\d{2})", text.strip())
    try:
        if clock:
            at = now.replace(hour=int(clock.group(1)), minute=int(clock.group(2)), second=0, microsecond=0)
            at += datetime.timedelta(days=1 if at <= now else 0)
        else:
            at = datetime.datetime.fromisoformat(text.strip())
    except ValueError:
        at = None
    if at is None or at.tzinfo is None:
        sys.exit(f"--until takes HH:MM or an ISO time with its offset, not {text!r}")
    if at <= now:
        sys.exit(f"--until {text} is already past")
    return at.isoformat(timespec="seconds")


def mode(args):
    if args.until and args.mode != "autonomous":
        sys.exit("--until is the time the user is back, for autonomous mode only")
    if not read(args.ledger):
        sys.exit("no delivery started: run start first")
    until = until_time(args.until) if args.until else None
    if args.mode == "autonomous" and not until and not usage_windows(args.ledger)[0]:
        sys.exit("no account usage is recorded beside the ledger (the mod writes usage.json), so nothing would bound "
                 "the fix rounds, which have no limit in autonomous mode: ask the user the time they are back and "
                 "run mode autonomous --until <HH:MM>")
    write(args.ledger, {"type": "mode", "mode": args.mode, **({"until": until} if until else {})})
    print(f"mode {args.mode}" + (f" until {until}" if until else ""))


def approval_path(ledger):
    return os.path.join(os.path.dirname(os.path.abspath(ledger)), "approval.json")


def standing(ledger):
    """The user's standing approval to publish, {until, conditions, at}, or None."""
    try:
        with open(approval_path(ledger), encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and version_key(data.get("until")) else None


def version_key(text):
    match = re.fullmatch(r"v?([0-9]{1,9})\.([0-9]{1,9})\.([0-9]{1,9})", str(text or "").strip())
    return tuple(int(part) for part in match.groups()) if match else None


def approve(args):
    path = approval_path(args.ledger)
    if args.revoke:
        if os.path.exists(path):
            os.remove(path)
        print("standing approval revoked")
        return
    if not version_key(args.until) or not args.conditions:
        sys.exit("approve needs --until <x.y.z>, the last version it covers, and --conditions, the user's text")
    data = {"until": ".".join(map(str, version_key(args.until))), "conditions": args.conditions,
            "at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")}
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(data, handle, ensure_ascii=False)
    print(f"standing approval up to v{data['until']}: {data['conditions']}")


NIGHT_RUNS = {"dev": "dev", "reviewer": "reviewer", "qa": "qa", "qa_full": "qa --full"}


def night(entries):
    """The time the user is back, while the latest mode entry is autonomous with one: which runs still fit before it."""
    modes = [index for index, entry in enumerate(entries) if entry["type"] == "mode"]
    latest = entries[modes[-1]] if modes else {}
    if latest.get("mode") != "autonomous" or not latest.get("until"):
        return None
    try:
        until = datetime.datetime.fromisoformat(latest["until"])
    except (TypeError, ValueError):
        return None
    left = max(0, int((until - datetime.datetime.now(datetime.timezone.utc)).total_seconds()))
    measured = [entry for entry in runs(entries) if entry.get("seconds") is not None]
    middle = lambda agent: [entry["seconds"] for entry in measured if entry["agent"] == agent and not entry.get("full")]
    full = [entry["seconds"] for entry in measured if entry["agent"] == "qa" and entry.get("full")]
    dev = median_task_seconds(entries)
    expected = {"dev": dev, "reviewer": middle("reviewer"), "qa": middle("qa"), "qa_full": full[-1:]}
    expected = {"dev": None if dev is None else int(dev),
                **{agent: int(statistics.median(values)) if values else None
                   for agent, values in expected.items() if agent != "dev"}}
    fits = {agent: None if value is None else value <= left for agent, value in expected.items()}
    since = [entry for entry in entries[modes[-1] + 1:] if entry["type"] == "run"]
    return {"until": latest["until"], "seconds_left": left, "expected": expected, "fits": fits,
            "over": left == 0 or all(value is False for value in fits.values()),
            "done_since": {"tasks": [entry["task"] for entry in since
                                     if entry["agent"] == "dev" and entry["verdict"] in DONE],
                           "runs": len(since)}}


def span(seconds):
    return f"{seconds // 3600}h{seconds % 3600 // 60:02d}m"


def night_line(night, paused):
    """status's text line for the night: what fits before the user is back, or, once over, the pause."""
    if night["over"]:
        done = night["done_since"]
        return (f"night over (the user is back at {night['until']}"
                + ("" if not night["seconds_left"] else ", and no run fits before it") + "): "
                + ("the delivery is paused" if paused else
                   "dispatch nothing new; stop what runs and pause as pause.md says, its text the morning summary "
                   f"(done since the time was set: {', '.join(done['tasks']) or 'no task'}, {done['runs']} runs), "
                   "and delete the heartbeat"))
    groups = {True: [], False: [], None: []}
    for agent, label in NIGHT_RUNS.items():
        value = night["expected"][agent]
        groups[night["fits"][agent]].append(label + ("" if value is None else f" ~{span(value)}"))
    return (f"night: until {night['until']} (in {span(night['seconds_left'])})"
            + (f"; fits: {', '.join(groups[True])}" if groups[True] else "")
            + (f"; does not fit (do not dispatch): {', '.join(groups[False])}" if groups[False] else "")
            + (f"; unknown: {', '.join(groups[None])}" if groups[None] else ""))


def deferred(entries):
    items = {}
    for entry in entries:
        if entry["type"] == "defer":
            items[entry["id"]] = {"id": entry["id"], "text": entry["text"], "decision": None, **advice_of(entry),
                                  **{key: entry[key] for key in ("bug", "marker") if entry.get(key)}}
        elif entry["type"] == "resolve" and entry["id"] in items:
            items[entry["id"]]["decision"] = entry["decision"]
    return list(items.values())


def sensitive(args):
    if not read(args.ledger):
        sys.exit("no delivery started: run start first")
    write(args.ledger, {"type": "sensitive", "reason": args.reason})
    print("sensitive: the gate waits for the security scan (references/security.md)")


def defer(args):
    entries = read(args.ledger)
    if not entries:
        sys.exit("no delivery started: run start first")
    item = f"D{len(deferred(entries)) + 1}"
    write(args.ledger, {"type": "defer", "id": item, "text": args.text, "recommend": args.recommend,
                        **({"bug": True} if args.bug else {})})
    print(f"deferred {item}: needs a final decision before the gate (resolve --id {item})")


def resolve(args):
    entries = read(args.ledger)
    if args.id not in {item["id"] for item in deferred(entries)}:
        if args.id in {item["id"] for item in validar(entries)}:
            sys.exit(f"{args.id} is a VALIDAR item: validate --id {args.id} records the user's decision")
        sys.exit(f"no deferred item {args.id}")
    write(args.ledger, {"type": "resolve", "id": args.id, "decision": args.decision})
    print(f"{args.id} resolved")


BOARD_SYNC_MINUTES = 15
BOARD_FAILURES = ("connector", "login", "permission", "rate-limit", "column", "duplicate", "moved-back", "other")
BOARD_REF = re.compile(r"[A-Za-z0-9#][A-Za-z0-9._#/-]{0,59}")


def tolerant(path):
    """The entries of a ledger beside this one, or None when it is corrupt: one bad archive never stops a command."""
    try:
        with open(path, encoding="utf-8") as handle:
            entries = folded([json.loads(line) for line in handle if line.strip()])
        return entries if entries[0]["type"] == "start" else None
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError):
        return None


def board_config(ledger):
    """board.config of the project, or elsewhere in a worktree that is not the main one: the session that integrates
    syncs."""
    root = project_root(ledger)
    found = board.config(root)
    if found["state"] != "none" and memoria.key(root) != memoria_key(ledger):
        found.update(state="elsewhere", unfilled=[])
    return found


def board_id(entries):
    return next((entry["id"] for entry in entries if entry["type"] == "board" and entry.get("id")), None)


def board_identify(ledger):
    if not board_id(read(ledger)):
        write(ledger, {"type": "board", "id": os.urandom(3).hex()})


def board_marker(entries, ledger, item):
    """The marker of an item of this ledger: the one a deferred item brought from its origin, else its own."""
    brought = next((late.get("marker") for late in deferred(entries) if late["id"] == item), None)
    return brought or board.marker(os.path.basename(project_root(ledger)), entries[0].get("slug"), board_id(entries), item)


def board_records(entries):
    """{marker: {item, ref, stage}}, the latest record of each card."""
    return {entry["marker"]: {key: entry.get(key) for key in ("item", "ref", "stage")}
            for entry in entries if entry["type"] == "board" and entry.get("marker")}


def view_of(entries, ledger, published=False):
    """The delivery as board.wanted reads it."""
    plans = [index for index, entry in enumerate(entries) if entry["type"] == "plan"]
    given = entries[0].get("plan") if not preparing(entries) else None
    begun = [(index, entry["task"]) for index, entry in enumerate(entries) if entry.get("task") and (
        entry["type"] == "claim" or entry["type"] == "run" and entry["agent"] == "dev")]
    cycles_, text = plan_cycles(entries), plan_text(entries, ledger)
    path, root = entries[plans[-1]]["plan"] if plans else given, project_root(ledger)
    if path and os.path.isabs(path) and memoria.key(path).startswith(memoria.key(root) + os.sep):
        path = os.path.relpath(os.path.realpath(path), os.path.realpath(root)).replace(os.sep, "/")
    versions = [entry.get("version") for entry in entries if entry["type"] == "gate" and entry["verdict"] == "READY"]
    return {"slug": entries[0].get("slug"), "project": os.path.basename(root),
            "board_id": board_id(entries), "branch": entries[0].get("branch"),
            "plan": path, "plan_text": text,
            "goals": {task: plan_field(text, task, "Goal") for tasks in cycles_.values() for task in tasks},
            "approved": bool(plans or given), "cycles": cycles_, "started": [task for _, task in begun],
            "claimed_before_plan": bool(plans and not given and begun and begun[0][0] < plans[0]),
            "deferred": [{"bug": False, "marker": None, **late} for late in deferred(entries)],
            "sensitive": any(entry["type"] == "sensitive" for entry in entries), "published": published,
            "version": versions[-1] if versions else None}


def published_plan(view, entries, ledger):
    """The view of a published delivery with the plan it shipped: that plan leaves the repository, and a later delivery
    may write another at its path. From the version's tag, else the latest run's commit, else the file on disk."""
    path, heads = view["plan"], [entry["head"] for entry in entries if entry["type"] == "run" and entry.get("head")]
    refs = ([f"refs/tags/v{view['version']}"] if view["version"] else []) + heads[-1:]
    for ref in refs if path and not os.path.isabs(path) else []:
        text = git_ok(project_root(ledger), "show", f"{ref}:./{path}")
        if text:
            return {**view, "plan_text": text, "goals": {task: plan_field(text, task, "Goal") for task in view["goals"]}}
    return view


def board_published(entries, ledger):
    """In the base branch and, when the gate recorded a version, tagged with it."""
    version = view_of(entries, ledger)["version"]
    return bool(landed(entries, ledger)) and (not version or git_ok(
        os.path.dirname(os.path.abspath(ledger)), "rev-parse", "--verify", "--quiet", f"refs/tags/v{version}") is not None)


def board_ledgers(ledger):
    """The ledgers of the project that have a board id, the one that started last at the end, and the corrupt ones."""
    folder, found, unreadable = os.path.dirname(os.path.abspath(ledger)), [], []
    names = {name for name in os.listdir(folder) if name.startswith(("ledger-", "next-")) and name.endswith(".jsonl")}
    for path in sorted({os.path.join(folder, name) for name in names | {"ledger.jsonl"}} | {os.path.abspath(ledger)}):
        if not os.path.exists(path) or not os.path.getsize(path):
            continue
        entries = tolerant(path)
        if entries is None:
            unreadable.append(path)
        elif board_id(entries):
            began = str(entries[0].get("promoted") or entries[0].get("at") or "")
            found.append(((began, not os.path.basename(path).startswith("ledger-"), os.stat(path).st_mtime_ns),
                          path, entries))
    return [(path, entries) for _, path, entries in sorted(found, key=lambda row: row[0])], unreadable


def board_holders(ledgers):
    """{marker: the ledger that answers for it}: a deferred item carried on belongs to the delivery that began last."""
    return {board_marker(entries, path, late["id"]): path for path, entries in ledgers for late in deferred(entries)}


def board_open(ledgers, types):
    """The ledgers the board still follows: not dropped, and owing something at least once published."""
    holders = board_holders(ledgers)
    for path, entries in ledgers:
        if any(entry["type"] == "board" and entry.get("dropped") for entry in entries):
            continue
        view = view_of(entries, path)
        view["deferred"] = [late for late in view["deferred"]
                            if holders[board_marker(entries, path, late["id"])] == path]
        records = board_records(entries)
        possible = board.wanted({**view, "published": True}, types)
        known = {item["marker"] for item in possible} | {
            board_marker(entries, path, late["id"]) for late in view["deferred"] if not late["decision"]}
        orphans = [{**card, "marker": marker, "ledger": path} for marker, card in records.items()
                   if marker not in known and holders.get(marker, path) == path and card["stage"] not in ("gone", "done")]
        if os.path.basename(path).startswith("ledger-") and not orphans and board.closed(view, types, records):
            continue
        yield path, entries, view, records, orphans


def board_owed(ledgers, types):
    """What each ledger the board follows owes it now: [(path, slug, due items, orphans)]."""
    for path, entries, view, records, orphans in board_open(ledgers, types):
        view["published"] = board_published(entries, path)
        view = published_plan(view, entries, path) if view["published"] else view
        yield path, view["slug"], board.due(board.wanted(view, types), records), orphans


def board_held(item, ledger, slug):
    """Why the card's text may not leave; the delivery's slug aside, which the markers show anyway."""
    text = re.sub(r"(?<![\w-])" + re.escape(slug) + r"(?![\w-])", "", f"{item['title']}\n{item['text']}")
    return board.held(text, project_root(ledger))


def board_failure(entries):
    """The reason of the latest sync when it failed."""
    synced = [entry for entry in entries if entry["type"] == "board" and ("failed" in entry or entry.get("synced"))]
    return synced[-1].get("failed") if synced else None


def board_sync(ledger):
    """The sync open in this project ({"at", "token"}), or None: no mark, a corrupt one or an expired one."""
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(ledger)), "board-sync.json"), encoding="utf-8") as handle:
            mark = json.load(handle)
        age = datetime.datetime.now(datetime.timezone.utc) - datetime.datetime.fromisoformat(mark["at"])
        return mark if age < datetime.timedelta(minutes=BOARD_SYNC_MINUTES) and mark["token"] else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def board_turn(args, entries):
    """--begin, --end and --failed, one writer of the mark at a time."""
    path = os.path.join(os.path.dirname(os.path.abspath(args.ledger)), "board-sync.json")
    if args.begin and paused(entries):
        sys.exit("the delivery is paused: the board syncs after resume")
    if args.begin and autonomous(entries):
        sys.exit("autonomous mode: nothing leaves the machine while the user is away; the board syncs in mode supervised")
    if args.failed and not args.token:
        sys.exit("--failed needs --token, the one --begin printed")
    try:
        with memoria.lock(os.path.join(os.path.dirname(path), "board-sync.lock")):
            mark = board_sync(args.ledger)
            if args.begin:
                if mark:
                    sys.exit(f"a sync is open since {mark['at']}: wait for its agent (it expires after "
                             f"{BOARD_SYNC_MINUTES} minutes)")
                token = os.urandom(6).hex()
                with open(path, "w", encoding="utf-8") as handle:
                    json.dump({"at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
                               "token": token}, handle)
                print(token)
                return
            if not mark or mark["token"] != (args.end or args.token):
                sys.exit("that sync is not open any more (closed, expired or taken by another): the cards already "
                         "recorded stay, and the next sync does the rest")
            os.remove(path)
    except memoria.Busy:
        sys.exit("another command is changing the sync mark: try again")
    write(args.ledger, {"type": "board", **({"failed": args.failed} if args.failed else {"synced": True}),
                        **({"tokens": args.tokens} if args.tokens is not None else {})})
    print(f"board: sync failed ({args.failed})" if args.failed else "board: sync closed")


def board_status(entries, ledger, integrated):
    """The line of status: the current delivery only, with nothing written."""
    found = board_config(ledger)
    late = 0
    if found["state"] == "on":
        view = view_of(entries, ledger)
        view["published"] = bool(integrated) and (not view["version"] or board_published(entries, ledger))
        late = len(board.due(board.wanted(view, found["types"]), board_records(entries)))
    return {"state": found["state"], "unfilled": found["unfilled"], "due": late,
            "last_failure": board_failure(entries)}


def board_line(found):
    if found["state"] == "unanswered" and all(row["file"] == "CLAUDE.local.md" for row in found["unfilled"]):
        return ("unfilled on this machine, " + ", ".join(row["line"] for row in found["unfilled"])
                + " of Quadro de tarefas in CLAUDE.local.md: ask the user and write the answer")
    if found["state"] == "unanswered":
        return ("unfilled, " + "; ".join(f"{row['file']}: {row['line'] or 'section Quadro de tarefas'}"
                                         for row in found["unfilled"])
                + ": ask the user once whether the project has a task board, and write the answer, no included")
    if found["state"] == "elsewhere":
        return "synced by the session that integrates, in the main worktree"
    return (f"{found['due']} card{'' if found['due'] == 1 else 's'} behind" if found["due"] else "up to date") + (
        f" (last sync failed: {found['last_failure']})" if found["last_failure"] else "")


def board_run(args):
    found = board_config(args.ledger)
    if found["state"] == "none":
        print("no board: the project has none (Quadro de tarefas in CLAUDE.md)")
        return
    entries = read(args.ledger)
    if not entries:
        sys.exit("no delivery started: run start first")
    turn = args.begin or args.end or args.failed
    writing = args.card or args.drop or turn
    if args.stage and not args.card or args.ref and not args.card:
        sys.exit("--stage and --ref record a card: name it with --card")
    if found["state"] != "on" and writing:
        sys.exit("board: " + board_line({**found, "due": 0, "last_failure": None}))
    if turn:
        board_turn(args, entries)
        return
    if args.drop:
        if not os.path.basename(args.ledger).startswith("ledger-"):
            sys.exit("--drop stops following an archived delivery: name its ledger with --ledger")
        write(args.ledger, {"type": "board", "dropped": True})
        print(f"the board no longer follows {entries[0].get('slug')}")
        return
    report = {"state": found["state"], "unfilled": found["unfilled"],
              "config": {key: found[key] for key in ("tool", "space", "columns", "types", "site", "server", "standard")},
              "items": [], "held": [], "orphans": [], "unreadable": [], "last_failure": board_failure(entries),
              "open": bool(board_sync(args.ledger))}
    if found["state"] == "on":
        for path in [args.ledger] + [path for path, _ in queued(args.ledger)]:
            if not os.path.basename(path).startswith("ledger-"):
                board_identify(path)
        ledgers, report["unreadable"] = board_ledgers(args.ledger)
        if args.card:
            board_record(args, ledgers, found["types"])
            return
        for path, slug, items, orphans in board_owed(ledgers, found["types"]):
            for item in items:
                why = board_held(item, path, slug)
                report["held" if why else "items"].append({"item": item["item"], "ledger": path, "why": why} if why
                                                          else {**item, "ledger": path})
            report["orphans"] += orphans
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return
    print("board: " + board_line({**report, "due": len(report["items"]) + len(report["held"])}))
    for item in report["items"]:
        print(f"- {item['item']} -> {item['stage']} ({item['type']}, {item['ref'] or 'no card yet'}) of "
              f"{item['ledger']}: {item['title']}")
    for item in report["held"]:
        print(f"held: {item['item']} of {item['ledger']}: its text has a problem ({item['why']}), so it does not leave")
    for item in report["orphans"]:
        print(f"orphan: {item['ref']} ({item['item']} of {item['ledger']}) left the plan: the user decides its card")
    for path in report["unreadable"]:
        print(f"unreadable: {path}")


def board_record(args, ledgers, types):
    """One card done: written in the ledger that holds its marker now, which may have been archived meanwhile."""
    if not args.stage:
        sys.exit("--card needs --stage")
    if args.ref is not None and not BOARD_REF.fullmatch(args.ref):
        sys.exit("--ref takes 1 to 60 characters of A-Z a-z 0-9 . _ # / -, the first a letter, a digit or #")
    by_path = dict(ledgers)
    named = os.path.abspath(args.ledger)
    marked = args.card.startswith("foreman:")
    places = list(by_path) if marked else [named] if args.named else [path for path, *_ in board_open(ledgers, types)]
    found = []
    for path in places:
        entries = by_path.get(path, [])
        items = {item["item"] for item in board.wanted({**view_of(entries, path), "published": True}, types)} | {
            late["id"] for late in deferred(entries)} | {
            card["item"] for card in board_records(entries).values()} if entries else set()
        if marked:
            records = {mark for mark in board_records(entries)}
            hit = args.card in records or args.card in {board_marker(entries, path, item) for item in items}
        else:
            hit = args.card in items
        if hit:
            found.append(path)
    if not found:
        sys.exit(f"no item {args.card} in " + (named if args.named else "the deliveries the board follows"))
    if len(found) > 1 and not marked:
        sys.exit(f"{args.card} is in more than one delivery: name its ledger with --ledger, one of " + ", ".join(found))
    marker = args.card if marked else next(
        (mark for mark, card in board_records(by_path[found[0]]).items() if card["item"] == args.card),
        None) or board_marker(by_path[found[0]], found[0], args.card)
    target = board_holders(ledgers).get(marker, found[0])
    item = next((late["id"] for late in deferred(by_path[target])
                 if board_marker(by_path[target], target, late["id"]) == marker), marker.rsplit("#", 1)[1])
    known = {mark: card for _, entries in ledgers for mark, card in board_records(entries).items()}
    ref = args.ref or (known.get(marker) or {}).get("ref")
    if not ref and args.stage != "gone":
        sys.exit(f"{args.card} has no card recorded yet: name it with --ref")
    if ref and any(mark != marker and card["ref"] == ref for _, entries in ledgers
                   for mark, card in board_records(entries).items()):
        sys.exit(f"{ref} is already the card of another item: check the marker on it")
    write(target, {"type": "board", "marker": marker, "item": item, "stage": args.stage, "ref": ref})
    print(f"board: {args.card} {args.stage}" + (f" ({ref})" if ref else ""))


def board_origin(ledgers, text):
    """What a deferred item moved here brings from the ledgers read before the archive: whether it is a bug and, with
    a single origin, its marker and the card recorded for it. One whose decision names the delivery by slug comes
    before one that says it in prose."""
    origins = [(path, entries, late) for path, entries in ledgers for late in deferred(entries)
               if MOVED_HERE.sub("", late["text"]) == text and (late["decision"] or "").lower().startswith("moved to ")]
    origins = [origin for origin in origins if MOVED_TO.match(origin[2]["decision"])] or origins
    markers, bug, card = set(), False, None
    for path, entries, late in origins:
        markers.add(board_marker(entries, path, late["id"]))
        bug = bug or bool(late.get("bug"))
        card = board_records(entries).get(board_marker(entries, path, late["id"])) or card
    one = markers.pop() if len(markers) == 1 else None
    return {**({"bug": True} if bug else {}), **({"marker": one} if one else {})}, card if one else None


def lesson(args):
    if not read(args.ledger):
        sys.exit("no delivery started: run start first")
    write(args.ledger, {"type": "lesson", "text": args.text, "check": args.check})
    print("lesson recorded" + (f" (automated: {args.check})" if args.check else ""))


def elapsed(cycle):
    """Wall clock from the first run's start to the last one's end; an unmeasured run counts from its timestamp."""
    timed = [entry for entry in cycle if entry.get("at")]
    if not timed:
        return None
    ends = [datetime.datetime.fromisoformat(entry["at"]) for entry in timed]
    starts = [end - datetime.timedelta(seconds=entry.get("seconds") or 0) for end, entry in zip(ends, timed)]
    # A zero span is no measurement (one unmeasured run, or runs stamped in the same second): the cycle has no clock.
    return int((max(ends) - min(starts)).total_seconds()) or None


def classify(entry, found):
    classified = entry.get("origin") or {}
    for name, count in classified.items():
        found[name] += count
    total = sum(entry.get(key, 0) for key in SEVERITIES)
    total += max(entry.get("open", 0) - entry.get("critical", 0) - entry.get("important", 0), 0)
    found["unclassified"] += total - sum(classified.values())


def metrics(entries):
    per_cycle, found = [], {name: 0 for name in ORIGINS + ("unclassified",)}
    for number, cycle in enumerate(cycles(entries), 1):
        passes = [entry for entry in cycle if entry["agent"] in ("reviewer", "qa")]
        counts = {key: sum(entry.get(key, 0) for entry in passes) for key in SEVERITIES + ("open",)}
        for entry in passes:
            classify(entry, found)
        agents = {}
        for entry in cycle:
            if entry.get("seconds") is not None:
                agents[entry["agent"]] = agents.get(entry["agent"], 0) + entry["seconds"]
        fixes = {entry["task"] for entry in cycle if is_task(entry, FIX_TASK)}
        per_cycle.append({"cycle": number, **counts, "fix_rounds": len(fixes), "seconds": sum(agents.values()),
                          "elapsed": elapsed(cycle), "agents": agents,
                          "tokens": sum(entry.get("tokens") or 0 for entry in cycle)})
    loops = {}
    for entry in reviews(entries):
        if entry.get("waived") is not None:
            continue
        loop = loops.setdefault(entry["task"], {"rounds": 0, **{key: 0 for key in SEVERITIES}, "seconds": 0,
                                                "tokens": 0})
        loop["rounds"] += 1
        for key in SEVERITIES + ("seconds", "tokens"):
            loop[key] += entry.get(key) or 0
        classify(entry, found)
    measured = [entry for entry in runs(entries) + reviews(entries) if entry.get("waived") is None]
    lessons = [{"text": entry["text"], "check": entry.get("check", "")} for entry in entries
               if entry["type"] == "lesson"]
    return {"cycles": per_cycle, "reviews": loops, "origins": found,
            "time": {**totals(measured, "seconds"), "delivery": delivery_clock(entries, measured)},
            "tokens": totals(measured, "tokens"), "lines": line_totals(entries), "verdicts": verdict_counts(entries),
            "interface_dev": interface_yield(entries), "lessons": lessons}


def delivery_clock(entries, measured):
    """The delivery's wall clock, from start to its latest run with the pauses left out, against the time at least one
    agent was running (the union of the measured runs); null before the first measured run."""
    def at(entry):
        return datetime.datetime.fromisoformat(entry["at"])

    spans = sorted((at(entry) - datetime.timedelta(seconds=entry["seconds"]), at(entry)) for entry in measured
                   if entry.get("seconds") and entry.get("at"))
    if not spans or not entries[0].get("at"):
        return None
    begin, end = min(at(entries[0]), spans[0][0]), max(stop for _, stop in spans)
    paused, since = 0, None
    for entry in entries:
        if entry["type"] == "pause" and since is None:
            since = at(entry)
        elif entry["type"] == "resume" and since is not None:
            paused += max((min(at(entry), end) - since).total_seconds(), 0)
            since = None
    paused += max((end - since).total_seconds(), 0) if since else 0
    waited = 0
    if entries[0].get("promoted"):
        promoted = datetime.datetime.fromisoformat(entries[0]["promoted"])
        last = max((at(entry) for entry in entries if entry.get("at") and at(entry) <= promoted), default=promoted)
        waited = max((min(promoted, end) - last).total_seconds(), 0)
    agents, open_start, open_end = 0, None, None
    for start, stop in spans:
        if open_end is None or start > open_end:
            agents += (open_end - open_start).total_seconds() if open_end else 0
            open_start, open_end = start, stop
        else:
            open_end = max(open_end, stop)
    agents += (open_end - open_start).total_seconds()
    clock = int((end - begin).total_seconds() - paused - waited)
    return {"elapsed": clock, "paused": int(paused), "queued": int(waited), "agents": int(agents),
            "share": round(agents / clock, 2) if clock > 0 else None}


def interface_yield(entries):
    """What the dev's own interface runs cost and caught, so a line like "Interface no qa final" is decided by number."""
    devs = [entry for entry in runs(entries) if entry["agent"] == "dev"]
    ran = [entry["interface_run"] for entry in devs if entry.get("interface_run")]
    return {"ran": len(ran), "caught": sum(1 for item in ran if item["caught"]),
            "seconds": sum(item["seconds"] for item in ran),
            "skipped": sum(1 for entry in devs if entry.get("interface_skipped")),
            "unreported": sum(1 for entry in devs if not entry.get("interface_run") and not entry.get("interface_skipped"))}


def verdict_counts(entries):
    devs = [entry for entry in runs(entries) if entry["agent"] == "dev"]
    return {"needs_context": sum(1 for entry in devs if entry["verdict"] == "NEEDS_CONTEXT"),
            "blocked": sum(1 for entry in devs if entry["verdict"] == "BLOCKED")}


def line_totals(entries):
    tasks, unmeasured = {}, 0
    for entry in runs(entries):
        if entry["agent"] != "dev":
            continue
        size = entry.get("diff")
        if not size:
            unmeasured += 1
            continue
        tasks[entry["task"]] = tasks.get(entry["task"], 0) + size.get("added", 0) + size.get("removed", 0)
    total = sum(tasks.values())
    follow_up = sum(count for task, count in tasks.items() if FOLLOW_UP.fullmatch(task))
    return {"tasks": tasks, "total": total, "follow_up": follow_up,
            "share": round(follow_up / total, 2) if total else None, "unmeasured": unmeasured}


def advice(item):
    return f" (recommend: {item['recommend']})" if item.get("recommend") else ""


def plugin_key(version):
    return (0,) if version == "unknown" else (1, *(int(part) if part.isdigit() else 0 for part in version.split(".")))


def history(args):
    """The metrics of the archived deliveries in the folders given (default: the ledger's own folder) and of the ledger
    files given, summed by the plugin version that closed each: the numbers a rule's Número: is compared against."""
    global NEEDS_INTERFACE, INTERFACE_AT_END
    kept = NEEDS_INTERFACE, INTERFACE_AT_END
    files, deliveries, unreadable, groups = [], [], [], {}
    for path in args.paths or [os.path.dirname(os.path.abspath(args.ledger))]:
        try:
            files += sorted(os.path.join(path, name) for name in os.listdir(path)
                            if name.startswith("ledger-") and name.endswith(".jsonl")) if os.path.isdir(path) else [path]
        except OSError:
            unreadable.append(os.path.abspath(path))
    for path in files:
        try:
            with open(path, encoding="utf-8") as handle:
                entries = folded([json.loads(line) for line in handle if line.strip()])
            if not entries or entries[0].get("type") != "start":
                raise ValueError("no start")
            NEEDS_INTERFACE, INTERFACE_AT_END = interface_line(path), interface_at_end(path)
            numbers, ran = metrics(entries), len([group for group in cycles(entries) if group])
        except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError):
            unreadable.append(os.path.abspath(path))
            continue
        if not ran:
            continue
        stamped = [str(entry["plugin"]) for entry in entries if entry.get("plugin")]
        row = {"file": os.path.abspath(path), "slug": entries[0].get("slug"),
               "plugin": stamped[-1] if stamped else "unknown", "plugins": sorted(set(stamped), key=plugin_key),
               "cycles": ran, "fix_rounds": sum(cycle["fix_rounds"] for cycle in numbers["cycles"]),
               "findings": numbers["origins"], "seconds": numbers["time"]["agents"],
               "tokens": sum(numbers["tokens"]["agents"].values()),
               "board": {"late": entries[0].get("board_late") or 0,
                         "failed": sum(1 for entry in entries if entry["type"] == "board" and entry.get("failed")),
                         "tokens": sum(entry.get("tokens") or 0 for entry in entries if entry["type"] == "board")}}
        deliveries.append(row)
        group = groups.setdefault(row["plugin"], {"deliveries": 0, "cycles": 0, "fix_rounds": 0, "findings": {},
                                                  "seconds": {}, "tokens": 0,
                                                  "board": {"late": 0, "failed": 0, "tokens": 0}})
        for key in ("cycles", "fix_rounds", "tokens"):
            group[key] += row[key]
        group["deliveries"] += 1
        for key in ("findings", "seconds", "board"):
            for name, value in row[key].items():
                group[key][name] = group[key].get(name, 0) + value
    NEEDS_INTERFACE, INTERFACE_AT_END = kept
    versions = {}
    for version in sorted(groups, key=plugin_key):
        group, per = groups[version], max(groups[version]["cycles"], 1)
        versions[version] = {"deliveries": group["deliveries"], "cycles": group["cycles"],
                             "fix_rounds_per_cycle": round(group["fix_rounds"] / per, 2),
                             "findings_per_cycle": {name: round(count / per, 2)
                                                    for name, count in group["findings"].items() if count},
                             "hours": {agent: round(seconds / 3600, 2) for agent, seconds in group["seconds"].items()},
                             "tokens": group["tokens"], "board": group["board"]}
    if args.json:
        print(json.dumps({"deliveries": deliveries, "versions": versions, "unreadable": unreadable}, indent=2,
                         ensure_ascii=False))
        return
    for version, group in versions.items():
        found = ", ".join(f"{name} {count}" for name, count in group["findings_per_cycle"].items()) or "none"
        hours = ", ".join(f"{agent} {value}h" for agent, value in group["hours"].items()) or "none measured"
        print(f"{version}: {group['deliveries']} deliveries, {group['cycles']} cycles, "
              f"{group['fix_rounds_per_cycle']} fix rounds per cycle; findings per cycle: {found}; hours: {hours}; "
              f"{group['tokens']} tokens"
              + (f"; board: {group['board']['late']} cards late, {group['board']['failed']} sync failed, "
                 f"{group['board']['tokens']} tokens" if any(group["board"].values()) else ""))
    for path in unreadable:
        print(f"unreadable: {path}")


def totals(entries, key):
    sums = {"agents": {}, "tasks": {}, "unmeasured": 0}
    for entry in entries:
        if entry.get(key) is None:
            sums["unmeasured"] += 1
            continue
        sums["agents"][entry["agent"]] = sums["agents"].get(entry["agent"], 0) + entry[key]
        if entry["agent"] == "dev":
            sums["tasks"][entry["task"]] = sums["tasks"].get(entry["task"], 0) + entry[key]
    return sums


def status(args):
    entries = read(args.ledger)
    if not entries:
        sys.exit("no delivery started")
    if args.tick:
        write(args.ledger, {"type": "tick"})
        entries = read(args.ledger)
    groups = cycles(entries)
    auto = autonomous(entries)
    state, pending = cycle_state(groups[-1], auto, extension(entries, groups[-1]), first(entries, groups),
                                 any(entry["agent"] == "qa" and entry.get("full") for entry in runs(entries)))
    closed = not pending
    items = deferred(entries)
    held = in_flight(entries)
    head = delivery_head(entries, args.ledger)
    loops, steps = review_state(entries, auto)
    # a task in flight again after a verdict that was not done is no step: its run is pending below
    kept = [(text, step) for text, step in zip(pending, state["steps"]) if step.get("task") not in held]
    scope_now = progress(entries, closed, held, args.ledger)
    # reviewer and qa read the cycle's tasks once (step 4.2): a task of the cycle in flight, or of its scope not begun,
    # holds them back; with none in flight, the one not begun is the step
    flying = [task for task in held if later_cycle(entries, groups[-1], task) is None]
    unbegun = [item["task"] for item in (scope_now or {}).get("tasks", [])
               if item["cycle"] == scope_now["current"] and item["state"] in ("todo", "blocked")]
    if flying or unbegun:
        kept = [(text, step) for text, step in kept if step not in ({"step": "reviewer"}, {"step": "qa"})]
    if unbegun and not flying:
        kept.insert(0, (f"dev {', '.join(unbegun)} of cycle {scope_now['current']} not dispatched yet: reviewer and qa "
                        "run once the cycle's tasks are in", {"step": "dev", "tasks": unbegun}))
    pending = loops + [text for text, _ in kept]
    for task, claim in claims(entries).items():
        later = None if closed else later_cycle(entries, groups[-1], task)
        wait = waiting(claim)
        at = f"{claim['at']}{place(claim, ', ')}" + (f", waiting {wait}m" if wait is not None else "")
        since = (f"; the delivery head is now {head[:12]}" if moved(claim, head) else
                 "; the branch head moved since: its work may already be committed, so check its report, add it and "
                 "go on" if committed(claim, head) else "")
        if wait is not None and wait >= PARTIAL_REPORT_MINUTES:
            since += (f"; past {PARTIAL_REPORT_MINUTES} minutes: ask it for a partial report (SendMessage): causes "
                      "found, commits, open hypothesis, and decide with the user whether it goes on; if ListAgents "
                      "no longer lists it, its session fell: commits on the delivery branch, add it; in its "
                      "worktree, integrate it; none, release it")
        pending.append(f"dev {task} dispatched at {at}, for plan cycle {later}: add it as soon as it reports (the "
                       f"ledger holds it out of this cycle) and integrate it once this cycle closes, or release "
                       f"--task {task}{since}" if later else
                       f"dev {task} dispatched at {at}, no report yet (add it as soon as it reports, or "
                       f"release --task {task}){since}")
    kept_back = held_runs(entries)
    undecided = [item for item in items if not item["decision"]]
    grouped = [f"dev {entry['task']} {entry['verdict']} held for plan cycle {entry['after']}: integrate it once this "
               "cycle closes, and the next cycle starts from the head that closes it" for entry in kept_back]
    grouped += [f"deferred {item['id']} has no decision: {item['text']}" + advice(item) for item in undecided]
    pending += grouped
    steps += [step for _, step in kept] + [{"step": "decide", "id": item["id"], "text": item["text"],
                                            **advice_of(item)} for item in items if not item["decision"]]
    marks = [entry["reason"] for entry in entries if entry["type"] == "sensitive"]
    if marks and closed and not reviews(entries, "security"):
        when = ("it waits for the user, whose answer its cost question takes: record a note --validar and send a "
                "PushNotification" if autonomous(entries) else "run it once the last cycle closes")
        pending.append(f"security scan has not run, and the delivery touches a sensitive domain ({marks[-1]}): "
                       f"{when} (references/security.md)")
        steps.append({"step": "security", "reason": marks[-1]})
    reading = newcomer_reading(entries, args.ledger, groups[-1]) if closed and not pending else None
    if reading:
        pending.append(f"newcomer: {reading}")
        steps.append({"step": "newcomer"})
    # the copies and the disk are the current delivery's: a preparation sees none of its claims
    testing = bool(held) or any(step["step"] == "qa" for step in steps)
    left = [] if preparing(entries) else leftovers(entries, args.ledger, head, testing)
    pending += [f"leftover {item['kind']} {item['path'] or item['branch']}, already integrated or abandoned: "
                f"{item['action']}" for item in left]
    steps += [{"step": "leftover", **item} for item in left]
    if preparing(entries):
        pending.insert(0, f"{entries[0].get('slug')} is in preparation: its code starts once the current delivery "
                          f"reaches the gate, with start --slug {entries[0].get('slug')} --archive")
    upcoming = [] if preparing(entries) else [
        {"slug": prepared[0].get("slug"), "ledger": path, "pending": review_state(prepared, auto)[0],
         "validar": [item for item in validar(prepared) if item["decision"] is None],
         "claims": list(in_flight(prepared))}
        for path, prepared in queued(args.ledger) if prepared]
    pause_state = paused(entries)
    if pause_state:
        unrecorded = since_pause(entries, args.ledger)
        pending.insert(0, f"delivery paused since {pause_state['at']}: {pause_state['text']} "
                          "(resume when work restarts)"
                       + (f"; {unrecorded} commit{'s' if unrecorded > 1 else ''} on the delivery branch since the "
                          "pause, none recorded: resume and record them (claim and add a fix-N per change) for the "
                          "reviewer to read, as the clock counts them as paused" if unrecorded else ""))
        steps.insert(0, {"step": "resume", **pause_state})
    windows, unreadable = usage_windows(args.ledger)
    usage = usage_advice(windows, usage_settings(usage_files(args.ledger)[1]), usage_margins(entries))
    plans = [entry["plan"] for entry in entries if entry["type"] == "plan"]
    done = runs(entries)
    last_full = max((index for index, entry in enumerate(done) if entry["agent"] == "qa" and entry.get("full")),
                    default=None)
    full = [done[last_full]] if last_full is not None else []
    rerun = [entry for entry in done[(last_full or 0) + 1:] if entry.get("after_full")] if full else []
    report = {"slug": entries[0].get("slug"), "base": entries[0].get("base"),
              "reports": entries[0].get("reports") or [], "ledger": os.path.abspath(args.ledger),
              "plan": plans[-1] if plans else entries[0].get("plan"),
              "cycle": len(groups), "from": cycle_from(entries, groups), "in_flight": list(held), "dispatched": held,
              "claims": [{"task": task, "at": claim["at"], "worktree": claim.get("worktree"),
                          "origin": claim.get("origin"), "tip": tip(claim), "head_moved": moved(claim, head),
                          "waiting_minutes": waiting(claim), "committed": committed(claim, head),
                          "partial_report": (waiting(claim) or 0) >= PARTIAL_REPORT_MINUTES}
                         for task, claim in claims(entries).items()],
              "paused": pause_state, "full_qa": full[-1] if full else None,
              "after_full_run": rerun[-1] if rerun else None, "leftovers": left,
              "tasks": {task: entry["verdict"] for task, entry in state["tasks"].items()},
              "reviewer": state["reviewer"], "qa": state["qa"], "runs": groups[-1], "pending": pending,
              "steps": steps, "scope": scope_now,
              "unmeasured": [{"agent": entry["agent"], "task": entry.get("task") or "", "at": entry["at"]}
                             for entry in entries if entry["type"] == "run" and entry.get("seconds") is None
                             and entry.get("waived") is None],
              "autonomous": auto, "deferred": items,
              "notes": [entry["text"] if entry["type"] == "note" else f"paused: {entry['text']}" for entry in entries
                        if entry["type"] == "pause" or (entry["type"] == "note" and not entry.get("validar"))],
              "validar": validar(entries),
              "metrics": metrics(entries), "usage": usage, "night": night(entries),
              "disk": None if preparing(entries) else disk_watch(entries, args.ledger, held), "next": upcoming, "ready_for_gate": not pending}
    text = plan_text(entries, args.ledger) if report["scope"] else ""
    report["settings"] = settings(args.ledger, report["scope"], lambda task: touch_items(
        plan_field(text, task, "Touches")) if text else [])
    report["approval"] = standing(args.ledger)
    # nothing moves without the user (the user's security scan, or nothing in flight with nothing pending: the gate
    # READY, approval 2), and autonomous.md deletes the heartbeat
    waits = any(step["step"] == "security" for step in steps) or not (held or pending)
    report["heartbeat"] = None if waits else heartbeat(entries, auto)
    report["integrated"] = landed(entries, args.ledger)
    report["board"] = board_status(entries, args.ledger, report["integrated"])
    report["after_full_qa"] = None if report["integrated"] else after_full(report["full_qa"], args.ledger,
                                                                         report["after_full_run"], head or "HEAD")
    left = (report["scope"] or {}).get("tasks_left")  # mid-delivery the list is noise; add --full still checks it
    report["full_qa_blockers"] = [] if left else full_qa_blockers(entries, args.ledger)
    report["gates"] = [{"verdict": entry["verdict"], "failed": entry.get("failed", []), "at": entry.get("at")}
                       for entry in entries if entry["type"] == "gate"]
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(f"next step: integrated into {report['integrated']}: start the next delivery (start --slug <slug> "
              "--archive, or start --next for one prepared beside this)" if report["integrated"] else
              f"next step: {pending[0]}" if pending else "next step: the gate")
        print(f"delivery {report['slug']} (base {str(report['base'])[:12]}), cycle {report['cycle']}"
              + (f" from {report['from'][:12]}" if report["from"] else ""))
        if auto:
            print("mode: autonomous (approvals become VALIDAR notes; never merge into or push the default branch)")
        for task, verdict in report["tasks"].items():
            print(f"- {task}: {verdict}")
        for agent in ("reviewer", "qa"):
            if report[agent]:
                print(f"- {agent}: {report[agent][0]['verdict']}")
        if unreadable:
            print("usage: usage.json unreadable")
        if usage and usage["windows"]:
            five, week = usage["windows"].get("five_hour"), usage["windows"].get("seven_day")
            print("usage: " + ", ".join(
                ([f"5h {int(five['percent'])}%"
                  + (f" (resets {reset_at(five).astimezone(datetime.timezone.utc):%H:%M}Z)" if reset_at(five) else "")]
                 if five else []) + ([f"week {int(week['percent'])}%"] if week else [])))
        if usage and usage["economy"]:
            print(f"usage: economy ({usage['economy']}): reviewer on sonnet, one copy at a time")
        if usage and usage["wait"]:
            wait = usage["wait"]
            left = wait["seconds_left"]
            print(f"usage: wait ({wait['window']} at {int(wait['percent'])}%"
                  + (f" + {int(wait['margin'])}% per run" if wait["margin"] else "")
                  + "): dispatch nothing new; pause at the next safe point until "
                  + (f"{wait['resets_at']} (in {left // 3600}h{left % 3600 // 60:02d}m)" if left is not None
                     else "the window resets"))
        if report["night"]:
            print(night_line(report["night"], pause_state))
        if report["disk"] and report["disk"]["warning"]:
            print(f"disk: {report['disk']['warning']}")
        if report["heartbeat"]:
            print(f"heartbeat: no tick for {report['heartbeat']['minutes']} min in autonomous mode (since "
                  f"{report['heartbeat']['since']}): check the heartbeat job with CronList and create it if it is gone, "
                  "or delete it (CronDelete) and create it again if its prompt does not run status --tick (a job without "
                  "it looks alive)")
        if report["after_full_qa"]:
            print(f"after the full qa at {report['full_qa']['head'][:7]}: {', '.join(report['after_full_qa'])} "
                  "changed, so the gate's Full suite asks for a qa re-run over them (--after-full, or the full qa again "
                  "with no \"Arquivos globais\" line, a merge or a global file changed; gate.py names which): "
                  "defer a Minor of the final qa instead of fixing it after it")
        shown = [item for item in report["full_qa_blockers"] if not item.startswith("deferred ")]
        if shown:
            print("before the full qa, which the delivery runs once, at its final head: " + "; ".join(shown))
        unfilled = report["settings"]["unfilled"]
        if unfilled:
            print("settings: unfilled, " + "; ".join(
                f"{item['file']} is missing" if item["line"] is None else f"{item['file']} {item['section']}: {item['line']}"
                for item in unfilled) + ": ask the user now, with a recommendation, and write the answer in the line "
                "(autonomous mode: PushNotification and go on)")
        if report["settings"]["together"]:
            print(f"settings: {report['settings']['together']} tasks could run together, but Execução em paralelo of "
                  "CLAUDE.md is unfilled: they run one at a time")
        if report["settings"]["idle"]:
            print(f"ready: {', '.join(report['settings']['idle'])}, dependencies in and nothing in flight touching "
                  "them: dispatch them now, as capacity allows; when a setting holds them (the limit of heavy copies), "
                  "tell the user, with your recommendation")
        if report["board"]["state"] != "none":
            print("board: " + board_line(report["board"]))
        for item in pending:
            if item not in grouped:
                print(f"pending: {item}")
        if kept_back:
            print(f"held ({len(kept_back)}): " + ", ".join(f"{entry['task']} (plan cycle {entry['after']})"
                                                          for entry in kept_back)
                  + ": integrate each once this cycle closes, and the next cycle starts from the head that closes it")
        if undecided:
            print(f"deferred with no decision ({len(undecided)}): {', '.join(item['id'] for item in undecided)}: "
                  "resolve each before the gate (status --json gives their texts and recommendations)")
        for item in upcoming:
            print(f"next: {item['slug']} in {item['ledger']}: " + ("; ".join(item["pending"]) or "no review pending")
                  + f"; once this delivery reaches the gate, start --slug {item['slug']} --archive promotes it")
            for decision in item["validar"]:
                print(f"next VALIDAR {decision['id']} of {item['slug']} (--ledger {item['ledger']}): {decision['text']}"
                      + advice(decision))
        for item in report["unmeasured"]:
            task = f" {item['task']}" if item["task"] else ""
            print(f"unmeasured: {item['agent']}{task} at {item['at']}: with its notification, measure --agent "
                  f"{item['agent']}{' --task' + task if task else ''} --at {item['at']} --seconds <duration>")
        for text in report["notes"]:
            print(f"note: {text}")
        for item in report["validar"]:
            if item["decision"] is None:
                print(f"VALIDAR {item['id']}: {blocked(item)}" + advice(item))
            else:
                print(f"validated {item['id']}: {blocked(item)} -> {item['decision']}")
        for item in items:
            if item["decision"]:
                print(f"deferred {item['id']}: {item['text']} -> {item['decision']}")
        print("ready for gate" if report["ready_for_gate"] else "not ready for gate")
    if args.check and pending:
        sys.exit(1)


NUMBER = r"\d+(?:[.,]\d+)?"
HEAVY_WORDS = {"uma": 1, "um": 1, "one": 1, "duas": 2, "dois": 2, "two": 2, "tres": 3, "three": 3, "quatro": 4,
               "four": 4}


SETTINGS = {"CLAUDE.md": ("execucao em paralelo",), "CLAUDE.local.md": ("execucao em paralelo", "uso da conta")}


def settings(ledger, scope, touches):
    """The lines of the sections that change speed or cost still holding a placeholder, the tasks that could run
    together while the parallel section of CLAUDE.md is unfilled, and once it is filled the tasks ready and not
    dispatched that meet nothing in flight."""
    root = os.path.dirname(os.path.dirname(os.path.abspath(ledger)))
    unfilled, present = [], set()
    for name, sections in SETTINGS.items():
        try:
            with open(os.path.join(root, name), encoding="utf-8") as handle:
                rows = handle.read().splitlines()
        except (OSError, ValueError):
            if name == "CLAUDE.local.md" and os.path.isfile(os.path.join(root, "CLAUDE.md")):
                unfilled.append({"file": name, "section": None, "line": None})
            continue
        section = None
        for row in rows:
            if row.startswith("#"):
                title = row.lstrip("# ").strip()
                section = title if plain_text(title) in sections else None
                if section:
                    present.add(name)
            elif section and row.lstrip().startswith("- ") and "_(" in row:
                label = row.strip().lstrip("-* ").partition(":")[0].strip()
                unfilled.append({"file": name, "section": section, "line": label})
    together = None
    if scope and any(item["file"] == "CLAUDE.md" for item in unfilled):
        ready = [task for task in scope["tasks"] if task["cycle"] == scope["current"]
                 and task["state"] in ("todo", "running")]
        together = len(ready) if len(ready) > 1 else None
    idle = []
    if scope and "CLAUDE.md" in present and not any(item["file"] == "CLAUDE.md" for item in unfilled):
        tasks = [task for task in scope["tasks"] if task["cycle"] == scope["current"]]
        running = [touches(task["task"]) for task in tasks if task["state"] == "running"]
        busy = [item for items in running for item in items]
        for task in tasks if all(running) else []:
            items = touches(task["task"])
            if task["state"] == "todo" and items and not any(overlaps(a, b) for a in items for b in busy):
                idle.append(task["task"])
                busy += items
    return {"unfilled": unfilled, "together": together, "idle": idle}


def plain_text(text):
    return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if not unicodedata.combining(c))


def gigabytes(text):
    return float(text.replace(",", "."))


def first_number(text, unit=False):
    """The first number inside backticks, else the first number, or the first followed by GB or G."""
    ticked = re.search(r"`[^`\d]*(" + NUMBER + r")[^`]*`", text)
    if ticked:
        return gigabytes(ticked.group(1))
    found = re.search(r"(" + NUMBER + (r")\s*g(?:b)?\b" if unit else ")"), text)
    return gigabytes(found.group(1)) if found else None


def capacity_settings(path):
    """CLAUDE.local.md, Execução em paralelo: the memory and disk peak of a copy, the free memory and disk floors, the heavy
    limit."""
    found = {"peak": None, "disk_peak": None, "floor": None, "disk_floor": None, "heavy": None}
    section = []
    inside = False
    labels = {"quanto uma copia ocupa no pico": "peak", "memoria livre minima para despachar": "floor",
              "disco livre minimo": "disk_floor", "com o usuario usando a maquina": "heavy"}
    try:
        with open(path, encoding="utf-8") as handle:
            rows = handle.read().splitlines()
    except (OSError, ValueError):
        return found
    for row in rows:
        plain = plain_text(row).lstrip(" -*")
        if row.startswith("#"):
            inside = plain.lstrip("# ").startswith("execucao em paralelo")
        elif inside:
            section.append(plain)
        for label, key in labels.items():
            if not plain.startswith(label) or ":" not in plain:
                continue
            rest = plain.partition(":")[2].strip()
            if rest.startswith("_("):
                continue
            if key == "peak":
                memory, _, disk = rest.partition("disco")
                disk = re.split(r"\.(?:\s|$)|;", disk)[0]
                found["peak"] = first_number(memory, unit=True)
                found["disk_peak"] = (None if re.match(r"[\s:`-]*(?:a\s+)?medir", disk)
                                      else first_number(disk, unit=True)) if disk else None
            elif key in ("floor", "disk_floor"):
                found[key] = first_number(rest)
            else:
                found["heavy"] = heavy_count(rest)
    text = " ".join(section)
    if found["floor"] is None:
        more = re.search(r"mais de\s*~?\s*(" + NUMBER + r")\s*g(?:b)?\s+livres?\b", text)
        found["floor"] = gigabytes(more.group(1)) if more else None
    if found["heavy"] is None:
        found["heavy"] = heavy_count(text, copies_only=True)
    if not found["heavy"]:
        found["heavy"] = None
    return found


def heavy_count(text, copies_only=False):
    """The heavy-copy count: a number in backticks, else the first number or word (one to four) before copia(s) pesada(s)
    (copies_only) or copia(s), else the first digit or word."""
    ticked = re.search(r"`\s*(\d+)\s*`", text)
    if ticked and not copies_only:
        return int(ticked.group(1))
    words = "|".join(HEAVY_WORDS)
    before = re.search(r"\b(\d+|" + words + r")\s+copias?" + (r"\s+pesadas?" if copies_only else ""), text)
    if before:
        return int(before.group(1)) if before.group(1).isdigit() else HEAVY_WORDS[before.group(1)]
    if copies_only:
        return None
    digit = re.search(r"\d+", text)
    if digit:
        return int(digit.group(0))
    return next((HEAVY_WORDS[w] for w in re.findall(r"[a-z]+", text) if w in HEAVY_WORDS), None)


def probed(variable, probe):
    """Free GB: the env override when set (empty or invalid means unknown), else the probe; None when unknown."""
    if variable in os.environ:
        try:
            value = float(os.environ[variable].replace(",", "."))
        except ValueError:
            return None
        return value if value >= 0 and value == value and value != float("inf") else None
    try:
        return probe()
    except (OSError, ValueError, AttributeError, ImportError):
        return None


def free_memory_gb():
    if sys.platform == "win32":
        import ctypes

        class Status(ctypes.Structure):
            _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong), ("total", ctypes.c_ulonglong),
                        ("avail", ctypes.c_ulonglong), ("page_total", ctypes.c_ulonglong),
                        ("page_avail", ctypes.c_ulonglong), ("virtual_total", ctypes.c_ulonglong),
                        ("virtual_avail", ctypes.c_ulonglong), ("extended", ctypes.c_ulonglong)]

        status = Status()
        status.length = ctypes.sizeof(Status)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return None
        return status.avail / 1024 ** 3
    if sys.platform.startswith("linux"):
        with open("/proc/meminfo", encoding="utf-8") as handle:
            for line in handle:
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) / 1024 ** 2
    return None


def fit(free, peak, reserve):
    """The largest n >= 0 with free - n*peak >= reserve."""
    return max(0, int((free - reserve) / peak + 1e-9)) if peak > 0 else None


def sizing(memory, disk, setting, free_mode):
    """(dispatch, copies, notes, reason) for that free memory, as capacity decides it."""
    peak, disk_peak, floor, heavy = setting["peak"], setting["disk_peak"], setting["floor"], setting["heavy"]
    dispatch = None if memory is None or floor is None else memory >= floor
    copies, notes = None, []
    if memory is not None and "FOREMAN_CAPACITY_MEMORY_GB" in os.environ:
        notes.append("memory from FOREMAN_CAPACITY_MEMORY_GB")
    if memory is not None and peak:
        copies = fit(memory, peak, max(peak, floor or 0))
        if disk_peak and disk is not None:
            copies = min(copies, fit(disk, disk_peak, disk_peak))
            notes.append(f"disk {disk:g} GB free, peak {disk_peak:g}"
                         + (", from FOREMAN_CAPACITY_DISK_GB" if "FOREMAN_CAPACITY_DISK_GB" in os.environ else ""))
        if not free_mode and heavy is not None and heavy < copies:
            copies = heavy
            notes.append(f"supervised limit {heavy}")
    if memory is None:
        reason = "free memory unknown: set FOREMAN_CAPACITY_MEMORY_GB"
    elif dispatch is False:
        reason = f"{memory:.1f} GB free, below the floor {floor:g}: do not dispatch"
    elif floor is None:
        reason = 'floor unknown: fill the "Memória livre mínima para despachar" line of CLAUDE.local.md'
    elif not peak:
        reason = "peak unknown: measure the first copy's drop in free memory"
    else:
        shown = "no parallel copy; one dispatch fits" if not copies else f"{copies} parallel cop{'y' if copies == 1 else 'ies'} fit"
        reason = f"{memory:.1f} GB free, floor {floor:g}, peak {peak:g}: {shown}"
    return dispatch, copies, notes, reason


def capacity(args):
    entries = read(args.ledger)
    root = project_root(args.ledger)
    setting = capacity_settings(os.path.join(root, "CLAUDE.local.md"))
    free_mode = autonomous(entries)
    projeto = memoria_key(args.ledger)
    nome = os.path.basename(projeto)
    if args.esperar and not args.rotulo:
        sys.exit("--esperar takes --rotulo, the label of each job it reserves for")
    wrong = [label for label in args.rotulo if not memoria.LABEL.fullmatch(label)]
    if wrong:
        sys.exit(f"--rotulo {wrong[0]!r}: a label is 1 to 60 of A-Z a-z 0-9 . _ : - (a task id, qa, manager:<task>)")

    def measure():
        return (probed("FOREMAN_CAPACITY_MEMORY_GB", free_memory_gb),
                probed("FOREMAN_CAPACITY_DISK_GB", lambda: shutil.disk_usage(root).free / 1024 ** 3))

    def fits(free):
        dispatch, copies, _, _ = sizing(free, disk, setting, free_mode)
        return max(copies or 0, 1) if dispatch else 0

    memory, disk = measure()
    granted, shared = None, None
    try:
        others = memoria.others(memoria.load(), projeto)
    except (memoria.Corrupt, OSError):
        others, shared = 0, f"{memoria.path()} unreadable: other projects' reservations not counted; fix or delete it"
    mediated = bool(args.rotulo) and memory is not None and setting["floor"] is not None and not shared
    if mediated:
        gb = setting["peak"] or setting["floor"]
        end = time.time() + float(os.environ.get("FOREMAN_MEMORIA_TETO") or 7200)
        while True:
            try:
                granted, shared, impossible = memoria.reserve(projeto, nome, args.rotulo, gb, memory, fits,
                                                              esperando=args.esperar)
            except memoria.Busy as busy:
                granted, shared, impossible = [], f"{busy} stayed held", False
            except (memoria.Corrupt, OSError):
                granted, impossible = [], True
                shared = f"{memoria.path()} unreadable: nothing reserved; fix or delete it"
            if granted or impossible or not args.esperar or time.time() >= end:
                break
            time.sleep(float(os.environ.get("FOREMAN_MEMORIA_INTERVALO") or 30))
            memory, disk = measure()
        if args.esperar and not granted:
            with contextlib.suppress(memoria.Busy, memoria.Corrupt, OSError):
                memoria.withdraw(projeto)
        with contextlib.suppress(memoria.Corrupt, OSError):  # the reason shows what was left for this project
            others = memoria.others(memoria.load(), projeto)
        dispatch, _, notes, reason = sizing(max(0.0, memory - others), disk, setting, free_mode)
        dispatch, copies = bool(granted), len(granted)
    else:
        dispatch, copies, notes, reason = sizing(None if memory is None else max(0.0, memory - others), disk, setting,
                                                 free_mode)
        if others:
            notes.append(f"other projects reserve {others:g} GB, taken off the free memory")
    if shared:
        notes.append(shared)
    if notes:
        reason += f" ({'; '.join(notes)})"
    report = {"memory_free_gb": memory, "disk_free_gb": disk, "peak_gb": setting["peak"],
              "disk_peak_gb": setting["disk_peak"], "floor_gb": setting["floor"], "heavy_limit": setting["heavy"],
              "autonomous": free_mode, "dispatch": dispatch, "copies": copies, "reason": reason,
              "reserved": granted, "others_gb": others}
    if args.json:
        print(json.dumps(report, ensure_ascii=False))
    else:
        label = {True: "yes", False: "no", None: "unknown"}[dispatch]
        held = (f"reserved {', '.join(granted)}; " if granted else "reserved none; ") if mediated else ""
        print(f"capacity: dispatch {label}, copies {'unknown' if copies is None else copies}; {held}{reason}")
    if dispatch is False:
        sys.exit(1)


def project_root(ledger):
    return os.path.dirname(os.path.dirname(os.path.abspath(ledger)))


def memoria_key(ledger):
    """The memory file's project: the main worktree, through git, so every worktree's ledger of one repository is one
    project; the ledger's root outside git."""
    common = git_ok(os.path.dirname(os.path.abspath(ledger)) if os.path.isdir(os.path.dirname(os.path.abspath(ledger)))
                    else None, "rev-parse", "--path-format=absolute", "--git-common-dir")
    return memoria.key(os.path.dirname(common) if common else project_root(ledger))


def liberar(args):
    try:
        count = memoria.release(memoria_key(args.ledger), args.rotulo)
    except (memoria.Busy, memoria.Corrupt, OSError) as problem:
        sys.exit(f"{problem}: memory file busy or unreadable; nothing released")
    print(f"released {count} reservation{'' if count == 1 else 's'} {args.rotulo}")


def freed_label(args):
    """The reservation a successful command frees: a dev run or a release frees its task, a qa run frees qa."""
    if args.command == "release":
        return args.task
    if args.command == "add" and args.agent == "dev":
        return args.task or None
    if args.command == "add" and args.agent == "qa" and not args.task:
        return "qa"
    return None


def disk_watch(entries, ledger, held):
    """The free disk of the ledger's root against the delivery's highest reading, kept in disk.json, and the floor."""
    folder = os.path.dirname(os.path.abspath(ledger))
    root = os.path.dirname(folder)
    free = probed("FOREMAN_CAPACITY_DISK_GB", lambda: shutil.disk_usage(root).free / 1024 ** 3)
    if free is None:
        return None
    setting = capacity_settings(os.path.join(root, "CLAUDE.local.md"))
    path, slug = os.path.join(folder, "disk.json"), entries[0].get("slug")
    try:
        with open(path, encoding="utf-8") as handle:
            saved = json.load(handle)
    except (OSError, ValueError):
        saved = {}
    high = saved.get("high_gb") if isinstance(saved, dict) and saved.get("slug") == slug else None
    high = free if not isinstance(high, (int, float)) or free > high else high
    if not isinstance(saved, dict) or high != saved.get("high_gb") or slug != saved.get("slug"):
        try:
            with open(path, "w", encoding="utf-8") as handle:
                json.dump({"slug": slug, "high_gb": round(high, 2),
                           "at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")}, handle)
        except OSError:
            pass
    dropped, floor = round(high - free, 2), setting["disk_floor"]
    allowed = max(len(held), 1) * setting["disk_peak"] if setting["disk_peak"] else None
    warning = None
    if floor and free < floor:
        warning = f"{free:.1f} GB free, below the floor {floor:g}"
    elif allowed and dropped > allowed:
        warning = (f"{dropped:g} GB less than the delivery's highest ({high:g}), more than {allowed:g} for "
                   f"{max(len(held), 1)} cop{'y' if max(len(held), 1) == 1 else 'ies'}")
    if warning:
        try:
            machine = memoria.load()
            mine = memoria_key(ledger)
            busy = sorted({" ".join(str(item["nome"]).split())[:60] for item in machine["reservas"] + machine["pedidos"]
                           if item.get("projeto") != mine and item.get("nome")})
        except (memoria.Corrupt, OSError):
            busy = []
        warning += (": the free disk is the machine's, so first check whether another project on it grew meanwhile"
                    + (f" (among them {', '.join(busy)}, holding memory now; one with no reservation can grow too)"
                       if busy else "")
                    + "; then look for what verification writes outside the worktree (a tool's temporary folder, test "
                    "output) and for leftover copies; "
                    + ("run ledger.py footprint, show the user what the project leaves on this machine and propose "
                       "what can go (a snapshot never read, a worktree already integrated, a finished delivery's stack, "
                       "a build clone after its artifact), deleting only on their yes" if footprint_lines(root) else
                       "list what the project leaves on this machine under \"O que o projeto deixa na máquina\" in "
                       "CLAUDE.local.md, and ledger.py footprint measures it"))
    return {"free_gb": round(free, 2), "high_gb": round(high, 2), "dropped_gb": dropped, "floor_gb": floor,
            "allowed_gb": allowed, "warning": warning}


FOOTPRINT_SECTION = "o que o projeto deixa na maquina"
COMMAND_SECONDS = 60
UNITS = {"b": 1, "kb": 10 ** 3, "mb": 10 ** 6, "gb": 10 ** 9, "tb": 10 ** 12,
         "kib": 2 ** 10, "mib": 2 ** 20, "gib": 2 ** 30, "tib": 2 ** 40}


def footprint_lines(root):
    """CLAUDE.local.md, O que o projeto deixa na máquina: its filled bullets with a text in backticks, or None with no
    such section."""
    try:
        with open(os.path.join(root, "CLAUDE.local.md"), encoding="utf-8") as handle:
            rows = handle.read().splitlines()
    except (OSError, ValueError):
        return None
    lines, inside = None, False
    for row in rows:
        if row.startswith("#"):
            inside = plain_text(row.lstrip("# ").strip()) == FOOTPRINT_SECTION
            lines = [] if inside and lines is None else lines
        elif inside and row.lstrip().startswith("- ") and "_(" not in row and re.search(r"`[^`]+`", row):
            lines.append(row.strip()[2:].strip())
    return lines


def footprint_of(root):
    """Each declared path or glob (relative to the project root; ~ and environment variables expanded) with its size and
    last write, and each line of the declared command ending in a size; largest first. None with nothing declared."""
    lines = footprint_lines(root)
    if not lines:
        return None
    items, missing, errors = [], [], []
    for line in lines:
        ticked = re.search(r"`([^`]+)`", line)
        if plain_text(line).startswith("comando"):
            listed, error = command_sizes(ticked.group(1), root)
            items += listed
            errors += [error] if error else []
            continue
        pattern = os.path.expandvars(os.path.expanduser(ticked.group(1).strip()))
        item = line[ticked.end():].strip(" :;,.-—–") or ticked.group(1).strip()
        found = glob.glob(pattern if os.path.isabs(pattern) else os.path.join(glob.escape(root), pattern))
        missing += [] if found else [ticked.group(1).strip()]
        for match in sorted(found):
            size, written = tree_size(match)
            items.append({"path": os.path.normpath(match), "item": item, "bytes": size, "written": written})
    items.sort(key=lambda entry: -entry["bytes"])
    return {"items": items, "missing": missing, "errors": errors}


def tree_size(path):
    """Bytes under path and its last write (ISO), never following a link or a junction."""
    size, latest, stack = 0, 0.0, [path]
    while stack:
        current = stack.pop()
        try:
            info = os.lstat(current)
        except OSError:
            continue
        latest = max(latest, info.st_mtime)
        # a junction is a reparse point that lstat does not report as a link
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            continue
        if stat.S_ISDIR(info.st_mode):
            try:
                stack += [entry.path for entry in os.scandir(current)]
            except OSError:
                pass
        else:
            size += info.st_size
    written = datetime.datetime.fromtimestamp(latest).isoformat(timespec="minutes") if latest else None
    return size, written


def command_sizes(command, root):
    """The project command's lines that end in a size (12kB, 1.5GB, 3 GiB; a trailing note in parentheses dropped), as
    items; and an error, or None."""
    import gate  # the shell and the Ambiente dos comandos prefix the gate runs the project's commands with
    shell, prefix = gate.bash(), gate.environment(root)
    line = f"{prefix} && {command}" if prefix else command
    # Output goes to a file, not a pipe: a child left running would hold a pipe past the limit (as in gate.py).
    with tempfile.TemporaryFile() as out:
        process = subprocess.Popen([shell, "-c", line] if shell else line, shell=not shell, cwd=root,
                                   stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT,
                                   start_new_session=os.name != "nt")
        try:
            code = process.wait(timeout=COMMAND_SECONDS)
        except subprocess.TimeoutExpired:
            if os.name == "nt":
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)], capture_output=True)
            else:
                os.killpg(process.pid, signal.SIGKILL)
            process.wait()
            return [], f"{command}: timed out after {COMMAND_SECONDS}s"
        out.seek(0)
        text = out.read().decode("utf-8", errors="replace")
    if code:
        return [], f"{command}: exit {code}: {text.strip()[-300:]}"
    items = []
    for row in text.splitlines():
        row = re.sub(r"\s*\([^()]*\)\s*$", "", row.strip())
        sized = re.search(r"^(.*?)\s+(" + NUMBER + r")\s*([kmgt]?i?b)$", row, re.IGNORECASE)
        if sized and sized.group(3).lower() in UNITS:
            items.append({"path": sized.group(1), "item": "comando", "written": None,
                          "bytes": int(gigabytes(sized.group(2)) * UNITS[sized.group(3).lower()])})
    if text.strip() and not items:
        return [], f"{command}: no line ends in a size (name, then a size such as 1.5GB)"
    return items, None


def human(size):
    for unit, scale in (("GB", 10 ** 9), ("MB", 10 ** 6), ("kB", 10 ** 3)):
        if size >= scale:
            return f"{size / scale:.2f} {unit}"
    return f"{size} B"


def footprint(args):
    root = os.path.dirname(os.path.dirname(os.path.abspath(args.ledger)))
    found = footprint_of(root)
    if args.json:
        print(json.dumps(found or {"items": [], "missing": [], "errors": []}))
        return
    if not found:
        print("nothing declared: list what the project leaves on this machine, a path or glob in backticks per line "
              "(and optionally Comando: `<command>` printing a name and a size per line), under \"## O que o projeto "
              "deixa na máquina\" in CLAUDE.local.md")
        return
    for item in found["items"]:
        print(f"{human(item['bytes']):>9}  {item['written'] or '':16}  {item['path']}  ({item['item']})")
    print(f"total {human(sum(item['bytes'] for item in found['items']))}")
    if found["missing"]:
        print(f"nothing matches: {', '.join(found['missing'])}")
    for error in found["errors"]:
        print(f"command failed: {error}")


def count(text):
    if not text.isdigit():
        raise argparse.ArgumentTypeError(f"a count is a whole number of 0 or more, not {text!r}")
    return int(text)


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--ledger", help="default: .superpowers/ledger.jsonl at the root of this worktree, or of "
                                         "the main worktree when this one has none")
    commands = parser.add_subparsers(dest="command", required=True)
    command = commands.add_parser("start")
    command.add_argument("--slug", required=True)
    command.add_argument("--base", default="HEAD")
    command.add_argument("--plan", help="the approved plan, whose acceptance-criterion ids the gate traces to tests")
    command.add_argument("--archive", action="store_true", help="move an existing delivery aside first")
    command.add_argument("--next", action="store_true", help="prepare the next delivery's spec and plan beside this one")
    command.add_argument("--worktree", help="with --next: the worktree the preparation is written in, no leftover of this delivery")
    command.set_defaults(run=start)
    command = commands.add_parser("add")
    command.add_argument("--agent", required=True, choices=sorted(VERDICTS))
    command.add_argument("--task", default="")
    command.add_argument("--verdict", required=True)
    for severity in SEVERITIES:
        command.add_argument(f"--{severity}", type=count, default=0)
    command.add_argument("--origin", default="", help="design=N,assumption=N,plan=N,execution=N,environment=N")
    command.add_argument("--report", help="the file the manager saved a reviewer or qa report in")
    command.add_argument("--from-agent", help="the agent id: the run is measured from its transcript, and a reviewer "
                         "or qa report is saved from it (with --report too, the run keeps that file)")
    command.add_argument("--head", help="the commit the run reviewed or tested, when the checkout is elsewhere")
    command.add_argument("--seconds", help="how long the run took, from its completion notification: 90, 12m, 1h5m or 12m30s")
    command.add_argument("--tokens", type=count, help="the tokens the run used, from its completion notification")
    command.add_argument("--full", action="store_true", help="the qa ran the project's full test command")
    command.add_argument("--after-full", action="store_true",
                         help="the qa re-ran, after a fix, the flows the full qa failed and those the fix touches")
    command.add_argument("--interface", action="store_true", help="the qa ran the interface (Verificação de interface)")
    command.add_argument("--interface-skipped", action="store_true",
                         help="the dev did not run the interface flows its task changed (its Interface run: says why)")
    command.add_argument("--interface-ran", help="how long the dev spent running the interface flows its task changed, "
                         "from its Interface run: line (90, 12m, 1h5m)")
    command.add_argument("--interface-caught", action="store_true",
                         help="with --interface-ran: that run caught a failure of the product, which the dev fixed")
    command.set_defaults(run=add)
    for name, run in (("claim", claim), ("release", release)):
        command = commands.add_parser(name)
        command.add_argument("--task", required=True)
        if name == "claim":
            command.add_argument("--worktree", help="where the dev works: an existing directory")
            command.add_argument("--origin", help="the commit the dev's work starts from")
            command.add_argument("--why", choices=FIX_REASONS, help="a fix-N's reason: finding (a reviewer or qa "
                                 "FAIL open), gate, red (a failure on integrating), user, finishing (step 5) or lesson")
        command.set_defaults(run=run)
    command = commands.add_parser("pause")
    command.add_argument("--text", required=True)
    command.set_defaults(run=pause)
    command = commands.add_parser("resume")
    command.set_defaults(run=resume)
    command = commands.add_parser("note")
    command.add_argument("--text", required=True)
    command.add_argument("--validar", action="store_true", help="the user validates this decision on return")
    command.add_argument("--recommend", help="what you would decide and why, read with the item")
    command.add_argument("--blocked", metavar="COMMAND",
                         help="an approved action the permission mode refused: a VALIDAR item for the user to run")
    command.set_defaults(run=note)
    command = commands.add_parser("measure")
    command.add_argument("--agent", required=True, choices=sorted(VERDICTS))
    command.add_argument("--task", default="")
    command.add_argument("--seconds", help="how long the run took, from a notification that arrived after its add")
    command.add_argument("--tokens", type=count, help="the tokens the run used, from that same notification")
    command.add_argument("--at", default="", help="the at of the run it completes, as status --json gives it; needed "
                                                  "only when more than one run of that agent is still unmeasured")
    command.set_defaults(run=measure)
    command = commands.add_parser("validate")
    command.add_argument("--id", required=True)
    command.add_argument("--decision", required=True)
    command.set_defaults(run=validate)
    command = commands.add_parser("waive")
    command.add_argument("--agent", required=True, choices=("reviewer", "qa"))
    command.add_argument("--task", default="", choices=("",) + REVIEWS, help="the spec, plan or security review loop to close")
    command.add_argument("--reason", required=True)
    command.set_defaults(run=waive)
    command = commands.add_parser("extend")
    command.add_argument("--reason", required=True)
    command.add_argument("--task", choices=REVIEWS)
    command.set_defaults(run=extend)
    command = commands.add_parser("plan")
    command.add_argument("--path", required=True)
    command.set_defaults(run=plan)
    command = commands.add_parser("scope")
    command.add_argument("--cycle", required=True, help="the cycle's name in the plan (1, 2, R...)")
    command.add_argument("--tasks", required=True, help="its task ids in plan order, comma-separated; empty removes it")
    command.set_defaults(run=scope)
    command = commands.add_parser("mode")
    command.add_argument("mode", choices=("autonomous", "supervised"))
    command.add_argument("--until", help="the time the user is back: HH:MM or an ISO time with its offset")
    command.set_defaults(run=mode)
    command = commands.add_parser("approve")
    command.add_argument("--until", help="the last version the approval covers, x.y.z")
    command.add_argument("--conditions", help="the user's conditions, as said")
    command.add_argument("--revoke", action="store_true", help="ends the standing approval")
    command.set_defaults(run=approve)
    command = commands.add_parser("defer")
    command.add_argument("--text", required=True)
    command.add_argument("--recommend", required=True, help="what you would decide and why, read with the item")
    command.add_argument("--bug", action="store_true", help="a defect: its card on the project's board is a bug")
    command.set_defaults(run=defer)
    command = commands.add_parser("board")
    command.add_argument("--json", action="store_true")
    command.add_argument("--card", metavar="ITEM", help="the marker, or the id, of the item whose card was done")
    command.add_argument("--stage", choices=(*board.STAGES, "gone"))
    command.add_argument("--ref", help="the card's id on the board")
    command.add_argument("--begin", action="store_true", help="open a sync; prints the token that closes it")
    command.add_argument("--end", metavar="TOKEN", help="close the sync that token opened")
    command.add_argument("--failed", choices=BOARD_FAILURES, help="close it as failed, with --token")
    command.add_argument("--token", help="with --failed: the token --begin printed")
    command.add_argument("--tokens", type=count, help="with --end or --failed: the tokens the board's agent used")
    command.add_argument("--drop", action="store_true", help="stop following an archived delivery (--ledger)")
    command.set_defaults(run=board_run)
    command = commands.add_parser("sensitive")
    command.add_argument("--reason", required=True, help="what makes the delivery sensitive (step 0)")
    command.set_defaults(run=sensitive)
    command = commands.add_parser("resolve")
    command.add_argument("--id", required=True)
    command.add_argument("--decision", required=True)
    command.set_defaults(run=resolve)
    command = commands.add_parser("lesson")
    command.add_argument("--text", required=True)
    command.add_argument("--check", default="")
    command.set_defaults(run=lesson)
    command = commands.add_parser("capacity")
    command.add_argument("--json", action="store_true")
    command.add_argument("--rotulo", action="append", default=[],
                         help="reserve the peak for this job (a task id, qa, manager:<task>); repeat per copy")
    command.add_argument("--esperar", action="store_true", help="with --rotulo: wait for the reservation, in turn")
    command.set_defaults(run=capacity)
    command = commands.add_parser("footprint")
    command.add_argument("--json", action="store_true")
    command.set_defaults(run=footprint)
    command = commands.add_parser("liberar")
    command.add_argument("--rotulo", required=True)
    command.set_defaults(run=liberar)
    command = commands.add_parser("status")
    command.add_argument("--json", action="store_true")
    command.add_argument("--check", action="store_true")
    command.add_argument("--tick", action="store_true", help="the heartbeat's call: also records a tick")
    command.set_defaults(run=status)
    command = commands.add_parser("history")
    command.add_argument("paths", nargs="*", help="folders (their ledger*.jsonl) and ledger files; default: the ledger's folder")
    command.add_argument("--json", action="store_true")
    command.set_defaults(run=history)
    command = commands.add_parser("gate")
    command.add_argument("--verdict", required=True, choices=("READY", "NOT_READY"))
    command.add_argument("--failed", help="the checks that failed, comma-separated")
    command.add_argument("--version", help="the version the delivery publishes (the Versão line)")
    command.set_defaults(run=gate_run)
    args = parser.parse_args()
    args.named = bool(args.ledger)
    args.ledger = args.ledger or default_ledger(args.command)
    global NEEDS_INTERFACE, INTERFACE_AT_END
    NEEDS_INTERFACE = interface_line(args.ledger)
    INTERFACE_AT_END = interface_at_end(args.ledger)
    preparation_only(args)
    shared = os.path.exists(memoria.path())  # no file, no reservation to renew or free: no git call per command
    if shared and not (args.command == "status" and args.json) and args.command != "history":  # the mod's and the hub's read keep no dead session's
        memoria.renew(memoria_key(args.ledger))
    args.run(args)
    label = freed_label(args)
    if label and shared:
        try:
            tasks = {entry.get("task") for entry in read(args.ledger) if entry.get("task")} if label == "qa" else ()
            memoria.release(memoria_key(args.ledger), label, family=memoria.QA if label == "qa" else None, keep=tasks)
        except (memoria.Busy, memoria.Corrupt, OSError) as problem:
            print(f"memory reservation {label} not released ({problem}): ledger.py liberar --rotulo {label}",
                  file=sys.stderr)


if __name__ == "__main__":
    main()
