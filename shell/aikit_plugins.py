#!/usr/bin/env python3
"""Update every installed Claude Code plugin now, shared by the fish and PowerShell `plugins`.

Auto-update already does this in the background (some minutes into a session, for
marketplaces with auto-update on). This is the "now, all of them" button: refresh the
marketplaces, then `claude plugin update` each installed plugin and report what moved.
`claude plugin marketplace update` alone refreshes catalogs, not installed plugins.

    aikit_plugins.py update [-m <marketplace>]   refresh, then update every plugin
    aikit_plugins.py list [-m <marketplace>]     installed plugins and versions
    aikit_plugins.py marketplaces                marketplace names (for completion)

Updates apply on the next start of Claude Code. Stdlib only.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys

COLOR = sys.stdout.isatty() and not os.environ.get("NO_COLOR")


def paint(text: str, code: str) -> str:
	return f"\033[{code}m{text}\033[0m" if COLOR else text


def claude(*args: str) -> subprocess.CompletedProcess:
	if not shutil.which("claude"):
		sys.exit("plugins: claude is not on PATH")
	# stdin closed: an update that needs a confirmation fails instead of hanging.
	return subprocess.run(["claude", *args], capture_output=True, text=True, stdin=subprocess.DEVNULL)


def installed(marketplace: str | None) -> list[dict]:
	result = claude("plugin", "list", "--json")
	if result.returncode != 0:
		sys.exit(f"plugins: claude plugin list failed\n{result.stderr.strip()}")
	plugins = json.loads(result.stdout or "[]")
	if marketplace:
		plugins = [p for p in plugins if p["id"].endswith(f"@{marketplace}")]
	return sorted(plugins, key=lambda p: p["id"])


def last_json(text: str) -> dict:
	for line in reversed(text.strip().splitlines()):
		try:
			return json.loads(line)
		except ValueError:
			continue
	return {}


def cmd_list(marketplace: str | None) -> None:
	plugins = installed(marketplace)
	if not plugins:
		print("No plugins installed" + (f" from '{marketplace}'." if marketplace else "."))
		return
	width = max(len(p["id"]) for p in plugins)
	for p in plugins:
		state = "" if p.get("enabled", True) else paint("  disabled", "2")
		print(f"  {p['id']:<{width}}  {p['version']}{state}")


def cmd_update(marketplace: str | None) -> None:
	plugins = installed(marketplace)
	if not plugins:
		print("No plugins installed" + (f" from '{marketplace}'." if marketplace else "."))
		return

	print(paint("Refreshing marketplaces...", "2"))
	refresh = claude("plugin", "marketplace", "update", *([marketplace] if marketplace else []))
	if refresh.returncode != 0:
		print(paint(f"  marketplace refresh failed: {refresh.stderr.strip() or refresh.stdout.strip()}", "31"))

	width = max(len(p["id"]) for p in plugins)
	updated = failed = 0
	for p in plugins:
		result = claude("plugin", "update", "--json", p["id"], "--scope", p.get("scope", "user"))
		outcome = last_json(result.stdout)
		if outcome.get("updateOutcome") == "updated":
			updated += 1
			print(paint(f"  {p['id']:<{width}}  {outcome.get('oldVersion')} -> {outcome.get('newVersion')}", "32"))
		elif result.returncode != 0 or outcome.get("outcome") not in (None, "ok"):
			failed += 1
			reason = outcome.get("message") or result.stderr.strip() or result.stdout.strip()
			print(paint(f"  {p['id']:<{width}}  {reason}", "31"))

	print()
	if updated:
		print(paint(f"{updated} plugin(s) updated. ", "32") + paint("Restart Claude Code to load them.", "33"))
	elif not failed:
		print(f"All {len(plugins)} plugin(s) already up to date.")
	if failed:
		print(paint(f"{failed} failed. A plugin whose install command changed needs "
					"`claude plugin update <id>` by hand, to confirm it.", "31"))
		sys.exit(1)


def cmd_marketplaces() -> None:
	result = claude("plugin", "marketplace", "list", "--json")
	for entry in json.loads(result.stdout or "[]"):
		print(entry["name"])


def main(argv: list[str]) -> None:
	if not argv or argv[0] not in ("update", "list", "marketplaces"):
		sys.exit(__doc__)
	marketplace = None
	rest = argv[1:]
	if rest[:1] in (["-m"], ["--marketplace"]) and len(rest) == 2:
		marketplace = rest[1]
	elif rest:
		sys.exit(__doc__)
	{"update": lambda: cmd_update(marketplace), "list": lambda: cmd_list(marketplace),
	 "marketplaces": cmd_marketplaces}[argv[0]]()


if __name__ == "__main__":
	main(sys.argv[1:])
