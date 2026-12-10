"""Offline fixtures for vendor-sync's SHA invariants."""
import importlib.util
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name('vendor-sync.py')
spec = importlib.util.spec_from_file_location('vendor_sync', SCRIPT)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def git(path, *args):
    return subprocess.run(['git', *args], cwd=path, check=True, capture_output=True, text=True).stdout.strip()


class VendorSyncTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name)
        self.local, self.upstream = base / 'local', base / 'upstream'
        self.local.mkdir(); self.upstream.mkdir()
        for repo in (self.local, self.upstream):
            git(repo, 'init', '-q')
            git(repo, 'config', 'user.email', 'test@example.com')
            git(repo, 'config', 'user.name', 'Test')
        (self.upstream / 'skill').mkdir()
        (self.upstream / 'skill/SKILL.md').write_text('base\n')
        git(self.upstream, 'add', '.'); git(self.upstream, 'commit', '-qm', 'base')
        self.base = git(self.upstream, 'rev-parse', 'HEAD')
        (self.local / 'skills/demo').mkdir(parents=True)
        (self.local / 'skills/demo/SKILL.md').write_text('base\n')
        git(self.local, 'add', '.'); git(self.local, 'commit', '-qm', 'base')
        git(self.upstream, 'branch', '-M', 'main')
        git(self.upstream, 'remote', 'add', 'origin', str(self.upstream))
        git(self.upstream, 'symbolic-ref', 'refs/remotes/origin/HEAD', 'refs/heads/main')
        self.entry = {'from': 'skill', 'to': 'skills/demo', 'sha': self.base, 'mode': 'merge'}
        self.original = mod.ROOT
        mod.ROOT = self.local
        mod.CACHE = self.local / '.vendor-cache'
        self.addCleanup(lambda: setattr(mod, 'ROOT', self.original))

    def advance(self, text, extra=None):
        (self.upstream / 'skill/SKILL.md').write_text(text)
        if extra:
            (self.upstream / 'skill' / extra).parent.mkdir(parents=True, exist_ok=True)
            (self.upstream / 'skill' / extra).write_text('new\n')
        git(self.upstream, 'add', '.'); git(self.upstream, 'commit', '-qm', 'upstream')

    def test_clean_merge(self):
        self.advance('new\n')
        self.assertTrue(mod.merge(self.entry, self.upstream))
        self.assertEqual((self.local / 'skills/demo/SKILL.md').read_text(), 'new\n')

    def test_conflict_does_not_count_as_complete(self):
        self.advance('theirs\n')
        (self.local / 'skills/demo/SKILL.md').write_text('ours\n')
        git(self.local, 'add', '.'); git(self.local, 'commit', '-qm', 'local edit')
        self.assertFalse(mod.merge(self.entry, self.upstream))
        self.assertIn('<<<<<<<', (self.local / 'skills/demo/SKILL.md').read_text())

    def test_new_upstream_file_is_copied(self):
        self.advance('new\n', 'refs/NEW.md')
        self.assertTrue(mod.merge(self.entry, self.upstream))
        self.assertEqual((self.local / 'skills/demo/refs/NEW.md').read_text(), 'new\n')

    def test_new_upstream_file_never_overwrites_a_local_one(self):
        self.advance('new\n', 'NEW.md')
        (self.local / 'skills/demo/NEW.md').write_text('ours\n')
        git(self.local, 'add', '.'); git(self.local, 'commit', '-qm', 'local file')
        self.assertFalse(mod.merge(self.entry, self.upstream))
        self.assertEqual((self.local / 'skills/demo/NEW.md').read_text(), 'ours\n')

    def remove_upstream(self):
        (self.upstream / 'skill/OLD.md').write_text('old\n')
        (self.local / 'skills/demo/OLD.md').write_text('old\n')
        git(self.upstream, 'add', '.'); git(self.upstream, 'commit', '-qm', 'add old')
        git(self.local, 'add', '.'); git(self.local, 'commit', '-qm', 'add old')
        self.entry['sha'] = git(self.upstream, 'rev-parse', 'HEAD')
        git(self.upstream, 'rm', '-q', 'skill/OLD.md'); git(self.upstream, 'commit', '-qm', 'drop old')

    def test_deleted_upstream_file_is_removed_when_unchanged(self):
        self.remove_upstream()
        self.assertTrue(mod.merge(self.entry, self.upstream))
        self.assertFalse((self.local / 'skills/demo/OLD.md').exists())

    def test_deleted_upstream_file_is_kept_when_we_edited_it(self):
        self.remove_upstream()
        (self.local / 'skills/demo/OLD.md').write_text('ours\n')
        git(self.local, 'add', '.'); git(self.local, 'commit', '-qm', 'edit old')
        self.assertFalse(mod.merge(self.entry, self.upstream))
        self.assertEqual((self.local / 'skills/demo/OLD.md').read_text(), 'ours\n')

    def test_deleted_file_we_still_link_to_leaves_the_merge_incomplete(self):
        self.remove_upstream()
        (self.local / 'scripts').mkdir()
        (self.local / 'scripts/lint-skills.py').write_text(
            'import pathlib\n'
            'if not pathlib.Path("skills/demo/OLD.md").exists():\n'
            '    print("1 problem(s):\\n\\n  skills/demo/SKILL.md:3: OLD.md -- not on disk")\n'
            'print("  vendor.json: unrelated")\n')
        git(self.local, 'add', '.'); git(self.local, 'commit', '-qm', 'lint')
        self.assertFalse(mod.merge(self.entry, self.upstream))

    def test_lint_findings_elsewhere_do_not_block_the_merge(self):
        self.advance('new\n')
        (self.local / 'scripts').mkdir()
        (self.local / 'scripts/lint-skills.py').write_text('print("  skills/demo-other/SKILL.md:1: broken")\n')
        git(self.local, 'add', '.'); git(self.local, 'commit', '-qm', 'lint')
        self.assertTrue(mod.merge(self.entry, self.upstream))

    def test_dirty_destination_refuses(self):
        self.advance('new\n')
        (self.local / 'skills/demo/SKILL.md').write_text('dirty\n')
        with self.assertRaises(SystemExit):
            mod.merge(self.entry, self.upstream)

    def test_bump_once_against_origin_main(self):
        (self.local / 'plugins/demo/.claude-plugin').mkdir(parents=True)
        (self.local / '.claude-plugin').mkdir()
        (self.local / 'plugins/demo/.claude-plugin/plugin.json').write_text('{ "name": "demo", "version": "0.1.0" }\n')
        (self.local / '.claude-plugin/marketplace.json').write_text(
            '{ "plugins": [ { "source": "./plugins/other", "version": "0.1.0" }, { "source": "./plugins/demo", "version": "0.1.0" } ] }\n')
        git(self.local, 'add', '.'); git(self.local, 'commit', '-qm', 'plugins')
        git(self.local, 'update-ref', 'refs/remotes/origin/main', 'HEAD')
        entry = {**self.entry, 'to': 'plugins/demo/skills/demo'}
        mod.bump_once(entry)
        mod.bump_once(entry)
        self.assertIn('"version": "0.1.1"', (self.local / 'plugins/demo/.claude-plugin/plugin.json').read_text())
        market = (self.local / '.claude-plugin/marketplace.json').read_text()
        self.assertIn('"./plugins/other", "version": "0.1.0"', market)
        self.assertIn('"./plugins/demo", "version": "0.1.1"', market)

    def test_escape_refuses(self):
        with self.assertRaises(SystemExit):
            mod.safe_local('../outside')


if __name__ == '__main__':
    unittest.main()
