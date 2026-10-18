"""Pure deliverable policy: exact evidence, effect risk and public marker blocks."""
from __future__ import annotations
import copy
import re

PR_BLOCKS = ["status", "problem", "solution", "ac", "history", "visual", "risk"]
REVISION_KEYS = ("headSha", "baseSha", "mergeBaseSha", "remoteHeadSha")


def validate_revision(revision):
    if not isinstance(revision, dict) or set(revision) != set(REVISION_KEYS):
        raise ValueError("Revision needs exact headSha/baseSha/mergeBaseSha/remoteHeadSha")
    for key, value in revision.items():
        if key == "remoteHeadSha" and value in (None, ''):
            continue
        if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", value):
            raise ValueError("Full lowercase Git SHAs required")
    return revision


def normalize_risk(risk):
    if not isinstance(risk, dict):
        raise ValueError("Risk needs level and reasons")
    reasons = risk.get("reasons", [risk["reason"]] if risk.get("reason") else [])
    if not isinstance(reasons, list) or not reasons or any(not isinstance(x, str) or not x.strip() for x in reasons):
        raise ValueError("Risk needs effect-based reasons")
    level = risk.get("level")
    if level not in ("low", "high", "unknown"):
        raise ValueError("Invalid risk level")
    # A line count never establishes low risk; unknown effects stay conservative.
    effects = risk.get("effects", [])
    if not isinstance(effects, list) or any(not isinstance(x, str) for x in effects):
        raise ValueError("Risk effects must be strings")
    if level == "low" and (not effects or set(effects) - {"documentation", "tests", "presentation"}):
        level = "unknown"
    return {"level": level, "reasons": reasons, "effects": effects}


def required_checks(stage, risk):
    risky = normalize_risk(risk)["level"] != "low"
    return {
        "build": ["build:standards", "build:spec"],
        "qa": ["qa:baseline"] + (["qa:auditor"] if risky else []),
        "review": ["review:standards", "review:spec"] + (["review:codeGrounder", "review:historian"] if risky else []),
    }.get(stage, [])


def validate_report(report):
    if not isinstance(report, dict) or report.get("status") not in ("complete", "insufficient_data"):
        raise ValueError("Report status must be complete or insufficient_data")
    purpose = report.get("purpose")
    if not isinstance(purpose, str) or purpose not in {"build:standards", "build:spec", "qa:baseline", "qa:auditor", "review:standards", "review:spec", "review:codeGrounder", "review:historian"}:
        raise ValueError("Unknown report purpose")
    if report.get("stage") != purpose.split(":")[0]:
        raise ValueError("Report stage/purpose mismatch")
    validate_revision(report.get("revision"))
    if not isinstance(report.get("planDigest"), str) or not re.fullmatch(r"[0-9a-f]{64}", report["planDigest"]):
        raise ValueError("Report needs exact planDigest")
    if 'confidence' in report and (type(report['confidence']) not in (int, float) or not 0 <= report['confidence'] <= 100):
        raise ValueError('Report confidence must be a number between 0 and 100')
    findings = report.get("findings")
    if not isinstance(findings, list):
        raise ValueError("Report findings must be a list")
    for finding in findings:
        if (not isinstance(finding, dict) or finding.get("category") not in ("Code", "Verification", "Human", "Over-engineering")
                or not isinstance(finding.get("detail"), str) or not finding["detail"].strip()
                or type(finding.get("blocking")) is not bool):
            raise ValueError("Invalid report finding")
    return report


def report_passes(report, revision, plan_digest, purpose):
    validate_report(report)
    if report["revision"] != revision or report["planDigest"] != plan_digest or report["purpose"] != purpose:
        return False
    if 'confidence' in report and report['confidence'] < 70:
        return False
    if report["status"] != "complete" or any(f["blocking"] and f["category"] != "Over-engineering" for f in report["findings"]):
        return False
    if purpose in ("review:codeGrounder", "review:historian"):
        confidence = report.get("confidence")
        if type(confidence) not in (int, float) or not 70 <= confidence <= 100:
            return False
    if purpose == "qa:baseline":
        commands = report.get("commands")
        if not isinstance(commands, list) or not commands:
            return False
        if any(not isinstance(c, dict) or not isinstance(c.get("command"), str) or not c["command"].strip()
               or type(c.get("exitCode")) is not int or c["exitCode"] != 0 for c in commands):
            return False
    return True


def relevant_source(source):
    """Compare requirement substance, not status or factory coordination metadata.

    Providers supply typed requirement fields; human comments are relevant unless
    explicitly excluded. Factory-owned coordination never invalidates its own plan.
    """
    if source is None:
        return None
    if not isinstance(source, dict):
        raise ValueError("Source snapshot must be an object")
    result = {k: copy.deepcopy(v) for k, v in source.items()
              if k not in {"status", "state", "updatedAt", "revision", "comments", "coordination", "factory"}}
    if "comments" in source:
        comments = source['comments']
        if not isinstance(comments, list):
            raise ValueError('Comments must be a list')
        result['comments'] = []
        for comment in comments:
            if not isinstance(comment, dict) or not isinstance(comment.get('body'), str):
                raise ValueError('Comment needs a body')
            body = comment['body']
            if (comment.get('relevant') is False or comment.get('authorRole') == 'factory' or comment.get('factoryOwned')
                    or re.search(r'<!-- factory:operation:[A-Za-z0-9_.-]+ -->|<p>factory-operation:[A-Za-z0-9_.-]+</p>', body)):
                continue
            result['comments'].append(body.strip())
    if isinstance(result.get("body"), str):
        result['body'] = re.sub(r'<!-- factory:coordination -->.*?<!-- /factory:coordination -->|<!-- factory:start -->.*?<!-- factory:end -->', '', result['body'], flags=re.S).strip()
    return result


def source_compatible(approved, current):
    return relevant_source(approved) == relevant_source(current)


def validate_dependencies(dependencies):
    if not isinstance(dependencies, list):
        raise ValueError("Dependencies must be a list")
    if any(not isinstance(d, dict) or d.get("integrated") is not True for d in dependencies):
        raise ValueError("Prerequisite dependencies must be integrated before build")
    return True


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


def normalize_execution(execution=None):
    """Executable user approval, never inferred from plan prose."""
    if execution is None:
        execution = {'commands': [], 'publication': {'trackerBacklink': False}}
    if not isinstance(execution, dict) or set(execution) != {'commands', 'publication'}:
        raise ValueError('Execution needs commands and publication')
    publication = execution['publication']
    if (not isinstance(publication, dict) or 'trackerBacklink' not in publication
            or set(publication) - {'trackerBacklink', 'githubIssueLink'}
            or any(type(value) is not bool for value in publication.values())):
        raise ValueError('Publication needs boolean trackerBacklink and optional boolean githubIssueLink')
    if not isinstance(execution['commands'], list):
        raise ValueError('Commands must be a list')
    from pathlib import PurePosixPath
    for command in execution['commands']:
        if not isinstance(command, dict) or set(command) != {'argv', 'cwd', 'timeout'}:
            raise ValueError('Command needs argv, relative cwd and timeout')
        argv, cwd, timeout = command['argv'], command['cwd'], command['timeout']
        if not isinstance(argv, list) or not argv or any(not isinstance(a, str) or '\0' in a for a in argv) or not argv[0]:
            raise ValueError('Command argv must be nonempty strings without NUL')
        if not isinstance(cwd, str) or not cwd or PurePosixPath(cwd).is_absolute() or '..' in PurePosixPath(cwd).parts or '\0' in cwd:
            raise ValueError('Command cwd must stay within the worktree')
        if type(timeout) not in (int, float) or not 0 < timeout <= 86400:
            raise ValueError('Command timeout must be positive and bounded to one day')
    return copy.deepcopy(execution)


def execution_digest(execution):
    import hashlib
    import json
    return hashlib.sha256(json.dumps(normalize_execution(execution), sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def decide(stage, reports):
    """No caller supplied verdict: Human > Code > Verification, then evidence."""
    blocking = {f['category'] for r in reports for f in r['findings'] if f['blocking']}
    if 'Human' in blocking:
        return dict(outcome='blocked', origin=stage, target=stage, reason='Human decision required')
    if any(r['status'] != 'complete' or ('confidence' in r and
           (type(r['confidence']) not in (int, float) or not 70 <= r['confidence'] <= 100)) or
           (r['purpose'] in ('review:codeGrounder', 'review:historian') and 'confidence' not in r)
           for r in reports):
        return dict(outcome='blocked', origin=stage, target=stage, reason='Insufficient evidence or confidence')
    if 'Code' in blocking:
        return dict(outcome='remediate', origin=stage, target='build', reason='Code findings')
    if 'Verification' in blocking:
        return dict(outcome='remediate', origin=stage, target='build' if stage == 'build' else 'qa', reason='Verification findings')
    return dict(outcome='pass', origin=stage, target={'build': 'qa', 'qa': 'review', 'review': 'publish'}[stage], reason='Required checks passed')


def recognized_remote(state, remote_head):
    """Initial capture or our confirmed push, never an unknown remote advance."""
    revision = state.get('revision') or {}
    initial = state.get('initialRemoteHeadSha', revision.get('remoteHeadSha')) or ''
    remote_head = remote_head or ''
    if remote_head == initial:
        return True
    for operation in state.get('operations', {}).values():
        if operation.get('kind') != 'push' or operation.get('status') != 'complete':
            continue
        request, result = operation.get('request', {}), operation.get('result', {})
        if (request.get('branch') != state.get('branch') or request.get('head') != remote_head
                or result.get('remoteHeadSha') != remote_head):
            continue
        if 'planDigest' in operation and operation['planDigest'] != state.get('planDigest'):
            continue
        capture = operation.get('revision')
        if capture and (capture.get('headSha') != remote_head or (capture.get('remoteHeadSha') or '') != initial):
            continue
        return True
    return False
