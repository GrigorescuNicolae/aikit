export type Settings = {
  claudeTail: boolean
  diffs: boolean
  outputs: boolean
  factory: boolean
}

/*
 * a stagecraft work item a person holds, from its factory's `waiting` record: the human-approval gates it waits on,
 * the manual exits open to a person, and the limits it is parked at
 */
export type FactoryWaiting = {
  factory: string
  key: string
  title: string | null
  stage: string
  cycle: number
  since: string | null
  gates: string[]
  manual: string[]
  parked: string[]
}
/* isSwampRepo: a .swamp.yaml at or above the session's folder; factories: the stagecraft factories by name */
export type FactorySnapshot = {
  isSwampRepo: boolean
  factories: string[]
  hasStudio: boolean
  waiting: FactoryWaiting[]
  problems: string[]
  error: string | null
}

export type ToolboxTab = 'view' | 'mcp' | 'plugins' | 'setup'

/* one optional machine tool: whether the toolbox found it, and where */
export type SetupTool = { key: string; installed: boolean; path?: string }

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

/* a run of tool calls with no text between them, keyed by its first call's id */
export type ToolCallGroup = { calls: { id: string; tool: string; summary: string; file?: string }[] }
/* when a call ran, as tool.call saw it; no endedAt while it runs, no startedAt for a failure read from the transcript */
export type CallRun = { startedAt?: number; endedAt?: number; isErrored?: boolean }

declare module 'claude-code' {
  interface PluginState {
    toolbox: { settings: Settings; isOpen: boolean; durationMs: StateFamily<number>; toolGroup: StateFamily<ToolCallGroup | null>; groupOf: StateFamily<string | null>; groupOpen: StateFamily<boolean>; callRun: StateFamily<CallRun | null>; openGroup: string | null; activeTurn: { id: string; messageId?: string } | null; answerMetrics: StateFamily<AnswerMetrics | null>; workingMessages: StateFamily<boolean>; mcp: McpState; tab: ToolboxTab; setup: SetupTool[]; restoreOpen: boolean; factorySnapshot: Shaped<FactorySnapshot | null>; factoryRefreshing: boolean; factoryStudioUrl: string | null }
  }
}
