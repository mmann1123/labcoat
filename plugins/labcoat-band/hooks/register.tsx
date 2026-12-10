import { atom, read, update } from 'claude-code'
import type { EngineInterface as Engine, Register } from 'claude-code'

import type { Study } from '../types'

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
        }
      }
    }
  } catch {
    next = null
  }
  await update($, study, () => next)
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
    const [name, cmd] = STAGES[s.stage] ?? ['?', null]
    const fill = (text: string) => () => $.prompt.fill({ text: `${text} `, mode: 'replace' })
    const blocks = s.openBlocks.length
    // /btw answers beside the running session, without tools, so the items go in the question itself.
    const todo = s.todo ?? []
    const shown = todo.slice(0, 15).map((t, i) => `(${i + 1}) ${t}`).join('; ')
    const more = todo.length > 15 ? `; and ${todo.length - 15} more` : ''
    const askTodo = `/btw Open items in labcoat/todo.md: ${shown}${more}. Given where the study is, which should I do next, and why? Just answer; do not start any.`

    return (
      <Box flexDirection="column" gap={1}>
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
        <Box flexDirection="row" flexWrap="wrap" gap={1}>
          {todo.length > 0 ? (
            <Button key="todo" label={`☐ To do (${todo.length})`} hotkey="t" onPress={fill(askTodo)} />
          ) : null}
          {cmd ? <Button key="next" label={`▶ ${cmd}`} hotkey="1" onPress={fill(cmd)} /> : null}
          {s.stage <= 6 ? (
            <Button key="review" label={`/labcoat-review ${s.stage}`} hotkey="2" onPress={fill(`/labcoat-review ${s.stage}`)} />
          ) : null}
          <Button key="audit" label="/labcoat-audit" hotkey="3" onPress={fill('/labcoat-audit')} />
          <Button key="status" label="status" hotkey="4" onPress={fill('Run lc status and tell me what is next.')} />
        </Box>
      </Box>
    )
  })
}
