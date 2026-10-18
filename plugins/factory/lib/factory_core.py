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


def required_checks(stage, risk=None):
    return ['baseline:commands', 'review:independent'] if stage in ('build', 'qa') else []


def _validate_legacy_report(report):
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


def normalize_criteria(criteria):
    if not isinstance(criteria, list) or not criteria:
        raise ValueError('Nonempty acceptance criteria are mandatory')
    ids = set()
    for criterion in criteria:
        if (not isinstance(criterion, dict) or set(criterion) != {'id', 'description'}
                or any(not isinstance(criterion.get(k), str) or not criterion[k].strip() for k in ('id', 'description'))
                or criterion['id'] in ids):
            raise ValueError('Criteria require unique ids and nonempty descriptions')
        ids.add(criterion['id'])
    return copy.deepcopy(criteria)


def normalize_authority(authority=None):
    if authority is None:
        authority = {'basis': 'plan', 'reference': 'Approved plan.md and acceptance criteria'}
    if (not isinstance(authority, dict) or set(authority) != {'basis', 'reference'}
            or authority.get('basis') not in ('plan', 'documented', 'agreed-scope')
            or not isinstance(authority.get('reference'), str) or not authority['reference'].strip()):
        raise ValueError('Authority needs plan/documented/agreed-scope basis and reference')
    return copy.deepcopy(authority)


def validate_report(report, legacy=False):
    if legacy:
        return _validate_legacy_report(report)
    if not isinstance(report, dict) or report.get('purpose') not in ('baseline:commands', 'review:independent'):
        raise ValueError('Unknown manual report purpose')
    if report.get('stage') not in ('build', 'qa') or report.get('status') not in ('complete', 'insufficient_data'):
        raise ValueError('Report requires Build/QA activity and complete/insufficient_data status')
    validate_revision(report.get('revision'))
    for key in ('planDigest', 'executionDigest'):
        if not isinstance(report.get(key), str) or not re.fullmatch('[0-9a-f]{64}', report[key]):
            raise ValueError('Report needs exact ' + key)
    if 'confidence' in report and (type(report['confidence']) not in (int, float) or not 0 <= report['confidence'] <= 100):
        raise ValueError('Invalid report confidence')
    findings = report.get('findings')
    if not isinstance(findings, list):
        raise ValueError('Report findings must be a list')
    for finding in findings:
        if (not isinstance(finding, dict) or finding.get('category') not in ('Code', 'Verification', 'Human', 'Over-engineering')
                or not isinstance(finding.get('detail'), str) or not finding['detail'].strip()
                or type(finding.get('blocking')) is not bool):
            raise ValueError('Invalid report finding')
    if report['purpose'] == 'review:independent':
        if not isinstance(report.get('reviewerId'), str) or not report['reviewerId'].strip():
            raise ValueError('Independent reviewer context record required')
        coverage = report.get('coverage')
        if (not isinstance(coverage, dict) or set(coverage) != {'spec', 'correctness', 'tests'}
                or any(not isinstance(v, str) or not v.strip() for v in coverage.values())):
            raise ValueError('Review coverage requires spec, correctness and tests')
        normalize_authority(report.get('authority'))
        if 'authority' not in report:
            raise ValueError('Explicit review authority required')
    return report


def report_passes(report, revision, plan_digest, purpose):
    validate_report(report)
    return (report['revision'] == revision and report['planDigest'] == plan_digest
            and report['purpose'] == purpose and report['status'] == 'complete'
            and report.get('confidence', 100) >= 70
            and not any(f['blocking'] and f['category'] != 'Over-engineering' for f in report['findings']))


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
    """A recommendation never authorizes another public activity."""
    blocking = {f['category'] for r in reports for f in r['findings'] if f['blocking']}
    if 'Human' in blocking:
        outcome, reason = 'blocked', 'Human decision required'
    elif any(r['status'] != 'complete' or r.get('confidence', 100) < 70 for r in reports):
        outcome, reason = 'blocked', 'Insufficient evidence or confidence'
    elif 'Code' in blocking:
        outcome, reason = ('blocked', 'QA product finding requires explicit Build authorization') if stage == 'qa' else ('remediate', 'Code findings')
    elif 'Verification' in blocking:
        outcome, reason = 'remediate', 'Verification findings'
    else:
        outcome, reason = 'pass', 'Required checks passed'
    return dict(outcome=outcome, origin=stage, target=stage, reason=reason)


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
