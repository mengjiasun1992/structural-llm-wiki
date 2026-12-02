"""Tests for src/tools/eval-stats.py: each eval case's time, turns, tokens and cost, against a baseline (#226)."""

import json
import os
import tempfile
import unittest

import helpers

TOOL = os.path.join(helpers.REPO, 'src', 'tools', 'eval-stats.py')


def result(usage_tokens):
    """A trace's last line, the "result" event, as the CLI writes it."""
    return {'type': 'result', 'usage': {'input_tokens': usage_tokens[0], 'cache_creation_input_tokens': usage_tokens[1],
                                         'cache_read_input_tokens': usage_tokens[2], 'output_tokens': usage_tokens[3]}}


class EvalStats(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        self.tool = helpers.load_script(TOOL)
        os.makedirs(os.path.join(self.root, 'traces'))
        here = os.path.join(self.root, 'run-a', 'out')
        os.makedirs(here)
        with open(os.path.join(here, 'trace.jsonl'), 'w') as f:  # at its tracePath, as a local --keep-temp run leaves it
            f.write('{"type": "system"}\nnot json\n' + json.dumps(result((10, 100, 1000, 90))) + '\n')
        with open(os.path.join(self.root, 'traces', 'run-b.jsonl'), 'w') as f:  # saved beside results.json, as CI does
            with_subagent = dict(result((0, 0, 1000, 0)), modelUsage={  # every model the run used, a subagent's included
                'sonnet': {'inputTokens': 0, 'outputTokens': 0, 'cacheReadInputTokens': 2000, 'cacheCreationInputTokens': 0,
                           'maxOutputTokens': 128000},
                'haiku': {'inputTokens': 500, 'outputTokens': 500, 'cacheReadInputTokens': 0, 'cacheCreationInputTokens': 0}})
            f.write(json.dumps(with_subagent) + '\n')
        self.results = {'cases': [
            {'name': 'lint-x', 'arms': {'with': [
                {'durationSeconds': 20, 'turns': 8, 'costUsd': 0.1, 'judgeCostUsd': 0.02, 'tracePath': os.path.join(here, 'trace.jsonl')},
                {'durationSeconds': 30, 'turns': 9, 'costUsd': 0.2, 'tracePath': '/runner/tmp/run-b/out/trace.jsonl'}],
                'without': [{'durationSeconds': 5, 'turns': 2, 'costUsd': 0.01, 'tracePath': '/gone/run-c/out/trace.jsonl'}]}},
            {'name': 'empty', 'arms': {'with': []}}]}
        self.write('results.json', self.results)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, data):
        with open(os.path.join(self.root, name), 'w') as f:
            json.dump(data, f)
        return os.path.join(self.root, name)

    def run_tool(self, *argv):
        return helpers.run(TOOL, list(argv))

    def test_means_per_case_and_arm(self):
        found = self.tool.stats(os.path.join(self.root, 'results.json'), self.results)
        self.assertEqual(found, {'lint-x': {
            'with': {'runs': 2, 'seconds': 25, 'turns': 8.5, 'tokens': 2100, 'cost': 0.16},  # (1200 + 3000) / 2; judge counted
            'without': {'runs': 1, 'seconds': 5, 'turns': 2, 'tokens': None, 'cost': 0.01}}})  # no trace: no tokens

    def test_a_trace_without_a_result(self):
        path = os.path.join(self.root, 'traces', 'run-b.jsonl')
        with open(path, 'w') as f:
            f.write('{"type": "assistant"}\n')
        self.assertIsNone(self.tool.tokens(path))

    def test_table_and_folder(self):
        r = self.run_tool(self.root)  # a folder holding results.json
        self.assertEqual(r.code, 0, r.err)
        self.assertIn('| lint-x | with | 2 | 25 | 8.5 | 2,100 | 0.16 |', r.out)
        self.assertIn('| lint-x | without | 1 | 5 | 2.0 | - | 0.01 |', r.out)
        self.assertNotIn('empty', r.out)

    def test_save_and_compare(self):
        base = os.path.join(self.root, 'baseline.json')
        self.assertEqual(self.run_tool(self.root, '--save', base).code, 0)
        self.results['cases'][0]['arms']['with'][1]['durationSeconds'] = 50  # mean 25 -> 35: +40%
        self.results['cases'].append({'name': 'added', 'arms': {'with': [{'durationSeconds': 1, 'turns': 1, 'costUsd': 0}]}})
        self.write('results.json', self.results)
        r = self.run_tool(self.root, '--baseline', base)
        self.assertIn('| lint-x | with | 2 | 35 (+40%) | 8.5 (+0%) | 2,100 (+0%) | 0.16 (+0%) |', r.out)
        self.assertIn('| added (new) | with | 1 | 1 | 1.0 | - | 0.00 |', r.out)
        self.assertIn('| 0.01 (+0%) |', r.out.split('lint-x | without')[1])  # no tokens either side: no change shown for them
        data = json.loads(self.run_tool(self.root, '--baseline', base, '--json').out)
        self.assertEqual(data['changes']['lint-x']['with']['seconds'], 40)
        self.assertIsNone(data['changes']['lint-x']['without']['tokens'])
        self.assertEqual(data['changes']['added'], {'with': 'new'})
        self.assertNotIn('changes', json.loads(self.run_tool(self.root, '--json').out))

    def test_errors(self):
        self.assertEqual(self.run_tool(os.path.join(self.root, 'nowhere')).code, 2)
        with open(os.path.join(self.root, 'bad.json'), 'w') as f:
            f.write('{')
        r = self.run_tool(os.path.join(self.root, 'bad.json'))
        self.assertEqual(r.code, 2)
        self.assertIn('eval-stats:', r.err)


if __name__ == '__main__':
    unittest.main()
