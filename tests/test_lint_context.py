"""Tests for sllmwiki lint-context: everything lint reads about its narratives, in one call (issue #230)."""

import os
import sys
import types
import unittest

import helpers

CMD = 'lint-context.py'


class LintContext(helpers.WikiTestCase):
    def setUp(self):
        super().setUp()
        helpers.add_cited_narrative(self.root)

    def ctx(self, *argv):
        return helpers.run(CMD, ['--root', self.root, *argv])

    def test_one_call_holds_every_part(self):
        r = self.ctx(helpers.CITED_SLUG)
        self.assertEqual(r.code, 0, r.err)
        order = [f'# lint-context: {helpers.CITED_SLUG}', '## Cited sections (sllmwiki cited-sections)',
                 '## Abstract and Terminology of the narratives sharing a primary tag', '### what-is-alpha',
                 '## Format (sllmwiki narrative-format)', '## Numbers for the aim (sllmwiki narrative-format --stats)',
                 '## Prerequisites (sllmwiki prerequisites propose)', '# lint-context: the wiki',
                 '## Consistency (sllmwiki wiki-check)', '## Tags (sllmwiki tag-tree review --new leaf-a)', '## Areas (sllmwiki tag-tree domains)']
        self.assertEqual([r.out.index(h) for h in order], sorted(r.out.index(h) for h in order))
        cited = helpers.run('cited-sections.py', ['--root', self.root, helpers.CITED_SLUG]).out.rstrip('\n')
        self.assertIn(cited, r.out)  # each part is that command's own output
        self.assertIn('Part 3', r.out)
        self.assertIn('## 1. Abstract', r.out.split('### what-is-alpha')[1])  # a sibling's Abstract and Terminology
        self.assertIn('## 2. Terminology', r.out.split('### what-is-alpha')[1].split('## Format')[0])
        self.assertIn('narrative-format: 0 error(s)', r.out)
        self.assertIn('wiki-check:', r.out)

    def test_claims_only_and_several(self):
        r = self.ctx(helpers.CITED_SLUG, 'what-is-alpha', '--claims-only')
        self.assertEqual(r.code, 0, r.err)
        self.assertNotIn('Part 3\n', r.out.split('# lint-context: what-is-alpha')[0])  # no section text
        self.assertEqual(r.out.count('# lint-context: the wiki'), 1)  # the wiki's checks once for all
        self.assertIn(f'### {helpers.CITED_SLUG}', r.out.split('# lint-context: what-is-alpha')[1])

    def test_a_narrative_alone_and_a_missing_one(self):
        os.remove(os.path.join(self.root, 'sllmwiki/narratives/what-is-alpha.md'))
        r = self.ctx(helpers.CITED_SLUG)
        self.assertIn('## Abstract and Terminology of the narratives sharing a primary tag\n\n(nothing)', r.out)
        r = self.ctx('nope')
        self.assertEqual(r.code, 1)
        self.assertIn('no narrative nope', r.err)


class Run(unittest.TestCase):
    def test_a_command_that_exits_is_caught(self):
        cmd = types.SimpleNamespace(main=lambda argv: (print('said'), print('refused', file=sys.stderr), sys.exit(1)))  # as cli.fail
        self.assertEqual(helpers.load_script(CMD).run(cmd, []), 'said\nrefused')


if __name__ == '__main__':
    unittest.main()
