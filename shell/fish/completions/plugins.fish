function __aikit_marketplaces
    set -l script (path resolve (functions --details plugins) | path dirname | path dirname | path dirname)/aikit_plugins.py
    python3 $script marketplaces 2>/dev/null
end

complete -c plugins -f
complete -c plugins -s l -l list -d 'List installed plugins'
complete -c plugins -s m -l marketplace -x -a '(__aikit_marketplaces)' -d 'Only this marketplace'
complete -c plugins -s h -l help -d 'Show help'
