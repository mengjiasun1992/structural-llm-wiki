"""What the plugin directory accepts in a plugin's files: none over 5 MiB, every one either plain text the security
scan can read or an image whose extension matches its format, and in the plugin's folder only the types it takes from
an unverified organization (docs/structural_llm_wiki_design.md §11)."""

import os
import re
import subprocess
import unittest

import helpers

LIMIT = 5 * 1024 * 1024  # the directory refuses a file this size or larger
IMAGES = {'.png': b'\x89PNG\r\n\x1a\n', '.jpg': b'\xff\xd8\xff', '.jpeg': b'\xff\xd8\xff', '.gif': b'GIF8', '.webp': b'RIFF',
          '.ico': b'\x00\x00\x01\x00'}
# The only types the directory takes in plugin/: Markdown, text, JSON and YAML. It refused 1.7.2 over a
# .markdownlint.jsonc there, and the next version over its icon: its automated review can't check images or fonts.
ACCEPTED = {'.md', '.txt', '.json', '.yaml', '.yml'}
# Words the directory's check refused in plugin/ text: "install" itself (in SKILL.md), shell commands, package managers, shell variables,
# character codes, and the names of settings, credentials and agent files and of hooks. It matches words, not meaning.
REFUSED = re.compile(r'\$\{?[A-Za-z_]|&#?\w+;|\b[Ii]nstall|\b(?:npm|npx|pipx?|brew|apt-get|apt|winget|sudo|curl|wget|yarn)\b|'
                     r'\.mcp\.json|settings(?:\.local)?\.json|\b(?:CLAUDE|AGENTS)\.md\b|\bSessionStart\b|--allowedTools')


def tracked():
    out = subprocess.run(['git', 'ls-files', '-z'], cwd=helpers.REPO, capture_output=True, check=True).stdout
    return [f for f in out.decode('utf-8').split('\0') if f and os.path.isfile(os.path.join(helpers.REPO, f))]


class PluginFiles(unittest.TestCase):
    def test_no_file_over_the_size_limit(self):
        big = [f'{f}: {os.path.getsize(os.path.join(helpers.REPO, f)):,} bytes' for f in tracked()
               if os.path.getsize(os.path.join(helpers.REPO, f)) >= LIMIT]
        self.assertEqual(big, [], 'the plugin directory takes no file of 5 MiB or more: split it into plain-text parts '
                                  '(src/actions/release-book/vendor/split.py) or leave it out')

    def test_every_file_is_text_or_a_true_image(self):
        unreadable = []
        for f in tracked():
            with open(os.path.join(helpers.REPO, f), 'rb') as fh:
                data = fh.read()
            magic = IMAGES.get(os.path.splitext(f)[1].lower())
            if magic is not None:
                if not data.startswith(magic):
                    unreadable.append(f'{f}: not the image its extension says')
                continue
            try:
                data.decode('utf-8')
            except UnicodeDecodeError:
                unreadable.append(f'{f}: not UTF-8 text')
                continue
            if b'\0' in data:
                unreadable.append(f'{f}: holds NUL bytes')
        self.assertEqual(unreadable, [], 'the directory\'s scan reads only plain text and real images; a binary, '
                                         'bytecode or packed file holds the plugin for review')


    def test_the_plugin_holds_only_accepted_types(self):
        refused = [f for f in tracked() if f.startswith('plugin/') and os.path.splitext(f)[1].lower() not in ACCEPTED]
        self.assertEqual(refused, [], 'the plugin directory takes only Markdown, text, JSON and YAML in plugin/: '
                                      'convert the file (a .jsonc config to .yaml) or keep it outside plugin/ '
                                      '(images and fonts too: its automated review can\'t check them)')

    def test_the_plugin_names_no_refused_word(self):
        found = []
        for f in tracked():
            if f.startswith('plugin/'):
                with open(os.path.join(helpers.REPO, f), encoding='utf-8') as fh:
                    for n, line in enumerate(fh, 1):
                        found += [f'{f}:{n}: {m.group(0)}' for m in REFUSED.finditer(line)]
        self.assertEqual(found, [], 'the plugin directory refuses install and shell commands, package managers, '
                                    'variables and settings or agent file names in plugin/: say it in words, or let a '
                                    'command print it')

    def test_the_word_check_sees_refused_text(self):
        for text in ('Arguments: $ARGUMENTS', 'V="${CLAUDE_PLUGIN_DATA}"', 'pip install x', 'brew install python',
                     'sudo apt-get install', "it&#39;s", 'write .claude/settings.json', 'the wiki\'s AGENTS.md', 'Install only on request', 'offer to install it'):
            self.assertIsNotNone(REFUSED.search(text), text)
        for text in ('a display formula between `$$` lines', 'pipeline', 'sllmwiki doctor', 'the agent instructions'):
            self.assertIsNone(REFUSED.search(text), text)

    def test_the_type_check_sees_a_refused_file(self):
        self.assertNotIn('.jsonc', ACCEPTED)
        self.assertNotIn('', ACCEPTED)  # a file with no extension is refused too
        self.assertTrue({'.md', '.json', '.yaml'} <= ACCEPTED)
        self.assertFalse({'.png', '.svg', '.woff2', '.ttf'} & ACCEPTED)  # images and fonts stay out of plugin/


if __name__ == '__main__':
    unittest.main()
