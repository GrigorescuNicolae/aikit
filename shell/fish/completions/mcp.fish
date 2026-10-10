complete -c mcp -f
complete -c mcp -s l -l list -d 'List profiles and auto-starting servers'
complete -c mcp -s s -l show -x -a '(__aikit_mcp_names)' -d 'Print a profile'
complete -c mcp -s r -l restore -x -a '(__aikit_mcp_names)' -d 'Auto-start a profile again'
complete -c mcp -l remove -x -a '(__aikit_mcp_names)' -d 'Delete a profile'
complete -c mcp -s h -l help -d 'Show help'

# Shared with cc's completions; load them if cc hasn't been completed yet.
functions -q __aikit_mcp_names; or source (path dirname (status current-filename))/cc.fish
