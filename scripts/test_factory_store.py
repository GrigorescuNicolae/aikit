"""Offline integration tests at the public durable-store seam."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'plugins/factory/lib'))
from factory_store import FactoryStore, StoreError


def git(repo, *args):
    return subprocess.check_output(['git', '-C', str(repo), *args], text=True).strip()


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name) / 'repo'
        self.repo.mkdir()
        git(self.repo, 'init', '-q', '-b', 'main')
        git(self.repo, 'config', 'user.email', 'test@example.test')
        git(self.repo, 'config', 'user.name', 'Test')
        (self.repo / 'code').write_text('initial\n')
        git(self.repo, 'add', '.')
        git(self.repo, 'commit', '-qm', 'initial')
        self.store = FactoryStore(self.repo)
        self.store.init({'version': 2, 'tracker': {'provider': 'github', 'repository': 'org/repo'},
                         'code_host': {'provider': 'github', 'repository': 'org/repo'}, 'base': 'main'})
        git(self.repo, 'add', '.claude/factory/config.json')
        git(self.repo, 'commit', '-qm', 'shared config')

    def create(self, name='demo'):
        return self.store.create({'id': name, 'criteria': [{'id': 'result', 'description': 'Verified result'}], 'plan': '# Outcome\nA verified result\n',
                                  'kind': 'feature', 'complexity': 'small',
                                  'risk': {'level': 'low', 'reason': 'Documentation only', 'effects': ['documentation']}})

    def test_worktree_uses_main_checkout_and_rejects_stale_generation(self):
        state = self.create()
        child = Path(self.tmp.name) / 'child'
        git(self.repo, 'worktree', 'add', '-qb', 'child', str(child))
        other = FactoryStore(child)
        self.assertEqual(other.read('demo'), state)
        updated = other.checkpoint('demo', state['generation'], {'complexity': 'medium'})
        with self.assertRaisesRegex(StoreError, 'generation'):
            self.store.checkpoint('demo', state['generation'], {'complexity': 'large'})
        self.assertEqual(self.store.read('demo')['generation'], updated['generation'])
        self.assertEqual(git(self.repo, 'check-ignore', '.claude/factory/deliverables/demo/state.json'),
                         '.claude/factory/deliverables/demo/state.json')

    def test_approval_binds_plan_and_prevents_unverified_advance(self):
        state = self.create()
        with self.assertRaisesRegex(StoreError, 'digest'):
            self.store.approve('demo', state['generation'], {'planDigest': '0' * 64})
        state = self.store.approve('demo', state['generation'], {'planDigest': state['planDigest']})
        self.assertEqual(state['stage'], 'planning')
        with self.assertRaisesRegex(StoreError, 'obsolete|conclude'):
            self.store.advance('demo', state['generation'])
        path = self.repo / '.claude/factory/deliverables/demo/plan.md'
        path.write_text('Changed scope')
        with self.assertRaisesRegex(StoreError, 'plan|approval'):
            self.store.checkpoint('demo', state['generation'], {'complexity': 'large'})

    def revision(self):
        sha = git(self.repo, 'rev-parse', 'HEAD')
        return {'headSha': sha, 'baseSha': sha, 'mergeBaseSha': sha, 'remoteHeadSha': None}

    def approved_checkpoint(self):
        git(self.repo, 'checkout', '-qb', 'factory/demo')
        state = self.create()
        state = self.store.replan('demo', state['generation'], {'plan': '# Verified result', 'criteria': state['criteria'], 'execution': {
            'commands': [{'argv': [sys.executable, '-c', 'print("baseline")'], 'cwd': '.', 'timeout': 5}],
            'publication': {'trackerBacklink': False}}})
        state = self.store.approve('demo', state['generation'], {'planDigest': state['planDigest'], 'executionDigest': state['executionDigest']})
        state = self.store.begin('demo', state['generation'], {'command': 'build', 'preparerId': 'builder'})
        return self.store.checkpoint('demo', state['generation'],
                                     {'worktree': str(self.repo), 'branch': 'factory/demo', 'revision': self.revision()})

    def evidence(self, state, purpose='review:independent', **extra):
        return dict(stage=state['stage'], purpose=purpose, status='complete', findings=[],
                    revision=state['revision'], planDigest=state['planDigest'], executionDigest=state['executionDigest'],
                    reviewerId='independent-reviewer', authority=state['authority'],
                    coverage={'spec': 'All criteria inspected against approved authority',
                              'correctness': 'Connected implementation inspected', 'tests': 'Regression coverage inspected'}, **extra)

    def test_exact_reports_gate_build_without_mandatory_qa(self):
        state = self.approved_checkpoint()
        with self.assertRaisesRegex(StoreError, 'persisted'):
            self.store.report('demo', state['generation'], self.evidence(state, 'baseline:commands'))
        with self.assertRaisesRegex(StoreError, 'obsolete'):
            self.store.advance('demo', state['generation'])
        state = self.complete(state)
        self.assertEqual((state['stage'], state['status']), ('build', 'ready'))
        self.assertEqual(set(state['checks']), {'baseline:commands', 'review:independent'})


    def test_stop_is_durable_while_runner_locked_and_dirty_work_preserved(self):
        state = self.approved_checkpoint()
        with self.store.lock('demo'):
            (self.repo / 'code').write_text('uncommitted work')
            stopped = FactoryStore(self.repo).stop('demo')
            self.assertTrue(stopped['stopRequested'])
        state = self.store.resume('demo', state['generation'], {})
        self.assertEqual(state['status'], 'active')
        self.assertEqual(state['stage'], 'build')
        self.assertIsNone(state['revision'])
        self.assertEqual(state['checks'], {})
        self.assertEqual((self.repo / 'code').read_text(), 'uncommitted work')

    def test_claim_and_bounded_retries_survive_reopen(self):
        state = self.approved_checkpoint()
        owner = FactoryStore(self.repo, owner='session-a')
        state = owner.claim('demo', state['generation'])
        with self.assertRaisesRegex(StoreError, 'owner|claimed'):
            self.store.checkpoint('demo', state['generation'], {'complexity': 'medium'})
        for _ in range(2):
            state = owner.retry('demo', state['generation'], {'detail': 'Fix verification'})
        owner = FactoryStore(self.repo, owner='session-a')
        with self.assertRaisesRegex(StoreError, 'budget|two|2'):
            owner.retry('demo', state['generation'], {'detail': 'Again'})
        self.assertEqual(owner.read('demo')['attempts']['build'], 2)

    def test_uncertain_operation_never_blindly_repeats(self):
        state = self.approved_checkpoint()
        request = {'id': 'create-child', 'kind': 'create-item', 'status': 'pending', 'request': {'title': 'Child'}}
        state = self.store.operation('demo', state['generation'], request)
        with self.assertRaisesRegex(StoreError, 'reconcil|uncertain|pending'):
            self.store.operation('demo', state['generation'], request)
        state = self.store.operation('demo', state['generation'],
                                     {'id': 'create-child', 'status': 'complete', 'result': {'id': '42'}})
        self.assertEqual(state['operations']['create-child']['result'], {'id': '42'})

    def test_resume_blocks_requirement_drift_but_not_tracker_status(self):
        state = self.approved_checkpoint()
        state = self.store.resume('demo', state['generation'], {'source': {'title': 'New requirement'}})
        self.assertEqual(state['status'], 'blocked')
        self.assertIn('requirement', state['blocker']['detail'])

    def test_paths_and_corrupt_state_fail_closed(self):
        for name in ('../escape', '/absolute', 'a/b'):
            with self.assertRaises(StoreError):
                self.store.read(name)
        self.create()
        state_path = self.repo / '.claude/factory/deliverables/demo/state.json'
        state_path.write_text('{broken')
        with self.assertRaisesRegex(StoreError, 'Cannot read'):
            self.store.read('demo')

    def stage_reports(self, state):
        state = self.store.baseline('demo', state['generation'])
        state = self.store.acceptance('demo', state['generation'], {'evidence': [
            {'id': c['id'], 'status': 'pass', 'reference': 'Test run and verified local result'} for c in state['criteria']]})
        return self.store.report('demo', state['generation'], self.evidence(state))

    def complete(self, state):
        state = self.stage_reports(state)
        return self.store.conclude('demo', state['generation'], dict(stage=state['stage'],
            planDigest=state['planDigest'], revision=state['revision'], reports=[state['checks']['review:independent']]))

    def test_conclude_accepts_documented_empty_remote_head_for_unpushed_branch(self):
        state = self.stage_reports(self.approved_checkpoint())
        self.assertIsNone(state['revision']['remoteHeadSha'])
        revision = dict(state['revision'], remoteHeadSha='')
        report = dict(state['checks']['review:independent'], revision=revision)
        state = self.store.conclude('demo', state['generation'], dict(stage=state['stage'],
            planDigest=state['planDigest'], revision=revision, reports=[report]))
        self.assertEqual(state['status'], 'ready')

    def publishing(self, state):
        state = self.complete(state)
        return self.store.begin('demo', state['generation'], {'command': 'publish'})

    def test_final_publication_needs_verified_head_and_confirmed_provider_result(self):
        state = self.approved_checkpoint()
        state = self.publishing(state)
        self.assertEqual(state['stage'], 'publish')
        with self.assertRaisesRegex(StoreError, 'provider'):
            self.store.advance('demo', state['generation'])
        state = self.store.operation('demo', state['generation'], {'id': 'publish', 'kind': 'publish', 'status': 'pending', 'request': {
            'planDigest': state['planDigest'], 'executionDigest': state['executionDigest'], 'publication': state['execution']['publication']}})
        sha = state['revision']['headSha']
        state = self.store.operation('demo', state['generation'], {'id': 'publish', 'status': 'complete',
                   'result': {'remoteHeadSha': sha, 'prHeadSha': sha, 'pr': {'id': '77', 'url': 'https://example.test/pr/77'}}})
        state = self.store.advance('demo', state['generation'])
        self.assertEqual((state['stage'], state['status']), ('done', 'done'))

    def test_new_revision_invalidates_runner_review_and_acceptance(self):
        state = self.complete(self.approved_checkpoint())
        state = self.store.begin('demo', state['generation'], {'command': 'build', 'preparerId': 'next-builder'})
        (self.repo / 'code').write_text('new verified revision\n')
        git(self.repo, 'add', 'code')
        git(self.repo, 'commit', '-qm', 'new revision')
        revision = dict(state['revision'], headSha=git(self.repo, 'rev-parse', 'HEAD'))
        with self.assertRaisesRegex(StoreError, 'HEAD'):
            self.store.report('demo', state['generation'], self.evidence(state))
        state = self.store.checkpoint('demo', state['generation'], {'revision': revision})
        self.assertEqual((state['stage'], state['status']), ('build', 'active'))
        self.assertEqual(state['checks'], {})
        self.assertIsNone(state['acceptance'])
        state = self.publishing(state)
        self.assertEqual(self.store.validate_publish('demo')['stage'], 'publish')


    def test_unknown_effect_uses_same_independent_review_not_parallel_truth_engine(self):
        state = self.approved_checkpoint()
        state = self.store.checkpoint('demo', state['generation'],
            {'risk': {'level': 'low', 'reasons': ['Authorization changed'], 'effects': ['authorization']}})
        self.assertEqual(state['risk']['level'], 'unknown')
        state = self.complete(state)
        self.assertEqual(set(state['checks']), {'baseline:commands', 'review:independent'})
        self.assertEqual(state['status'], 'ready')


    def test_explicit_replan_recovers_changed_plan_without_resetting_budget(self):
        state = self.approved_checkpoint()
        state = self.store.retry('demo', state['generation'], {})
        state = self.store.replan('demo', state['generation'], {'plan': '# Revised scope', 'criteria': state['criteria'], 'source': None})
        self.assertEqual(state['stage'], 'planning')
        self.assertIsNone(state['approvalDigest'])
        self.assertEqual(state['attempts']['build'], 1)
        state = self.store.approve('demo', state['generation'], {'planDigest': state['planDigest']})
        self.assertEqual((state['stage'], state['status']), ('planning', 'ready'))

    def test_source_status_and_factory_coordination_do_not_invalidate_approval(self):
        source = {'provider': 'github', 'id': '1', 'title': 'Real requirement', 'status': 'open',
                  'body': 'Deliver result\n<!-- factory:coordination -->old<!-- /factory:coordination -->'}
        state = self.store.create({'id': 'external', 'plan': '# External', 'criteria': [{'id': 'result', 'description': 'Verified result'}], 'source': source})
        state = self.store.approve('external', state['generation'], {'planDigest': state['planDigest']})
        fresh = dict(source, status='closed', body='Deliver result\n<!-- factory:coordination -->new<!-- /factory:coordination -->')
        state = self.store.resume('external', state['generation'], {'source': fresh})
        self.assertEqual(state['status'], 'active')

    def test_schema_rejects_well_formed_but_unusable_json(self):
        state = self.create()
        path = self.repo / '.claude/factory/deliverables/demo/state.json'
        for field, value in [('checks', []), ('attempts', {'build': -1}), ('risk', {'level': 'low'}),
                             ('operations', []), ('revision', {'headSha': 'short'})]:
            broken = dict(state, **{field: value})
            path.write_text(json.dumps(broken))
            with self.subTest(field=field), self.assertRaises(StoreError):
                self.store.read('demo')

    def test_stop_visible_to_status_and_runner_lock_is_exclusive(self):
        self.create()
        with self.store.lock('demo'):
            with self.assertRaisesRegex(StoreError, 'locked'):
                with FactoryStore(self.repo).lock('demo'):
                    self.fail('second runner acquired lock')
            self.store.stop('demo')
            self.assertTrue(FactoryStore(self.repo).read('demo')['stopRequested'])

    def test_dependencies_and_missing_fresh_source_fail_closed(self):
        state = self.store.create({'id': 'child', 'plan': '# Child', 'criteria': [{'id': 'result', 'description': 'Verified result'}],
                                 'source': {'id': '42', 'title': 'Requirement'},
                                 'dependencies': [{'id': 'parent', 'integrated': False}]})
        with self.assertRaisesRegex(StoreError, 'integrated'):
            self.store.approve('child', state['generation'], {'planDigest': state['planDigest']})
        state = self.store.resume('child', state['generation'], {})
        self.assertEqual(state['status'], 'blocked')

    def test_changed_base_blocks_resume_and_preserves_budget(self):
        state = self.approved_checkpoint()
        state = self.store.retry('demo', state['generation'])
        git(self.repo, 'checkout', '-q', 'main')
        (self.repo / 'base-only').write_text('new base')
        git(self.repo, 'add', 'base-only')
        git(self.repo, 'commit', '-qm', 'base advance')
        git(self.repo, 'checkout', '-q', 'factory/demo')
        state = self.store.resume('demo', state['generation'])
        self.assertEqual(state['status'], 'blocked')
        self.assertIn('Base', state['blocker']['detail'])
        self.assertEqual(state['attempts']['build'], 1)

    def test_requirement_comment_changes_are_not_hidden_by_tracker_metadata(self):
        source = {'id': '5', 'title': 'Requirement', 'comments': [{'id': 1, 'body': 'Must support Linux', 'revision': 'old'}]}
        state = self.store.create({'id': 'comments', 'plan': '# Plan', 'criteria': [{'id': 'result', 'description': 'Verified result'}], 'source': source})
        state = self.store.approve('comments', state['generation'], {'planDigest': state['planDigest']})
        fresh = dict(source, comments=[{'id': 1, 'body': 'Must support Windows', 'revision': 'new'}])
        state = self.store.resume('comments', state['generation'], {'source': fresh})
        self.assertEqual(state['status'], 'blocked')

    def test_retry_cannot_launch_another_public_activity(self):
        state = self.approved_checkpoint()
        with self.assertRaisesRegex(StoreError, 'same|current|activity'):
            self.store.retry('demo', state['generation'], {'target': 'qa'})
        state = self.store.retry('demo', state['generation'], {'target': 'build'})
        self.assertEqual(state['attempts'], {'build': 1, 'qa': 0, 'review': 0})


    def test_uncertain_operation_resume_keeps_valid_reports_for_reconciliation(self):
        state = self.approved_checkpoint()
        state = self.stage_reports(state)
        state = self.store.operation('demo', state['generation'], {'id': 'child', 'kind': 'create-item', 'status': 'pending'})
        state = self.store.resume('demo', state['generation'])
        self.assertEqual(state['status'], 'blocked')
        self.assertEqual(set(state['checks']), {'baseline:commands', 'review:independent'})

    def test_failed_mutation_does_not_replace_last_good_checkpoint(self):
        state = self.approved_checkpoint()
        with self.assertRaises(StoreError):
            self.store.checkpoint('demo', state['generation'], {'revision': dict(state['revision'], headSha='0' * 40)})
        self.assertEqual(self.store.read('demo'), state)

    def test_config_rejects_legacy_schema_and_credentials(self):
        for config in ({'project': {'owner': 'org', 'number': 1}},
                       dict(self.store.config(), token='secret')):
            with self.assertRaises(StoreError):
                self.store.init(config)
        self.assertEqual(self.store.config()['version'], 2)

    def test_symlink_local_storage_cannot_escape_checkout(self):
        self.create()
        target = Path(self.tmp.name) / 'outside'
        target.mkdir()
        (self.repo / '.claude/factory/deliverables/escape').symlink_to(target)
        with self.assertRaises(StoreError):
            self.store.read('escape')


if __name__ == '__main__':
    unittest.main()
