"""Linux, stdlib-only durable deliverables. All mutations use generation CAS."""
from __future__ import annotations

from contextlib import contextmanager
import copy
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import tempfile

from factory_core import (normalize_risk, validate_revision, validate_report, report_passes,
                          required_checks, source_compatible, validate_dependencies,
                          normalize_execution, execution_digest, decide, recognized_remote)


class StoreError(ValueError):
    """Invalid, stale or unsafe factory operation; caller must stop."""


def _git(repo, *args):
    result = subprocess.run(['git', '-C', str(repo), *args], capture_output=True, text=True)
    if result.returncode:
        raise StoreError(f'git {args[0]} failed: {result.stderr.strip()}')
    return result.stdout.strip()


def _digest(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def _load(path):
    try:
        value = json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(value, dict):
            raise ValueError('expected object')
        return value
    except (OSError, ValueError) as exc:
        raise StoreError(f'Cannot read {path.name}: {exc}') from exc


def _atomic(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix='.write-', dir=path.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def _json_write(path, value):
    _atomic(path, json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n')


class FactoryStore:
    def __init__(self, repo, owner=None):
        self.owner = owner
        self.repo = Path(repo).resolve()
        # Worktree records are authoritative; the common-dir parent is not
        # necessarily a checkout (separate git-dir and bare repos are legal).
        records = _git(self.repo, 'worktree', 'list', '--porcelain', '-z').split('\0\0')
        main = next((r for r in records if r.startswith('worktree ') and '\0bare\0' not in r), None)
        if main is None:
            raise StoreError('No main working checkout')
        self.root = Path(main.split('\0', 1)[0][9:]).resolve()
        self.directory = self.root / '.claude' / 'factory'
        self.deliverables = self.directory / 'deliverables'
        self._safe(self.directory)

    def _safe(self, path):
        path = Path(path)
        if not path.resolve().is_relative_to(self.root):
            raise StoreError('Local factory path escapes main checkout')
        for parent in (path, *path.parents):
            if parent == self.root:
                break
            if parent.is_symlink():
                raise StoreError('Symlink in local factory path')
        return path

    def _path(self, identifier):
        if not isinstance(identifier, str) or not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}', identifier):
            raise StoreError('Unsafe deliverable id')
        return self._safe(self.deliverables / identifier)

    @contextmanager
    def _guard(self, path, nonblocking=False):
        self._safe(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        try:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | (fcntl.LOCK_NB if nonblocking else 0))
            except BlockingIOError as exc:
                raise StoreError('Deliverable is locked by another runner') from exc
            yield fd
        finally:
            os.close(fd)

    @contextmanager
    def lock(self, identifier):
        path = self._path(identifier)
        self.read(identifier)
        with self._guard(path / 'runner.lock', nonblocking=True) as fd:
            os.ftruncate(fd, 0)
            os.write(fd, json.dumps({'pid': os.getpid(), 'host': socket.gethostname()}).encode())
            os.fsync(fd)
            yield self.read(identifier)

    def init(self, config):
        self.directory.mkdir(parents=True, exist_ok=True)
        with self._guard(self.directory / 'config.lock'):
            self._validate_config(config)
            _json_write(self._safe(self.directory / 'config.json'), config)
            exclude = Path(_git(self.root, 'rev-parse', '--path-format=absolute', '--git-path', 'info/exclude'))
            existing = exclude.read_text() if exclude.exists() else ''
            patterns = ['/.claude/factory/deliverables/', '/.claude/factory/cache/',
                        '/.claude/factory/worktrees/', '/.claude/factory/config.lock']
            _atomic(exclude, existing + ('\n' if existing and not existing.endswith('\n') else '')
                    + ''.join(p + '\n' for p in patterns if p not in existing.splitlines()))
        return config

    @staticmethod
    def _validate_config(config):
        from factory_providers import validate_config, ProviderError
        try:
            validate_config(config)
        except ProviderError as exc:
            raise StoreError(str(exc)) from exc

    def config(self):
        value = _load(self._safe(self.directory / 'config.json'))
        self._validate_config(value)
        return value

    def create(self, data):
        self.config()
        identifier = data.get('id')
        path = self._path(identifier)
        with self._guard(self.deliverables / '.create.lock'):
            if path.exists():
                raise StoreError('Deliverable already exists')
            plan = data.get('plan')
            if not isinstance(plan, str) or not plan.strip():
                raise StoreError('Nonempty plan is required')
            execution = normalize_execution(data.get('execution'))
            state = {'execution': execution, 'executionDigest': execution_digest(execution),
                     'approvalExecutionDigest': None, 'history': [], 'baseline': None, 'version': 1, 'id': identifier, 'generation': 1, 'stage': 'planning',
                     'status': 'active', 'stopRequested': False, 'planDigest': _digest(plan), 'approvalDigest': None,
                     'source': data.get('source'), 'kind': data.get('kind', 'feature'),
                     'complexity': data.get('complexity', 'unknown'), 'risk': normalize_risk(data.get('risk', {'level': 'unknown', 'reasons': ['Not assessed']})),
                     'owner': None, 'dependencies': data.get('dependencies', []),
                     'branch': None, 'worktree': None, 'revision': None, 'checks': {},
                     'attempts': {'build': 0, 'qa': 0, 'review': 0}, 'operations': {},
                     'blocker': None, 'nextStep': 'Approve the plan'}
            path.mkdir()
            _atomic(path / 'plan.md', plan)
            _json_write(path / 'state.json', state)
            return state

    def read(self, identifier):
        path = self._path(identifier)
        state = _load(self._safe(path / 'state.json'))
        if (state.get('version') != 1 or state.get('id') != identifier
                or type(state.get('generation')) is not int or state['generation'] < 1
                or state.get('stage') not in ('planning', 'build', 'qa', 'review', 'publish', 'done')
                or state.get('status') not in ('active', 'paused', 'blocked', 'failed', 'done')):
            raise StoreError('Invalid or unsupported state schema')
        try:
            if not isinstance(state.get('checks'), dict) or not isinstance(state.get('operations'), dict):
                raise ValueError('checks and operations must be objects')
            if (not isinstance(state.get('attempts'), dict) or set(state['attempts']) != {'build', 'qa', 'review'}
                    or any(type(n) is not int or not 0 <= n <= 2 for n in state['attempts'].values())):
                raise ValueError('Invalid remediation budgets')
            for field in ('planDigest', 'approvalDigest'):
                value = state.get(field)
                if value is None and field == 'approvalDigest':
                    continue
                if not isinstance(value, str) or not re.fullmatch(r'[0-9a-f]{64}', value):
                    raise ValueError('Invalid plan digest')
            normalize_risk(state.get('risk'))
            if 'execution' in state and execution_digest(state['execution']) != state.get('executionDigest'):
                raise ValueError('Execution digest mismatch')
            if state.get('revision') is not None:
                validate_revision(state['revision'])
            for purpose, report in state['checks'].items():
                validate_report(report)
                if report['purpose'] != purpose:
                    raise ValueError('Check purpose/key mismatch')
            for operation in state['operations'].values():
                if not isinstance(operation, dict) or operation.get('status') not in ('pending', 'uncertain', 'complete') or not isinstance(operation.get('kind'), str):
                    raise ValueError('Invalid operation ledger')
            if not isinstance(state.get('dependencies'), list):
                raise ValueError('Invalid dependencies')
            if state.get('owner') is not None and (not isinstance(state['owner'], str) or not state['owner']):
                raise ValueError('Invalid execution owner')
        except ValueError as exc:
            raise StoreError('Invalid state schema: ' + str(exc)) from exc
        state['stopRequested'] = self._safe(path / 'stop.json').exists()
        return state

    def list(self):
        if not self.deliverables.exists():
            return []
        return [self.read(p.name) for p in sorted(self.deliverables.iterdir()) if p.is_dir()]

    def _change(self, identifier, generation, change, verify_plan=True):
        path = self._path(identifier)
        with self._guard(path / 'state.lock'):
            state = self.read(identifier)
            if type(generation) is not int or generation != state['generation']:
                raise StoreError('Stale generation; read current state before retry')
            if state.get('owner') and self.owner != state['owner']:
                raise StoreError('Deliverable claimed by another owner; explicit recovery required')
            if verify_plan:
                self._approved_plan(identifier, state, required=state['stage'] != 'planning')
            try:
                change(state)
            except ValueError as exc:
                raise StoreError(str(exc)) from exc
            state['generation'] += 1
            state['stopRequested'] = self._safe(path / 'stop.json').exists()
            _json_write(self._safe(path / 'state.json'), state)
            return state

    def checkpoint(self, identifier, generation, data):
        allowed = {'complexity', 'risk', 'kind', 'branch', 'worktree', 'revision', 'restartBuild'}
        if set(data) - allowed:
            raise StoreError('Checkpoint cannot change protected state fields')
        def change(state):
            if state['status'] != 'active' or state['stopRequested']:
                raise StoreError('Resume active unstopped execution before checkpoint')
            values = copy.deepcopy(data)
            restart_build = values.pop('restartBuild', False)
            if type(restart_build) is not bool:
                raise StoreError('restartBuild must be boolean')
            if 'revision' in values:
                validate_revision(values['revision'])
            if 'risk' in values:
                values['risk'] = normalize_risk(values['risk'])
                if state['risk']['level'] == 'high' and values['risk']['level'] != 'high':
                    raise StoreError('Risk reduction requires an explicit replanning decision, not a lane override')
            for key in ('branch', 'worktree'):
                if state.get(key) is not None and key in values and values[key] != state[key]:
                    raise StoreError('Checkpoint cannot rebind registered worktree or branch')
            if state.get('revision') and 'revision' in values and values['revision']['remoteHeadSha'] != state['revision']['remoteHeadSha']:
                raise StoreError('Initial remote observation is immutable')
            candidate = dict(state, **values)
            if any(k in values for k in ('revision', 'branch', 'worktree')):
                self._verify_git(candidate, clean=True)
                if state.get('worktree') is None:
                    if self._assigned_elsewhere(identifier, candidate['branch'], candidate['worktree']):
                        raise StoreError('Branch or worktree already assigned to another deliverable')
                    state['worktreeMode'] = 'reused'
            if ('revision' in values and values['revision'] != state['revision']) or restart_build:
                if state['stage'] in ('planning', 'build') or restart_build:
                    state['checks'] = {}
                    state['stage'] = 'build'
                else:
                    # Build is historical; final QA and independent Review cover
                    # the resulting range after QA fixes. Product changes can
                    # explicitly restart Build, never silently reuse its evidence.
                    state['checks'] = {k: v for k, v in state['checks'].items() if k.startswith('build:')}
                    state['stage'] = 'qa'
            if 'revision' in values:
                initial = state.get('initialRemoteHeadSha', values['revision']['remoteHeadSha'])
                if values['revision']['remoteHeadSha'] != initial:
                    raise StoreError('Initial remote observation is immutable')
                state['initialRemoteHeadSha'] = initial
                if values['revision'] != state.get('revision'):
                    state['baseline'] = None
            state.update(values)
        if 'branch' in data or 'worktree' in data:
            with self._guard(self.deliverables / '.worktree-assignment.lock'):
                return self._change(identifier, generation, change)
        return self._change(identifier, generation, change)

    def _approved_plan(self, identifier, state, required=True):
        try:
            digest = _digest(self._safe(self._path(identifier) / 'plan.md').read_text(encoding='utf-8'))
        except OSError as exc:
            raise StoreError(f'Cannot read plan: {exc}') from exc
        if digest != state.get('planDigest'):
            raise StoreError('Plan changed; new plan digest and explicit approval required')
        if required and (state.get('execution') is None or state.get('approvalExecutionDigest') != state.get('executionDigest')):
            raise StoreError('Execution contract requires explicit replan and approval')
        if required and state.get('approvalDigest') != digest:
            raise StoreError('Exact plan approval required')
        return digest

    def approve(self, identifier, generation, data):
        def change(state):
            if state['stage'] != 'planning':
                raise StoreError('Only planning can be approved')
            digest = self._approved_plan(identifier, state, required=False)
            if data.get('planDigest') != digest:
                raise StoreError('Approval digest must match the exact plan digest')
            execution = normalize_execution(state.get('execution'))
            command_digest = execution_digest(execution)
            if data.get('executionDigest') != command_digest and (execution != normalize_execution() or 'execution' not in state):
                raise StoreError('Approval executionDigest must match exact execution contract')
            validate_dependencies(state.get('dependencies', []))
            state.update(execution=execution, executionDigest=command_digest, approvalExecutionDigest=command_digest, approvalDigest=digest, stage='build', nextStep='Build approved plan')
        return self._change(identifier, generation, change)

    def _verify_identity(self, state):
        worktree = state.get('worktree')
        branch = state.get('branch')
        if not isinstance(worktree, str) or not Path(worktree).is_absolute() or not Path(worktree).is_dir():
            raise StoreError('Checkpoint requires an existing absolute worktree')
        registered = _git(self.root, 'worktree', 'list', '--porcelain', '-z').split('\0')
        if 'worktree ' + str(Path(worktree).resolve()) not in registered:
            raise StoreError('Worktree is not registered to this repository')
        if not branch or _git(worktree, 'symbolic-ref', '--quiet', '--short', 'HEAD') != branch:
            raise StoreError('Worktree branch mismatch')
        for name in ('MERGE_HEAD', 'CHERRY_PICK_HEAD', 'REVERT_HEAD', 'rebase-merge', 'rebase-apply', 'sequencer'):
            if Path(_git(worktree, 'rev-parse', '--path-format=absolute', '--git-path', name)).exists():
                raise StoreError('Unfinished Git operation requires reconciliation')
        if _git(worktree, 'ls-files', '--unmerged'):
            raise StoreError('Git conflicts require reconciliation')
        return worktree

    def _verify_git(self, state, clean=True):
        revision = state.get('revision')
        try:
            validate_revision(revision)
        except ValueError as exc:
            raise StoreError(str(exc)) from exc
        worktree = self._verify_identity(state)
        if _git(worktree, 'rev-parse', 'HEAD') != revision['headSha']:
            raise StoreError('HEAD revision mismatch')
        config = self.config()
        if _git(worktree, 'rev-parse', '--verify', config['base'] + '^{commit}') != revision['baseSha']:
            raise StoreError('Base revision mismatch')
        if _git(worktree, 'merge-base', revision['headSha'], revision['baseSha']) != revision['mergeBaseSha']:
            raise StoreError('Merge-base revision mismatch')
        if clean:
            dirty = _git(worktree, 'status', '--porcelain', '--untracked-files=all')
            if dirty:
                raise StoreError('Dirty worktree is not a verified checkpoint; preserve work and commit before checking')
        return revision

    def report(self, identifier, generation, report):
        def change(state):
            validate_report(report)
            if state['status'] != 'active' or state['stopRequested'] or report['stage'] != state['stage']:
                raise StoreError('Report stage must match active stage')
            self._verify_git(state)
            if report['revision'] != state['revision'] or report['planDigest'] != state['planDigest']:
                raise StoreError('Stale report revision or plan digest')
            if report['purpose'] == 'qa:baseline':
                self._verify_baseline(state, report)
            text = json.dumps(report, sort_keys=True, ensure_ascii=False)
            name = report['purpose'].replace(':', '-') + '-' + _digest(text) + '.json'
            _json_write(self._safe(self._path(identifier) / 'reports' / name), report)
            state['checks'][report['purpose']] = copy.deepcopy(report)
        return self._change(identifier, generation, change)

    def advance(self, identifier, generation):
        def change(state):
            if (self._path(identifier) / 'stop.json').exists():
                state.update(status='paused', nextStep='Resume explicitly after stop')
                return
            if state['status'] != 'active':
                raise StoreError('Cannot advance an inactive deliverable')
            self._verify_git(state)
            stage = state['stage']
            if stage not in ('build', 'qa', 'review', 'publish'):
                raise StoreError('Stage cannot advance')
            needed = required_checks(stage, state['risk'])
            if stage in ('qa', 'review', 'publish'):
                self._verify_baseline(state)
            if stage == 'publish':
                self.validate_publish(identifier)
            for purpose in needed:
                report = state['checks'].get(purpose)
                if not report or not report_passes(report, state['revision'], state['planDigest'], purpose):
                    raise StoreError(f'Missing, blocked, insufficient or stale required check: {purpose}')
            if stage == 'publish':
                results = [o for o in state['operations'].values() if o.get('kind') == 'publish' and o.get('status') == 'complete'
                           and o.get('revision') == state['revision'] and o.get('planDigest') == state['planDigest']]
                if not results:
                    raise StoreError('Confirmed provider publish result required before done')
                state.update(stage='done', status='done', nextStep='Human review and merge; factory never merges')
            else:
                state['stage'] = {'build': 'qa', 'qa': 'review', 'review': 'publish'}[stage]
                state['nextStep'] = 'Run ' + state['stage']
        return self._change(identifier, generation, change)

    def claim(self, identifier, generation):
        if not isinstance(self.owner, str) or not self.owner.strip():
            raise StoreError('Claim requires an identifiable owner token')
        def change(state):
            if state.get('owner'):
                raise StoreError('Already claimed; explicit owner release required even for the same token')
            state['owner'] = self.owner
        return self._change(identifier, generation, change, verify_plan=False)

    def release(self, identifier, generation):
        def change(state):
            if not self.owner or state.get('owner') != self.owner:
                raise StoreError('Only the exact owner can release; no automatic reclaim')
            state['owner'] = None
        return self._change(identifier, generation, change, verify_plan=False)

    def stop(self, identifier):
        path = self._path(identifier)
        # Serialize acknowledgement with resume, never with the runner's long lock.
        with self._guard(path / 'state.lock'):
            state = self.read(identifier)
            _json_write(self._safe(path / 'stop.json'), {'requested': True})
            return dict(state, stopRequested=True)

    def halt(self, identifier, generation, data):
        def change(state):
            if state['stage'] == 'done':
                raise StoreError('Completed deliverable is terminal')
            if data.get('status') not in ('blocked', 'failed', 'paused') or not data.get('detail'):
                raise StoreError('Halt requires status and detail')
            if data.get('invalidate') is True:
                state['checks'] = {}
                state['baseline'] = None
            state.update(status=data['status'], blocker={
                'detail': data['detail'], 'recommendation': data.get('recommendation', 'Return to the interactive orchestrator')},
                nextStep=data.get('recommendation', 'Resolve blocker before resuming'))
        return self._change(identifier, generation, change, verify_plan=False)

    def retry(self, identifier, generation, data=None):
        def change(state):
            stage = state['stage']
            if stage not in ('build', 'qa', 'review'):
                raise StoreError('Only build, qa and review have remediation budgets')
            if state['attempts'][stage] >= 2:
                raise StoreError('Remediation budget exhausted (maximum 2); human decision required')
            target = (data or {}).get('target', stage)
            stages = ('build', 'qa', 'review')
            if target not in stages or stages.index(target) > stages.index(stage):
                raise StoreError('Remediation target must be current or earlier stage')
            state['attempts'][stage] += 1
            if target != stage:
                retain = {prefix + ':' for prefix in stages[:stages.index(target)]}
                state['checks'] = {k: v for k, v in state['checks'].items() if any(k.startswith(p) for p in retain)}
            state.update(stage=target, status='active', blocker=None, nextStep=(data or {}).get('detail', 'Remediate then recheck'))
        return self._change(identifier, generation, change)

    def resume(self, identifier, generation, data=None):
        data = data or {}
        def change(state):
            if state['stage'] == 'done':
                return
            invalidate = True
            try:
                self._approved_plan(identifier, state, required=state['stage'] != 'planning')
                invalidate = False
                if state.get('source') is not None and 'source' not in data:
                    raise StoreError('Fresh external requirement snapshot required before resume')
                if 'source' in data and not source_compatible(state.get('source'), data['source']):
                    invalidate = True
                    raise StoreError('External requirement changed; review requirement and approve a new plan')
                if state.get('worktree'):
                    invalidate = True
                    self._verify_identity(state)
                    if state['revision'] is None:
                        invalidate = False
                if state['revision'] is not None:
                    invalidate = True
                    worktree = state['worktree']
                    if (_git(worktree, 'rev-parse', 'HEAD') != state['revision']['headSha'] or
                            _git(worktree, 'status', '--porcelain', '--untracked-files=all')):
                        state.update(stage='build', checks={}, baseline=None, revision=None,
                                     nextStep='Continue preserved work in Build, then pin a clean checkpoint')
                    else:
                        self._verify_git(state)
                    invalidate = False
                if any(o['status'] in ('pending', 'uncertain') for o in state['operations'].values()):
                    raise StoreError('External operation outcome uncertain; reconcile before resume')
                validate_dependencies(state.get('dependencies', []))
            except (StoreError, ValueError) as exc:
                state.update(status='blocked', blocker={'detail': str(exc), 'recommendation': 'Reconcile drift with the interactive orchestrator; preserve existing work'}, nextStep='Resolve blocker')
                if invalidate:
                    state['checks'] = {}
                    state['baseline'] = None
                return
            # Stop acknowledgement and state change share the state mutex. A new
            # request can still arrive afterwards and will be observed at advance.
            request = self._safe(self._path(identifier) / 'stop.json')
            if request.exists():
                request.unlink()
            if state['stage'] != 'done':
                state.update(status='active', blocker=None, nextStep='Continue ' + state['stage'])
        return self._change(identifier, generation, change, verify_plan=False)

    def operation(self, identifier, generation, data):
        def change(state):
            op_id = data.get('id')
            if not isinstance(op_id, str) or not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.:-]{0,119}', op_id):
                raise StoreError('Stable safe operation id required')
            status = data.get('status')
            if status not in ('pending', 'complete', 'uncertain'):
                raise StoreError('Operation status must be pending, complete or uncertain')
            previous = state['operations'].get(op_id)
            if status == 'pending':
                if (self._path(identifier) / 'stop.json').exists() or state['status'] != 'active':
                    raise StoreError('Stop or inactive state forbids launching external operations')
                if previous:
                    raise StoreError('Operation already pending/completed: reconcile result, never resend blindly')
                if not isinstance(data.get('kind'), str) or not data['kind'] or not isinstance(data.get('request', {}), dict):
                    raise StoreError('Operation kind and request object required')
                if data['kind'] in ('publish', 'pr', 'pr-link'):
                    request = data.get('request', {})
                    expected = {'planDigest': state['planDigest'], 'executionDigest': state.get('executionDigest'),
                                'publication': state.get('execution', {}).get('publication')}
                    if any(request.get(k) != v for k, v in expected.items()):
                        raise StoreError('Publication request differs from the approved execution contract')
                    if data['kind'] == 'pr-link' and expected['publication'].get('trackerBacklink') is not True:
                        raise StoreError('Tracker backlink is not approved')
                if data['kind'] == 'publish':
                    self.validate_publish(identifier)
                state['operations'][op_id] = dict(copy.deepcopy(data), revision=copy.deepcopy(state['revision']), planDigest=state['planDigest'])
            else:
                if not previous:
                    raise StoreError('Persist pending operation before recording result')
                if previous['status'] == 'complete':
                    if status == 'complete' and previous.get('result') == data.get('result'):
                        return
                    raise StoreError('Completed operation is immutable')
                if status == 'complete' and not isinstance(data.get('result'), dict):
                    raise StoreError('Confirmed operation result object required')
                if status == 'complete' and previous['kind'] == 'publish':
                    result = data['result']
                    head = previous['revision']['headSha']
                    pr = result.get('pr')
                    identity = result.get('url') or result.get('id') or (isinstance(pr, dict) and (pr.get('id') or pr.get('url')))
                    if result.get('remoteHeadSha') != head or result.get('prHeadSha') != head or not identity:
                        raise StoreError('Publish result must confirm exact remote and PR head plus identity')
                previous.update(status=status)
                if 'result' in data:
                    previous['result'] = copy.deepcopy(data['result'])
        # Reconciliation remains possible after drift, while pending launches
        # still require the approved plan and validated publish gates.
        return self._change(identifier, generation, change, verify_plan=data.get('status') == 'pending')

    def validate_publish(self, identifier):
        state = self.read(identifier)
        if state['stage'] != 'publish' or state['status'] != 'active':
            raise StoreError('Active publish stage required')
        if state.get('owner') and state['owner'] != self.owner:
            raise StoreError('Publish owner mismatch')
        if (self._path(identifier) / 'stop.json').exists():
            raise StoreError('Stop requested; do not publish')
        self._approved_plan(identifier, state)
        self._verify_git(state)
        self._verify_baseline(state)
        for stage in ('qa', 'review'):
            for purpose in required_checks(stage, state['risk']):
                if not report_passes(state['checks'].get(purpose, {}), state['revision'], state['planDigest'], purpose):
                    raise StoreError('Missing publish gate: ' + purpose)
        return state

    def replan(self, identifier, generation, data):
        def change(state):
            if state['stage'] == 'done':
                raise StoreError('Completed deliverable is terminal')
            plan = data.get('plan')
            if not isinstance(plan, str) or not plan.strip():
                raise StoreError('Explicit nonempty revised plan required')
            if any(o['status'] in ('pending', 'uncertain') for o in state['operations'].values()):
                raise StoreError('Reconcile uncertain operations before changing plan')
            execution = normalize_execution(data.get('execution'))
            risk = normalize_risk(data.get('risk', state['risk']))
            _atomic(self._safe(self._path(identifier) / 'plan.md'), plan)
            state.update(stage='planning', status='active', planDigest=_digest(plan), approvalDigest=None,
                         execution=execution, executionDigest=execution_digest(execution), approvalExecutionDigest=None, baseline=None,
                         risk=risk, checks={}, blocker=None, nextStep='Approve the revised plan')
            if 'source' in data:
                state['source'] = copy.deepcopy(data['source'])
            if 'dependencies' in data:
                state['dependencies'] = copy.deepcopy(data['dependencies'])
        return self._change(identifier, generation, change, verify_plan=False)

    def _current(self, identifier, generation):
        state = self.read(identifier)
        if generation != state['generation']:
            raise StoreError('Stale generation')
        if state.get('owner') and state['owner'] != self.owner:
            raise StoreError('Deliverable claimed by another owner')
        if state['status'] != 'active' or state['stopRequested']:
            raise StoreError('Active unstopped deliverable required')
        self._approved_plan(identifier, state)
        return state

    def _assigned_elsewhere(self, identifier, branch, worktree):
        path = Path(worktree).resolve()
        return any(other['id'] != identifier and (
            other.get('branch') == branch or
            (other.get('worktree') and Path(other['worktree']).resolve() == path))
            for other in self.list())

    def _reusable_worktree(self, identifier, path):
        worktree = _git(Path(path).resolve(), 'rev-parse', '--show-toplevel')
        worktree = str(Path(worktree).resolve())
        registered = _git(self.root, 'worktree', 'list', '--porcelain', '-z').split('\0')
        if 'worktree ' + worktree not in registered:
            raise StoreError('Current worktree belongs to another repository or is not registered')
        branch = _git(worktree, 'rev-parse', '--abbrev-ref', 'HEAD')
        if (Path(worktree) == self.root or branch == 'HEAD'
                or branch == self.config()['base'].removeprefix('refs/heads/')
                or _git(worktree, 'status', '--porcelain', '--untracked-files=all')
                or self._assigned_elsewhere(identifier, branch, worktree)):
            return None
        try:
            self._verify_identity({'branch': branch, 'worktree': worktree})
        except StoreError:
            # Leave unfinished Git operations alone; use an isolated new tree.
            return None
        return branch, worktree

    def start(self, identifier, generation, data):
        if set(data) - {'branch', 'worktree', 'currentWorktree'}:
            raise StoreError('Start accepts only branch, worktree or currentWorktree')
        if any(not isinstance(value, str) or not value for value in data.values()):
            raise StoreError('Start paths and branch must be nonempty strings')
        if 'currentWorktree' in data and ('branch' in data or 'worktree' in data):
            raise StoreError('currentWorktree cannot be combined with branch/worktree creation overrides')
        # All initial assignment paths share this lock, before the state lock.
        with self._guard(self.deliverables / '.worktree-assignment.lock'):
            state = self._current(identifier, generation)
            branch = data.get('branch', state.get('branch') or 'factory/' + identifier)
            worktree = str(Path(data.get('worktree', state.get('worktree') or self.directory / 'worktrees' / identifier)).resolve())
            if state.get('branch') or state.get('worktree'):
                if state['branch'] != branch or state['worktree'] != worktree:
                    raise StoreError('Start cannot rebind existing identity')
                self._verify_identity(state)
                return state
            if state['stage'] != 'build':
                raise StoreError('Start requires Build')
            reuse = None
            if 'branch' not in data and 'worktree' not in data:
                reuse = self._reusable_worktree(identifier, data.get('currentWorktree', self.repo))
            if reuse:
                branch, worktree = reuse
            else:
                _git(self.root, 'check-ref-format', '--branch', branch)
                if Path(worktree).exists():
                    raise StoreError('Worktree path exists; reconcile partial start explicitly')
            if self._assigned_elsewhere(identifier, branch, worktree):
                raise StoreError('Branch or worktree already assigned to another deliverable')
            base = _git(self.root, 'rev-parse', '--verify', self.config()['base'] + '^{commit}')
            def change(current):
                if current['stopRequested']:
                    raise StoreError('Stop requested')
                if current.get('branch') or current.get('worktree'):
                    raise StoreError('Identity already assigned')
                if reuse:
                    if self._reusable_worktree(identifier, worktree) != reuse:
                        raise StoreError('Current worktree changed during assignment; inspect before retry')
                else:
                    if _git(self.root, 'rev-parse', self.config()['base'] + '^{commit}') != base:
                        raise StoreError('Base changed during start')
                    _git(self.root, 'worktree', 'add', '-b', branch, worktree, base)
                current.update(branch=branch, worktree=worktree, worktreeMode='reused' if reuse else 'created',
                               nextStep='Prepare Build in ' + ('reused' if reuse else 'new') + ' worktree, then pin')
            return self._change(identifier, generation, change)

    def pin(self, identifier, generation, data):
        if set(data) - {'restartBuild'} or ('restartBuild' in data and type(data['restartBuild']) is not bool):
            raise StoreError('Pin accepts only boolean restartBuild; revisions are computed')
        state = self._current(identifier, generation)
        worktree = self._verify_identity(state)
        from factory_external import _verify_origin, _remote_head
        _verify_origin(self, state)
        head = _git(worktree, 'rev-parse', 'HEAD')
        base = _git(worktree, 'rev-parse', '--verify', self.config()['base'] + '^{commit}')
        if _remote_head({**state, 'branch': self.config()['base']}) != base:
            raise StoreError('Remote target base changed; reconcile before pin')
        remote = _remote_head(state) or None
        initial = state.get('initialRemoteHeadSha', state['revision']['remoteHeadSha'] if state.get('revision') else remote)
        if not recognized_remote(dict(state, initialRemoteHeadSha=initial), remote):
            raise StoreError('Remote branch changed since initial observation')
        revision = dict(headSha=head, baseSha=base, mergeBaseSha=_git(worktree, 'merge-base', head, base), remoteHeadSha=initial)
        def change(current):
            if current['stopRequested']:
                raise StoreError('Stop requested')
            _verify_origin(self, current)  # Local URL validation only, never network.
            self._verify_git(dict(current, revision=revision))
            changed = current['revision'] != revision
            if changed or data.get('restartBuild'):
                if current['stage'] == 'build' or data.get('restartBuild'):
                    current.update(stage='build', checks={})
                else:
                    current.update(stage='qa', checks={k: v for k, v in current['checks'].items() if k.startswith('build:')})
                current['baseline'] = None
            current.update(revision=revision, initialRemoteHeadSha=initial)
        return self._change(identifier, generation, change)

    def _verify_baseline(self, state, report=None):
        baseline = state.get('baseline')
        if (not baseline or baseline.get('status') != 'complete' or not baseline.get('commands')
                or baseline.get('planDigest') != state['planDigest'] or baseline.get('revision') != state['revision']
                or baseline.get('executionDigest') != state.get('executionDigest')
                or state.get('approvalExecutionDigest') != state.get('executionDigest')
                or any(c.get('exitCode') != 0 or c.get('outcome') != 'complete' for c in baseline['commands'])):
            raise StoreError('qa:baseline requires successful persisted approved runner evidence')
        if report is not None and report != baseline.get('report'):
            raise StoreError('qa:baseline must be the exact persisted runner report')

    def baseline(self, identifier, generation, data=None):
        if data:
            raise StoreError('Baseline runs only approved commands; no command overrides')
        from factory_commands import run_baseline
        return run_baseline(self, identifier, generation)

    def conclude(self, identifier, generation, data):
        def change(state):
            if state['stopRequested'] or state['status'] != 'active':
                raise StoreError('Active unstopped stage required')
            stage = state['stage']
            if stage not in ('build', 'qa', 'review') or data.get('stage') != stage:
                raise StoreError('Conclude stage mismatch')
            self._verify_git(state)
            if data.get('planDigest') != state['planDigest'] or data.get('revision') != state['revision']:
                raise StoreError('Stale conclude identity')
            if stage == 'review':
                self._verify_baseline(state)
            reports = data.get('reports')
            if not isinstance(reports, list):
                raise StoreError('Complete report bundle required')
            reports = copy.deepcopy(reports)
            if stage == 'qa' and not any(isinstance(r, dict) and r.get('purpose') == 'qa:baseline' for r in reports):
                self._verify_baseline(state)
                reports.append(copy.deepcopy(state['baseline']['report']))
            for report in reports:
                validate_report(report)
            needed = required_checks(stage, state['risk'])
            if len(reports) != len(needed) or {r.get('purpose') for r in reports if isinstance(r, dict)} != set(needed):
                raise StoreError('Exactly the required independent reports are required')
            for report in reports:
                validate_report(report)
                if report['stage'] != stage or report['revision'] != state['revision'] or report['planDigest'] != state['planDigest']:
                    raise StoreError('Stale report identity')
                if report['purpose'] == 'qa:baseline':
                    self._verify_baseline(state, report)
            decision = decide(stage, reports)
            if decision['outcome'] == 'pass' and any(not report_passes(r, state['revision'], state['planDigest'], r['purpose']) for r in reports):
                decision.update(outcome='blocked', target=stage, reason='Insufficient evidence')
            if decision['outcome'] == 'remediate' and state['attempts'][stage] >= 2:
                decision.update(outcome='blocked', target=stage, reason='Remediation budget exhausted; human decision required')
            state['checks'].update({r['purpose']: copy.deepcopy(r) for r in reports})
            state.setdefault('history', []).append(dict(stage=stage, revision=copy.deepcopy(state['revision']),
                planDigest=state['planDigest'], reports=copy.deepcopy(reports), decision=copy.deepcopy(decision)))
            state['decision'] = decision
            if decision['outcome'] == 'blocked':
                state.update(status='blocked', blocker={'detail': decision['reason'], 'recommendation': 'Clarify evidence or obtain a human decision'}, nextStep='Resolve blocker')
            elif decision['outcome'] == 'remediate':
                state['attempts'][stage] += 1
                target = decision['target']
                retain = ('build:',) if target == 'qa' else ()
                state['checks'] = {k: v for k, v in state['checks'].items() if k.startswith(retain)}
                state.update(stage=target, baseline=None, nextStep='Remediate then pin and recheck')
            else:
                state.update(stage=decision['target'], blocker=None, nextStep='Run ' + decision['target'])
        return self._change(identifier, generation, change)
