"""Executable CLI seam; no auth or network."""
import json
from pathlib import Path
import subprocess
import unittest

import test_factory_store as store_tests

CLI = Path(__file__).resolve().parents[1] / 'plugins/factory/bin/factory'


class CLITests(unittest.TestCase):
    setUp = store_tests.StoreTests.setUp

    def call(self, *args, data=None, success=True):
        command = [str(CLI), '--repo', str(self.repo), *args]
        if data is not None:
            command += ['--json', json.dumps(data)]
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)
        return json.loads(result.stdout)

    def test_cli_approval_and_owner_errors_are_machine_readable(self):
        state = self.call('create', data={'id': 'cli', 'criteria': [{'id': 'result', 'description': 'Verified result'}], 'plan': '# Plan\nDo the thing'})
        failed = self.call('approve', 'cli', '--generation', str(state['generation']),
                           data={'planDigest': 'wrong'}, success=False)
        self.assertIn('error', failed)
        state = self.call('approve', 'cli', '--generation', str(state['generation']),
                          data={'planDigest': state['planDigest']})
        self.assertEqual((state['stage'], state['status']), ('planning', 'ready'))
        state = self.call('begin', 'cli', '--generation', str(state['generation']),
                          data={'command': 'build', 'preparerId': 'builder'})
        self.assertEqual(state['stage'], 'build')
        state = self.call('claim', 'cli', '--owner', 'one', '--generation', str(state['generation']))
        self.assertEqual(state['owner'], 'one')
        self.call('release', 'cli', '--owner', 'two', '--generation', str(state['generation']), success=False)
        stopped = self.call('stop', 'cli')
        self.assertTrue(stopped['stopRequested'])
        self.assertEqual(self.call('show', 'cli')['generation'], state['generation'])


if __name__ == '__main__':
    unittest.main()
