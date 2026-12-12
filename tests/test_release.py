"""Tests for lib/release.py and sllmwiki release: a release's version, checks and notes from git, and the tag and
the wiki's own create command that make it (docs/any_git_host_design.md), against a local bare origin."""

import datetime
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

import helpers
from sllmwiki.lib import language, release

FAKE_TOOL = '''import os, sys
here = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(here, 'tool.log'), 'a') as f:
    f.write(' '.join(sys.argv[1:]) + '\\n')
if os.environ.get('FAKE_TOOL_FAILS'):
    print('HTTP 401', file=sys.stderr); sys.exit(1)
print('https://reviews.example/wiki/releases/' + sys.argv[2])
'''
GIT_ENV = {'GIT_AUTHOR_NAME': 't', 'GIT_AUTHOR_EMAIL': 't@example.com', 'GIT_COMMITTER_NAME': 't',
           'GIT_COMMITTER_EMAIL': 't@example.com', 'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_CONFIG_NOSYSTEM': '1'}
TODAY = 'v' + datetime.datetime.now(datetime.timezone.utc).date().strftime('%Y.%m.%d')


class Units(unittest.TestCase):
    def test_version(self):
        day = datetime.date(2026, 10, 24)
        self.assertEqual(release.version(set(), day), 'v2026.10.24')
        self.assertEqual(release.version({'v2026.10.24'}, day), 'v2026.10.24.2')
        self.assertEqual(release.version({'v2026.10.24', 'v2026.10.24.2'}, day), 'v2026.10.24.3')
        self.assertTrue(release.version(set()).startswith('v20'))

    def test_previous(self):
        self.assertIsNone(release.previous(['v1.6.0', 'draft']))  # only the dated release tags count
        self.assertEqual(release.previous(['v2026.10.01', 'v2026.10.01.2', 'v2026.09.30', 'v1.0']), 'v2026.10.01.2')
        self.assertEqual(release.previous(['v2026.10.02', 'v2026.10.01.3']), 'v2026.10.02')

    def test_notes(self):
        found = {'added': [('What is beta?', '1.0')], 'updated': [('What is alpha?', '1.0', '1.1')], 'removed': ['Old?'],
                 'sources': ['beta-doc'], 'narratives': 2, 'source_count': 3, 'open_questions': 1}
        text = release.notes(found, 'v2026.10.01', ['html'], failing=['wiki-checks'])
        self.assertEqual(text, '> [!WARNING]\n> Released while these checks failed: wiki-checks\n\n## Since v2026.10.01\n\n'
                               '**New narratives:**\n\n- What is beta? (1.0)\n\n**Updated narratives:**\n\n- What is alpha? (1.0 → 1.1)\n\n'
                               '**Removed narratives:**\n\n- Old?\n\n**New sources:** 1 (beta-doc)\n\n**Open questions:** 1 [?]\n\n**Book:** HTML\n')
        first = release.notes(dict(found, added=[('x', '1.0')], updated=[], removed=[]), None, [])
        self.assertTrue(first.startswith('## First release\n\n2 narratives, 3 sources.\n'), first)
        self.assertNotIn('New narratives', first)  # a first release doesn't list everything
        self.assertIn("**Book:** none: turn a format on in Config.toml's [structural-llm-wiki-release]", first)
        quiet = release.notes(dict(found, added=[], updated=[], removed=[], sources=[]), 'v1', ['html'])
        self.assertIn('Nothing in the wiki changed since the last release.', quiet)
        self.assertIn('## 首次发布', release.notes(found, None, [], language.pack('zh-Hans')))


class Release(helpers.WikiTestCase):
    def setUp(self):
        super().setUp()
        self.outside = tempfile.mkdtemp(prefix='release-')
        self.origin = os.path.join(self.outside, 'origin.git')
        helpers.git(self.outside, 'init', '-q', '--bare', '-b', 'mainline', self.origin)
        helpers.git(self.root, 'remote', 'add', 'origin', self.origin)  # any git host: a plain remote
        self.bin = os.path.join(self.outside, 'bin')
        helpers.write(self.bin, 'tool', f'#!{sys.executable}\n{FAKE_TOOL}')
        os.chmod(os.path.join(self.bin, 'tool'), 0o755)
        self.configure()
        self.commit('the wiki')
        helpers.git(self.root, 'remote', 'set-head', 'origin', 'mainline')
        self.env = mock.patch.dict(os.environ, dict(GIT_ENV, SLLMWIKI_MARKDOWNLINT='off', FAKE_TOOL_FAILS=''))
        self.env.start()

    def tearDown(self):
        self.env.stop()
        shutil.rmtree(self.outside, ignore_errors=True)
        super().tearDown()

    def configure(self, create=None, extra=''):
        """Config.toml: how this wiki creates a release, as init asks the owner."""
        create = create if create is not None else f'{os.path.join(self.bin, "tool")} create {{version}} --target {{commit}} --title {{title}} --notes-file {{notes}}'
        self.write('sllmwiki/Config.toml', f'[structural-llm-wiki-release]\ncreate = "{create}"\n{extra}')

    def commit(self, message):
        helpers.git(self.root, 'add', '-A')
        helpers.git(self.root, 'commit', '-q', '-m', message)
        helpers.git(self.root, 'push', '-q', 'origin', 'mainline', '--tags')

    def rel(self, *argv):
        return helpers.run('release.py', list(argv), cwd=self.root)

    def calls(self):
        path = os.path.join(self.bin, 'tool.log')
        return helpers.read(self.bin, 'tool.log').split('\n')[:-1] if os.path.exists(path) else []

    def plan_file(self, name):
        return helpers.read(self.root, f'.git/sllmwiki/release/{name}')

    def test_a_first_release(self):
        r = self.rel('plan')
        self.assertEqual(r.code, 0, r.err)
        commit = helpers.git(self.root, 'rev-parse', 'HEAD').stdout.strip()
        self.assertIn(f'Releasing {TODAY} from mainline ({commit[:7]}); checks: passing', r.out)  # sllmwiki ci, run here
        notes = self.plan_file('notes.md')
        self.assertTrue(notes.startswith('## First release\n\n1 narratives, 3 sources.\n'), notes)
        self.assertIn("**Book:** PDF", notes)  # the PDF is on by default
        plan = json.loads(self.plan_file('plan.json'))
        self.assertEqual((plan['version'], plan['commit'], plan['previous'], plan['formats']), (TODAY, commit, None, ['pdf']))
        self.assertEqual(helpers.git(self.root, 'worktree', 'list').stdout.count('\n'), 1)  # the throwaway checkout is gone
        r = self.rel('create')
        self.assertEqual((r.code, r.out), (0, f'created https://reviews.example/wiki/releases/{TODAY}\n'))
        self.assertEqual(helpers.git(self.origin, 'rev-parse', f'{TODAY}^{{commit}}').stdout.strip(), commit)  # tagged and pushed
        (call,) = self.calls()
        self.assertTrue(call.startswith(f'create {TODAY} --target {commit} --title {os.path.basename(self.root)} {TODAY} --notes-file '))
        self.assertTrue(call.endswith('/.git/sllmwiki/release/notes.md'))
        self.assertEqual(self.rel('create').code, 0)  # again: its tag is already on the commit

    def test_changes_since_the_last_release(self):
        helpers.git(self.root, 'tag', 'v2026.10.01')
        helpers.git(self.root, 'tag', 'v1.0')  # not a release tag
        helpers.add_narrative(self.root, 'what-is-beta', 'What is beta?', primary=('leaf-b',))
        alpha = self.read('sllmwiki/narratives/what-is-alpha.md').replace('- **Version:** 1.0', '- **Version:** 1.1')
        self.write('sllmwiki/narratives/what-is-alpha.md', alpha.replace('## 6. Design', 'Unknown [?].\n\n## 6. Design'))
        self.write('sllmwiki/sources/manifest.yaml', self.read('sllmwiki/sources/manifest.yaml')
                   + '\ndelta-link:\n  kind: link\n  url: https://example.com/d\n  ingested: "2026-10-02"\n  license: unknown\n  tags: [leaf-b]\n'
                     '  abstract: Delta.\n')
        self.configure(extra='html_book = true\n')
        self.commit('more')
        r = self.rel('plan', '--json', '--anyway')
        self.assertEqual(r.code, 0, r.err)
        out = json.loads(r.out)
        self.assertEqual((out['previous'], out['formats'], out['changes']['sources']), ('v2026.10.01', ['pdf', 'html'], ['delta-link']))
        notes = self.plan_file('notes.md')
        for says in ('## Since v2026.10.01', '- What is beta? (1.0)', '- What is alpha? (1.0 → 1.1)', '**New sources:** 1 (delta-link)',
                     '**Open questions:** 1 [?]', '**Book:** PDF, HTML'):
            self.assertIn(says, notes)

    def test_checks_that_fail(self):
        self.write('sllmwiki/narratives/what-is-alpha.md', 'No title, no template.\n')
        self.commit('a broken narrative')
        r = self.rel('plan')
        self.assertEqual(r.code, 1)
        self.assertIn("mainline's checks fail: ", r.err)
        self.assertIn('narrative-format (sllmwiki ci)', r.err)
        self.assertIn('release anyway with --anyway', r.err)
        r = self.rel('plan', '--anyway')
        self.assertEqual(r.code, 0, r.err)
        self.assertTrue(self.plan_file('notes.md').startswith('> [!WARNING]\n> Released while these checks failed: '))
        self.configure(extra='')
        self.write('sllmwiki/Config.toml', self.read('sllmwiki/Config.toml') + '\n[structural-llm-wiki-review]\nchecks = "auto"\n')
        r = self.rel('plan')  # the wiki's CI checks every review: not run again here
        self.assertEqual(r.code, 0, r.err)
        self.assertIn('checks: ci', r.out)

    def test_a_release_it_cant_create_is_handed_off(self):
        self.rel('plan')
        for create, why in (('', "this wiki hasn't said how releases are created"), ('/nope/tool create', 'tool'),
                            (f'{os.path.join(self.bin, "tool")} create {{version}}', 'tool failed: HTTP 401')):
            self.configure(create)
            with mock.patch.dict(os.environ, {'FAKE_TOOL_FAILS': '1' if 'HTTP' in why else ''}):
                r = self.rel('create')
            self.assertEqual(r.code, 0, r.err)
            self.assertIn("the release wasn't created: ", r.out)
            self.assertIn(why, r.out)
            self.assertIn(f'the tag {TODAY} (pushed)', r.out)
            self.assertIn('Then record it: sllmwiki release create --link <its link>', r.out)
        self.assertEqual(self.rel('create', '--link', 'https://host/r/1').out, 'recorded the release https://host/r/1\n')
        self.assertEqual(json.loads(self.plan_file('plan.json'))['url'], 'https://host/r/1')

    def test_the_release_is_titled_by_the_book_and_takes_given_notes(self):
        self.configure(extra='title = "Notes on systems"\n')
        self.rel('plan')
        helpers.write(self.outside, 'mine.md', 'My notes.\n')
        self.rel('create', '--notes', os.path.join(self.outside, 'mine.md'))
        self.assertIn(f'--title Notes on systems {TODAY} --notes-file ' + os.path.join(self.outside, 'mine.md'), self.calls()[-1])
        self.assertIn('no notes at', self.rel('create', '--notes', os.path.join(self.outside, 'none.md')).err)

    def test_refusals(self):
        self.assertIn('no release is planned', self.rel('create').err)
        self.rel('plan')
        helpers.git(self.root, 'tag', TODAY, 'HEAD~1')  # the version's tag already on another commit
        self.assertIn('is on another commit; plan the release again', self.rel('create').err)
        helpers.git(self.root, 'remote', 'remove', 'origin')
        self.assertIn('the wiki has no remote', self.rel('plan').err)

    def test_a_broken_manifest_and_nothing_pushed(self):
        with mock.patch.object(release.wikiyaml, 'parse', side_effect=release.wikiyaml.YamlError(1, 'bad')):
            self.assertEqual(release.changes(self.root, None, 'HEAD')['source_count'], 0)  # an old release's broken manifest counts nothing
        empty = os.path.join(self.outside, 'empty.git')
        helpers.git(self.outside, 'init', '-q', '--bare', '-b', 'mainline', empty)
        helpers.git(self.root, 'remote', 'set-url', 'origin', empty)
        helpers.git(self.root, 'update-ref', '-d', 'refs/remotes/origin/mainline')
        helpers.git(self.root, 'remote', 'set-head', 'origin', '-d')
        self.assertIn("origin/mainline isn't there to release", self.rel('plan').err)

    def read(self, rel):
        return helpers.read(self.root, rel)


if __name__ == '__main__':
    unittest.main()
