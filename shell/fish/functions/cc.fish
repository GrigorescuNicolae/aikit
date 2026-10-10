function cc --description 'Launch claude; -m adds on-demand MCP profiles for this session'
    # Resolved through the install symlink, so the repo can live anywhere.
    set -l shell_dir (path resolve (status current-filename) | path dirname | path dirname | path dirname)
    set -l profiles
    set -l rest
    set -l i 1

    if contains -- "$argv[1]" -h --help
        echo "cc - launch claude. -m adds on-demand MCP servers for this session only.

Usage:
  cc [-m name[,name...]] [claude args...]
  cc -h

  -m, --mcp   MCP profiles to add (see: mcp -l). Repeatable or comma-separated.
  -h, --help  Show this help (claude's own: claude --help).

Secrets come from ~/.config/aikit/secrets.env, loaded into claude's
environment only; profiles reference them as \${VAR}.

Examples:
  cc
  cc -m comfy-mcp
  cc --continue -m chrome-devtools,drawio"
        return
    end

    # Pull out -m/--mcp anywhere before `--`; everything else goes to claude untouched.
    while test $i -le (count $argv)
        set -l arg $argv[$i]
        switch $arg
            case --
                set -a rest $argv[$i..-1]
                break
            case -m --mcp
                set i (math $i + 1)
                set -a profiles (string split , -- $argv[$i])
            case '--mcp=*'
                set -a profiles (string split , -- (string replace -- --mcp= '' $arg))
            case '*'
                set -a rest $arg
        end
        set i (math $i + 1)
    end

    set -l mcp_args
    set -l profiles (string match -v '' -- $profiles)
    if test (count $profiles) -gt 0
        set -l paths (python3 $shell_dir/aikit_mcp.py resolve $profiles); or return 1
        for p in $paths
            set -a mcp_args --mcp-config=$p
        end
    end

    # Function-scoped exports: visible to claude, gone when it exits.
    for line in (python3 $shell_dir/aikit_mcp.py env)
        set -l kv (string split -m 1 = -- $line)
        set -q $kv[1]; or set -fx $kv[1] $kv[2]
    end

    command claude $mcp_args $rest
end
