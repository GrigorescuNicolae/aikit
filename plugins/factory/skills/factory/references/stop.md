# /factory stop

Bring a run to rest so the next `/factory run` resumes cleanly.

1. Stop the running wave: TaskStop on the `factory:factory-wave` run (or `x` on it in
   `/workflows`). Agents stop at their next step, not instantly; wait until none is left.
2. For each card in Building, QA or Review that was in that wave, post once on the issue:
   ```
   [orchestrator] [report] 🛑 stopped · <lane> lane
   Did: run stopped by the user
   ✅ Done: branch and PR kept
   Next: the next /factory run
   ```
   Skip Review cards already labelled `merge-ready`.
3. Leave the cards where they are. A card left in Building comes back to Ready on the next
   run (`stranded`); QA and Review cards continue in their lane.
4. Leave worktrees with work in them. Remove clean ones: `git worktree remove <path>` without `--force`.
5. Remove the lock: `rm -r .claude/factory/run.lock`.
6. Report what was in flight and that `/factory run` resumes.

No run going (no lock, no running workflow): say so and stop.
