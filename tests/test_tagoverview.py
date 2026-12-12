"""Tests for lib/tagoverview.py: tag overviews, their Glossary and generated lists (docs/tag_overview_design.md), the owns line,
and merging a narrative into another (sllmwiki manifest remove narratives <key> --replaced-by <slug>)."""

import json
import os
import re
import unittest

import helpers
from sllmwiki.lib import config, manifest, metadata, narrativecheck, tagoverview, tagtree, templates

HUB = 'what-do-the-narratives-on-root-topic-share'
ALPHA = 'sllmwiki/narratives/what-is-alpha.md'
TERM = '| **Retry** (RT), also: re-send, resend | Concept | Sending a failed request again [\\[1\\]](../sources/alpha-doc.md#details). | [What is alpha?](what-is-alpha.md) |'
HEAD = '| Term | Kind | Definition | Link |\n|---|---|---|---|\n'
GLOSSARY = f'### 5.1 R\n\n{HEAD}{TERM}'


def hub_text(glossary=GLOSSARY, examples='A client sends a checkout request that fails twice, then succeeds.'):
    return f'''# What do the narratives on root-topic share?

## 1. Abstract

{helpers.ABSTRACT}

## 2. Terminology

The tag's terms are in the [Glossary](#5-glossary).

## 3. Overview

The tag covers how alpha systems retry and how beta caches keep data close.

```mermaid
graph LR
    A[Alpha retries] --> B[Beta caching]
```

*Figure 3-1: The tag's two topics.*

## 4. Shared examples

### 4.1 The flaky checkout

{examples}

## 5. Glossary

{glossary}

## 6. References

### 6.1 Sources read

- [alpha-doc](../sources/alpha-doc.md): what a retry is

### 6.2 Citations

1. [alpha-doc: details](../sources/alpha-doc.md#details)

## 7. Metadata

- **Version:** 1.0
- **Template:** tag_overview
- **Created:** 2026-10-01
- **Last modified:** 2026-10-02
- **History:**
  - 1.0 (2026-10-01): First version.
'''


class Base(helpers.WikiTestCase):
    def add_hub(self, text=None, primary='root-topic'):
        self.write(f'sllmwiki/narratives/{HUB}.md', text or hub_text())
        self.write('sllmwiki/narratives/manifest.yaml', self.read('sllmwiki/narratives/manifest.yaml')
                   + f'\n{HUB}:\n  template: tag_overview\n  tags:\n    primary: [{primary}]\n    supporting: []\n  read:\n'
                     f'    alpha-doc: {helpers.md5(helpers.ALPHA.encode())}\n')

    def codes(self, rel=ALPHA, text=None):
        text = self.read(rel) if text is None else text
        return [(c, n) for _, c, n, _ in narrativecheck.check(self.root, rel, text, config.DEFAULTS, templates.available(self.root)[0])]

    def terminology(self, rows, rel=ALPHA):
        """The narrative's Terminology table holding rows instead of the ones it has (its first at line 11)."""
        text = self.read(rel)
        self.write(rel, re.sub(r'(## 2\. Terminology\n\n)(?:.*\n\n)?(\| Term \| Definition \|\n\|---\|---\|\n)(?:\|.*\n)+',
                               lambda m: m.group(1) + m.group(2) + rows + '\n', text, count=1))


class Parsing(unittest.TestCase):
    def test_names(self):
        self.assertEqual(tagoverview.names('**Reward model** (RM), also: preference model; scorer'),
                         ('Reward model', {'reward model', 'rm', 'preference model', 'scorer'}))
        self.assertEqual(tagoverview.names('**Reward model (RM, PM)**'), ('Reward model', {'reward model', 'rm', 'pm'}))
        self.assertEqual(tagoverview.names('[**PPO**](hub.md#4-shared-terms)'), ('PPO', {'ppo'}))

    def test_also_in_parentheses(self):  # narratives often write the also-list inside the parentheses
        for cell, main, every, also in (
                ('**Verifier** (also: checker)', 'Verifier', {'verifier', 'checker'}, {'checker'}),
                ('**Trajectory** (also: rollout, episode)', 'Trajectory', {'trajectory', 'rollout', 'episode'}, {'rollout', 'episode'}),
                ('**Trajectory** (Also: rollout; episode)', 'Trajectory', {'trajectory', 'rollout', 'episode'}, {'rollout', 'episode'}),
                ('**Fully Sharded Data Parallel** (FSDP), also: ZeRO-3', 'Fully Sharded Data Parallel',
                 {'fully sharded data parallel', 'fsdp', 'zero-3'}, {'zero-3'}),
                ('**Reward model** (RM; also: scorer)', 'Reward model', {'reward model', 'rm', 'scorer'}, {'scorer'}),
                ('**Reward model** (RM)', 'Reward model', {'reward model', 'rm'}, set())):
            with self.subTest(cell=cell):
                self.assertEqual(tagoverview.names(cell), (main, every))
                self.assertEqual(tagoverview.aliases(cell), also)

    def test_canonical(self):
        base = tagoverview.canonical('Sending a failed request again [\\[1\\]](../sources/a.md#b).')
        self.assertEqual(base, 'sending a failed request again')
        for same in ('sending a failed  request again', 'Sending a failed request again ([shared](hub.md#4-shared-terms)); here, each alpha call.',
                     'Sending a [failed](x.md) request again [→]. Here, the checkout.', 'Sending a failed request again ([shared](./hub.md)).'):
            with self.subTest(definition=same):
                self.assertEqual(tagoverview.canonical(same, 'hub'), base)
        self.assertNotEqual(tagoverview.canonical('Sending a request again.'), base)
        self.assertNotEqual(tagoverview.canonical('Sending a failed request again, where it is cheap'), base)  # no instance marker: drift

    def test_rows(self):
        text = ('## 2. Terminology\n\n| Term | Definition |\n|---|---|\n| **Retry** | Again. |\n| **[→]** | Ours. |\n'
                '| **[\\* date username]** | A reader\'s. |\n| **Lone** |\n\n## 3. Next\n\n| **Other** | x |\n')
        self.assertEqual(tagoverview.rows(text, 'Terminology'), [(4, ['**Retry**', 'Again.'])])
        self.assertEqual(tagoverview.rows(text, 'Missing'), [])


class Membership(Base):
    def test_overviews_and_the_nearest_tag(self):
        self.add_hub()
        helpers.add_narrative(self.root, 'what-is-beta', 'What is beta?', primary=('leaf-b',))
        tree = tagtree.Tree(manifest.load(self.root, 'tags'), {}, manifest.load(self.root, 'narratives'))
        self.assertEqual(tagoverview.overviews(tree.narratives), {HUB: 'root-topic'})
        self.assertEqual(tagoverview.members(tree), {HUB: ['what-is-alpha', 'what-is-beta']})
        self.write('sllmwiki/narratives/leaf-hub.md', hub_text())  # a nearer overview takes leaf-a's narratives
        self.write('sllmwiki/narratives/manifest.yaml', self.read('sllmwiki/narratives/manifest.yaml')
                   + '\nleaf-hub:\n  template: tag_overview\n  tags:\n    primary: [leaf-a]\n    supporting: []\n  read: {}\n')
        tree = tagtree.Tree(manifest.load(self.root, 'tags'), {}, manifest.load(self.root, 'narratives'))
        self.assertEqual(tagoverview.overview_of(tree, 'what-is-alpha'), 'leaf-hub')
        self.assertEqual(tagoverview.overview_of(tree, 'what-is-beta'), HUB)
        self.assertIsNone(tagoverview.overview_of(tree, HUB))

    def test_no_hub_no_findings(self):
        self.terminology('| **Retry** | Something else entirely. |')
        self.assertNotIn('SHARED_TERM_DRIFT', [c for c, _ in self.codes()])
        self.assertEqual(tagoverview.unshared(self.root), [])
        self.assertEqual(tagoverview.sync(self.root), ([], []))


LINK = f'Definitions: [Root topic Glossary]({HUB}.md#5-glossary).'


class Drift(Base):
    def linked(self, rows, rel=ALPHA):
        """Terminology opening with the line linking the Glossary, then rows (their first at line 13)."""
        self.terminology(rows, rel)
        self.write(rel, self.read(rel).replace('| Term | Definition |', f'{LINK}\n\n| Term | Definition |', 1))

    def test_context_only_passes(self):
        self.add_hub()
        self.assertEqual(self.codes(f'sllmwiki/narratives/{HUB}.md'), [])  # the hub itself passes narrative-format
        for row in ('| **Retry** | Each alpha call that fails with a timeout. |', '| **Retry** | |', '| **RT** | Retry. |',
                    '| **Retry** | Here, each alpha call. |', '| **Retry** | The second try of the 8-billion-weight model scoring A and B. |',
                    '| **Retry** | Sending, here, of each checkout request. |'):
            with self.subTest(row=row):
                self.linked(row)
                self.assertEqual(self.codes(), [])

    def test_a_restated_definition_is_drift(self):
        self.add_hub()
        for row in ('| **Retry** | Sending a failed request again. |',  # word for word: still a restatement
                    '| **Retry** | Sending a failed request again; here, each alpha call. |',
                    '| **Retry** | Sending a failed request again after a timeout. |',  # opens with the whole definition
                    '| **Retry** | Sending a failed request. |',  # its first words
                    '| **Retries**, also: retry | Each alpha call [\\[1\\]](../sources/alpha-doc.md#details). |'):  # a citation
            with self.subTest(row=row):
                self.linked(row)
                self.assertEqual([(c, n) for c, n in self.codes() if c == 'SHARED_TERM_DRIFT'], [('SHARED_TERM_DRIFT', 13)])
        r = helpers.run('narrative-format', [ALPHA, '--json'], cwd=self.root)
        self.assertEqual(r.code, 1)
        self.assertIn('keep only what it is in this narrative', r.out)

    def test_restates(self):
        definition = 'the model that scores two answers by human preference'
        self.assertTrue(tagoverview.restates('the model that scores two answers', definition, 'Reward model'))
        self.assertTrue(tagoverview.restates('the model that scores two responses, by preference', definition, 'Reward model'))
        self.assertFalse(tagoverview.restates('the 8-billion-weight model that scores answers a and b', definition, 'Reward model'))
        self.assertFalse(tagoverview.restates('the model', definition, 'Reward model'))  # too short to be its definition
        self.assertFalse(tagoverview.restates('reward model', definition, 'Reward model'))  # an abbreviation row
        self.assertFalse(tagoverview.restates('', definition, 'Reward model'))

    def test_a_term_no_glossary_holds_is_an_error(self):
        self.add_hub()
        self.linked('| **Backoff** | Waiting longer after each failure. |\n| **CI** | Continuous integration. |')
        found = [(c, n, m) for _, c, n, m in narrativecheck.check(self.root, ALPHA, self.read(ALPHA), config.DEFAULTS,
                                                                  templates.available(self.root)[0])]
        self.assertEqual([(c, n) for c, n, _ in found], [('TERM_NOT_IN_GLOSSARY', 13)])  # an abbreviation row aside
        self.assertIn(f'add it to the Glossary of the tag overview {HUB} in this run', found[0][2])

    def test_the_line_linking_the_glossary(self):
        self.add_hub()
        self.terminology('| **Retry** | Each alpha call. |')
        self.assertEqual(self.codes(), [('TERMINOLOGY_LINK_MISSING', 7)])
        text = self.read(ALPHA).replace('| Term | Definition |', 'Definitions: [Glossary](what-is-alpha.md#5-glossary).\n\n| Term | Definition |')
        self.assertEqual(self.codes(ALPHA, text), [('TERMINOLOGY_LINK_MISSING', 7)])  # not a tag overview
        text = self.read(ALPHA).replace('| Term | Definition |', f'Definitions: [Glossary](./{HUB}.md).\n\n| Term | Definition |')
        self.assertEqual(self.codes(ALPHA, text), [('TERMINOLOGY_LINK_MISSING', 7)])  # no section
        text = self.read(ALPHA) + f'\nAfter the table, [Glossary]({HUB}.md#5-glossary).\n'
        self.assertIn(('TERMINOLOGY_LINK_MISSING', 7), self.codes(ALPHA, text))  # after the table doesn't count
        self.linked('| **[→]** | Ours. |')
        self.write(ALPHA, self.read(ALPHA).replace(LINK + '\n\n', ''))
        self.assertEqual(self.codes(), [])  # marker rows only: nothing to link

    def test_a_link_to_a_glossary_letter(self):
        self.add_hub()
        text = self.read(ALPHA)
        n = len(text.split('\n'))
        letters = [(c, line) for c, line in self.codes(ALPHA, text + f'\nSee [Retry]({HUB}.md#51-r).\n') if c == 'GLOSSARY_LETTER_LINK']
        self.assertEqual(letters, [('GLOSSARY_LETTER_LINK', n + 1)])  # its number shifts when a letter is added
        for fine in (f'{HUB}.md#5-glossary', f'{HUB}.md#3-overview', f'{HUB}.md#41-the-flaky-checkout'):
            with self.subTest(link=fine):
                self.assertNotIn('GLOSSARY_LETTER_LINK', [c for c, _ in self.codes(ALPHA, text + f'\nSee [it]({fine}).\n')])

    def test_without_an_overview_terms_are_defined_as_before(self):
        self.add_hub(primary='leaf-b')  # alpha, under leaf-a, has no overview
        self.terminology('| **Backoff** | Waiting longer after each failure. |')
        self.assertEqual(self.codes(), [])
        self.terminology(f'| **Retry** | Sending a failed request again ([Glossary]({HUB}.md#5-glossary)); here, each alpha call. |')
        self.assertEqual(self.codes(), [])
        self.terminology('| **Retry** | Sending a request again; here, each alpha call. |')
        self.assertEqual(self.codes(), [('SHARED_TERM_DRIFT', 11)])
        r = helpers.run('narrative-format', [ALPHA, '--json'], cwd=self.root)
        self.assertIn('give only this narrative\'s instance', r.out)

    def test_abbreviations_the_glossary_gives(self):
        self.add_hub(hub_text(GLOSSARY.replace('**Retry** (RT)', '**Retry** (RT, RE)')))
        self.assertEqual(tagoverview.abbreviations(self.root, ['leaf-a']), {'rt', 're'})
        self.assertEqual(tagoverview.abbreviations(self.root, ['other'], 'tag_overview'), {'rt', 're'})
        self.assertEqual(tagoverview.abbreviations(self.root, ['other']), set())  # a tag no overview covers

    def test_finish_narrative_adds_no_row_for_them(self):
        policy = '| **Retry policy** (RP) | concept | The rule that says when to send a request again. | |'
        self.add_hub(hub_text(f'{GLOSSARY}\n{policy}'))
        self.write(ALPHA, self.read(ALPHA).replace('Requests fail, and alpha systems send them again.',
                                                  'Requests fail, and a retry policy (RP) sends them again, under continuous integration (CI).'))
        r = helpers.run('finish-narrative.py', ['what-is-alpha', '--root', self.root])
        self.assertIn('defined 1 abbreviation(s) in Terminology', r.out)
        self.assertNotIn('| **RP** |', self.read(ALPHA))
        self.assertIn('| **CI** | Continuous integration. |', self.read(ALPHA))


class Primary(Base):
    def test_an_alias_in_terminology_is_an_error_in_prose_a_warning(self):
        self.add_hub()
        self.terminology('| **re-send** | Here, each alpha call. |')
        self.assertIn(('TERM_NOT_PRIMARY', 11), self.codes())
        text = self.read(ALPHA).replace('| **re-send** | Here, each alpha call. |', '| **Retry** | Here, each alpha call. |')
        text = text.replace('Requests fail, and alpha systems send them again.',
                            'A Re-send of a request is a retry, an RT; a resend too, but `re-send` in code and [re-send](x.md) in a link are not.')
        found = [(c, n, m) for _, c, n, m in narrativecheck.check(self.root, ALPHA, text, config.DEFAULTS, templates.available(self.root)[0])
                 if c == 'TERM_NOT_PRIMARY']
        self.assertEqual(found, [('TERM_NOT_PRIMARY', 15, '"Re-send" is an alias of "Retry": use the Glossary\'s name'),
                                 ('TERM_NOT_PRIMARY', 15, '"resend" is an alias of "Retry": use the Glossary\'s name')])

    def test_a_bare_word_two_precise_names_share(self):
        rows = (f'### 5.1 P\n\n{HEAD}| **Policy model** (PM), also: policy, pm2 | model | The network that picks actions. | |\n\n'
                f'### 5.2 R\n\n{HEAD}| **Routing policy**, also: policy, RP | concept | The rule that picks a server. | |\n{TERM}')
        self.add_hub(hub_text(rows))
        self.assertEqual(tagoverview.clashes(self.root), [])  # the bare word is each row's alias, not a clash
        self.terminology('| **Policy** | Here, the scorer. |')
        found = [m for _, c, _, m in narrativecheck.check(self.root, ALPHA, self.read(ALPHA), config.DEFAULTS, templates.available(self.root)[0])
                 if c == 'TERM_NOT_PRIMARY']
        self.assertEqual(found, ['"Policy" is an alias: write the term as "Policy model" or "Routing policy", the Glossary\'s name'])
        self.assertTrue(tagoverview._initials('RP', 'Routing policy') and not tagoverview._initials('pm2', 'Policy model'))
        self.assertEqual(tagoverview.aliases('**Retry**'), set())


class Unshared(Base):
    def test_a_term_two_narratives_define(self):
        self.add_hub()
        helpers.add_narrative(self.root, 'what-is-beta', 'What is beta?', primary=('leaf-b',))
        rows = '| **Backoff** | Waiting longer after each failure. |\n| **CI** | Continuous integration. |'
        for rel in (ALPHA, 'sllmwiki/narratives/what-is-beta.md'):
            self.terminology(rows, rel)
        found = tagoverview.unshared(self.root)
        self.assertEqual([(c, f) for _, c, f, _ in found], [('TERM_NOT_SHARED', f'sllmwiki/narratives/{HUB}.md')])
        self.assertIn('"Backoff" is defined in what-is-alpha, what-is-beta', found[0][3])
        r = helpers.run('wiki-check', ['--json', '--visibility', 'private'], cwd=self.root)
        self.assertIn('TERM_NOT_SHARED', r.out)
        self.write(f'sllmwiki/narratives/{HUB}.md', hub_text(f'### 5.1 B\n\n{HEAD}| **Backoff**, also: back-off | Concept | Waiting longer after each failure. | |\n\n' + GLOSSARY.replace('5.1 R', '5.2 R')))
        self.assertEqual(tagoverview.unshared(self.root), [])


class Generated(Base):
    def test_the_list_of_narratives(self):
        self.add_hub()
        helpers.add_narrative(self.root, 'what-is-beta', 'What is beta?', primary=('leaf-b',))
        found, changed = tagoverview.sync(self.root)
        self.assertEqual(([c for _, c, _, _ in found], changed), (['TAG_OVERVIEW_LIST_OUTDATED'], []))
        r = helpers.run('wiki-check', ['--fix', '--json', '--visibility', 'private'], cwd=self.root)
        self.assertNotIn('TAG_OVERVIEW_LIST_OUTDATED', r.out)
        text = self.read(f'sllmwiki/narratives/{HUB}.md')
        self.assertIn('1. [What is alpha?](what-is-alpha.md) (about 1 min)\n2. [What is beta?](what-is-beta.md) (about 1 min)', text)
        self.assertLess(text.index(tagoverview.START), text.index('## 4. Shared examples'))
        self.assertGreater(text.index(tagoverview.START), text.index('*Figure 3-1'))
        self.assertEqual(metadata.without_generated(text).count('what-is-beta.md'), 0)  # neither words nor a change
        self.assertEqual(self.codes(f'sllmwiki/narratives/{HUB}.md'), [])
        self.assertEqual(tagoverview.sync(self.root), ([], []))

    def test_owns_is_recorded_shown_and_kept(self):
        self.add_hub()
        r = helpers.run('finish-narrative', ['what-is-alpha', '--owns', 'How  alpha retries, step by step', '--no-prerequisites',
                                             '--root', self.root])
        self.assertIn('rewrote the list of narratives in 1 tag overview(s)', r.out)
        self.assertEqual(manifest.load(self.root, 'narratives')['what-is-alpha']['owns'], 'How alpha retries, step by step')
        self.assertIn('(about 1 min): How alpha retries, step by step', self.read(f'sllmwiki/narratives/{HUB}.md'))
        self.assertIn('what-is-alpha.md) · 1 min: How alpha retries, step by step', self.read('sllmwiki/tags/leaf-a.md'))
        helpers.run('finish-narrative', ['what-is-alpha', '--no-prerequisites', '--root', self.root])
        self.assertEqual(manifest.load(self.root, 'narratives')['what-is-alpha']['owns'], 'How alpha retries, step by step')
        r = helpers.run('finish-narrative', ['what-is-alpha', '--owns', ' ', '--root', self.root])
        self.assertEqual(r.code, 2)

    def test_a_page_without_an_overview_section_gets_no_list(self):
        self.assertEqual(tagoverview.render('# Q\n\n## 1. Abstract\n\nText.\n', [tagoverview.START, tagoverview.END]), '# Q\n\n## 1. Abstract\n\nText.\n')


class Budget(Base):
    def test_only_the_overview_counts(self):
        many = '\n'.join(f'| **Term {i:02}** | Concept | {" ".join(["A long definition."] * 20)} | |' for i in range(15))
        self.add_hub(hub_text(GLOSSARY + f'\n\n### 5.2 T\n\n{HEAD}{many}'))
        rel = f'sllmwiki/narratives/{HUB}.md'
        self.assertEqual(self.codes(rel), [])  # no BODY_LENGTH, and the Glossary is in order
        offered = templates.available(self.root)[0]
        stats = narrativecheck.stats(self.root, rel, self.read(rel), offered)
        self.assertLess(stats['body_words'], 100)
        long = hub_text().replace('The tag covers', ' '.join(['Word.'] * 700) + ' The tag covers')
        self.assertIn('BODY_LENGTH', [c for c, _ in self.codes(rel, long)])


class GlossaryOrder(Base):
    def test_rows_in_order_under_their_letter(self):
        rel = f'sllmwiki/narratives/{HUB}.md'
        row = '| **{}** | Concept | A term. | |'
        good = (f'### 5.1 0-9\n\n{HEAD}{row.format("3D parallelism")}\n\n### 5.2 A\n\n{HEAD}{row.format("actor")}\n{row.format("Advantage")}\n\n'
                + GLOSSARY.replace('5.1 R', '5.3 R'))
        self.add_hub(hub_text(good))
        self.assertEqual(self.codes(rel), [])
        swapped = good.replace(row.format('actor') + '\n' + row.format('Advantage'), row.format('Advantage') + '\n' + row.format('actor'))
        found = [(c, m) for _, c, _, m in tagoverview.check_glossary(hub_text(swapped))]
        self.assertEqual(found, [('GLOSSARY_ORDER', '"actor" comes before "Advantage": keep the Glossary alphabetical')])
        misplaced = good.replace(row.format('actor'), row.format('Critic'))
        self.assertEqual([m for _, _, _, m in tagoverview.check_glossary(hub_text(misplaced))], ['"Critic" goes under ### C, or the range holding it, not ### A'])
        loose = hub_text(f'{HEAD}{TERM}')
        self.assertEqual([m for _, _, _, m in tagoverview.check_glossary(loose)], ['"Retry" goes under ### R, or the range holding it, not straight under the Glossary'])
        self.assertIn(('GLOSSARY_ORDER', 32), self.codes(rel, loose))
        self.assertEqual(tagoverview.check_glossary(helpers.narrative_text()), [])  # no ## Glossary: nothing to check


class Sections(Base):
    def test_ranges_long_sections_kinds_and_examples(self):
        row = '| **{}** | {} | A term. | |'
        pa = '\n'.join(row.format(f'Pa{chr(97 + i)}', 'concept') for i in range(16))
        text = hub_text(f'### 5.1 P\n\n{HEAD}{pa}\n')
        found = [(c, m) for _, c, _, m in tagoverview.check_glossary(text)]
        self.assertEqual(found, [('GLOSSARY_SECTION_LONG', '### P has 16 rows, over 15: split it into ranges by the next letters, '
                                                           'such as ### Pa–Pl and ### Pm–Pz')])
        split = hub_text(f'### 5.1 Pa–Pl\n\n{HEAD}{row.format("Pax", "model")}\n{row.format("Pipeline", "API or protocol")}\n\n'
                         f'### 5.2 Pm-Pz\n\n{HEAD}{row.format("PPO", "algorithm")}\n{row.format("Pa", "gadget")}\n')
        found = [(c, m) for _, c, _, m in tagoverview.check_glossary(split)]
        self.assertEqual(found, [('GLOSSARY_KIND_UNKNOWN', '"gadget" isn\'t a kind the tag overview\'s guide lists: ' + ', '.join(tagoverview.KINDS)),
                                 ('GLOSSARY_ORDER', '"Pa" goes under ### P, or the range holding it, not ### Pm-Pz')])
        self.assertTrue(tagoverview.fits('pipeline', 'Pa–Pl') and not tagoverview.fits('policy', 'Pa–Pl') and tagoverview.fits('policy', 'Pm–Pz') and tagoverview.fits('3D', '0-9'))
        long = hub_text(examples=' '.join(['A client sends a request.'] * 60))
        self.assertEqual([c for _, c, _, _ in tagoverview.check_glossary(long)], ['SHARED_EXAMPLE_LONG'])

    def test_the_guide_lists_the_kinds(self):
        guide = helpers.read(helpers.TEMPLATES, 'narratives/tag_overview/guide.md')
        self.assertIn('**Kinds:** ' + ', '.join(tagoverview.KINDS) + '.', guide)


class AcrossOverviews(Base):
    def setUp(self):
        super().setUp()
        self.add_hub()
        other = hub_text(GLOSSARY.replace('Sending a failed request again', 'A request sent twice'))
        self.write('sllmwiki/narratives/beta-overview.md', other)
        self.write('sllmwiki/narratives/manifest.yaml', self.read('sllmwiki/narratives/manifest.yaml')
                   + '\nbeta-overview:\n  template: tag_overview\n  tags:\n    primary: [leaf-b]\n    supporting: []\n  read: {}\n')

    def test_a_name_two_glossaries_define_differently_clashes(self):
        found = [(c, f) for _, c, f, _ in tagoverview.clashes(self.root)]
        self.assertEqual(found, [('TERM_NAME_CLASH', 'sllmwiki/narratives/what-do-the-narratives-on-root-topic-share.md')])
        r = helpers.run('wiki-check', ['--json', '--visibility', 'private'], cwd=self.root)
        self.assertIn('neither keeps the bare word', r.out)
        self.write('sllmwiki/narratives/beta-overview.md', hub_text())  # the same row in both: one belongs elsewhere
        self.assertEqual([c for _, c, _, _ in tagoverview.clashes(self.root)], ['GLOSSARY_DUPLICATE'])

    def test_a_term_is_looked_up_in_every_glossary(self):
        self.write('sllmwiki/narratives/beta-overview.md', hub_text(f'### 5.1 B\n\n{HEAD}| **Backoff** | concept | Waiting longer each time. | |'))
        self.terminology('| **Backoff** | Waiting longer each time, here. |')  # alpha is under the root's overview, which lacks it
        self.assertEqual([c for c, _ in self.codes() if c == 'SHARED_TERM_DRIFT'], ['SHARED_TERM_DRIFT'])
        self.assertEqual(tagoverview.unshared(self.root), [])

    def test_an_overviews_own_terminology_matches_its_glossary(self):
        rel = 'sllmwiki/narratives/beta-overview.md'
        text = self.read(rel).replace("The tag's terms are in the [Glossary](#5-glossary).",
                                      '| Term | Definition |\n|---|---|\n| **Retry** | Sending it again [\\[1\\]](../sources/alpha-doc.md#details). |')
        self.assertIn(('SHARED_TERM_DRIFT', 11), self.codes(rel, text))
        self.assertNotIn(('TERMINOLOGY_LINK_MISSING', 7), self.codes(rel, text.replace('| Term |', 'Definitions: [Glossary](#5-glossary).\n\n| Term |')))


class Merge(Base):
    def setUp(self):
        super().setUp()
        helpers.add_narrative(self.root, 'what-is-beta', 'What is beta?', primary=('leaf-b',))
        helpers.add_narrative(self.root, 'how-does-gamma-work', 'How does gamma work?')
        self.write('sllmwiki/narratives/figures/what-is-beta/x.svg', '<svg/>')
        r = helpers.run('finish-narrative', ['how-does-gamma-work', '--prerequisite', 'what-is-beta', '--root', self.root])
        self.assertEqual(r.code, 0, r)
        gamma = self.read('sllmwiki/narratives/how-does-gamma-work.md')
        self.write('sllmwiki/narratives/how-does-gamma-work.md', gamma.replace(
            'Requests fail, and alpha systems send them again.',
            'Requests fail, as [beta](what-is-beta.md#4-the-core-idea) and [beta](what-is-beta.md#5-how-does-it-work) say, and '
            '[alpha](what-is-alpha.md) too.\n\n```text\n[beta](what-is-beta.md)\n```'))
        alpha = self.read(ALPHA)
        self.write(ALPHA, alpha.replace('## 5. How does it work?', '## 5. How it works'))

    def test_replaced_by(self):
        r = helpers.run('manifest', ['--root', self.root, 'remove', 'narratives', 'what-is-beta', '--replaced-by', 'what-is-alpha'])
        self.assertEqual(r.code, 0, r)
        self.assertIn('pointed 4 link(s) at it in how-does-gamma-work', r.out)
        self.assertFalse(os.path.exists(os.path.join(self.root, 'sllmwiki/narratives/what-is-beta.md')))
        self.assertFalse(os.path.exists(os.path.join(self.root, 'sllmwiki/narratives/figures/what-is-beta')))
        entries = manifest.load(self.root, 'narratives')
        self.assertNotIn('what-is-beta', entries)
        self.assertEqual(list(entries['how-does-gamma-work']['prerequisites']), ['what-is-alpha'])
        text = self.read('sllmwiki/narratives/how-does-gamma-work.md')
        self.assertIn('[beta](what-is-alpha.md#4-the-core-idea) and [beta](what-is-alpha.md) say', text)  # the anchor alpha lacks dropped
        self.assertIn('```text\n[beta](what-is-beta.md)\n```', text)  # code is left alone
        self.assertNotIn('what-is-beta.md)', text.replace('```text\n[beta](what-is-beta.md)\n```', ''))
        r = helpers.run('wiki-check', ['--json', '--visibility', 'private'], cwd=self.root)
        codes = {f['code'] for f in json.loads(r.out)['findings']}
        self.assertFalse(codes & {'PREREQUISITE_UNKNOWN', 'NARRATIVE_MISSING', 'LINK_PATH', 'READING_ORDER_OUTDATED', 'NARRATIVE_ANCHOR'}, codes)

    def test_the_replacing_narrative_drops_its_own_prerequisite_on_it(self):
        manifest.replace_narrative(self.root, 'how-does-gamma-work', 'what-is-beta')
        self.assertNotIn('prerequisites', manifest.load(self.root, 'narratives')['what-is-beta'])

    def test_refusals(self):
        for argv in (['what-is-beta', '--replaced-by', 'nope'], ['nope', '--replaced-by', 'what-is-beta'],
                     ['what-is-beta', '--replaced-by', 'what-is-beta']):
            r = helpers.run('manifest', ['--root', self.root, 'remove', 'narratives', *argv])
            self.assertEqual(r.code, 1, argv)
        r = helpers.run('manifest', ['--root', self.root, 'remove', 'tags', 'leaf-b', '--replaced-by', 'leaf-a'])
        self.assertEqual(r.code, 2)
        self.assertTrue(os.path.isfile(os.path.join(self.root, 'sllmwiki/narratives/what-is-beta.md')))


class InTheBook(Base):
    def test_the_overview_opens_its_part_and_its_glossary_moves_to_appendix_b(self):
        from sllmwiki.lib import book
        self.add_hub()
        self.terminology(f'| [**Retry**]({HUB}.md#51-r) | Here, each alpha call. |')
        alpha = self.read(ALPHA).replace('Wait longer after each failure.',
                                         f'Wait longer after each failure, as in [the flaky checkout]({HUB}.md#41-the-flaky-checkout).')
        self.write(ALPHA, alpha)
        r = helpers.run('finish-narrative', ['what-is-alpha', '--owns', 'How alpha retries', '--no-prerequisites', '--root', self.root])
        self.assertEqual(r.code, 0, r)
        self.assertEqual(book.check(self.root), [])
        st = book.stage(self.root, 'w', 'v', 'd', 'c')
        self.assertEqual(st.manifest['parts'][0]['chapters'], [HUB])
        hub = st.files[f'chapters/{HUB}.md']
        self.assertIn('1. [What is alpha?](#ch--what-is-alpha) (Chapter 1.1: Leaf a): How alpha retries', hub)
        self.assertIn('Its terms are in [Appendix B: Glossary](#book--glossary).', hub)
        self.assertNotIn('| **Retry** (RT)', hub)
        glossary = st.files['appendix-glossary.md']
        self.assertIn('(book--glossary--r)=\n## R\n\n| Term | Kind | Definition |\n|---|---|---|\n'
                      '| **Retry** (RT), also: re-send, resend | Concept | Sending a failed request again [\\[1\\]](#src--alpha-doc). '
                      '([Volume 1: Root topic](#part--root-topic)) |\n', glossary)
        self.assertNotIn('Here, each alpha call', glossary)  # the chapter's instance: the Glossary's row stands for it
        chapter = st.files['chapters/what-is-alpha.md']
        self.assertIn('[**Retry**](#book--glossary--r)', chapter)
        self.assertIn(f'[the flaky checkout](#{HUB}--41-the-flaky-checkout)', chapter)
        self.assertEqual(book.glossary_label('重'), 'book--glossary--u91cd')

    def test_an_overview_goes_first_even_after_a_prerequisite(self):
        from sllmwiki.lib import book
        self.add_hub(primary='leaf-a')
        r = helpers.run('finish-narrative', [HUB, '--prerequisite', 'what-is-alpha', '--root', self.root])
        self.assertEqual(r.code, 0, r)
        b = book.model(self.root)
        self.assertEqual(b.part('leaf-a').chapters, [HUB, 'what-is-alpha'])
        self.assertEqual(book.rewrite(self.root, b, HUB).glossary[0][1], 'Concept')


if __name__ == '__main__':
    unittest.main()
