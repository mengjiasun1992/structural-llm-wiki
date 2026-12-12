"""The package names no git host in what it runs (docs/any_git_host_design.md, issue #252): reviews and releases go
through the commands the owner gives init, visibility through Config.toml, links through a URL template."""

import glob
import os
import re
import unittest

import helpers

HOST_TOOL = re.compile(r"""['"](?:gh|glab|tea|az|bb)['"]\s*,""")  # a host's CLI as a command's first argument
ALLOWED = {  # (file, what may name a host there, why)
    ('lib/layout.py', 'github.com/mengjiasun1992/structural-llm-wiki'),  # the plugin's own home, not a wiki's host
    ('lib/book.py', 'github.com'),  # an SSH alias (github-work) mapped to its real host, for the book's repository link
}


class AnyHost(unittest.TestCase):
    def files(self):
        root = os.path.join(helpers.REPO, 'src', 'sllmwiki')
        for path in glob.glob(os.path.join(root, '**', '*.py'), recursive=True):
            with open(path, encoding='utf-8') as f:
                yield os.path.relpath(path, root).replace(os.sep, '/'), f.read()

    def test_no_host_cli_is_run(self):
        for rel, text in self.files():
            self.assertIsNone(HOST_TOOL.search(text), f'{rel} runs a host\'s CLI: use the owner\'s command from Config.toml')

    def test_no_host_url_is_built(self):
        for rel, text in self.files():
            for line in text.split('\n'):
                if 'github.com' in line:
                    self.assertTrue(any(rel == f and allowed in line for f, allowed in ALLOWED), f'{rel}: {line.strip()}')

    def test_the_guard_itself(self):
        self.assertTrue(HOST_TOOL.search("subprocess.run(['gh', 'pr', 'create'])"))
        self.assertIsNone(HOST_TOOL.search("subprocess.run(['git', 'push'])"))


if __name__ == '__main__':
    unittest.main()
