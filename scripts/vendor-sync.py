#!/usr/bin/env python3
"""Track skills copied from other repos (see vendor.json).

    python3 scripts/vendor-sync.py fetch        refresh upstream clones (network)
    python3 scripts/vendor-sync.py              cached upstream status (no network)
    python3 scripts/vendor-sync.py status --json structured cached status for the workbench
    python3 scripts/vendor-sync.py diff <name>  their delta only, without our edits
    python3 scripts/vendor-sync.py merge <name> 3-way merge into our copy (adds new upstream files,
                                                removes unchanged deleted ones), then bump sha
                                                unless the skill lint reports our files
    python3 scripts/vendor-sync.py skip <name>  mark upstream as seen without taking it
    python3 scripts/vendor-sync.py ported <name> bump sha after porting upstream into our copy
    python3 scripts/vendor-sync.py add <name> <source> <from> <to> [merge|watch]
                                                record a skill you just copied, at upstream HEAD

`merge` mode = our copy is still close to upstream, so a 3-way merge is useful.
`watch` mode = heavily adapted; port the diff by hand (or /vendor's Port), then `ported`.
`merge` and `ported` also patch-bump the skill's plugin once against origin/main.
`files` (optional) maps upstream paths to ours when the layout differs, e.g. the
watch skill's scripts/ moved up to the plugin root.

Upstream clones are cached in .vendor-cache/ (gitignored). Stdlib only.
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "vendor.json"
CACHE = ROOT / ".vendor-cache"
UPSTREAM = "origin/HEAD"


def git(*args, cwd=None, check=True) -> subprocess.CompletedProcess:
	result = subprocess.run(["git", *args], cwd=cwd or ROOT, capture_output=True)
	if check and result.returncode != 0:
		sys.exit(f"git {' '.join(args)} failed:\n{result.stderr.decode(errors='replace')}")
	return result


def text(*args, cwd=None) -> str:
	return git(*args, cwd=cwd).stdout.decode("utf-8").strip()


def load() -> dict:
	return json.loads(MANIFEST.read_text(encoding="utf-8"))


def save(manifest: dict) -> None:
	MANIFEST.write_text(json.dumps(manifest, indent="\t") + "\n", encoding="utf-8", newline="\n")


def dirty(entry: dict) -> bool:
	return bool(text("status", "--porcelain", "--", *[ours for _, ours in mapping(entry)]))


def replace_once(path: Path, old: str, new: str, after: str = "") -> None:
	content = path.read_bytes().decode("utf-8")
	at = content.index(after)
	path.write_bytes((content[:at] + content[at:].replace(old, new, 1)).encode("utf-8"))


def bump_once(entry: dict) -> None:
	"""Patch-bump the skill's plugin unless its manifest already changed since origin/main."""
	parts = entry["to"].split("/")
	if parts[0] != "plugins":
		return
	manifest = ROOT / "plugins" / parts[1] / ".claude-plugin" / "plugin.json"
	if git("diff", "--quiet", "origin/main", "--", manifest.relative_to(ROOT).as_posix(), check=False).returncode != 0:
		return
	old = json.loads(manifest.read_text(encoding="utf-8"))["version"]
	major, minor, patch = old.split(".")
	new = f"{major}.{minor}.{int(patch) + 1}"
	replace_once(manifest, f'"version": "{old}"', f'"version": "{new}"')
	replace_once(ROOT / ".claude-plugin" / "marketplace.json", f'"version": "{old}"', f'"version": "{new}"', f'"source": "./plugins/{parts[1]}"')
	print(f"{parts[1]}: version {old} -> {new}")


def fetch(manifest: dict, only: set[str] | None = None) -> dict[str, Path]:
	"""Explicit network refresh; return {source: clone path}."""
	clones = {}
	for name, source in manifest["sources"].items():
		if only is not None and name not in only:
			continue
		clone = CACHE / name
		if clone.exists():
			git("fetch", "-q", "origin", cwd=clone)
			git("remote", "set-head", "origin", "--auto", cwd=clone, check=False)
		else:
			CACHE.mkdir(exist_ok=True)
			git("clone", "-q", "--filter=blob:none", "--no-checkout", source["repo"], str(clone))
		clones[name] = clone
	return clones


def cached(manifest: dict, only: set[str] | None = None) -> dict[str, Path]:
	clones = {}
	for name in manifest["sources"]:
		if only is not None and name not in only:
			continue
		clone = CACHE / name
		if not clone.is_dir() or git("rev-parse", "--verify", UPSTREAM, cwd=clone, check=False).returncode:
			sys.exit(f"{name}: no cached upstream; run `python3 scripts/vendor-sync.py fetch` first")
		clones[name] = clone
	return clones


def blob(clone: Path, ref: str, path: str) -> bytes | None:
	"""File content at ref, or None when the file does not exist there."""
	result = git("show", f"{ref}:{path}", cwd=clone, check=False)
	return result.stdout if result.returncode == 0 else None


def mapping(entry: dict) -> list[tuple[str, str]]:
	"""(upstream dir or file, local dir or file) pairs this entry tracks."""
	pairs = [(entry["from"], entry["to"])]
	pairs += list(entry.get("files", {}).items())
	return pairs


def local_path(entry: dict, upstream_file: str) -> str | None:
	"""Where an upstream file lives in our tree; longest mapped prefix wins."""
	best = None
	for theirs, ours in mapping(entry):
		theirs = theirs.rstrip("/")
		if upstream_file == theirs or upstream_file.startswith(theirs + "/"):
			if best is None or len(theirs) > len(best[0]):
				best = (theirs, ours.rstrip("/"))
	if best is None:
		return None
	return best[1] + upstream_file[len(best[0]):]


def upstream_paths(entry: dict) -> list[str]:
	return [theirs for theirs, _ in mapping(entry)]


def changed_upstream(clone: Path, entry: dict) -> list[str]:
	listing = text("diff", "--name-only", entry["sha"], UPSTREAM, "--", *upstream_paths(entry), cwd=clone)
	return sorted(listing.splitlines())


def status_rows(manifest: dict, clones: dict[str, Path]) -> list[dict]:
	rows = []
	for name, entry in manifest["skills"].items():
		clone = clones[entry["source"]]
		commits = int(text("rev-list", "--count", f"{entry['sha']}..{UPSTREAM}", "--", *upstream_paths(entry), cwd=clone))
		prefix = entry["from"].rstrip("/") + "/"
		files = [f.removeprefix(prefix) for f in changed_upstream(clone, entry)]
		rows.append({"name": name, "source": entry["source"], "mode": entry["mode"],
		             "paths": [ours for _, ours in mapping(entry)], "commits": commits, "files": files, "sha": entry["sha"],
		             "upstream_sha": text("rev-parse", UPSTREAM, cwd=clone)})
	return rows


def status(manifest: dict, clones: dict[str, Path], as_json: bool = False) -> None:
	rows = status_rows(manifest, clones)
	if as_json:
		print(json.dumps({"skills": rows}))
		return
	print(f"{'skill':20} {'mode':6} {'commits':>7}  files changed upstream")
	for row in rows:
		print(f"{row['name']:20} {row['mode']:6} {row['commits']:>7}  {', '.join(row['files']) or '-'}")


def diff(entry: dict, clone: Path) -> None:
	result = git("diff", entry["sha"], UPSTREAM, "--", *upstream_paths(entry), cwd=clone)
	sys.stdout.buffer.write(result.stdout)


def merge_file(path: Path, base: bytes, theirs: bytes) -> int:
	"""3-way merge upstream's change into our file in place; return the conflict count."""
	if b"\r\n" in path.read_bytes():
		base, theirs = (c.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n") for c in (base, theirs))
	with tempfile.TemporaryDirectory() as scratch:
		base_path, theirs_path = Path(scratch, "base"), Path(scratch, "theirs")
		base_path.write_bytes(base)
		theirs_path.write_bytes(theirs)
		result = git("merge-file", "-L", "ours", "-L", "base", "-L", "upstream",
					 str(path), str(base_path), str(theirs_path), check=False)
	if result.returncode < 0:
		sys.exit(f"git merge-file failed on {path}")
	return result.returncode


def safe_local(path: str) -> Path:
	candidate = (ROOT / path).resolve()
	if not candidate.is_relative_to(ROOT.resolve()):
		sys.exit(f"mapped path escapes repository: {path}")
	return candidate


def merge(entry: dict, clone: Path) -> bool:
	if entry["mode"] != "merge":
		sys.exit("watch-mode skill: read `diff`, port by hand, then `skip`")
	ours_roots = [ours for _, ours in mapping(entry)]
	if dirty(entry):
		sys.exit(f"{', '.join(ours_roots)} has uncommitted changes -- commit or stash first, so a merge can be undone")

	for root in ours_roots:
		safe_local(root)
	tracked = set(text("ls-files", "--", *ours_roots).splitlines())
	complete = True
	for upstream_file in changed_upstream(clone, entry):
		ours = local_path(entry, upstream_file)
		base = blob(clone, entry["sha"], upstream_file)
		theirs = blob(clone, UPSTREAM, upstream_file)
		label = upstream_file.removeprefix(entry["from"].rstrip("/") + "/")
		if ours is not None and ours not in tracked and theirs is not None and not safe_local(ours).exists():
			safe_local(ours).parent.mkdir(parents=True, exist_ok=True)
			safe_local(ours).write_bytes(theirs)
			print(f"  {'added':26} {label}")
			continue
		if ours is None or ours not in tracked:
			print(f"  {'new upstream, not copied' if theirs is not None else 'deleted upstream':26} {label}")
			complete = False
			continue
		if theirs is None and base is not None and text("hash-object", ours) == text("rev-parse", f"{entry['sha']}:{upstream_file}", cwd=clone):
			safe_local(ours).unlink()
			print(f"  {'removed':26} {label}")
			continue
		if theirs is None:
			print(f"  {'deleted upstream, kept':26} {label}")
			complete = False
			continue
		if base is None:
			print(f"  {'missing base blob':26} {label}")
			complete = False
			continue
		conflicts = merge_file(safe_local(ours), base, theirs)
		if conflicts:
			complete = False
		print(f"  {'CONFLICTS: ' + str(conflicts) if conflicts else 'merged':26} {label}")
	return complete and lint_clean(ours_roots)


def lint_clean(roots: list[str]) -> bool:
	"""A merge without conflicts can still break our copy, e.g. by removing a file
	upstream dropped that our own text still links to. The skill lint catches that."""
	script = ROOT / "scripts" / "lint-skills.py"
	if not script.exists():
		return True
	report = subprocess.run([sys.executable, str(script)], cwd=ROOT, capture_output=True, text=True).stdout
	prefixes = tuple(p for root in roots for p in (root.rstrip("/") + "/", root.rstrip("/") + ":"))
	found = [line.strip() for line in report.splitlines() if line.strip().startswith(prefixes)]
	for line in found:
		print(f"  {'lint':26} {line}")
	return not found


def add(manifest: dict, name: str, source: str, frm: str, to: str, mode: str = "merge") -> None:
	if name in manifest["skills"]:
		sys.exit(f"`{name}` is already tracked")
	if source not in manifest["sources"]:
		sys.exit(f"unknown source `{source}` -- add it under \"sources\" (repo + license) first")
	if mode not in ("merge", "watch"):
		sys.exit("mode is merge or watch")
	if not (ROOT / to).exists():
		sys.exit(f"{to} does not exist -- copy the skill first")
	clone = cached(manifest, {source})[source]
	if blob(clone, UPSTREAM, frm) is None and not text("ls-tree", UPSTREAM, "--", frm, cwd=clone):
		sys.exit(f"{frm} not found upstream")
	sha = text("rev-parse", UPSTREAM, cwd=clone)
	manifest["skills"][name] = {"source": source, "mode": mode, "from": frm, "to": to, "sha": sha}
	save(manifest)
	print(f"{name}: tracked at {sha[:12]} -- check the license in vendor.json's `{source}` entry")


def main() -> None:
	manifest = load()
	args = sys.argv[1:]
	if not args:
		return status(manifest, cached(manifest))
	command = args[0]
	if command == "fetch" and len(args) == 1:
		fetch(manifest)
		return status(manifest, cached(manifest))
	if command == "status" and args[1:] in ([], ["--json"]):
		return status(manifest, cached(manifest), as_json=args[1:] == ["--json"])
	if command == "add" and len(args) in (5, 6):
		return add(manifest, *args[1:])
	if command not in ("diff", "merge", "skip", "ported") or len(args) != 2 or args[1] not in manifest["skills"]:
		sys.exit(__doc__)

	name = args[1]
	entry = manifest["skills"][name]
	clone = cached(manifest, {entry["source"]})[entry["source"]]
	if command == "diff":
		return diff(entry, clone)
	if command == "skip" and dirty(entry):
		sys.exit("skill has uncommitted changes; review or commit them before skipping")
	if command == "merge" and not merge(entry, clone):
		sys.exit("merge incomplete: resolve conflicts, unhandled files or lint findings; vendor.json SHA was not advanced")
	entry["sha"] = text("rev-parse", UPSTREAM, cwd=clone)
	save(manifest)
	if command != "skip" and dirty(entry):
		bump_once(entry)
	print(f"{name}: sha -> {entry['sha'][:12]}  (review with `git diff`, undo with `git checkout -- vendor.json` + the skill)")


if __name__ == "__main__":
	main()
