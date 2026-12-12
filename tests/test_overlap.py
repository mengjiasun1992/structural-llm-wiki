"""Tests for sllmwiki overlap (issue #256)."""

import json
import math
import os
import unittest

import helpers
from sllmwiki.commands import overlap

# rare-1 is cited by two narratives, common by all four: sharing rare-1 makes two narratives closer than sharing common
CITES = {
    'how-does-alpha-retry': (('alpha-doc', 'common'), ('alpha-doc', 'rare-1'), ('alpha-doc', 'own-a')),
    'why-does-alpha-back-off': (('alpha-doc', 'common'), ('alpha-doc', 'rare-1'), ('beta-doc', 'own-b')),
    'how-does-beta-cache': (('alpha-doc', 'common'), ('beta-doc', 'rare-2'), ('beta-doc', 'own-c')),
    'when-does-beta-expire': (('alpha-doc', 'common'), ('beta-doc', 'rare-2'), ('beta-doc', 'own-d')),
}
PRIMARY = {'how-does-alpha-retry': 'leaf-a', 'why-does-alpha-back-off': 'leaf-a', 'how-does-beta-cache': 'leaf-b', 'when-does-beta-expire': 'leaf-b'}


class Overlap(helpers.WikiTestCase):
    def setUp(self):
        super().setUp()
        # the fixture's own what-is-alpha cites alpha-doc#details, which no one else does
        for slug, cites in CITES.items():
            helpers.add_narrative(self.root, slug, slug.replace('-', ' ').capitalize() + '?', primary=(PRIMARY[slug],), cites=cites)
        manifest = self.read('sllmwiki/narratives/manifest.yaml')
        self.write('sllmwiki/narratives/manifest.yaml', manifest.replace(
            '\nhow-does-alpha-retry:\n  template: technical_brief_overview\n',
            '\nhow-does-alpha-retry:\n  template: technical_brief_overview\n  owns: how alpha retries, step by step\n'))

    def run_it(self, *argv):
        return helpers.run('overlap.py', [*argv, '--root', self.root])

    def found(self, *argv):
        r = self.run_it(*argv, '--json')
        self.assertEqual(r.code, 0, r.err)
        return json.loads(r.out)['found']

    def test_slug_ranks_rare_shared_sections_first(self):
        found = self.found('--slug', 'how-does-alpha-retry')
        self.assertEqual(found[0]['narrative'], 'why-does-alpha-back-off')
        self.assertEqual(found[0]['shared'], ['alpha-doc#rare-1', 'alpha-doc#common'])  # rarest first
        self.assertEqual({f['narrative'] for f in found[1:]}, {'how-does-beta-cache', 'when-does-beta-expire'})
        self.assertGreater(found[0]['score'], found[1]['score'])
        self.assertNotIn('what-is-alpha', [f['narrative'] for f in found])  # it shares nothing

    def test_sources_rank_the_narratives_citing_the_plan(self):
        found = self.found('--sources', 'beta-doc')
        self.assertEqual([f['narrative'] for f in found],
                         ['how-does-beta-cache', 'when-does-beta-expire', 'why-does-alpha-back-off'])  # all cite beta-doc, ties by name
        self.assertEqual(found[0]['shared'], ['beta-doc'])
        self.assertEqual(self.found('--sources', 'alpha-doc,beta-doc'), self.found('--sources', 'alpha-doc', 'beta-doc'))
        tagged = self.found('--sources', 'beta-doc', '--tag', 'leaf-a')
        self.assertEqual([f['narrative'] for f in tagged], ['why-does-alpha-back-off'])

    def test_tag_lists_its_closest_pairs(self):
        found = self.found('--tag', 'root-topic', '--limit', '2')
        self.assertEqual([f['narratives'] for f in found],
                         [['how-does-alpha-retry', 'why-does-alpha-back-off'], ['how-does-beta-cache', 'when-does-beta-expire']])
        self.assertEqual(found[0]['owns'], ['how alpha retries, step by step', ''])
        leaf = self.found('--tag', 'leaf-b')
        self.assertEqual([f['narratives'] for f in leaf], [['how-does-beta-cache', 'when-does-beta-expire']])

    def test_tag_overviews_are_never_compared(self):
        helpers.add_narrative(self.root, 'what-does-root-topic-cover', 'What does root topic cover?', template='tag_overview',
                              cites=CITES['how-does-alpha-retry'])
        self.assertNotIn('what-does-root-topic-cover', [f['narrative'] for f in self.found('--slug', 'how-does-alpha-retry')])
        r = self.run_it('--slug', 'what-does-root-topic-cover')
        self.assertEqual(r.code, 1)
        self.assertIn('a tag overview is never compared', r.err)

    def test_text_output(self):
        r = self.run_it('--slug', 'why-does-alpha-back-off', '--limit', '1')
        self.assertEqual(r.code, 0, r.err)
        self.assertIn('closest to why-does-alpha-back-off (a ranked list to read, not a verdict):', r.out)
        self.assertIn('1. ', r.out)
        self.assertIn('   owns: how alpha retries, step by step', r.out)
        self.assertIn('   shares 2: alpha-doc#rare-1, alpha-doc#common', r.out)
        pair = self.run_it('--tag', 'leaf-a').out
        self.assertIn('how-does-alpha-retry  <->  why-does-alpha-back-off', pair)
        self.assertIn('   owns (1): how alpha retries', pair)
        self.assertNotIn('owns (2)', pair)  # no owns line, none printed

    def test_long_shared_lists_are_cut(self):
        many = tuple(('alpha-doc', f'part-{k}') for k in range(8))
        helpers.add_narrative(self.root, 'one-way', 'One way?', cites=many)
        helpers.add_narrative(self.root, 'another-way', 'Another way?', cites=many)
        out = self.run_it('--slug', 'one-way', '--limit', '1').out
        self.assertIn('shares 8: ', out)
        self.assertTrue(out.rstrip().endswith(', …'))

    def test_nothing_shared(self):
        r = self.run_it('--slug', 'what-is-alpha')
        self.assertEqual((r.code, r.out.strip()), (0, 'closest to what-is-alpha: none share a cited source'))
        self.assertEqual(self.found('--slug', 'what-is-alpha'), [])

    def test_errors(self):
        for argv, code, msg in [((), 2, 'give --sources, --slug or --tag'),
                                (('--sources', 'alpha-doc', '--slug', 'what-is-alpha'), 2, 'give --sources'),
                                (('--slug', 'what-is-alpha', '--tag', 'leaf-a'), 2, '--tag goes with --sources'),
                                (('--tag', 'leaf-a', '--limit', '0'), 2, '--limit must be 1 or more'),
                                (('--tag', 'nope'), 1, 'no tag nope'),
                                (('--slug', 'nope'), 1, 'no narrative nope'),
                                (('--sources', 'alpha-doc', 'nope', 'gone'), 1, 'no source nope, gone')]:
            with self.subTest(argv=argv):
                r = self.run_it(*argv)
                self.assertEqual(r.code, code, r.err)
                self.assertIn(msg, r.err)


class Branches(helpers.WikiTestCase):
    """--branches: narratives other runs wrote and haven't merged, so parallel builds see each other."""

    def setUp(self):
        super().setUp()
        for slug in ('how-does-alpha-retry', 'how-does-beta-cache'):
            helpers.add_narrative(self.root, slug, slug.replace('-', ' ').capitalize() + '?', primary=(PRIMARY[slug],), cites=CITES[slug])
        self.git('add', '-A')
        self.git('commit', '-q', '-m', 'two narratives')
        # another run: a new narrative close to how-does-beta-cache, a change to how-does-alpha-retry, and a tag overview
        self.git('checkout', '-q', '-b', 'sllmwiki/beta-evict')
        helpers.add_narrative(self.root, 'how-does-beta-evict', 'How does beta evict?', primary=('leaf-b',),
                              cites=(('beta-doc', 'rare-2'), ('beta-doc', 'own-c'), ('beta-doc', 'evict')))
        helpers.add_narrative(self.root, 'what-does-leaf-b-cover', 'What does leaf b cover?', template='tag_overview',
                              cites=CITES['how-does-beta-cache'])
        self.write('sllmwiki/narratives/how-does-alpha-retry.md', helpers.narrative_text('How does alpha retry?', (('beta-doc', 'evict'),)))
        self.git('add', '-A')
        self.git('commit', '-q', '-m', 'another run')
        # a run with nothing new, and this run
        self.git('checkout', '-q', '-b', 'sllmwiki/nothing-new', 'mainline')
        self.git('checkout', '-q', '-b', 'sllmwiki/this-run', 'mainline')

    def git(self, *args):
        return helpers.git(self.root, *args)

    def found(self, *argv):
        r = helpers.run('overlap.py', [*argv, '--json', '--root', self.root])
        self.assertEqual(r.code, 0, r.err)
        return [f.get('narrative') or f['narratives'] for f in json.loads(r.out)['found']]

    def test_without_branches_only_this_tree(self):
        self.assertEqual(self.found('--slug', 'how-does-beta-cache'), ['how-does-alpha-retry'])

    def test_branches_add_unmerged_narratives(self):
        found = self.found('--slug', 'how-does-beta-cache', '--branches')
        self.assertEqual(found[0], 'how-does-beta-evict@sllmwiki/beta-evict')
        self.assertNotIn('what-does-leaf-b-cover@sllmwiki/beta-evict', found)  # a tag overview, never compared
        # the other run changed how-does-alpha-retry: its version replaces this tree's, and now shares nothing
        self.assertNotIn('how-does-alpha-retry', found)
        self.assertEqual(self.found('--slug', 'how-does-beta-evict@sllmwiki/beta-evict', '--branches')[0], 'how-does-beta-cache')

    def test_tag_filter_reads_the_branch_manifest(self):
        self.assertEqual(self.found('--sources', 'beta-doc', '--tag', 'leaf-b', '--branches'),
                         ['how-does-beta-cache', 'how-does-beta-evict@sllmwiki/beta-evict'])
        pairs = self.found('--tag', 'leaf-b', '--branches')
        self.assertEqual(pairs, [['how-does-beta-cache', 'how-does-beta-evict@sllmwiki/beta-evict']])

    def test_text_already_here_is_not_repeated(self):
        # this run took the other run's narrative as is (say, after publish sync): listed once, as this tree's
        self.git('checkout', '-q', 'sllmwiki/beta-evict', '--', 'sllmwiki/narratives/how-does-beta-evict.md', 'sllmwiki/narratives/manifest.yaml')
        found = self.found('--slug', 'how-does-beta-cache', '--branches')
        self.assertIn('how-does-beta-evict', found)
        self.assertNotIn('how-does-beta-evict@sllmwiki/beta-evict', found)

    def test_a_branch_with_no_common_history_is_skipped(self):
        self.git('checkout', '-q', '--orphan', 'sllmwiki/orphan')
        self.git('commit', '-q', '-m', 'unrelated')
        self.git('checkout', '-q', 'sllmwiki/this-run')
        self.assertEqual(self.found('--slug', 'how-does-beta-cache', '--branches')[0], 'how-does-beta-evict@sllmwiki/beta-evict')

    def test_origin_branches_are_fetched(self):
        origin = os.path.join(self.tmp, 'origin.git')
        self.git('init', '-q', '--bare', origin)
        self.git('remote', 'add', 'origin', origin)
        self.git('push', '-q', 'origin', 'mainline', 'sllmwiki/beta-evict', 'sllmwiki/this-run')
        self.git('branch', '-q', '-D', 'sllmwiki/beta-evict')  # only origin has it now, and this clone hasn't fetched it
        self.git('update-ref', '-d', 'refs/remotes/origin/sllmwiki/beta-evict')
        self.assertEqual(self.found('--slug', 'how-does-beta-cache', '--branches')[0], 'how-does-beta-evict@sllmwiki/beta-evict')
        self.assertNotIn('sllmwiki/this-run', ' '.join(self.found('--tag', 'root-topic', '--branches')[0]))  # this run, once


class Units(unittest.TestCase):
    def test_weights_favor_rare_items(self):
        w = overlap.weights([{'a', 'b'}, {'a'}, {'a', 'c'}])
        self.assertAlmostEqual(w['a'], math.log(4 / 3))  # in every set: little, never zero
        self.assertGreater(w['b'], w['a'])
        self.assertEqual(w['b'], w['c'])

    def test_similarity(self):
        w = {'a': 1.0, 'b': 1.0, 'c': 2.0}
        self.assertAlmostEqual(overlap.similarity({'a', 'c'}, {'c', 'b'}, w), 2 / 4)
        self.assertEqual(overlap.similarity(set(), set(), w), 0.0)

    def test_a_tie_stays_a_tie_whatever_the_order(self):
        # the same weights met in another order: Python 3.9's sum gave 0.37500000000000006 and 0.37499999999999994,
        # which flipped two tied pairs on CI
        a, b = {1, 2, 3}, {1, 2, 3, 4}
        self.assertEqual(overlap.similarity(a, b, {1: .1, 2: .2, 3: .3, 4: 1.0}),
                         overlap.similarity(a, b, {1: .3, 2: .2, 3: .1, 4: 1.0}))
        self.assertEqual(overlap.by_sources({'n1': {'a#x', 'b#x', 'c#x'}, 'n2': {'d#x', 'e#x', 'f#x'}}, set('abcdef'))[0][0],
                         overlap.by_sources({'n1': {'a#x', 'b#x', 'c#x'}, 'n2': {'d#x', 'e#x', 'f#x'}}, set('abcdef'))[1][0])


if __name__ == "__main__":
    unittest.main()
