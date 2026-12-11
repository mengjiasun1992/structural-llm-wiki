"""publish: a run's branch, commits and one pull request (design doc §5.2-§5.3).

  sllmwiki publish start <slug> --title TEXT --prompt TEXT
      Checks the working tree is clean (Obsidian's settings aside), brings the
      default branch up to date and stops if it has diverged from the remote's,
      then starts the run's branch, sllmwiki/<slug>, from it.
  sllmwiki publish summary <step> --json '{"title": ..., "checklist": [...], "decisions": [...], "body": "..."}'
      Records a step's summary: its review checklist items, the decisions it
      leaves to the owner, and its report. (Or --file SUMMARY.json.) A
      narrative's is one per question and a lint's one per scope, by title; the others, one per step.
      A step's table is built from the run's records and the field it takes, appended to the body
      (lib/summarytables.py): ingest "sources": {"<slug>": "<why>"}; smes "smes": {"<tag>":
      {"<person>": "<question>"}}; tags "questions": [{"question", "primary", "supporting"}];
      lint "aims": [{"narrative", "axis", "grade", "evidence"}] and "findings": [{"severity":
      "H|M|L", "narrative", "line", "finding", "fixed": true|false}], numbered H1, M1, L1 …, each
      not fixed added to the decisions.
  sllmwiki publish commit <action> [--tags a,b] [--subject TEXT] [--json JSON | --file F] [--pr]
      (the subject defaults to the title of the step's summary; --json/--file records
      that summary first, as publish summary does; --pr then runs publish pr)
      Commits everything the run changed with the message
      [sllmwiki][<action>][<tags>] <subject>, the step's report, the
      request that started the run, verbatim, in a Prompt: block, and, once
      the pull request is open, its link (GitHub's squash merge adds (#N)
      to the subject for the commits before it). Then it pushes the branch,
      when there's a remote, so a run that stops midway keeps its commits;
      only publish pr (or --pr) opens the pull request.
  sllmwiki publish pr
      First runs sllmwiki wiki-check --fix, commits what it fixed as
      "wiki-check fixes", and refuses while an error remains in a file the
      run's branch changed (an error elsewhere is listed, not this run's to
      fix) (issue #233). Then pushes the branch and opens its pull request, or updates it, with a
      description built from the summaries: the review checklist first, then
      the decisions, then each step's report, then what the run cost: its
      time, and its turns and tokens from the session's transcript (--cost USD
      adds dollars, when the caller knows them). Without gh, prints the link
      to open it; without a remote, keeps the commits on the branch.
  sllmwiki publish sync
      Brings the run's branch up to date once another run merged first: merges
      the default branch in, tags.yaml and the manifests entry by entry (each
      entry one side changed takes that side's), the index and tag pages
      regenerated, and pushes it. A conflict anywhere else, or an entry both
      sides changed differently, is listed for you to resolve (issue #226).
  sllmwiki publish resume <slug>
      Back to a run's branch, to rework it: any run started here, or one whose
      state is elsewhere (another clone, or cleared), rebuilt from its branch
      and pull request: the prompt from its commits, the title, checklist,
      decisions and step reports from the pull request's description. A
      reworked step's summary replaces the section with its title.
  sllmwiki publish status            the run, its summaries and its pull request

A run never merges its pull request: the owner does. Each run's state lives in
.git/sllmwiki/runs/<slug>/, never committed. Options: --root <wiki>.
Exit code: 0, 1 refused or failed (the reason is printed), 2 usage error.
"""

import argparse
import json
import os
import re
import shutil
import subprocess

from sllmwiki.commands import wiki_check
from sllmwiki.lib import layout, narrativecheck, runstats, schema, summarytables, templates, wikiindex, yamlmerge
from sllmwiki.lib.gitrepo import default_branch, has_remote
from sllmwiki.lib.layout import Cli
from sllmwiki.lib.policy import github_repo
from sllmwiki.lib.util import comma_list, dumps, placeholder, quote, read_text, write_text

cli = Cli('sllmwiki publish', 'usage: sllmwiki publish start|summary|commit|pr|sync|resume|status ...; see --help')
ACTIONS = ('init', 'template', 'tags', 'ingest', 'smes', 'narrative', 'lint')
STEP_ORDER = ACTIONS[1:]  # init is a run of its own
IGNORED = ('sllmwiki/.obsidian/',)  # Obsidian rewrites its settings whenever the graph moves; only an init commit takes graph.json


def git(root, *args, check=True):
    p = subprocess.run(['git', *args], cwd=root, capture_output=True, text=True)
    if check and p.returncode:
        cli.fail(f'git {" ".join(args)}: {(p.stderr or p.stdout).strip()}')
    return p.stdout.strip()


def state_dir(root):
    return os.path.join(root, git(root, 'rev-parse', '--git-dir'), 'sllmwiki')


def current(root):
    """The current run's slug."""
    base = state_dir(root)
    if not os.path.isfile(os.path.join(base, 'current')):
        cli.fail('no run in progress here; start one with sllmwiki publish start')
    return read_text(os.path.join(base, 'current')).strip()


def run_dir(root, slug=None):
    """A run's folder: its run.json, summaries and pr.md; the current run's without a slug."""
    return os.path.join(state_dir(root), 'runs', slug or current(root))


def load_state(root):
    path = os.path.join(run_dir(root), 'run.json')
    if not os.path.isfile(path):
        cli.fail('no run in progress here; start one with sllmwiki publish start')
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def save_state(root, state):
    """Save the run's state and make it the current run."""
    os.makedirs(os.path.join(run_dir(root, state['slug']), 'summaries'), exist_ok=True)
    write_text(os.path.join(run_dir(root, state['slug']), 'run.json'), dumps(state))
    write_text(os.path.join(state_dir(root), 'current'), state['slug'])


def _status(root):
    """(changed lines a run cares about, untracked placeholders a sandbox left): one git status."""
    # not git(), which strips the output: the first line's leading space is part of its status ("XY path")
    lines = [line for line in subprocess.run(['git', 'status', '--porcelain'], cwd=root, capture_output=True, text=True).stdout.split('\n')
             if line.strip()]
    left = [line for line in lines if line.startswith('?? ') and placeholder(os.path.join(root, line[3:]))]
    changed = [line for line in lines if line not in left and not any(line[3:].startswith(p) for p in IGNORED)]
    return changed, [line[3:].rstrip('/') for line in left]


def dirty(root):
    return _status(root)[0]


def placeholders(root):
    """The untracked placeholders a sandbox left (util.placeholder), which a run never commits."""
    return _status(root)[1]


def gh_available():
    try:
        return subprocess.run(['gh', 'auth', 'status'], capture_output=True, text=True).returncode == 0
    except OSError:
        return False


def start(root, slug, title, prompt):
    if not schema.SLUG.match(slug):
        cli.usage('the run\'s slug is kebab-case, such as gateway-routing')
    changes = dirty(root)
    if changes:
        cli.fail('the working tree has changes; commit or stash them first:\n' + '\n'.join(changes))
    base = default_branch(root)
    branch = f'sllmwiki/{slug}'
    if git(root, 'rev-parse', '--verify', '--quiet', f'refs/heads/{branch}', check=False):
        cli.fail(f'{branch} exists; continue it with sllmwiki publish resume {slug}, or pick another slug')
    if has_remote(root):
        git(root, 'fetch', '--quiet', 'origin', base)
        local = git(root, 'rev-parse', '--verify', '--quiet', f'refs/heads/{base}', check=False)
        behind = subprocess.run(['git', 'merge-base', '--is-ancestor', base, f'origin/{base}'], cwd=root).returncode == 0
        if local and not behind:
            cli.fail(f'your {base} has commits origin/{base} doesn\'t; sort that out first (a clone made before a rename?)')
        # never write .git/config (no upstream tracking, no push -u): Claude Code's sandbox guards it
        if elsewhere(root, base):  # another worktree has it checked out: a run in parallel starts from the remote's
            git(root, 'switch', '--quiet', '--no-track', '-c', branch, f'origin/{base}')
        else:
            git(root, 'switch', '--quiet', '--no-track', '-C', base, f'origin/{base}')
            if local and local != git(root, 'rev-parse', base):  # behind the remote, as checked above: nothing lost
                print(f'brought your {base} up to origin/{base}: it was behind, at {local[:7]}')
            git(root, 'switch', '--quiet', '-c', branch, base)
    else:
        git(root, 'switch', '--quiet', '-c', branch, base)
    shutil.rmtree(run_dir(root, slug), ignore_errors=True)  # an earlier run's under this name, never this one's
    save_state(root, {'slug': slug, 'branch': branch, 'base': base, 'title': title, 'prompt': prompt, 'pr': None,
                      'started': runstats.now().isoformat()})
    print(f'started {branch} from {"origin/" if has_remote(root) else ""}{base}')


def elsewhere(root, branch):
    """Whether another worktree of this repository has branch checked out, so it can't be switched to here."""
    here = os.path.realpath(root)
    path = None
    for line in git(root, 'worktree', 'list', '--porcelain', check=False).split('\n'):
        if line.startswith('worktree '):
            path = os.path.realpath(line[9:])
        elif line == f'branch refs/heads/{branch}' and path != here:
            return True
    return False


MERGED = (layout.TAGS, layout.SOURCES_MANIFEST, layout.NARRATIVES_MANIFEST)


def generated(rel):
    """Whether rel is a page the wiki generates (the index, a tag page), so a conflict in it is regenerated."""
    return rel == layout.INDEX or (rel.startswith(layout.TAGS_DIR + '/') and rel.endswith('.md'))


def sync(root):
    """Merge the default branch into the run's branch, as another run merged first: the manifests and tags.yaml
    merged entry by entry, the generated pages regenerated, anything else left for the agent."""
    state = load_state(root)
    if git(root, 'rev-parse', '--abbrev-ref', 'HEAD') != state['branch']:
        cli.fail(f'not on the run\'s branch {state["branch"]}; sllmwiki publish resume {state["slug"]}')
    if dirty(root):
        cli.fail('the working tree has changes; commit them first (sllmwiki publish commit)')
    target = state['base']
    if has_remote(root):
        git(root, 'fetch', '--quiet', 'origin', target)
        target = f'origin/{target}'
    p = subprocess.run(['git', 'merge', '--no-edit', '--quiet', target], cwd=root, capture_output=True, text=True)
    left = []
    if p.returncode:
        conflicted = git(root, 'diff', '--name-only', '--diff-filter=U', check=False).split('\n')
        if not any(conflicted):
            cli.fail(f'git merge: {(p.stderr or p.stdout).strip()}')
        for rel in filter(None, conflicted):
            if rel in MERGED:
                side = {n: git(root, 'show', f':{n}:{rel}', check=False) + '\n' for n in (1, 2, 3)}
                text, clash = yamlmerge.merge(side[1], side[2], side[3])
                write_text(os.path.join(root, rel), text)
                left += [f'{rel}: {k}, changed on both sides' for k in clash]
                if not clash:
                    git(root, 'add', '--', rel)
            elif generated(rel):
                git(root, 'checkout', '--theirs', '--', rel)
                git(root, 'add', '--', rel)
            else:
                left.append(rel)
    if left:
        cli.fail('merged what the wiki can; resolve the rest, git add it, then git commit --no-edit and '
                 'sllmwiki publish sync again:\n' + '\n'.join(f'  {x}' for x in left))
    wikiindex.sync(root, write=True)  # each side's pages knew only its own tags and narratives
    git(root, 'add', '-A', '--', '.', *[f':(exclude){x}' for x in (*IGNORED, *placeholders(root))])
    if p.returncode or git(root, 'diff', '--cached', '--name-only'):
        p = subprocess.run(['git', 'commit', '--quiet', '--no-edit'] if p.returncode else
                           ['git', 'commit', '--quiet', '-m', 'Regenerate the pages after merging ' + target], cwd=root, capture_output=True, text=True)
        if p.returncode:
            cli.fail(f'git commit: {(p.stderr or p.stdout).strip()}')
    print(f'merged {target} into {state["branch"]}')
    if has_remote(root):
        git(root, 'push', '--quiet', 'origin', state['branch'])
        print(f'pushed {state["branch"]}')


def record_summary(root, step, data):
    state = load_state(root)
    if not isinstance(data, dict) or not isinstance(data.get('title'), str):
        cli.fail('a summary is a JSON object with at least a "title"')
    for key in ('checklist', 'decisions'):
        if not isinstance(data.get(key, []), list):
            cli.fail(f'"{key}" is a list of strings')
    try:
        data = summarytables.build(root, step, data)
    except summarytables.SummaryError as e:
        cli.fail(f'the {step} summary: {e}')
    # One summary per step, except narrative and lint: one per title (a narrative's
    # question, a lint's scope), so each keeps its own section and commit; recording
    # a title again replaces it.
    name = f'{step}.{re.sub(r"[^a-z0-9]+", "-", data["title"].lower()).strip("-")[:80]}' if step in ('narrative', 'lint') else step
    state['recorded'] = state.get('recorded', 0) + 1
    save_state(root, state)
    data = dict(data, recorded=state['recorded'])
    write_text(os.path.join(run_dir(root, state['slug']), 'summaries', f'{name}.json'), dumps(data))
    print(f'recorded the {step} summary "{data["title"]}" for {state["branch"]}')


def summaries(root):
    folder = os.path.join(run_dir(root), 'summaries')
    found = {}
    for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        if name.endswith('.json'):
            with open(os.path.join(folder, name), encoding='utf-8') as f:
                found[name[:-5]] = json.load(f)
    order = dict({s: i for i, s in enumerate(STEP_ORDER)}, earlier=-1)  # a rebuilt run's sections keep their place first
    return dict(sorted(found.items(), key=lambda kv: (order.get(kv[0].split('.')[0], len(order)), kv[1].get('recorded', 0), kv[0])))


def latest(found, step):
    """The step's most recently recorded summary, or {}."""
    mine = [s for k, s in found.items() if k.split('.')[0] == step]
    return max(mine, key=lambda s: s.get('recorded', 0)) if mine else {}


def message(state, action, tags, subject, report):
    parts = [f'[sllmwiki][{action}]' + (f'[{",".join(tags)}]' if tags else '') + f' {subject}']  # init has no tags
    if report:
        parts.append(report.strip())
    parts.append('Prompt:\n' + quote(state['prompt']))
    if state.get('pr'):  # opened by now: a rework's commits, and every commit after the first publish pr
        parts.append(f'Pull request: {state["pr"]}')
    return '\n\n'.join(parts) + '\n'


def commit(root, action, tags, subject, summary=None):
    """Record the step's summary when given, then commit what the run changed. With a summary and nothing
    changed (a tags step that added no tag), the summary is still recorded."""
    if summary is not None:
        record_summary(root, action, summary)
    state = load_state(root)
    if git(root, 'rev-parse', '--abbrev-ref', 'HEAD') != state['branch']:
        cli.fail(f'not on the run\'s branch {state["branch"]}; sllmwiki publish resume {state["slug"]}')
    git(root, 'add', '-A', '--', '.', *[f':(exclude){p}' for p in (*IGNORED, *placeholders(root))])
    if action == 'init':  # the add-on's graph.json when init writes it, never Obsidian's later changes to a tracked one
        new = git(root, 'ls-files', '--others', '--exclude-standard', '--', *IGNORED).split('\n')
        if any(new):
            git(root, 'add', '--', *[n for n in new if n])
    if not git(root, 'diff', '--cached', '--name-only'):
        if summary is not None:
            print('nothing changed to commit; the summary is recorded')
            return
        cli.fail('nothing to commit')
    summary = latest(summaries(root), action)
    subject = subject or summary.get('title')
    if not subject:
        cli.fail(f'no --subject, and no {action} summary to take one from: record it first (sllmwiki publish summary {action})')
    msg = message(state, action, tags, subject, summary.get('body', ''))
    p = subprocess.run(['git', 'commit', '--quiet', '-F', '-'], cwd=root, input=msg, capture_output=True, text=True)
    if p.returncode:
        cli.fail(f'git commit: {(p.stderr or p.stdout).strip()}')
    print(f'committed {git(root, "rev-parse", "--short", "HEAD")} {msg.splitlines()[0]}')
    if has_remote(root):  # a backup: the pull request opens only at the end (publish pr)
        p = subprocess.run(['git', 'push', '--quiet', 'origin', state['branch']], cwd=root, capture_output=True, text=True)  # no -u: it writes .git/config
        print(f'pushed {state["branch"]}' if p.returncode == 0 else f'not pushed ({(p.stderr or p.stdout).strip()}): publish pr pushes it')


def description(state, found, run=()):
    redone = {s['title'] for k, s in found.items() if not k.startswith('earlier.')}
    found = {k: s for k, s in found.items() if not (k.startswith('earlier.') and s['title'] in redone)}  # a rework replaces its section
    checklist = list(dict.fromkeys(item for s in found.values() for item in s.get('checklist', [])))
    decisions = list(dict.fromkeys(item for s in found.values() for item in s.get('decisions', [])))
    lines = ['## Review checklist', '', 'Tick each box as you check it; the "Review checklist" check turns green when all are ticked.', '']
    lines += [f'- [ ] {item}' for item in checklist] or ['- [ ] The changes in this pull request']
    if decisions:
        lines += ['', '## Decisions for you', ''] + [f'- {d}' for d in decisions]
    for s in found.values():
        if s['title']:
            lines += ['', f'## {s["title"]}', '', (s.get('body') or '').strip()]
    if run:
        lines += [''] + list(run)
    lines += ['', '## Prompt', '', quote(state['prompt']), '', 'This pull request was opened by a run; the owner merges it.']
    return '\n'.join(lines).rstrip() + '\n'


def saved(root, base):
    """The Run section's lines on what the branch adds over base: the sources it saved, with their size,
    and each narrative it wrote or changed, with its template and body's words."""
    ref = next((r for r in (f'origin/{base}', base) if git(root, 'rev-parse', '--verify', '--quiet', r, check=False)), None)
    if not ref:
        return []
    out = git(root, 'diff', '--name-status', '--no-renames', f'{ref}...HEAD', '--', layout.SOURCES, layout.NARRATIVES, check=False)
    sources, narratives = [], []
    for line in out.splitlines():
        status, _, rel = line.partition('\t')
        if not rel.endswith('.md') or not os.path.isfile(os.path.join(root, rel)):
            continue
        if rel.startswith(layout.SOURCES + '/') and status == 'A':
            sources.append(os.path.getsize(os.path.join(root, rel)))
        elif rel.startswith(layout.NARRATIVES + '/') and os.path.dirname(rel) == layout.NARRATIVES and status in ('A', 'M'):
            narratives.append(rel)
    size = sum(sources)
    lines = [f'- Sources saved: {len(sources)}, {f"{size / 1000:,.1f} KB" if size >= 1000 else f"{size} B"}' if sources else '- Sources saved: none']
    offered, _ = templates.available(root)
    for rel in narratives:
        s = narrativecheck.stats(root, rel, read_text(os.path.join(root, rel)), offered)
        lines.append(f'- Narrative `{os.path.splitext(os.path.basename(rel))[0]}`: {s["template"] or "no template"}, '
                     f'{s["body_words"]:,} words in the body')
    return lines


def check_wiki(root, state):
    """wiki-check --fix before the pull request: its fixes committed, and an error in a file this run changed refused."""
    found = wiki_check.check(root, fix=True)
    if dirty(root):
        commit(root, 'lint', [], 'wiki-check fixes')
    ref = next((r for r in (f'origin/{state["base"]}', state['base']) if git(root, 'rev-parse', '--verify', '--quiet', r, check=False)), None)
    changed = set(git(root, 'diff', '--name-only', f'{ref}...HEAD', check=False).split('\n')) if ref else set()
    errors = [f for f in found if f[0] == 'error']
    mine = [f for f in errors if f[2].split(':')[0] in changed]
    if len(errors) > len(mine):
        print(f'wiki-check: {len(errors) - len(mine)} error(s) in files this run didn\'t change, left for the owner')
    if mine:
        cli.fail('wiki-check finds errors in what this run changed; fix them, commit, and run publish pr again:\n'
                 + '\n'.join(f'  {code} {rel}: {msg}' for _, code, rel, msg in mine))


def pr(root, cost=None):
    state = load_state(root)
    check_wiki(root, state)
    if cost is not None:
        state['cost'] = cost
        save_state(root, state)
    run = runstats.section(state.get('started'), state.get('cost'), path=runstats.transcript(), saved=saved(root, state['base']))
    body = description(state, summaries(root), run)
    body_path = os.path.join(run_dir(root), 'pr.md')
    write_text(body_path, body)
    if not has_remote(root):
        print(f'no remote: the commits stay on {state["branch"]}; the description is in {body_path}')
        return
    git(root, 'push', '--quiet', 'origin', state['branch'])
    if not gh_available():
        remote = git(root, 'config', '--get', 'remote.origin.url')
        repo = github_repo(remote)
        link = f'https://github.com/{repo[0]}/{repo[1]}/compare/{state["base"]}...{state["branch"]}?expand=1' if repo else remote
        print(f'pushed {state["branch"]}; open the pull request at {link} with the description in {body_path}')
        return
    if state.get('pr'):
        p = subprocess.run(['gh', 'pr', 'edit', state['pr'], '--body-file', body_path], cwd=root, capture_output=True, text=True)
        verb = 'updated'
    else:
        p = subprocess.run(['gh', 'pr', 'create', '--base', state['base'], '--head', state['branch'], '--title', state['title'],
                            '--body-file', body_path], cwd=root, capture_output=True, text=True)
        verb = 'opened'
    if p.returncode:
        cli.fail(f'gh: {(p.stderr or p.stdout).strip()}')
    if verb == 'opened':
        state['pr'] = p.stdout.strip().splitlines()[-1]
        save_state(root, state)
    print(f'{verb} {state["pr"]}')


def unquote(message):
    """The request a commit message quotes in its Prompt: block, or None."""
    m = re.search(r'^Prompt:\n((?:>.*(?:\n|\Z))+)', message, re.M)
    return '\n'.join(re.sub(r'^> ?', '', line) for line in m.group(1).rstrip('\n').split('\n')) if m else None


def earlier(body):
    """Summaries rebuilt from a pull request's description: its checklist and decisions, then each step's section."""
    checklist, decisions, sections = [], [], []
    for part in re.split(r'(?m)^## ', body)[1:]:
        title, _, text = part.partition('\n')
        if title.strip() == 'Review checklist':
            checklist = [i for i in re.findall(r'(?m)^- \[[ xX]\] (.+)$', text) if i != 'The changes in this pull request']
        elif title.strip() == 'Decisions for you':
            decisions = re.findall(r'(?m)^- (.+)$', text)
        elif title.strip() not in ('Run', 'Prompt'):
            sections.append({'title': title.strip(), 'body': text.strip()})
    return [{'title': '', 'checklist': checklist, 'decisions': decisions}] + sections


def rebuild(root, slug, branch):
    """A run's state from its branch and pull request, for a run started elsewhere."""
    messages = git(root, 'log', '-50', '--format=%B%x00', branch).split('\x00')
    prompt = next((p for p in map(unquote, messages) if p), '')
    subjects = git(root, 'log', '--reverse', '--format=%s', f'{default_branch(root)}..{branch}', check=False).split('\n')
    title = re.sub(r'^(\[[^\]]*\])+\s*', '', subjects[0]) if subjects[0] else slug
    state = {'slug': slug, 'branch': branch, 'base': default_branch(root), 'title': title, 'prompt': prompt, 'pr': None,
             'started': runstats.now().isoformat()}
    info = None
    if has_remote(root) and gh_available():
        p = subprocess.run(['gh', 'pr', 'view', branch, '--json', 'url,title,body,state'], cwd=root, capture_output=True, text=True)
        try:
            info = json.loads(p.stdout) if p.returncode == 0 else None
        except ValueError:
            info = None
    if isinstance(info, dict) and info.get('state') == 'OPEN':
        state.update(pr=info.get('url'), title=info.get('title') or title)
    save_state(root, state)
    for n, data in enumerate(earlier(info.get('body') or '') if state['pr'] else []):
        write_text(os.path.join(run_dir(root, slug), 'summaries', f'earlier.{n:03d}.json'),
                   dumps(dict(data, recorded=n - 1000)))
    return state


def resume(root, slug):
    branch = f'sllmwiki/{slug}'
    if not git(root, 'rev-parse', '--verify', '--quiet', f'refs/heads/{branch}', check=False) and has_remote(root):
        git(root, 'fetch', '--quiet', 'origin', branch, check=False)
        if git(root, 'rev-parse', '--verify', '--quiet', f'refs/remotes/origin/{branch}', check=False):
            git(root, 'branch', '--quiet', '--no-track', branch, f'origin/{branch}')
    if not git(root, 'rev-parse', '--verify', '--quiet', f'refs/heads/{branch}', check=False):
        cli.fail(f'no run branch {branch}')
    git(root, 'switch', '--quiet', branch)
    if os.path.isfile(os.path.join(run_dir(root, slug), 'run.json')):
        write_text(os.path.join(state_dir(root), 'current'), slug)
        state, how = load_state(root), ''
        state.pop('cost', None)
    else:
        state, how = rebuild(root, slug, branch), ' (its state rebuilt from the branch and pull request)'
    state['started'] = runstats.now().isoformat()  # a rework's Run section times the rework, not the first run
    save_state(root, state)
    print(f'on {branch}{how}; pull request: {state.get("pr") or "not opened yet"}')


def read_summary(args):
    """The summary --json or --file gives."""
    try:
        if args.json:
            return json.loads(args.json)
        with open(args.file, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError) as e:
        cli.fail(f'can\'t read the summary: {e}')


def main(argv):
    p = argparse.ArgumentParser(prog='sllmwiki publish', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--root')
    sub = p.add_subparsers(dest='command', required=True)
    s = sub.add_parser('start')
    s.add_argument('slug')
    s.add_argument('--title', required=True)
    s.add_argument('--prompt', required=True)
    m = sub.add_parser('summary')
    m.add_argument('step', choices=ACTIONS)
    g = m.add_mutually_exclusive_group(required=True)
    g.add_argument('--json')
    g.add_argument('--file')
    c = sub.add_parser('commit')
    c.add_argument('action', choices=ACTIONS)
    c.add_argument('--tags', default=[], type=comma_list)
    c.add_argument('--subject', help='the commit\'s subject; default: the title of the step\'s summary')
    cg = c.add_mutually_exclusive_group()
    cg.add_argument('--json', help='the step\'s summary, recorded first: the same as publish summary <action> --json')
    cg.add_argument('--file', help='the step\'s summary from a JSON file')
    c.add_argument('--pr', action='store_true', help='then push and open or update the pull request, as publish pr')
    o = sub.add_parser('pr')
    o.add_argument('--cost', type=float, help='what the run cost so far, in US dollars, when the caller knows it')
    sub.add_parser('sync')
    r = sub.add_parser('resume')
    r.add_argument('slug')
    sub.add_parser('status')
    args = p.parse_args(argv)
    root = os.path.abspath(args.root or '.')
    if subprocess.run(['git', 'rev-parse', '--git-dir'], cwd=root, capture_output=True).returncode:
        cli.fail(f'{root} isn\'t a git repository')

    if args.command == 'start':
        start(root, args.slug, args.title, args.prompt)
    elif args.command == 'summary':
        record_summary(root, args.step, read_summary(args))
    elif args.command == 'commit':
        commit(root, args.action, args.tags, args.subject, read_summary(args) if args.json or args.file else None)
        if args.pr:
            pr(root)
    elif args.command == 'pr':
        pr(root, args.cost)
    elif args.command == 'sync':
        sync(root)
    elif args.command == 'resume':
        resume(root, args.slug)
    else:
        state = load_state(root)
        print(f'run {state["branch"]} from {state["base"]}: {state["title"]}')
        print(f'summaries: {", ".join(summaries(root)) or "none"}; pull request: {state.get("pr") or "not opened yet"}')
    return 0
