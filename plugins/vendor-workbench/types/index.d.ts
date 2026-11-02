export type SkillRow = { name: string; source: string; mode: 'merge' | 'watch'; commits: number; files: string[]; sha: string; upstream_sha: string }
export type Workbench = { skills: SkillRow[]; selected: string | null; diff: string; output: string; error: string; busy: boolean; checked: boolean; repo: string | null; checkedAt: number | null; rawDiff: boolean }
declare module 'claude-code' {
  interface PluginState {
    'vendor-workbench': { workbench: Workbench }
  }
}
