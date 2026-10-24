export type Line = {
  model: string
  percent?: number
  tokens?: number
  window: number
  cost?: number
  branch?: string
  folder: string
}

export type Cache = {
  at: number
  now: number
}

declare module 'claude-code' {
  interface PluginState {
    statusline: { line: Line | null; cache: Cache | null }
  }
}
