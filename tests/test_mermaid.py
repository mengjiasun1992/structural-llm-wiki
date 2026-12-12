"""Tests for lib/mermaid.py and narrative-format --render-mermaid: each diagram rendered with mermaid-cli
through npx, here a fake npx on PATH, since tests never use the network (issue #190)."""

import os
import stat
import tempfile
import unittest
from unittest import mock

import helpers
from sllmwiki.lib import mermaid

FAKE_NPX = '''#!/bin/sh
while [ $# -gt 0 ]; do
  case "$1" in -i) in="$2"; shift ;; -o) out="$2"; shift ;; esac
  shift
done
if grep -q BAD "$in"; then echo "Error: Parse error on line 2:" >&2; exit 1; fi
if grep -q CRASH "$in"; then echo "Failed to launch the browser process" >&2; exit 1; fi
echo '<svg/>' > "$out"
'''
GOOD = '```mermaid\nflowchart LR\n  A --> B\n```\n\n*Figure 1-1: A sends to B.*\n'


def doc(*diagrams):
    return '# Q\n\nText.\n\n' + '\n'.join(diagrams)


class Render(unittest.TestCase):
    def setUp(self):
        self.bin = tempfile.mkdtemp()
        with open(os.path.join(self.bin, 'npx'), 'w') as f:
            f.write(FAKE_NPX)
        os.chmod(os.path.join(self.bin, 'npx'), stat.S_IRWXU)
        self.cache = tempfile.mkdtemp()
        self.env = mock.patch.dict(os.environ, {'PATH': self.bin + os.pathsep + os.environ['PATH'], 'SLLMWIKI_MERMAID': '',
                                                'SLLMWIKI_CACHE': self.cache})
        self.env.start()
        self.addCleanup(self.env.stop)

    def test_renders(self):
        self.assertEqual(mermaid.render(doc(GOOD)), [])
        self.assertEqual(mermaid.render('# Q\n\nNo diagram.\n'), [])
        bad = doc(GOOD, GOOD.replace('A --> B', 'A --> BAD'))
        self.assertEqual(mermaid.render(bad), [('error', 'MERMAID_SYNTAX', 12, 'this diagram doesn\'t render: Error: Parse error on line 2:')])
        self.assertEqual(mermaid.blocks(doc(GOOD)), [(4, 'flowchart LR\n  A --> B')])

    def test_rendered_once(self):
        # a diagram that rendered isn't rendered again until its text changes (issue #226: 11 s a render, after each fix)
        calls = []
        real = mermaid.subprocess.run
        with mock.patch.object(mermaid.subprocess, 'run', side_effect=lambda *a, **k: calls.append(1) or real(*a, **k)):
            self.assertEqual(mermaid.render(doc(GOOD)), [])
            self.assertEqual(mermaid.render(doc(GOOD)), [])
            self.assertEqual(len(calls), 1)
            self.assertEqual(mermaid.render(doc(GOOD.replace('A --> B', 'A --> C'))), [])  # changed: rendered
            self.assertEqual(len(calls), 2)
            bad = doc(GOOD.replace('A --> B', 'A --> BAD'))
            self.assertEqual(len(mermaid.render(bad)), 1)
            self.assertEqual(len(mermaid.render(bad)), 1)  # a failure is never remembered
            self.assertEqual(len(calls), 4)
            with mock.patch.object(mermaid, 'VERSION', '0.0.1'):  # another mermaid-cli renders it again
                mermaid.render(doc(GOOD))
            self.assertEqual(len(calls), 5)
        self.assertEqual(len(os.listdir(os.path.join(self.cache, 'mermaid'))), 3)
        with mock.patch.dict(os.environ, {'SLLMWIKI_CACHE': os.path.join(self.bin, 'npx')}):  # can't be written: renders anyway
            self.assertEqual(mermaid.render(doc(GOOD.replace('A --> B', 'A --> D'))), [])
        with mock.patch.dict(os.environ, {'SLLMWIKI_CACHE': '', 'XDG_CACHE_HOME': self.cache}):
            self.assertEqual(mermaid._cache(), os.path.join(self.cache, 'sllmwiki', 'mermaid'))

    def test_no_download_without_consent(self):
        # off CI, npx runs only an installed or cached mermaid-cli, and says what to ask when there's none (issue #253)
        seen = []
        real = mermaid.subprocess.run
        with mock.patch.object(mermaid.subprocess, 'run', side_effect=lambda argv, **k: seen.append(argv[1]) or real(argv, **k)):
            with mock.patch.dict(os.environ, {'CI': '', 'SLLMWIKI_DOWNLOAD': ''}):
                crash = mermaid.render(doc(GOOD.replace('A --> B', 'A --> CRASH')))
            with mock.patch.dict(os.environ, {'CI': 'true'}):
                mermaid.render(doc(GOOD))
        self.assertEqual(seen, ['--yes=false', '--yes'])
        self.assertIn('ask the user before installing it: npm install -g @mermaid-js/mermaid-cli@', crash[0][3])

    def test_unchecked(self):
        crash = mermaid.render(doc(GOOD.replace('A --> B', 'A --> CRASH')))
        self.assertEqual([c for _, c, _, _ in crash], ['MERMAID_UNCHECKED'])
        self.assertIn('Failed to launch', crash[0][3])
        with mock.patch.dict(os.environ, {'PATH': tempfile.mkdtemp()}):
            self.assertEqual([c for _, c, _, _ in mermaid.render(doc(GOOD))], ['MERMAID_UNCHECKED'])
        with mock.patch('subprocess.run', side_effect=OSError('no exec')):
            self.assertIn('no exec', mermaid.render(doc(GOOD))[0][3])
        with mock.patch.dict(os.environ, {'SLLMWIKI_MERMAID': 'off'}):
            self.assertEqual(mermaid.render(doc(GOOD.replace('A --> B', 'A --> BAD'))), [])


class Charts(unittest.TestCase):
    def codes(self, source):
        return [code for _, code, _, _ in mermaid.check_charts(f'# Q\n\n```mermaid\n{source}\n```\n')]

    def test_charts(self):
        self.assertEqual(self.codes('pie title Share\n  "a" : 1'), ['CHART_PIE'])
        self.assertEqual(self.codes('%% a comment\npie\n  "a" : 1'), ['CHART_PIE'])
        titled = 'xychart-beta\n  x-axis "Load (req/s)" [1, 2]\n  y-axis "Latency (ms)" 0 --> 9\n  bar [3, 5]'
        self.assertEqual(self.codes(titled), [])
        self.assertEqual(self.codes('xychart-beta\n  x-axis [1, 2]\n  y-axis "Latency (ms)" 0 --> 9\n  bar [3, 5]'), ['CHART_AXIS'])
        self.assertEqual(self.codes('xychart-beta\n  bar [3, 5]'), ['CHART_AXIS', 'CHART_AXIS'])
        self.assertEqual(self.codes('flowchart LR\n  a --> b'), [])
        self.assertEqual(self.codes(''), [])
        self.assertEqual(mermaid.check_charts('# Q\n\n```mermaid\npie\n```\n')[0][2], 3)  # the fence's line


class Style(unittest.TestCase):
    # shared-guide.md's Pictures, checked (issue #237). The thresholds are the guide's own words ("keep labels to a
    # few words", "about a dozen elements", "light classDef fills and dark text"), not measured in a renderer
    def codes(self, source):
        return [(code, line) for _, code, line, _ in mermaid.check_style(f'# Q\n\n```mermaid\n{source}\n```\n')]

    def test_cases(self):
        many = 'flowchart LR\n' + '\n'.join(f'  n{i} --> n{i + 1}' for i in range(16))  # 17 nodes
        cases = [
            ('flowchart LR\n  A["Client sends a request and then waits for it"] --> B', [('MERMAID_LABEL_LONG', 5)]),
            ('flowchart LR\n  A["Client sends a request"] --> B', []),
            ('flowchart LR\n  A["Client sends a request<br/>and waits for its answer"] --> B', []),  # each line short
            ('graph TD\n  A -->|retries after a long backoff period here| B', [('MERMAID_LABEL_LONG', 5)]),
            ('graph TD\n  A -- fails after one long wait period here --> B', [('MERMAID_LABEL_LONG', 5)]),
            ('graph TD\n  A -- fails --> B{ok?} & C((done))', []),
            ('graph TD\n  A --> 1st', []),  # a part that isn't a node id
            ('flowchart LR\n  %% a comment with many words in it to say what the diagram shows\n  A --> B', []),
            ('sequenceDiagram\n  A->>B: a message with many words in it, as messages often have', []),  # not a flowchart
            (many, [('PICTURE_CROWDED', 3)]),
            ('\n'.join(many.split('\n')[:14]), []),  # 14 nodes
            ('flowchart LR\n  A:::hot --> B\n  classDef hot fill:#222,color:#fff', [('MERMAID_FILL_DARK', 6)]),
            ('flowchart LR\n  A --> B\n  style A fill:#1f3a93', [('MERMAID_FILL_DARK', 6)]),
            ('flowchart LR\n  A --> B\n  classDef calm fill:#e8f0fe,stroke:#333\n  style B fill:#fff', []),
        ]
        for source, want in cases:
            with self.subTest(source=source[:50]):
                self.assertEqual(self.codes(source), want)

    def test_only_in_a_diagram(self):
        text = ('# Q\n\n````markdown\n```mermaid\nflowchart LR\n  A["a label with far too many words in it"] --> B\n```\n````\n\n'
                '`A["a label with far too many words in it"]`\n')
        self.assertEqual(mermaid.check_style(text), [])  # inside an outer fence and a code span: an example, not a diagram


class Clicks(unittest.TestCase):
    def test_clicks(self):
        text = ('# Q\n\n```mermaid\ngraph LR\n  a["A"]\n  click a "tags/x.md"\n  click a href "https://github.com/o/r"\n'
                '  click a "mailto:x@example.com"\n  click a call show()\n```\n')
        found = mermaid.check_clicks(text)
        self.assertEqual([(f[1], f[2]) for f in found], [('MERMAID_RELATIVE_CLICK', 6)])
        self.assertEqual(mermaid.check_clicks('# Q\n\nclick a "x.md"\n'), [])  # outside a diagram


class Command(helpers.WikiTestCase):
    def test_render_mermaid_flag(self):
        bin_dir = tempfile.mkdtemp(dir=self.root)
        with open(os.path.join(bin_dir, 'npx'), 'w') as f:
            f.write(FAKE_NPX)
        os.chmod(os.path.join(bin_dir, 'npx'), stat.S_IRWXU)
        rel = 'sllmwiki/narratives/what-is-alpha.md'
        text = helpers.read(self.root, rel)
        self.write(rel, text.replace('graph LR\n', 'graph LR\n    BAD\n', 1))
        path = os.path.join(self.root, rel)
        with mock.patch.dict(os.environ, {'PATH': bin_dir + os.pathsep + os.environ['PATH'], 'SLLMWIKI_MERMAID': '',
                                          'SLLMWIKI_CACHE': tempfile.mkdtemp(dir=self.root)}):
            plain = helpers.run('narrative-format.py', ['--root', self.root, path])
            rendered = helpers.run('narrative-format.py', ['--root', self.root, '--render-mermaid', path])
        self.assertNotIn('MERMAID', plain.out)  # only when asked
        self.assertIn('MERMAID_SYNTAX', rendered.out)
        self.assertEqual(rendered.code, 1)

    def test_finish_narrative_renders(self):
        # finish-narrative renders the diagrams too, so a writer needs no separate call (issue #236)
        bin_dir = tempfile.mkdtemp(dir=self.root)
        with open(os.path.join(bin_dir, 'npx'), 'w') as f:
            f.write(FAKE_NPX)
        os.chmod(os.path.join(bin_dir, 'npx'), stat.S_IRWXU)
        rel = 'sllmwiki/narratives/what-is-alpha.md'
        self.write(rel, helpers.read(self.root, rel).replace('graph LR\n', 'graph LR\n    BAD\n', 1))
        with mock.patch.dict(os.environ, {'PATH': bin_dir + os.pathsep + os.environ['PATH'], 'SLLMWIKI_MERMAID': '',
                                          'SLLMWIKI_CACHE': tempfile.mkdtemp(dir=self.root)}):
            r = helpers.run('finish-narrative.py', ['what-is-alpha', '--root', self.root])
        self.assertIn('MERMAID_SYNTAX', r.out)
        self.assertEqual(r.code, 1)


if __name__ == '__main__':
    unittest.main()
