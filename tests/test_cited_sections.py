"""Tests for scripts/cited-sections.py."""

import json
import unittest

import helpers
from sllmwiki.lib import plaintext

EXTRA = '''
Doubling bounds the load. Each wait doubles [\\[1\\]](../sources/alpha-doc.md#details), [\\[2\\]](../sources/alpha-doc.md#alpha).

| Setting | Value |
|---|---|
| Base wait | 100 ms [\\[3\\]](../sources/alpha-code.md#L1-L2) |

- Retries stop after a budget [\\[4\\]](../sources/alpha-doc.md#nope).
- **Whole file.** A claim [\\[5\\]](../sources/beta-doc.md). And a gone one [\\[6\\]](../sources/gone.md#x).
'''


class CitedSections(helpers.WikiTestCase):
    def setUp(self):
        super().setUp()
        self.write('sllmwiki/sources/alpha-code.md', plaintext.code('base = 100\nfactor = 2\nlimit = 5\n', 'retry.py'))
        self.write('sllmwiki/narratives/what-is-alpha.md', helpers.narrative_text(extra=EXTRA))

    def run_it(self, *argv):
        return helpers.run('cited-sections.py', [*argv, '--root', self.root])

    def test_each_section_once_with_its_claims(self):
        r = self.run_it('what-is-alpha', '--json')
        self.assertEqual(r.code, 0, r.err)
        cited = json.loads(r.out)['cited']
        by = {c['target']: c for c in cited}
        details = by['../sources/alpha-doc.md#details']
        self.assertEqual([(c['n'], c['claim']) for c in details['claims']],
                         [(1, 'Alpha systems retry, each time waiting twice as long'), (1, 'Each wait doubles')])
        self.assertEqual(details['text'], '## Details\n\nEach retry waits twice as long as the last.\n')
        self.assertEqual(by['../sources/alpha-doc.md#alpha']['claims'][0]['claim'], 'Each wait doubles')  # two citations, one claim
        self.assertEqual(by['../sources/alpha-code.md#L1-L2']['text'], '1: base = 100\n2: factor = 2\n')
        self.assertEqual(by['../sources/alpha-code.md#L1-L2']['claims'][0]['claim'], 'Base wait | 100 ms')
        self.assertEqual(by['../sources/alpha-doc.md#nope']['problem'], 'sllmwiki/sources/alpha-doc.md has no section #nope')
        self.assertEqual(by['../sources/beta-doc.md']['problem'], 'cites the whole file, not a section')
        self.assertEqual(by['../sources/gone.md#x']['problem'], 'no such file')
        self.assertEqual(by['../sources/beta-doc.md']['claims'][0]['claim'], 'A claim')

    def test_text_and_claims_only(self):
        out = self.run_it('sllmwiki/narratives/what-is-alpha.md').out
        self.assertIn('## ../sources/alpha-doc.md#details\n\n- line ', out)
        self.assertIn('[1]: Each wait doubles\n\n## Details\n\nEach retry waits twice as long as the last.\n', out)
        self.assertIn('## ../sources/gone.md#x  (no such file)', out)
        self.assertNotIn('Each retry waits', self.run_it('what-is-alpha', '--claims-only').out)

    def test_refusals_and_nothing_cited(self):
        self.assertIn('no narrative nope', self.run_it('nope').err)
        self.assertIn('no narrative alpha-doc', self.run_it('alpha-doc').err)  # a source isn't a narrative
        self.write('sllmwiki/narratives/what-is-alpha.md', helpers.narrative_text(cites=()))
        self.assertIn('cites nothing', self.run_it('what-is-alpha').out)


    def test_once_lean(self):
        self.write('sllmwiki/sources/gamma-doc.md', '# Gamma\n\nIntro.\n\n## Parts\n\nSee [the spec](https://example.com/spec "Spec") here.\n\n'
                   '### Part one\n\nOne.\n\n## Other\n\nElse.\n')
        cites = ('Parts [\\[1\\]](../sources/gamma-doc.md#parts). One [\\[2\\]](../sources/gamma-doc.md#part-one). '
                 'All [\\[3\\]](../sources/gamma-doc.md#gamma).\n')
        self.write('sllmwiki/narratives/what-is-alpha.md', helpers.narrative_text(extra='\n' + cites))
        by = {c['target']: c for c in json.loads(self.run_it('what-is-alpha', '--json').out)['cited']}
        parts, one, title = (by[f'../sources/gamma-doc.md#{a}'] for a in ('parts', 'part-one', 'gamma'))
        self.assertIn('See the spec here.', parts['text'])  # the link's text, not its URL
        self.assertIn('### Part one', parts['text'])
        self.assertEqual((one['text'], one['inside']), (None, '../sources/gamma-doc.md#parts'))  # printed once, in the larger
        self.assertEqual((title['problem'], title['text']), ('cites the whole page (its title), not a section: a fact in the '
                                                             'lead text, under the title, cites #lead', None))

        out = self.run_it('what-is-alpha').out
        self.assertIn('## ../sources/gamma-doc.md#part-one  (inside ../sources/gamma-doc.md#parts, printed there)', out)
        self.assertEqual(out.count('One.'), 1)


    def test_lead_text(self):
        # a fact in the paragraphs under a page's title, before its first section, cites #lead (issue #250)
        self.write('sllmwiki/sources/gamma-doc.md', '# Gamma\n\nGamma keeps two copies.\n\nIt syncs nightly.\n\n## Parts\n\nOne.\n')
        self.write('sllmwiki/sources/delta-doc.md', '# Delta\n\nOnly a lead, no sections.\n')
        cites = ('Two copies [\\[1\\]](../sources/gamma-doc.md#lead). Only a lead [\\[2\\]](../sources/delta-doc.md#lead).\n')
        self.write('sllmwiki/narratives/what-is-alpha.md', helpers.narrative_text(extra='\n' + cites))
        by = {c['target']: c for c in json.loads(self.run_it('what-is-alpha', '--json').out)['cited']}
        gamma, delta = by['../sources/gamma-doc.md#lead'], by['../sources/delta-doc.md#lead']
        self.assertEqual((gamma['problem'], gamma['text']), (None, '# Gamma\n\nGamma keeps two copies.\n\nIt syncs nightly.\n'))
        self.assertIsNone(delta['problem'])  # a page that is all lead: #lead is still a section, not the title


if __name__ == '__main__':
    unittest.main()
