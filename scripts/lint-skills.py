#!/usr/bin/env python3
"""Consistency check for the aikit marketplace.

`claude plugin validate` checks one plugin's manifest shape. This checks what goes
wrong *across* files: a renamed skill still referenced somewhere, a plugin edited
without a version bump, a version that differs between plugin.json and
marketplace.json, a secret pasted into an MCP profile.

    python3 scripts/lint-skills.py

Exit 0 = clean, 1 = findings. Stdlib only. LINT_BASE_REF (default origin/main)
is the ref the version-bump check compares against.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLUGINS = ROOT / "plugins"

# Skills deliberately left model-invocable (no `disable-model-invocation: true`).
# Adding a name here is a decision: the model may fire it without the user typing.
MODEL_INVOCABLE = {
	"grilling", "diagnosing-bugs", "prototype",
	"tdd", "code-review", "codebase-design", "ponytail", "ponytail-review",
	"verification-before-completion",
	"factory-build", "factory-qa", "factory-review",
}

# Optional router skill that hardcodes the catalogue; checked only once it exists.
ROUTER = "ask"

# Referenced by skills but provided by the harness, not this marketplace.
EXTERNAL_SKILLS = {
	"compact", "clear", "help", "plugin", "plugins", "config", "tasks", "loop", "model",
	"reload-plugins", "resume", "init", "review", "memory", "mcp", "agents", "hooks",
}

# Romanian function words with no English homograph: frontmatter is English (it is
# what the model routes on), only skill *output* may be Romanian. Diacritics can't be
# used for this, Romanian is often typed without them.
ROMANIAN_MARKERS = {
	"pentru", "care", "dupa", "fara", "inainte", "este", "sunt", "toate", "fiecare",
	"niciun", "sterge", "afiseaza", "foloseste", "ruleaza", "sau", "din", "doar", "trebuie",
}

# Same notion of "secret" as shell/aikit_mcp.py, which scrubs these on `mcp` moves.
SECRET_KEY = re.compile(
	r"pass(word)?|pwd|secret|token|api[_-]?key|apikey|auth|credential|"
	r"connection[_-]?string|conn[_-]?str|private[_-]?key",
	re.IGNORECASE,
)
VAR_REF = re.compile(r"\$\{[A-Za-z_][A-Za-z0-9_]*(:-[^}]*)?\}")

problems: list[str] = []


def fail(where, message: str) -> None:
	problems.append(f"{where}: {message}")


def rel(path: Path) -> str:
	return path.relative_to(ROOT).as_posix()


def read_json(path: Path):
	try:
		return json.loads(path.read_text(encoding="utf-8"))
	except (OSError, ValueError) as error:
		fail(rel(path), f"unreadable JSON ({error})")
		return None


def parse_frontmatter(text: str, where: str) -> dict[str, str] | None:
	"""Top-level frontmatter keys as raw strings; nested/continuation lines skipped."""
	if not text.startswith("---"):
		fail(where, "no YAML frontmatter")
		return None
	end = text.find("\n---", 3)
	if end == -1:
		fail(where, "frontmatter never closes")
		return None
	fields = {}
	for line in text[3:end].splitlines():
		if not line.strip() or line.startswith((" ", "\t", "#")):
			continue
		key, sep, value = line.partition(":")
		if sep:
			fields[key.strip()] = value.strip()
	return fields


# --- skills ----------------------------------------------------------------

def check_skills(skill_files: list[Path]) -> dict[str, str]:
	names = {}
	for path in skill_files:
		where = rel(path)
		fields = parse_frontmatter(path.read_text(encoding="utf-8"), where)
		if fields is None:
			continue

		dir_name = path.parent.name
		name = fields.get("name")
		if not name:
			fail(where, "frontmatter has no `name`")
		elif name != dir_name:
			fail(where, f"name `{name}` != directory `{dir_name}`")
		elif name in names:
			fail(where, f"skill `{name}` also defined in {names[name]}")
		else:
			names[name] = where

		description = fields.get("description", "")
		if not description:
			fail(where, "frontmatter has no `description` -- it is all the model routes on")

		blob = f" {name or ''} {description} "
		hits = sorted(w for w in ROMANIAN_MARKERS if re.search(rf"\b{w}\b", blob, re.I))
		if hits:
			fail(where, f"name/description looks Romanian ({', '.join(hits)}) -- "
						"frontmatter is English; only skill output may be Romanian")

		# `[` opens a YAML flow sequence: the frontmatter can load with empty metadata.
		hint = fields.get("argument-hint", "")
		if hint.startswith("["):
			fail(where, "argument-hint starts with `[` unquoted -- YAML reads a list; "
						"wrap it in double quotes")

		invocable = fields.get("disable-model-invocation", "").lower() != "true"
		if invocable and dir_name not in MODEL_INVOCABLE:
			fail(where, "model-invocable but not in MODEL_INVOCABLE -- add "
						"`disable-model-invocation: true`, or allowlist it in this script")
		if not invocable and dir_name in MODEL_INVOCABLE:
			fail(where, "in MODEL_INVOCABLE but has `disable-model-invocation: true`")
	return names


def mod_commands() -> set[str]:
	"""Slash commands mods register at run time with $.command.register({ name })."""
	register = re.compile(r"command\.register\(\s*\{\s*name:\s*['\"]([\w:-]+)['\"]")
	found = set()
	for path in PLUGINS.glob("*/hooks/**/*"):
		if path.suffix in (".ts", ".tsx", ".js", ".mjs") and path.is_file():
			found.update(register.findall(path.read_text(encoding="utf-8")))
	return found


def check_references(skill_files: list[Path], names: dict[str, str]) -> None:
	plugin_names = {p.name for p in PLUGINS.iterdir() if p.is_dir()}
	known = names.keys() | EXTERNAL_SKILLS | mod_commands()
	docs = skill_files + [ROOT / "README.md"] + sorted(PLUGINS.glob("*/README.md"))

	# Every `/skill` or `/plugin:skill` written in backticks must resolve.
	slash = re.compile(r"`/(?:([a-z0-9-]+):)?([a-z][a-z0-9-]+)")
	for path in docs:
		for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
			for plugin, skill in slash.findall(line):
				if plugin and plugin not in plugin_names:
					fail(f"{rel(path)}:{line_no}", f"references `/{plugin}:{skill}` -- no plugin `{plugin}`")
				elif skill not in known:
					fail(f"{rel(path)}:{line_no}", f"references `/{skill}` -- no such skill")

	# Bundled resources are referenced by path; a split or rename silently breaks them.
	plugin_ref = re.compile(r"\$\{CLAUDE_PLUGIN_ROOT\}/([\w./-]*[\w/])")
	md_link = re.compile(r"\]\((?!https?:|#)([\w./-]+\.md)\)")
	for path in skill_files:
		plugin_root = path.parents[2]
		for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
			for target in plugin_ref.findall(line):
				if not (plugin_root / target).exists():
					fail(f"{rel(path)}:{line_no}", f"${{CLAUDE_PLUGIN_ROOT}}/{target} -- not on disk")
			for target in md_link.findall(line):
				if not (path.parent / target).exists():
					fail(f"{rel(path)}:{line_no}", f"links to {target} -- not beside the skill")


def check_router(names: dict[str, str]) -> None:
	if ROUTER not in names:
		return
	where = names[ROUTER]
	text = (ROOT / where).read_text(encoding="utf-8")
	for name in sorted(names.keys() - {ROUTER}):
		if not any(form in text for form in (f"/{name}`", f":{name}`", f"`{name}`")):
			fail(where, f"`{name}` is missing from the router catalogue")


# --- plugins & marketplace -------------------------------------------------

def check_marketplace() -> list[str]:
	marketplace = read_json(ROOT / ".claude-plugin/marketplace.json") or {"plugins": []}
	listed = {p.get("name"): p for p in marketplace["plugins"]}
	on_disk = {p.parents[1].name: p for p in PLUGINS.glob("*/.claude-plugin/plugin.json")}

	for missing in sorted(on_disk.keys() - listed.keys()):
		fail(".claude-plugin/marketplace.json", f"plugin `{missing}` exists but is not listed")
	for ghost in sorted(listed.keys() - on_disk.keys()):
		fail(".claude-plugin/marketplace.json", f"lists `{ghost}`, which is not in plugins/")

	readme = (ROOT / "README.md").read_text(encoding="utf-8")
	for name in sorted(on_disk.keys() & listed.keys()):
		manifest = read_json(on_disk[name]) or {}
		entry = listed[name]
		if manifest.get("name") != name:
			fail(rel(on_disk[name]), f"name `{manifest.get('name')}` != directory `{name}`")
		if entry.get("source") != f"./plugins/{name}":
			fail(".claude-plugin/marketplace.json", f"`{name}` source is `{entry.get('source')}`")
		# The version lives in two places; a bump in only one is a silent no-op.
		if entry.get("version") != manifest.get("version"):
			fail(".claude-plugin/marketplace.json",
				 f"`{name}` version {entry.get('version')} != plugin.json {manifest.get('version')}")
		if f"plugins/{name}" not in readme:
			fail("README.md", f"plugin `{name}` is missing from the plugins table")
	return sorted(on_disk)


def check_version_bumps(plugins: list[str]) -> None:
	"""The marketplace compares versions, not content: no bump, no update for anyone."""
	base = os.environ.get("LINT_BASE_REF", "origin/main")
	try:
		changed = subprocess.run(
			["git", "diff", "--name-only", base, "--"], cwd=ROOT,
			capture_output=True, text=True, timeout=15, check=True,
		).stdout.split()
		changed += subprocess.run(
			["git", "ls-files", "--others", "--exclude-standard", "plugins"], cwd=ROOT,
			capture_output=True, text=True, timeout=15, check=True,
		).stdout.split()
	except (subprocess.SubprocessError, OSError):
		return  # not a checkout, or no such ref
	for plugin in plugins:
		manifest = f"plugins/{plugin}/.claude-plugin/plugin.json"
		# A README changes nothing an installed copy does; everything else counts.
		touched = [f for f in changed if f.startswith(f"plugins/{plugin}/") and not f.endswith("README.md")]
		if touched and manifest not in changed:
			fail(manifest, f"`{plugin}` changed against {base} but its version was not bumped")


# --- vendor.json -----------------------------------------------------------

def check_vendor() -> None:
	path = ROOT / "vendor.json"
	if not path.exists():
		return
	vendor = read_json(path) or {}
	sources = vendor.get("sources", {})
	for name, source in sources.items():
		if not source.get("license"):
			fail("vendor.json", f"source `{name}` has no license recorded")
	for name, entry in vendor.get("skills", {}).items():
		if entry.get("source") not in sources:
			fail("vendor.json", f"`{name}` names unknown source `{entry.get('source')}`")
		if entry.get("mode") not in ("merge", "watch"):
			fail("vendor.json", f"`{name}` mode must be merge or watch")
		if not re.fullmatch(r"[0-9a-f]{40}", entry.get("sha", "")):
			fail("vendor.json", f"`{name}` sha must be a full 40-char commit")
		if not (ROOT / entry.get("to", "")).exists():
			fail("vendor.json", f"`{name}` -> {entry.get('to')} is not on disk")


# --- mcp-profiles ----------------------------------------------------------

def check_mcp_profiles() -> None:
	profiles = ROOT / "mcp-profiles"
	if not profiles.exists():
		return
	for path in sorted(profiles.rglob("*.json")):
		where = rel(path)
		os_dir = path.parent.name
		if path.parent.parent != profiles or os_dir not in ("common", "linux", "windows"):
			fail(where, "profiles go in mcp-profiles/{common,linux,windows}/")
		data = read_json(path)
		servers = (data or {}).get("mcpServers")
		if not isinstance(servers, dict) or list(servers) != [path.stem]:
			fail(where, f"must hold exactly one server, named `{path.stem}` like the file")
			continue

		config = servers[path.stem]
		for block in ("env", "headers"):
			for key, value in (config.get(block) or {}).items():
				if isinstance(value, str) and value and SECRET_KEY.search(key) and not VAR_REF.fullmatch(value):
					fail(where, f"{block}.{key} holds a literal value -- use ${{VAR}} + secrets.env")

		flat = json.dumps(config)
		if re.search(r"/home/[^/$]+|[A-Za-z]:\\\\\\\\Users\\\\\\\\", flat):
			fail(where, "hardcoded home directory -- use ${HOME} / ${USERPROFILE}")
		if os_dir != "windows" and re.search(r"[A-Za-z]:\\\\|\.exe\b", flat):
			fail(where, f"Windows path in {os_dir}/ -- move it to windows/")


def main() -> int:
	skill_files = sorted(PLUGINS.glob("*/skills/*/SKILL.md"))
	names = check_skills(skill_files)
	check_references(skill_files, names)
	check_router(names)
	plugins = check_marketplace()
	check_version_bumps(plugins)
	check_vendor()
	check_mcp_profiles()

	if problems:
		print(f"{len(problems)} problem(s):\n")
		for problem in problems:
			print(f"  {problem}")
		return 1
	print(f"clean -- {len(names)} skills across {len(plugins)} plugins")
	return 0


if __name__ == "__main__":
	sys.exit(main())
