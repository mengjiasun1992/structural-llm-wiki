"""Tests for lib/summarytables.py: each step's summary table, built from the run's records and the agent's
judgment (issue #231), and publish summary's use of it."""

import json
import os
import unittest

import helpers
from sllmwiki.lib import manifest
from sllmwiki.lib.summarytables import SummaryError, build, cell


class Tables(helpers.WikiTestCase):
    def test_ingest(self):
        out = build(self.root, 'ingest', {'title': 'Sources', 'body': 'Searched for alpha.', 'sources': {
            'alpha-doc': 'the spec | its own words', 'gamma-link': 'kept as a link: no copy allowed'}})
        self.assertEqual(out['body'].split('\n\n')[0], 'Searched for alpha.')
        self.assertIn('| Source | Kind | Words | License | Why |\n|---|---|---|---|---|', out['body'])
        self.assertIn('| alpha-doc | text | ', out['body'])
        self.assertIn(' | CC-BY-4.0 | the spec \\| its own words |', out['body'])  # a pipe escaped
        self.assertIn('| gamma-link | link | - |', out['body'])  # a link has no words
        with self.assertRaisesRegex(SummaryError, 'no source nope'):
            build(self.root, 'ingest', {'title': 'S', 'sources': {'nope': 'x'}})
        with self.assertRaisesRegex(SummaryError, '"sources" is'):
            build(self.root, 'ingest', {'title': 'S', 'sources': []})

    def test_smes(self):
        out = build(self.root, 'smes', {'title': 'SMEs', 'smes': {'leaf-a': {'@ann': 'Why does alpha double the wait?'}}})
        self.assertEqual(out['body'], '| Tag | Person | Evidence | Question |\n|---|---|---|---|\n'
                                      '| leaf-a | @ann | wrote the alpha doc | Why does alpha double the wait? |')
        for bad, msg in (({'nope': {'@ann': 'q'}}, 'no tag nope'), ({'leaf-a': {'@bob': 'q'}}, "@bob isn't an SME of leaf-a"),
                         ({'leaf-a': ['@ann']}, 'is {"<person>"')):
            with self.assertRaisesRegex(SummaryError, msg):
                build(self.root, 'smes', {'title': 'SMEs', 'smes': bad})

    def test_tags_marks_the_new_ones(self):
        manifest.add_tag(self.root, 'retries', 'How clients retry', 'root-topic')  # added on this branch, not committed
        out = build(self.root, 'tags', {'title': 'Tags', 'checklist': ['kept'], 'questions': [
            {'question': 'How do clients retry?', 'primary': ['retries'], 'supporting': ['leaf-a']},
            {'question': 'What is alpha?', 'primary': ['leaf-a']}]})
        self.assertIn('| How do clients retry? | retries (new) | leaf-a |', out['body'])
        self.assertIn('| What is alpha? | leaf-a | - |', out['body'])
        self.assertEqual(out['checklist'], ['kept', 'How do clients retry?: retries; supporting leaf-a', 'What is alpha?: leaf-a'])
        for bad, msg in (([], '"questions" is'), ([{'question': 'q'}], 'its "primary"'), ([{'question': 'q', 'primary': ['nope']}], 'no tag nope')):
            with self.assertRaisesRegex(SummaryError, msg):
                build(self.root, 'tags', {'title': 'Tags', 'questions': bad})

    def test_lint_numbers_findings_and_lists_decisions(self):
        out = build(self.root, 'lint', {'title': 'Lint: alpha', 'decisions': ['an earlier one'], 'aims': [
            {'narrative': 'what-is-alpha', 'axis': 'concise', 'grade': 'met', 'evidence': '168 of 1,800 words'}], 'findings': [
            {'severity': 'M', 'narrative': 'what-is-alpha', 'line': 12, 'finding': 'two names for one thing', 'fixed': True},
            {'severity': 'H', 'narrative': 'what-is-alpha', 'line': 30, 'finding': 'a wrong minimum', 'fixed': True},
            {'severity': 'H', 'narrative': 'what-is-alpha', 'finding': 'a section missing', 'fixed': False},
            {'severity': 'L', 'narrative': 'what-is-alpha', 'line': 3, 'finding': 'a typo', 'fixed': True}]})
        aims, found = out['body'].split('\n\n')
        self.assertEqual(aims.split('\n')[2], '| what-is-alpha | concise | met | 168 of 1,800 words |')
        self.assertEqual([r.split(' | ')[0] for r in found.split('\n')[2:]], ['| H1', '| H2', '| M1', '| L1'])  # by severity, then as given
        self.assertIn('| H2 | what-is-alpha | a section missing | decision |', found)
        self.assertIn('| M1 | what-is-alpha:12 | two names for one thing | fixed |', found)
        self.assertEqual(out['decisions'], ['an earlier one', 'H2 (what-is-alpha): a section missing'])
        for bad, msg in (({'aims': [{'narrative': 'n', 'axis': 'a', 'grade': 'good'}]}, 'a grade'), ({'aims': {}}, '"aims" is'),
                         ({'findings': [{'severity': 'X', 'finding': 'f', 'fixed': True}]}, 'a severity'), ({'findings': {}}, '"findings" is')):
            with self.assertRaisesRegex(SummaryError, msg):
                build(self.root, 'lint', dict({'title': 'Lint'}, **bad))

    def test_a_summary_without_them_is_kept(self):
        data = {'title': 'Sources', 'body': 'b', 'sources_note': 1}
        self.assertIs(build(self.root, 'ingest', data), data)
        other = {'title': 'q', 'sources': {'x': 'y'}}  # another step's field: not this step's table
        self.assertIs(build(self.root, 'narrative', other), other)
        self.assertEqual(cell('a\n b | c'), 'a b \\| c')


class Publish(helpers.WikiTestCase):
    def test_publish_summary_builds_them(self):
        pub = lambda *a: helpers.run('publish.py', ['--root', self.root, *a])  # noqa: E731
        self.assertEqual(pub('start', 'run', '--title', 't', '--prompt', 'p').code, 0)
        r = pub('summary', 'lint', '--json', json.dumps({'title': 'Lint: alpha', 'findings': [
            {'severity': 'H', 'narrative': 'what-is-alpha', 'finding': 'a section missing', 'fixed': False}]}))
        self.assertEqual(r.code, 0, r.err)
        saved = json.loads(helpers.read(self.root, '.git/sllmwiki/runs/run/summaries/lint.lint-alpha.json'))
        self.assertIn('| H1 | what-is-alpha | a section missing | decision |', saved['body'])
        self.assertEqual(saved['decisions'], ['H1 (what-is-alpha): a section missing'])
        r = pub('summary', 'ingest', '--json', json.dumps({'title': 'Sources', 'sources': {'nope': 'x'}}))
        self.assertEqual(r.code, 1)
        self.assertIn('the ingest summary: "sources" names no source nope', r.err)
        self.assertFalse(os.path.exists(os.path.join(self.root, '.git/sllmwiki/runs/run/summaries/ingest.json')))


if __name__ == '__main__':
    unittest.main()
