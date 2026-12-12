"""ci: the checks a wiki's CI runs, in one command, on any CI or none (docs/any_git_host_design.md, issue #252).

  sllmwiki ci [--base REF] [--changed] [--visibility public|private] [--vendor DIR] [--root <wiki>]

Runs each check in turn, every one even after one fails, so one run reports
every problem:
  - wiki-check: the manifests, tags, pins, source policy and generated pages,
    and markdownlint when Node is installed (it downloads only in CI or with
    the user's agreement: util.may_download);
  - narrative-format: every narrative against its template, or with --changed
    only those changed since --base (default: the default branch), so a wiki's
    older problems don't stop a run;
  - book parse, with --vendor (the release-book action's vendored mermaid.js
    and MathJax) and Chrome: each diagram and formula a change brings parses
    as GitHub draws it.
--visibility stands for the repository's answer, as CI knows it.

A wiki's CI calls this, and so does sllmwiki publish pr before posting a review
(--changed) unless Config.toml's checks says CI runs them on every review
("auto"), so the checks are one set everywhere.

Exit code: 0 all passed, 1 a check failed, 2 on a usage error.
"""

import argparse
import os

from sllmwiki.commands import book, narrative_format, wiki_check
from sllmwiki.lib import gitrepo, layout
from sllmwiki.lib.layout import Cli
from sllmwiki.lib.util import run_main

cli = Cli('sllmwiki ci', 'usage: sllmwiki ci [--base REF] [--changed] [--visibility public|private] [--vendor DIR]')


def changed_narratives(root, base):
    """The narratives the branch changed since base, as paths; [] without git history to compare with."""
    out = gitrepo.git(root, 'diff', '--name-only', '--diff-filter=AM', f'{base}...HEAD', '--', f'{layout.NARRATIVES}/*.md')
    return [os.path.join(root, rel) for rel in out.split('\n')
            if rel and os.path.dirname(rel) == layout.NARRATIVES and os.path.isfile(os.path.join(root, rel))]


def checks(root, base=None, changed=False, visibility=None, vendor=None, wiki=True):
    """[(name, passed, output)] for each check run; wiki=False leaves wiki-check to a caller that ran it already."""
    base = base or gitrepo.base_ref(root)
    out = []
    if wiki:
        code, text = run_main(wiki_check, ['--root', root] + (['--visibility', visibility] if visibility else []))
        out.append(('wiki-check', code == 0, text))
    files = changed_narratives(root, base) if changed else []
    if not changed or files:
        code, text = run_main(narrative_format, ['--root', root, *files])
        out.append(('narrative-format', code == 0, text))
    if vendor:
        code, text = run_main(book, ['parse', '--root', root, '--vendor', vendor] + (['--base', base] if base else []))
        out.append(('book parse', code == 0, text))
    return out


def main(argv):
    p = argparse.ArgumentParser(prog='sllmwiki ci', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--base')
    p.add_argument('--changed', action='store_true')
    p.add_argument('--visibility', choices=['public', 'private'])
    p.add_argument('--vendor')
    p.add_argument('--root')
    args = p.parse_args(argv)
    root = cli.wiki(args.root)
    found = checks(root, args.base, args.changed, args.visibility, args.vendor)
    for name, passed, text in found:
        print(f'## {name}: {"passed" if passed else "FAILED"}\n\n{text}\n')
    failed = [name for name, passed, _ in found if not passed]
    print(f'ci: {len(found) - len(failed)} of {len(found)} passed' + (f'; failed: {", ".join(failed)}' if failed else ''))
    return 1 if failed else 0
