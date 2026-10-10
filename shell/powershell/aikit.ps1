# aikit shell commands for PowerShell. $PROFILE dot-sources this file (install.ps1 wires it).
# Same commands as shell/fish; the logic lives in ../aikit_mcp.py so both stay identical.
$script:AikitMcp = Join-Path (Split-Path $PSScriptRoot) 'aikit_mcp.py'
$script:AikitPython = if (Get-Command python -ErrorAction SilentlyContinue) { 'python' } else { 'py' }

function Get-AikitMcpName { & $script:AikitPython $script:AikitMcp names 2>$null }

#: Launch claude; -m adds on-demand MCP profiles for this session. -h help.
function cc {
  param(
	  [Alias('m')][string[]]$Mcp,
	  [Alias('h')][switch]$Help,
	  # Position 0 keeps -Mcp name-only: without it `cc --continue` binds the flag to -Mcp.
	  [Parameter(ValueFromRemainingArguments = $true, Position = 0)]$Rest
  )

  if ($Help) {
	  Write-Host @'
cc - launch claude. -m adds on-demand MCP servers for this session only.

Usage:
  cc [-m name[,name...]] [claude args...]
  cc -h

  -m, -Mcp    MCP profiles to add (see: mcp -l).
  -h, -Help   Show this help (claude's own: claude --help).

Secrets come from ~/.config/aikit/secrets.env, loaded into claude's
environment only; profiles reference them as ${VAR}.

Examples:
  cc
  cc -m mssql,wireshark
  cc --continue -m chrome-devtools
'@
	  return
  }

  $mcpArgs = @()
  $names = @($Mcp | ForEach-Object { $_ -split ',' } | Where-Object { $_ })
  if ($names) {
	  $paths = & $script:AikitPython $script:AikitMcp resolve @names
	  if ($LASTEXITCODE) { return }
	  $mcpArgs = @($paths | ForEach-Object { "--mcp-config=$_" })
  }

  # Process-scoped env for claude only; restored afterwards so the shell stays clean.
  $added = @()
  foreach ($line in & $script:AikitPython $script:AikitMcp env) {
	  $key, $value = $line -split '=', 2
	  if (Test-Path "env:$key") { continue }
	  Set-Item "env:$key" $value
	  $added += $key
  }
  try     { claude @mcpArgs @Rest }
  finally { foreach ($key in $added) { Remove-Item "env:$key" -ErrorAction SilentlyContinue } }
}

#: Manage on-demand MCP profiles: bare = move servers out of ~/.claude.json; -l list; -Show/-Restore/-Remove <name>; -h help.
function mcp {
  param(
	  [Alias('l')][switch]$List,
	  [Alias('s')][string]$Show,
	  [Alias('r')][string]$Restore,
	  [string]$Remove,
	  [Alias('h')][switch]$Help
  )

  if ($Help) {
	  Write-Host @'
mcp - manage on-demand MCP server profiles (kept in git: aikit/mcp-profiles/).

Usage:
  mcp                  Move auto-starting servers out of ~/.claude.json into
                       profiles (usable with cc -m). Secrets go to secrets.env.
  mcp -l               Profiles usable here, and servers still auto-starting.
  mcp -Show <name>     Print a profile.
  mcp -Restore <name>  Make a profile auto-start again via ~/.claude.json.
  mcp -Remove <name>   Delete a profile (asks first).
  mcp -h               Show this help.

Profiles live in mcp-profiles/{common,linux,windows}/; this OS sees common + its own.
'@
	  return
  }

  $command = if ($List)    { 'list' }
			 elseif ($Show)    { 'show', $Show }
			 elseif ($Restore) { 'restore', $Restore }
			 elseif ($Remove)  { 'remove', $Remove }
			 else              { 'move' }
  & $script:AikitPython $script:AikitMcp @command
}

#: Update every installed Claude Code plugin now. -l lists them; -m limits to one marketplace; -h help.
function plugins {
  param(
	  [Alias('l')][switch]$List,
	  [Alias('m')][string]$Marketplace,
	  [Alias('h')][switch]$Help
  )

  if ($Help) {
	  Write-Host @'
plugins - refresh the marketplaces, then update every installed plugin.

Usage:
  plugins [-m <marketplace>]   Update everything (or one marketplace's plugins) now.
  plugins -l [-m <market>]     List installed plugins with their versions.
  plugins -h                   Show this help.

Auto-update also does this in the background; this is the 'now' button.
Restart Claude Code afterwards -- plugins are read at process start.
'@
	  return
  }

  $pluginsPy = Join-Path (Split-Path $PSScriptRoot) 'aikit_plugins.py'
  $command = if ($List) { 'list' } else { 'update' }
  $market = if ($Marketplace) { @('-m', $Marketplace) } else { @() }
  & $script:AikitPython $pluginsPy $command @market
}

Register-ArgumentCompleter -CommandName plugins -ParameterName Marketplace -ScriptBlock {
  param($commandName, $parameterName, $wordToComplete)
  & $script:AikitPython (Join-Path (Split-Path $PSScriptRoot) 'aikit_plugins.py') marketplaces 2>$null |
	  Where-Object { $_ -like "$wordToComplete*" }
}

Register-ArgumentCompleter -CommandName cc -ParameterName Mcp -ScriptBlock {
  param($commandName, $parameterName, $wordToComplete)
  Get-AikitMcpName | Where-Object { $_ -like "$wordToComplete*" }
}
foreach ($param in 'Show', 'Restore', 'Remove') {
  Register-ArgumentCompleter -CommandName mcp -ParameterName $param -ScriptBlock {
	  param($commandName, $parameterName, $wordToComplete)
	  Get-AikitMcpName | Where-Object { $_ -like "$wordToComplete*" }
  }
}
