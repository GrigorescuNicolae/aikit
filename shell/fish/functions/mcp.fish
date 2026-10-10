function mcp --description 'Manage on-demand MCP profiles: bare = move servers out of ~/.claude.json; -l list'
    set -l script (path resolve (status current-filename) | path dirname | path dirname | path dirname)/aikit_mcp.py

    switch "$argv[1]"
        case ''
            python3 $script move
        case -l --list
            python3 $script list
        case -s --show
            python3 $script show $argv[2]
        case -r --restore
            python3 $script restore $argv[2]
        case --remove
            python3 $script remove $argv[2]
        case -h --help
            echo "mcp - manage on-demand MCP server profiles (kept in git: aikit/mcp-profiles/).

Usage:
  mcp                     Move auto-starting servers out of ~/.claude.json into
                          profiles (usable with cc -m). Secrets go to secrets.env.
  mcp -l, --list          Profiles usable here, and servers still auto-starting.
  mcp -s, --show <name>   Print a profile.
  mcp -r, --restore <n>   Make a profile auto-start again via ~/.claude.json.
  mcp --remove <name>     Delete a profile (asks first).
  mcp -h, --help          Show this help.

Profiles live in mcp-profiles/{common,linux,windows}/; this OS sees common + its own."
        case '*'
            echo "mcp: unknown option '$argv[1]' (see: mcp -h)" >&2
            return 1
    end
end
