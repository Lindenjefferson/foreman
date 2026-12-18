// Mod (Claude Code v2.1.287 or later): the delivery's progress, drawn from `ledger.py status --json`, in Portuguese
// (the user reads it; the ledger's own text stays in English for the manager). While the ledger of this worktree has
// a delivery, rows under the prompt, below Claude Code's hint line (the mode, which it keeps drawing live) and so
// below a command status line too, say, nothing cut and a row wider than the terminal giving each of its parts a
// line: the plan
// cycle, whether it is paused and
// the tasks and cycles left; the tasks in flight with their time, a verdict no next step covers and what comes next;
// and the VALIDAR items waiting, in the warning color. Only the first row dims while Claude works.
// /andamento opens a pane in plain words, no ledger codes: what runs now, a table of the plan's cycles (tasks and
// where each stands), what the current cycle did, what comes next, what waits for the user (the VALIDAR items with
// the recommendation the ledger holds for each, the next delivery's too), the next delivery, the later deliveries
// the deferred items were moved to (and the ones with no delivery yet), the earlier cycles, the delivery's files and
// the other fronts (each worktree with a ledger of its own), and answers in text where nothing draws. Every rule
// stays in ledger.py (its steps and scope): this file only lays them out. It checks the ledger file every 5 s and
// runs ledger.py again only when the file changed, or once a minute (every 5 minutes while there is no ledger file).
// It runs ledger.py with the first of python and python3 that is Python 3, as hooks/python.sh does. It also writes
// the account's rate-limit windows to usage-<session id>.json beside the ledger (on session.measure, only when they changed;
// advice for ledger.py, whose `usage` it shows: econômico, the wait for a reset, the pane's usage line). A ledger.py
// failure (a broken ledger, no Python 3) shows in the band and the pane instead of passing for "no delivery". What
// other mods draw on that line stays above the rows, with it.
// On its own, after each read of the status, it sends a native notification (`$.ui.notify`) the moment the delivery
// starts needing the user — the gate ready, the manager asking or stopping, a VALIDAR item — once per state, the
// line of needs itself being the key, so the delivery does not sit waiting for the user to look at the terminal.
// It only reads: it writes nothing to the delivery and submits no prompt (the manager resumes a delivery paused on
// the usage window by itself, sleeping the wait in a background command, as references/pause.md tells it to).
// The pane also gives each foreman agent still running a button that puts its conversation in the main view
// (`$.ui.view`, which only answers the person's own input, as a press of one is), and lists the delivery's
// files (the plan and the reports the ledger kept) as paths for the user to open where they choose.
// For the hub's session watch it also takes away, once a tool call returns (a subagent's too), the wait markers
// hooks/espera.py wrote for it: <session>.<tool_use_id>.json (a question) and each <session>.perm-*.json whose
// "ferramenta" and "alvo" are that call's tool and its command, file_path, path or url, in process, as a hook per tool
// call would cost a process each, also when the call fails. A marker it cannot read or remove leaves the call as it was.

const PANE = 'andamento'
const POLL_MS = 5000
const REFRESH_MS = 60000
const IDLE_REFRESH_MS = 300000
const AGENT = { reviewer: 'revisão', qa: 'qa' }
// each verdict of the ledger, as the user says it
const VERB = { DONE: 'terminou', DONE_WITH_CONCERNS: 'terminou com ressalvas', BLOCKED: 'travou',
               NEEDS_CONTEXT: 'pediu mais contexto', PASS: 'aprovou', FAIL: 'reprovou' }
const GAP = '   '
// How each part of the band is drawn: the quiet ones dim, color only where something runs, failed or waits for you.
const TONE = {
  title: { weight: 'bold' }, quiet: { dimColor: true }, next: {},
  running: { color: 'claude', weight: 'bold' }, done: { dimColor: true }, failed: { color: 'error' },
  ready: { color: 'success', weight: 'bold' }, you: { color: 'warning', weight: 'bold' },
}

let report = null
let failure = null
let watched = null
let mtime = null
let lastRead = -Infinity
let fronts = []
let python = null
let written = null
let notified = null

function clock(minutes) {
  return minutes < 60 ? `${minutes} min` : `${Math.floor(minutes / 60)}h${String(minutes % 60).padStart(2, '0')}`
}

export function since(at, now) {
  return clock(Math.max(0, Math.floor((now - Date.parse(at)) / 60000)))
}

export function duration(seconds) {
  if (seconds === undefined || seconds === null) return '-'
  return seconds < 60 ? `${seconds} s` : clock(Math.round(seconds / 60))
}

function plural(count, one, many) {
  return `${count} ${count === 1 ? one : many}`
}

function listed(items) {
  return items.length < 2 ? items.join('') : `${items.slice(0, -1).join(', ')} e ${items[items.length - 1]}`
}

function waiting(r) {
  return (r.validar || []).filter((item) => typeof item === 'object' && item.decision === null)
}

// A plan may name its cycles "Ciclo 3" or "ciclo-3": the word is said once.
function cycleName(name) {
  return String(name).replace(/^ciclo[\s_-]+/i, '')
}

function title(r) {
  const scope = r.scope
  const name = scope && cycleName(scope.current)
  const cycle = !scope ? `ciclo ${r.cycle}`
    : name === String(scope.position) ? `ciclo ${scope.position} de ${scope.total}`
    : `ciclo ${name} (${scope.position}º de ${scope.total})`
  const modes = [...(r.autonomous ? ['autônomo'] : []), ...(r.usage && r.usage.economy ? ['econômico'] : [])]
  return [named(r.slug), cycle, ...(modes.length ? [`modo ${listed(modes)}`] : []),
          ...(r.paused ? ['pausada'] : [])].join(', ')
}

// The plan's task ids as they are; the two the manager names itself, in words.
function taskName(task) {
  const fix = /^fix-(\d+)$/.exec(task)
  return task === 'cleanup' ? 'limpeza' : fix ? `correção ${fix[1]}` : task
}

const WINDOW = { five_hour: ['5 h', 'da janela de 5 horas'], seven_day: ['semana', 'da semana'] }

function two(number) {
  return String(number).padStart(2, '0')
}

// ledger.py's wait advice, in the user's local time: "esperar o reset da semana (97% + 9% por execução, volta em 17/10 21:05)".
// With no usable reset time it says none (new Date(null) is the epoch).
function waitText(wait) {
  const at = wait.resets_at ? new Date(wait.resets_at) : null
  const [, name] = WINDOW[wait.window] || [wait.window, `da janela ${wait.window}`]
  const used = `${Math.floor(wait.percent)}%${wait.margin > 0 ? ` + ${Math.round(wait.margin)}% por execução` : ''}`
  if (!at || Number.isNaN(at.getTime())) return `esperar o reset ${name} (${used})`
  const hour = `${two(at.getHours())}:${two(at.getMinutes())}`
  const back = wait.window === 'five_hour' ? `volta às ${hour}` : `volta em ${two(at.getDate())}/${two(at.getMonth() + 1)} ${hour}`
  return `esperar o reset ${name} (${used}, ${back})`
}

function usageLine(usage) {
  const order = Object.keys(WINDOW)
  const windows = Object.entries((usage && usage.windows) || {})
  if (!windows.length) return null
  windows.sort(([a], [b]) => (order.includes(a) ? order.indexOf(a) : 9) - (order.includes(b) ? order.indexOf(b) : 9))
  return `Uso da conta: ${windows.map(([kind, w]) => `${(WINDOW[kind] || [kind])[0]} ${Math.floor(w.percent)}%`).join(', ')}`
}

function left(scope) {
  return `${plural(scope.tasks_left, 'tarefa', 'tarefas')} em ${plural(scope.cycles_left, 'ciclo', 'ciclos')}`
}

// One step of ledger.py's steps, spelled out.
function said(step) {
  // a step with a task is a round of the spec or plan review loop, before the code
  const agent = step.task ? `revisão ${step.task === 'spec' ? 'da spec' : 'do plano'}` : AGENT[step.agent] ?? step.agent
  switch (step.step) {
    case 'dev': return step.task ? `dev de novo na ${taskName(step.task)} (${VERB[step.verdict] ?? step.verdict})`
      : step.tasks ? `dev nas tarefas do ciclo que faltam: ${step.tasks.join(', ')}` : 'primeira tarefa do dev'
    case 'reviewer': return 'revisão'
    case 'qa': return step.rerun ? 'qa de novo nos cenários da correção' : 'qa'
    case 'fix': return `correção (${plural(step.open, 'achado', 'achados')} ${step.agent === 'qa' ? 'do qa' : 'da revisão'})`
    case 'review': return `${agent}, rodada ${step.round} (${plural(step.open, 'achado aberto', 'achados abertos')})`
    case 'ask': return `falar com você (${agent} ainda reprova depois ${step.task ? `de ${step.rounds} rodadas` : 'da correção'})`
    case 'stop': return `parar e registrar como VALIDAR (${agent} ainda reprova depois de ${step.rounds} rodadas)`
    case 'waive': return `dispensar a ${agent} (${plural(step.open, 'achado aberto vai', 'achados abertos vão')} para a Errata)`
    case 'decide': return `decidir ${step.id}: ${short(step.text)}`
    case 'resume': return `retomar a entrega (pausada: ${step.text})`
    case 'security': return `varredura de segurança (${step.reason})`
    case 'newcomer': return 'leitura do newcomer antes do gate'
    case 'leftover': return `limpar a sobra ${step.path ?? step.branch}`
    default: return step.step
  }
}

export function rowText(row) {
  return row.map((part) => part.text).join(GAP)
}

// One line naming everything the delivery needs from the user right now, or null: the gate ready, the manager asking
// or stopping, and the VALIDAR items. It is also the key of the notification, and holds nothing but those needs: a
// new need changes the text, while the delivery going economical or paused does not notify again.
// A delivery already in its base branch waits for the next one to start; one past its steps, for the gate.
const finish = (r) => r.integrated ? `integrada em ${r.integrated}: abrir a próxima entrega`
  : r.ready_for_gate ? 'pronto para o gate' : null

export function waitsForYou(r) {
  if (!r) return null
  const ids = waiting(r).map((item) => item.id)
  const asked = (r.steps || []).filter((step) => step.step === 'ask' || step.step === 'stop').map((step) => said(step))
  const parts = [...(finish(r) ? [finish(r)] : []), ...asked,
                 ...(ids.length ? [`${ids.length === 1 ? '1 decisão espera' : `${ids.length} decisões esperam`} você `
                                   + `(${listed(ids)})`] : [])]
  return parts.length ? listed(parts) : null
}

// The session's foreman agents that have not finished, each with the task of the ledger its description names.
export function paneAgents(list, dispatched) {
  const tasks = Object.keys(dispatched || {})
  return (list || []).filter((agent) => String(agent.type || '').startsWith('foreman:')
                                        && ['pending', 'running', 'waiting'].includes(agent.status))
    .map((agent) => {
      const kind = agent.type.slice('foreman:'.length)
      const task = tasks.filter((name) => String(agent.description || '').includes(name))
        .sort((left, right) => right.length - left.length)[0]
      return { id: agent.id, label: task ? `${kind} ${taskName(task)}` : kind }
    })
}

// The files this delivery wrote, as paths for the user to open: the plan and the reports the ledger kept.
export function deliveryFiles(r) {
  return [...(r.plan ? [`plano: ${r.plan}`] : []),
          ...(r.runs || []).filter((run) => run.report).map((run) => `${run.agent}: ${run.report}`)]
}

// The band's rows, each a list of {text, tone}, a row with nothing left out: where the delivery is and what is left;
// what runs, a verdict no step covers and what comes next; the VALIDAR items that wait for the user.
export function bandRows(r, now, columns = Infinity) {
  const where = [{ text: title(r), tone: 'title' }]
  if (r.scope && r.scope.tasks_left) {
    where.push({ text: `${r.scope.tasks_left === 1 ? 'falta' : 'faltam'} ${left(r.scope)}`, tone: 'quiet' })
  }
  const current = Object.entries(r.dispatched || {})
    .map(([task, at]) => ({ text: `● dev na ${taskName(task)} há ${since(at, now)}`, tone: 'running' }))
  const steps = r.steps || []
  for (const agent of ['reviewer', 'qa']) {
    const verdict = (r[agent] || [])[0]
    if (!verdict || steps.some((step) => step.step === agent || step.agent === agent)) continue
    current.push(verdict.verdict === 'PASS' ? { text: `✓ ${AGENT[agent]}`, tone: 'done' }
      : { text: `✗ ${AGENT[agent]} reprovou, ${plural(verdict.open, 'aberto', 'abertos')}`, tone: 'failed' })
  }
  const wait = r.usage && r.usage.wait
  if (finish(r)) current.push({ text: `✓ ${finish(r)}`, tone: 'ready' })
  else if (steps.length || wait) {
    const decide = steps.filter((step) => step.step === 'decide').map((step) => step.id)
    const left = steps.filter((step) => step.step === 'leftover').length
    const next = [...(wait ? [waitText(wait)] : []),
                  ...steps.filter((step) => !['decide', 'leftover'].includes(step.step)).map((step) => said(step)),
                  ...(left ? [`limpar ${plural(left, 'sobra', 'sobras')}`] : [])]
    current.push({ text: `depois: ${listed(decide.length ? [...next, `decidir ${listed(decide)}`] : next)}`, tone: 'next' })
  }
  const items = waiting(r).length
  const you = items ? [{ text: items === 1 ? '1 decisão espera você' : `${items} decisões esperam você`, tone: 'you' }] : []
  // a row wider than the terminal gives each part its own line: wrapped, the part after the gap would start a line
  // of its own anyway and read as another row
  return [where, current, you].filter((row) => row.length)
    .flatMap((row) => rowText(row).length <= columns ? [row] : row.map((part) => [part]))
}

// The name of a delivery as the band writes it: its slug with spaces.
function named(slug) {
  return String(slug).replace(/[-_]+/g, ' ')
}

// One run of the cycle, in words: "dev terminou a T2.2 (3 min)", "revisão reprovou, com 2 problemas abertos (1 min)".
function done(run) {
  const verb = VERB[run.verdict] ?? run.verdict
  const time = run.seconds ? ` (${duration(run.seconds)})` : ''
  if (run.agent === 'dev') return `dev ${verb}${run.task ? ` a ${taskName(run.task)}` : ''}${time}`
  const who = run.task === 'spec' ? 'revisão da spec' : run.task === 'plan' ? 'revisão do plano' : AGENT[run.agent] ?? run.agent
  const open = run.open ? `, com ${plural(run.open, 'problema aberto', 'problemas abertos')}` : ''
  return `${who} ${verb}${open}${run.waived ? ', dispensada' : ''}${time}`
}

// A cycle's findings in words: "1 problema importante e 2 menores".
function found(cycle) {
  const kinds = [[cycle.critical, 'crítico', 'críticos'], [cycle.important, 'importante', 'importantes'],
                 [cycle.minor, 'menor', 'menores']].filter(([count]) => count)
  if (!kinds.length) return 'nenhum problema'
  return listed(kinds.map(([count, one, many], index) =>
    index ? `${count} ${count === 1 ? one : many}` : `${plural(count, 'problema', 'problemas')} ${count === 1 ? one : many}`))
}

// A long item, cut to one line at a word: the whole text stays in the ledger.
function short(text, max = 120) {
  const plain = String(text).replace(/\s*\(moved here by [^)]*\)\s*$/i, '')
  return plain.length <= max ? plain : `${plain.slice(0, plain.lastIndexOf(' ', max - 1))}…`
}

// The plan's cycles as a table: each one's tasks and where it stands ("✓ feito", "● rodando T1 (1 de 2 feitas)",
// "não começou"), in columns three spaces apart.
function cycleTable(r) {
  const running = Object.keys(r.dispatched || {})
  const rows = r.scope.cycles.map((cycle) => {
    const tasks = cycle.tasks || []
    const now = cycle.left.filter((task) => running.includes(task))
    const count = `${tasks.length - cycle.left.length} de ${tasks.length} feitas`
    const state = !cycle.left.length ? '✓ feito'
      : now.length ? `● rodando ${now.map(taskName).join(', ')} (${count})`
      : cycle.left.length < tasks.length || cycleName(cycle.cycle) === cycleName(r.scope.current) ? `em andamento (${count})`
      : 'não começou'
    return [cycleName(cycle.cycle), short(tasks.join(', '), 40), state]
  })
  const table = [['Ciclo', 'Tarefas', 'Estado'], ...rows]
  const widths = [0, 1].map((column) => Math.max(...table.map((cells) => cells[column].length)))
  return table.map((cells) => cells.map((cell, column) => (column < 2 ? cell.padEnd(widths[column]) : cell)).join('   '))
}

// The deferred items each later delivery will take (a decision "moved to <slug>: ..."), and the ones with no decision
// yet, under "sem entrega ainda"; a decided item that moves nowhere (discarded, fixed) is left out.
function later(deferred) {
  const groups = new Map()
  for (const item of deferred || []) {
    if (!item || typeof item !== 'object') continue
    const moved = /^moved to ([a-z0-9][\w.-]*):/i.exec(item.decision || '')
    if (item.decision && !moved) continue
    const name = moved ? named(moved[1]) : 'sem entrega ainda'
    groups.set(name, [...(groups.get(name) || []), short(item.text)])
  }
  const open = groups.get('sem entrega ainda')
  groups.delete('sem entrega ainda')
  if (open) groups.set('sem entrega ainda', open)
  return [...groups]
}

export function paneLines(r, fronts, now, failure = null) {
  const lines = []
  const section = (head, body) => { if (body.length) lines.push(head, ...body, '') }
  if (r) {
    lines.push(title(r), '')
    const usage = usageLine(r.usage)
    if (usage) lines.push(usage, '')
    section('Rodando agora:', Object.entries(r.dispatched || {})
      .map(([task, at]) => `- dev na ${taskName(task)}, há ${since(at, now)}`))
    if (r.scope && r.scope.tasks_left) section(`Ciclos (faltam ${left(r.scope)}):`, cycleTable(r))
    section('Feito neste ciclo:', (r.runs || []).map((run) => `- ${done(run)}`))
    const steps = r.steps || []
    const yours = steps.filter((step) => step.step === 'ask' || step.step === 'stop')
    if (finish(r)) lines.push(r.integrated ? `Integrada em ${r.integrated}: abrir a próxima entrega.` : 'Pronta para o gate.', '')
    else {
      section('A seguir:', [...(r.usage && r.usage.wait ? [`- ${waitText(r.usage.wait)}`] : []),
                            ...steps.filter((step) => !yours.includes(step)).map((step) => `- ${said(step)}`)])
    }
    const nexts = r.next || []
    section('Esperando você:', [
      ...yours.map((step) => `- ${said(step)}`),
      ...waiting(r).flatMap((item) => [`- ${item.id} ${item.text}`, ...(item.recommend ? [`  recomendo: ${item.recommend}`] : [])]),
      ...nexts.flatMap((front) => (front.validar || []).flatMap((item) => [
        `- ${named(front.slug)}: ${item.id} ${item.text}`, ...(item.recommend ? [`  recomendo: ${item.recommend}`] : [])])),
    ])
    section('Próxima entrega:', nexts.map((front) => `- ${named(front.slug)}, ${(front.pending || []).length
      ? 'em preparo' : 'pronta para começar quando esta chegar ao gate'}`))
    section('Depois desta entrega:', later(r.deferred).flatMap(([name, texts]) => [`- ${name}`, ...texts.map((text) => `  · ${text}`)]))
    section('Ciclos anteriores:', ((r.metrics || {}).cycles || []).slice(0, -1).map((cycle) =>
      `- ciclo ${cycle.cycle}: ${found(cycle)}, ${plural(cycle.fix_rounds, 'rodada', 'rodadas')} de correção, ` +
      `${duration(cycle.seconds)} de agentes`))
    section('Arquivos da entrega:', deliveryFiles(r).map((file) => `- ${file}`))
  } else {
    lines.push(failure ? `ledger.py falhou: ${failure}` : 'Nenhuma entrega aberta nesta worktree.', '')
  }
  section('Outras frentes:', fronts.map((front) => {
    const flying = Object.keys(front.report.dispatched || {}).length
    return `- ${front.name}: ${title({ ...front.report, autonomous: false })}: ${flying} rodando, ` +
      (front.report.integrated ? `integrada em ${front.report.integrated}`
        : front.report.ready_for_gate ? 'pronto para o gate' : plural((front.report.steps || []).length, 'pendente', 'pendentes'))
  }))
  while (lines.length && lines[lines.length - 1] === '') lines.pop()
  return lines
}

// Kept once found; null while neither name is Python 3.
async function interpreter($) {
  for (const name of ['python', 'python3']) {
    try {
      const probe = await $.process.run([name, '-c', 'import sys; sys.exit(sys.version_info[0] < 3)'],
                                        { timeoutMs: 15000 })
      if (probe.exitCode === 0) return (python = name)
    } catch {}
  }
  return null
}

// { report } for a delivery, {} for none, { error } when ledger.py could not answer (a broken ledger, no python).
async function status($, ledger) {
  const name = python || await interpreter($)
  if (!name) return { error: 'no Python 3 on PATH (tried python, python3)' }
  const argv = [name, `${$.plugin.root}/skills/manager/ledger.py`, ...(ledger ? ['--ledger', ledger] : []),
                'status', '--json']
  let out
  try {
    out = await $.process.run(argv, { timeoutMs: 15000 })
  } catch (error) {
    return { error: `could not run python: ${error?.message ?? error}` }
  }
  if (out.exitCode === 0) {
    try {
      return { report: JSON.parse(out.stdout) }
    } catch {
      return { error: 'ledger.py printed no JSON' }
    }
  }
  const message = (out.stderr || '').trim().split('\n').pop() || `ledger.py exited ${out.exitCode}`
  return message.startsWith('no delivery started') ? {} : { error: message }
}

async function read($) {
  ({ report = null, error: failure = null } = await status($))
}

async function modified($, path) {
  try {
    return (await $.fs.stat(path)).mtimeMs
  } catch {
    return null
  }
}

async function refresh($) {
  const now = await $.clock.now()
  watched = report ? report.ledger : `${await $.session.cwd()}/.superpowers/ledger.jsonl`
  const current = await modified($, watched)
  if (current === mtime && now - lastRead < (current === null ? IDLE_REFRESH_MS : REFRESH_MS)) return false
  await read($)
  mtime = current
  lastRead = now
  return true
}

function stamp(iso) {
  if (!iso) return null
  const at = new Date(iso)
  return Number.isNaN(at.getTime()) ? null : at.toISOString()
}

// usage-<session id>.json beside the ledger (one per session: two accounts may work in one project, and ledger.py
// reads its own session's): the windows {kind: {percent, resets_at}} and when they were read. Nothing without a
// ledger file or without windows (an API key); nothing when only the time changed. A window with no usable reset time
// is left out: ledger.py would never expire it. Never throws.
async function writeUsage($) {
  try {
    if (!watched || mtime === null) return
    const windows = {}
    for (const limit of (await $.session.usage()).rateLimits || []) {
      const resets = stamp(limit.resetsAt)
      if (resets) windows[limit.kind] = { percent: limit.percentUsed, resets_at: resets }
    }
    const body = JSON.stringify(windows)
    if (!Object.keys(windows).length || body === written) return
    const folder = watched.slice(0, Math.max(watched.lastIndexOf('/'), watched.lastIndexOf('\\')) + 1)
    const at = new Date(await $.clock.now()).toISOString()
    // shortcut: one small file per session is left in .superpowers/, cleared by hand if they ever pile up
    await $.fs.write(`${folder}usage-${await $.session.id()}.json`, JSON.stringify({ at, windows }))
    written = body
  } catch {}
}

// A native notification the moment the delivery starts needing the user, once per state (ui.notify limits nothing).
async function notifyWaiting($) {
  const line = waitsForYou(report)
  if (line === notified) return
  notified = line
  if (!line) return
  try {
    await $.ui.notify(line, { title: 'foreman' })
  } catch {}
}

async function otherFronts($) {
  let listing = ''
  try {
    listing = (await $.process.run(['git', 'worktree', 'list', '--porcelain'])).stdout
  } catch {
    return []
  }
  const fronts = []
  for (const line of listing.split('\n')) {
    if (!line.startsWith('worktree ')) continue
    const folder = line.slice('worktree '.length).trim()
    const ledger = `${folder}/.superpowers/ledger.jsonl`
    if (report && report.ledger.replaceAll('\\', '/') === ledger.replaceAll('\\', '/')) continue
    if ((await modified($, ledger)) === null) continue
    const found = await status($, ledger)
    if (found.report) fronts.push({ name: folder.split('/').pop(), report: found.report })
  }
  return fronts
}

const TARGETS = ['command', 'file_path', 'path', 'url']  // espera.py's TARGETS
let espera

// The wait markers' folder, as espera.py's pasta() reads it (USERPROFILE first, as Python's expanduser on Windows)
export function esperaPasta(env) {
  if (env.FOREMAN_ESPERA) return env.FOREMAN_ESPERA
  const home = env.USERPROFILE || env.HOME
  return home ? `${home}/.foreman/espera` : null
}

async function clearWait($, e) {
  if (espera === undefined) {
    espera = esperaPasta({ FOREMAN_ESPERA: await $.env.get('FOREMAN_ESPERA'),
                           USERPROFILE: await $.env.get('USERPROFILE'), HOME: await $.env.get('HOME') })
  }
  if (!espera) return
  const session = await $.session.id()
  const target = String(TARGETS.map((key) => e[key]).find((value) => value) ?? '')
  const doomed = []
  for (const entry of await $.fs.list(espera)) {
    if (entry.name === `${session}.${e.tool_use_id}.json`) doomed.push(entry.name)
    else if (entry.name.startsWith(`${session}.perm-`) && entry.name.endsWith('.json')) {
      try {
        const marker = JSON.parse(String(await $.fs.read(`${espera}/${entry.name}`)))
        if (marker.ferramenta === e.tool && marker.alvo === target) doomed.push(entry.name)
      } catch {}
    }
  }
  for (const name of doomed) {
    try {
      await $.fs.remove(`${espera}/${name}`)
    } catch {}
  }
}

export function register(on) {
  on('tool.call', async ($, e, next) => {
    try {
      return await next(e)
    } finally {
      try {
        await clearWait($, e)
      } catch {}
    }
  })

  on('session.start', async ($, e, next) => {
    $.clock.every(POLL_MS, async () => {
      const changed = await refresh($)
      if (changed) await notifyWaiting($)
      if (changed || (report && Object.keys(report.dispatched || {}).length)) $.ui.invalidate('ui.render')
    })
    $.clock.after(0, async () => {
      if (await refresh($)) $.ui.invalidate('ui.render')
      await notifyWaiting($)
      await writeUsage($)
    })
    try {
      await $.command.register({ name: 'andamento', immediate: true,
                                 description: 'Andamento da entrega: o ciclo, os agentes, o que falta e as outras frentes' })
    } catch {}
    return next(e)
  })

  on('session.measure', async ($, e, next) => {
    await writeUsage($)
    return next(e)
  })

  on('command.run', { command: 'andamento' }, async ($) => {
    await read($)
    lastRead = await $.clock.now()
    fronts = await otherFronts($)
    try {
      const placed = await $.ui.open({ id: PANE, title: 'Andamento', closeOnEscape: true })
      if (!placed || placed.isPlaced) return {}
    } catch {}
    return { text: paneLines(report, fronts, await $.clock.now(), failure).join('\n') }
  })

  on('ui.render', { component: 'Pane' }, async ($, e, next) => {
    if (e.requestId !== PANE) return next(e)
    const { Box, Text, Button } = $.ui.resolve(e)
    const lines = paneLines(report, fronts, await $.clock.now(), failure)
    const drawn = lines.map((line, index) =>
      Text({ wrap: 'wrap', ...(index === 0 ? TONE.title : {}), children: [line || ' '] }))
    let agents = []
    try {
      agents = paneAgents(await $.agent.list(), report && report.dispatched)
    } catch {}
    // $.ui.view only answers the person's own input, which a press of these is
    if (agents.length) {
      drawn.push(Text({ children: [' '] }), Text({ ...TONE.quiet, children: ['Abrir a conversa de:'] }),
                 Box({ children: agents.map((agent) => Button({
                   key: `agente-${agent.id}`,
                   label: agent.label,
                   onPress: async () => {
                     try {
                       await $.ui.view({ agentId: agent.id })
                     } catch {}
                   },
                 })) }))
    }
    return Box({ flexDirection: 'column', children: drawn })
  })

  on('ui.render', { component: 'PromptHint' }, async ($, e, next) => {
    if (!report && !failure) return next(e)
    const { Box, Text } = $.ui.resolve(e)
    const rows = report ? bandRows(report, await $.clock.now(), e.viewport && e.viewport.columns)
      : [[{ text: `foreman: ledger.py falhou: ${failure}`, tone: 'failed' }]]
    // a row of one part takes its tone whole; a row of several sets each part apart
    const drawn = rows.map((row, index) => Text({
      wrap: 'wrap', ...(row.length === 1 ? TONE[row[0].tone] : {}), ...(index === 0 && e.props.isWorking ? { dimColor: true } : {}),
      children: row.length === 1 ? [row[0].text]
        : row.flatMap((part, at) => [...(at ? [GAP] : []), Text({ ...TONE[part.tone], children: [part.text] })]),
    }))
    // Claude Code's own hint line (the mode, its live pills) stays first, as it draws it; the band goes under it
    const theirs = await next(e)
    return Box({ flexDirection: 'column', children: theirs ? [theirs, ...drawn] : drawn })
  })
}
