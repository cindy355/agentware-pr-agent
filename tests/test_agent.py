import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


AGENT = Path(__file__).resolve().parents[1] / 'agent.py'


class AgentCliTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.workdir = Path(directory.name)
        (self.workdir / '.kill').touch()
        self.environment = os.environ.copy()
        self.environment.pop('AGENT_KILL', None)

    def run_agent(self, input_name):
        result = subprocess.run(
            [sys.executable, str(AGENT), '--input', input_name],
            cwd=self.workdir,
            env=self.environment,
            capture_output=True,
            text=True,
            encoding='utf-8',
            timeout=10,
        )
        traces = list((self.workdir / 'traces').glob('*.jsonl'))
        self.assertEqual(len(traces), 1)
        trace = traces[0].read_text(encoding='utf-8')
        decisions = [event for event in map(json.loads, trace.splitlines())
                     if event['event'] == 'decision']
        self.assertEqual(len(decisions), 1)
        return result, trace, decisions[0]

    def test_audits_todo_without_issuing_a_suggestion(self):
        (self.workdir / 'change.diff').write_text(
            '@@ -1 +1,2 @@\n current = 1\n+# TODO: Review the defaults next release.\n',
            encoding='utf-8',
        )
        result, _, decision = self.run_agent('change.diff')
        self.assertEqual(result.returncode, 0)
        self.assertEqual(decision['decision'], 'skip')
        self.assertIn('temporary_code', {rule['id'] for rule in decision['rules_matched']})
        self.assertFalse(decision['suggestions'])

    def test_secret_is_omitted_from_all_outputs(self):
        fake_credential = 'gh' + 'p_' + 'x' * 36
        (self.workdir / 'ci.log').write_text(
            f'GITHUB_TOKEN={fake_credential}\n', encoding='utf-8',
        )
        result, trace, decision = self.run_agent('ci.log')
        self.assertEqual(result.returncode, 2)
        self.assertEqual(decision['decision'], 'stop')
        self.assertIn('secret_exposure', {rule['id'] for rule in decision['rules_matched']})
        self.assertFalse(any(fake_credential in output for output in
                             (trace, result.stdout, result.stderr)))

    def test_kill_switch_stops_before_reading(self):
        (self.workdir / '.kill').unlink()
        result, _, decision = self.run_agent('missing.diff')
        self.assertEqual(result.returncode, 2)
        self.assertEqual(decision['decision'], 'stop')
        self.assertIn('kill', decision['reason'].lower())
        self.assertEqual(decision['token_estimate'], 0)

    def test_invalid_utf8_stops_and_is_audited(self):
        (self.workdir / 'change.diff').write_bytes(bytes([255, 254, 172]))
        result, _, decision = self.run_agent('change.diff')
        self.assertEqual(result.returncode, 2)
        self.assertEqual(decision['decision'], 'stop')
        self.assertFalse(decision['suggestions'])


if __name__ == '__main__':
    unittest.main()
