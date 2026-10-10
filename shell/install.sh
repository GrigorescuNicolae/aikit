#!/usr/bin/env sh
# Link the aikit fish commands into ~/.config/fish and scaffold secrets.env.
# Checks fish first (>= 3.5, for `path` and `set -f`): offers to install it and to
# make it the login shell. Symlinks, so `git pull` in the repo is the whole update.
# Safe to rerun.  -y answers yes to every question (for scripted setups).
set -eu

here=$(cd "$(dirname "$0")" && pwd)
fish_dir=${XDG_CONFIG_HOME:-$HOME/.config}/fish
secrets=${XDG_CONFIG_HOME:-$HOME/.config}/aikit/secrets.env
yes=no
[ "${1:-}" = "-y" ] && yes=yes

ask() {
	[ "$yes" = yes ] && return 0
	[ -t 0 ] || return 1
	printf '%s [Y/n] ' "$1"
	read -r answer
	case $answer in [nN]*) return 1 ;; *) return 0 ;; esac
}

fish_ok() {
	command -v fish >/dev/null 2>&1 || return 1
	version=$(fish --version | sed 's/[^0-9.]*//')
	major=${version%%.*}
	minor=${version#*.}; minor=${minor%%.*}
	[ "$major" -gt 3 ] || { [ "$major" -eq 3 ] && [ "$minor" -ge 5 ]; }
}

install_fish() {
	if   command -v apt-get >/dev/null 2>&1; then sudo apt-get update && sudo apt-get install -y fish
	elif command -v pacman  >/dev/null 2>&1; then sudo pacman -S --needed --noconfirm fish
	elif command -v dnf     >/dev/null 2>&1; then sudo dnf install -y fish
	elif command -v zypper  >/dev/null 2>&1; then sudo zypper install -y fish
	else echo "no known package manager; install fish >= 3.5 by hand: https://fishshell.com"; return 1
	fi
}

# --- fish ------------------------------------------------------------------
if ! fish_ok; then
	if command -v fish >/dev/null 2>&1; then
		echo "fish $(fish --version | sed 's/[^0-9.]*//') is too old; aikit needs >= 3.5."
	else
		echo "fish is not installed; aikit's cc/mcp commands are fish functions."
	fi
	if ask "Install fish now (uses sudo)?"; then
		install_fish
	fi
	if ! fish_ok; then
		echo "Still no fish >= 3.5. On Ubuntu 22.04 / Mint 21 the distro package is 3.3; use the PPA:"
		echo "  sudo add-apt-repository ppa:fish-shell/release-4 && sudo apt-get install fish"
		exit 1
	fi
fi
echo "fish $(fish --version | sed 's/[^0-9.]*//') ok"

fish_path=$(command -v fish)
login_shell=$(getent passwd "$(id -un)" 2>/dev/null | cut -d: -f7)
case $login_shell in
	*/fish) ;;
	*)
		if ask "Make fish your default shell (now: ${login_shell:-unknown})?"; then
			grep -qx "$fish_path" /etc/shells || echo "$fish_path" | sudo tee -a /etc/shells >/dev/null
			chsh -s "$fish_path"
			echo "default shell is now fish -- takes effect at next login"
		else
			echo "keeping ${login_shell:-your shell}; run 'fish' to use cc/mcp"
		fi
		;;
esac

# --- links -----------------------------------------------------------------
for kind in functions completions; do
	mkdir -p "$fish_dir/$kind"
	for src in "$here/fish/$kind"/*.fish; do
		dest="$fish_dir/$kind/$(basename "$src")"
		if [ -e "$dest" ] && [ ! -L "$dest" ]; then
			echo "skip $dest: a real file is there (move it away to link aikit's)"
			continue
		fi
		ln -sfn "$src" "$dest"
		echo "linked $dest"
	done
done

# --- secrets ---------------------------------------------------------------
if [ ! -e "$secrets" ]; then
	mkdir -p "$(dirname "$secrets")"
	cp "$here/../secrets.env.example" "$secrets"
	chmod 600 "$secrets"
	echo "created $secrets from secrets.env.example -- fill in the values"
fi

command -v python3 >/dev/null 2>&1 || echo "warning: python3 not found; cc/mcp need it"
command -v claude  >/dev/null 2>&1 || echo "warning: claude not found on PATH"
