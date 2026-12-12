"""release: a release of the wiki, with its book attached (docs/book_design.md §2.2, §6.7), on any host
(docs/any_git_host_design.md).

  sllmwiki release plan [--anyway]
      Fetches, then plans releasing the default branch as the remote has it:
      its head commit is what gets released. Runs sllmwiki ci on that commit,
      in a throwaway worktree, unless Config.toml's checks is "auto" (the
      wiki's CI checks every review); refuses when a check fails (--anyway
      releases regardless, and the notes say what was failing). Picks the
      version, the date (vYYYY.MM.DD, then .2 for a second release that day),
      from the repository's tags, and drafts the notes from what changed since
      the last release tag: narratives added, updated and removed, new sources,
      open questions, and the book's formats (Config.toml's
      [structural-llm-wiki-release]), in the wiki's language. Writes the plan
      and the notes to .git/sllmwiki/release/ (plan.json, notes.md): review the
      notes, and edit them if they need it.
  sllmwiki release create [--notes FILE] [--link URL]
      Tags the planned commit with the version and pushes the tag, then runs
      Config.toml's [structural-llm-wiki-release] create command ({version},
      {commit}, {title} and {notes}, the notes' file, filled in; run as a list,
      never through a shell) and prints the link it prints. The wiki's CI
      builds the book from there. Without a create command, or when it fails,
      it says so and how to create the release by hand; --link URL records one
      made by hand.

Options: --json, --root <wiki>.
Exit code: 0, 1 refused or failed (the reason is printed), 2 usage error.
"""

import argparse
import json
import os
import shlex
import shutil
import subprocess
import tempfile

from sllmwiki.commands import ci
from sllmwiki.lib import config, language, release
from sllmwiki.lib.gitrepo import default_branch, git, has_remote
from sllmwiki.lib.layout import Cli
from sllmwiki.lib.util import dumps, write_text

cli = Cli('sllmwiki release', 'usage: sllmwiki release plan [--anyway] | create [--notes FILE] [--link URL]; see --help')


def state(root):
    return os.path.join(git(root, 'rev-parse', '--absolute-git-dir') or os.path.join(root, '.git'), 'sllmwiki', 'release')


def load_plan(root):
    path = os.path.join(state(root), 'plan.json')
    if not os.path.isfile(path):
        cli.fail('no release is planned: run sllmwiki release plan first')
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def save_plan(root, p):
    write_text(os.path.join(state(root), 'plan.json'), dumps(p) + '\n')


def check(root, commit):
    """('passing'|'failing'|'ci', [the checks that failed]): sllmwiki ci on commit, in a throwaway worktree, so
    the checkout here isn't touched; 'ci' when the wiki's CI checks every review (checks = "auto")."""
    if config.get(root).review['checks'] == 'auto':
        return 'ci', []
    tmp = tempfile.mkdtemp(prefix='sllmwiki-release-')
    where = os.path.join(tmp, 'wiki')
    try:
        if subprocess.run(['git', 'worktree', 'add', '--quiet', '--detach', where, commit], cwd=root,
                          capture_output=True).returncode:
            cli.fail(f'can\'t check out {commit[:7]} to check it')
        failed = [name for name, passed, _ in ci.checks(where) if not passed]
    finally:
        subprocess.run(['git', 'worktree', 'remove', '--force', where], cwd=root, capture_output=True)
        shutil.rmtree(tmp, ignore_errors=True)
    return ('failing', failed) if failed else ('passing', [])


def plan(root, anyway):
    branch = default_branch(root)
    git(root, 'fetch', '--quiet', '--tags', 'origin')
    commit = git(root, 'rev-parse', f'origin/{branch}')
    if not commit:
        cli.fail(f'origin/{branch} isn\'t there to release: push the default branch first')
    checks, names = check(root, commit)
    if checks == 'failing' and not anyway:
        cli.fail(f'{branch}\'s checks fail: {", ".join(names)} (sllmwiki ci). Fix them, or release anyway with --anyway')
    tags = git(root, 'tag', '--list').split()
    previous = release.previous(tags)
    cfg = config.get(root)
    found = release.changes(root, previous, commit)
    pack = language.pack(cfg.settings['language']) or language.ENGLISH
    out = {'version': release.version(set(tags)), 'commit': commit, 'branch': branch, 'previous': previous,
           'checks': checks, 'failing': names, 'formats': cfg.book_formats(), 'changes': found}
    text = release.notes(found, previous, out['formats'], pack, out['failing'])
    save_plan(root, out)
    write_text(os.path.join(state(root), 'notes.md'), text)
    out['notes'] = os.path.join(state(root), 'notes.md')
    return out, text


def handoff(p, notes, why):
    print(f'the release wasn\'t created: {why}.\n'
          f'Create it with the wiki\'s host: the tag {p["version"]} (pushed), titled "{p["title"]}", its notes in {notes}. '
          f'Then record it: sllmwiki release create --link <its link>.\n'
          f'To create the next ones, rerun /sllmwiki:init, which asks how releases are created '
          f'(Config.toml\'s [{config.RELEASE}] create).')


def create(root, notes_file, link=None):
    """Tag the planned commit and push the tag, then create the release with the wiki's create command, or hand off."""
    p = load_plan(root)
    if link:
        p['url'] = link
        save_plan(root, p)
        print(f'recorded the release {link}')
        return p
    notes = notes_file or os.path.join(state(root), 'notes.md')
    if not os.path.isfile(notes):
        cli.fail(f'no notes at {notes}')
    cfg = config.get(root)
    p['title'] = f'{cfg.release["title"] or os.path.basename(root)} {p["version"]}'  # the book's title, as on its cover
    have = git(root, 'rev-parse', '--verify', '--quiet', f'refs/tags/{p["version"]}^{{commit}}')
    if have and have != p['commit']:
        cli.fail(f'the tag {p["version"]} is on another commit; plan the release again')
    if not have:
        git(root, 'tag', p['version'], p['commit'])
    if has_remote(root):
        git(root, 'push', '--quiet', 'origin', f'refs/tags/{p["version"]}')
    save_plan(root, p)
    template = cfg.release['create']
    if not template.strip():
        handoff(p, notes, 'this wiki hasn\'t said how releases are created')
        return p
    fill = {'{version}': p['version'], '{commit}': p['commit'], '{title}': p['title'], '{notes}': notes}
    argv = []
    for arg in shlex.split(template):  # a list, never a shell: notes and titles can't run anything
        for key, value in fill.items():
            arg = arg.replace(key, value)
        argv.append(arg)
    try:
        r = subprocess.run(argv, cwd=root, capture_output=True, text=True)
    except OSError as e:
        handoff(p, notes, f'{argv[0]} couldn\'t run ({e})')
        return p
    said = [line.strip() for line in r.stdout.splitlines() if line.strip()]
    if r.returncode or not said:
        handoff(p, notes, f'{argv[0]} failed: {(r.stderr or r.stdout).strip() or "no output"}')
        return p
    p['url'] = said[-1]
    save_plan(root, p)
    print(f'created {p["url"]}')
    return p


def main(argv):
    p = argparse.ArgumentParser(prog='sllmwiki release', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('command', choices=['plan', 'create'])
    p.add_argument('--anyway', action='store_true')
    p.add_argument('--notes')
    p.add_argument('--link')
    p.add_argument('--json', action='store_true')
    p.add_argument('--root')
    args = p.parse_args(argv)
    root = cli.wiki(args.root)
    if not has_remote(root):
        cli.fail('the wiki has no remote (origin): a release is a tag others can see, so push the wiki first')
    if args.command == 'plan':
        out, text = plan(root, args.anyway)
        if args.json:
            print(dumps(out))
        else:
            print(f'Releasing {out["version"]} from {out["branch"]} ({out["commit"][:7]}); checks: {out["checks"]}'
                  + (f' (failing: {", ".join(out["failing"])})' if out['failing'] else ''))
            print(f'Notes, to review: {out["notes"]}\n\n{text}')
        return 0
    out = create(root, args.notes, args.link)
    if args.json:
        print(dumps(out))
    return 0
