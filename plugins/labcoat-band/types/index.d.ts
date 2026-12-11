export type Study = {
  stage: number
  level: string
  question: string
  openBlocks: string[]
  todo: string[]
  // stage 6: sections that still hold skeleton markers, in order; null before the manuscript exists
  unwritten: string[] | null
}

declare module 'claude-code' {
  interface PluginState {
    'labcoat-band': { study: Study | null }
  }
}
