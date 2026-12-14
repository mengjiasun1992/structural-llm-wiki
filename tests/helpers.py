"""Shared test helpers: the scripts on the import path, command scripts run
in-process, a fixture wiki in the fixed layout, git, and a local HTTP server
(tests never use the network)."""

import contextlib
import functools
import http.server
import importlib.util
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # tests/ is at the repository's root
SKILL_DIR = os.path.join(REPO, 'plugin', 'skills', 'sllmwiki')
if not os.path.isdir(SKILL_DIR):  # the copy src/tools/eval-plugin.sh assembles for the evals: the plugin's contents at its root
    SKILL_DIR = os.path.join(REPO, 'skills', 'sllmwiki')
GUIDES = os.path.join(SKILL_DIR, 'narratives')  # the bundled templates' guides, shared.md and shared-guide.md
SCRIPTS = os.path.join(SKILL_DIR, 'scripts')  # preflight.sh
PACKAGE_SRC = os.path.join(REPO, 'src')  # the sllmwiki package, imported from the checkout
if PACKAGE_SRC not in sys.path:
    sys.path.insert(0, PACKAGE_SRC)
import sllmwiki  # noqa: E402
from sllmwiki.lib import util  # noqa: E402
PACKAGE = os.path.dirname(sllmwiki.__file__)
TEMPLATES = sllmwiki.TEMPLATES
sys.dont_write_bytecode = True
os.environ['SLLMWIKI_MERMAID'] = 'off'  # tests never fetch mermaid-cli; test_mermaid turns it back on with a fake npx
os.environ['SLLMWIKI_MARKDOWNLINT'] = 'off'  # tests never fetch from npm: test_markdownlint runs it with a stand-in


@functools.lru_cache(maxsize=None)
def load_script(name):
    """A command's module (sllmwiki wiki-check or wiki-check: sllmwiki.commands.wiki_check),
    or a script's by its absolute path, so its main() runs in-process and counts toward coverage."""
    if os.path.isabs(name):  # a tool (src/tools/) or a test's own script, by its path
        spec = importlib.util.spec_from_file_location(os.path.splitext(os.path.basename(name))[0].replace('-', '_'), name)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    command = os.path.splitext(name)[0] if name.endswith('.py') else name
    return importlib.import_module('sllmwiki.commands.' + command.replace('-', '_'))


class Result:
    def __init__(self, code, out, err):
        self.code, self.out, self.err = code, out, err

    def __repr__(self):
        return f'Result(code={self.code}, out={self.out[:300]!r}, err={self.err[:300]!r})'


def run(name, argv, cwd=None):
    """Run a command script's main(argv) in-process, from cwd; a Result. A
    SystemExit becomes the exit code."""
    module = load_script(name)
    out, err = io.StringIO(), io.StringIO()
    old = os.getcwd()
    try:
        if cwd:
            os.chdir(cwd)
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = module.main(list(argv))
            except SystemExit as e:
                code = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
    finally:
        os.chdir(old)
    return Result(0 if code is None else code, out.getvalue(), err.getvalue())


md5 = util.md5


def write(root, rel, data):
    """Write text (str, kept byte for byte) or bytes to root/rel, making folders; the path."""
    path = os.path.join(root, rel)
    if isinstance(data, bytes):
        os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
        with open(path, 'wb') as f:
            f.write(data)
    else:
        util.write_text(path, data)
    return path


def read(root, rel):
    return util.read_text(os.path.join(root, rel))


def git(root, *args, check=True):
    """Run git in root with a fixed identity and no user or system config."""
    env = dict(os.environ, GIT_AUTHOR_NAME='t', GIT_AUTHOR_EMAIL='t@example.com', GIT_COMMITTER_NAME='t',
               GIT_COMMITTER_EMAIL='t@example.com', GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM='1')
    return subprocess.run(['git', *args], cwd=root, capture_output=True, text=True, check=check, env=env)


def git_init(root):
    git(root, 'init', '-q', '-b', 'mainline')
    git(root, 'add', '-A')
    git(root, 'commit', '-q', '-m', 'init')


# The fixture wiki: a root tag with two leaves, three sources (two saved, one
# link) and one narrative, in the fixed layout (design doc §3-§4.4).
FOOTER = '\n\n<!-- sllmwiki:original-source -->\n## Original source\n\n- URL: <{url}>\n- License: {license}\n'
ALPHA = '# Alpha\n\nAlpha systems retry failed requests.\n\n## Details\n\nEach retry waits twice as long as the last.\n'
BETA = '# Beta\n\nBeta caching keeps hot data close to readers.\n'
ABSTRACT = ' '.join([' '.join(['word'] * 10) + '.'] * 12)  # 120 words, in sentences short enough to pass SENTENCE_LONG

TAGS_YAML = '''# The tag tree: each tag's description, parent and SMEs.

root-topic:
  description: The root topic
  parent: null

leaf-a:
  description: First leaf, about alpha systems
  parent: root-topic
  smes:
    - "@ann: wrote the alpha doc"

leaf-b:
  description: Second leaf, about beta caching
  parent: root-topic
'''


def narrative_text(question='What is alpha?', cites=(('alpha-doc', 'details'),), extra=''):
    """A narrative on the technical_brief_overview template that passes narrative-format,
    citing sections of saved sources."""
    marks = (' ' + ', '.join(f'[\\[{i}\\]](../sources/{slug}.md#{anchor})' for i, (slug, anchor) in enumerate(cites, 1))) if cites else ''
    listed = '\n'.join(f'{i}. [{slug}: {anchor}](../sources/{slug}.md#{anchor})' for i, (slug, anchor) in enumerate(cites, 1))
    read = '\n'.join(f'- [{slug}](../sources/{slug}.md): how alpha retries' for slug in dict(cites))
    return f'''# {question}

## 1. Abstract

{ABSTRACT}

## 2. Terminology

| Term | Definition |
|---|---|
| **Retry** | Sending a failed request again. |

## 3. Background

Requests fail, and alpha systems send them again.

## 4. The core idea

Wait longer after each failure.

```mermaid
graph LR
    A[Request fails] --> B[Wait, then retry]
```

*Figure 4-1: A failed request waits, then retries.*

## 5. How does it work?

Alpha systems retry, each time waiting twice as long{marks}.

1. A request fails, so the client waits and retries.
{extra}
## 6. Design decisions and trade-offs

Waiting longer each time spares a struggling server.

## 7. Limitations and failure modes

Retries add load when many clients fail at once.

## 8. References

### 8.1 Sources read

{read}

### 8.2 Citations

{listed}

## 9. Metadata

- **Version:** 1.0
- **Template:** technical_brief_overview
- **Created:** 2026-10-01
- **Last modified:** 2026-10-02
- **History:**
  - 1.0 (2026-10-01): First version.
'''


def make_wiki(root, git=True):
    """The fixture wiki in root; returns root."""
    alpha = ALPHA + FOOTER.format(url='https://example.com/alpha', license='CC-BY-4.0')
    beta = BETA + FOOTER.format(url='https://example.com/beta', license='CC0-1.0')
    write(root, 'sllmwiki/sources/alpha-doc.md', alpha)
    write(root, 'sllmwiki/sources/beta-doc.md', beta)
    write(root, 'sllmwiki/tags/tags.yaml', TAGS_YAML)
    write(root, 'sllmwiki/sources/manifest.yaml', '''# Sources, keyed by slug.

alpha-doc:
  file: sources/alpha-doc.md
  kind: text
  url: https://example.com/alpha
  published: "2026-09-01"
  ingested: "2026-09-02"
  license: CC-BY-4.0
  tags: [leaf-a]
  abstract: Alpha systems and how they retry failed requests.

beta-doc:
  file: sources/beta-doc.md
  kind: html
  url: https://example.com/beta
  ingested: "2026-09-02"
  license: CC0-1.0
  tags: [leaf-b]
  abstract: Beta caching keeps hot data close to readers.

gamma-link:
  kind: link
  url: https://example.com/gamma
  ingested: "2026-09-02"
  license: unknown
  tags: [leaf-a]
  abstract: A pointer to the gamma code.
''')
    write(root, 'sllmwiki/narratives/what-is-alpha.md', narrative_text())
    write(root, 'sllmwiki/narratives/manifest.yaml', f'''# Narratives, keyed by question slug.

what-is-alpha:
  template: technical_brief_overview
  tags:
    primary: [leaf-a]
    supporting: []
  read:
    alpha-doc: {md5(ALPHA.encode())}
''')
    from sllmwiki.lib import wikiindex
    wikiindex.sync(root, write=True)  # the index and tag pages, as sllmwiki wiki-check --fix writes them
    if git:
        git_init(root)
    return root


def add_narrative(root, slug, question, template='technical_brief_overview', primary=('leaf-a',), supporting=(),
                  built_on=(), cites=(('alpha-doc', 'details'),)):
    """Add a narrative and its manifest entry to a fixture wiki; built_on names other narratives."""
    write(root, f'sllmwiki/narratives/{slug}.md', narrative_text(question, cites).replace(
        '**Template:** technical_brief_overview', f'**Template:** {template}'))
    entry = (f'\n{slug}:\n  template: {template}\n  tags:\n    primary: [{", ".join(primary)}]\n'
             f'    supporting: [{", ".join(supporting)}]\n  read:\n    alpha-doc: {md5(ALPHA.encode())}\n')
    if built_on:
        entry += '  built_on:\n' + ''.join(f'    {b}: {md5(b.encode())}\n' for b in built_on)
    write(root, 'sllmwiki/narratives/manifest.yaml', read(root, 'sllmwiki/narratives/manifest.yaml') + entry)


def set_terminology(root, slug, rows):
    """Replace a fixture narrative's Terminology table with rows [(term, definition)]."""
    rel = f'sllmwiki/narratives/{slug}.md'
    table = ''.join(f'| **{term}** | {definition} |\n' for term, definition in rows)
    write(root, rel, re.sub(r'(## 2\. Terminology\n\n)(?:.*\n\n)?(\| Term \| Definition \|\n\|---\|---\|\n)(?:\|.*\n)+',
                            lambda m: m.group(1) + m.group(2) + table, read(root, rel), count=1))


AREA_TAGS = '''
caching:
  description: Request caching, from warming a cache to evicting from it
  parent: root-topic

cache-warming:
  description: Filling a cache before traffic arrives
  parent: caching

cache-eviction:
  description: Choosing what a full cache drops
  parent: caching
'''
CACHE_TERMS = [('Hit ratio', 'The share of reads a cache answers.'), ('Cold start', 'A cache serving with nothing in it.'),
               ('Working set', 'The keys a workload reads in a window.')]
AGENT_TAGS = '''
agent-sandboxes:
  description: Sandboxes an agent runs its tools in, during training and serving
  parent: root-topic

rl-training-systems:
  description: Systems that train language models with reinforcement learning
  parent: root-topic
'''
ROOT_TERMS = [(f'{name}', f'What {name.lower()} is.') for name in (
    'Trajectory', 'Policy', 'Reward', 'Rollout', 'Verifier', 'Episode', 'Advantage', 'Training step', 'Sandbox', 'Turn')]


def overview_text(tag, glossary):
    """A minimal tag overview for tag, its Glossary holding rows [(term, definition)]."""
    rows = ''.join(f'| **{term}** | concept | {definition} | |\n' for term, definition in sorted(glossary))
    letters = sorted({term[0].upper() for term, _ in glossary})
    body = ''.join(f'### 4.{i} {x}\n\n| Term | Kind | Definition | Link |\n|---|---|---|---|\n'
                   + ''.join(r for r in rows.splitlines(True) if r.startswith(f'| **{x}')) + '\n' for i, x in enumerate(letters, 1))
    return (f'# What do the narratives on {tag} share?\n\n## 1. Abstract\n\n{ABSTRACT}\n\n## 2. Terminology\n\n'
            f'The terms are in the [Glossary](#4-glossary).\n\n## 3. Overview\n\nWhat {tag} covers.\n\n## 4. Glossary\n\n{body}'
            '## 5. Metadata\n\n- **Version:** 1.0\n- **Template:** tag_overview\n')


def add_areas(root, case):
    """Fixture content for the tag overview evals (docs/tag_overview_domains_design.md): "growing", a caching area whose
    four narratives define three terms again; "missing", ten terms that narratives under two of root-topic's children
    define, meeting only at it; "domain", the caching
    domain with an overview on each of its two areas and none of its own."""
    write(root, 'sllmwiki/tags/tags.yaml', read(root, 'sllmwiki/tags/tags.yaml') + AREA_TAGS)
    if case == 'growing':
        for i, tag in enumerate(['cache-warming', 'cache-warming', 'cache-eviction', 'cache-eviction']):
            slug = f'cache-narrative-{i + 1}'
            add_narrative(root, slug, f'How does caching work, part {i + 1}?', primary=(tag,))
            set_terminology(root, slug, CACHE_TERMS)
    elif case == 'missing':  # two siblings under the root whose narratives share a domain the tree doesn't have
        write(root, 'sllmwiki/tags/tags.yaml', read(root, 'sllmwiki/tags/tags.yaml') + AGENT_TAGS)
        for slug, question, tag in (('how-does-a-sandbox-run-an-agents-tools', 'How does a sandbox run an agent\'s tools?', 'agent-sandboxes'),
                                    ('how-does-rl-training-run-its-rollouts', 'How does RL training run its rollouts?', 'rl-training-systems'),
                                    ('where-does-the-time-go-in-one-training-step', 'Where does the time go in one training step?',
                                     'rl-training-systems')):
            add_narrative(root, slug, question, primary=(tag,))
            set_terminology(root, slug, ROOT_TERMS)
    elif case == 'domain':
        for tag, terms in (('cache-warming', [('Warm pool', 'Entries loaded before traffic.')]),
                           ('cache-eviction', [('Eviction policy', 'The rule choosing what a full cache drops.')])):
            slug = f'what-do-the-narratives-on-{tag}-share'
            write(root, f'sllmwiki/narratives/{slug}.md', overview_text(tag, terms))
            write(root, 'sllmwiki/narratives/manifest.yaml', read(root, 'sllmwiki/narratives/manifest.yaml')
                  + f'\n{slug}:\n  template: tag_overview\n  tags:\n    primary: [{tag}]\n    supporting: []\n  read: {{}}\n')
        add_narrative(root, 'how-is-a-cache-warmed', 'How is a cache warmed?', primary=('cache-warming',))
        set_terminology(root, 'how-is-a-cache-warmed', [('Warm pool', 'Here, 1,000 entries.')])
        for i in (1, 2):
            add_narrative(root, f'how-does-eviction-work-{i}', f'How does eviction work, part {i}?', primary=('cache-eviction',))
            set_terminology(root, f'how-does-eviction-work-{i}', [('Warm pool', 'Here, what eviction keeps.')])
    else:
        raise ValueError(case)
    from sllmwiki.lib import wikiindex
    wikiindex.sync(root, write=True)  # the index and tag pages, as wiki-check --fix writes them


# Four longer sources and a narrative citing twelve of their sections, for a lint that should read the cited
# sections (sllmwiki cited-sections), not whole sources (issue #226): each source is about 1,400 words, a cited
# section about 170.
CITED_SOURCES = ('backoff-guide', 'retry-budgets', 'jitter-study', 'timeout-notes')
CITED_SLUG = 'how-do-clients-back-off'


def cited_source(slug):
    """A source of eight ## Part sections, each a paragraph of twelve sentences."""
    name = slug.replace('-', ' ').capitalize()
    parts = [f'## Part {k}\n\n' + ' '.join(f'{name}, part {k}, point {j}: a client that fails waits, then tries again.'
                                           for j in range(1, 13)) + '\n' for k in range(1, 9)]
    return f'# {name}\n\n' + '\n'.join(parts)


def add_cited_sources(root):
    """Add CITED_SOURCES, four sources of eight parts each, to a fixture wiki."""
    entries = ''
    for slug in CITED_SOURCES:
        body = cited_source(slug)
        write(root, f'sllmwiki/sources/{slug}.md', body + FOOTER.format(url=f'https://example.com/{slug}', license='CC0-1.0'))
        entries += (f'\n{slug}:\n  file: sources/{slug}.md\n  kind: text\n  url: https://example.com/{slug}\n'
                    f'  ingested: "2026-09-02"\n  license: CC0-1.0\n  tags: [leaf-a]\n  abstract: {slug.replace("-", " ").capitalize()}, on how clients retry.\n')
    write(root, 'sllmwiki/sources/manifest.yaml', read(root, 'sllmwiki/sources/manifest.yaml') + entries)


def add_cited_narrative(root):
    """Add CITED_SOURCES and the CITED_SLUG narrative, citing parts 1 to 3 of each, to a fixture wiki."""
    add_cited_sources(root)
    cites = tuple((slug, f'part-{k}') for slug in CITED_SOURCES for k in (1, 2, 3))
    write(root, f'sllmwiki/narratives/{CITED_SLUG}.md', narrative_text('How do clients back off?', cites))
    pins = ''.join(f'    {slug}: {md5(cited_source(slug).encode())}\n' for slug in CITED_SOURCES)
    write(root, 'sllmwiki/narratives/manifest.yaml', read(root, 'sllmwiki/narratives/manifest.yaml')
          + f'\n{CITED_SLUG}:\n  template: technical_brief_overview\n  tags:\n    primary: [leaf-a]\n    supporting: []\n  read:\n{pins}')
    from sllmwiki.lib import wikiindex
    wikiindex.sync(root, write=True)


BOOK_EXTRA = """
The state after step $t$ is $s_t = s_{t-1} + \\alpha e_t$, so old samples fade.

$$
w_j = \\alpha (1 - \\alpha)^j
$$

Whether beta keeps a shadow copy is unknown [?].

| Choice | Alpha | Beta |
|---|---|---|
| Weights | yes | not covered [?] |

![The beta cache](figures/how-does-beta-work/cache.svg)

*Figure 5-1: Beta keeps hot data close.*
"""

ZH_NARRATIVE = """# 什么是重试？

## 1. 摘要

重试就是再次发送失败的请求 [\\[1\\]](../sources/alpha-doc.md#details)，见[第三节](#3-它是如何工作的)。

## 2. 术语

| 术语 | 定义 |
|---|---|
| **重试** | 再次发送失败的请求。 |

## 3. 它是如何工作的？

等待时间每次加倍 [\\[1\\]](../sources/alpha-doc.md#details)。

## 4. 参考资料

### 4.1 引用

1. [alpha-doc: details](../sources/alpha-doc.md#details)

## 5. 元数据

- **Version:** 1.0
- **Language:** zh-Hans
- **Last modified:** 2026-10-03
"""


def make_book_wiki(root, git=True):
    """The fixture wiki with what a book needs (docs/book_execution_plan.md §2): a
    chapter under each leaf, one built on another, a figure, a diagram, inline
    and display math, gaps in prose and in a table, and a Chinese narrative."""
    make_wiki(root, git=False)
    write(root, 'sllmwiki/narratives/figures/how-does-beta-work/cache.svg',
          '<svg xmlns="http://www.w3.org/2000/svg"><rect width="1" height="1" fill="#fff"/></svg>')
    add_narrative(root, 'how-does-beta-work', 'How does beta work?', primary=('leaf-b',), supporting=('leaf-a',),
                  built_on=('what-is-alpha',), cites=(('beta-doc', 'beta'),))
    text = read(root, 'sllmwiki/narratives/how-does-beta-work.md').replace('## 6. Design', BOOK_EXTRA + '\n## 6. Design')
    write(root, 'sllmwiki/narratives/how-does-beta-work.md', text)
    add_narrative(root, 'zh-what-is-retry', 'x', 'concept_brief_overview')
    write(root, 'sllmwiki/narratives/zh-what-is-retry.md', ZH_NARRATIVE)
    if git:
        git_init(root)
    return root


class WikiTestCase(unittest.TestCase):
    """A fresh fixture wiki per test, in a temporary directory."""

    git = True

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='sllmwiki-test-')
        self.root = make_wiki(self.tmp, git=self.git)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write(self, rel, data):
        return write(self.root, rel, data)

    def read(self, rel):
        return read(self.root, rel)


class LocalServer:
    """Serve {path: (status, headers, body bytes)} on 127.0.0.1, on a free port."""

    def __init__(self, routes):
        routes_ref = routes

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802 - http.server's name
                status, headers, body = routes_ref.get(self.path, (404, {}, b'not found'))
                self.send_response(status)
                for k, v in headers.items():
                    self.send_header(k, v)
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        self.server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.server.shutdown()
        self.server.server_close()

    def url(self, path):
        return f'http://127.0.0.1:{self.server.server_address[1]}{path}'
