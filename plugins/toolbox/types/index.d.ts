export type Settings = {
  claudeTail: boolean
  diffs: boolean
  outputs: boolean
  factory: boolean
}

/* a human-approval gate that alone holds its transition: the owner's call */
export type FactoryGate = { id: string; transition: string }
export type FactoryRun = {
  factory: string
  workItem: string
  stageId: string
  isTerminal: boolean
  cycle: number
  maxCycles: number
  /* entries per stage so far; a stage with none is still ahead */
  cycles: Record<string, number>
  waiting: FactoryGate[]
  history: { at: string; summary: string }[]
}
export type FactoryDefinition = { name: string; stages: { id: string; isTerminal: boolean }[] }
/* isSwampRepo: a .swamp.yaml at or above the session's folder */
export type FactorySnapshot = { isSwampRepo: boolean; factories: FactoryDefinition[]; runs: FactoryRun[]; error: string | null }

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
    toolbox: { settings: Settings; isOpen: boolean; durationMs: StateFamily<number>; toolGroup: StateFamily<ToolCallGroup | null>; groupOf: StateFamily<string | null>; groupOpen: StateFamily<boolean>; callRun: StateFamily<CallRun | null>; openGroup: string | null; activeTurn: { id: string; messageId?: string } | null; answerMetrics: StateFamily<AnswerMetrics | null>; workingMessages: StateFamily<boolean>; mcp: McpState; tab: ToolboxTab; setup: SetupTool[]; restoreOpen: boolean; factorySnapshot: Shaped<FactorySnapshot | null>; factoryNote: string; factoryBusy: boolean; factoryRefreshing: boolean }
  }
}
