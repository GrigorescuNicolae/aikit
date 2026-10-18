"""Runner and deterministic stage decisions at the public store seam."""
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_factory_store as fixtures
from test_factory_store import git
from factory_store import StoreError


class CommandTests(unittest.TestCase):
    setUp = fixtures.StoreTests.setUp
    create = fixtures.StoreTests.create
    approved_checkpoint = fixtures.StoreTests.approved_checkpoint
    revision = fixtures.StoreTests.revision
    evidence = fixtures.StoreTests.evidence
    stage_reports = fixtures.StoreTests.stage_reports
    complete = fixtures.StoreTests.complete
    publishing = fixtures.StoreTests.publishing
    def test_conclude_is_atomic_and_routes_code_before_verification(self):
        state = self.approved_checkpoint()
        reports = [self.evidence(state, p) for p in ('review:independent',)]
        payload = dict(stage='build', planDigest=state['planDigest'], revision=state['revision'], reports=reports)
        reports[0]['revision'] = dict(state['revision'], headSha='0' * 40)
        with self.assertRaises(StoreError):
            self.store.conclude('demo', state['generation'], payload)
        self.assertEqual(self.store.read('demo'), state)
        reports[0]['revision'] = state['revision']
        reports[0]['findings'] = [dict(category='Verification', blocking=True, detail='missing test')]
        reports[0]['findings'].append(dict(category='Code', blocking=True, detail='incorrect result'))
        state = self.store.conclude('demo', state['generation'], payload)
        self.assertEqual(state['decision']['target'], 'build')
        self.assertEqual(state['attempts']['build'], 1)
        self.assertEqual(len(state['history'][-1]['reports']), 1)

    def test_runner_persists_real_baseline_and_rejects_fabricated_report(self):
        state = self.create()
        execution = dict(commands=[dict(argv=[sys.executable, '-c', 'print("verified")'], cwd='.', timeout=5)],
                         publication=dict(trackerBacklink=False))
        state = self.store.replan('demo', state['generation'], dict(plan='# Run tests', criteria=state['criteria'], execution=execution))
        state = self.store.approve('demo', state['generation'], dict(planDigest=state['planDigest'], executionDigest=state['executionDigest']))
        state = self.store.begin('demo', state['generation'], {'command': 'build', 'preparerId': 'builder'})
        git(self.repo, 'checkout', '-qb', 'factory/demo')
        state = self.store.checkpoint('demo', state['generation'], dict(worktree=str(self.repo), branch='factory/demo', revision=self.revision()))
        with self.assertRaises(StoreError):
            self.store.report('demo', state['generation'], self.evidence(state, 'baseline:commands', commands=[dict(command='invented', exitCode=0)]))
        state = self.store.baseline('demo', state['generation'], {})
        self.assertEqual(state['baseline']['commands'][0]['exitCode'], 0)
        self.assertIn('verified', Path(state['baseline']['commands'][0]['stdout']).read_text())
        self.assertEqual(state['checks']['baseline:commands']['revision'], state['revision'])
        state = self.complete(state)
        self.assertEqual((state['stage'], state['status']), ('build', 'ready'))

    def qa(self, argv, timeout=5, cwd='.'):
        execution = dict(commands=[dict(argv=argv, cwd=cwd, timeout=timeout)], publication=dict(trackerBacklink=False))
        state = self.store.create(dict(id='demo', plan='# Executable tests', criteria=[{'id': 'result', 'description': 'Verified result'}], execution=execution,
            risk=dict(level='low', reasons=['Tests only'], effects=['tests'])))
        state = self.store.approve('demo', state['generation'], dict(planDigest=state['planDigest'], executionDigest=state['executionDigest']))
        state = self.store.begin('demo', state['generation'], {'command': 'build', 'preparerId': 'builder'})
        git(self.repo, 'checkout', '-qb', 'factory/demo')
        state = self.store.checkpoint('demo', state['generation'], dict(worktree=str(self.repo), branch='factory/demo', revision=self.revision()))
        return state

    def test_runner_nonzero_timeout_and_dirty_output_never_pass(self):
        state = self.qa([sys.executable, '-c', 'import time;time.sleep(2)'], timeout=.1)
        state = self.store.baseline('demo', state['generation'])
        self.assertEqual(state['status'], 'blocked')
        self.assertEqual(state['baseline']['commands'][0]['outcome'], 'timeout')
        self.assertNotIn('baseline:commands', state['checks'])
        state = self.store.replan('demo', state['generation'], dict(plan='# Nonzero', criteria=state['criteria'], execution=dict(
            commands=[dict(argv=[sys.executable, '-c', 'raise SystemExit(3)'], cwd='.', timeout=5)], publication=dict(trackerBacklink=False))))
        state = self.store.approve('demo', state['generation'], dict(planDigest=state['planDigest'], executionDigest=state['executionDigest']))
        state = self.store.begin('demo', state['generation'], {'command': 'build', 'preparerId': 'builder'})
        state = self.store.baseline('demo', state['generation'])
        self.assertEqual(state['baseline']['commands'][0]['exitCode'], 3)
        self.assertNotIn('baseline:commands', state['checks'])

    def test_runner_stop_is_bounded_and_does_not_hold_state_mutex(self):
        import concurrent.futures
        import time
        marker = Path(self.tmp.name) / 'started'
        state = self.qa([sys.executable, '-c', 'import pathlib,sys,time;pathlib.Path(sys.argv[1]).write_text("ready");time.sleep(10)', str(marker)])
        started = time.monotonic()
        with concurrent.futures.ThreadPoolExecutor() as pool:
            future = pool.submit(self.store.baseline, 'demo', state['generation'])
            deadline = time.monotonic() + 3
            while not marker.exists() and time.monotonic() < deadline:
                time.sleep(.01)
            self.assertTrue(marker.exists())
            self.store.stop('demo')
            result = future.result(timeout=3)
        self.assertLess(time.monotonic() - started, 4)
        self.assertEqual(result['status'], 'paused')
        self.assertEqual(result['baseline']['commands'][0]['outcome'], 'stopped')
        self.assertNotIn('baseline:commands', result['checks'])

    def test_runner_revision_drift_and_cas_preserve_logs_not_green_evidence(self):
        state = self.qa([sys.executable, '-c', 'from pathlib import Path;Path("code").write_text("generated")'])
        with self.assertRaisesRegex(StoreError, 'Dirty'):
            self.store.baseline('demo', state['generation'])
        self.assertEqual(self.store.read('demo'), state)
        self.assertTrue(list((self.store._path('demo') / 'commands').glob('run-*/result.json')))
        self.assertEqual((self.repo / 'code').read_text(), 'generated')

    def test_empty_contract_and_changed_execution_need_approval(self):
        state = self.approved_checkpoint()
        state = self.store.replan('demo', state['generation'], dict(plan='# Empty', criteria=state['criteria']))
        state = self.store.approve('demo', state['generation'], dict(planDigest=state['planDigest']))
        state = self.store.begin('demo', state['generation'], {'command': 'build', 'preparerId': 'builder'})
        with self.assertRaisesRegex(StoreError, 'empty|No approved'):
            self.store.baseline('demo', state['generation'])
        with self.assertRaises(StoreError):
            self.store.report('demo', state['generation'], self.evidence(state, 'baseline:commands', commands=[dict(command='true', exitCode=0)]))

    def test_conclude_persists_insufficient_without_budget_and_code_routes_same_activity(self):
        state = self.approved_checkpoint()
        report = self.evidence(state, confidence=69)
        state = self.store.conclude('demo', state['generation'], dict(stage='build', planDigest=state['planDigest'], revision=state['revision'], reports=[report]))
        self.assertEqual(state['status'], 'blocked')
        self.assertEqual(state['attempts']['build'], 0)
        self.assertEqual(len(state['checks']), 1)
        state = self.store.resume('demo', state['generation'])
        report = self.evidence(state)
        report['findings'] = [dict(category='Code', blocking=True, detail='Fix implementation')]
        state = self.store.conclude('demo', state['generation'], dict(stage='build', planDigest=state['planDigest'], revision=state['revision'], reports=[report]))
        self.assertEqual(state['stage'], 'build')
        self.assertEqual(state['attempts'], dict(build=1, qa=0, review=0))
        self.assertEqual(len(state['history']), 2)


    def test_start_pin_are_deterministic_and_no_existing_resources_are_adopted(self):
        from unittest.mock import patch
        remote = Path(self.tmp.name) / 'remote.git'
        git(self.repo, 'clone', '--bare', '-q', str(self.repo), str(remote))
        git(self.repo, 'remote', 'add', 'origin', str(remote))
        state = self.create()
        state = self.store.approve('demo', state['generation'], dict(planDigest=state['planDigest']))
        state = self.store.begin('demo', state['generation'], {'command': 'build', 'preparerId': 'builder'})
        state = self.store.start('demo', state['generation'], {})
        self.assertEqual(self.store.start('demo', state['generation'], {}), state)
        with patch('factory_external._verify_origin'):
            state = self.store.pin('demo', state['generation'], {})
            self.assertEqual(state['revision']['headSha'], git(state['worktree'], 'rev-parse', 'HEAD'))
            self.assertIsNone(state['revision']['remoteHeadSha'])
            pinned = self.store.pin('demo', state['generation'], {})
            self.assertEqual(pinned['revision'], state['revision'])
        with self.assertRaises(StoreError):
            self.store.checkpoint('demo', pinned['generation'], dict(branch='main', worktree=str(self.repo), revision=pinned['revision']))
        partial = self.create('partial')
        partial = self.store.approve('partial', partial['generation'], dict(planDigest=partial['planDigest']))
        partial = self.store.begin('partial', partial['generation'], {'command': 'build', 'preparerId': 'builder'})
        git(self.repo, 'branch', 'factory/partial')
        with self.assertRaises(StoreError):
            self.store.start('partial', partial['generation'], {})
        self.assertEqual(self.store.read('partial'), partial)

    def test_start_repeats_recorded_custom_identity_and_pin_normalizes_legacy_empty_remote(self):
        from unittest.mock import patch
        remote = Path(self.tmp.name) / 'origin.git'
        git(self.repo, 'clone', '--bare', '-q', str(self.repo), str(remote))
        git(self.repo, 'remote', 'add', 'origin', str(remote))
        state = self.create()
        state = self.store.approve('demo', state['generation'], dict(planDigest=state['planDigest']))
        state = self.store.begin('demo', state['generation'], {'command': 'build', 'preparerId': 'builder'})
        state = self.store.start('demo', state['generation'], dict(branch='custom', worktree=str(Path(self.tmp.name) / 'custom')))
        self.assertEqual(self.store.start('demo', state['generation'], {}), state)
        sha = git(state['worktree'], 'rev-parse', 'HEAD')
        state = self.store.checkpoint('demo', state['generation'], dict(revision=dict(headSha=sha, baseSha=sha, mergeBaseSha=sha, remoteHeadSha='')))
        with patch('factory_external._verify_origin'):
            state = self.store.pin('demo', state['generation'], {})
        self.assertIn(state['revision']['remoteHeadSha'], ('', None))

    def test_cli_sigterm_terminates_active_command_and_persists_failure(self):
        import json
        import subprocess
        import time
        marker = Path(self.tmp.name) / 'active'
        state = self.qa([sys.executable, '-c', 'import pathlib,sys,time;pathlib.Path(sys.argv[1]).write_text("ready");time.sleep(20)', str(marker)])
        cli = Path(__file__).resolve().parents[1] / 'plugins/factory/bin/factory'
        process = subprocess.Popen([str(cli), '--repo', str(self.repo), 'baseline', 'demo', '--generation', str(state['generation'])], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            deadline = time.monotonic() + 3
            while not marker.exists() and time.monotonic() < deadline:
                time.sleep(.01)
            self.assertTrue(marker.exists())
            process.terminate()
            out, err = process.communicate(timeout=3)
            self.assertEqual(process.returncode, 0, out + err)
            result = json.loads(out)
            self.assertEqual(result['baseline']['commands'][0]['outcome'], 'interrupted')
            self.assertNotIn('baseline:commands', result['checks'])
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()

    def test_malformed_report_bundle_and_checkpoint_raise_without_partial_state(self):
        state = self.approved_checkpoint()
        reports = [self.evidence(state, p) for p in ('review:independent',)]
        reports[0]['purpose'] = []
        with self.assertRaises(StoreError):
            self.store.conclude('demo', state['generation'], dict(stage='build', planDigest=state['planDigest'], revision=state['revision'], reports=reports))
        with self.assertRaises(StoreError):
            self.store.checkpoint('demo', state['generation'], dict(revision={}))
        self.assertEqual(self.store.read('demo'), state)

    def test_runner_argv_and_cwd_are_exact_not_shell_expanded(self):
        sub = self.repo / 'sub'
        sub.mkdir()
        (sub / 'tracked').write_text('fixture')
        git(self.repo, 'add', 'sub')
        git(self.repo, 'commit', '-qm', 'subdir')
        argv = [sys.executable, '-c', 'import os,sys;print(os.getcwd());print(sys.argv[1])', '$(touch no-shell)']
        state = self.qa(argv, cwd='sub')
        state = self.store.baseline('demo', state['generation'])
        result = state['baseline']['commands'][0]
        self.assertEqual(result['argv'], argv)
        self.assertEqual(Path(result['stdout']).read_text().splitlines(), [str(sub), '$(touch no-shell)'])
        self.assertFalse((sub / 'no-shell').exists())

    def test_runner_generation_change_kills_command_and_rejects_state_commit(self):
        import concurrent.futures
        import time
        marker = Path(self.tmp.name) / 'started-cas'
        state = self.qa([sys.executable, '-c', 'import pathlib,sys,time;pathlib.Path(sys.argv[1]).write_text("ready");time.sleep(10)', str(marker)])
        with concurrent.futures.ThreadPoolExecutor() as pool:
            future = pool.submit(self.store.baseline, 'demo', state['generation'])
            deadline = time.monotonic() + 3
            while not marker.exists() and time.monotonic() < deadline:
                time.sleep(.01)
            self.assertTrue(marker.exists())
            updated = self.store.checkpoint('demo', state['generation'], dict(complexity='medium'))
            with self.assertRaisesRegex(StoreError, 'generation'):
                future.result(timeout=3)
        self.assertEqual(self.store.read('demo'), updated)
        self.assertNotIn('baseline:commands', updated['checks'])

    def test_legacy_active_requires_explicit_adoption_and_done_stays_read_only(self):
        import json
        state = self.approved_checkpoint()
        state.update(version=1, checks={})
        path = self.store._path('demo') / 'state.json'
        path.write_text(json.dumps(state))
        self.assertEqual(self.store.read('demo')['version'], 1)
        with self.assertRaisesRegex(StoreError, 'read-only'):
            self.store.resume('demo', state['generation'])
        adopted = self.store.adopt('demo', state['generation'], dict(plan='# Manual scope', criteria=state['criteria']))
        self.assertEqual((adopted['version'], adopted['stage']), (2, 'planning'))
        self.assertIsNone(adopted['approvalDigest'])
        self.assertEqual(adopted['worktree'], state['worktree'])
        state.update(stage='done', status='done')
        path.write_text(json.dumps(state))
        self.assertEqual(self.store.read('demo')['stage'], 'done')
        with self.assertRaisesRegex(StoreError, 'read-only|terminal'):
            self.store.adopt('demo', state['generation'], dict(plan='# Do not rebuild', criteria=state['criteria']))


    def test_conclude_exhaustion_persists_block_without_third_budget_debit(self):
        state = self.approved_checkpoint()
        for attempt in range(3):
            reports = [self.evidence(state, p) for p in ('review:independent',)]
            reports[0]['findings'] = [dict(category='Verification', blocking=True, detail='Add regression')]
            state = self.store.conclude('demo', state['generation'], dict(stage='build', planDigest=state['planDigest'], revision=state['revision'], reports=reports))
            self.assertEqual(state['attempts']['build'], min(attempt + 1, 2))
        self.assertEqual(state['status'], 'blocked')
        self.assertEqual(len(state['history']), 3)
        self.assertIn('exhausted', state['decision']['reason'])

    def test_pin_recognizes_own_completed_prior_push_after_unpinned_commit(self):
        from unittest.mock import patch
        remote = Path(self.tmp.name) / 'published.git'
        git(self.repo, 'clone', '--bare', '-q', str(self.repo), str(remote))
        git(self.repo, 'remote', 'add', 'origin', str(remote))
        state = self.approved_checkpoint()
        first = state['revision']['headSha']
        git(self.repo, 'push', '-q', 'origin', first + ':refs/heads/factory/demo')
        state = self.store.operation('demo', state['generation'], dict(id='publish-' + first + '-push', kind='push',
            status='pending', request=dict(branch=state['branch'], head=first)))
        state = self.store.operation('demo', state['generation'], dict(id='publish-' + first + '-push', status='complete', result=dict(remoteHeadSha=first)))
        (self.repo / 'code').write_text('next checkpoint')
        git(self.repo, 'add', 'code')
        git(self.repo, 'commit', '-qm', 'continue after push')
        state = self.store.resume('demo', state['generation'])
        self.assertIsNone(state['revision'])
        with patch('factory_external._verify_origin'):
            state = self.store.pin('demo', state['generation'], {})
        self.assertEqual(state['revision']['headSha'], git(self.repo, 'rev-parse', 'HEAD'))
        self.assertIsNone(state['revision']['remoteHeadSha'])
        # An unrecorded remote advance is not implicitly adopted as our own push.
        git(self.repo, 'push', '-q', 'origin', state['revision']['headSha'] + ':refs/heads/factory/demo')
        with patch('factory_external._verify_origin'), self.assertRaisesRegex(StoreError, 'Remote branch changed'):
            self.store.pin('demo', state['generation'], {})
