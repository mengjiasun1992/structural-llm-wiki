"""Tests for lib/domains.py and sllmwiki tag-tree domains: where a tag overview should start, at tag resolution
(docs/tag_overview_domains_design.md, issue #282), wiki-check's AREA_WITHOUT_OVERVIEW, and a domain overview's list of
its areas."""

import json
import re
import tempfile
import unittest

import helpers
from sllmwiki.lib import domains, manifest, tagoverview, tagtree
from test_tagoverview import HEAD, hub_text

# root-topic > leaf-a, leaf-b (the fixture's), area-x > x-one, x-two, and area-y; other-root > o-leaf
TAGS = helpers.TAGS_YAML + '''
area-x:
  description: Area x
  parent: root-topic

x-one:
  description: X one
  parent: area-x

x-two:
  description: X two
  parent: area-x

area-y:
  description: Area y
  parent: root-topic

other-root:
  description: Another root
  parent: null

o-leaf:
  description: O leaf
  parent: other-root
'''

TERMINOLOGY = re.compile(r'(## 2\. Terminology\n\n)(?:.*\n\n)?(\| Term \| Definition \|\n\|---\|---\|\n)(?:\|.*\n)+')


def terms(n, prefix='Term'):
    return [(f'{prefix} {chr(97 + i)}', f'What {prefix.lower()} {chr(97 + i)} is.') for i in range(n)]


class Base(helpers.WikiTestCase):
    def setUp(self):
        super().setUp()
        self.write('sllmwiki/tags/tags.yaml', TAGS)
        helpers.git(self.root, 'commit', '-qam', 'tags')

    def narrative(self, slug, primary, rows):
        """A narrative under primary whose Terminology defines rows [(term, definition)]."""
        helpers.add_narrative(self.root, slug, f'What is {slug}?', primary=(primary,))
        table = ''.join(f'| **{t}** | {d} |\n' for t, d in rows)
        rel = f'sllmwiki/narratives/{slug}.md'
        self.write(rel, TERMINOLOGY.sub(lambda m: m.group(1) + m.group(2) + table, self.read(rel), count=1))

    def overview(self, slug, tag, glossary=None):
        self.write(f'sllmwiki/narratives/{slug}.md', hub_text(glossary) if glossary else hub_text())
        self.write('sllmwiki/narratives/manifest.yaml', self.read('sllmwiki/narratives/manifest.yaml')
                   + f'\n{slug}:\n  template: tag_overview\n  tags:\n    primary: [{tag}]\n    supporting: []\n  read: {{}}\n')

    def tree(self):
        return tagtree.load(self.root)

    def codes(self, questions=None, new=()):
        return [(f.code, f.tag) for f in domains.findings(self.root, self.tree(), questions, new)]

    def run_domains(self, *argv, as_json=False):
        return helpers.run('tag-tree', ['--root', self.root] + (['--json'] if as_json else []) + ['domains', *argv])


class Vocabulary(Base):
    def test_terms_where_they_meet(self):
        self.narrative('n1', 'x-one', [('Shared', 'a.'), ('Mine', 'b.'), ('GPU', 'c.'), ('Retry', 'd.')])
        self.narrative('n2', 'x-two', [('shared', 'a.'), ('Retry', 'd.')])
        self.narrative('n3', 'o-leaf', [('Across', 'e.'), ('Retry', 'd.')])
        self.narrative('n4', 'leaf-b', [('Across', 'e.')])
        self.overview('hub', 'leaf-a')  # its Glossary holds Retry
        tree = self.tree()
        vocab = domains.vocabulary(self.root, tree)
        self.assertNotIn('hub', vocab)
        self.assertEqual(vocab['n1'], {'shared': 'Shared', 'mine': 'Mine'})  # no abbreviation, no Glossary term
        self.assertEqual(domains.meetings(tree, vocab), {'area-x': [('Shared', ['n1', 'n2'])], None: [('Across', ['n3', 'n4'])]})
        self.assertEqual(domains.lowest_common(tree, ['x-one', 'x-two', 'area-x']), 'area-x')
        self.assertEqual(domains.lowest_common(tree, ['x-one', 'leaf-a']), 'root-topic')
        self.assertEqual(domains.covered(tree), {'leaf-a'})


class Growing(Base):
    def fill(self, n_terms, n_narratives, tag='area-x'):
        under = {'area-x': ['x-one', 'x-two'], 'x-one': ['x-one']}[tag]
        for i in range(n_narratives):
            self.narrative(f'n{i}', under[i % len(under)], terms(n_terms))

    def test_at_its_thresholds(self):
        self.fill(domains.MIN_TERMS, domains.MIN_NARRATIVES)
        self.assertEqual(self.codes(), [('DOMAIN_GROWING', 'area-x')])
        f = domains.findings(self.root, self.tree())[0]
        self.assertEqual(f.data['narratives'], ['n0', 'n1', 'n2', 'n3'])
        self.assertEqual(f.data['terms'][0], {'term': 'Term a', 'narratives': ['n0', 'n1', 'n2', 'n3']})
        self.assertEqual(self.codes([['x-one']]), [('DOMAIN_GROWING', 'area-x')])  # a question under it lands in it
        self.assertEqual(self.codes([['area-x']]), [('DOMAIN_GROWING', 'area-x')])
        self.assertEqual(self.codes([['leaf-a'], ['o-leaf']]), [])  # questions elsewhere: left out
        r = helpers.run('wiki-check', ['--json', '--visibility', 'private'], cwd=self.root)
        self.assertIn('AREA_WITHOUT_OVERVIEW', r.out)
        r = self.run_domains()
        self.assertEqual(r.code, 1)
        self.assertIn('DOMAIN_GROWING           3 terms are defined again across 4 narratives under area-x', r.out)
        self.assertIn('    Term a: n0, n1, n2, n3', r.out)
        self.assertIn('tag-tree domains: 1 finding(s)', r.out)

    def test_with_the_glossary_it_starts_from(self):  # the one call a build makes seeds the Glossary
        self.fill(domains.MIN_TERMS, domains.MIN_NARRATIVES)
        r = self.run_domains('--glossary', '--question', 'x-one')
        self.assertEqual(r.code, 1)
        self.assertIn('    Term c: n0, n1, n2, n3\n\nGlossary for a tag overview of area-x: 3 term(s)', r.out)
        self.assertIn('### T\n\n| Term | Kind | Definition | Link |\n|---|---|---|---|\n| **Term a** |  | What term a is. | [What is n0?](n0.md) |', r.out)
        self.assertTrue(r.out.endswith('\ntag-tree domains: 1 finding(s)\n'))
        self.assertNotIn('Glossary for', self.run_domains('--question', 'x-one').out)
        found = json.loads(self.run_domains('--question', 'x-one', '--glossary', as_json=True).out)
        self.assertEqual(found[0]['glossary'][0]['terms'][0], {'term': 'Term a', 'differ': False, 'definitions': [
            {'narrative': f'n{i}', 'definition': 'What term a is.'} for i in range(4)]})
        self.assertNotIn('glossary', json.loads(self.run_domains('--question', 'x-one', as_json=True).out)[0])

    def test_reading_plan_order_ends_with_them(self):  # where a run that skipped steps/tags.md §4 still sees them
        self.fill(domains.MIN_TERMS, domains.MIN_NARRATIVES)
        with tempfile.TemporaryDirectory() as tmp:
            grades = f'{tmp}/grades.json'
            with open(grades, 'w', encoding='utf-8') as f:
                f.write('{}')
            plan = lambda *a: helpers.run('reading-plan', ['--root', self.root, 'order', '--grades', grades, *a])  # noqa: E731
            r = plan('--primary', 'x-one')
            self.assertEqual(r.code, 0)
            self.assertTrue(r.out.endswith(
                "\nTag overviews this question's area needs, written before its narratives (steps/tags.md §4); "
                'sllmwiki tag-tree domains --glossary --question x-one prints each Glossary to start from:\n'
                '- DOMAIN_GROWING 3 terms are defined again across 4 narratives under area-x, which no tag overview covers: '
                'start one, and bring them in line\n'), r.out)
            self.assertEqual([f['tag'] for f in json.loads(plan('--primary', 'x-one', '--json').out)['overviews']], ['area-x'])
            self.assertNotIn('Tag overviews', plan('--primary', 'o-leaf').out)  # elsewhere: nothing to write first
            self.assertEqual(json.loads(plan('--primary', 'o-leaf', '--json').out)['overviews'], [])

    def test_a_new_narrative_waits_for_the_overview(self):  # finish-narrative refuses it, so a run can't skip steps/tags.md §4
        self.fill(domains.MIN_TERMS, domains.MIN_NARRATIVES)
        wait = 'new-one is new, and its area needs a tag overview first'

        def finish(slug, primary):
            r = helpers.run('finish-narrative', [slug, '--primary', primary, '--read', 'alpha-doc', '--no-prerequisites', '--root', self.root])
            return r.code, r.out + r.err

        self.write('sllmwiki/narratives/new-one.md', helpers.narrative_text('What is new?'))
        code, out = finish('new-one', 'x-one')
        self.assertEqual(code, 1)
        self.assertIn(f'{wait}, so it uses that Glossary from its first draft: DOMAIN_GROWING 3 terms are defined again across 4 '
                      'narratives under area-x', out)
        self.assertIn('Write the overview with the tag_overview template, its Glossary from sllmwiki tag-tree domains --glossary '
                      '--question x-one, finish it', out)
        self.assertNotIn('new-one', manifest.load(self.root, 'narratives'))  # refused: nothing recorded
        self.assertNotIn(wait, finish('n0', 'x-one')[1])  # an existing narrative isn't held up
        self.write('sllmwiki/narratives/hub.md', helpers.overview_text('area-x', terms(3)))
        self.assertNotIn('needs a tag overview first', finish('hub', 'area-x')[1])  # the overview itself goes first
        self.assertIn('hub', manifest.load(self.root, 'narratives'))
        self.assertNotIn(wait, finish('new-one', 'x-one')[1])

    def test_one_term_too_few(self):
        self.fill(domains.MIN_TERMS - 1, domains.MIN_NARRATIVES)
        self.assertEqual(self.codes(), [])

    def test_one_narrative_too_few(self):
        self.fill(domains.MIN_TERMS, domains.MIN_NARRATIVES - 1)
        self.assertEqual(self.codes(), [])
        r = self.run_domains(as_json=True)
        self.assertEqual((r.code, json.loads(r.out)), (0, []))
        r = helpers.run('wiki-check', ['--json', '--visibility', 'private'], cwd=self.root)
        self.assertNotIn('AREA_WITHOUT_OVERVIEW', r.out)

    def test_never_under_an_overview_or_on_a_root(self):
        for i in range(4):
            self.narrative(f'r{i}', ['leaf-a', 'leaf-b'][i % 2], terms(3))  # meet at root-topic: too few for a root
        self.assertEqual(self.codes(), [])
        self.fill(3, 4)
        self.overview('hub', 'area-x')
        self.assertEqual(self.codes(), [])


class Missing(Base):
    def test_terms_meeting_at_a_root(self):
        rare = terms(18, 'Rare')  # 18 shared by 3 of 5 narratives weigh 18 × log(6 / 3), over GROUP_WEIGHT
        for i, tag in enumerate(['x-one', 'area-y', 'leaf-a']):
            self.narrative(f'm{i}', tag, rare)
        self.narrative('lone', 'leaf-b', [('Solo', 'f.')])
        self.assertEqual(self.codes(), [('DOMAIN_MISSING', 'root-topic')])
        f = domains.findings(self.root, self.tree())[0]
        self.assertEqual(f.data['groups'], [{'narratives': ['m0', 'm1', 'm2'], 'tags': ['area-y', 'leaf-a', 'x-one'],
                                             'terms': [n for n, _ in rare[:6]]}])
        self.assertEqual(self.codes([['o-leaf']]), [])
        r = self.run_domains('--question', 'area-y')
        self.assertIn('18 terms meet only at the root root-topic', r.out)
        self.assertIn('    3 narratives under area-y, leaf-a, x-one: Rare a, Rare b', r.out)

    def test_one_term_short(self):
        for i, tag in enumerate(['x-one', 'area-y']):
            self.narrative(f'm{i}', tag, terms(domains.MIN_ROOT_TERMS - 1))
        self.assertEqual(self.codes(), [])

    def test_groups_join_on_rare_shared_terms(self):
        vocab = {'a': {'x': 'X', 'y': 'Y'}, 'b': {'x': 'X', 'y': 'Y'}, 'c': {'z': 'Z'}, 'd': {'z': 'Z'}}
        self.assertEqual(domains.groups(vocab, list(vocab)), [])  # two shared terms among four narratives weigh too little
        vocab = {k: {f't{i}': f'T{i}' for i in range(12)} for k in 'ab'}
        vocab.update({k: {'u': 'U'} for k in 'cdefg'})
        self.assertEqual(domains.groups(vocab, list(vocab)), [(['a', 'b'], [f'T{i}' for i in (0, 1, 10, 11, 2, 3)])])


class Open(Base):
    def test_a_new_tag_with_questions_or_children(self):
        q = [['x-one']] * domains.MIN_QUESTIONS
        self.assertEqual(self.codes(q, new=['x-one']), [('DOMAIN_OPEN', 'x-one')])
        self.assertEqual(self.codes(q[1:], new=['x-one']), [])
        self.assertEqual(self.codes([['x-one']], new=['area-x']), [('DOMAIN_OPEN', 'area-x')])  # it has children
        self.assertEqual(self.codes(q, new=['root-topic']), [])  # never a root
        self.assertEqual(self.codes(None, new=['x-one']), [])  # only at resolution, with the questions
        self.overview('hub', 'area-x')
        self.assertEqual(self.codes(q, new=['x-one']), [])  # covered
        r = self.run_domains('--question', 'x-one', '--question', 'x-one,leaf-a', '--question', 'x-one', '--new', 'x-two,x-one')
        self.assertEqual(r.code, 0, r.out)

    def test_new_tags_from_the_branch(self):
        self.write('sllmwiki/tags/tags.yaml', TAGS + '\nfresh:\n  description: Fresh\n  parent: area-y\n')
        r = self.run_domains(*(['--question', 'fresh'] * 3))
        self.assertEqual(r.code, 1, r.out + r.err)
        self.assertIn('DOMAIN_OPEN              fresh is new, with 3 of the questions under it', r.out)

    def test_unknown_tags_are_a_usage_error(self):
        self.assertEqual(self.run_domains('--question', 'nope').code, 2)
        self.assertEqual(self.run_domains('--new', 'nope').code, 2)
        self.assertEqual(self.run_domains('--glossary', 'nope').code, 1)


AREA_A = f'### 5.1 A\n\n{HEAD}| **Alpha term** | Concept | The alpha term. | |'
AREA_B = f'### 5.1 B\n\n{HEAD}| **Beta term** | Concept | The beta term. | |'


class Domain(Base):
    def setUp(self):
        super().setUp()
        self.overview('hub-one', 'x-one', AREA_A)
        self.overview('hub-two', 'x-two', AREA_B)
        self.narrative('one-1', 'x-one', [('Own one', 'a.')])
        self.narrative('two-1', 'x-two', [('Alpha term', 'Here, used.')])  # x-two builds on x-one's terms
        self.narrative('two-2', 'x-two', [('Alpha term', 'Here, used.')])

    def test_a_domain_tag_without_an_overview(self):
        tree = self.tree()
        self.assertEqual(domains.areas(tree), {'area-x': ['hub-one', 'hub-two']})
        self.assertEqual(domains.area_order(self.root, tree, ['hub-two', 'hub-one']),
                         (['hub-one', 'hub-two'], {('hub-two', 'hub-one'): (1.0, 0.0)}))
        self.assertEqual(self.codes(), [('DOMAIN_WITHOUT_OVERVIEW', 'area-x')])
        self.assertEqual(self.codes([['x-two']]), [('DOMAIN_WITHOUT_OVERVIEW', 'area-x')])
        self.assertEqual(self.codes([['leaf-a']]), [])
        r = self.run_domains()
        self.assertIn('its areas in this order: hub-one, hub-two', r.out)
        self.assertIn('    hub-one uses hub-two\'s terms in 0% of its narratives, the reverse 100%', r.out)
        r = self.run_domains(as_json=True)
        self.assertEqual(json.loads(r.out)[0]['data']['areas'], ['hub-one', 'hub-two'])

    def test_the_tree_shows_each_overview(self):
        r = helpers.run('tag-tree', ['--root', self.root, 'tree', '--brief'])
        self.assertIn('  x-one (0 sources, 2 narratives; tag overview hub-one)', r.out)
        self.assertIn('  area-x (0 sources, 0 narratives)', r.out)
        r = helpers.run('tag-tree', ['--root', self.root, 'show', 'x-two'])
        self.assertIn('  tag overview: hub-two', r.out)
        self.overview('hub-root', 'root-topic')
        d = json.loads(helpers.run('tag-tree', ['--root', self.root, '--json', 'show', 'area-y']).out)
        self.assertEqual(d['overview'], 'hub-root')  # an ancestor's covers it
        self.assertIsNone(json.loads(helpers.run('tag-tree', ['--root', self.root, '--json', 'show', 'o-leaf']).out)['overview'])

    def test_one_area_or_a_root_is_not_a_domain(self):
        helpers.run('manifest', ['--root', self.root, 'remove', 'narratives', 'hub-two'])
        self.assertEqual(self.codes(), [])
        self.overview('hub-x', 'area-x')
        self.overview('hub-y', 'area-y')
        self.assertEqual(domains.areas(self.tree()), {})  # their parent is a root

    def test_the_domain_overview_lists_its_areas_first(self):
        self.overview('hub-x', 'area-x')
        self.narrative('on-x', 'area-x', [('Own x', 'b.')])
        self.assertEqual(self.codes(), [])
        tree = self.tree()
        self.assertEqual(tagoverview.areas(tree), {'hub-x': ['hub-one', 'hub-two'], 'hub-one': [], 'hub-two': []})
        self.assertEqual(tagoverview.members(tree)['hub-x'], ['on-x'])  # it covers only what's filed on its tag
        r = helpers.run('wiki-check', ['--fix', '--json', '--visibility', 'private'], cwd=self.root)
        self.assertNotIn('TAG_OVERVIEW_LIST_OUTDATED', r.out)
        text = self.read('sllmwiki/narratives/hub-x.md')
        start = text.index(tagoverview.START)
        self.assertEqual(re.findall(r'^\d+\. \[[^]]*\]\(([^)]*)\.md\)', text[start:], re.M), ['hub-one', 'hub-two', 'on-x'])


class EvalFixture(unittest.TestCase):
    def test_each_case_gives_its_finding(self):  # evals/domains-*: the fixture they build
        for case, finding in (('growing', ('DOMAIN_GROWING', 'caching')), ('missing', ('DOMAIN_MISSING', 'root-topic')),
                              ('domain', ('DOMAIN_WITHOUT_OVERVIEW', 'caching'))):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as tmp:
                helpers.make_wiki(tmp, git=False)
                helpers.add_areas(tmp, case)
                found = domains.findings(tmp, tagtree.load(tmp))
                self.assertEqual([(f.code, f.tag) for f in found], [finding])
                with self.assertRaises(ValueError):
                    helpers.add_areas(tmp, 'nope')


class Glossary(Base):
    def test_the_rows_an_overview_starts_from(self):
        self.narrative('g1', 'x-one', [('Zeta', 'Last [\\[1\\]](../sources/alpha-doc.md#details). Here, the example.'),
                                       ('alpha', 'First; here, mine.'), ('3D', 'A number.'), ('GPU', 'Graphics.'), ('Retry', 'x.')])
        self.narrative('g2', 'x-two', [('Alpha', 'First.'), ('Zeta', 'Something else.')])
        self.narrative('g3', 'area-y', [('Elsewhere', 'Not under area-x.')])
        self.overview('hub', 'leaf-a')  # holds Retry
        tree = self.tree()
        self.assertEqual(domains.scope(tree, 'area-x'), ['g1', 'g2'])
        self.assertEqual(domains.glossary(self.root, tree, 'area-x'), [
            ('A', [('alpha', [('g1', 'First.'), ('g2', 'First.')], False)]),
            ('Z', [('Zeta', [('g1', 'Last [\\[1\\]](../sources/alpha-doc.md#details).'), ('g2', 'Something else.')], True)]),
            ('0-9', [('3D', [('g1', 'A number.')], False)])])
        self.overview('hub-two', 'x-two')
        self.assertEqual(domains.scope(self.tree(), 'area-x'), ['g1'])  # a nearer overview keeps its own
        r = self.run_domains('--glossary', 'area-x')
        self.assertEqual(r.code, 0)
        self.assertIn('### Z\n\n| Term | Kind | Definition | Link |\n|---|---|---|---|\n| **Zeta** |  | Last', r.out)
        self.assertIn('[What is g1?](g1.md) |', r.out)
        r = self.run_domains('--glossary', 'x-two', as_json=True)
        self.assertEqual(json.loads(r.out)[0]['terms'][0], {'term': 'Alpha', 'differ': False,
                                                            'definitions': [{'narrative': 'g2', 'definition': 'First.'}]})
        self.overview('hub-x', 'area-x')
        self.narrative('g4', 'x-one', [('Zeta', 'Third.')])
        r = self.run_domains('--glossary', 'x-one')
        self.assertIn('Defined differently:\n- Zeta:\n  - g1: Last', r.out)

    def test_general(self):
        self.assertEqual(domains.general('A thing. Here, the 8 GPUs.'), 'A thing.')
        self.assertEqual(domains.general('A thing; here, the 8 GPUs.'), 'A thing.')
        self.assertEqual(domains.general('Here, only this.'), '')
        self.assertEqual(domains.general(' No instance. '), 'No instance.')


if __name__ == '__main__':
    unittest.main()
