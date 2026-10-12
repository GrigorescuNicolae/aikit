"""gh and config plumbing shared by the factory bin/ commands. Stdlib only.

A required read that fails is an error, never "nothing found": every caller exits
non-zero instead of carrying on with an empty list.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

EXIT_USAGE, EXIT_CONFIG, EXIT_GH = 64, 66, 69


def die(message: str, code: int) -> None:
	print(f"factory: {message}", file=sys.stderr)
	sys.exit(code)


def run(args: list[str], stdin: str | None = None) -> str:
	r = subprocess.run(args, input=stdin, capture_output=True, text=True)
	if r.returncode != 0:
		die(f"{' '.join(args[:3])} failed: {(r.stderr or r.stdout).strip()[:400]}", EXIT_GH)
	return r.stdout


def gh_json(*args: str):
	return json.loads(run(["gh", *args]) or "null")


def graphql(query: str, **variables):
	"""One GraphQL call. Errors in the payload are failures too."""
	out = json.loads(run(["gh", "api", "graphql", "--input", "-"],
	                     stdin=json.dumps({"query": query, "variables": variables})))
	if out.get("errors"):
		die(f"GraphQL errors: {json.dumps(out['errors'])[:400]}", EXIT_GH)
	return out["data"]


def repo_root() -> Path:
	"""The main checkout, also from inside a linked worktree."""
	common = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
	                        capture_output=True, text=True).stdout.strip()
	return Path(common).parent if common else Path.cwd()


def config_path(arg: str | None) -> Path:
	return Path(arg) if arg else repo_root() / ".claude" / "factory" / "config.json"


def load_config(arg: str | None) -> dict:
	path = config_path(arg)
	if not path.is_file():
		die(f"no config at {path}; run /factory onboard first", EXIT_CONFIG)
	return json.loads(path.read_text(encoding="utf-8"))


def repo_slug(cfg: dict) -> str:
	remote = (cfg.get("repo") or {}).get("remote") or run(["git", "remote", "get-url", "origin"]).strip()
	return re.sub(r"\.git$", "", re.sub(r"^(https?://github\.com/|git@github\.com:)", "", remote))


def cache_file(cfg: dict) -> Path:
	p = cfg["project"]
	d = repo_root() / ".claude" / "factory" / "cache"
	d.mkdir(parents=True, exist_ok=True)
	return d / f"board-{p['owner']}-{p['number']}.json"


def env_flag(name: str) -> bool:
	return os.environ.get(name, "") not in ("", "0")
