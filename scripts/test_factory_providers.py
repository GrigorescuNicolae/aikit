"""Provider boundary tests. All CLI execution is replaced at the subprocess seam."""
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from subprocess import CompletedProcess

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'plugins/factory/lib'))
import factory_providers as p


def config(tracker='github', host='github'):
    endpoints = {'github': {'provider': 'github', 'repository': 'owner/repo'},
                 'ado': {'provider': 'ado', 'organization': 'https://dev.azure.com/acme',
                         'project': 'Product Team', 'repository': 'service'}}
    t = dict(endpoints[tracker])
    if tracker == 'ado':
        t.pop('repository')
    return {'version': 2, 'tracker': t, 'code_host': endpoints[host], 'base': 'main'}


class ProviderTests(unittest.TestCase):
    def test_github_issue_link_preflight_returns_canonical_same_and_cross_repo_targets(self):
        for repository, closing in [('owner/repo', 'Closes #7'), ('tracker/tasks', 'Closes tracker/tasks#7')]:
            with self.subTest(repository=repository):
                settings = config()
                settings['tracker']['repository'] = repository
                source = {'provider': 'github', 'repository': repository, 'ref': '7', 'id': 7,
                          'url': 'https://github.com/' + repository + '/issues/7'}
                with self.cli([{'number': 7}, [[]], {'default_branch': 'main'}]):
                    target = p.Provider(settings).github_issue_link(source)
                self.assertEqual(target, {'provider': 'github', 'repository': repository, 'id': 7,
                                          'url': source['url'], 'closing': closing})
                self.assertTrue(all(args[args.index('--method') + 1] == 'GET' for args, _ in self.calls))
                self.assertIn('repos/owner/repo', self.calls[-1][0])

    def test_github_issue_link_rejects_inconsistent_or_untyped_sources_without_reads(self):
        source = {'provider': 'github', 'repository': 'owner/repo', 'ref': 7, 'id': 7,
                  'url': 'https://github.com/owner/repo/issues/7'}
        bad = [None, 7, {}, {'id': 7}, {**source, 'provider': 'ado'},
               {**source, 'repository': 'other/repo'}, {**source, 'organization': 'other'},
               {**source, 'project': 'other'}, {**source, 'ref': 8}, {**source, 'id': 8},
               {**source, 'url': 'https://github.com/owner/repo/issues/8'},
               {**source, 'url': 'https://github.com/other/repo/issues/7'},
               {**source, 'ref': {'id': 7, 'ref': 8}}, {**source, 'url': 7},
               {**source, 'id': True}, {**source, 'ref': None}]
        with patch('subprocess.run') as run:
            for item in bad:
                with self.subTest(source=item), self.assertRaises(p.ProviderError):
                    p.Provider(config()).github_issue_link(item)
            for tracker, host in [('github', 'ado'), ('ado', 'github'), ('ado', 'ado')]:
                with self.subTest(tracker=tracker, host=host), self.assertRaises(p.ProviderError):
                    p.Provider(config(tracker, host)).github_issue_link(source)
            self.assertEqual(run.call_count, 0)

    def test_github_issue_link_requires_real_issue_and_readable_default_base(self):
        source = {'provider': 'github', 'ref': 7}
        for responses in [[{'number': 7, 'pull_request': {}}],
                          [{'number': 8}, [[]]],
                          [{'number': 7}, [[]], {'default_branch': 'release'}],
                          [{'number': 7}, [[]], {}], [TimeoutError()],
                          [{'number': 7}, [[]], TimeoutError()]]:
            with self.subTest(responses=responses), self.cli(responses):
                with self.assertRaises(p.ProviderError):
                    p.Provider(config()).github_issue_link(source)
                self.assertTrue(all(args[args.index('--method') + 1] == 'GET' for args, _ in self.calls))

    def test_github_issue_link_verification_requires_exact_line_in_unique_managed_section(self):
        provider = p.Provider(config())
        target = {'provider': 'github', 'repository': 'owner/repo', 'id': 7,
                  'url': 'https://github.com/owner/repo/issues/7', 'closing': 'Closes #7'}
        managed = '<!-- factory:start -->\nCloses #7\n\nVerified\n\n<!-- factory:operation:create-1 -->\n<!-- factory:end -->'
        with patch('subprocess.run') as run:
            provider.verify_github_issue_link({'provider': 'github', 'body': managed + '\nHuman outro'}, target)
            for body in ['Closes #7', 'Human intro\n' + managed, '```\n' + managed, '<!--\n' + managed,
                         managed.replace('Closes #7\n\nVerified', 'Verified\n\nCloses #7'),
                         managed.replace('Closes #7', ''),
                         managed.replace('Closes #7', 'Closes #8'),
                         managed.replace('Closes #7', 'Closes owner/repo#7'),
                         managed.replace('Closes #7', 'Closes #7\nFixes #8'),
                         managed + '\nCloses #7', managed + managed,
                         managed.replace('<!-- factory:end -->', ''),
                         '<!-- factory:end -->\nCloses #7\n<!-- factory:start -->',
                         'Closes #7\n' + managed.replace('Closes #7', '')]:
                with self.subTest(body=body), self.assertRaises(p.ProviderError) as error:
                    provider.verify_github_issue_link({'provider': 'github', 'body': body}, target)
                self.assertEqual(error.exception.code, 'gate')
            with self.assertRaises(p.ProviderError):
                provider.verify_github_issue_link({'provider': 'github', 'body': managed},
                                                  {**target, 'closing': 'Closes #8'})
            self.assertEqual(run.call_count, 0)

    def test_native_github_issue_link_create_generates_same_and_cross_repo_closure(self):
        for repository, closing in [('owner/repo', 'Closes #7'), ('tracker/tasks', 'Closes tracker/tasks#7')]:
            with self.subTest(repository=repository):
                settings = config()
                settings['tracker']['repository'] = repository
                source = {'provider': 'github', 'repository': repository, 'ref': 7}
                managed = ('<!-- factory:start -->\n' + closing + '\n\nVerified\n\nRelated item: https://github.com/' + repository
                           + '/issues/7\n\n<!-- factory:operation:publish-1 -->\n<!-- factory:end -->')
                created = self.gh_pr(body=managed)
                with self.cli([{'number': 7}, [[]], {'default_branch': 'main'},
                               [[]], {'object': {'sha': 'a' * 40}}, created, created]):
                    result = p.Provider(settings).create_pull_request(
                        'feature', 'Result', 'Verified', 'a' * 40, 'publish-1', item=source, github_issue_link=True)
                self.assertEqual(result['body'], managed)
                writes = [(args, kwargs) for args, kwargs in self.calls if args[args.index('--method') + 1] == 'POST']
                self.assertEqual(len(writes), 1)
                self.assertEqual(json.loads(writes[0][1]['input'])['body'], managed)

    def test_native_github_issue_link_update_replaces_owned_section_and_preserves_human_text(self):
        for repository, closing in [('owner/repo', 'Closes #7'), ('tracker/tasks', 'Closes tracker/tasks#7')]:
            with self.subTest(repository=repository):
                settings = config()
                settings['tracker']['repository'] = repository
                source = {'provider': 'github', 'repository': repository, 'ref': 7}
                original = ('Human before\n<!-- factory:start -->\nOld evidence\n\n' + closing
                            + '\n<!-- factory:operation:create-1 -->\n<!-- factory:end -->\nHuman after')
                updated = ('<!-- factory:start -->\n' + closing + '\n\nNew evidence\n\nRelated item: https://github.com/'
                           + repository + '/issues/7'
                           + '\n\n<!-- factory:operation:edit-1 -->\n<!-- factory:operation:create-1 -->\n<!-- factory:end -->\n\nHuman before\n\nHuman after')
                with self.cli([{'number': 7}, [[]], {'default_branch': 'main'}, self.gh_pr(body=original),
                               self.gh_pr(body=updated), self.gh_pr(body=updated)]):
                    result = p.Provider(settings).update_pull_request(
                        10, 'New evidence', 'a' * 40, 'edit-1', item=source, github_issue_link=True)
                self.assertEqual(result['body'], updated)
                payload = json.loads(self.calls[-2][1]['input'])
                self.assertEqual(payload['body'], updated)
                self.assertEqual(updated.splitlines().count(closing), 1)

    def test_native_closure_precedes_unclosed_prose_and_human_markdown_context(self):
        source = {'provider': 'github', 'ref': 7}
        for unclosed in ['```python\nunfinished', '<!-- unfinished']:
            for operation in ('create', 'update'):
                with self.subTest(unclosed=unclosed, operation=operation):
                    managed = ('<!-- factory:start -->\nCloses #7\n\n' + unclosed
                               + '\n\nRelated item: https://github.com/owner/repo/issues/7'
                               + '\n\n<!-- factory:operation:publish-1 -->\n<!-- factory:end -->')
                    before, after = unclosed + '\nHuman before\n', '\nHuman after'
                    original = before + '<!-- factory:start -->\nOld\n<!-- factory:end -->' + after
                    expected = managed if operation == 'create' else managed + '\n\n' + before + after
                    prefix = [{'number': 7}, [[]], {'default_branch': 'main'}]
                    responses = (prefix + [[[]], {'object': {'sha': 'a' * 40}}, self.gh_pr(body=expected), self.gh_pr(body=expected)]
                                 if operation == 'create' else prefix + [self.gh_pr(body=original), {}, self.gh_pr(body=expected)])
                    with self.cli(responses):
                        provider = p.Provider(config())
                        if operation == 'create':
                            result = provider.create_pull_request('feature', 'Result', unclosed, 'a' * 40,
                                                                 'publish-1', item=source, github_issue_link=True)
                        else:
                            result = provider.update_pull_request(10, unclosed, 'a' * 40, 'publish-1',
                                                                 item=source, github_issue_link=True)
                    self.assertEqual(result['body'], expected)
                    payload = next(json.loads(kwargs['input']) for args, kwargs in self.calls
                                   if args[args.index('--method') + 1] in ('POST', 'PATCH'))
                    self.assertEqual(payload['body'], expected)
                    if operation == 'update':
                        self.assertEqual(payload['body'].split('<!-- factory:end -->', 1)[1], '\n\n' + before + after)
        with self.cli([{'number': 7}, [[]], {'default_branch': 'main'}, self.gh_pr(body='```\nHuman only'), {},
                       self.gh_pr(body=managed + '\n\n```\nHuman only')]):
            provider.update_pull_request(10, unclosed, 'a' * 40, 'publish-1', item=source, github_issue_link=True)
        self.assertEqual(json.loads(self.calls[-2][1]['input'])['body'], managed + '\n\n```\nHuman only')

    def test_native_github_link_checks_existing_operation_markers_instead_of_trusting_them(self):
        source = {'provider': 'github', 'ref': 7}
        marker = '<!-- factory:operation:publish-1 -->'
        managed = '<!-- factory:start -->\nCloses #7\n\nVerified\n\n' + marker + '\n<!-- factory:end -->'
        for body in [marker, managed.replace('Closes #7', 'Closes #8'),
                     'Closes #7\n' + managed.replace('Closes #7', ''), managed + managed]:
            for operation in ('create', 'update'):
                for state in (['open', 'closed', 'merged'] if operation == 'create' else ['open']):
                    with self.subTest(body=body, operation=operation, state=state):
                        row = self.gh_pr(body=body, state='closed' if state == 'merged' else state,
                                         merged=state == 'merged')
                        responses = [{'number': 7}, [[]], {'default_branch': 'main'},
                                     [[row]] if operation == 'create' else row]
                        with self.cli(responses), self.assertRaises(p.ProviderError) as error:
                            provider = p.Provider(config())
                            if operation == 'create':
                                provider.create_pull_request('feature', 'Result', 'Verified', 'a' * 40,
                                                             'publish-1', item=source, github_issue_link=True)
                            else:
                                provider.update_pull_request(10, 'Verified', 'a' * 40, 'publish-1',
                                                             item=source, github_issue_link=True)
                        self.assertEqual(error.exception.code, 'gate')
                        self.assertTrue(all(args[args.index('--method') + 1] == 'GET' for args, _ in self.calls))
        for operation in ('create', 'update'):
            with self.subTest(valid_retry=operation):
                row = self.gh_pr(body=managed)
                with self.cli([{'number': 7}, [[]], {'default_branch': 'main'},
                               [[row]] if operation == 'create' else row]):
                    provider = p.Provider(config())
                    if operation == 'create':
                        result = provider.create_pull_request('feature', 'Result', 'Verified', 'a' * 40,
                                                              'publish-1', item=source, github_issue_link=True)
                    else:
                        result = provider.update_pull_request(10, 'Verified', 'a' * 40, 'publish-1',
                                                              item=source, github_issue_link=True)
                self.assertEqual(result['body'], managed)
                self.assertTrue(all(args[args.index('--method') + 1] == 'GET' for args, _ in self.calls))

    def test_native_github_link_requires_postwrite_closure_readback(self):
        source = {'provider': 'github', 'ref': 7}
        for operation in ('create', 'update'):
            for body in ['<!-- factory:operation:publish-1 -->',
                         '<!-- factory:start -->\nCloses #8\n<!-- factory:end -->']:
                with self.subTest(operation=operation, body=body):
                    prefix = [{'number': 7}, [[]], {'default_branch': 'main'}]
                    responses = (prefix + [[[]], {'object': {'sha': 'a' * 40}}, self.gh_pr(), self.gh_pr(body=body)]
                                 if operation == 'create' else prefix + [self.gh_pr(), {}, self.gh_pr(body=body)])
                    with self.cli(responses), self.assertRaises(p.ProviderError) as error:
                        provider = p.Provider(config())
                        if operation == 'create':
                            provider.create_pull_request('feature', 'Result', 'Verified', 'a' * 40, 'publish-1',
                                                         item=source, github_issue_link=True)
                        else:
                            provider.update_pull_request(10, 'Verified', 'a' * 40, 'publish-1',
                                                         item=source, github_issue_link=True)
                    self.assertEqual(error.exception.code, 'gate')
                    self.assertEqual(sum(args[args.index('--method') + 1] != 'GET' for args, _ in self.calls), 1)

    def test_native_github_link_cannot_enable_agent_authored_closures_or_nonboolean_permission(self):
        source = {'provider': 'github', 'ref': 7}
        provider = p.Provider(config())
        with patch('subprocess.run') as run:
            for text in ['Closes #7', 'fixes #8', 'resolves tracker/tasks#2',
                         'Closing https://github.com/owner/repo/issues/7', '<!-- factory:start -->']:
                for operation in ('create', 'update'):
                    with self.subTest(text=text, operation=operation), self.assertRaises(p.ProviderError):
                        if operation == 'create':
                            provider.create_pull_request('feature', 'Result', text, 'a' * 40, 'publish-1',
                                                         item=source, github_issue_link=True)
                        else:
                            provider.update_pull_request(10, text, 'a' * 40, 'publish-1',
                                                         item=source, github_issue_link=True)
                with self.subTest(title=text), self.assertRaises(p.ProviderError):
                    provider.create_pull_request('feature', text, 'Verified', 'a' * 40, 'publish-1',
                                                 item=source, github_issue_link=True)
            for permission in [None, 1, 'Closes #7', {'closing': 'Closes #7'}]:
                with self.subTest(permission=permission), self.assertRaises(p.ProviderError):
                    provider.create_pull_request('feature', 'Result', 'Verified', 'a' * 40, 'publish-1',
                                                 item=source, github_issue_link=permission)
            self.assertEqual(run.call_count, 0)

    def test_requirement_reads_reject_pull_request_masquerades_and_malformed_issue_responses(self):
        for row in [{'number': 7, 'pull_request': {}}, {'number': 7, 'pull_request': None},
                    {}, [], {'number': True}, {'number': '7'}, {'number': 8}]:
            with self.subTest(row=row), self.cli([row]):
                with self.assertRaises(p.ProviderError):
                    p.Provider(config()).read_requirement(7)
        with self.cli([{'number': 7}, [[]], {'default_branch': 'main'}]):
            self.assertEqual(p.Provider(config()).github_issue_link({'provider': 'github', 'ref': 7})['id'], 7)

    def test_cloud_remotes_and_independent_config(self):
        cases = {
            'https://github.com/owner/repo.git': {'provider': 'github', 'repository': 'owner/repo'},
            'git@github.com:owner/repo.git': {'provider': 'github', 'repository': 'owner/repo'},
            'ssh://git@ssh.dev.azure.com/v3/acme/Product%20Team/service':
                {'provider': 'ado', 'organization': 'https://dev.azure.com/acme', 'project': 'Product Team', 'repository': 'service'},
            'https://acme@dev.azure.com/acme/Product%20Team/_git/service':
                {'provider': 'ado', 'organization': 'https://dev.azure.com/acme', 'project': 'Product Team', 'repository': 'service'},
            'https://acme@acme.visualstudio.com/Product%20Team/_git/service':
                {'provider': 'ado', 'organization': 'https://dev.azure.com/acme', 'project': 'Product Team', 'repository': 'service'},
            'https://acme.visualstudio.com/Product%20Team/_git/service':
                {'provider': 'ado', 'organization': 'https://dev.azure.com/acme', 'project': 'Product Team', 'repository': 'service'},
        }
        for remote, expected in cases.items():
            self.assertEqual(p.parse_remote(remote), expected)
        self.assertEqual(p.Provider(config('github', 'ado')).config['tracker']['provider'], 'github')
        for remote in ['https://server/tfs/project/_git/repo', 'https://token@github.com/o/r',
                       'https://acme:PAT@dev.azure.com/acme/p/_git/r',
                       'https://PAT@dev.azure.com/acme/p/_git/r',
                       'https://acme@other.example/acme/p/_git/r',
                       'https://github.com/o/../r', 'git@ssh.dev.azure.com:v3/acme/p/../../x']:
            with self.assertRaises(p.ProviderError):
                p.parse_remote(remote)
        for bad in [{'version': 1}, {**config(), 'token': 'secret'}]:
            with self.assertRaises(p.ProviderError):
                p.Provider(bad)

    def cli(self, responses):
        queue = iter(responses)
        self.calls = []
        self.payloads = []
        def run(args, **kwargs):
            self.calls.append((args, kwargs))
            if '--in-file' in args:
                self.payloads.append(json.loads(Path(args[args.index('--in-file') + 1]).read_text()))
            value = next(queue)
            if isinstance(value, Exception):
                raise value
            return CompletedProcess(args, 0, json.dumps(value), '')
        return patch('subprocess.run', side_effect=run)

    def test_github_requirement_reads_all_comments_from_tracker_not_code_host(self):
        with self.cli([{'number': 12, 'title': 'Need', 'body': 'Original', 'updated_at': 'r1', 'state': 'open', 'html_url': 'https://github.com/owner/repo/issues/12'},
                       [[{'id': 1, 'body': 'First'}], [{'id': 2, 'body': 'Second'}]]]):
            item = p.Provider(config('github', 'ado')).read_requirement('https://github.com/owner/repo/issues/12')
        self.assertEqual((item['id'], item['title'], item['body'], item['revision']), (12, 'Need', 'Original', 'r1'))
        self.assertEqual([c['body'] for c in item['comments']], ['First', 'Second'])
        for args, kwargs in self.calls:
            self.assertEqual(args[:2], ['gh', 'api'])
            self.assertIn('--hostname', args)
            self.assertIn('github.com', args)
            self.assertFalse(kwargs.get('shell', False))
        self.assertIn('--paginate', self.calls[1][0])
        with self.assertRaises(p.ProviderError):
            p.Provider(config()).read_requirement('https://github.com/other/repo/issues/12')

    def test_ado_requirement_paginates_and_scopes_every_read(self):
        with self.cli([{'id': 7, 'rev': 3, 'fields': {'System.Title': 'Need', 'System.Description': '<p>Original</p>', 'System.TeamProject': 'Product Team'}},
                       {'comments': [{'id': 1, 'text': 'First'}], 'continuationToken': 'next'},
                       {'comments': [{'id': 2, 'text': 'Second'}]}]):
            item = p.Provider(config('ado', 'github')).read_requirement(7)
        self.assertEqual(item['revision'], 3)
        self.assertEqual([c['body'] for c in item['comments']], ['First', 'Second'])
        self.assertIn('continuationToken=next', self.calls[-1][0])
        for args, kwargs in self.calls:
            self.assertEqual(args[:3], ['az', 'devops', 'invoke'])
            self.assertIn('https://dev.azure.com/acme', args)
            self.assertIn('project=Product Team', args)
            self.assertEqual(kwargs['env']['AZURE_EXTENSION_USE_DYNAMIC_INSTALL'], 'no')

    def test_errors_do_not_expose_cli_credentials_or_retry(self):
        with patch('subprocess.run', return_value=CompletedProcess([], 1, 'token=SECRET', 'Bearer SECRET')) as run:
            with self.assertRaises(p.ProviderError) as error:
                p.Provider(config()).read_requirement(2)
        self.assertNotIn('SECRET', str(error.exception))
        self.assertEqual(run.call_count, 1)

    def test_issue_create_reconciles_marker_and_never_retries_unknown_write(self):
        provider = p.Provider(config())
        with self.cli([[[{'number': 4, 'title': 'Found', 'body': '<!-- factory:operation:split-1 -->'}]]]):
            self.assertEqual(provider.create_item('Title', 'Text', 'split-1')['id'], 4)
        self.assertEqual(len(self.calls), 1)
        with self.cli([[[]], {'number': 5, 'title': '$(touch /tmp/no)', 'body': 'Text'}]):
            self.assertEqual(provider.create_item('$(touch /tmp/no)', 'Text', 'split-2')['id'], 5)
        self.assertEqual(json.loads(self.calls[-1][1]['input'])['title'], '$(touch /tmp/no)')
        with self.cli([[[]], TimeoutError('secret')]):
            with self.assertRaises(p.UnknownOutcome):
                provider.create_item('Title', 'Text', 'split-3')
        self.assertEqual(len(self.calls), 2)

    def test_ado_create_uses_available_item_type_and_safe_html(self):
        provider = p.Provider(config('ado', 'github'))
        with self.cli([{'workItems': []}, {'value': [{'name': 'Product Backlog Item'}]},
                       {'id': 8, 'rev': 1, 'fields': {'System.Title': 'Title'}}]):
            result = provider.create_item('Title', '<script>untrusted</script>', 'split-1', item_type='Product Backlog Item')
        self.assertEqual(result['id'], 8)
        args = self.calls[-1][0]
        self.assertEqual(args[:4], ['az', 'boards', 'work-item', 'create'])
        self.assertIn('--project', args)
        description = next(a for a in args if a.startswith('--description='))
        self.assertIn('&lt;script&gt;', description)
        self.assertNotIn('<script>', description)

    def test_item_updates_are_additive_and_reconcile_comments(self):
        provider = p.Provider(config())
        row = {'number': 1, 'body': 'Human original'}
        with self.cli([row, [[]], {'id': 3, 'body': 'Addition'}]):
            result = provider.update_item(1, 'Addition', 'add-1')
        payload = json.loads(self.calls[-1][1]['input'])
        self.assertEqual(payload['body'], 'Addition\n\n<!-- factory:operation:add-1 -->')
        self.assertIn('issues/1/comments', self.calls[-1][0][-3])
        self.assertEqual(result['id'], 3)
        with self.cli([row, [[{'id': 3, 'body': payload['body']}]]]):
            self.assertEqual(provider.update_item(1, 'Addition', 'add-1')['id'], 3)
        self.assertEqual(len(self.calls), 2)

    def test_ado_parent_relation_is_available_and_revision_guarded(self):
        provider = p.Provider(config('ado'))
        child = {'id': 2, 'rev': 9, 'fields': {}, 'relations': []}
        with self.cli([child, {'comments': []}, {'value': [{'referenceName': 'System.LinkTypes.Hierarchy-Reverse', 'name': 'Parent', 'attributes': {'enabled': True}}]}, {'id': 2}]):
            provider.link_items(2, 1, 'System.LinkTypes.Hierarchy-Reverse', 'relation-1')
        patch_doc = self.payloads[-1]
        self.assertEqual(patch_doc[0], {'op': 'test', 'path': '/rev', 'value': 9})
        self.assertEqual(patch_doc[1]['value']['rel'], 'System.LinkTypes.Hierarchy-Reverse')
        self.assertEqual(patch_doc[1]['value']['url'], 'https://dev.azure.com/acme/_apis/wit/workItems/1')
        self.assertNotIn('System.State', json.dumps(patch_doc))
        with self.cli([child, {'comments': []}, {'value': []}]):
            with self.assertRaises(p.ProviderError):
                provider.link_items(2, 1, 'System.LinkTypes.Hierarchy-Reverse', 'relation-1')
        self.assertEqual(len(self.calls), 3)

    def gh_pr(self, **changes):
        row = {'number': 10, 'title': 'Result', 'body': 'Human intro', 'head': {'sha': 'a' * 40, 'ref': 'feature'},
               'base': {'ref': 'main'}, 'state': 'open', 'draft': False, 'merged_at': None, 'merge_commit_sha': None}
        row.update(changes)
        return row

    def az_pr(self, **changes):
        row = {'pullRequestId': 10, 'title': 'Result', 'description': 'Human intro', 'sourceRefName': 'refs/heads/feature',
               'targetRefName': 'refs/heads/main', 'lastMergeSourceCommit': {'commitId': 'a' * 40},
               'status': 'active', 'isDraft': False, 'lastMergeCommit': {'commitId': 'b' * 40}}
        row.update(changes)
        return row

    def test_pr_reads_exact_head_and_merged_dependency_without_transition(self):
        with self.cli([self.gh_pr(merged_at='now', state='closed', merge_commit_sha='b' * 40)]):
            result = p.Provider(config()).dependency_merged(10, 'main')
        self.assertEqual(result, {'merged': True, 'head': 'a' * 40, 'merge_commit': 'b' * 40, 'base': 'main'})
        with self.cli([self.az_pr(status='abandoned')]):
            result = p.Provider(config('github', 'ado')).read_pull_request(10)
        self.assertEqual((result['head'], result['state']), ('a' * 40, 'abandoned'))
        self.assertIn('repositoryId=service', self.calls[0][0])
        with self.cli([self.gh_pr(head={'sha': 'abc', 'ref': 'feature'})]):
            with self.assertRaises(p.ProviderError):
                p.Provider(config()).read_pull_request(10)

    def test_pr_accepts_full_64_character_sha_without_accepting_prefixes(self):
        with self.cli([self.gh_pr(head={'sha': 'a' * 64, 'ref': 'feature'})]):
            result = p.Provider(config()).read_pull_request(10)
        self.assertEqual(result['head'], 'a' * 64)
        with self.cli([self.gh_pr(head={'sha': 'a' * 41, 'ref': 'feature'})]):
            with self.assertRaises(p.ProviderError):
                p.Provider(config()).read_pull_request(10)

    def test_pr_lookup_all_states_reconciles_marker_and_blocks_unowned_pr(self):
        marker = '<!-- factory:operation:publish-1 -->'
        with self.cli([[[self.gh_pr(body=marker, state='closed', merged_at='now')]]]):
            found = p.Provider(config()).find_pull_request('feature', 'publish-1')
        self.assertEqual(found['state'], 'merged')
        self.assertIn('state=all', self.calls[0][0][-3])
        with self.cli([[[self.gh_pr()]]]):
            with self.assertRaises(p.ProviderError):
                p.Provider(config()).find_pull_request('feature', 'publish-1')

    def test_create_pr_is_late_non_draft_exact_head_with_nonclosing_item_link(self):
        provider = p.Provider(config())
        marker = '<!-- factory:operation:publish-1 -->'
        created = self.gh_pr(body=marker)
        with self.cli([[[]], {'object': {'sha': 'a' * 40}}, created, created]):
            result = provider.create_pull_request('feature', 'Result', 'Verified', 'a' * 40, 'publish-1', item=12)
        self.assertEqual(result['id'], 10)
        payload = json.loads(self.calls[2][1]['input'])
        self.assertFalse(payload['draft'])
        self.assertIn('https://github.com/owner/repo/issues/12', payload['body'])
        self.assertNotIn('Closes', payload['body'])
        self.assertIn('<!-- factory:start -->', payload['body'])
        with self.cli([[[]], {'object': {'sha': 'b' * 40}}]):
            with self.assertRaises(p.ProviderError):
                provider.create_pull_request('feature', 'Result', 'Verified', 'a' * 40, 'publish-1')
        self.assertEqual(len(self.calls), 2)
        with patch('subprocess.run') as run:
            for body in ['Fixes #12', 'resolves owner/repo#1', 'Closes https://github.com/o/r/issues/2']:
                with self.assertRaises(p.ProviderError):
                    provider.create_pull_request('feature', 'Result', body, 'a' * 40, 'publish-1')
            self.assertEqual(run.call_count, 0)

    def test_ado_create_explicitly_disables_completion_and_work_item_transitions(self):
        provider = p.Provider(config('ado', 'ado'))
        marker = '<!-- factory:operation:publish-1 -->'
        with self.cli([{'value': []}, {'value': [{'name': 'refs/heads/feature', 'objectId': 'a' * 40}]},
                       self.az_pr(description=marker), self.az_pr(description=marker)]):
            provider.create_pull_request('feature', 'Result', 'Verified', 'a' * 40, 'publish-1', item=7)
        args = self.calls[2][0]
        self.assertEqual(args[:4], ['az', 'repos', 'pr', 'create'])
        for flag in ['--auto-complete', '--transition-work-items', '--draft']:
            self.assertEqual(args[args.index(flag) + 1], 'false')
        for flag in ['--organization', '--project', '--repository']:
            self.assertIn(flag, args)
        self.assertNotIn('--work-items', args)
        description = next(arg for arg in args if arg.startswith('--description='))
        self.assertIn('Related item: https://dev.azure.com/acme/Product%20Team/_workitems/edit/7', description)

    def test_ado_native_attachment_requires_separate_explicit_argument(self):
        provider = p.Provider(config('ado', 'ado'))
        marker = '<!-- factory:operation:publish-1 -->'
        with self.cli([{'value': []}, {'value': [{'name': 'refs/heads/feature', 'objectId': 'a' * 40}]},
                       self.az_pr(description=marker), self.az_pr(description=marker)]):
            provider.create_pull_request('feature', 'Result', 'Verified', 'a' * 40, 'publish-1',
                                         item=7, tracker_attachment=8)
        args = self.calls[2][0]
        self.assertEqual(args[args.index('--work-items') + 1], '8')
        self.assertIn('/edit/7', next(arg for arg in args if arg.startswith('--description=')))

    def test_pr_update_preserves_human_sections_and_creation_marker_and_detects_race(self):
        provider = p.Provider(config())
        old = 'Human before\n<!-- factory:start -->\nOld\n<!-- factory:operation:create-1 -->\n<!-- factory:end -->\nHuman after'
        original = self.gh_pr(body=old)
        with self.cli([original, self.gh_pr(), self.gh_pr()]):
            provider.update_pull_request(10, 'New evidence', 'a' * 40, 'edit-1')
        payload = json.loads(self.calls[1][1]['input'])
        self.assertTrue(payload['body'].startswith('Human before\n'))
        self.assertTrue(payload['body'].endswith('\nHuman after'))
        self.assertIn('<!-- factory:operation:create-1 -->', payload['body'])
        self.assertIn('<!-- factory:operation:edit-1 -->', payload['body'])
        self.assertNotIn('Old', payload['body'])
        with self.cli([original, self.gh_pr(), self.gh_pr(head={'sha': 'b' * 40, 'ref': 'feature'})]):
            with self.assertRaises(p.ProviderError):
                provider.update_pull_request(10, 'New evidence', 'a' * 40, 'edit-1')
        with self.cli([self.gh_pr(body='<!-- factory:start --> damaged')]):
            with self.assertRaises(p.ProviderError):
                provider.update_pull_request(10, 'New evidence', 'a' * 40, 'edit-1')
        self.assertEqual(len(self.calls), 1)

    def test_ready_checks_head_before_and_after_and_ado_never_transitions_items(self):
        provider = p.Provider(config('ado', 'ado'))
        with self.cli([self.az_pr(isDraft=True), self.az_pr(), self.az_pr()]):
            provider.mark_ready(10, 'a' * 40)
        payload = self.payloads[-1]
        self.assertFalse(payload['isDraft'])
        self.assertIsNone(payload['autoCompleteSetBy'])
        self.assertFalse(payload['completionOptions']['transitionWorkItems'])
        self.assertNotIn('status', payload)
        with self.cli([self.az_pr(lastMergeSourceCommit={'commitId': 'b' * 40})]):
            with self.assertRaises(p.ProviderError):
                provider.mark_ready(10, 'a' * 40)
        self.assertEqual(len(self.calls), 1)

    def test_existing_ado_pr_can_link_work_item_natively_without_state_change(self):
        provider = p.Provider(config('ado', 'ado'))
        item = {'id': 7, 'rev': 4, 'fields': {}, 'relations': []}
        repo = {'id': '11111111-1111-1111-1111-111111111111', 'project': {'id': '22222222-2222-2222-2222-222222222222'}}
        with self.cli([self.az_pr(), item, {'comments': []}, repo, {'id': 7}, self.az_pr()]):
            linked = provider.link_pull_request_item(10, 7, 'a' * 40, 'link-pr-1')
        self.assertTrue(linked['native'])
        patch_doc = self.payloads[-1]
        self.assertEqual(patch_doc[0], {'op': 'test', 'path': '/rev', 'value': 4})
        self.assertEqual(patch_doc[1]['value']['rel'], 'ArtifactLink')
        self.assertEqual(patch_doc[1]['value']['attributes']['name'], 'Pull Request')
        self.assertIn('%2F10', patch_doc[1]['value']['url'])
        self.assertNotIn('System.State', json.dumps(patch_doc))

    def test_typed_references_cannot_override_configured_endpoint(self):
        provider = p.Provider(config('ado', 'ado'))
        with patch('subprocess.run') as run:
            for ref in [{'provider': 'ado', 'id': 1, 'project': 'Other'},
                        {'provider': 'ado', 'id': 1, 'organization': 'https://dev.azure.com/other'}]:
                with self.assertRaises(p.ProviderError):
                    provider.read_requirement(ref)
            for branch in ['--help', '../../x', 'x; bad', 'x\nhelp', 'x.lock/file']:
                with self.assertRaises(p.ProviderError):
                    provider.find_pull_request(branch)
            self.assertEqual(run.call_count, 0)

    def test_github_ready_explicit_host_and_post_check(self):
        with self.cli([self.gh_pr(draft=True), {}, self.gh_pr()]):
            result = p.Provider(config()).mark_ready(10, 'a' * 40)
        self.assertFalse(result['draft'])
        self.assertEqual(self.calls[1][0], ['gh', 'pr', 'ready', '10', '--repo', 'https://github.com/owner/repo'])

    def test_ado_update_preserves_human_text_and_never_sets_status(self):
        with self.cli([self.az_pr(), self.az_pr(), self.az_pr()]):
            p.Provider(config('github', 'ado')).update_pull_request(10, 'Evidence', 'a' * 40, 'update-1', item=4)
        payload = self.payloads[0]
        self.assertTrue(payload['description'].startswith('Human intro\n\n'))
        self.assertIn('https://github.com/owner/repo/issues/4', payload['description'])
        self.assertIsNone(payload['autoCompleteSetBy'])
        self.assertFalse(payload['completionOptions']['transitionWorkItems'])
        self.assertNotIn('status', payload)

    def test_github_parent_and_dependency_links_use_native_ids(self):
        provider = p.Provider(config())
        for relation, path in [('parent', 'issues/1/sub_issues'), ('dependency', 'issues/2/dependencies/blocked_by')]:
            with self.cli([[[]], {'id': 500, 'number': 2 if relation == 'parent' else 1}, {}]):
                provider.link_items(2, 1, relation, 'rel-1')
            args, kwargs = self.calls[-1]
            self.assertIn('repos/owner/repo/' + path, args)
            self.assertEqual(json.loads(kwargs['input']), {'issue_id': 500})
        with self.cli([[[{'number': 2}]]]):
            self.assertTrue(provider.link_items(2, 1, 'parent', 'rel-1')['existing'])
        self.assertEqual(len(self.calls), 1)

    def test_ado_create_reconciliation_reads_exact_marker(self):
        marker = '<p>factory-operation:split-1</p>'
        with self.cli([{'workItems': [{'id': 7}]}, {'id': 7, 'rev': 1, 'fields': {'System.Description': marker}}, {'comments': []}]):
            found = p.Provider(config('ado')).create_item('Title', 'Body', 'split-1', 'Task')
        self.assertEqual(found['id'], 7)
        self.assertEqual(len(self.calls), 3)

    def test_unknown_write_never_prints_stdout_or_automatically_retries(self):
        # A malformed success response is just as uncertain as a transport timeout.
        responses = iter([CompletedProcess([], 0, '[[]]', ''), CompletedProcess([], 0, 'credential=SECRET', 'SECRET')])
        with patch('subprocess.run', side_effect=lambda *args, **kwargs: next(responses)) as run:
            with self.assertRaises(p.UnknownOutcome) as error:
                p.Provider(config()).create_item('Title', 'Body', 'ambiguous-1')
        self.assertNotIn('SECRET', str(error.exception))
        self.assertEqual(run.call_count, 2)

    def test_duplicate_operation_markers_block_instead_of_guessing(self):
        rows = [{'number': n, 'body': '<!-- factory:operation:create-1 -->'} for n in (1, 2)]
        with self.cli([[rows]]):
            with self.assertRaises(p.ProviderError) as error:
                p.Provider(config()).find_item('create-1')
        self.assertEqual(error.exception.code, 'gate')
        self.assertEqual(len(self.calls), 1)

    def test_ado_pr_lookup_paginates_all_statuses(self):
        rows = [self.az_pr(pullRequestId=n) for n in range(1, 101)]
        match = self.az_pr(pullRequestId=101, description='<!-- factory:operation:create-1 -->', status='completed')
        with self.cli([{'value': rows}, {'value': [match]}]):
            found = p.Provider(config('ado', 'ado')).find_pull_request('feature', 'create-1')
        self.assertEqual(found['id'], 101)
        self.assertEqual(found['state'], 'merged')
        self.assertIn('$skip=100', self.calls[1][0])
        self.assertIn('searchCriteria.status=all', self.calls[0][0])

    def test_invalid_comment_pagination_cannot_be_mistaken_for_complete_requirement(self):
        with self.cli([{'id': 1, 'fields': {}}, {'comments': [], 'continuationToken': 'same'}, {'comments': [], 'continuationToken': 'same'}]):
            with self.assertRaises(p.ProviderError):
                p.Provider(config('ado')).read_requirement(1)
        self.assertEqual(len(self.calls), 3)


if __name__ == '__main__':
    unittest.main()
