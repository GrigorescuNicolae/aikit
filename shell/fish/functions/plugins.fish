function plugins --description 'Update every installed Claude Code plugin now; -l list; -m one marketplace'
    set -l script (path resolve (status current-filename) | path dirname | path dirname | path dirname)/aikit_plugins.py
    set -l command update
    set -l market

    while set -q argv[1]
        switch $argv[1]
            case -l --list
                set command list
            case -m --marketplace
                set market -m $argv[2]
                set -e argv[1]
            case -h --help
                echo "plugins - refresh the marketplaces, then update every installed plugin.

Usage:
  plugins [-m <marketplace>]   Update everything (or one marketplace's plugins) now.
  plugins -l [-m <market>]     List installed plugins with their versions.
  plugins -h                   Show this help.

Auto-update also does this in the background; this is the 'now' button.
Restart Claude Code afterwards -- plugins are read at process start."
                return
            case '*'
                echo "plugins: unknown option '$argv[1]' (see: plugins -h)" >&2
                return 1
        end
        set -e argv[1]
    end

    python3 $script $command $market
end
