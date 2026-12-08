export type Study = {
  stage: number
  level: string
  question: string
  openBlocks: string[]
  todo: string[]
}

declare module 'claude-code' {
  interface PluginState {
    'labcoat-band': { study: Study | null }
  }
}
