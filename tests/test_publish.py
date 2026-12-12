"""Tests for sllmwiki publish: a run's branch, commits and review against a local bare origin, posted with
the wiki's publish command (Config.toml), here a fake review tool that records its calls (docs/any_git_host_design.md)."""

import json
import os
import shutil
import tempfile
import unittest
from unittest import mock

import helpers

FAKE_TOOL = '''#!/usr/bin/env bash
echo "$@" >> "{log}"
case "$1 $2" in
  "auth status") exit {auth} ;;
  "pr create") echo "https://github.com/o/r/pull/7" ;;
  "pr edit") exit {edit} ;;
  "pr view") cat "{view}" 2>/dev/null || exit 1 ;;
esac
'''
GIT_ENV = {'GIT_AUTHOR_NAME': 't', 'GIT_AUTHOR_EMAIL': 't@example.com', 'GIT_COMMITTER_NAME': 't',
           'GIT_COMMITTER_EMAIL': 't@example.com', 'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_CONFIG_NOSYSTEM': '1'}


class Publish(helpers.WikiTestCase):
    def setUp(self):
        super().setUp()
        self.outside = tempfile.mkdtemp(prefix='publish-')  # the remote and the fake gh live outside the wiki
        self.origin = os.path.join(self.outside, 'origin.git')
        helpers.git(self.outside, 'init', '-q', '--bare', '-b', 'mainline', self.origin)
        helpers.git(self.root, 'remote', 'add', 'origin', self.origin)
        helpers.git(self.root, 'push', '-q', '-u', 'origin', 'mainline')
        helpers.git(self.root, 'remote', 'set-head', 'origin', 'mainline')
        self.bin = os.path.join(self.outside, 'bin')
        self.log = os.path.join(self.outside, 'gh.log')
        self.fake_gh()
        self.publish_with(f'{os.path.join(self.bin, "gh")} pr create --base {{base}} --head {{branch}} --title {{title}} --body-file {{body}}')
        helpers.git(self.root, 'add', '-A')
        helpers.git(self.root, 'commit', '-qm', 'how reviews are posted')
        helpers.git(self.root, 'push', '-q', 'origin', 'mainline')
        self.env = mock.patch.dict(os.environ, dict(GIT_ENV, PATH=self.bin + os.pathsep + os.environ['PATH'],
                                                   CLAUDE_CODE_SESSION_ID='', CLAUDE_CONFIG_DIR=self.outside))
        self.env.start()
        # these tests write stand-in files a wiki wouldn't hold; publish pr's wiki-check has its own tests below
        self.nocheck = mock.patch('sllmwiki.commands.wiki_check.check', return_value=[])
        self.nocheck.start()
        self.noci = mock.patch('sllmwiki.commands.ci.checks', return_value=[])  # sllmwiki ci's own tests are test_ci
        self.noci.start()

    def tearDown(self):
        mock.patch.stopall()
        self.env.stop()
        shutil.rmtree(self.outside, ignore_errors=True)
        super().tearDown()

    def publish_with(self, command, enabled=True, commit=False):
        """Config.toml's review table: how this wiki posts reviews, as init would ask the owner."""
        self.write('sllmwiki/Config.toml', f'[structural-llm-wiki-review]\nenabled = {str(enabled).lower()}\npublish = "{command}"\n')
        if commit:
            helpers.git(self.root, 'commit', '-qam', 'review settings')

    def fake_gh(self, auth=0, edit=0):
        helpers.write(self.bin, 'gh', FAKE_TOOL.format(log=self.log, auth=auth, edit=edit, view=os.path.join(self.outside, 'view.json')))
        os.chmod(os.path.join(self.bin, 'gh'), 0o755)

    def pub(self, *argv):
        return helpers.run('publish.py', ['--root', self.root, *argv])

    def summary(self, step, **data):
        return self.pub('summary', step, '--json', json.dumps(data))

    def test_a_whole_run(self):
        r = self.pub('start', 'alpha-retries', '--title', 'How do alpha systems retry?', '--prompt', 'Build up alpha retries.\nKeep it short.')
        self.assertEqual(r.out, 'started sllmwiki/alpha-retries from origin/mainline\n')
        self.assertEqual(helpers.git(self.root, 'branch', '--show-current').stdout.strip(), 'sllmwiki/alpha-retries')
        self.write('sllmwiki/sources/new.md', '# New\n')
        self.write('sllmwiki/.obsidian/workspace.json', '{}')  # Obsidian's, never committed by a run
        self.assertEqual(self.summary('ingest', title='Sources', checklist=['Sources: new is one you\'d trust'],
                                      decisions=['Re-ingest beta-doc?'], body='Saved new.').code, 0)
        r = self.pub('commit', 'ingest', '--tags', 'leaf-a', '--subject', 'ingest new raw sources related to topic: alpha retries')
        self.assertEqual(r.code, 0, r.err)
        msg = helpers.git(self.root, 'log', '-1', '--format=%B').stdout
        self.assertEqual(msg, '[sllmwiki][ingest][leaf-a] ingest new raw sources related to topic: alpha retries\n\nSaved new.\n\n'
                              'Checklist:\n- [ ] Sources: new is one you\'d trust\n\nDecisions:\n- Re-ingest beta-doc?\n\n'
                              'Prompt:\n> Build up alpha retries.\n> Keep it short.\n\n')  # git log adds a newline; all resume needs
        committed = helpers.git(self.root, 'show', '--name-only', '--format=').stdout.split()
        self.assertEqual(committed, ['sllmwiki/sources/new.md'])
        self.write('sllmwiki/Config.toml', helpers.read(self.root, 'sllmwiki/Config.toml') + '\n[structural-llm-wiki-settings]\n')
        self.write('sllmwiki/.obsidian/graph.json', '{}')  # the add-on's, which init writes; .gitignore shares it
        self.write('.gitignore', 'sllmwiki/.obsidian/*\n!sllmwiki/.obsidian/graph.json\n')
        self.pub('commit', 'init', '--subject', 'Bring the wiki up to date')  # init has no tags
        committed = helpers.git(self.root, 'show', '--name-only', '--format=').stdout.split()
        self.assertIn('sllmwiki/.obsidian/graph.json', committed)
        self.assertNotIn('sllmwiki/.obsidian/workspace.json', committed)  # each person's own, ignored
        self.assertEqual(helpers.git(self.root, 'log', '-1', '--format=%s').stdout.strip(), '[sllmwiki][init] Bring the wiki up to date')
        r = self.pub('pr')
        self.assertEqual(r.out, 'pushed sllmwiki/alpha-retries\nposted https://github.com/o/r/pull/7\n')
        with open(self.log) as f:
            calls = f.read()
        self.assertIn('pr create --base mainline --head sllmwiki/alpha-retries --title How do alpha systems retry?', calls)
        body = self.read_state('pr.md')
        self.assertTrue(body.startswith('## Review checklist\n'))
        self.assertIn('- [ ] Sources: new is one you\'d trust\n', body)
        self.assertIn('## Decisions for you\n\n- Re-ingest beta-doc?\n', body)
        self.assertIn('## Sources\n\nSaved new.\n', body)
        self.assertIn('## Prompt\n\n> Build up alpha retries.\n> Keep it short.\n', body)
        self.assertIn('## Run\n\n- Time: 0 min since the run started\n- Turns and tokens: no session transcript to read them from\n'
                      '- Sources saved: 1, 6 B\n', body)  # what the branch adds over mainline
        self.assertLess(body.index('## Run'), body.index('## Prompt'))
        self.assertIn('sllmwiki/alpha-retries', helpers.git(self.origin, 'branch').stdout)
        self.write('sllmwiki/narratives/a.md', '# A?\n')
        self.summary('narrative', title='Why A?', checklist=['A reads well'], body='Wrote A.')
        self.pub('commit', 'narrative', '--tags', 'leaf-a', '--subject', 'Why A?')
        self.write('sllmwiki/narratives/b.md', '# B?\n')
        self.summary('narrative', title='Why B?', checklist=['B reads well'], body='Wrote B.')
        self.pub('commit', 'narrative', '--tags', 'leaf-a', '--subject', 'Why B?')
        msg = helpers.git(self.root, 'log', '-1', '--format=%B').stdout
        self.assertIn('\n\nWrote B.\n\nChecklist:\n- [ ] B reads well\n\nPrompt:', msg)  # each commit its own report and checklist
        self.assertTrue(msg.endswith('> Keep it short.\n\nReview: https://github.com/o/r/pull/7\n\n'))  # posted by now
        self.summary('narrative', title='Why A?', checklist=['A reads well, reworked'], body='Rewrote A.')  # replaces A's
        r = self.pub('pr', '--cost', '1.5')
        self.assertEqual(r.out, 'pushed sllmwiki/alpha-retries\nthe review https://github.com/o/r/pull/7 shows the new commits\n')
        self.assertIn('- Cost: $1.50\n', self.read_state('pr.md'))
        self.pub('pr')
        self.assertIn('- Cost: $1.50\n', self.read_state('pr.md'))  # kept until a new figure
        self.assertEqual(open(self.log).read().count('pr create'), 1)  # posted once; a rework only pushes
        body = self.read_state('pr.md')
        self.assertIn('- Sources saved: 1, 6 B\n- Narrative `a`: no template, 0 words in the body\n'
                      '- Narrative `b`: no template, 0 words in the body\n', body)
        self.assertLess(body.index('## Sources'), body.index('## Why B?'))  # steps in pipeline order
        self.assertLess(body.index('## Why B?'), body.index('## Why A?'))  # then as last recorded
        self.assertEqual((body.count('## Why A?'), body.count('Wrote A.')), (1, 0))
        self.assertIn('- [ ] A reads well, reworked\n', body)
        self.assertIn('summaries: ingest, narrative.why-b, narrative.why-a; review: https://github.com/o/r/pull/7', self.pub('status').out)
        self.summary('lint', title='Lint: A and B', checklist=['Lint: A and B'], body='Fixed two.')
        self.summary('lint', title='Lint: context first', checklist=['Lint: context first'], body='Fixed one.')
        body = self.pub('pr') and self.read_state('pr.md')
        self.assertTrue('## Lint: A and B' in body and '## Lint: context first' in body)  # a second lint keeps the first
        self.assertIn('- [ ] Lint: A and B\n- [ ] Lint: context first\n', body)
        helpers.git(self.root, 'switch', '-q', 'mainline')
        self.pub('start', 'beta-cache', '--title', 'Beta?', '--prompt', 'p')  # the next run starts clean
        self.assertIn('summaries: none; review: not posted yet', self.pub('status').out)
        self.assertFalse(os.path.exists(self.state_path('pr.md', 'beta-cache')))
        r = self.pub('resume', 'alpha-retries')  # back to the earlier run, its summaries kept
        self.assertEqual(r.out, 'on sllmwiki/alpha-retries; review: https://github.com/o/r/pull/7\n')
        self.assertIn('summaries: ingest, narrative.why-b, narrative.why-a, lint.lint-a-and-b, lint.lint-context-first', self.pub('status').out)
        state = json.loads(self.read_state('run.json'))
        self.assertNotIn('cost', state)  # a rework's own figures, not the first run's
        self.assertGreater(state['started'], '2026')

    def state_path(self, name, slug='alpha-retries'):
        return os.path.join(self.root, '.git', 'sllmwiki', 'runs', slug, name)

    def read_state(self, name, slug='alpha-retries'):
        with open(self.state_path(name, slug), encoding='utf-8') as f:
            return f.read()

    def test_start_refusals(self):
        self.write('sllmwiki/stray.md', 'x')
        r = self.pub('start', 'run', '--title', 't', '--prompt', 'p')
        self.assertEqual(r.code, 1)
        self.assertIn('the working tree has changes', r.err)
        os.remove(os.path.join(self.root, 'sllmwiki/stray.md'))
        self.assertEqual(self.pub('start', 'Bad Slug', '--title', 't', '--prompt', 'p').code, 2)
        self.assertEqual(self.pub('start', 'run', '--title', 't', '--prompt', 'p').code, 0)
        helpers.git(self.root, 'switch', '-q', 'mainline')
        self.assertIn('sllmwiki publish resume run', self.pub('start', 'run', '--title', 't', '--prompt', 'p').err)

    def test_a_commit_takes_its_subject_from_the_summary(self):
        self.pub('start', 'subject', '--title', 'T', '--prompt', 'p')
        self.write('sllmwiki/sources/new.md', '# New\n')
        r = self.pub('commit', 'ingest')
        self.assertEqual(r.code, 1)
        self.assertIn('no --subject, and no ingest summary', r.err)
        self.summary('ingest', title='Sources for subjects', body='Saved new.')
        self.assertEqual(self.pub('commit', 'ingest', '--tags', 'leaf-a').code, 0)
        self.assertEqual(helpers.git(self.root, 'log', '-1', '--format=%s').stdout.strip(), '[sllmwiki][ingest][leaf-a] Sources for subjects')

    def test_a_commit_pushes_the_branch_but_opens_no_pull_request(self):
        # the pull request opens at the end of the run; each commit is pushed, so a run that stops keeps its work
        self.pub('start', 'backup', '--title', 'T', '--prompt', 'p')
        self.write('sllmwiki/sources/new.md', '# New\n')
        r = self.pub('commit', 'ingest', '--tags', 'leaf-a', '--json', '{"title": "Sources"}')
        self.assertEqual(r.code, 0, r.err)
        self.assertIn('pushed sllmwiki/backup', r.out)
        self.assertEqual(helpers.git(self.root, 'config', '--get', 'branch.sllmwiki/backup.remote', check=False).stdout, '')  # no upstream written
        self.assertEqual(helpers.git(self.root, 'rev-parse', 'HEAD').stdout, helpers.git(self.origin, 'rev-parse', 'sllmwiki/backup').stdout)
        self.assertFalse(os.path.exists(self.log) and 'pr create' in open(self.log).read())
        helpers.git(self.root, 'remote', 'set-url', 'origin', os.path.join(self.outside, 'gone.git'))
        self.write('sllmwiki/sources/other.md', '# Other\n')
        r = self.pub('commit', 'ingest', '--tags', 'leaf-a', '--subject', 'More')
        self.assertEqual(r.code, 0, r.err)  # a push that fails doesn't fail the commit
        self.assertIn('not pushed (', r.out)

    def test_publish_pr_runs_wiki_check(self):
        # wiki-check --fix before the pull request: fixes committed, an error in what the run changed refused (issue #233)
        self.nocheck.stop()
        self.pub('start', 'checked', '--title', 'T', '--prompt', 'p')
        index = helpers.read(self.root, 'sllmwiki/.SLLMWIKI_INDICES.md')
        self.write('sllmwiki/.SLLMWIKI_INDICES.md', index + '\nstale\n')  # generated: --fix rewrites it
        helpers.git(self.root, 'commit', '-qam', 'a stale index')
        r = self.pub('pr')
        self.assertEqual(r.code, 0, r.err)
        self.assertEqual(helpers.git(self.root, 'log', '-1', '--format=%s').stdout.strip(), '[sllmwiki][lint] wiki-check fixes')
        self.assertEqual(helpers.read(self.root, 'sllmwiki/.SLLMWIKI_INDICES.md'), index)
        self.write('sllmwiki/sources/stray.md', '# Stray\n')  # unrecorded: an error, in a file this run changed
        helpers.git(self.root, 'add', '-A')
        helpers.git(self.root, 'commit', '-qm', 'a stray source')
        r = self.pub('pr')
        self.assertEqual(r.code, 1)
        self.assertIn('wiki-check finds errors in what this run changed', r.err)
        self.assertIn('SOURCE_UNRECORDED sllmwiki/sources/stray.md', r.err)

    def test_an_error_the_run_didnt_make_doesnt_stop_it(self):
        self.nocheck.stop()
        self.write('sllmwiki/sources/old.md', '# Old\n')  # on the default branch already
        helpers.git(self.root, 'add', '-A')
        helpers.git(self.root, 'commit', '-qm', 'an old stray')
        helpers.git(self.root, 'push', '-q', 'origin', 'mainline')
        self.pub('start', 'other', '--title', 'T', '--prompt', 'p')
        r = self.pub('pr')
        self.assertEqual(r.code, 0, r.err)
        self.assertIn("1 error(s) in files this run didn't change, left for the owner", r.out)

    def other_run_merged(self, tag):
        """Another run, in its own clone, adds a tag and its page, and merges into origin's mainline."""
        clone = os.path.join(self.outside, 'other')
        helpers.git(self.outside, 'clone', '-q', self.origin, clone)
        self.assertEqual(helpers.run('manifest.py', ['--root', clone, 'add-tag', tag, '--parent', 'root-topic', '--description', f'The {tag}']).code, 0)
        helpers.git(clone, 'add', '-A')
        helpers.git(clone, 'commit', '-qm', f'add {tag}')
        helpers.git(clone, 'push', '-q', 'origin', 'mainline')
        return clone

    def test_parallel_runs_sync(self):
        # two runs at once (issue #226): the second, after the first merges, merges it in entry by entry
        self.nocheck.stop()
        self.pub('start', 'mine', '--title', 'T', '--prompt', 'p')
        self.assertEqual(helpers.run('manifest.py', ['--root', self.root, 'add-tag', 'mine', '--parent', 'root-topic',
                                                     '--description', 'The mine']).code, 0)
        self.assertEqual(self.pub('commit', 'tags', '--subject', 'Tags').code, 0)
        self.other_run_merged('theirs')
        r = self.pub('sync')
        self.assertEqual(r.code, 0, r.err)
        self.assertIn('merged origin/mainline into sllmwiki/mine', r.out)
        tags = helpers.read(self.root, 'sllmwiki/tags/tags.yaml')
        self.assertIn('\nmine:\n', tags)
        self.assertIn('\ntheirs:\n', tags)
        self.assertNotIn('<<<<<<<', tags + helpers.read(self.root, 'sllmwiki/.SLLMWIKI_INDICES.md'))
        self.assertEqual(helpers.run('wiki-check.py', ['--root', self.root]).code, 0)  # pages regenerated for both
        self.assertEqual(helpers.git(self.root, 'rev-parse', 'HEAD').stdout, helpers.git(self.origin, 'rev-parse', 'sllmwiki/mine').stdout)
        self.assertEqual(self.pub('sync').code, 0)  # up to date: nothing to do

    def test_sync_leaves_a_real_conflict(self):
        self.pub('start', 'mine', '--title', 'T', '--prompt', 'p')
        self.write('notes.md', 'mine\n')
        self.assertEqual(self.pub('commit', 'lint', '--subject', 'Notes').code, 0)
        clone = os.path.join(self.outside, 'other')
        helpers.git(self.outside, 'clone', '-q', self.origin, clone)
        helpers.write(clone, 'notes.md', 'theirs\n')
        helpers.git(clone, 'add', '-A')
        helpers.git(clone, 'commit', '-qm', 'notes')
        helpers.git(clone, 'push', '-q', 'origin', 'mainline')
        r = self.pub('sync')
        self.assertEqual(r.code, 1)
        self.assertIn('resolve the rest', r.err)
        self.assertIn('  notes.md', r.err)
        helpers.git(self.root, 'merge', '--abort')
        self.write('stray.md', 'x')
        self.assertIn('the working tree has changes', self.pub('sync').err)
        helpers.git(self.root, 'switch', '-q', 'mainline')
        self.assertIn("not on the run's branch", self.pub('sync').err)

    def test_a_run_beside_another_worktree(self):
        # mainline is checked out here; a second worktree starts its run from origin's mainline
        other = os.path.join(self.outside, 'second')
        helpers.git(self.root, 'worktree', 'add', '-q', '--detach', other)
        r = helpers.run('publish.py', ['--root', other, 'start', 'second', '--title', 'T', '--prompt', 'p'])
        self.assertEqual(r.code, 0, r.err)
        self.assertEqual(helpers.git(other, 'rev-parse', '--abbrev-ref', 'HEAD').stdout.strip(), 'sllmwiki/second')
        self.assertEqual(helpers.git(other, 'rev-parse', 'HEAD').stdout, helpers.git(self.root, 'rev-parse', 'origin/mainline').stdout)

    def test_one_call_records_commits_and_opens_the_pull_request(self):
        self.pub('start', 'one-call', '--title', 'T', '--prompt', 'p')
        r = self.pub('commit', 'tags', '--json', '{"title": "Tags", "checklist": ["Tags: a"]}')  # no new tag: nothing to commit
        self.assertEqual(r.code, 0, r.err)
        self.assertIn('nothing changed to commit; the summary is recorded', r.out)
        self.write('sllmwiki/sources/new.md', '# New\n')
        r = self.pub('commit', 'ingest', '--tags', 'leaf-a', '--json', '{"title": "Sources", "body": "Saved new."}', '--pr')
        self.assertEqual(r.code, 0, r.err)
        self.assertEqual(helpers.git(self.root, 'log', '-1', '--format=%s').stdout.strip(), '[sllmwiki][ingest][leaf-a] Sources')
        self.assertIn('posted https://github.com/o/r/pull/7', r.out)
        body = helpers.read(self.root, '.git/sllmwiki/runs/one-call/pr.md')
        self.assertIn('- [ ] Tags: a', body)
        self.assertIn('## Sources\n\nSaved new.', body)
        self.assertEqual(self.pub('commit', 'smes', '--json', '{not json').code, 1)

    def test_what_a_run_saved(self):
        publish = helpers.load_script('publish.py')
        self.assertEqual(publish.saved(self.root, 'no-such-branch'), [])
        self.pub('start', 'saved', '--title', 'Saved', '--prompt', 'p')
        gone = next(f for f in sorted(os.listdir(os.path.join(self.root, 'sllmwiki', 'sources'))) if f.endswith('.md'))
        os.remove(os.path.join(self.root, 'sllmwiki', 'sources', gone))  # a deleted source isn't one saved
        self.write('sllmwiki/sources/big.md', 'x' * 2500)
        self.write('sllmwiki/sources/notes.txt', 'not a source')
        helpers.git(self.root, 'add', '-A')
        helpers.git(self.root, 'commit', '-q', '-m', 'saved')
        self.assertEqual(publish.saved(self.root, 'mainline'), ['- Sources saved: 1, 2.5 KB'])

    def test_a_changed_obsidian_graph_alone_doesnt_stop_a_run(self):
        # a tracked graph.json that Obsidian rewrote is the first (and only) line of git status, " M sllmwiki/..."
        self.write('sllmwiki/.obsidian/graph.json', '{}')
        helpers.git(self.root, 'add', '-f', 'sllmwiki/.obsidian/graph.json')
        helpers.git(self.root, 'commit', '-q', '-m', 'the graph')
        helpers.git(self.root, 'push', '-q', 'origin', 'mainline')
        self.write('sllmwiki/.obsidian/graph.json', '{"moved": true}')
        r = self.pub('start', 'run', '--title', 't', '--prompt', 'p')
        self.assertEqual(r.code, 0, r.err)
        # nor does an init rerun commit it: a tracked graph.json that changed is Obsidian's layout, not init's
        self.write('sllmwiki/Config.toml', '[structural-llm-wiki-settings]\n')
        self.summary('init', title='Init', checklist=['Config'], body='Refreshed.')
        self.assertEqual(self.pub('commit', 'init', '--subject', 'Bring the wiki up to date').code, 0)
        self.assertEqual(helpers.git(self.root, 'show', '--name-only', '--format=').stdout.split(), ['sllmwiki/Config.toml'])
        self.assertIn('sllmwiki/.obsidian/graph.json', helpers.git(self.root, 'status', '--porcelain').stdout)  # left as it is

    def test_a_sandboxs_placeholders_neither_stop_a_run_nor_are_committed(self):
        # on Linux, Claude Code's sandbox puts empty files and folders over the config files it guards
        self.write('.bashrc', '')
        self.write('.claude/settings.local.json', '')
        os.makedirs(os.path.join(self.root, '.idea'))
        r = self.pub('start', 'run', '--title', 't', '--prompt', 'p')
        self.assertEqual(r.code, 0, r.err)
        self.write('sllmwiki/narratives/new.md', '# New\n')
        self.summary('narrative', title='New', checklist=['New'], body='Written.')
        self.assertEqual(self.pub('commit', 'narrative', '--subject', 'New').code, 0)
        self.assertEqual(helpers.git(self.root, 'show', '--name-only', '--format=').stdout.split(), ['sllmwiki/narratives/new.md'])

    def test_a_run_never_writes_git_config(self):
        # Claude Code's sandbox guards .git/config: a lock that exists makes every write to it fail
        os.makedirs(os.path.join(self.root, '.git', 'config.lock'))
        self.assertEqual(self.pub('start', 'run', '--title', 't', '--prompt', 'p').code, 0)
        self.write('sllmwiki/narratives/new.md', '# New\n')
        self.summary('narrative', title='New', checklist=['New'], body='Written.')
        r = self.pub('commit', 'narrative', '--subject', 'New')
        self.assertEqual(r.code, 0, r.err)
        self.assertIn('pushed sllmwiki/run', r.out)  # the commit's push writes no upstream either
        self.assertNotIn('not pushed', r.out)
        r = self.pub('pr')
        self.assertEqual(r.code, 0, r.err)
        self.assertEqual(helpers.git(self.root, 'rev-parse', 'origin/sllmwiki/run').stdout, helpers.git(self.root, 'rev-parse', 'HEAD').stdout)

    def test_a_diverged_default_branch_stops_the_run(self):
        helpers.git(self.root, 'commit', '-q', '--allow-empty', '-m', 'local only')
        r = self.pub('start', 'run', '--title', 't', '--prompt', 'p')
        self.assertEqual(r.code, 1)
        self.assertIn('has commits origin/mainline doesn\'t', r.err)

    def test_an_out_of_date_default_branch_is_brought_up_to_date(self):
        other = os.path.join(self.outside, 'other')
        helpers.git(self.outside, 'clone', '-q', self.origin, other)
        helpers.git(other, 'commit', '-q', '--allow-empty', '-m', 'from a teammate')
        helpers.git(other, 'push', '-q', 'origin', 'mainline')
        before = helpers.git(self.root, 'rev-parse', '--short=7', 'mainline').stdout.strip()
        r = self.pub('start', 'run', '--title', 't', '--prompt', 'p')
        self.assertEqual(r.code, 0, r.err)
        self.assertEqual(helpers.git(self.root, 'log', '-1', '--format=%s').stdout.strip(), 'from a teammate')
        self.assertIn(f'brought your mainline up to origin/mainline: it was behind, at {before}', r.out)  # said, not silent
        helpers.git(self.root, 'switch', '-q', 'mainline')
        self.assertNotIn('brought your', self.pub('start', 'again', '--title', 't', '--prompt', 'p').out)  # up to date: nothing to say

    def test_commit_refusals(self):
        self.assertIn('no run in progress', self.pub('commit', 'lint', '--tags', 'a', '--subject', 's').err)
        self.pub('start', 'run', '--title', 't', '--prompt', 'p')
        self.assertIn('nothing to commit', self.pub('commit', 'lint', '--tags', 'a', '--subject', 's').err)
        helpers.git(self.root, 'switch', '-q', 'mainline')
        self.assertIn('not on the run\'s branch', self.pub('commit', 'lint', '--tags', 'a', '--subject', 's').err)
        self.assertIn('on sllmwiki/run; review: not posted yet', self.pub('resume', 'run').out)
        self.assertIn('no run branch', self.pub('resume', 'other').err)

    def test_summary_refusals(self):
        self.pub('start', 'run', '--title', 't', '--prompt', 'p')
        self.assertIn('at least a "title"', self.pub('summary', 'tags', '--json', '[]').err)
        self.assertIn('"checklist" is a list', self.summary('tags', title='t', checklist='x').err)
        self.assertIn('can\'t read the summary', self.pub('summary', 'tags', '--json', '{').err)
        self.assertIn('can\'t read the summary', self.pub('summary', 'tags', '--file', '/nope.json').err)
        path = helpers.write(self.outside, 's.json', json.dumps({'title': 'Tags'}))
        self.assertEqual(self.pub('summary', 'tags', '--file', path).code, 0)

    def test_checks_before_posting_unless_ci_runs_them(self):
        # nothing else runs them on this review: publish pr runs sllmwiki ci on what the run changed (issue #252)
        self.noci.stop()
        self.pub('start', 'run', '--title', 'T', '--prompt', 'p')
        self.write('sllmwiki/narratives/broken.md', 'No title, no template.\n')
        self.assertEqual(self.pub('commit', 'narrative', '--subject', 'Broken').code, 0)
        r = self.pub('pr')
        self.assertEqual(r.code, 1)
        self.assertIn('the checks fail on what this run changed', r.err)
        self.assertIn('## narrative-format', r.err)
        self.assertFalse(os.path.exists(self.log) and 'pr create' in open(self.log).read())  # nothing posted
        command = f'{os.path.join(self.bin, "gh")} pr create --base {{base}} --head {{branch}} --title {{title}} --body-file {{body}}'
        self.write('sllmwiki/Config.toml', helpers.read(self.root, 'sllmwiki/Config.toml') + 'checks = "auto"\n')
        self.assertIn(command, helpers.read(self.root, 'sllmwiki/Config.toml'))
        self.pub('commit', 'init', '--subject', 'CI runs the checks')
        r = self.pub('pr')  # the wiki's CI checks every review: posted, for CI to report
        self.assertEqual(r.code, 0, r.err)
        self.assertIn('posted https://github.com/o/r/pull/7', r.out)

    def test_a_review_it_cant_post_is_handed_off(self):
        # a run doesn't pause: it pushes, says why the review wasn't posted, and how to post it by hand
        self.pub('start', 'run', '--title', 'T', '--prompt', 'p')
        for command, why in (('', "this wiki hasn't said how reviews are posted"), ('/nope/review-tool create', 'review-tool'),
                             ('false', 'false failed: no output')):
            self.publish_with(command, commit=True)
            r = self.pub('pr')
            self.assertEqual(r.code, 0, r.err)
            self.assertIn('pushed sllmwiki/run\nthe review wasn\'t posted: ', r.out)
            self.assertIn(why, r.out)
            self.assertIn('sllmwiki/run onto mainline, titled "T"', r.out)
            self.assertIn('Then record it: sllmwiki publish pr --link <its link>', r.out)
            self.assertIn('rerun /sllmwiki:init', r.out)
        self.assertEqual(self.pub('pr', '--link', 'https://reviews.example/r/3').out, 'recorded the review https://reviews.example/r/3\n')
        self.assertIn('the review https://reviews.example/r/3 shows the new commits', self.pub('pr').out)  # never posted twice
        helpers.git(self.root, 'remote', 'remove', 'origin')
        self.assertIn('no remote: the commits stay on sllmwiki/run', self.pub('pr').out)

    def test_placeholders_go_in_as_one_argument_each(self):
        self.pub('start', 'run', '--title', 'Why; rm -rf x', '--prompt', 'p')  # a title is never a command
        self.pub('pr')
        with open(self.log) as f:
            self.assertIn('--title Why; rm -rf x --body-file', f.read())

    def test_reviews_off(self):
        # the owner turned reviews off: nothing posted; the description, its checklist unticked, in the last commit
        self.publish_with('', enabled=False)
        helpers.git(self.root, 'commit', '-qam', 'reviews off')
        helpers.git(self.root, 'push', '-q', 'origin', 'mainline')
        self.pub('start', 'run', '--title', 'T', '--prompt', 'p')
        self.summary('ingest', title='Sources', checklist=['Sources: each one you\'d trust'], body='Saved.')
        r = self.pub('pr')
        self.assertIn('reviews are off: the description, its checklist unticked, is in commit', r.out)
        self.assertNotIn('posted', r.out)
        msg = helpers.git(self.root, 'log', '-1', '--format=%B').stdout
        self.assertTrue(msg.startswith('[sllmwiki] T\n\n## Review checklist\n'))
        self.assertIn("- [ ] Sources: each one you'd trust\n", msg)
        self.assertEqual(helpers.git(self.root, 'rev-parse', 'HEAD').stdout, helpers.git(self.origin, 'rev-parse', 'sllmwiki/run').stdout)
        self.assertFalse(os.path.exists(self.log) and 'pr create' in open(self.log).read())

    def test_not_a_repository_and_no_remote_start(self):
        plain = tempfile.mkdtemp(prefix='plain-')
        try:
            self.assertIn('isn\'t a git repository', helpers.run('publish.py', ['--root', plain, 'status']).err)
        finally:
            shutil.rmtree(plain)
        helpers.git(self.root, 'remote', 'remove', 'origin')
        self.assertEqual(self.pub('start', 'local', '--title', 't', '--prompt', 'p').out, 'started sllmwiki/local from mainline\n')

    def test_default_branch_without_origin_head(self):
        helpers.git(self.root, 'remote', 'set-head', 'origin', '-d')
        self.assertEqual(self.pub('start', 'run', '--title', 't', '--prompt', 'p').out, 'started sllmwiki/run from origin/mainline\n')

    def test_a_run_started_elsewhere_is_rebuilt_from_its_commits(self):
        # resume needs no review system: each commit carries its step's report, checklist and decisions, and the review's link
        self.pub('start', 'alpha-retries', '--title', 'How do alpha systems retry?', '--prompt', 'Build alpha.\n\nShort.')
        self.write('sllmwiki/narratives/a.md', '# A?\n')
        self.summary('narrative', title='Why A?', checklist=['Why A?: answers it'], decisions=['Keep A?'], body='Wrote A.')
        self.pub('commit', 'narrative', '--tags', 'leaf-a', '--subject', 'Why A?')
        self.pub('pr')
        self.write('sllmwiki/narratives/b.md', '# B?\n')
        self.summary('narrative', title='Why B?', body='Wrote B.')
        self.pub('commit', 'narrative', '--tags', 'leaf-a', '--subject', 'Why B?', '--pr')  # after posting: carries the link
        clone = os.path.join(self.outside, 'clone')  # another clone, with no state
        helpers.git(self.outside, 'clone', '-q', self.origin, clone)
        helpers.git(clone, 'remote', 'set-head', 'origin', 'mainline')
        r = helpers.run('publish.py', ['--root', clone, 'resume', 'alpha-retries'])
        self.assertEqual(r.out, "on sllmwiki/alpha-retries (its state rebuilt from the branch's commits); "
                                'review: https://github.com/o/r/pull/7\n')
        with open(os.path.join(clone, '.git', 'sllmwiki', 'runs', 'alpha-retries', 'summaries', 'narrative.why-a.json'), encoding='utf-8') as f:
            first = json.load(f)
        self.assertEqual((first['checklist'], first['decisions'], first['body']), (['Why A?: answers it'], ['Keep A?'], 'Wrote A.'))
        helpers.write(clone, 'sllmwiki/narratives/a.md', '# A, again?\n')
        helpers.run('publish.py', ['--root', clone, 'summary', 'narrative', '--json',
                                   json.dumps({'title': 'Why A?', 'checklist': ['A again'], 'body': 'Rewrote A.'})])
        helpers.run('publish.py', ['--root', clone, 'commit', 'narrative', '--tags', 'leaf-a', '--subject', 'Why A?'])
        self.assertIn('Prompt:\n> Build alpha.\n>\n> Short.\n', helpers.git(clone, 'log', '-1', '--format=%B').stdout)
        self.assertIn('the review https://github.com/o/r/pull/7 shows the new commits', helpers.run('publish.py', ['--root', clone, 'pr']).out)
        with open(os.path.join(clone, '.git', 'sllmwiki', 'runs', 'alpha-retries', 'pr.md'), encoding='utf-8') as f:
            rebuilt = f.read()
        self.assertEqual((rebuilt.count('## Why A?'), rebuilt.count('Wrote A.'), rebuilt.count('Rewrote A.'), rebuilt.count('Wrote B.')),
                         (1, 0, 1, 1))
        self.assertIn('- [ ] A again\n', rebuilt)  # the rework's checklist replaces the first
        self.assertNotIn('Keep A?', rebuilt)  # the rework re-decides A: its summary, decisions included, replaces the first
        self.assertIn('## Prompt\n\n> Build alpha.\n>\n> Short.\n', rebuilt)

    def test_from_commits_skips_what_isnt_a_runs(self):
        mod = helpers.load_script('publish.py')
        link, found = mod.from_commits(["Merge branch 'mainline' into sllmwiki/x\n\nReview: https://r/1\n",
                                        '[sllmwiki][lint] wiki-check fixes\n\nPrompt:\n> p\n',
                                        '[sllmwiki][tags][a] Tags\n\nChecklist:\n- [x] Q: a\n\nPrompt:\n> p\n'])
        self.assertEqual(link, 'https://r/1')  # a link anywhere counts
        self.assertEqual(found, [('tags', {'title': 'Tags', 'body': '', 'checklist': ['Q: a'], 'decisions': []})])  # nothing to rebuild from the others

    def test_a_rebuilt_run_without_a_review(self):
        self.pub('start', 'alpha-retries', '--title', 't', '--prompt', 'p')
        self.write('sllmwiki/narratives/a.md', '# A?\n')
        self.summary('narrative', title='Why A?', body='Wrote A.')
        self.pub('commit', 'narrative', '--tags', 'leaf-a', '--subject', 'Why A?')
        shutil.rmtree(os.path.join(self.root, '.git', 'sllmwiki'))
        helpers.git(self.root, 'switch', '-q', 'mainline')
        self.assertIn('(its state rebuilt', self.pub('resume', 'alpha-retries').out)
        state = json.loads(self.read_state('run.json'))
        self.assertEqual((state['title'], state['prompt'], state['pr']), ('Why A?', 'p', None))
        r = self.pub('pr')  # its commits don't show whether a review was posted: never post a second one
        self.assertIn("rebuilt from its commits, which don't show whether its review was posted", r.out)
        self.assertFalse(os.path.exists(self.log) and 'pr create' in open(self.log).read())
        self.assertIn('no run branch sllmwiki/nope', self.pub('resume', 'nope').err)


if __name__ == '__main__':
    unittest.main()
