"""Pure logic for the factory bin/ commands: no network, no subprocess.

Everything that decides something (which card runs next, what a `## Blocked by`
section means, whether a card is a duplicate) lives here so it can be tested
offline. The bin/ scripts only fetch from gh and print what these return.

Ported from EricTechPro/super-board (MIT): super-board-deps.sh (parser),
super-board-wave-plan.sh (planner), super-board-preflight.sh (pre-flight),
super-board-pr-body.sh (block splice).
"""
from __future__ import annotations

import re

COLUMNS = ["Backlog", "Ready", "Building", "QA", "Review", "Blocked", "Done"]
COLORS = {"Backlog": "GRAY", "Ready": "BLUE", "Building": "YELLOW", "QA": "ORANGE",
          "Review": "PURPLE", "Blocked": "RED", "Done": "GREEN"}
LABELS = {
	"qa": ("0e8a16", "Test what exists; skips the Builder"),
	"bug": ("d73a4a", "Something is broken; the Builder diagnoses first"),
	"feature": ("1d76db", "New behaviour; the Builder implements test-first"),
	"merge-ready": ("5319e7", "Reviewed by factory; waiting for a human merge"),
}
MERGE_READY = "merge-ready"
PR_BLOCKS = ["status", "problem", "solution", "ac", "history", "visual", "risk"]


# --- `## Blocked by` --------------------------------------------------------

_HEAD = re.compile(r"^##[ \t]+Blocked by[ \t]*$")
_ANY_HEAD = re.compile(r"^##[ \t]")
_REF = re.compile(r"^[ \t]*-[ \t]*#([0-9]+)")
_COMMENT = re.compile(r"^[ \t]*blocked-by:[ \t]*(.*)$", re.IGNORECASE)


def _section(body: str) -> list[str] | None:
	"""Lines after the LAST `## Blocked by` heading, up to the next `## ` heading.

	The last one, because a ticket banner can quote the heading earlier in the body."""
	lines = (body or "").split("\n")
	heads = [i for i, line in enumerate(lines) if _HEAD.match(line)]
	if not heads:
		return None
	tail = lines[heads[-1] + 1:]
	for i, line in enumerate(tail):
		if _ANY_HEAD.match(line):
			return tail[:i]
	return tail


def parse_blockers(body: str, comments: list[str]) -> dict:
	"""What blocks an issue: {parseable, blockers, human_gated, why}.

	A `blocked-by:` line in a comment (the newest wins) overrides the body: the lane
	that just parked the card knows why. `blocked-by: -` means only a person can move
	it. Silence is not "None": a card with no section is not free."""
	last = None
	for text in comments:
		for line in (text or "").split("\n"):
			m = _COMMENT.match(line)
			if m:
				last = m.group(1)
	if last is not None:
		value = re.sub(r"[ \t]", "", last)
		if value in ("", "-"):
			return {"parseable": True, "blockers": [], "human_gated": True, "why": ""}
		if re.fullmatch(r"[0-9]+(,[0-9]+)*", value):
			return {"parseable": True, "blockers": [int(n) for n in value.split(",")],
			        "human_gated": False, "why": ""}
		return {"parseable": False, "blockers": [], "human_gated": False,
		        "why": f'the `blocked-by:` line reads "{value}"; it must be issue numbers alone, or `-`'}

	section = _section(body)
	if section is None:
		return {"parseable": False, "blockers": [], "human_gated": False,
		        "why": "no `## Blocked by` section; silence is not the same as None"}
	if not any(line.strip() for line in section):
		return {"parseable": False, "blockers": [], "human_gated": False,
		        "why": "`## Blocked by` is empty; write `- None.` if nothing blocks it"}
	refs = [int(m.group(1)) for line in section if (m := _REF.match(line))]
	# A bullet that says None while naming an issue: a planner reads no blocker, a human reads one.
	if any(re.match(r"^[ \t]*-[ \t]*[Nn]one", line) and re.search(r"#[0-9]+", line) for line in section):
		return {"parseable": False, "blockers": refs, "human_gated": False,
		        "why": "the section says None and then names an issue"}
	if refs:
		return {"parseable": True, "blockers": refs, "human_gated": False, "why": ""}
	if any(re.match(r"^[ \t]*-?[ \t]*[Nn]one", line) for line in section):
		return {"parseable": True, "blockers": [], "human_gated": False, "why": ""}
	return {"parseable": False, "blockers": [], "human_gated": False,
	        "why": "`## Blocked by` has no `- #N` bullets and no `- None.`"}


def dependency_graph(open_issues: list[dict]) -> dict[int, dict]:
	"""{number: {blockers, open_blockers, parseable, human_gated, runnable, why}}.

	`open_issues` is every OPEN issue: a blocker counts as cleared once it is not in
	that set (closed or deleted)."""
	open_numbers = {i["number"] for i in open_issues}
	graph = {}
	for issue in open_issues:
		p = parse_blockers(issue.get("body") or "", issue.get("comments") or [])
		still_open = [b for b in p["blockers"] if b in open_numbers]
		graph[issue["number"]] = {**p, "open_blockers": still_open,
		                          "runnable": p["parseable"] and not p["human_gated"] and not still_open}
	return graph


# --- wave plan ----------------------------------------------------------------

def lane_of(status: str, labels: list[str]) -> str:
	if status == "Review":
		return "review"
	if status == "QA" or "qa" in labels:
		return "qa"
	return "build"


def plan_wave(items: list[dict], graph: dict[int, dict], max_workers: int = 0) -> dict:
	"""What the next wave runs, and what the orchestrator tidies first.

	items: board cards [{number, title, status, labels, pr_state}] (issues only).
	cards     Review (not merge-ready) and QA first, then free Ready cards.
	sweep     Blocked cards whose blockers all closed: back to Ready.
	flag      Ready/Blocked cards whose dependency line cannot be read.
	stranded  Building cards: no live worker between waves, so a run stopped mid-build.
	merged    merge-ready Review cards whose PR merged: to Done.
	A card the graph does not know (closed, or not fetched) is never free."""
	cards, ready, sweep, flag, stranded, merged = [], [], [], [], [], []
	for it in sorted(items, key=lambda i: i["number"]):
		n, status, labels = it["number"], it.get("status") or "", [l.lower() for l in it.get("labels") or []]
		dep = graph.get(n)
		short = {"number": n, "title": it.get("title", "")}
		if status == "Review":
			if MERGE_READY in labels:
				if it.get("pr_state") == "MERGED":
					merged.append({**short, "pr": it.get("pr")})
				continue
			cards.append({**short, "status": status, "lane": "review", "labels": labels})
		elif status == "QA":
			cards.append({**short, "status": status, "lane": "qa", "labels": labels})
		elif status == "Building":
			stranded.append(short)
		elif status == "Ready":
			if dep is None:
				continue
			if not dep["parseable"]:
				flag.append({**short, "why": dep["why"]})
			elif dep["runnable"]:
				ready.append({**short, "status": status, "lane": lane_of(status, labels), "labels": labels})
		elif status == "Blocked" and dep is not None:
			if not dep["parseable"]:
				flag.append({**short, "why": dep["why"]})
			elif dep["runnable"]:
				sweep.append({**short, "cleared_by": dep["blockers"]})
	# Downstream first: finish what is in flight before starting new work.
	cards.sort(key=lambda c: (0 if c["lane"] == "review" else 1, c["number"]))
	cards += ready
	if max_workers > 0:
		cards = cards[:max_workers]
	return {"cards": cards, "sweep": sweep, "flag": flag, "stranded": stranded, "merged": merged}


# --- pre-flight ----------------------------------------------------------------

_STOP = {"the", "and", "for", "with", "from", "into", "when", "that", "this", "add", "fix", "make",
         "use", "should", "not", "are", "can", "new"}


def _tokens(text: str) -> set[str]:
	return {t for t in re.findall(r"[a-z0-9]+", (text or "").lower()) if len(t) > 2} - _STOP


def similarity(a: str, b: str) -> float:
	x, y = _tokens(a), _tokens(b)
	if not x or not y:
		return 0.0
	return int(len(x & y) / len(x | y) * 100) / 100


def closes(body: str, n: int) -> bool:
	"""GitHub closing keywords only: a PR that merely mentions #N is not delivering it."""
	return re.search(rf"(?i)\b(close[sd]?|fix(e[sd])?|resolve[sd]?)[ :]+#{n}\b", body or "") is not None


def closed_refs(body: str) -> list[int]:
	return sorted({int(m) for m in re.findall(r"(?i)\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)[ :]+#([0-9]+)", body or "")})


def fingerprints(body: str) -> set[str]:
	return set(re.findall(r"(?m)^[ \t]*fingerprint:[ \t]*([^\n]*[^ \t\n])", body or ""))


def paths_in(body: str) -> list[str]:
	return sorted(set(re.findall(r"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)+\.[A-Za-z0-9]+", body or "")))


def has_acceptance_criteria(body: str) -> bool:
	lines = (body or "").split("\n")
	heads = [i for i, line in enumerate(lines) if re.match(r"^##[ \t]+Acceptance Criteria", line)]
	if not heads:
		return False
	for line in lines[heads[-1] + 1:]:
		if re.match(r"^##[ \t]", line):
			break
		if re.match(r"^[ \t]*[-*][ \t]+\S", line):
			return True
	return False


def preflight(targets, merged, open_prs, closed, cards, files=None, threshold=0.6) -> dict:
	"""Mechanical half of the Builder pre-flight. The agent makes the semantic call.

	Verdicts: hold (done / in-progress / unclear), sequence (file overlap), proceed.
	Two proceeding peers that touch the same files: the lower number goes first."""
	out = []
	for issue in targets:
		n, title, body = issue["number"], issue.get("title", ""), issue.get("body") or ""
		mine_fp = fingerprints(body)
		mine = files if files is not None else paths_in(body)
		# Its own branch is the card coming back (a rebuild), never its own duplicate.
		others = [p for p in open_prs if not (p.get("headRefName") or "").startswith(f"issue-{n}-")]

		done = [f"PR #{p['number']} merged and closes #{n}" for p in merged if closes(p.get("body"), n)]
		done += [f"PR #{p['number']} merged with the same fingerprint" for p in merged
		         if mine_fp and fingerprints(p.get("body")) & mine_fp]
		done += [f'PR #{p["number"]} merged: "{p["title"]}"' for p in merged if similarity(p["title"], title) >= threshold]
		done += [f'issue #{i["number"]} closed: "{i["title"]}"' for i in closed
		         if i["number"] != n and i.get("stateReason") != "NOT_PLANNED"
		         and (similarity(i["title"], title) >= threshold or (mine_fp and fingerprints(i.get("body")) & mine_fp))]

		busy = [f"open PR #{p['number']} ({p.get('headRefName')}) already closes #{n}" for p in others if closes(p.get("body"), n)]
		busy += [f'open PR #{p["number"]} covers it: "{p["title"]}"' for p in others
		         if not closes(p.get("body"), n) and similarity(p["title"], title) >= threshold]
		busy += [f'card #{c["number"]} in {c["status"]} covers it: "{c["title"]}"' for c in cards
		         if c["number"] != n
		         and (c.get("status") in ("Building", "QA", "Review") or (c.get("status") == "Ready" and c["number"] < n))
		         and similarity(c.get("title", ""), title) >= threshold]

		overlap = []
		for p in others:
			if closes(p.get("body"), n) or similarity(p["title"], title) >= threshold:
				continue
			hit = sorted(set(mine) & {f.get("path") for f in p.get("files") or []})
			if hit:
				overlap.append({"pr": p["number"], "issues": closed_refs(p.get("body")), "files": hit})

		near = [{"ref": f"#{p['number']}", "kind": "merged-pr", "title": p["title"], "sim": similarity(p["title"], title)} for p in merged]
		near += [{"ref": f"#{p['number']}", "kind": "open-pr", "title": p["title"], "sim": similarity(p["title"], title)} for p in others]
		near += [{"ref": f"#{i['number']}", "kind": "closed-issue", "title": i["title"], "sim": similarity(i["title"], title)}
		         for i in closed if i["number"] != n]
		near += [{"ref": f"#{c['number']}", "kind": f"card:{c.get('status')}", "title": c.get("title", ""),
		          "sim": similarity(c.get("title", ""), title)} for c in cards if c["number"] != n]
		near = sorted((c for c in near if 0.25 <= c["sim"] < threshold), key=lambda c: -c["sim"])[:5]

		row = {"number": n, "title": title, "candidates": near, "blocked_by": [], "conflict_with": [], "_files": mine}
		if done:
			row.update(verdict="hold", tag="done", reason="already delivered", evidence=done)
		elif busy:
			row.update(verdict="hold", tag="in-progress", reason="already being built elsewhere", evidence=busy)
		elif not has_acceptance_criteria(body):
			row.update(verdict="hold", tag="unclear", reason="no `## Acceptance Criteria` bullets",
			           evidence=[f"issue #{n} body"])
		elif overlap:
			row.update(verdict="sequence", tag="overlap", reason="open PRs touch the same files; build after them",
			           evidence=[f"open PR #{o['pr']} touches {', '.join(o['files'])}" for o in overlap],
			           blocked_by=sorted({i for o in overlap for i in o["issues"]} - {n}),
			           conflict_with=[o["pr"] for o in overlap])
		else:
			row.update(verdict="proceed", tag="clean", reason="no duplicate, no overlap", evidence=[])
		out.append(row)

	# Peer overlap: sequencing two peers against each other parks both forever.
	going: list[dict] = []
	for row in sorted(out, key=lambda r: r["number"]):
		if row["verdict"] == "proceed":
			first = next((g for g in going if set(g["_files"]) & set(row["_files"])), None)
			if first:
				shared = sorted(set(first["_files"]) & set(row["_files"]))
				row.update(verdict="sequence", tag="overlap",
				           reason="a lower-numbered card in this check touches the same files; build after it",
				           evidence=[f"#{first['number']} touches {', '.join(shared)}"], blocked_by=[first["number"]])
			else:
				going.append(row)
	return {str(r["number"]): {k: v for k, v in r.items() if k != "_files"} for r in out}


# --- PR body blocks ----------------------------------------------------------

def _span(name: str, text: str):
	o, c = f"<!-- fb:{name} -->", f"<!-- /fb:{name} -->"
	i = text.find(o)
	if i < 0:
		return None
	j = text.find(c, i)
	return None if j < 0 else (i, j + len(c))


def skeleton() -> str:
	return "".join(f"<!-- fb:{b} -->\n<!-- /fb:{b} -->\n\n" for b in PR_BLOCKS)


def splice(body: str, block: str, content: str, append: bool = False) -> str:
	"""Rewrite one marker block. Append mode skips lines already present, so a retried
	lane exit is a no-op. A missing block goes in at its place in PR_BLOCKS order."""
	if block not in PR_BLOCKS:
		raise ValueError(f"block must be one of {PR_BLOCKS}")
	open_m, close_m = f"<!-- fb:{block} -->", f"<!-- /fb:{block} -->"
	content = content.strip("\n")
	span = _span(block, body)
	if span:
		inner = body[span[0] + len(open_m):span[1] - len(close_m)].strip("\n")
		if append:
			lines = inner.split("\n") if inner else []
			for line in content.split("\n"):
				if line.strip() and line in lines:
					continue
				lines.append(line)
			inner = "\n".join(lines).strip("\n")
		else:
			inner = content
		return body[:span[0]] + f"{open_m}\n{inner}\n{close_m}" + body[span[1]:]
	new_block = f"{open_m}\n{content}\n{close_m}"
	idx = PR_BLOCKS.index(block)
	for later in PR_BLOCKS[idx + 1:]:
		s = _span(later, body)
		if s:
			return body[:s[0]] + new_block + "\n\n" + body[s[0]:]
	for earlier in reversed(PR_BLOCKS[:idx]):
		s = _span(earlier, body)
		if s:
			return body[:s[1]] + "\n\n" + new_block + body[s[1]:]
	return (body.rstrip("\n") + "\n\n" if body.strip() else "") + new_block + "\n"
