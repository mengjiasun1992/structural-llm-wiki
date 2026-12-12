"""Tests for sllmwiki ci: the checks a wiki's CI runs, in one command, on any CI or none (issue #252)."""

import os
import unittest
from unittest import mock

import helpers

NARRATIVE = 'sllmwiki/narratives/what-is-alpha.md'


class Ci(helpers.WikiTestCase):
    def setUp(self):
        super().setUp()
        env = mock.patch.dict(os.environ, {'SLLMWIKI_MARKDOWNLINT': 'off'})  # tests never run npx
        env.start()
        self.addCleanup(env.stop)

    def ci(self, *argv):
        return helpers.run('ci.py', ['--root', self.root, *argv])

    def test_a_clean_wiki_passes(self):
        r = self.ci()
        self.assertEqual(r.code, 0, r.out)
        self.assertIn('## wiki-check: passed', r.out)
        self.assertIn('## narrative-format: passed', r.out)
        self.assertNotIn('book parse', r.out)  # only with --vendor
        self.assertTrue(r.out.rstrip().endswith('ci: 2 of 2 passed'))

    def test_every_check_runs_and_a_failure_fails(self):
        self.write(NARRATIVE, self.read(NARRATIVE).replace('# What is alpha?', 'No title here'))
        r = self.ci('--visibility', 'private')
        self.assertEqual(r.code, 1)
        self.assertIn('## narrative-format: FAILED', r.out)
        self.assertIn('## wiki-check:', r.out)  # ran too: one run reports every problem
        self.assertIn('failed: ', r.out.splitlines()[-1])

    def test_changed_checks_only_the_branchs_narratives(self):
        # an older problem on the default branch doesn't stop a run that didn't make it
        self.write(NARRATIVE, self.read(NARRATIVE).replace('# What is alpha?', 'No title here'))
        helpers.git(self.root, 'commit', '-qam', 'an old problem')
        helpers.git(self.root, 'switch', '-q', '-c', 'sllmwiki/run')
        r = self.ci('--changed')
        self.assertNotIn('narrative-format', r.out)  # the run changed no narrative
        helpers.add_narrative(self.root, 'how-does-beta-work', 'How does beta work?')
        helpers.git(self.root, 'add', '-A')
        helpers.git(self.root, 'commit', '-qm', 'beta')
        mod = helpers.load_script('ci.py')
        self.assertEqual([os.path.basename(f) for f in mod.changed_narratives(self.root, 'mainline')], ['how-does-beta-work.md'])
        self.assertIn('## narrative-format: passed', self.ci('--changed', '--base', 'mainline').out)

    def test_book_parse_with_its_vendored_files(self):
        calls = []

        def fake(argv):
            calls.append(argv)
            print('DIAGRAM_SYNTAX x.md:3: bad')
            return 1
        with mock.patch('sllmwiki.commands.book.main', side_effect=fake):
            r = self.ci('--vendor', '/v', '--base', 'mainline')
        self.assertEqual(calls, [['parse', '--root', self.root, '--vendor', '/v', '--base', 'mainline']])
        self.assertIn('## book parse: FAILED\n\nDIAGRAM_SYNTAX x.md:3: bad', r.out)
        self.assertEqual(r.code, 1)

    def read(self, rel):
        return helpers.read(self.root, rel)


if __name__ == '__main__':
    unittest.main()
