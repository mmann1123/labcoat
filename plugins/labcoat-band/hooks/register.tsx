import { atom, read, update } from 'claude-code'
import type { EngineInterface as Engine, Register } from 'claude-code'

import type { Lit, Study } from '../types'

// Mirrors STAGES and NEXT in labcoat's scripts/lc/state.py.
const STAGES: Record<number, [string, string | null]> = {
  1: ['Question', '/labcoat-start'],
  2: ['Literature and gaps', '/labcoat-lit'],
  3: ['Experiment plan', '/labcoat-plan'],
  4: ['Run and confirm', '/labcoat-run'],
  5: ['Scope', '/labcoat-scope'],
  6: ['Write', '/labcoat-draft'],
  7: ['Submitted', null],
}

const study = atom({ plugin: 'labcoat-band', key: 'study' } as const, null)

const OBJ = /^###\s+(O-\d+)\s+\[(BLOCK|MAJOR|MINOR)\]\s*(.*)$/
const ANSWER = /^\s*-\s+answer:\s*\S/
// An open item in labcoat/todo.md; ticked ones are `- [x]`.
const TODO = /^\s*[-*]\s+\[ \]\s+(.+)$/
// Mirror scripts/lc/venue.py: a section is unwritten while it holds \lcskel{...} or [...]{.lcskel}.
const SKEL = /\\lcskel\b|\{\.lcskel\}/
const TEX_SEC = /\\section\*?\{([^}]*)\}/
const MD_HEAD = /^(#{1,6})\s+(.+?)\s*(?:\{[^}]*\})?\s*$/

// Top-level sections of the manuscript files that still hold skeleton markers; null when no manuscript file exists.
async function unwritten($: Engine, root: string): Promise<string[] | null> {
  let files: string[] = ['paper/article.tex']
  try {
    const cfg = JSON.parse(await $.fs.read(`${root}/labcoat/config.json`))
    if (Array.isArray(cfg.manuscript) && cfg.manuscript.length) files = cfg.manuscript.map(String)
  } catch {
    // no config.json: labcoat's default manuscript path
  }
  const out: string[] = []
  let found = false
  for (const f of files) {
    const path = `${root}/${f}`
    if (!(await $.fs.exists(path))) continue
    found = true
    const text = String(await $.fs.read(path))
    if (f.endsWith('.tex')) {
      const parts = text.split(new RegExp(TEX_SEC.source, 'g'))
      for (let i = 1; i + 1 < parts.length; i += 2) {
        if (SKEL.test(parts[i + 1] ?? '')) out.push((parts[i] ?? '').trim())
      }
    } else {
      const lines = text.split('\n')
      const heads: [number, number, string][] = []
      lines.forEach((l, i) => {
        const m = l.match(MD_HEAD)
        if (m && m[1] && m[2]) heads.push([i, m[1].length, m[2].trim()])
      })
      const top = Math.min(...heads.map(h => h[1]))
      const tops = heads.filter(h => h[1] === top)
      tops.forEach(([i, , title], j) => {
        const end = j + 1 < tops.length ? (tops[j + 1] as [number, number, string])[0] : lines.length
        if (SKEL.test(lines.slice(i + 1, end).join('\n'))) out.push(title)
      })
    }
  }
  return found ? out : null
}

// Rows of a CSV file as objects; handles quoted fields with commas, quotes and newlines.
function csvRows(text: string): Record<string, string>[] {
  const rows: string[][] = []
  let row: string[] = [], f = '', q = false
  for (let i = 0; i < text.length; i++) {
    const c = text[i]
    if (q) {
      if (c === '"' && text[i + 1] === '"') { f += '"'; i++ }
      else if (c === '"') q = false
      else f += c
    } else if (c === '"') q = true
    else if (c === ',') { row.push(f); f = '' }
    else if (c === '\n' || c === '\r') {
      if (c === '\r' && text[i + 1] === '\n') i++
      row.push(f); f = ''
      if (row.some(x => x !== '')) rows.push(row)
      row = []
    } else f += c
  }
  if (f !== '' || row.length) { row.push(f); if (row.some(x => x !== '')) rows.push(row) }
  const head = rows.shift() ?? []
  return rows.map(r => Object.fromEntries(head.map((h, i) => [h, r[i] ?? ''])))
}

async function readIf($: Engine, path: string): Promise<string> {
  return (await $.fs.exists(path)) ? String(await $.fs.read(path)) : ''
}

// Stage 2 progress from labcoat's own files (scripts/lc/lit.py, screen.py, gaps.md).
async function litProgress($: Engine, root: string): Promise<Lit> {
  let litDir = 'literature'
  try {
    const cfg = JSON.parse(await $.fs.read(`${root}/labcoat/config.json`))
    if (typeof cfg.lit_dir === 'string' && cfg.lit_dir) litDir = cfg.lit_dir
  } catch {
    // no config.json: labcoat's default literature folder
  }
  const sdir = `${root}/labcoat/search`
  const searches = (await $.fs.exists(sdir))
    ? (await $.fs.list(sdir)).filter((f: { name: string; kind: string }) => f.kind === 'file' && f.name.endsWith('.csv')).length
    : 0
  const screen = csvRows(await readIf($, `${root}/labcoat/screening.csv`))
  const reading = csvRows(await readIf($, `${root}/labcoat/reading_list.csv`))
  let unbriefed = 0
  for (const r of reading) {
    if (!['downloaded', 'manual-done'].includes(r.status ?? '') || !r.pdf) continue
    const pdf = `${root}/${litDir}/${r.pdf}`
    if ((await $.fs.exists(pdf)) && !(await $.fs.exists(pdf.replace(/\.pdf$/i, '.md')))) unbriefed++
  }
  const gapsText = (await readIf($, `${root}/labcoat/gaps.md`)).replace(/<!--[\s\S]*?-->/g, '')
  return {
    searches,
    screened: screen.length,
    undecided: screen.filter(r => !(r.decision ?? '').trim()).length,
    listed: reading.length,
    toDownload: reading.filter(r => r.status === 'needs-manual').length,
    unbriefed,
    gaps: (gapsText.match(/^##\s+G-\d+/gm) ?? []).length,
  }
}

async function findRoot($: Engine, cwd: string): Promise<string | null> {
  let dir = cwd.replace(/\/+$/, '') || '/'
  for (;;) {
    if (await $.fs.exists(`${dir}/labcoat/state.json`)) return dir
    if (dir === '/' || dir === '') return null
    dir = dir.slice(0, dir.lastIndexOf('/')) || '/'
  }
}

async function refresh($: Engine): Promise<void> {
  let next: Study | null = null
  try {
    const root = await findRoot($, await $.session.cwd())
    if (root) {
      const st = JSON.parse(await $.fs.read(`${root}/labcoat/state.json`))
      const openBlocks: string[] = []
      const dir = `${root}/labcoat/reviews`
      if (await $.fs.exists(dir)) {
        const files = (await $.fs.list(dir))
          .filter((f: { name: string; kind: string }) => f.kind === 'file' && /^R-.*\.md$/.test(f.name))
          .map((f: { name: string }) => f.name)
          .sort()
        for (const name of files) {
          let cur: { id: string; block: boolean; answered: boolean } | null = null
          const flush = () => {
            if (cur && cur.block && !cur.answered) openBlocks.push(`${name.replace(/\.md$/, '')} ${cur.id}`)
          }
          for (const line of String(await $.fs.read(`${dir}/${name}`)).split('\n')) {
            const m = line.match(OBJ)
            if (m) {
              flush()
              cur = { id: m[1] ?? '', block: m[2] === 'BLOCK', answered: false }
            } else if (cur && ANSWER.test(line)) {
              cur.answered = true
            }
          }
          flush()
        }
      }
      const todo: string[] = []
      const todoPath = `${root}/labcoat/todo.md`
      if (await $.fs.exists(todoPath)) {
        for (const line of String(await $.fs.read(todoPath)).split('\n')) {
          const m = line.match(TODO)
          if (m && m[1]) todo.push(m[1].trim())
        }
      }
      if (st.level !== 'off') {
        next = {
          stage: Number(st.stage) || 1,
          level: String(st.level || 'full'),
          question: String(st.question || ''),
          openBlocks,
          todo,
          unwritten: Number(st.stage) === 6 ? await unwritten($, root) : null,
          lit: Number(st.stage) === 2 ? await litProgress($, root) : null,
        }
      }
    }
  } catch {
    next = null
  }
  await update($, study, () => next)
}

type Act = { id: string; label: string; fill: string; help: string; hotkey?: string }

// What each gate's review is (mirrors the README's gate list).
const REVIEW_HELP: Record<number, string> = {
  1: 'self-check that the question is answerable with this data and not already answered',
  2: 'the prior-art hunter: a fresh reviewer searches for a paper that already did this',
  3: 'design review: a fresh reviewer attacks the experiment plan before anything runs',
  4: 'blind read: a fresh reviewer checks the results without seeing your conclusions',
  5: 'desk-reject editor: is the scope worth a paper, next to the closest prior work?',
  6: 'Reviewer 2 reads the whole paper with every check at strict',
}

const STAGE_HELP: Record<number, string> = {
  1: 'settles the question, hypotheses that can fail, the study type and the briefer template',
  3: 'designs experiments in plan mode, each with a prediction that can fail, and registers them',
  4: 'runs registered experiments, audits inputs first, locks results and records findings',
  5: 'decides what the paper claims and plans every figure and table',
  6: 'picks the journal, checks its rules and plans the paper skeleton for you to approve',
}

// The literature stage's next step, from its files.
function litNext(l: Lit): Act {
  const n = (k: number, one: string, many: string) => `${k} ${k === 1 ? one : many}`
  if (l.searches === 0)
    return { id: 'next', label: '▶ Search the literature', fill: '/labcoat-lit start with the searches',
      help: 'several OpenAlex searches built from question.md, each logged in novelty.md' }
  if (l.screened === 0)
    return { id: 'next', label: '▶ Screen the search hits', fill: '/labcoat-lit write the screening criteria, then import and screen the search hits',
      help: 'include/exclude criteria written first, then every hit decided on title and abstract' }
  if (l.undecided > 0)
    return { id: 'next', label: `▶ Screen ${n(l.undecided, 'record', 'records')}`, fill: `/labcoat-lit screen the ${l.undecided} undecided records in labcoat/screening.csv`,
      help: 'include or exclude each on title and abstract; gate 2 fails while any is undecided' }
  if (l.listed === 0)
    return { id: 'next', label: '▶ Fetch the PDFs', fill: '/labcoat-lit fetch the PDFs for the screened-in papers',
      help: 'downloads legal open-access PDFs and lists the rest for you to get' }
  if (l.toDownload > 0)
    return { id: 'next', label: `⬇ ${n(l.toDownload, 'paper', 'papers')} to download`, fill: 'Show me labcoat/to_download.md: each paper\'s title, its full link and the file name to save it under.',
      help: 'papers with no open-access copy; get them through your library' }
  if (l.unbriefed > 0)
    return { id: 'next', label: `▶ Brief ${n(l.unbriefed, 'PDF', 'PDFs')}`, fill: `/labcoat-lit brief the ${l.unbriefed} PDFs that have no briefer yet`,
      help: 'one briefer per PDF, with verbatim quotes and page numbers, written blind to your hypotheses' }
  if (l.gaps === 0)
    return { id: 'next', label: '▶ Find the gaps', fill: '/labcoat-lit find the gaps and write them to labcoat/gaps.md',
      help: 'what the papers leave open, as G-## entries; gate 2 needs at least one' }
  return { id: 'next', label: '▶ Gate 2: prior-art review', fill: '/labcoat-review 2',
    help: `${REVIEW_HELP[2]}; then lc gate 2` }
}

function actions(s: Study): Act[] {
  const out: Act[] = []
  const todo = s.todo ?? []
  const [, cmd] = STAGES[s.stage] ?? ['?', null]
  // Next step.
  if (s.stage === 2 && s.lit) out.push({ ...litNext(s.lit), hotkey: '1' })
  else if (s.stage === 6 && s.unwritten && s.unwritten.length > 0)
    out.push({ id: 'next', label: `✎ Draft ${s.unwritten[0]} (${s.unwritten.length} left)`, hotkey: '1',
      fill: `/labcoat-draft ${s.unwritten[0]}`, help: 'writes this section from your records, then checks its numbers and citations' })
  else if (cmd)
    out.push({ id: 'next', label: s.stage === 6 && s.unwritten === null ? `▶ ${cmd}: plan the skeleton` : `▶ ${cmd}`, hotkey: '1',
      fill: cmd, help: STAGE_HELP[s.stage] ?? '' })
  // Stage extras.
  const l = s.lit
  if (s.stage === 1)
    out.push({ id: 'types', label: 'Study types', hotkey: '3', fill: 'Run lc types and tell me which study type fits my question, and why.',
      help: 'the five study types and which fits your question; each brings its own checks' })
  if (s.stage === 2 && l) {
    if (l.searches > 0)
      out.push({ id: 'more', label: 'Search more', hotkey: '3', fill: '/labcoat-lit run more searches on:',
        help: 'new wording or citation chasing; each search is logged and screened like the rest' })
    if (l.toDownload > 0) {
      if (!out[0]?.label.startsWith('⬇'))
        out.push({ id: 'dl', label: `⬇ To download (${l.toDownload})`, hotkey: '4',
          fill: 'Show me labcoat/to_download.md: each paper\'s title, its full link and the file name to save it under.',
          help: 'papers with no open-access copy; get them through your library' })
      out.push({ id: 'scan', label: 'I saved the PDFs', hotkey: '5',
        fill: 'I saved the papers into the literature folder. Run lc fetch --scan and tell me what was picked up.',
        help: 'picks up the PDFs you saved and updates the reading list' })
    }
    if (l.screened > 0)
      out.push({ id: 'prisma', label: 'Screening counts', hotkey: '6', fill: 'Run lc screen summary and show me the screening flow counts.',
        help: 'found, duplicates, screened and included, written to prisma.md' })
  }
  if (s.stage === 3 || s.stage === 4)
    out.push({ id: 'audit', label: '/labcoat-audit', hotkey: '3', fill: '/labcoat-audit',
      help: 'checks data inputs and the holdout: leakage, fill values, units, duplicates' })
  // Review, unless it is already the next step.
  if (s.stage <= 6 && out[0]?.fill !== `/labcoat-review ${s.stage}`)
    out.push({ id: 'review', label: `/labcoat-review ${s.stage}`, hotkey: '2', fill: `/labcoat-review ${s.stage}`,
      help: REVIEW_HELP[s.stage] ?? 'an adversarial review of the current work' })
  // Always.
  if (todo.length > 0) {
    // /btw answers beside the running session, without tools, so the items go in the question itself.
    const shown = todo.slice(0, 15).map((t, i) => `(${i + 1}) ${t}`).join('; ')
    const more = todo.length > 15 ? `; and ${todo.length - 15} more` : ''
    out.push({ id: 'todo', label: `☐ To do (${todo.length})`, hotkey: 't',
      fill: `/btw Open items in labcoat/todo.md: ${shown}${more}. Given where the study is, which should I do next, and why? Just answer; do not start any.`,
      help: 'asks which open item in labcoat/todo.md to do next, without starting it' })
  }
  out.push({ id: 'codes', label: 'Codes', hotkey: 'c', fill: 'Run lc ref and list this study\'s codes as links, each with a one-line gloss.',
    help: 'every F-, G-, E-, D- and review code in the study, linked to where it is defined' })
  out.push({ id: 'status', label: 'Status', hotkey: 's', fill: 'Run lc status and tell me what is next.',
    help: 'lc status: the stage, what the gate still needs, and the next step' })
  return out
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    const r = await next(e)
    await refresh($)
    return r
  })

  on('turn.complete', async ($, e, next) => {
    const r = await next(e)
    await refresh($)
    return r
  })

  on('tool.call', async ($, e, next) => {
    const r = await next(e)
    if (e.tool === 'Bash' || e.tool === 'Edit' || e.tool === 'Write') await refresh($)
    return r
  })

  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    const s = await read($, study)
    if (!s || e.props.hasSurvey) return next(e)

    const { Box, Text, Button } = $.ui.resolve(e)
    const [name] = STAGES[s.stage] ?? ['?', null]
    const blocks = s.openBlocks.length
    const acts = actions(s)

    return (
      <Box flexDirection="column">
        <Box flexDirection="row" flexWrap="wrap" columnGap={1}>
          <Text weight="bold">
            labcoat · {s.stage <= 6 ? `${name} stage (${s.stage} of 6)` : name}
          </Text>
          <Text dimColor>· checks: {s.level}</Text>
          {blocks > 0 ? (
            <Text color="red">
              · {blocks} blocking review objection{blocks > 1 ? 's' : ''}: {s.openBlocks.slice(0, 2).join(', ')}
              {blocks > 2 ? ' …' : ''}
            </Text>
          ) : (
            <Text dimColor>· no blocking objections</Text>
          )}
        </Box>
        <Box flexDirection="row" flexWrap="wrap" gap={1} marginTop={1}>
          {acts.map(a => (
            <Box hover={{ scope: `lcb-${a.id}` }}>
              <Button
                key={a.id}
                label={a.label}
                hotkey={a.hotkey}
                variant={a.id === 'next' ? 'primary' : undefined}
                dimColor={a.id === 'status' || a.id === 'codes' ? true : undefined}
                onPress={() => $.prompt.fill({ text: `${a.fill} `, mode: 'replace' })}
              />
            </Box>
          ))}
        </Box>
        {/* One fixed row: hovering a button reveals its line here, so nothing moves. */}
        <Box height={1} position="relative">
          {acts.map(a => (
            <Box position="absolute" top={0} left={0} display="none" hover={{ scope: `lcb-${a.id}`, display: 'flex' }}>
              <Text dimColor>{a.label.replace(/^[^A-Za-z/]+/, '')}: {a.help}</Text>
            </Box>
          ))}
        </Box>
      </Box>
    )
  })
}
