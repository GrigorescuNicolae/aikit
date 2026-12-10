export type Line = {
  model: string
  percent?: number
  tokens?: number
  window: number
  cost?: number
  branch?: string
  folder: string
}

export type Ttl = '5m' | '1h'

/** The last main-thread request that read or wrote the prompt cache. */
export type Cache = {
  /** when that request started: the cache's lifetime counts from here */
  at: number
  ttl: Ttl
  model: string
  /** prompt tokens: read + written + sent uncached */
  size: number
  /** prompt tokens the cache served */
  read: number
  /** why it re-saved what it should have read, when it did */
  missed?: string
  now: number
}

declare module 'claude-code' {
  interface PluginState {
    statusline: { line: Line | null; cache: Cache | null }
  }
}
