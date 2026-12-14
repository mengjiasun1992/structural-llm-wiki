"""Keeps the README and the manual (docs/manual.md) in step with the code: every setting init writes, every bundled
template, command and language pack, the Developing tree and its tools, and every relative link and its anchor."""

import glob
import os
import re
import unittest

import helpers  # noqa: F401 - puts the package on the path
from sllmwiki import TEMPLATES
from sllmwiki.lib import numbering

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
README = os.path.join(REPO, 'README.md')
MANUAL = os.path.join(REPO, 'docs', 'manual.md')
LINK = re.compile(r'\]\(([^)\s]+)\)')
FENCE = re.compile(r'^```.*?^```', re.M | re.S)


def read(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def section(text, number):
    """The text of the manual's ## <number>. section."""
    m = re.search(rf'^## {number}\. .*?(?=^## |\Z)', text, re.M | re.S)
    return m.group(0) if m else ''


def settings(text):
    """{(table, key)} of a TOML text's settings, commented-out examples aside."""
    out, table = set(), None
    for line in text.split('\n'):
        m = re.match(r'\[([^\]]+)\]\s*(?:#.*)?\Z', line.strip())
        if m:
            table = re.sub(r'\..*', '', m.group(1))
            continue
        m = re.match(r'([a-z_]+)\s*=', line)
        if m and table:
            out.add((table, m.group(1)))
    return out


class Docs(unittest.TestCase):
    readme, manual = read(README), read(MANUAL)

    def test_every_setting_init_writes_is_in_the_manual(self):
        block = re.search(r'```toml\n(.*?)```', section(self.manual, 8), re.S).group(1)
        written = settings(read(os.path.join(TEMPLATES, 'wiki', 'Config.toml')))
        self.assertEqual(written - settings(block), set(), 'add these to the manual, §8')
        self.assertEqual(settings(block) - written - {('structural-llm-wiki-templates', 'max_words'),
                                                      ('structural-llm-wiki-templates', 'abstract_words')}, set(),
                         'the manual, §8, lists settings init no longer writes')

    def test_every_bundled_template_is_in_the_manual(self):
        bundled = {os.path.basename(os.path.dirname(d)) for d in glob.glob(os.path.join(TEMPLATES, 'narratives', '*', ''))}
        listed = set(re.findall(r'^\| `([a-z_]+)` \|', section(self.manual, 4), re.M))
        self.assertEqual(bundled, listed)

    def test_every_command_is_in_both(self):
        commands = {os.path.splitext(os.path.basename(p))[0] for p in glob.glob(os.path.join(REPO, 'plugin', 'commands', '*.md'))}
        self.assertTrue(commands)
        for name, text in (('README', self.readme.split('## Usage')[1]), ('manual', section(self.manual, 1))):
            with self.subTest(doc=name):
                self.assertEqual(set(re.findall(r'`/sllmwiki:([a-z]+)', text)), commands)

    def test_every_language_pack_is_in_the_manual(self):
        packs = {os.path.splitext(os.path.basename(p))[0] for p in glob.glob(os.path.join(TEMPLATES, 'languages', '*.md'))}
        text = section(self.manual, 9)
        for pack in sorted(packs):
            with self.subTest(pack=pack):
                self.assertTrue(pack == 'en' and 'English' in text or f'`{pack}`' in text)

    def test_the_developing_tree(self):
        tree = re.search(r'## Developing\n\n```text\n(.*?)```', self.readme, re.S).group(1)
        for path in re.findall(r'^(?:[├└]── )?(\S+/)', tree, re.M):
            with self.subTest(path=path):
                full = os.path.join(REPO, 'plugin', path) if path in ('skills/sllmwiki/', 'commands/') else os.path.join(REPO, path)
                self.assertTrue(os.path.isdir(full), path)
        skill = os.path.join(REPO, 'plugin', 'skills', 'sllmwiki')
        line = next(x for x in tree.split('\n') if 'skills/sllmwiki/' in x)
        for d in sorted(os.listdir(skill)):
            if os.path.isdir(os.path.join(skill, d)) and not d.startswith(('.', '_')):
                with self.subTest(skill_folder=d):
                    self.assertIn(f'{d}/', line)
        line = next(x for x in tree.split('\n') if x.startswith('src/tools/'))
        for tool in sorted(f for f in os.listdir(os.path.join(REPO, 'src', 'tools')) if f.endswith(('.py', '.sh'))):  # not __pycache__
            with self.subTest(tool=tool):
                self.assertIn(tool if tool.endswith('.sh') else os.path.splitext(tool)[0], line)

    def test_relative_links_and_their_anchors(self):
        for path in (README, MANUAL):
            text = FENCE.sub('', read(path))
            for target in LINK.findall(text):
                if re.match(r'[a-z]+:', target):
                    continue
                file, _, anchor = target.partition('#')
                full = os.path.normpath(os.path.join(os.path.dirname(path), file)) if file else path
                with self.subTest(doc=os.path.basename(path), link=target):
                    self.assertTrue(os.path.exists(full), f'{target}: no such file')
                    if anchor and full.endswith('.md'):
                        self.assertIn(anchor, numbering.anchors(read(full)), f'{target}: no such heading')

    def test_the_lint_sees_a_stale_doc(self):
        self.assertEqual(settings('[a]\nx = 1\n# y = 2\n[b.c]\nz = 3 # [not a table]\n'), {('a', 'x'), ('b', 'z')})
        self.assertEqual(section('## 1. A\n\none\n\n## 2. B\n\ntwo\n', 2), '## 2. B\n\ntwo\n')


if __name__ == '__main__':
    unittest.main()
