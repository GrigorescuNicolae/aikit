"""Local lifecycle integration: real Git/store, fake remote provider. No network."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'plugins/factory/lib'))
from factory_core import required_checks
from factory_external import dispatch
from factory_store import FactoryStore


class LifecycleIntegration(unittest.TestCase):
    def git(self, cwd, *args):
        return subprocess.run(['git', '-C', str(cwd), *args], check=True,
                              capture_output=True, text=True).stdout.strip()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.repo, self.remote, self.worktree = root / 'repo', root / 'remote.git', root / 'worktree'
        self.repo.mkdir()
        self.git(self.repo, 'init', '-b', 'main')
        self.git(self.repo, 'config', 'user.name', 'Factory test')
        self.git(self.repo, 'config', 'user.email', 'factory@example.invalid')
        (self.repo / 'README.md').write_text('Initial\n')
        self.git(self.repo, 'add', '.')
        self.git(self.repo, 'commit', '-m', 'Initial')
        self.git(root, 'init', '--bare', str(self.remote))
        self.git(self.repo, 'remote', 'add', 'origin', str(self.remote))
        self.git(self.repo, 'push', 'origin', 'main')
        self.config = {'version': 2, 'tracker': {'provider': 'github', 'repository': 'example/project'},
                       'code_host': {'provider': 'github', 'repository': 'example/project'}, 'base': 'main'}
        self.store = FactoryStore(self.repo)
        self.store.init(self.config)
        # Commit only shared setup, not deliverable runtime files.
        self.git(self.repo, 'add', '.')
        self.git(self.repo, 'commit', '-m', 'Configure local factory')
        self.git(self.repo, 'push', 'origin', 'main')
        self.base = self.git(self.repo, 'rev-parse', 'HEAD')
        self.git(self.repo, 'worktree', 'add', '-b', 'factory-demo', str(self.worktree), 'main')
        (self.worktree / 'README.md').write_text('Initial\nDocumented behavior\n')
        self.git(self.worktree, 'add', 'README.md')
        self.git(self.worktree, 'commit', '-m', 'Document behavior')
        self.head = self.git(self.worktree, 'rev-parse', 'HEAD')
        self.risk = {'level': 'low', 'effects': ['documentation'], 'reasons': ['Documentation-only change']}
        self.execution = {'commands': [{'argv': [sys.executable, '-I', '-c',
            'from pathlib import Path; assert "Documented behavior" in Path("README.md").read_text()'],
            'cwd': '.', 'timeout': 10}], 'publication': {'trackerBacklink': False}}
        state = self.store.create({'id': 'demo', 'plan': '# Deliverable\n\n## Acceptance criteria\n- Documentation updated.\n',
                                   'source': {}, 'kind': 'docs', 'complexity': 'low', 'risk': self.risk,
                                   'execution': self.execution,
                                   'criteria': [{'id': 'docs', 'description': 'Documentation reflects expected behavior'}]})
        state = self.store.approve('demo', state['generation'], {'planDigest': state['planDigest'],
                                                               'executionDigest': state['executionDigest']})
        state = self.store.begin('demo', state['generation'], {'command': 'build', 'preparerId': 'builder-1'})
        self.pin = {'headSha': self.head, 'baseSha': self.base, 'mergeBaseSha': self.base, 'remoteHeadSha': ''}
        self.store.checkpoint('demo', state['generation'], {'worktree': str(self.worktree),
                              'branch': 'factory-demo', 'revision': self.pin, 'risk': self.risk})

    def independent_review(self, state, findings=None):
        return {'purpose': 'review:independent', 'stage': state['stage'], 'status': 'complete',
                'planDigest': state['planDigest'], 'executionDigest': state['executionDigest'],
                'revision': state['revision'], 'reviewerId': 'reviewer-1', 'authority': state['authority'],
                'coverage': {'spec': 'Approved criteria checked', 'correctness': 'Connected code checked',
                             'tests': 'Actual runner results and test assertions checked'},
                'findings': findings or []}

    def complete_work(self):
        state = self.store.read('demo')
        if state['stage'] not in ('build', 'qa') or state['status'] != 'active':
            state = self.store.begin('demo', state['generation'], {'command': 'build', 'preparerId': 'builder-1'})
        state = self.store.baseline('demo', state['generation'])
        state = self.store.acceptance('demo', state['generation'], {'evidence': [
            {'id': criterion['id'], 'status': 'pass', 'reference': 'README.md and actual asserting baseline'}
            for criterion in state['criteria']]})
        state = self.store.conclude('demo', state['generation'], {'stage': state['stage'],
            'planDigest': state['planDigest'], 'revision': state['revision'], 'reports': [self.independent_review(state)]})
        self.assertEqual(state['status'], 'ready')
        self.assertIn(state['stage'], ('build', 'qa'))
        return state

    def pass_stages(self):
        state = self.complete_work()
        return self.store.begin('demo', state['generation'], {'command': 'publish'})

    def test_build_completes_without_qa_and_cannot_implicitly_publish(self):
        state = self.complete_work()
        self.assertEqual(state['stage'], 'build')
        self.assertEqual(state['status'], 'ready')
        self.assertEqual([entry['command'] for entry in state['invocations']], ['build'])
        with patch('factory_external.Provider') as provider:
            with self.assertRaises(ValueError):
                dispatch(self.store, 'publish', 'demo', state['generation'], {'title': 'Uninvoked', 'body': 'Not authorized now'})
            provider.assert_not_called()
        self.assertEqual(self.git(self.repo, 'ls-remote', 'origin', 'refs/heads/factory-demo'), '')
        self.assertEqual(self.store.read('demo')['operations'], {})

    def test_changed_acceptance_contract_requires_reapproval_even_at_same_head(self):
        state = self.complete_work()
        old_digest = state['planDigest']
        state = self.store.replan('demo', state['generation'], {'plan': '# Different acceptance',
            'criteria': [{'id': 'new', 'description': 'New behavior must be independently accepted'}], 'execution': self.execution})
        with self.assertRaises(ValueError):
            self.store.approve('demo', state['generation'], {'planDigest': old_digest, 'executionDigest': state['executionDigest']})
        with self.assertRaises(ValueError):
            self.store.begin('demo', state['generation'], {'command': 'publish'})
        self.assertEqual(self.store.read('demo')['checks'], {})

    def test_real_git_lifecycle_publishes_once_and_runtime_is_ignored(self):
        self.store.owner = 'manual-session'
        state = self.store.read('demo')
        self.store.claim('demo', state['generation'])
        self.pass_stages()
        live = {'id': 9, 'url': 'https://github.com/example/project/pull/9', 'head': self.head,
                'base': 'main', 'state': 'open', 'draft': False, 'body': 'Public summary'}
        with patch('factory_external.Provider') as provider, \
                patch('factory_external.parse_remote', return_value=self.config['code_host']):
            provider.return_value.find_pull_request.return_value = None
            provider.return_value.create_pull_request.return_value = live
            provider.return_value.read_pull_request.return_value = live
            state = self.store.read('demo')
            result = dispatch(self.store, 'publish', 'demo', state['generation'],
                              {'title': 'Document behavior', 'body': 'Public summary'})
            self.assertEqual(result['stage'], 'done')
            self.assertIsNone(result['owner'])
            provider.return_value.create_pull_request.assert_called_once()
        self.assertEqual(self.git(self.repo, 'ls-remote', 'origin', 'refs/heads/factory-demo').split()[0], self.head)
        self.assertEqual(self.git(self.worktree, 'status', '--porcelain'), '')
        self.assertEqual(self.git(self.repo, 'ls-files', '.claude/factory/deliverables'), '')
        self.assertEqual(self.store.read('demo')['stage'], 'done')

    def test_dirty_resume_recovers_then_repins_and_rechecks_before_publication(self):
        self.pass_stages()
        readme = self.worktree / 'README.md'
        preserved = readme.read_text() + 'Pending local recovery edit\n'
        readme.write_text(preserved)
        state = self.store.read('demo')
        with patch('factory_external.parse_remote', return_value=self.config['code_host']):
            recovered = dispatch(self.store, 'refresh', 'demo', state['generation'], {})
            self.assertEqual(recovered['stage'], 'publish')  # Recovery cannot invoke Build for the user.
            recovered = self.store.begin('demo', recovered['generation'], {'command': 'build', 'preparerId': 'builder-2'})
            self.assertEqual(recovered['status'], 'active')
            self.assertEqual(recovered['checks'], {})
            self.assertEqual(readme.read_text(), preserved)
            with self.assertRaises(ValueError):
                self.store.validate_publish('demo')
            self.git(self.worktree, 'add', 'README.md')
            self.git(self.worktree, 'commit', '-m', 'Complete preserved recovery work')
            state = self.store.pin('demo', recovered['generation'], {})
        self.pin = state['revision']
        self.head = self.git(self.worktree, 'rev-parse', 'HEAD')
        self.assertEqual(self.pin['headSha'], self.head)
        self.pass_stages()
        self.assertEqual(self.store.validate_publish('demo')['stage'], 'publish')
        self.assertEqual(self.store.read('demo')['attempts'], {'build': 0, 'qa': 0, 'review': 0})

    def test_recovery_after_confirmed_own_push_can_publish_a_new_verified_revision(self):
        self.pass_stages()
        first_head = self.head
        op_id = 'publish-' + first_head + '-push'
        state = self.store.read('demo')
        state = self.store.operation('demo', state['generation'], {
            'id': op_id, 'kind': 'push', 'status': 'pending',
            'request': {'branch': 'factory-demo', 'head': first_head}})
        self.git(self.worktree, 'push', 'origin', first_head + ':refs/heads/factory-demo')
        self.store.operation('demo', state['generation'], {'id': op_id, 'kind': 'push', 'status': 'complete',
                                                        'result': {'remoteHeadSha': first_head}})
        readme = self.worktree / 'README.md'
        readme.write_text(readme.read_text() + 'Recovered after confirmed first push\n')
        self.git(self.worktree, 'add', 'README.md')
        self.git(self.worktree, 'commit', '-m', 'Finish after interrupted publication')
        state = self.store.read('demo')
        with patch('factory_external.parse_remote', return_value=self.config['code_host']):
            recovered = dispatch(self.store, 'refresh', 'demo', state['generation'], {})
            self.assertEqual(recovered['stage'], 'publish')
            recovered = self.store.begin('demo', recovered['generation'], {'command': 'build', 'preparerId': 'builder-2'})
            state = self.store.pin('demo', recovered['generation'], {})
        self.pin, self.head = state['revision'], state['revision']['headSha']
        self.assertNotEqual(self.head, first_head)
        self.assertIn(self.pin['remoteHeadSha'], ('', None))
        self.pass_stages()
        live = {'id': 10, 'url': 'https://github.com/example/project/pull/10', 'head': self.head,
                'base': 'main', 'state': 'open', 'draft': False, 'body': 'Recovered summary'}
        with patch('factory_external.Provider') as provider, \
                patch('factory_external.parse_remote', return_value=self.config['code_host']):
            provider.return_value.find_pull_request.return_value = None
            provider.return_value.create_pull_request.return_value = live
            provider.return_value.read_pull_request.return_value = live
            state = self.store.read('demo')
            result = dispatch(self.store, 'publish', 'demo', state['generation'], {'title': 'Recovered', 'body': 'Recovered summary'})
        self.assertEqual(result['stage'], 'done')
        self.assertEqual(self.git(self.repo, 'ls-remote', 'origin', 'refs/heads/factory-demo').split()[0], self.head)
        self.assertEqual(result['operations'][op_id]['result']['remoteHeadSha'], first_head)

    def test_native_issue_link_policy_survives_real_store_approval_and_publication(self):
        from factory_providers import Provider as RealProvider
        state = self.store.read('demo')
        execution = json.loads(json.dumps(self.execution))
        execution['publication']['githubIssueLink'] = True
        source = {'provider': 'github', 'id': 7, 'url': 'https://github.com/example/project/issues/7'}
        state = self.store.replan('demo', state['generation'], {'plan': '# Native issue link approved',
                                                               'execution': execution, 'source': source,
                                                               'criteria': state['criteria']})
        with self.assertRaises(ValueError):
            self.store.approve('demo', state['generation'], {'planDigest': state['planDigest']})
        state = self.store.approve('demo', state['generation'], {'planDigest': state['planDigest'],
                                                               'executionDigest': state['executionDigest']})
        self.pass_stages()
        target = {'provider': 'github', 'repository': 'example/project', 'id': 7,
                  'url': source['url'], 'closing': 'Closes #7'}
        live = {'provider': 'github', 'id': 9, 'url': 'https://github.com/example/project/pull/9',
                'head': self.head, 'base': 'main', 'state': 'open', 'draft': False,
                'body': '<!-- factory:start -->\nCloses #7\n\nSummary\n<!-- factory:end -->'}
        with patch('factory_external.Provider') as provider, \
                patch('factory_external.parse_remote', return_value=self.config['code_host']):
            provider.return_value.github_issue_link.return_value = target
            provider.return_value.verify_github_issue_link.side_effect = RealProvider(self.config).verify_github_issue_link
            provider.return_value.find_pull_request.return_value = None
            provider.return_value.create_pull_request.return_value = live
            provider.return_value.read_pull_request.return_value = live
            state = self.store.read('demo')
            result = dispatch(self.store, 'publish', 'demo', state['generation'], {'title': 'Linked result', 'body': 'Summary'})
            self.assertEqual(result['stage'], 'done')
            provider.return_value.link_pull_request_item.assert_not_called()
            provider.return_value.create_pull_request.assert_called_once_with(
                'factory-demo', 'Linked result', 'Summary', self.head, 'publish-' + self.head + '-pr',
                item=source, github_issue_link=True)
        for operation in result['operations'].values():
            if operation['kind'] in ('pr', 'publish'):
                self.assertEqual(operation['request']['publication'], execution['publication'])
                self.assertEqual(operation['request']['githubIssue'], target)

    def test_overengineering_alone_does_not_block_build(self):
        state = self.store.read('demo')
        state = self.store.baseline('demo', state['generation'])
        state = self.store.acceptance('demo', state['generation'], {'evidence': [
            {'id': 'docs', 'status': 'pass', 'reference': 'README.md and executed baseline'}]})
        report = self.independent_review(state, [
            {'category': 'Over-engineering', 'blocking': True, 'detail': 'Simplification suggestion'}])
        result = self.store.conclude('demo', state['generation'], {'stage': 'build',
            'planDigest': state['planDigest'], 'revision': state['revision'], 'reports': [report]})
        self.assertEqual(result['stage'], 'build')
        self.assertEqual(result['status'], 'ready')

    def test_stop_is_not_acknowledged_by_prepublication_refresh(self):
        self.store.stop('demo')
        state = self.store.read('demo')
        with patch('factory_external.parse_remote', return_value=self.config['code_host']):
            result = dispatch(self.store, 'refresh', 'demo', state['generation'], {})
            self.assertTrue(result['stopRequested'])

    def test_lane_cannot_silently_lower_an_existing_high_risk_classification(self):
        state = self.store.read('demo')
        state = self.store.checkpoint('demo', state['generation'], {'risk': {
            'level': 'high', 'effects': ['auth'], 'reasons': ['Authorization impact discovered']}})
        with self.assertRaisesRegex(ValueError, 'Risk reduction'):
            self.store.checkpoint('demo', state['generation'], {'risk': self.risk})

    def test_idea_without_external_item_can_resume(self):
        state = self.store.read('demo')
        with patch('factory_external.parse_remote', return_value=self.config['code_host']), \
                patch('factory_external.Provider') as provider:
            result = dispatch(self.store, 'refresh', 'demo', state['generation'], {})
            self.assertEqual(result['status'], 'active')
            provider.assert_not_called()

    def test_local_head_race_cannot_push_an_unverified_commit(self):
        self.pass_stages()
        from factory_external import _git as real_git
        raced_head = []
        def racing_git(worktree, *args, **kwargs):
            if args and args[0] == 'push':
                (self.worktree / 'README.md').write_text('An unreviewed racing change\n')
                self.git(self.worktree, 'add', 'README.md')
                self.git(self.worktree, 'commit', '-m', 'Concurrent unreviewed edit')
                raced_head.append(self.git(self.worktree, 'rev-parse', 'HEAD'))
            return real_git(worktree, *args, **kwargs)
        state = self.store.read('demo')
        with patch('factory_external.Provider') as provider, \
                patch('factory_external.parse_remote', return_value=self.config['code_host']), \
                patch('factory_external._git', side_effect=racing_git):
            with self.assertRaisesRegex(ValueError, 'HEAD revision mismatch'):
                dispatch(self.store, 'publish', 'demo', state['generation'], {'title': 'PR', 'body': 'Summary'})
            provider.return_value.create_pull_request.assert_not_called()
        pushed = self.git(self.repo, 'ls-remote', 'origin', 'refs/heads/factory-demo').split()[0]
        self.assertEqual(pushed, self.head)
        self.assertNotEqual(pushed, raced_head[0])

    def test_separate_push_url_cannot_publish_to_an_unapproved_repository(self):
        self.pass_stages()
        other_remote = Path(self.temp.name) / 'unapproved.git'
        self.git(self.repo, 'init', '--bare', str(other_remote))
        self.git(self.repo, 'config', 'remote.origin.pushurl', str(other_remote))
        state = self.store.read('demo')
        def endpoint(url):
            return self.config['code_host'] if url == str(self.remote) else {'provider': 'github', 'repository': 'other/repo'}
        with patch('factory_external.Provider') as provider, patch('factory_external.parse_remote', side_effect=endpoint):
            with self.assertRaisesRegex(ValueError, 'Origin'):
                dispatch(self.store, 'publish', 'demo', state['generation'], {'title': 'PR', 'body': 'Summary'})
            provider.return_value.create_pull_request.assert_not_called()
        self.assertEqual(self.git(other_remote, 'for-each-ref'), '')

    def test_remote_target_base_drift_blocks_publication(self):
        self.pass_stages()
        other = Path(self.temp.name) / 'other'
        self.git(self.repo, 'worktree', 'add', '-b', 'advance-base', str(other), 'main')
        (other / 'README.md').write_text('Concurrent target-base change\n')
        self.git(other, 'add', 'README.md')
        self.git(other, 'commit', '-m', 'Advance target base')
        self.git(other, 'push', 'origin', 'HEAD:refs/heads/main')
        self.assertEqual(self.git(self.repo, 'rev-parse', 'main'), self.base)
        state = self.store.read('demo')
        with patch('factory_external.Provider') as provider, \
                patch('factory_external.parse_remote', return_value=self.config['code_host']):
            with self.assertRaisesRegex(ValueError, 'Remote target base changed'):
                dispatch(self.store, 'publish', 'demo', state['generation'], {'title': 'PR', 'body': 'Summary'})
            provider.return_value.create_pull_request.assert_not_called()
        self.assertEqual(self.store.read('demo')['checks'], {})
        self.assertEqual(self.store.read('demo')['status'], 'blocked')
        self.assertEqual(self.git(self.repo, 'ls-remote', 'origin', 'refs/heads/factory-demo'), '')

    def test_concurrent_remote_branch_is_not_overwritten(self):
        self.pass_stages()
        self.git(self.repo, 'push', 'origin', 'main:refs/heads/factory-demo')
        state = self.store.read('demo')
        with patch('factory_external.Provider') as provider, \
                patch('factory_external.parse_remote', return_value=self.config['code_host']):
            with self.assertRaisesRegex(ValueError, 'Concurrent remote'):
                dispatch(self.store, 'publish', 'demo', state['generation'], {'title': 'PR', 'body': 'Summary'})
            provider.return_value.create_pull_request.assert_not_called()
        self.assertEqual(self.git(self.repo, 'ls-remote', 'origin', 'refs/heads/factory-demo').split()[0], self.base)


if __name__ == '__main__':
    unittest.main()
