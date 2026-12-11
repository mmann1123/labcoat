// Stage 2 progress, read from the literature stage's files; null outside stage 2.
export type Lit = {
  searches: number // files in labcoat/search/
  screened: number // records in labcoat/screening.csv
  undecided: number // records with no decision yet
  listed: number // papers on labcoat/reading_list.csv
  toDownload: number // reading-list papers waiting for a manual download
  unbriefed: number // PDFs on disk with no briefer next to them
  gaps: number // G-## entries in labcoat/gaps.md
}

export type Study = {
  stage: number
  level: string
  question: string
  openBlocks: string[]
  todo: string[]
  // stage 6: sections that still hold skeleton markers, in order; null before the manuscript exists
  unwritten: string[] | null
  lit: Lit | null
}

declare module 'claude-code' {
  interface PluginState {
    'labcoat-band': { study: Study | null }
  }
}
