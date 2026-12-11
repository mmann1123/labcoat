import { expect, test } from 'claude-code/testing'

const ROOT = '/study'
const BAND = { plugin: 'labcoat-band', component: 'AbovePrompt', props: { hasSurvey: false, isCollapsed: false, isWorking: false, maxRows: 8, bodyColumns: 120, scroll: { offset: 0, bodyRows: 8 }, view: {} } } as const

// A stage-2 study: two searches, three screened records (one undecided), nothing fetched yet.
function files(over: Record<string, string> = {}): Record<string, string> {
  return {
    [`${ROOT}/labcoat/state.json`]: JSON.stringify({ stage: 2, level: 'lite', question: 'q' }),
    [`${ROOT}/labcoat/screening.csv`]:
      'key,doi,title,abstract,decision\nk1,10.1/a,A,"has, a comma",include\nk2,10.1/b,B,"multi\nline",\nk3,10.1/c,C,x,exclude\n',
    ...over,
  }
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
function serve(on: any, fs: Record<string, string>) {
  const dirs = new Set(Object.keys(fs).flatMap(p => p.split('/').slice(1, -1).map((_, i, a) => '/' + a.slice(0, i + 1).join('/'))))
  dirs.add(`${ROOT}/labcoat/search`)
  on('session.start', (_: unknown, e: { cwd: string }) => ({ cwd: e.cwd }))
  on('session.cwd', () => ({ value: ROOT }))
  on('fs.exists', (_: unknown, e: { path: string }) => ({ value: e.path in fs || dirs.has(e.path) }))
  on('fs.read', (_: unknown, e: { path: string }) => (e.path in fs ? { value: fs[e.path] } : { deny: 'no such file' }))
  on('fs.list', (_: unknown, e: { path: string }) => ({
    value: e.path === `${ROOT}/labcoat/search`
      ? [{ name: 'a.csv', kind: 'file' }, { name: 'b.csv', kind: 'file' }]
      : [],
  }))
}

test('stage 2 shows the computed next step, the stage extras and hover lines', async ($, on) => {
  serve(on, files())
  await $.session.start({ cwd: ROOT, surface: 'terminal', isInteractive: true })
  const ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
  expect((await ui.find({ type: 'Text', text: /Literature and gaps stage \(2 of 6\)/ }))).toBeTruthy()
  expect((await ui.find({ type: 'Button', key: 'next' }))?.props.label).toBe('▶ Screen 1 record')
  expect((await ui.find({ type: 'Button', key: 'more' }))?.props.label).toBe('Search more')
  expect((await ui.find({ type: 'Button', key: 'prisma' }))?.props.label).toBe('Screening counts')
  expect((await ui.find({ type: 'Button', key: 'review' }))?.props.label).toBe('/labcoat-review 2')
  expect(await ui.find({ type: 'Button', key: 'audit' })).toBeFalsy()
  expect((await ui.find({ type: 'Text', text: /prior-art hunter/ }))).toBeTruthy()
  await ui.unmount()
})

test('stage 2 moves on to downloads once screening is done', async ($, on) => {
  serve(on, files({
    [`${ROOT}/labcoat/screening.csv`]: 'key,decision\nk1,include\n',
    [`${ROOT}/labcoat/reading_list.csv`]: 'doi,title,year,status,pdf,source,why,url\n10.1/a,A,2020,needs-manual,a.pdf,,,https://doi.org/10.1/a\n',
  }))
  await $.session.start({ cwd: ROOT, surface: 'terminal', isInteractive: true })
  const ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
  expect((await ui.find({ type: 'Button', key: 'next' }))?.props.label).toBe('⬇ 1 paper to download')
  expect((await ui.find({ type: 'Button', key: 'scan' }))?.props.label).toBe('I saved the PDFs')
  expect(await ui.find({ type: 'Button', key: 'dl' })).toBeFalsy()
  await ui.unmount()
})

test('stage 3 offers the audit, and every surface draws the band', async ($, on) => {
  serve(on, files({ [`${ROOT}/labcoat/state.json`]: JSON.stringify({ stage: 3, level: 'full' }) }))
  await $.session.start({ cwd: ROOT, surface: 'terminal', isInteractive: true })
  for (const surface of ['terminal', 'desktop', 'vscode', 'mobile'] as const) {
    const ui = await $.ui.mount({ ...BAND, surface })
    expect((await ui.find({ type: 'Text', text: /Experiment plan stage/ }))).toBeTruthy()
    await ui.unmount()
  }
})
