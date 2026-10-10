function __aikit_mcp_names
    set -l script (path resolve (functions --details cc) | path dirname | path dirname | path dirname)/aikit_mcp.py
    python3 $script names 2>/dev/null
end

complete -c cc -s m -l mcp -x -a '(__aikit_mcp_names)' -d 'MCP profile'
complete -c cc -s h -l help -d 'Show cc help'
