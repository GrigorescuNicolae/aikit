export type Settings = {
  claudeTail: boolean
  diffs: boolean
  outputs: boolean
}

export type AnswerMetrics = {
  durationMs: number
  outputTokens?: number
  cacheHitPercent?: number
  reason: 'answer' | 'aborted' | 'refusal' | 'error'
  refusalCategory?: string
}

declare module 'claude-code' {
  interface PluginState {
    toolbox: { settings: Settings; isOpen: boolean; durationMs: StateFamily<number>; activeTurn: { id: string; messageId?: string } | null; answerMetrics: StateFamily<AnswerMetrics | null> }
  }
}
