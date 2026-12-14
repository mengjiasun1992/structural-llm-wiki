"""Tests for lib/narrativecheck.py and scripts/narrative-format.py."""

import json
import os
import unittest

import helpers
from sllmwiki.lib import config, manifest, narrativecheck, templates

NARRATIVE = 'sllmwiki/narratives/what-is-alpha.md'


class Checks(helpers.WikiTestCase):
    def codes(self, text, **settings):
        from sllmwiki.lib import config, templates
        s = {**config.DEFAULTS, **settings}
        return [(c, n) for _, c, n, _ in narrativecheck.check(self.root, NARRATIVE, text, s, templates.available(self.root)[0])]

    def test_the_fixture_passes(self):
        self.assertEqual(self.codes(helpers.narrative_text()), [])

    def test_ranked_smes(self):
        text = helpers.narrative_text()
        head = next(line for line in text.split('\n') if line.startswith('## ') and line.endswith('References'))
        ranked = text.replace(head, '## SMEs\n\n- @ann: the best person for alpha\n\n' + head)
        self.assertEqual([c for c, _ in self.codes(ranked) if c == 'SMES_RANKED'], ['SMES_RANKED'])

    def test_title_and_template(self):
        text = helpers.narrative_text()
        self.assertIn(('NO_TITLE', 1), self.codes(text.replace('# What is alpha?', 'What is alpha?', 1)))
        self.assertIn(('NO_TEMPLATE', 1), self.codes(text.replace('- **Template:** technical_brief_overview\n', '')))
        self.assertIn(('UNKNOWN_TEMPLATE', 1), self.codes(text.replace('technical_brief_overview', 'runbook')))

    def test_sections(self):
        text = helpers.narrative_text()
        missing = text.replace('## 6. Design decisions and trade-offs\n\nWaiting longer each time spares a struggling server.\n\n', '')
        self.assertIn('MISSING_SECTION', [c for c, _ in self.codes(missing)])
        swapped = text.replace('## 3. Background', '## 3. Limitations and failure modes', 1)
        self.assertIn('SECTION_ORDER', [c for c, _ in self.codes(swapped)])
        extra = text.replace('## 6. Design', '## 6. My own section\n\nText.\n\n## 7. Design', 1)
        self.assertIn('EXTRA_SECTION', [c for c, _ in self.codes(extra)])
        no_diagram = text.replace('```mermaid\ngraph LR\n    A[Request fails] --> B[Wait, then retry]\n```\n', '')
        self.assertIn('MISSING_DIAGRAM', [c for c, _ in self.codes(no_diagram)])
        diagram = '```mermaid\ngraph LR\n    A[Request fails] --> B[Wait, then retry]\n```\n'
        placeholder = text.replace(diagram, '```mermaid\n%% <the diagram that shows how it works best>\n\n```\n```text\nnot a diagram\n```\n')
        self.assertIn('MISSING_DIAGRAM', [c for c, _ in self.codes(placeholder)])
        sequence = text.replace(diagram, '```mermaid\n%% the retry\nsequenceDiagram\n    Client->>Server: request\n```\n')
        self.assertNotIn('MISSING_DIAGRAM', [c for c, _ in self.codes(sequence)])
        figure = text.replace(diagram, '![Retry delays doubling](figures/retries/delays.svg)\n')
        self.assertNotIn('MISSING_DIAGRAM', [c for c, _ in self.codes(figure)])  # a figure meets it as well as a diagram
        cut = text[:text.index('## 8. References')] + text[text.index('## 9. Metadata'):]
        self.assertEqual([c for c, _ in self.codes(cut) if c == 'MISSING_SECTION'], ['MISSING_SECTION'])
        no_end = text[:text.index('## 8. References')] + '- **Template:** technical_brief_overview\n'
        self.assertEqual([c for c, _ in self.codes(no_end) if c == 'NO_TEMPLATE'], ['NO_TEMPLATE'])  # Metadata is where the template is named

    def test_a_citation_to_the_lead_text(self):
        # #lead is a page's lead text: valid where the page has one, a missing section where it doesn't (issue #250)
        self.write('sllmwiki/sources/beta-doc.md', '# Beta\n\n## Only\n\nA section.\n'
                   + helpers.FOOTER.format(url='https://example.com/beta', license='CC0-1.0'))  # no lead text
        text = helpers.narrative_text()
        lead = self.codes(text.replace('alpha-doc.md#details', 'alpha-doc.md#lead'))
        nope = self.codes(text.replace('alpha-doc.md#details', 'beta-doc.md#nope'))
        missing = sorted(set(nope) - set(self.codes(text)))
        self.assertTrue(missing)  # a missing section is reported
        self.assertFalse(set(missing) & set(lead))  # #lead isn't
        self.assertEqual(sorted(set(self.codes(text.replace('alpha-doc.md#details', 'beta-doc.md#lead'))) - set(self.codes(text))), missing)

    def test_lengths(self):
        text = helpers.narrative_text()
        self.assertIn(('ABSTRACT_LENGTH', 1), self.codes(text.replace(helpers.ABSTRACT, 'Too short.')))
        long = text.replace('Requests fail, and alpha systems send them again.', ' '.join(['word'] * 1900))
        self.assertIn(('BODY_LENGTH', 1), self.codes(long))
        found = next(f for f in narrativecheck.check(self.root, 'sllmwiki/narratives/what-is-alpha.md', long, config.get(self.root).settings,
                                                     templates.available(self.root)[0]) if f[1] == 'BODY_LENGTH')
        self.assertIn(' by ', found[3])  # how far over, and one move to fix it (issue #226)
        self.assertIn('move one secondary example or variant to the Appendix in one edit', found[3])
        self.write('sllmwiki/Config.toml', '[structural-llm-wiki-templates.technical_brief_overview]\nmax_words = 3000\n')
        self.assertNotIn(('BODY_LENGTH', 1), self.codes(long))

    def test_numbers_and_citations(self):
        text = helpers.narrative_text()
        self.assertIn('HEADING_NUMBER', [c for c, _ in self.codes(text.replace('## 3. Background', '## 9. Background'))])
        self.assertIn('CITATION_BROKEN', [c for c, _ in self.codes(helpers.narrative_text(cites=(('alpha-doc', 'nope'),)))])
        self.assertIn('CITATION_SOURCE', [c for c, _ in self.codes(helpers.narrative_text(cites=(('gamma-link', 'x'),)))])
        self.assertIn('CITATION_SOURCE', [c for c, _ in self.codes(helpers.narrative_text(cites=(('nobody', 'x'),)))])
        web = text.replace('../sources/alpha-doc.md#details', 'https://example.com/alpha')
        self.assertEqual([c for c, _ in self.codes(web) if c.startswith('CITATION')], ['CITATION_TARGET'])
        self.assertIn('CITATION_UNLISTED', [c for c, _ in self.codes(text.replace('1. [alpha-doc: details]', '- [alpha-doc: details]'))])

    def test_markers(self):
        marked = helpers.narrative_text(extra='\nDoubling the wait suits most clients. [→]\n')
        self.assertIn('MARKER_UNDEFINED', [c for c, _ in self.codes(marked)])
        self.assertIn('MARKER_OFF', [c for c, _ in self.codes(marked, markers=False)])
        heading = helpers.narrative_text().replace('## 7. Limitations and failure modes\n\nRetries', '## 7. Limitations and failure modes [→]\n\nRetries')
        self.assertEqual([c for c, _ in self.codes(heading) if c.startswith(('MISSING', 'SECTION', 'EXTRA'))], [])  # a marked heading is still its section

    def test_placeholders_and_markdown(self):
        text = helpers.narrative_text()
        self.assertIn('PLACEHOLDER', [c for c, _ in self.codes(text.replace('Requests fail', '<The problem X solves> Requests fail'))])
        ok = text.replace('Requests fail', 'See <https://e.com> and `<not a placeholder>`. Requests fail')
        self.assertEqual(self.codes(ok), [])
        self.assertIn('WIKILINK', [c for c, _ in self.codes(text.replace('Requests fail', 'See [[note]]. Requests fail'))])
        doubled = text.replace('Requests fail, and', 'Requests fail,, and')
        self.assertIn('DOUBLED_PUNCTUATION', [c for c, _ in self.codes(doubled)])
        fine = text.replace('Requests fail, and', 'Requests fail... and, see [x](../sources/alpha-doc.md#details), `a,,b` and')
        self.assertNotIn('DOUBLED_PUNCTUATION', [c for c, _ in self.codes(fine)])
        for formula in ('s_t = a x_t', 's_{t-1} is kept', 'weights α·(1 − α)', 'with = α'):
            self.assertIn('MATH_AS_TEXT', [c for c, _ in self.codes(text.replace('Requests fail', formula + '. Requests fail'))], formula)
        for fine in ('$s_t = \\alpha x_t$', '`max_quote_words`', 'snake_case_names', 'Greek α alone'):
            self.assertNotIn('MATH_AS_TEXT', [c for c, _ in self.codes(text.replace('Requests fail', fine + '. Requests fail'))], fine)
        self.assertIn('LINK_PATH', [c for c, _ in self.codes(text.replace('Requests fail', 'See [x](nowhere.md). Requests fail'))])

    def test_a_template_named_like_a_formula(self):  # #280: finish-narrative writes - **Template:** intro_101; the author can't change it
        folder = os.path.join(helpers.TEMPLATES, 'narratives', 'technical_brief_overview')
        helpers.write(self.root, 'sllmwiki/.templates/intro_101/template.md', helpers.read(folder, 'template.md'))
        helpers.write(self.root, 'sllmwiki/.templates/intro_101/guide.md', helpers.read(helpers.GUIDES, 'technical_brief_overview.md'))
        text = helpers.narrative_text().replace('- **Template:** technical_brief_overview', '- **Template:** intro_101')
        self.assertIn('- **Template:** intro_101', text)
        self.assertEqual(self.codes(text), [])
        noted = text.replace('- **History:**\n', '- **History:**\n  - 1.1 (2026-10-21): Set s_t = a x_t.\n')
        self.assertIn('MATH_AS_TEXT', [c for c, _ in self.codes(noted)])  # a History note is the author's prose
        body = text.replace('Requests fail', '- **Template:** s_t. Requests fail')
        self.assertIn('MATH_AS_TEXT', [c for c, _ in self.codes(body)])  # the field's form outside Metadata is still prose

    def test_questions_and_order(self):
        text = helpers.narrative_text()
        asked = text.replace('Requests fail', '### Why switches, not direct links?\n\nRequests fail')
        self.assertIn('QUESTION_HEADING', [c for c, _ in self.codes(asked)])
        stated = text.replace('Requests fail', '### Switches join every GPU\n\nRequests fail')
        self.assertNotIn('QUESTION_HEADING', [c for c, _ in self.codes(stated)])
        faq = text.replace('## 8. References', '## 8. Appendix\n\n### 8.1 FAQ\n\n#### Why not direct links?\n\nThey cost more.\n\n## 8. References', 1)
        self.assertEqual([c for c, _ in self.codes(faq) if c == 'QUESTION_HEADING'], [], 'an FAQ in the Appendix may ask')
        after = faq.replace('### 8.2 Citations', '### 8.2 Citations?')  # a section after the Appendix is checked again
        self.assertIn('QUESTION_HEADING', [c for c, _ in self.codes(after)])
        stated = text.replace('Requests fail', 'Read it second, after alpha. Requests fail')
        self.assertIn('READING_ORDER_IN_BODY', [c for c, _ in self.codes(stated)])
        trailing = text.replace('Requests fail', 'Clients wait longer, allowing the server to recover. Requests fail')
        self.assertIn('SENTENCE_TRAILING', [c for c, _ in self.codes(trailing)])
        self.assertNotIn('SENTENCE_TRAILING', [c for c, _ in self.codes(trailing, language='zh-Hans')])  # English only

    def opt_in(self):
        """technical_brief_overview, as the wiki's own, with the stand-in words its header rules out (issue #281)."""
        bundled = os.path.join(helpers.TEMPLATES, 'narratives', 'technical_brief_overview')
        helpers.write(self.root, 'sllmwiki/.templates/technical_brief_overview/template.md',
                      helpers.read(bundled, 'template.md').replace('---\n', '---\nstand_ins:\n  knob: weight\n  memo: KV cache\n', 1))
        helpers.write(self.root, 'sllmwiki/.templates/technical_brief_overview/guide.md', helpers.read(helpers.GUIDES, 'technical_brief_overview.md'))

    def test_stand_in_terms(self):
        extra = ('\nEach knob scales one input, and a memo keeps what was computed.\n\nThe Knobs move again; a knobby or '
                 'knob-like word is another word.\n')
        quiet = ('\nA `knob` in code, [a knob](https://example.com/knob), $knob$ in math.\n\n> A knob, quoted.\n\n'
                 '```text\nknob memo\n```\n')
        text = helpers.narrative_text(extra=extra + quiet)
        line = next(i for i, x in enumerate(text.split('\n'), 1) if x.startswith('Each knob'))
        self.assertEqual([c for c, _ in self.codes(text) if c == 'STAND_IN_TERM'], [])  # the template doesn't opt in
        self.opt_in()
        found = [f for f in narrativecheck.check(self.root, NARRATIVE, text, config.DEFAULTS, templates.available(self.root)[0])
                 if f[1] == 'STAND_IN_TERM']
        self.assertEqual([(f[0], f[2]) for f in found], [('warning', line), ('warning', line)])  # each word once
        self.assertIn('"knob" is a stand-in word technical_brief_overview rules out: write "weight"', found[0][3])
        self.assertIn('write "KV cache"', found[1][3])
        plural = helpers.narrative_text(extra='\nThe memos pile up.\n')
        self.assertEqual([c for c, _ in self.codes(plural) if c == 'STAND_IN_TERM'], ['STAND_IN_TERM'])
        self.assertEqual([c for c, _ in self.codes(helpers.narrative_text(extra=quiet)) if c == 'STAND_IN_TERM'], [])
        refs = text.replace(extra, '\n').replace('### 8.1 Sources read\n', '### 8.1 Sources read\n\nA knob.\n')
        self.assertEqual([c for c, _ in self.codes(refs) if c == 'STAND_IN_TERM'], [])  # not in the References
        heading = helpers.narrative_text().replace('## 3. Background', '## 3. Background\n\n### 3.1 The memo')
        self.assertIn('STAND_IN_TERM', [c for c, _ in self.codes(heading)])

    def test_words(self):
        self.assertEqual(narrativecheck.words(['A [link](https://x.y/z) and `code`.', '|---|---|', '```text', 'one two']), 6)


class Command(helpers.WikiTestCase):
    def nf(self, *argv):
        return helpers.run('narrative-format.py', ['--root', self.root, *argv])

    def test_all_narratives(self):
        r = self.nf()
        self.assertEqual((r.code, r.out), (0, 'narrative-format: 0 error(s), 0 warning(s) in 1 narrative(s)\n'))

    def test_findings_json_and_exit_code(self):
        self.write(NARRATIVE, helpers.narrative_text().replace('## 3. Background', '## Background'))
        r = self.nf('--json')
        self.assertEqual(r.code, 1)
        data = json.loads(r.out)
        self.assertEqual((data['errors'], data['findings'][0]['code']), (1, 'HEADING_UNNUMBERED'))
        r = self.nf(f'{self.root}/{NARRATIVE}')
        self.assertIn('error    HEADING_UNNUMBERED   sllmwiki/narratives/what-is-alpha.md:', r.out)

    def test_fixes(self):
        self.write(NARRATIVE, helpers.narrative_text().replace('## 3. Background', '## Background').replace('Requests fail', 'Costs $5. Requests fail'))
        r = self.nf('--fix-numbering', '--fix-style')
        self.assertEqual(r.code, 0, r.out)
        self.assertIn('fixed sllmwiki/narratives/what-is-alpha.md', r.out)
        text = self.read(NARRATIVE)
        self.assertIn('## 3. Background', text)
        self.assertIn('Costs \\$5.', text)
        r = helpers.run('narrative-format.py', ['--root', self.root, 'sllmwiki/narratives/what-is-alpha.md'], cwd=self.root)
        self.assertEqual(r.code, 0)

    def test_warnings_dont_fail(self):
        self.write(NARRATIVE, helpers.narrative_text().replace('Requests fail', 'See https://e.com. Requests fail'))
        r = self.nf()
        self.assertEqual(r.code, 0)
        self.assertIn('BARE_URL', r.out)

    def test_stats(self):
        manifest.put_narrative(self.root, 'what-is-alpha', 'technical_brief_overview', ['leaf-a'], [], ['alpha-doc'],
                               {'alpha-doc': {'relevance': 'high', 'authority': 'A'}})
        self.write(NARRATIVE, helpers.narrative_text(cites=(('alpha-doc', 'details'), ('beta-doc', 'beta')),
                                                     extra='\nMine. [→]\n').replace('## 7. Limitations and failure modes', '## 7. Limitations and failure modes [→]'))
        path = os.path.join(self.root, NARRATIVE)
        r = self.nf(path, '--stats', '--json')
        s = json.loads(r.out)['narratives'][0]
        self.assertEqual((s['template'], s['budget'], s['citations'], s['markers'], s['pictures']),
                         ('technical_brief_overview', 1800, {'A': 1, 'B': 0, 'C': 0, 'ungraded': 1}, {'statements': 1, 'headings': 1}, 1))
        self.assertEqual([x['section'] for x in s['sections']], ['Background', 'The core idea', 'How does it work?',
                                                                 'Design decisions and trade-offs', 'Limitations and failure modes'])
        out = self.nf(path, '--stats').out
        self.assertIn('(technical_brief_overview): body', out)
        self.assertIn('  The core idea: ', out)
        how = next(x for x in s['sections'] if x['section'] == 'How does it work?')
        self.assertEqual((how['citations'], how['markers']), (2, 1))
        self.assertIn('no such file', self.nf('nope.md', '--stats').err)
        self.assertEqual(s['appendix_unlinked'], [])
        self.assertNotIn('nothing links to', out)

    def test_stats_lists_appendix_subsections_nothing_links_to(self):
        text = helpers.narrative_text()
        appendix = ('## 8. Appendix\n\n### 8.1 Glossary\n\nTerms.\n\n### 8.2 Isolation levels\n\nLevels.\n\n'
                    '### 8.3 Slurm on Kubernetes [→]\n\nSlurm.\n\n#### 8.3.1 More\n\nSee [it](#83-slurm-on-kubernetes).\n\n'
                    '### 8.4 Try it\n\nTrace one.\n\n### 8.5 FAQ\n\nQuestions.\n\n')
        at = text.index('## ', text.index('## 7.') + 3)
        text = text[:at] + appendix + text[at:]
        self.write(NARRATIVE, text.replace('Requests fail', 'Requests fail ([Try it](#84-try-it))'))
        path = os.path.join(self.root, NARRATIVE)
        s = json.loads(self.nf(path, '--stats', '--json').out)['narratives'][0]
        # the Glossary and an FAQ stand alone; a link from inside its own subsection doesn't count
        self.assertEqual(s['appendix_unlinked'], ['Isolation levels', 'Slurm on Kubernetes'])
        self.assertIn('  Appendix subsections nothing links to: Isolation levels; Slurm on Kubernetes', self.nf(path, '--stats').out)

    def test_templates_and_skeleton(self):
        r = self.nf('--templates')
        self.assertEqual(r.code, 0)
        self.assertIn("technical_brief_overview (bundled, body up to 1800 words; aim and guide: the skill's narratives/technical_brief_overview.md)", r.out)
        rows = json.loads(self.nf('--templates', '--json').out)['templates']
        self.assertEqual([t['name'] for t in rows], ['case_study', 'comparison', 'concept_brief_overview', 'survey', 'tag_overview', 'technical_brief_overview'])
        skel = self.nf('--skeleton', 'concept_brief_overview').out
        self.assertTrue(skel.startswith('# <The question, exactly as asked>\n'))
        self.assertIn('## 3. Overview', skel)
        self.assertEqual(self.nf('--skeleton', 'nope').code, 1)

    def test_the_guide_to_follow(self):
        # a bundled template's guide is in the plugin, never printed by the package (the plugin directory's review)
        self.assertEqual(self.nf('--guide', 'comparison').out, "<!-- comparison's guide is the skill's narratives/comparison.md -->\n\n")
        helpers.write(self.root, 'sllmwiki/.templates/comparison/template.md',
                      helpers.read(os.path.join(helpers.TEMPLATES, 'narratives', 'comparison'), 'template.md'))
        helpers.write(self.root, 'sllmwiki/.templates/comparison/guide.md', '# Ours\n\n'
                      + helpers.read(helpers.GUIDES, 'comparison.md').split('\n', 1)[1])
        self.assertTrue(self.nf('--guide', 'comparison').out.startswith(
            "<!-- comparison/guide.md (wiki): this wiki's own guide, in place of the skill's -->\n# Ours\n"))
        row = json.loads(self.nf('--templates', '--json').out)['templates'][1]
        self.assertEqual((row['guide'], row['aim']), ('sllmwiki/.templates/comparison/guide.md', ['precise', 'breadth and depth in balance']))
        r = self.nf('--guide', 'nope')
        self.assertEqual(r.code, 1)
        self.assertIn('no template nope; there are case_study, comparison', r.err)

    def test_the_guide_lists_the_stand_in_words(self):
        self.assertNotIn('STAND_IN_TERM', self.nf('--guide', 'technical_brief_overview').out)
        Checks.opt_in(self)
        out = self.nf('--guide', 'technical_brief_overview').out
        self.assertIn('<!-- the stand-in words technical_brief_overview rules out (STAND_IN_TERM): write the field\'s term instead -->\n'
                      '- knob: weight\n- memo: KV cache\n', out)

    def test_the_skeleton_names_the_budget(self):
        # a writer saw its budget only in --templates, drafted a few % over, and trimmed for 8-9 calls (issue #226)
        r = self.nf('--skeleton', 'technical_brief_overview')
        self.assertIn("the body's budget is 1,800 words, the Abstract 80-150; draft to about 1,620", r.err)
        self.assertNotIn('budget', r.out)  # the skeleton itself is unchanged

    def test_guide_and_skeleton_in_one_call(self):
        # a writer's start in one call, not two (issue #235)
        both = self.nf('--skeleton', 'comparison', '--guide')
        self.assertEqual(both.code, 0, both.err)
        guide, skeleton = self.nf('--guide', 'comparison').out, self.nf('--skeleton', 'comparison').out
        self.assertEqual(both.out, guide + '<!-- the skeleton of comparison: start the narrative from it -->\n' + skeleton)
        self.assertEqual(self.nf('--guide', 'comparison', '--skeleton', 'comparison').out, both.out)
        r = self.nf('--guide')
        self.assertEqual(r.code, 2)
        self.assertIn('--guide needs NAME', r.err)

    def test_template_problems(self):
        helpers.write(self.root, 'sllmwiki/.templates/broken/template.md', 'no header\n')
        r = self.nf('--templates')
        self.assertEqual(r.code, 1)
        self.assertIn('problem: wiki template broken', r.out)
        r = self.nf()
        self.assertEqual(r.code, 1)
        self.assertIn('TEMPLATE_INVALID', r.out)

    def test_missing_file(self):
        r = self.nf('nope.md')
        self.assertEqual((r.code, r.err), (1, 'sllmwiki narrative-format: no such file: nope.md\n'))


if __name__ == '__main__':
    unittest.main()
