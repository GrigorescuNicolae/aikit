"""Execute only approved argv, outside state.lock; commands are not a sandbox."""
from __future__ import annotations
import copy
from contextlib import contextmanager
import json
import os
from pathlib import Path
import signal
import subprocess
import tempfile
import threading
import time

from factory_core import execution_digest
from factory_store import StoreError


def _terminate(process):
    # A stopped command may have children; bound cleanup for the entire session.
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    try:
        process.wait(timeout=0.5)
    except subprocess.TimeoutExpired:
        pass
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    process.wait()


@contextmanager
def _interruptions():
    if threading.current_thread() is not threading.main_thread():
        yield
        return
    previous = signal.getsignal(signal.SIGTERM)
    def interrupt(signum, frame):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, interrupt)
    try:
        yield
    finally:
        signal.signal(signal.SIGTERM, previous)


def run_baseline(store, identifier, generation):
    with store.lock(identifier), _interruptions():
        state = store._current(identifier, generation)
        if state['stage'] not in ('build', 'qa'):
            raise StoreError('Explicit Build or QA required for baseline')
        store._verify_git(state)
        execution = state['execution']
        if execution_digest(execution) != state['approvalExecutionDigest']:
            raise StoreError('Approved command digest mismatch')
        if not execution['commands']:
            raise StoreError('No approved commands; empty baseline cannot pass')
        root = Path(state['worktree']).resolve()
        directories = []
        for command in execution['commands']:
            cwd = (root / command['cwd']).resolve()
            if not cwd.is_relative_to(root) or not cwd.is_dir():
                raise StoreError('Approved cwd escapes worktree or is not a directory')
            directories.append(cwd)
        logs = store._safe(store._path(identifier) / 'commands')
        logs.mkdir(exist_ok=True)
        run = Path(tempfile.mkdtemp(prefix='run-', dir=logs))
        results = []
        interrupted = False
        for index, (command, cwd) in enumerate(zip(execution['commands'], directories)):
            current = store.read(identifier)
            if (current['stopRequested'] or current['generation'] != generation or current.get('owner') != state.get('owner')):
                interrupted = True
                break
            try:
                store._verify_git(state)
            except StoreError:
                interrupted = True
                break
            if not cwd.resolve().is_relative_to(root) or not cwd.is_dir():
                interrupted = True
                break
            stdout, stderr = run / f'{index}.stdout', run / f'{index}.stderr'
            started = time.monotonic()
            outcome, code = 'complete', None
            process = None
            with stdout.open('wb') as out, stderr.open('wb') as err:
                try:
                    process = subprocess.Popen(command['argv'], cwd=cwd, stdout=out, stderr=err, start_new_session=True)
                    while process.poll() is None:
                        current = store.read(identifier)
                        if current['stopRequested'] or current['generation'] != generation or current.get('owner') != state.get('owner'):
                            outcome = 'stopped'
                            _terminate(process)
                            break
                        if time.monotonic() - started >= command['timeout']:
                            outcome = 'timeout'
                            _terminate(process)
                            break
                        time.sleep(0.05)
                    code = process.wait()
                except OSError as exc:
                    outcome = 'launch-error'
                    err.write(str(exc).encode())
                except KeyboardInterrupt:
                    outcome = 'interrupted'
                    if process is not None:
                        _terminate(process)
                        code = process.returncode
                except BaseException:
                    if process is not None:
                        _terminate(process)
                    raise
            results.append(dict(argv=copy.deepcopy(command['argv']), cwd=command['cwd'], timeout=command['timeout'],
                command=json.dumps(command['argv']), exitCode=code, duration=time.monotonic() - started,
                outcome=outcome, stdout=str(stdout), stderr=str(stderr)))
            if outcome != 'complete' or code != 0:
                break
        record = dict(planDigest=state['planDigest'], executionDigest=state['executionDigest'],
                      revision=copy.deepcopy(state['revision']), commands=results, status='failed')
        success = not interrupted and len(results) == len(execution['commands']) and all(r['outcome'] == 'complete' and r['exitCode'] == 0 for r in results)
        # Preserve command results even if CAS or revision revalidation rejects them.
        from factory_store import _json_write
        _json_write(run / 'result.json', record)
        def finish(current):
            store._verify_git(current)
            current['completion'] = None
            if current['stage'] != state['stage'] or current['planDigest'] != state['planDigest'] or current['revision'] != state['revision'] or current['executionDigest'] != state['executionDigest']:
                raise StoreError('Baseline identity changed while commands ran')
            if current['stopRequested']:
                current.update(status='paused', baseline=record, nextStep='Resume explicitly after stop')
                current['checks'].pop('baseline:commands', None)
                return
            if success:
                record['status'] = 'complete'
                report = dict(stage=state['stage'], executionDigest=state['executionDigest'], purpose='baseline:commands', status='complete', findings=[], planDigest=state['planDigest'],
                              revision=copy.deepcopy(state['revision']), commands=copy.deepcopy(results))
                record['report'] = report
                current['checks']['baseline:commands'] = report
            else:
                current['checks'].pop('baseline:commands', None)
                current.update(status='blocked', blocker={'detail': 'Approved baseline command failed or timed out',
                    'recommendation': 'Inspect local command logs and remediate'}, nextStep='Inspect baseline logs')
            current['baseline'] = copy.deepcopy(record)
        result = store._change(identifier, generation, finish)
        _json_write(run / 'result.json', record)
        return result
