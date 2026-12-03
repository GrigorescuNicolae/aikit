export type SkillRow = { name: string; source: string; mode: 'merge' | 'watch'; paths: string[]; commits: number; files: string[]; sha: string; upstream_sha: string }
export type Workbench = { skills: SkillRow[]; selected: string | null; diff: string; summary: string; output: string; local: string; error: string; busy: boolean; porting: { name: string; agentId: string | null } | null; checkedAt: number | null }
declare module 'claude-code' {
  interface PluginState {
    'vendor-workbench': { workbench: Workbench }
  }
}
