"""Public external-operation boundary; no authenticated CLI or network required."""
import hashlib
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'plugins/factory/lib'))
from factory_external import dispatch


class MemoryStore:
    def __init__(self):
        self.state = {'id': 'demo', 'generation': 1, 'stage': 'publish', 'status': 'active',
                      'approvalDigest': 'd' * 64, 'planDigest': 'd' * 64,
                      'revision': {'headSha': 'a' * 40, 'baseSha': 'b' * 40,
                                   'mergeBaseSha': 'c' * 40, 'remoteHeadSha': ''},
                      'source': {}, 'operations': {}, 'branch': 'factory-demo', 'worktree': '/repo'}
        execution = {'commands': [], 'publication': {'trackerBacklink': False}}
        digest = hashlib.sha256(json.dumps(execution, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
        self.state.update(execution=execution, executionDigest=digest, approvalExecutionDigest=digest)
        self.operations = []

    def read(self, ident):
        return self.state

    def config(self):
        return {'version': 2, 'tracker': {'provider': 'github', 'repository': 'owner/repo'},
                'code_host': {'provider': 'github', 'repository': 'owner/repo'}, 'base': 'main'}

    def validate_publish(self, ident):
        if self.state['stage'] != 'publish':
            raise ValueError('Review not completed')
        return self.state

    def operation(self, ident, generation, data):
        if generation != self.state['generation']:
            raise ValueError('stale generation')
        self.operations.append(data.copy())
        old = self.state['operations'].get(data['id'], {})
        self.state['operations'][data['id']] = {**old, **data}
        self.state['generation'] += 1
        return self.state

    def resume(self, ident, generation, data):
        self.resume_payload = data
        return self.state

    def advance(self, ident, generation):
        self.state['stage'] = 'done'
        self.state['status'] = 'done'
        return self.state


class ExternalTests(unittest.TestCase):
    def approved(self, action='create_item', args=None):
        request = {'action': action, 'args': args or {'title': 'Deliverable', 'body': 'Approved criteria'}}
        digest = hashlib.sha256(json.dumps(request, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
        return {**request, 'operationId': 'split-child-1', 'approvedRequestDigest': digest}

    def test_dirty_or_unpinned_refresh_defers_revision_freshness_to_recovery(self):
        for head, dirty in [('a' * 40, ' M tracked.py'), ('e' * 40, '')]:
            with self.subTest(head=head, dirty=dirty):
                store = MemoryStore()
                store.state['source'] = {'id': 8}
                with patch('factory_external.Provider') as provider, patch('factory_external._verify_origin') as origin, \
                        patch('factory_external._verify_remote_base') as base, patch('factory_external._remote_head') as remote, \
                        patch('factory_external._git', side_effect=[head, dirty]):
                    provider.return_value.read_requirement.return_value = {'id': 8, 'body': 'Requirement'}
                    result = dispatch(store, 'refresh', 'demo', 1, {})
                    self.assertEqual(result, store.state)
                    origin.assert_called_once()
                    base.assert_not_called()
                    remote.assert_not_called()
                self.assertEqual(store.resume_payload['source']['body'], 'Requirement')

    def test_clean_checkpoint_refresh_still_checks_remote_freshness(self):
        store = MemoryStore()
        with patch('factory_external._verify_origin') as origin, \
                patch('factory_external._verify_remote_base') as base, patch('factory_external._remote_head', return_value='e' * 40), \
                patch('factory_external._git', side_effect=['a' * 40, '']):
            with self.assertRaisesRegex(ValueError, 'Remote changed'):
                dispatch(store, 'refresh', 'demo', 1, {})
            origin.assert_called_once()
            base.assert_called_once()
        self.assertFalse(hasattr(store, 'resume_payload'))

    def test_legacy_done_refresh_never_reopens_or_changes_completed_operations(self):
        store = MemoryStore()
        for field in ('execution', 'executionDigest', 'approvalExecutionDigest'):
            store.state.pop(field)
        store.state.update(stage='done', status='done')
        store.state['operations']['legacy-publish'] = {'kind': 'publish', 'status': 'complete',
                                                       'request': {'head': 'a' * 40}, 'result': {'pr': 3}}
        before = json.loads(json.dumps(store.state))
        with patch('factory_external.Provider') as provider, patch('factory_external._git') as git:
            self.assertEqual(dispatch(store, 'refresh', 'demo', 1, {}), before)
            with self.assertRaisesRegex(ValueError, 'stopped or blocked'):
                dispatch(store, 'publish', 'demo', 1, {'title': 'PR', 'body': 'Summary', 'trackerBacklink': True})
            provider.assert_not_called()
            git.assert_not_called()
        self.assertEqual(store.state, before)
        self.assertEqual(store.operations, [])

    def test_review_gate_prevents_push_and_provider_calls(self):
        store = MemoryStore()
        store.state['stage'] = 'review'
        with patch('factory_external.Provider') as provider:
            with self.assertRaisesRegex(ValueError, 'Review not completed'):
                dispatch(store, 'publish', 'demo', 1, {'title': 'PR', 'body': 'Summary'})
            provider.assert_not_called()

    def test_final_publication_is_checkpointed_once_and_never_merges(self):
        store = MemoryStore()
        store.state['source'] = {'id': 8}
        live = {'id': 3, 'url': 'https://github.com/owner/repo/pull/3', 'state': 'open',
                'head': 'a' * 40, 'base': 'main', 'draft': False,
                'body': 'Summary <!-- factory:operation:publish-' + 'a' * 40 + '-pr -->'}
        with patch('factory_external.Provider') as provider, patch('factory_external._verify_origin'), \
                patch('factory_external._verify_remote_base'), patch('factory_external._remote_head', side_effect=['', 'a' * 40, 'a' * 40, 'a' * 40]), \
                patch('factory_external._git') as git:
            provider.return_value.find_pull_request.return_value = None
            provider.return_value.create_pull_request.return_value = live
            provider.return_value.read_pull_request.return_value = live
            result = dispatch(store, 'publish', 'demo', 1, {'title': 'PR', 'body': 'Summary'})
            self.assertEqual(result['stage'], 'done')
            provider.return_value.create_pull_request.assert_called_once_with(
                'factory-demo', 'PR', 'Summary', 'a' * 40, 'publish-' + 'a' * 40 + '-pr', item=8)
            provider.return_value.link_pull_request_item.assert_not_called()
            self.assertEqual(git.call_args.args[1:], ('push', 'origin', 'a' * 40 + ':refs/heads/factory-demo'))
        self.assertEqual([op['kind'] for op in store.operations if op['status'] == 'complete'], ['push', 'pr', 'publish'])
        self.assertEqual(store.operations[-1]['result']['prHeadSha'], 'a' * 40)

    def test_native_link_is_preflighted_and_persisted_without_tracker_comments(self):
        from factory_providers import Provider as RealProvider
        store = MemoryStore()
        source = {'provider': 'github', 'id': 8, 'url': 'https://github.com/owner/repo/issues/8'}
        store.state['source'] = source
        publication = {'trackerBacklink': False, 'githubIssueLink': True}
        store.state['execution']['publication'] = publication
        digest = hashlib.sha256(json.dumps(store.state['execution'], sort_keys=True, separators=(',', ':')).encode()).hexdigest()
        store.state.update(executionDigest=digest, approvalExecutionDigest=digest)
        target = {'provider': 'github', 'repository': 'owner/repo', 'id': 8,
                  'url': source['url'], 'closing': 'Closes #8'}
        live = {'provider': 'github', 'id': 3, 'url': 'https://github.com/owner/repo/pull/3', 'state': 'open',
                'head': 'a' * 40, 'base': 'main', 'draft': False,
                'body': '<!-- factory:start -->\nCloses #8\n\nSummary\n<!-- factory:end -->'}
        calls = []
        with patch('factory_external.Provider') as provider, patch('factory_external._verify_origin'), \
                patch('factory_external._verify_remote_base'), patch('factory_external._remote_head', side_effect=['', 'a' * 40, 'a' * 40, 'a' * 40]), \
                patch('factory_external._git', side_effect=lambda *args, **kw: calls.append('push')):
            provider.return_value.github_issue_link.side_effect = lambda value: (calls.append('native-preflight') or target)
            provider.return_value.verify_github_issue_link.side_effect = RealProvider(store.config()).verify_github_issue_link
            provider.return_value.find_pull_request.return_value = None
            provider.return_value.create_pull_request.return_value = live
            provider.return_value.read_pull_request.return_value = live
            result = dispatch(store, 'publish', 'demo', 1, {'title': 'PR', 'body': 'Summary'})
            self.assertEqual(result['stage'], 'done')
            self.assertEqual(calls[:2], ['native-preflight', 'push'])
            provider.return_value.create_pull_request.assert_called_once_with(
                'factory-demo', 'PR', 'Summary', 'a' * 40, 'publish-' + 'a' * 40 + '-pr', item=source, github_issue_link=True)
            provider.return_value.link_pull_request_item.assert_not_called()
            provider.return_value.verify_github_issue_link.assert_called_with(live, target)
        pr_request = next(op['request'] for op in store.operations if op['kind'] == 'pr' and op['status'] == 'pending')
        self.assertEqual(pr_request['publication'], publication)
        self.assertEqual(pr_request['githubIssue'], target)

    def test_native_link_reconciliation_and_cached_results_require_live_managed_closure(self):
        from factory_providers import Provider as RealProvider, ProviderError
        for status in ('complete', 'uncertain'):
            with self.subTest(status=status):
                store = MemoryStore()
                head, prefix = 'a' * 40, 'publish-' + 'a' * 40
                source = {'provider': 'github', 'id': 8, 'url': 'https://github.com/owner/repo/issues/8'}
                publication = {'trackerBacklink': False, 'githubIssueLink': True}
                store.state['source'] = source
                store.state['execution']['publication'] = publication
                digest = hashlib.sha256(json.dumps(store.state['execution'], sort_keys=True, separators=(',', ':')).encode()).hexdigest()
                store.state.update(executionDigest=digest, approvalExecutionDigest=digest)
                target = {'provider': 'github', 'repository': 'owner/repo', 'id': 8, 'url': source['url'], 'closing': 'Closes #8'}
                request = {'branch': 'factory-demo', 'head': head}
                marker = '<!-- factory:operation:' + prefix + '-pr -->'
                live = {'provider': 'github', 'id': 3, 'state': 'open', 'head': head, 'base': 'main', 'draft': False,
                        'body': '<!-- factory:start -->\nSummary\n' + marker + '\n<!-- factory:end -->'}
                store.state['operations'][prefix + '-push'] = {'kind': 'push', 'status': 'complete',
                    'request': request, 'result': {'remoteHeadSha': head}}
                store.state['operations'][prefix + '-pr'] = {'kind': 'pr', 'status': status,
                    'request': {**request, 'planDigest': 'd' * 64, 'executionDigest': digest,
                                'publication': publication, 'githubIssue': target, 'title': 'PR', 'body': 'Summary', 'item': source},
                    'result': {**live, 'body': live['body'].replace('Summary', 'Closes #8')}}
                with patch('factory_external.Provider') as provider, patch('factory_external._verify_origin'), \
                        patch('factory_external._verify_remote_base'), patch('factory_external._remote_head', return_value=head), \
                        patch('factory_external._git') as git:
                    provider.return_value.github_issue_link.return_value = target
                    provider.return_value.find_pull_request.return_value = live
                    provider.return_value.read_pull_request.return_value = live
                    provider.return_value.verify_github_issue_link.side_effect = RealProvider(store.config()).verify_github_issue_link
                    with self.assertRaises(ProviderError):
                        dispatch(store, 'publish', 'demo', 1, {'title': 'PR', 'body': 'Summary'})
                    provider.return_value.create_pull_request.assert_not_called()
                    provider.return_value.update_pull_request.assert_not_called()
                    git.assert_not_called()
                self.assertEqual(store.state['stage'], 'publish')
                self.assertEqual(store.state['operations'][prefix + '-pr']['status'], status)
                self.assertNotIn(prefix, store.state['operations'])

    def test_native_link_invalid_source_or_target_prevents_push(self):
        store = MemoryStore()
        store.state['execution']['publication']['githubIssueLink'] = True
        digest = hashlib.sha256(json.dumps(store.state['execution'], sort_keys=True, separators=(',', ':')).encode()).hexdigest()
        store.state.update(executionDigest=digest, approvalExecutionDigest=digest)
        with patch('factory_external.Provider') as provider, patch('factory_external._git') as git:
            provider.return_value.github_issue_link.side_effect = ValueError('Native link requires default target and valid source')
            with self.assertRaisesRegex(ValueError, 'Native link requires'):
                dispatch(store, 'publish', 'demo', 1, {'title': 'PR', 'body': 'Summary'})
            git.assert_not_called()
            provider.return_value.create_pull_request.assert_not_called()
        self.assertEqual(store.operations, [])

    def test_publication_pushes_and_reconciles_exact_64_character_head(self):
        store = MemoryStore()
        head = 'a' * 64
        store.state['revision']['headSha'] = head
        store.state['dependencies'] = [{'pr': 8}]
        live = {'id': 3, 'state': 'open', 'head': head, 'base': 'main', 'draft': False}
        remote_head = ''
        def git(worktree, *args, **kwargs):
            nonlocal remote_head
            if args[0] == 'merge-base':
                self.assertEqual(args, ('merge-base', '--is-ancestor', 'd' * 64, 'main'))
                return ''
            if args[0] == 'ls-remote':
                return remote_head + '\trefs/heads/factory-demo' if remote_head else ''
            self.assertEqual(args, ('push', 'origin', head + ':refs/heads/factory-demo'))
            remote_head = head
            return ''
        with patch('factory_external.Provider') as provider, patch('factory_external._verify_origin'), \
                patch('factory_external._verify_remote_base'), patch('factory_external._git', side_effect=git):
            provider.return_value.dependency_merged.return_value = {'merged': True, 'merge_commit': 'd' * 64}
            provider.return_value.find_pull_request.return_value = None
            provider.return_value.read_pull_request.return_value = live
            result = dispatch(store, 'publish', 'demo', 1, {'title': 'PR', 'body': 'Summary'})
        self.assertEqual(result['stage'], 'done')
        self.assertEqual(store.operations[-1]['result']['prHeadSha'], head)

    def test_republication_accepts_previous_owned_push_but_pushes_new_pinned_head(self):
        store = MemoryStore()
        previous, head = 'a' * 40, 'e' * 40
        store.state['revision']['headSha'] = head
        store.state['operations']['publish-' + previous + '-push'] = {
            'id': 'publish-' + previous + '-push', 'kind': 'push', 'status': 'complete',
            'planDigest': store.state['planDigest'],
            'revision': {**store.state['revision'], 'headSha': previous},
            'request': {'branch': 'factory-demo', 'head': previous},
            'result': {'remoteHeadSha': previous}}
        live = {'id': 3, 'state': 'open', 'head': head, 'base': 'main', 'draft': False}
        with patch('factory_external.Provider') as provider, patch('factory_external._verify_origin'), \
                patch('factory_external._verify_remote_base'), \
                patch('factory_external._remote_head', side_effect=[previous, head, head, head]), \
                patch('factory_external._git') as git:
            provider.return_value.find_pull_request.return_value = None
            provider.return_value.read_pull_request.return_value = live
            result = dispatch(store, 'publish', 'demo', 1, {'title': 'PR', 'body': 'Summary'})
            self.assertEqual(result['stage'], 'done')
            git.assert_called_once_with('/repo', 'push', 'origin', head + ':refs/heads/factory-demo')

    def test_clean_refresh_accepts_previous_confirmed_owned_push(self):
        store = MemoryStore()
        previous, head = 'a' * 40, 'e' * 40
        store.state['revision']['headSha'] = head
        store.state['operations']['publish-' + previous + '-push'] = {
            'kind': 'push', 'status': 'complete', 'planDigest': store.state['planDigest'],
            'revision': {**store.state['revision'], 'headSha': previous},
            'request': {'branch': 'factory-demo', 'head': previous}, 'result': {'remoteHeadSha': previous}}
        with patch('factory_external._verify_origin'), patch('factory_external._verify_remote_base') as base, \
                patch('factory_external._remote_head', return_value=previous), \
                patch('factory_external._git', side_effect=[head, '']):
            result = dispatch(store, 'refresh', 'demo', 1, {})
            self.assertEqual(result, store.state)
            base.assert_called_once()
        self.assertEqual(store.resume_payload, {'source': {}})

    def test_uncertain_current_push_is_reconciled_without_pushing_again(self):
        store = MemoryStore()
        head = 'a' * 40
        store.state['operations']['publish-' + head + '-push'] = {
            'kind': 'push', 'status': 'uncertain',
            'request': {'branch': 'factory-demo', 'head': head}}
        live = {'id': 3, 'state': 'open', 'head': head, 'base': 'main', 'draft': False}
        with patch('factory_external.Provider') as provider, patch('factory_external._verify_origin'), \
                patch('factory_external._verify_remote_base'), \
                patch('factory_external._remote_head', return_value=head), patch('factory_external._git') as git:
            provider.return_value.find_pull_request.return_value = None
            provider.return_value.read_pull_request.return_value = live
            result = dispatch(store, 'publish', 'demo', 1, {'title': 'PR', 'body': 'Summary'})
            self.assertEqual(result['stage'], 'done')
            git.assert_not_called()
        self.assertEqual(store.state['operations']['publish-' + head + '-push']['status'], 'complete')

    def test_publish_payload_cannot_enable_tracker_backlink(self):
        store = MemoryStore()
        store.state['source'] = {'id': 8}
        live = {'id': 3, 'state': 'open', 'head': 'a' * 40, 'base': 'main', 'draft': False}
        with patch('factory_external.Provider') as provider, patch('factory_external._verify_origin'), \
                patch('factory_external._verify_remote_base'), patch('factory_external._remote_head', side_effect=['', 'a' * 40, 'a' * 40, 'a' * 40]), \
                patch('factory_external._git'):
            provider.return_value.find_pull_request.return_value = None
            provider.return_value.read_pull_request.return_value = live
            dispatch(store, 'publish', 'demo', 1, {'title': 'PR', 'body': 'Summary',
                     'trackerBacklink': True, 'githubIssueLink': True,
                     'publication': {'trackerBacklink': True, 'githubIssueLink': True}})
            provider.return_value.link_pull_request_item.assert_not_called()
            provider.return_value.github_issue_link.assert_not_called()

    def test_approved_backlink_is_separate_and_bound_to_execution(self):
        store = MemoryStore()
        store.state['source'] = {'id': 8}
        execution = {'commands': [], 'publication': {'trackerBacklink': True}}
        digest = hashlib.sha256(json.dumps(execution, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
        store.state.update(execution=execution, executionDigest=digest, approvalExecutionDigest=digest)
        live = {'id': 3, 'state': 'open', 'head': 'a' * 40, 'base': 'main', 'draft': False}
        with patch('factory_external.Provider') as provider, patch('factory_external._verify_origin'), \
                patch('factory_external._verify_remote_base'), patch('factory_external._remote_head', side_effect=['', 'a' * 40, 'a' * 40, 'a' * 40]), \
                patch('factory_external._git'):
            provider.return_value.find_pull_request.return_value = None
            provider.return_value.read_pull_request.return_value = live
            dispatch(store, 'publish', 'demo', 1, {'title': 'PR', 'body': 'Summary'})
            provider.return_value.create_pull_request.assert_called_once_with(
                'factory-demo', 'PR', 'Summary', 'a' * 40, 'publish-' + 'a' * 40 + '-pr', item=8)
            provider.return_value.link_pull_request_item.assert_called_once_with(
                3, 8, 'a' * 40, 'publish-' + 'a' * 40 + '-link')
        for operation in store.state['operations'].values():
            if operation['kind'] in ('pr', 'pr-link', 'publish'):
                self.assertEqual(operation['request']['publication'], {'trackerBacklink': True})
                self.assertEqual(operation['request']['executionDigest'], digest)
                self.assertEqual(operation['request']['planDigest'], 'd' * 64)

    def test_uncertain_backlink_does_not_resend_or_rewrite_completed_pr(self):
        store = MemoryStore()
        store.state['source'] = {'id': 8}
        execution = {'commands': [], 'publication': {'trackerBacklink': True}}
        digest = hashlib.sha256(json.dumps(execution, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
        store.state.update(execution=execution, executionDigest=digest, approvalExecutionDigest=digest)
        head = 'a' * 40
        live = {'id': 3, 'state': 'open', 'head': head, 'base': 'main', 'draft': False}
        with patch('factory_external.Provider') as provider, patch('factory_external._verify_origin'), \
                patch('factory_external._verify_remote_base'), patch('factory_external._remote_head', side_effect=['', head, head, head, head]), \
                patch('factory_external._git') as git:
            provider.return_value.find_pull_request.return_value = None
            provider.return_value.read_pull_request.return_value = live
            provider.return_value.link_pull_request_item.side_effect = TimeoutError('response lost')
            with self.assertRaisesRegex(ValueError, 'reconcile'):
                dispatch(store, 'publish', 'demo', 1, {'title': 'PR', 'body': 'Summary'})
            completed_pr = json.loads(json.dumps(store.state['operations']['publish-' + head + '-pr']))
            writes = len(store.operations)
            with self.assertRaisesRegex(ValueError, 'Unknown external outcome'):
                dispatch(store, 'publish', 'demo', store.state['generation'], {'title': 'PR', 'body': 'Summary'})
            self.assertEqual(len(store.operations), writes)
            self.assertEqual(store.state['operations']['publish-' + head + '-pr'], completed_pr)
            provider.return_value.create_pull_request.assert_called_once()
            provider.return_value.link_pull_request_item.assert_called_once()
            git.assert_called_once()
        self.assertEqual(store.state['operations']['publish-' + head + '-link']['status'], 'uncertain')

    def test_execution_approval_mismatch_never_mutates(self):
        for approved, stored in [('e' * 64, 'f' * 64), ('e' * 64, 'e' * 64), (None, None)]:
            with self.subTest(approved=approved, stored=stored):
                store = MemoryStore()
                store.state.update(execution={'commands': [], 'publication': {'trackerBacklink': True}},
                                   executionDigest=stored, approvalExecutionDigest=approved)
                with patch('factory_external.Provider') as provider:
                    with self.assertRaisesRegex(ValueError, 'execution.*approved'):
                        dispatch(store, 'publish', 'demo', 1, {'title': 'PR', 'body': 'Summary'})
                    provider.assert_not_called()
                self.assertEqual(store.operations, [])

    def test_external_requires_approval_for_exact_payload(self):
        store = MemoryStore()
        payload = self.approved()
        payload['args']['body'] = 'Unapproved scope'
        with patch('factory_external.Provider') as provider:
            with self.assertRaisesRegex(ValueError, 'must be approved'):
                dispatch(store, 'external', 'demo', 1, payload)
            provider.assert_not_called()
        self.assertEqual(store.operations, [])

    def test_completed_item_operation_is_not_created_twice(self):
        store = MemoryStore()
        payload = self.approved()
        with patch('factory_external.Provider') as provider:
            provider.return_value.create_item.return_value = {'id': 17, 'title': 'Deliverable'}
            first = dispatch(store, 'external', 'demo', 1, payload)
            second = dispatch(store, 'external', 'demo', store.state['generation'], payload)
            self.assertEqual(first['result'], second['result'])
            provider.return_value.create_item.assert_called_once()
        self.assertEqual([o['status'] for o in store.operations], ['pending', 'complete'])

    def test_uncertain_create_is_read_not_resent(self):
        store = MemoryStore()
        payload = self.approved()
        with patch('factory_external.Provider') as provider:
            provider.return_value.create_item.side_effect = TimeoutError('response lost')
            with self.assertRaisesRegex(ValueError, 'reconcile'):
                dispatch(store, 'external', 'demo', 1, payload)
            provider.return_value.find_item.return_value = None
            with self.assertRaisesRegex(ValueError, 'Unknown external outcome'):
                dispatch(store, 'external', 'demo', store.state['generation'], payload)
            provider.return_value.create_item.assert_called_once()
            provider.return_value.find_item.assert_called_once_with('split-child-1')
        self.assertEqual(store.operations[-1]['status'], 'uncertain')

    def test_reconciliation_requires_original_content_not_only_title(self):
        store = MemoryStore()
        payload = self.approved()
        store.state['operations']['split-child-1'] = {'id': 'split-child-1', 'kind': 'create_item',
            'status': 'uncertain', 'request': {'action': payload['action'], 'args': payload['args']}}
        with patch('factory_external.Provider') as provider:
            provider.return_value.find_item.return_value = {'id': 17, 'title': 'Deliverable', 'body': 'Different scope'}
            with self.assertRaisesRegex(ValueError, 'Unknown external outcome'):
                dispatch(store, 'external', 'demo', 1, payload)
            provider.return_value.create_item.assert_not_called()

    def test_dependency_must_be_merged_not_only_marked_integrated(self):
        store = MemoryStore()
        store.state['dependencies'] = [{'pr': 14, 'integrated': True}]
        with patch('factory_external.Provider') as provider:
            provider.return_value.dependency_merged.return_value = {'merged': False}
            with self.assertRaisesRegex(ValueError, 'Prerequisite'):
                dispatch(store, 'publish', 'demo', 1, {'title': 'PR', 'body': 'Summary'})
            provider.return_value.create_pull_request.assert_not_called()

    def test_stale_generation_and_paused_state_never_mutate(self):
        store = MemoryStore()
        with self.assertRaisesRegex(ValueError, 'Stale generation'):
            dispatch(store, 'external', 'demo', 0, self.approved())
        store.state['status'] = 'paused'
        with self.assertRaisesRegex(ValueError, 'stopped or blocked'):
            dispatch(store, 'external', 'demo', 1, self.approved())
        self.assertEqual(store.operations, [])


if __name__ == '__main__':
    unittest.main()
