"""Worktree selection through public start/checkpoint/CLI boundaries, offline."""
import json
from pathlib import Path
import subprocess
import unittest

import test_factory_store as fixtures
from factory_store import FactoryStore, StoreError


git = fixtures.git
CLI = Path(__file__).resolve().parents[1] / 'plugins/factory/bin/factory'


class WorktreeTests(unittest.TestCase):
    setUp = fixtures.StoreTests.setUp
    create = fixtures.StoreTests.create

    def approved(self, name='demo'):
        state = self.create(name)
        state = self.store.approve(name, state['generation'], {'planDigest': state['planDigest']})
        return self.store.begin(name, state['generation'], {'command': 'build', 'preparerId': 'builder-' + name})

    def feature(self, branch='feature', name='feature'):
        path = Path(self.tmp.name) / name
        git(self.repo, 'worktree', 'add', '-qb', branch, str(path), 'main')
        return path

    def test_clean_current_worktree_is_reused_without_creating_another(self):
        current = self.feature()
        state = self.approved()
        before = git(self.repo, 'worktree', 'list', '--porcelain')
        result = self.store.start('demo', state['generation'], {'currentWorktree': str(current)})
        self.assertEqual(result['branch'], 'feature')
        self.assertEqual(result['worktree'], str(current))
        self.assertEqual(result['worktreeMode'], 'reused')
        self.assertEqual(git(self.repo, 'worktree', 'list', '--porcelain'), before)
        self.assertEqual(FactoryStore(current).read('demo'), result)
        self.assertEqual(self.store.start('demo', result['generation'], {}), result)

    def test_checkpoint_cannot_assign_a_worktree_reserved_by_another_deliverable(self):
        current = self.feature()
        first = self.approved('first')
        self.store.start('first', first['generation'], {'currentWorktree': str(current)})
        second = self.approved('second')
        sha = git(current, 'rev-parse', 'HEAD')
        with self.assertRaisesRegex(StoreError, 'assigned'):
            self.store.checkpoint('second', second['generation'], {
                'worktree': str(current), 'branch': 'feature',
                'revision': {'headSha': sha, 'baseSha': sha, 'mergeBaseSha': sha, 'remoteHeadSha': None}})
        self.assertEqual(self.store.read('second'), second)

    def test_cli_keeps_invocation_checkout_even_when_state_is_in_main(self):
        current = self.feature()
        subdir = current / 'nested'
        subdir.mkdir()
        state = self.approved()
        result = subprocess.run([str(CLI), '--repo', str(self.repo), 'start', 'demo',
            '--generation', str(state['generation']), '--json', json.dumps({'currentWorktree': str(subdir)})],
            cwd=self.repo, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        selected = json.loads(result.stdout)
        self.assertEqual(selected['worktree'], str(current))
        self.assertEqual(selected['worktreeMode'], 'reused')
        self.assertEqual(self.store.read('demo'), selected)

    def test_repo_subdirectory_is_the_default_candidate(self):
        current = self.feature()
        subdir = current / 'nested'
        subdir.mkdir()
        state = self.approved()
        result = FactoryStore(subdir).start('demo', state['generation'], {})
        self.assertEqual(result['worktree'], str(current))
        self.assertEqual(result['worktreeMode'], 'reused')

    def test_primary_and_configured_base_checkouts_get_new_worktrees(self):
        first = self.approved('primary')
        result = self.store.start('primary', first['generation'], {})
        self.assertEqual(result['worktreeMode'], 'created')
        self.assertNotEqual(result['worktree'], str(self.repo))
        current = self.feature()
        config = self.store.config()
        config['base'] = 'feature'
        self.store.init(config)
        state = self.approved('base')
        result = self.store.start('base', state['generation'], {'currentWorktree': str(current)})
        self.assertEqual(result['worktreeMode'], 'created')
        self.assertEqual(git(current, 'branch', '--show-current'), 'feature')

    def test_dirty_untracked_detached_and_unfinished_candidates_are_preserved(self):
        for kind in ('dirty', 'untracked', 'detached', 'merge', 'rebase'):
            with self.subTest(kind=kind):
                current = self.feature(kind, kind)
                marker = None
                if kind == 'dirty':
                    (current / 'code').write_text('user edits\n')
                elif kind == 'untracked':
                    (current / 'untracked.txt').write_text('keep me\n')
                elif kind == 'detached':
                    git(current, 'checkout', '-q', '--detach')
                else:
                    name = 'MERGE_HEAD' if kind == 'merge' else 'rebase-merge'
                    marker = Path(git(current, 'rev-parse', '--path-format=absolute', '--git-path', name))
                    if kind == 'merge':
                        marker.write_text(git(current, 'rev-parse', 'HEAD') + '\n')
                    else:
                        marker.mkdir()
                before = git(current, 'status', '--porcelain', '--untracked-files=all')
                head = git(current, 'rev-parse', 'HEAD')
                state = self.approved(kind)
                result = self.store.start(kind, state['generation'], {'currentWorktree': str(current)})
                self.assertEqual(result['worktreeMode'], 'created')
                self.assertNotEqual(result['worktree'], str(current))
                self.assertEqual(git(current, 'status', '--porcelain', '--untracked-files=all'), before)
                self.assertEqual(git(current, 'rev-parse', 'HEAD'), head)
                if marker:
                    self.assertTrue(marker.exists())

    def test_assigned_candidate_falls_back_but_existing_assignment_is_idempotent(self):
        current = self.feature()
        first = self.approved('first')
        first = self.store.start('first', first['generation'], {'currentWorktree': str(current)})
        (current / 'code').write_text('in-progress edits\n')
        self.assertEqual(self.store.start('first', first['generation'], {}), first)
        second = self.approved('second')
        second = self.store.start('second', second['generation'], {'currentWorktree': str(current)})
        self.assertEqual(second['worktreeMode'], 'created')
        self.assertNotEqual(second['worktree'], first['worktree'])
        self.assertEqual((current / 'code').read_text(), 'in-progress edits\n')

    def test_explicit_creation_overrides_do_not_adopt_current_or_existing_paths(self):
        current = self.feature()
        state = self.approved()
        with self.assertRaisesRegex(StoreError, 'combined'):
            self.store.start('demo', state['generation'], {'currentWorktree': str(current), 'branch': 'explicit'})
        with self.assertRaisesRegex(StoreError, 'exists'):
            self.store.start('demo', state['generation'], {'worktree': str(current)})
        self.assertEqual(self.store.read('demo'), state)
        result = self.store.start('demo', state['generation'], {'branch': 'explicit'})
        self.assertEqual(result['branch'], 'explicit')
        self.assertEqual(result['worktreeMode'], 'created')

    def test_foreign_repository_and_stale_generation_cannot_be_adopted(self):
        foreign = Path(self.tmp.name) / 'foreign'
        git(self.repo, 'clone', '-q', str(self.repo), str(foreign))
        state = self.approved()
        with self.assertRaisesRegex(StoreError, 'repository|registered'):
            self.store.start('demo', state['generation'], {'currentWorktree': str(foreign)})
        current = self.feature()
        before = git(self.repo, 'worktree', 'list', '--porcelain')
        with self.assertRaisesRegex(StoreError, 'generation'):
            self.store.start('demo', state['generation'] - 1, {'currentWorktree': str(current)})
        self.assertEqual(self.store.read('demo'), state)
        self.assertEqual(git(self.repo, 'worktree', 'list', '--porcelain'), before)

    def test_concurrent_deliverables_cannot_both_reuse_the_same_candidate(self):
        import concurrent.futures
        import threading
        current = self.feature()
        states = [self.approved(name) for name in ('one', 'two')]
        barrier = threading.Barrier(2)
        def start(state):
            barrier.wait(timeout=3)
            return FactoryStore(self.repo).start(state['id'], state['generation'], {'currentWorktree': str(current)})
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(start, states))
        self.assertEqual(sorted(r['worktreeMode'] for r in results), ['created', 'reused'])
        self.assertEqual(len({r['worktree'] for r in results}), 2)

    def test_start_and_legacy_checkpoint_share_the_assignment_lock(self):
        import concurrent.futures
        import threading
        current = self.feature()
        one, two = self.approved('one'), self.approved('two')
        sha = git(current, 'rev-parse', 'HEAD')
        barrier = threading.Barrier(2)
        def start():
            barrier.wait(timeout=3)
            return self.store.start('one', one['generation'], {'currentWorktree': str(current)})
        def checkpoint():
            barrier.wait(timeout=3)
            try:
                return FactoryStore(self.repo).checkpoint('two', two['generation'], {
                    'branch': 'feature', 'worktree': str(current), 'revision': {
                        'headSha': sha, 'baseSha': sha, 'mergeBaseSha': sha, 'remoteHeadSha': None}})
            except StoreError as error:
                self.assertIn('assigned', str(error))
                return self.store.read('two')
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            first, second = pool.submit(start), pool.submit(checkpoint)
            results = [first.result(timeout=5), second.result(timeout=5)]
        self.assertEqual(sum(r.get('worktree') == str(current) for r in results), 1)


if __name__ == '__main__':
    unittest.main()
