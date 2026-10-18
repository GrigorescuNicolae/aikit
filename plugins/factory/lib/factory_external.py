"""Controlled provider mutations and the final push/PR handoff. No automatic retries."""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
from factory_core import recognized_remote
from factory_providers import Provider, parse_remote


class ExternalError(ValueError):
    pass


def request_digest(request: dict) -> str:
    return hashlib.sha256(json.dumps(request, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def _current(store, ident, generation):
    state = store.read(ident)
    if generation != state['generation']:
        raise ExternalError('Stale generation; read the deliverable again')
    if state.get('stopRequested') or state['status'] != 'active':
        raise ExternalError('Deliverable is stopped or blocked; reconcile before executing')
    if state.get('approvalDigest') != state.get('planDigest') or not state.get('approvalDigest'):
        raise ExternalError('The exact current plan must be approved first')
    if 'execution' in state or state.get('executionDigest') or state.get('approvalExecutionDigest'):
        digest = request_digest(state.get('execution'))
        if state.get('executionDigest') != digest or state.get('approvalExecutionDigest') != digest:
            raise ExternalError('The exact execution contract must be approved first')
    return state


def _record(store, ident, op):
    return store.operation(ident, store.read(ident)['generation'], op)


def _existing(state, op_id):
    operations = state.get('operations', {})
    if isinstance(operations, list):
        return next((op for op in operations if op.get('id') == op_id), None)
    return operations.get(op_id)


def _mutation(store, ident, op_id, kind, request, send, reconcile):
    state = store.read(ident)
    old = _existing(state, op_id)
    if old:
        if old.get('kind') != kind or old.get('request') != request:
            raise ExternalError('Operation identity already belongs to a different approved request')
        if old['status'] == 'complete':
            return old['result']
        # A previous process may have sent the request. Read/reconcile, never resend.
        result = reconcile()
        if result is None:
            raise ExternalError('Unknown external outcome; inspect the target and reconcile manually before retry')
        _record(store, ident, {'id': op_id, 'kind': kind, 'status': 'complete', 'result': result})
        return result
    _record(store, ident, {'id': op_id, 'kind': kind, 'status': 'pending', 'request': request})
    try:
        result = send()
    except Exception:
        # Even a command error can follow a successful server mutation. Do not dump
        # provider output here: it may contain credentials or confidential content.
        _record(store, ident, {'id': op_id, 'kind': kind, 'status': 'uncertain'})
        raise ExternalError('External operation did not confirm its result; reconcile before any retry') from None
    _record(store, ident, {'id': op_id, 'kind': kind, 'status': 'complete', 'result': result})
    return result


def _git(worktree, *args, missing=False):
    try:
        result = subprocess.run(['git', '-C', str(worktree), *args], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        raise ExternalError('Git did not confirm its result; inspect repository state before retry') from None
    if result.returncode and not (missing and result.returncode == 2):
        raise ExternalError('Git validation/operation failed; inspect repository state without overwriting it')
    return result.stdout.strip()


def _remote_head(state):
    text = _git(state['worktree'], 'ls-remote', '--exit-code', '--heads', 'origin',
                'refs/heads/' + state['branch'], missing=True)
    if not text:
        return ''
    lines = text.splitlines()
    if len(lines) != 1 or not re.fullmatch(r'(?:[a-f0-9]{40}|[a-f0-9]{64})\s+refs/heads/[^\s]+', lines[0]):
        raise ExternalError('Remote head is ambiguous or malformed')
    return lines[0].split()[0]


def _verify_origin(store, state):
    fetch_url = _git(state['worktree'], 'remote', 'get-url', 'origin')
    push_urls = _git(state['worktree'], 'remote', 'get-url', '--push', '--all', 'origin').splitlines()
    if len(push_urls) != 1:
        raise ExternalError('Origin needs one explicit push URL matching the confirmed code host')
    configured = store.config()['code_host']
    for url in (fetch_url, push_urls[0]):
        endpoint = parse_remote(url)
        for key in ('provider', 'repository', 'organization', 'project'):
            if key in configured and endpoint.get(key) != configured[key]:
                raise ExternalError('Origin differs from the confirmed code host; reconfigure explicitly')
    _git(state['worktree'], 'check-ref-format', '--branch', state['branch'])


def _verify_remote_base(store, state):
    remote_base = _remote_head({**state, 'branch': store.config()['base']})
    if remote_base != state['revision']['baseSha']:
        message = 'Remote target base changed; refresh the local base and prepare new evidence'
        store.halt(state['id'], store.read(state['id'])['generation'], {
            'status': 'blocked', 'detail': message, 'invalidate': True,
            'recommendation': 'Inspect target-base changes, update the checkpoint and rerun affected QA/Review checks'})
        raise ExternalError(message)


def _verify_dependencies(store, state):
    dependencies = state.get('dependencies', [])
    if not dependencies:
        return
    provider = Provider(store.config())
    for dependency in dependencies:
        if not isinstance(dependency, dict) or not dependency.get('pr'):
            raise ExternalError('Prerequisite needs an explicit PR reference and integration evidence')
        result = provider.dependency_merged(dependency['pr'], store.config()['base'])
        commit = result.get('merge_commit')
        if not result.get('merged') or not isinstance(commit, str) or not re.fullmatch(r'(?:[a-f0-9]{40}|[a-f0-9]{64})', commit):
            raise ExternalError('Prerequisite is not demonstrably merged into the target base')
        # A closed item is not integration evidence. The exact merge commit must
        # also be present in the local target base before a dependent build starts.
        _git(state.get('worktree') or store.root, 'merge-base', '--is-ancestor', commit, store.config()['base'])


def refresh_source(store, ident, generation, data=None):
    """Refresh through the configured tracker; never turn a read failure into approval."""
    state = store.read(ident)
    if generation != state['generation']:
        raise ExternalError('Stale generation; read the deliverable again')
    if state['stage'] == 'done':
        return state  # Completed delivery is not permission to rebuild changed requirements.
    payload = dict(data or {})
    if state.get('stopRequested') and payload.get('acknowledgeStop') is not True:
        return state
    if state.get('worktree') and state.get('revision'):
        _verify_origin(store, state)
        head = _git(state['worktree'], 'rev-parse', 'HEAD')
        dirty = _git(state['worktree'], 'status', '--porcelain', '--untracked-files=all')
        # Recovery validates local ownership and invalidates evidence before the next pin.
        if head == state['revision']['headSha'] and not dirty:
            _verify_remote_base(store, state)
            push = _existing(state, 'publish-' + head + '-push')
            remote = _remote_head(state)
            if not recognized_remote(state, remote) and not (push and remote == head):
                raise ExternalError('Remote changed since the checkpoint; inspect before resume')
    _verify_dependencies(store, state)
    source = state.get('source') or {}
    ref = source.get('ref') or source.get('id') or source.get('url')
    if ref:
        fresh = Provider(store.config()).read_requirement(ref)
        payload['source'] = {**source, **fresh}
    elif state.get('source') is not None:
        payload['source'] = source  # An unsplit idea has no external snapshot to fetch.
    return store.resume(ident, generation, payload)


def _external(store, ident, generation, payload):
    state = _current(store, ident, generation)
    action, arguments = payload.get('action'), payload.get('args')
    if action not in ('create_item', 'update_item', 'link_items') or not isinstance(arguments, dict):
        raise ExternalError('Unsupported external action; only approved item creation, additive updates and links are allowed')
    request = {'action': action, 'args': arguments}
    if payload.get('approvedRequestDigest') != request_digest(request):
        raise ExternalError('Exact proposed external payload must be approved before publication')
    op_id = payload.get('operationId', '')
    if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}', op_id):
        raise ExternalError('Invalid operationId')
    provider = Provider(store.config())
    method = getattr(provider, action)
    def reconcile():
        if action == 'create_item':
            found = provider.find_item(op_id)
            if (found and found.get('title') == arguments.get('title') and
                    arguments.get('body', '') in found.get('body', '')):
                return found
        return None
    result = _mutation(store, ident, op_id, action, request,
                       lambda: method(**arguments, operation_id=op_id), reconcile)
    return {'state': store.read(ident), 'result': result}


def _publish(store, ident, generation, payload):
    _current(store, ident, generation)
    state = store.validate_publish(ident)
    _verify_dependencies(store, state)
    title, body = payload.get('title'), payload.get('body')
    if not isinstance(title, str) or not title.strip() or not isinstance(body, str) or not body.strip():
        raise ExternalError('Publication requires the prepared, humanized PR title and body')
    provider = Provider(store.config())
    source = state.get('source') or {}
    publication = dict(state.get('execution', {}).get('publication', {'trackerBacklink': False}))
    native_target = provider.github_issue_link(source) if publication.get('githubIssueLink') is True else None
    native_args = {'github_issue_link': True} if native_target is not None else {}
    item = source if native_target is not None else source.get('ref') or source.get('id') or source.get('url')
    _verify_origin(store, state)
    _verify_remote_base(store, state)
    head = state['revision']['headSha']
    op_prefix = 'publish-' + head
    request = {'branch': state['branch'], 'head': head}
    old_push = _existing(state, op_prefix + '-push')
    remote = _remote_head(state)
    if not recognized_remote(state, remote) and not (old_push and remote == head):
        # An uncertain current push is only reconcilable at its exact verified head.
        raise ExternalError('Concurrent remote advance or unknown push; stop instead of overwriting')
    def push():
        store.validate_publish(ident)
        _git(state['worktree'], 'push', 'origin', head + ':refs/heads/' + state['branch'])
        if _remote_head(state) != head:
            raise ExternalError('Remote changed during push')
        return {'remoteHeadSha': head}
    _mutation(store, ident, op_prefix + '-push', 'push', request, push,
              lambda: {'remoteHeadSha': head} if _remote_head(state) == head else None)
    # Check again after network operations; no new code/evidence commit is allowed.
    state = store.validate_publish(ident)
    _verify_remote_base(store, state)
    if _remote_head(state) != head:
        raise ExternalError('Remote moved before PR publication')
    approval = {'planDigest': state['planDigest'], 'executionDigest': state.get('executionDigest'),
                'publication': publication}
    native_request = {'githubIssue': native_target} if native_target is not None else {}
    pr_request = {**request, **approval, **native_request, 'title': title, 'body': body, 'item': item}
    def find_pr():
        pr = provider.find_pull_request(state['branch'], operation_id=op_prefix + '-pr')
        if pr:
            pr = provider.read_pull_request(pr['id'])
            if pr['state'] != 'open':
                raise ExternalError('PR was merged/closed/abandoned externally; do not create a replacement')
            if pr['head'] != head or pr['base'] != store.config()['base']:
                raise ExternalError('Existing PR does not match the verified head and base')
        return pr
    def write_pr():
        pr = find_pr()
        if pr:
            pr = provider.update_pull_request(pr['id'], body, head, op_prefix + '-pr', item=item, **native_args)
        else:
            pr = provider.create_pull_request(state['branch'], title, body, head, op_prefix + '-pr', item=item, **native_args)
        if pr.get('draft'):
            provider.mark_ready(pr['id'], head)
        pr = provider.read_pull_request(pr['id'])
        if pr['head'] != head or pr['state'] != 'open' or pr['draft']:
            raise ExternalError('PR not ready at the reviewed revision')
        if native_target is not None:
            provider.verify_github_issue_link(pr, native_target)
        return pr
    def reconcile_pr():
        pr = find_pr()
        # A found draft or text without our operation marker is not proof that the
        # requested mutation completed. Leave it for explicit reconciliation.
        if pr and not pr['draft'] and op_prefix + '-pr' in pr.get('body', ''):
            if native_target is not None:
                provider.verify_github_issue_link(pr, native_target)
            return pr
        return None
    pr = _mutation(store, ident, op_prefix + '-pr', 'pr', pr_request, write_pr, reconcile_pr)
    if item and publication['trackerBacklink']:
        link_request = {**approval, 'pr': pr['id'], 'item': item, 'head': head}
        _mutation(store, ident, op_prefix + '-link', 'pr-link', link_request,
                  lambda: provider.link_pull_request_item(pr['id'], item, head, op_prefix + '-link'),
                  lambda: None)
    state = store.validate_publish(ident)
    _verify_remote_base(store, state)
    if _remote_head(state) != head:
        raise ExternalError('Remote moved after publication; invalidate readiness and inspect PR')
    live = provider.read_pull_request(pr['id'])
    if live['head'] != head or live['draft'] or live['state'] != 'open':
        raise ExternalError('PR changed after publication; inspect before readiness')
    if native_target is not None:
        provider.verify_github_issue_link(live, native_target)
    _mutation(store, ident, op_prefix, 'publish', {**request, **approval, **native_request},
              lambda: {'remoteHeadSha': head, 'prHeadSha': head, 'pr': live}, lambda: None)
    return store.advance(ident, store.read(ident)['generation'])


def dispatch(store, command, ident, generation, payload):
    """Public CLI seam. All mutations use the store's generation/owner checks."""
    if command == 'requirement':
        return Provider(store.config()).read_requirement(payload['ref'])
    if command == 'types':
        provider = Provider(store.config())
        return {'items': provider.discover_item_types(), 'relations': provider.discover_relation_types()}
    if command == 'external':
        return _external(store, ident, generation, payload)
    if command == 'publish':
        return _publish(store, ident, generation, payload)
    if command == 'refresh':
        return refresh_source(store, ident, generation, payload)
    raise ExternalError('Unknown external command')
