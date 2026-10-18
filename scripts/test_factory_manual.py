"""Manual command boundaries at the approved public durable-store seam."""
import unittest
import test_factory_store as fixtures
from test_factory_store import git
from factory_store import StoreError


class ManualTests(unittest.TestCase):
    setUp = fixtures.StoreTests.setUp

    def test_plan_approval_does_not_authorize_or_launch_build(self):
        state = self.store.create({'id': 'demo', 'plan': '# Deliver result',
            'criteria': [{'id': 'result', 'description': 'Result is verified'}]})
        self.assertEqual(state['version'], 2)
        state = self.store.approve('demo', state['generation'], {'planDigest': state['planDigest']})
        self.assertEqual((state['stage'], state['status']), ('planning', 'ready'))
        with self.assertRaises(StoreError):
            self.store.start('demo', state['generation'], {})
        state = self.store.begin('demo', state['generation'], {'command': 'build', 'preparerId': 'builder-session'})
        self.assertEqual((state['stage'], state['status']), ('build', 'active'))
        self.assertEqual(state['preparerId'], 'builder-session')
        self.assertEqual(state['invocations'][-1]['command'], 'build')

    approved_checkpoint = fixtures.StoreTests.approved_checkpoint
    create = fixtures.StoreTests.create
    revision = fixtures.StoreTests.revision
    evidence = fixtures.StoreTests.evidence
    stage_reports = fixtures.StoreTests.stage_reports
    complete = fixtures.StoreTests.complete
    publishing = fixtures.StoreTests.publishing

    def test_review_from_builder_context_cannot_be_recorded(self):
        state = self.approved_checkpoint()
        report = self.evidence(state)
        report['reviewerId'] = state['preparerId']
        with self.assertRaisesRegex(StoreError, 'different|independent'):
            self.store.report('demo', state['generation'], report)
        self.assertEqual(self.store.read('demo'), state)

    def test_changed_review_cannot_reuse_previously_ready_completion(self):
        state = self.complete(self.approved_checkpoint())
        state = self.store.resume('demo', state['generation'])
        report = self.evidence(state)
        report['findings'] = [{'category': 'Human', 'blocking': True, 'detail': 'Approval withdrawn'}]
        with self.assertRaisesRegex(StoreError, 'active'):
            self.store.report('demo', state['generation'], report)
        state = self.store.begin('demo', state['generation'], {'command': 'build', 'preparerId': 'builder'})
        state = self.store.report('demo', state['generation'], report)
        self.assertIsNone(state['completion'])

    def conclude_review(self, state):
        return self.store.conclude('demo', state['generation'], dict(stage=state['stage'],
            planDigest=state['planDigest'], revision=state['revision'], reports=[self.evidence(state)]))

    def test_acceptance_pending_or_runner_missing_blocks_ready_and_publish(self):
        state = self.approved_checkpoint()
        state = self.conclude_review(state)
        self.assertEqual(state['status'], 'blocked')
        self.assertIn('runner', state['blocker']['detail'])
        state = self.store.resume('demo', state['generation'])
        state = self.store.baseline('demo', state['generation'])
        state = self.store.acceptance('demo', state['generation'],
            {'evidence': [{'id': 'result', 'status': 'pending'}]})
        state = self.conclude_review(state)
        self.assertEqual(state['status'], 'blocked')
        self.assertIn('Pending', state['blocker']['detail'])
        with self.assertRaises(StoreError):
            self.store.begin('demo', state['generation'], {'command': 'publish'})
        state = self.store.resume('demo', state['generation'])
        state = self.complete(state)
        self.assertEqual((state['stage'], state['status']), ('build', 'ready'))
        with self.assertRaises(StoreError):
            self.store.validate_publish('demo')
        state = self.store.begin('demo', state['generation'], {'command': 'publish'})
        self.assertEqual(self.store.validate_publish('demo'), state)

    def test_scope_or_execution_change_revokes_all_acceptance_and_review(self):
        state = self.complete(self.approved_checkpoint())
        state = self.store.replan('demo', state['generation'], {'plan': '# New requirements',
            'criteria': [{'id': 'new', 'description': 'New acceptance requirement'}],
            'execution': state['execution']})
        self.assertIsNone(state['approvalDigest'])
        self.assertIsNone(state['completion'])
        self.assertIsNone(state['baseline'])
        self.assertIsNone(state['acceptance'])
        self.assertEqual(state['checks'], {})
        with self.assertRaisesRegex(StoreError, 'approval'):
            self.store.begin('demo', state['generation'], {'command': 'build', 'preparerId': 'new-builder'})

    def test_explicit_recovery_fences_old_owner_and_preserves_dirty_work(self):
        state = self.approved_checkpoint()
        old = type(self.store)(self.repo, owner='old-session')
        state = old.claim('demo', state['generation'])
        new = type(self.store)(self.repo, owner='new-session')
        (self.repo / 'code').write_text('preserve abandoned changes')
        for payload in ({'expectedOwner': 'wrong', 'confirmedAbandoned': True},
                        {'expectedOwner': 'old-session', 'confirmedAbandoned': False}):
            with self.assertRaises(StoreError):
                new.recover('demo', state['generation'], payload)
        with old.lock('demo'), self.assertRaisesRegex(StoreError, 'locked'):
            new.recover('demo', state['generation'], {'expectedOwner': 'old-session', 'confirmedAbandoned': True})
        recovered = new.recover('demo', state['generation'], {'expectedOwner': 'old-session', 'confirmedAbandoned': True})
        self.assertEqual(recovered['owner'], 'new-session')
        with self.assertRaisesRegex(StoreError, 'generation|owner'):
            old.checkpoint('demo', state['generation'], {'complexity': 'small'})
        with self.assertRaisesRegex(StoreError, 'owner'):
            old.checkpoint('demo', recovered['generation'], {'complexity': 'small'})
        recovered = new.resume('demo', recovered['generation'])
        self.assertIsNone(recovered['revision'])
        self.assertEqual((self.repo / 'code').read_text(), 'preserve abandoned changes')

    def test_legacy_adoption_preserves_uncertain_ledger_until_reconciled_before_approval(self):
        import json
        state = self.approved_checkpoint()
        state = self.store.operation('demo', state['generation'],
            {'id': 'already-sent', 'kind': 'create-item', 'status': 'pending', 'request': {'title': 'Existing child'}})
        state.update(version=1, checks={})
        (self.store._path('demo') / 'state.json').write_text(json.dumps(state))
        adopted = self.store.adopt('demo', state['generation'], {'plan': '# Manual adoption', 'criteria': state['criteria']})
        self.assertEqual(adopted['operations'], state['operations'])
        self.assertEqual(adopted['worktree'], state['worktree'])
        with self.assertRaisesRegex(StoreError, 'Reconcile'):
            self.store.approve('demo', adopted['generation'], {'planDigest': adopted['planDigest']})
        adopted = self.store.operation('demo', adopted['generation'], {'id': 'already-sent', 'status': 'complete', 'result': {'id': '42'}})
        adopted = self.store.approve('demo', adopted['generation'], {'planDigest': adopted['planDigest']})
        self.assertEqual((adopted['stage'], adopted['status']), ('planning', 'ready'))
        self.assertEqual(adopted['operations']['already-sent']['result']['id'], '42')

    def test_investigation_persists_evidence_without_authorizing_build(self):
        state = self.create()
        state = self.store.begin('demo', state['generation'], {'command': 'investigate', 'scope': 'Why is the test slow?'})
        state = self.store.investigate('demo', state['generation'], {
            'question': 'Why is the test slow?', 'evidence': ['local timing log'],
            'conclusion': 'A repeated setup dominates runtime', 'unknowns': ['Whether shared setup preserves isolation']})
        self.assertEqual((state['stage'], state['status']), ('investigate', 'ready'))
        self.assertEqual(state['result']['next'], 'Invoke Plan explicitly with the investigation evidence')
        self.assertIsNone(state['approvalDigest'])
        with self.assertRaises(StoreError):
            self.store.begin('demo', state['generation'], {'command': 'build', 'preparerId': 'builder'})

    def qa(self, assign=True):
        import sys
        state = self.store.create({'id': 'demo', 'plan': '# Improve tests only', 'kind': 'test-improvement',
            'criteria': [{'id': 'preservation', 'description': 'Preserve documented product behavior'}],
            'authority': {'basis': 'documented', 'reference': 'Existing documented behavior in README'},
            'editPaths': ['tests'], 'execution': {'commands': [{'argv': [sys.executable, '-c', 'print("verified")'],
                'cwd': '.', 'timeout': 5}], 'publication': {'trackerBacklink': False}}})
        state = self.store.approve('demo', state['generation'], {'planDigest': state['planDigest'], 'executionDigest': state['executionDigest']})
        state = self.store.begin('demo', state['generation'], {'command': 'qa', 'preparerId': 'test-improver'})
        if not assign:
            return state
        git(self.repo, 'checkout', '-qb', 'factory/demo')
        return self.store.checkpoint('demo', state['generation'], {'worktree': str(self.repo), 'branch': 'factory/demo', 'revision': self.revision()})

    def test_standalone_qa_scoped_tests_can_publish_own_improvement(self):
        state = self.qa()
        (self.repo / 'tests').mkdir()
        (self.repo / 'tests' / 'test_behavior.py').write_text('assert True')
        git(self.repo, 'add', 'tests')
        git(self.repo, 'commit', '-qm', 'test improvement')
        state = self.store.checkpoint('demo', state['generation'], {'revision': dict(state['revision'], headSha=git(self.repo, 'rev-parse', 'HEAD'))})
        state = self.complete(state)
        self.assertEqual((state['stage'], state['status']), ('qa', 'ready'))
        state = self.store.begin('demo', state['generation'], {'command': 'publish'})
        self.assertEqual(self.store.validate_publish('demo')['authority']['basis'], 'documented')

    def test_qa_product_changes_or_product_findings_require_new_build_authority(self):
        state = self.qa()
        report = self.evidence(state)
        report['findings'] = [{'category': 'Code', 'blocking': True, 'detail': 'Product bug needs fixing'}]
        state = self.store.conclude('demo', state['generation'], {'stage': 'qa', 'revision': state['revision'], 'planDigest': state['planDigest'], 'reports': [report]})
        self.assertEqual(state['status'], 'blocked')
        self.assertEqual(state['attempts']['qa'], 0)
        state = self.store.resume('demo', state['generation'])
        (self.repo / 'code').write_text('unapproved product fix')
        git(self.repo, 'add', 'code')
        git(self.repo, 'commit', '-qm', 'unapproved product fix')
        state = self.store.checkpoint('demo', state['generation'], {'revision': dict(state['revision'], headSha=git(self.repo, 'rev-parse', 'HEAD'))})
        state = self.complete(state)
        self.assertEqual(state['status'], 'blocked')
        self.assertIn('outside', state['blocker']['detail'])

    def test_same_markdown_new_criteria_get_new_approval_digest(self):
        state = self.create()
        old = state['planDigest']
        plan = (self.store._path('demo') / 'plan.md').read_text()
        state = self.store.replan('demo', state['generation'], {'plan': plan,
            'criteria': [{'id': 'different', 'description': 'A newly approved acceptance boundary'}]})
        self.assertNotEqual(state['planDigest'], old)
        with self.assertRaisesRegex(StoreError, 'digest'):
            self.store.approve('demo', state['generation'], {'planDigest': old})

    def test_reinvoking_qa_cannot_launder_unapproved_product_changes(self):
        state = self.qa()
        first = state['qaStartSha']
        (self.repo / 'code').write_text('unapproved product change')
        git(self.repo, 'add', 'code')
        git(self.repo, 'commit', '-qm', 'unapproved product change')
        state = self.store.begin('demo', state['generation'], {'command': 'qa', 'preparerId': 'another-improver'})
        self.assertEqual(state['qaStartSha'], first)
        state = self.store.checkpoint('demo', state['generation'], {'revision': dict(state['revision'], headSha=git(self.repo, 'rev-parse', 'HEAD'))})
        state = self.complete(state)
        self.assertEqual(state['status'], 'blocked')
        self.assertIn('outside', state['blocker']['detail'])

    def test_standalone_qa_scope_starts_at_actual_reused_worktree_head(self):
        state = self.qa(assign=False)
        child = self.repo.parent / 'qa-child'
        git(self.repo, 'worktree', 'add', '-qb', 'qa-candidate', str(child))
        (child / 'code').write_text('existing independently built product change')
        git(child, 'add', 'code')
        git(child, 'commit', '-qm', 'preexisting candidate')
        before_tests = git(child, 'rev-parse', 'HEAD')
        state = self.store.start('demo', state['generation'], {'currentWorktree': str(child)})
        self.assertEqual(state['worktree'], str(child))
        self.assertEqual(state['qaStartSha'], before_tests)

    def test_resume_preserves_verified_ready_build_for_explicit_publish(self):
        state = self.complete(self.approved_checkpoint())
        state = self.store.resume('demo', state['generation'])
        self.assertEqual((state['stage'], state['status']), ('build', 'ready'))
        state = self.store.begin('demo', state['generation'], {'command': 'publish'})
        self.assertEqual(self.store.validate_publish('demo'), state)

    def test_explicit_publish_can_be_reinvoked_after_preflight_pause(self):
        state = self.publishing(self.approved_checkpoint())
        state = self.store.halt('demo', state['generation'], {'status': 'blocked', 'detail': 'Provider unavailable before any write'})
        state = self.store.resume('demo', state['generation'])
        state = self.store.begin('demo', state['generation'], {'command': 'publish'})
        self.assertEqual((state['stage'], state['status']), ('publish', 'active'))
        self.assertEqual(self.store.validate_publish('demo'), state)

    def test_unapproved_investigation_can_resume_after_pause(self):
        state = self.create()
        state = self.store.begin('demo', state['generation'], {'command': 'investigate'})
        state = self.store.halt('demo', state['generation'], {'status': 'paused', 'detail': 'User paused investigation'})
        state = self.store.resume('demo', state['generation'])
        self.assertEqual((state['stage'], state['status']), ('investigate', 'active'))
        self.assertIsNone(state['approvalDigest'])

    def test_successful_publish_finishes_without_retaining_execution_owner(self):
        state = self.publishing(self.approved_checkpoint())
        owner = type(self.store)(self.repo, owner='publishing-session')
        state = owner.claim('demo', state['generation'])
        other = type(self.store)(self.repo, owner='another-session')
        with self.assertRaisesRegex(StoreError, 'owner'):
            other.release('demo', state['generation'])
        state = owner.operation('demo', state['generation'], {'id': 'publish', 'kind': 'publish', 'status': 'pending',
            'request': {'planDigest': state['planDigest'], 'executionDigest': state['executionDigest'],
                        'publication': state['execution']['publication']}})
        sha = state['revision']['headSha']
        state = owner.operation('demo', state['generation'], {'id': 'publish', 'status': 'complete',
            'result': {'remoteHeadSha': sha, 'prHeadSha': sha, 'pr': {'id': '77'}}})
        state = owner.advance('demo', state['generation'])
        self.assertEqual((state['stage'], state['status']), ('done', 'done'))
        self.assertIsNone(state['owner'])

    def test_restoring_base_after_drift_allows_rebuild_without_stale_completion(self):
        state = self.complete(self.approved_checkpoint())
        base = state['revision']['baseSha']
        advanced = git(self.repo, 'commit-tree', base + '^{tree}', '-p', base, '-m', 'base advance')
        git(self.repo, 'update-ref', 'refs/heads/main', advanced)
        state = self.store.resume('demo', state['generation'])
        self.assertEqual(state['status'], 'blocked')
        self.assertIsNone(state['completion'])
        self.assertIsNone(state['acceptance'])
        git(self.repo, 'update-ref', 'refs/heads/main', base)
        state = self.store.resume('demo', state['generation'])
        self.assertEqual((state['stage'], state['status']), ('build', 'active'))
        state = self.store.begin('demo', state['generation'], {'command': 'build', 'preparerId': 'recovery-builder'})
        self.assertIsNone(state['completion'])
        with self.assertRaises(StoreError):
            self.store.begin('demo', state['generation'], {'command': 'publish'})

    def test_explicit_halt_invalidation_clears_all_publication_proof(self):
        state = self.complete(self.approved_checkpoint())
        state = self.store.halt('demo', state['generation'],
            {'status': 'blocked', 'detail': 'Evidence revoked explicitly', 'invalidate': True})
        self.assertIsNone(state['completion'])
        self.assertIsNone(state['acceptance'])
        self.assertIsNone(state['baseline'])
        self.assertEqual(state['checks'], {})


if __name__ == '__main__':
    unittest.main()
