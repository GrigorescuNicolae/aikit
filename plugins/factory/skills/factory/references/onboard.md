# Detect and confirm setup

Setup is interactive, not a board-creation command. Use AskUserQuestion, recommended option
first, and inspect discoverable facts before asking.

1. Validate Linux, Git, Python 3.10+, the repository/main checkout, remote and base branch.
   Check `gh` authentication for GitHub, or Azure CLI plus the `azure-devops` extension and
   existing authentication for ADO cloud. Do not install, authenticate or request credentials
   automatically. No GitHub Project scopes are needed.
2. Confirm tracker provider/repository or organization/project separately from code-host
   repository and target base. Detect candidates, then show exactly what will be used.
   Reject ADO Server and old board config; no migration of old waves.
3. Check engineering/productivity skills, Agent for separate Builder/test-improver and independent reviewer, plus Bash for direct
   CLI lifecycle operations. Workflow is optional for the same single review adapter. Missing
   capabilities stop execution with a concrete recommendation; never emulate a forbidden
   tool, broaden permissions or edit harness configuration to get past a refusal.
4. Show the minimal configuration from
   `${CLAUDE_PLUGIN_ROOT}/skills/factory/references/config.md` and narrow ignore changes
   for local deliverables/cache/worktrees. Ask before writing. Do not overwrite existing
   unrelated settings or ignore the whole `.claude` directory.
5. Validate config and read-only provider access through the helpers. No board creation,
   label creation, status edits or live smoke-test writes as a setup check.

End with result (confirmed tracker/code host/base), evidence, blockers and ONE next
recommendation with its reason, usually `/factory-plan` for the selected idea/item. Never
invoke the recommendation. Local tests and authorized real-provider smoke tests are separate.
