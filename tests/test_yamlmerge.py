"""Tests for lib/yamlmerge.py: tags.yaml and the manifests merged entry by entry, for publish sync (issue #226)."""

import unittest

import helpers  # noqa: F401 (puts the package on the path)
from sllmwiki.lib import wikiyaml
from sllmwiki.lib.yamlmerge import blocks, merge

BASE = '# The tags.\n\nroot:\n  description: Root\n  parent: null\n\nleaf:\n  description: A leaf\n  parent: root\n'


class Merge(unittest.TestCase):
    def test_blocks(self):
        header, found = blocks(BASE)
        self.assertEqual(header, '# The tags.\n')
        self.assertEqual(found, {'root': 'root:\n  description: Root\n  parent: null', 'leaf': 'leaf:\n  description: A leaf\n  parent: root'})
        self.assertEqual(blocks('# only a comment\n'), ('# only a comment\n', {}))

    def test_cases(self):
        ours_new = BASE + '\nmine:\n  description: Mine\n  parent: root\n'
        theirs_new = BASE + '\ntheirs:\n  description: Theirs\n  parent: root\n'
        cases = [  # (ours, theirs, the keys merged in order, conflicts)
            (ours_new, theirs_new, ['root', 'leaf', 'mine', 'theirs'], []),  # each side added one: both kept
            (ours_new, BASE.replace('A leaf', 'The leaf'), ['root', 'leaf', 'mine'], []),  # theirs edited one ours didn't
            (BASE.replace('A leaf', 'Mine'), BASE.replace('A leaf', 'Theirs'), ['root', 'leaf'], ['leaf']),  # both edited it
            (BASE.replace('A leaf', 'Same'), BASE.replace('A leaf', 'Same'), ['root', 'leaf'], []),  # the same edit
            (BASE.split('\nleaf:')[0] + '\n', theirs_new, ['root', 'theirs'], []),  # ours removed one theirs left alone
        ]
        for ours, theirs, keys, clash in cases:
            with self.subTest(keys=keys):
                text, conflicts = merge(BASE, ours, theirs)
                self.assertEqual(list(wikiyaml.parse(text)), keys)
                self.assertEqual(conflicts, clash)
                self.assertTrue(text.startswith('# The tags.\n\nroot:'))
        text, _ = merge(BASE, BASE.replace('Mine', 'x'), BASE.replace('# The tags.', '# Tags, renamed.'))
        self.assertTrue(text.startswith('# Tags, renamed.\n'))  # a header only theirs changed
        self.assertEqual(merge(BASE, BASE.replace('A leaf', 'Mine'), BASE.replace('A leaf', 'Theirs'))[0].count('Mine'), 1)  # ours kept


if __name__ == '__main__':
    unittest.main()
