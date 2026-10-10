export type Line = {
  model: string
  percent?: number
  tokens?: number
  window: number
  cost?: number
  branch?: string
  folder: string
}

declare module 'claude-code' {
  interface PluginState {
    statusline: { line: Line | null }
  }
}
