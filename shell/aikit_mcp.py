#!/usr/bin/env python3
"""On-demand MCP profiles, shared by the fish and PowerShell wrappers (`cc`, `mcp`).

MCP servers bind at process start, so the launch flag is the only moment one can be
switched on. Profiles live in git under mcp-profiles/<os>/<name>.json, where <os> is
`common`, `linux` or `windows`; a machine sees `common` plus its own OS. Each file is
a plain `{"mcpServers": {...}}` block that `claude --mcp-config` reads as-is -- Claude
expands `${VAR}` / `${VAR:-default}` itself, so secrets stay in the environment.

    aikit_mcp.py resolve <name...>  profile paths for `cc -m` (warns on unset ${VAR})
    aikit_mcp.py names              profile names usable on this OS (for completion)
    aikit_mcp.py list               profiles here + servers still auto-starting
    aikit_mcp.py show <name>        print a profile
    aikit_mcp.py move               pick auto-starting servers, move them into git
    aikit_mcp.py restore <name>     make a profile auto-start again (~/.claude.json)
    aikit_mcp.py remove <name>      delete a profile (asks first)
    aikit_mcp.py env                secrets.env as KEY=VALUE lines (for the wrappers)

Stdlib only. Never deletes ~/.claude.json content without a .bak beside it.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROFILES = ROOT / "mcp-profiles"
OS_DIRS = ("common", "linux", "windows")
THIS_OS = "windows" if os.name == "nt" else "linux"
HOME_VAR = "USERPROFILE" if THIS_OS == "windows" else "HOME"

CLAUDE_JSON = Path.home() / ".claude.json"
SECRETS = Path.home() / ".config" / "aikit" / "secrets.env"
SECRETS_EXAMPLE = ROOT / "secrets.env.example"

SECRET_KEY = re.compile(
	r"pass(word)?|pwd|secret|token|api[_-]?key|apikey|auth|credential|"
	r"connection[_-]?string|conn[_-]?str|private[_-]?key",
	re.IGNORECASE,
)
VAR_REF = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)(:-[^}]*)?\}")
COLOR = sys.stdout.isatty() and not os.environ.get("NO_COLOR")


def paint(text: str, code: str) -> str:
	return f"\033[{code}m{text}\033[0m" if COLOR else text


def die(message: str) -> None:
	sys.exit(f"mcp: {message}")


# --- profiles in git -------------------------------------------------------

def profiles(os_dirs=("common", THIS_OS)) -> dict[str, Path]:
	found = {}
	for os_dir in os_dirs:
		for path in sorted((PROFILES / os_dir).glob("*.json")):
			found.setdefault(path.stem, path)
	return found


def profile(name: str) -> Path:
	found = profiles()
	if name in found:
		return found[name]
	elsewhere = profiles(OS_DIRS)
	if name in elsewhere:
		die(f"'{name}' is a {elsewhere[name].parent.name}-only profile, not usable on {THIS_OS}.")
	die(f"no MCP profile '{name}'. Available: {', '.join(found) or '(none)'}")


def read_json(path: Path) -> dict:
	return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data: dict) -> None:
	"""Atomic replace: Claude rewrites ~/.claude.json often, never leave it half-written."""
	path.parent.mkdir(parents=True, exist_ok=True)
	tmp = path.with_name(path.name + ".tmp")
	tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
	os.replace(tmp, path)


# --- secrets.env -----------------------------------------------------------

def parse_env(path: Path) -> dict[str, str]:
	"""KEY=VALUE per line; everything after the first `=` is the value, raw.

	Connection strings carry `;` and `=`, so no shell-style parsing; one pair of
	surrounding quotes is stripped if present."""
	values = {}
	if not path.exists():
		return values
	for line in path.read_text(encoding="utf-8").splitlines():
		match = re.match(r"\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=(.*)$", line)
		if not match or line.lstrip().startswith("#"):
			continue
		value = match.group(2).strip()
		if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
			value = value[1:-1]
		values[match.group(1)] = value
	return values


def append_env(path: Path, var: str, value: str, comment: str) -> None:
	path.parent.mkdir(parents=True, exist_ok=True)
	existing = path.read_text(encoding="utf-8") if path.exists() else ""
	if existing and not existing.endswith("\n"):
		existing += "\n"
	path.write_text(existing + f"\n# {comment}\n{var}={value}\n", encoding="utf-8")
	if path == SECRETS and os.name != "nt":
		path.chmod(0o600)


def expand(text: str, env: dict[str, str]) -> str:
	def sub(match):
		name, default = match.group(1), match.group(2)
		if name in env:
			return env[name]
		return default[2:] if default else match.group(0)
	return VAR_REF.sub(sub, text)


def walk_strings(value, fn):
	if isinstance(value, str):
		return fn(value)
	if isinstance(value, list):
		return [walk_strings(v, fn) for v in value]
	if isinstance(value, dict):
		return {k: walk_strings(v, fn) for k, v in value.items()}
	return value


# --- ~/.claude.json --------------------------------------------------------

def candidates(data: dict) -> list[dict]:
	"""Every server still auto-starting: the top-level block plus each project's."""
	found = []
	for name, config in (data.get("mcpServers") or {}).items():
		found.append({"name": name, "scope": "user", "container": data["mcpServers"], "config": config})
	for project, node in (data.get("projects") or {}).items():
		servers = node.get("mcpServers") if isinstance(node, dict) else None
		for name, config in (servers or {}).items():
			found.append({"name": name, "scope": f"project: {project}", "container": servers, "config": config})
	return found


def load_claude_json() -> dict:
	if not CLAUDE_JSON.exists():
		die(f"no {CLAUDE_JSON}")
	return read_json(CLAUDE_JSON)


def save_claude_json(data: dict) -> None:
	shutil.copy2(CLAUDE_JSON, CLAUDE_JSON.with_name(CLAUDE_JSON.name + ".bak"))
	write_json(CLAUDE_JSON, data)


# --- commands --------------------------------------------------------------

def filled(path: Path) -> dict[str, str]:
	"""secrets.env minus blank entries: a blank must not shadow a profile's ${VAR:-default}."""
	return {k: v for k, v in parse_env(path).items() if v}


def cmd_resolve(names: list[str]) -> None:
	env = {**filled(SECRETS), **os.environ}
	for name in names:
		path = profile(name)
		missing = {m.group(1) for m in VAR_REF.finditer(path.read_text(encoding="utf-8"))
				   if not m.group(2) and m.group(1) not in env}
		if missing:
			print(f"mcp: warning: '{name}' needs {', '.join(sorted(missing))} -- set in {SECRETS}",
				  file=sys.stderr)
		print(path)


def cmd_names() -> None:
	print("\n".join(profiles()))


def cmd_list() -> None:
	here = profiles()
	other = profiles(OS_DIRS).keys() - here.keys()
	print(paint(f"\nUsable with cc -m  ({PROFILES}, {THIS_OS}):", "36"))
	for name, path in here.items():
		print(f"  {name:<24} {paint(path.parent.name, '2')}")
	if not here:
		print(paint("  (none)", "2"))
	if other:
		print(paint(f"  other OS only: {', '.join(sorted(other))}", "2"))

	print(paint(f"\nStill auto-starting in {CLAUDE_JSON}  (run 'mcp' to move):", "36"))
	found = candidates(read_json(CLAUDE_JSON)) if CLAUDE_JSON.exists() else []
	for c in found:
		print(f"  {c['name']:<24} [{c['scope']}]")
	if not found:
		print(paint("  (none)", "2"))
	print()


def cmd_show(name: str) -> None:
	print(profile(name).read_text(encoding="utf-8"), end="")


def guess_os(config: dict) -> str:
	text = " ".join(walk_flat(config))
	if re.search(r"[A-Za-z]:\\|\.exe\b|\.ps1\b", text):
		return "windows"
	if re.search(r"(^|\s)/(home|usr|opt|mnt)/", text):
		return "linux"
	return "common"


def walk_flat(value):
	if isinstance(value, str):
		yield value
	elif isinstance(value, list):
		for v in value:
			yield from walk_flat(v)
	elif isinstance(value, dict):
		for v in value.values():
			yield from walk_flat(v)


def env_var_name(server: str, key: str) -> str:
	return re.sub(r"[^A-Za-z0-9]+", "_", f"{server}_{key}").strip("_").upper()


def scrub(name: str, config: dict) -> tuple[dict, dict[str, str]]:
	"""Swap secret-looking env/header values for ${VAR}, and the home dir for ${HOME}.

	Returns the git-safe config plus the {VAR: real value} pairs pulled out of it."""
	pulled = {}
	config = json.loads(json.dumps(config))
	for block in ("env", "headers"):
		for key, value in (config.get(block) or {}).items():
			if not isinstance(value, str) or not value or VAR_REF.fullmatch(value):
				continue
			if SECRET_KEY.search(key):
				var = env_var_name(name, key)
				pulled[var] = value
				config[block][key] = f"${{{var}}}"

	home = str(Path.home())
	config = walk_strings(config, lambda s: s.replace(home, f"${{{HOME_VAR}}}"))
	return config, pulled


def ask(prompt: str) -> str:
	try:
		return input(prompt).strip()
	except (EOFError, KeyboardInterrupt):
		print()
		return ""


def cmd_move() -> None:
	data = load_claude_json()
	found = candidates(data)
	if not found:
		print("No MCP servers auto-start from ~/.claude.json. Nothing to move.")
		return

	print("MCP servers auto-starting from ~/.claude.json:")
	for i, c in enumerate(found, 1):
		print(f"  {i}) {c['name']:<24} [{c['scope']}]")
	selection = ask("Move which? (e.g. 1,3 -- 'a' for all -- Enter to cancel) ")
	if not selection:
		print("Cancelled; nothing moved.")
		return
	if selection.lower() in ("a", "all"):
		picked = list(range(len(found)))
	else:
		picked = []
		for token in filter(None, re.split(r"[,\s]+", selection)):
			if token.isdigit() and 1 <= int(token) <= len(found):
				picked.append(int(token) - 1)
			else:
				print(f"Ignoring invalid selection '{token}'")
		picked = list(dict.fromkeys(picked))

	existing = profiles(OS_DIRS)
	secrets = parse_env(SECRETS)
	example = parse_env(SECRETS_EXAMPLE)
	moved = []
	for idx in picked:
		c = found[idx]
		name = c["name"]
		if name in existing:
			print(f"Profile '{name}' already exists ({existing[name]}); skipping. Remove it first.")
			continue

		guess = guess_os(c["config"])
		answer = ask(f"'{name}' runs on [c]ommon / [l]inux / [w]indows? (Enter = {guess}) ").lower()
		os_dir = {"c": "common", "l": "linux", "w": "windows"}.get(answer[:1], guess)

		config, pulled = scrub(name, c["config"])
		for var, value in pulled.items():
			if var not in secrets:
				append_env(SECRETS, var, value, f"mcp profile '{name}'")
				secrets[var] = value
			elif secrets[var] != value:
				print(f"  {var} already in {SECRETS} with a different value; left as is.")
			if var not in example:
				append_env(SECRETS_EXAMPLE, var, "", f"mcp profile '{name}'")
				example[var] = ""
			print(f"  secret {var} -> {SECRETS} (git holds only ${{{var}}})")

		dest = PROFILES / os_dir / f"{name}.json"
		write_json(dest, {"mcpServers": {name: config}})
		del c["container"][name]
		moved.append(name)
		print(f"Moved '{name}' [{c['scope']}] -> {dest.relative_to(ROOT)}")

	if not moved:
		print("Nothing moved; ~/.claude.json left unchanged.")
		return
	save_claude_json(data)
	print(f"Cleared {', '.join(moved)} from ~/.claude.json (backup: ~/.claude.json.bak).")
	print(f"Launch on demand with: cc -m {','.join(moved)}   -- commit mcp-profiles/ to keep them.")


def cmd_restore(name: str) -> None:
	"""Back into ~/.claude.json, expanded: outside `cc` nothing loads secrets.env."""
	path = profile(name)
	config = read_json(path)["mcpServers"].get(name)
	if config is None:
		die(f"{path} has no mcpServers entry named '{name}'.")
	data = load_claude_json()
	servers = data.setdefault("mcpServers", {})
	if name in servers:
		die(f"'{name}' already auto-starts in ~/.claude.json.")
	env = {**filled(SECRETS), **os.environ}
	servers[name] = walk_strings(config, lambda s: expand(s, env))
	save_claude_json(data)
	print(f"'{name}' auto-starts again (backup: ~/.claude.json.bak). "
		  f"The profile stays in git; 'mcp --remove {name}' to drop it.")


def cmd_remove(name: str) -> None:
	path = profile(name)
	if ask(f"Delete profile '{name}' ({path.relative_to(ROOT)})? (y/N) ").lower() not in ("y", "yes"):
		print("Cancelled; nothing deleted.")
		return
	path.unlink()
	print(f"Deleted '{name}'. Its secrets, if any, stay in {SECRETS}.")


def cmd_env() -> None:
	for key, value in filled(SECRETS).items():
		print(f"{key}={value}")


def main(argv: list[str]) -> None:
	commands = {
		"resolve": (cmd_resolve, "+"), "names": (cmd_names, 0), "list": (cmd_list, 0),
		"show": (cmd_show, 1), "move": (cmd_move, 0), "restore": (cmd_restore, 1),
		"remove": (cmd_remove, 1), "env": (cmd_env, 0),
	}
	if not argv or argv[0] not in commands:
		sys.exit(__doc__)
	fn, arity = commands[argv[0]]
	args = argv[1:]
	if arity == "+":
		if not args:
			die(f"{argv[0]} needs at least one name")
		fn(args)
	elif len(args) != arity:
		die(f"{argv[0]} takes {arity} argument(s)")
	else:
		fn(*args)


if __name__ == "__main__":
	main(sys.argv[1:])
