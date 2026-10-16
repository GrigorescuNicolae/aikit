export type Settings = {
  claudeTail: boolean
  diffs: boolean
  outputs: boolean
}

export type ToolboxTab = 'view' | 'mcp' | 'plugins'

export type McpMode = 'auto' | 'bypassPermissions'
export type McpProfile = { name: string; error?: string }
export type McpDiscovery = { profilesDir: string; selected: string[]; restart: boolean }
/* a server ~/.claude.json starts in every session; `project` is the folder of a local-scope one */
export type AutoStarting = { name: string; scope: 'user' | 'local'; project?: string }
export type McpState = {
  loading: boolean
  profiles: McpProfile[]
  selected: string[]
  active: string[]
  permissionMode: McpMode
  launch: McpDiscovery | null
  applying: boolean
  opened: boolean
  autoStarting: AutoStarting[]
  error?: string
  notice?: string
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
    toolbox: { settings: Settings; isOpen: boolean; durationMs: StateFamily<number>; activeTurn: { id: string; messageId?: string } | null; answerMetrics: StateFamily<AnswerMetrics | null>; mcp: McpState; tab: ToolboxTab }
  }
}
