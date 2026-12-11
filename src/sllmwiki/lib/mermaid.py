"""Rendering a narrative's mermaid diagrams, for sllmwiki narrative-format --render-mermaid (issue #190): a
diagram with a syntax error renders as an error box on GitHub, and nothing else checks it before review.

It runs mermaid-cli (mmdc) through Node's npx. npx downloads it, and the headless browser it draws with, only
in CI or when the user agreed (util.may_download); otherwise it runs one already installed or cached, and when
there is none, says so with the command that installs it, for the user to agree to (issue #253). Without npx, or when the renderer itself fails to start, it
says so in one MERMAID_UNCHECKED warning, and the narrative step has the agent look at the diagrams on GitHub
instead. SLLMWIKI_MERMAID=off skips it, for tests and sandboxes with no network.

A render takes seconds (a browser starts for each diagram), and a writer or lint checks again after each round
of fixes, so a diagram that rendered is remembered, by a hash of its text and mermaid-cli's version, and not
rendered again until it changes (issue #226). The record is an empty file per diagram in mermaid/ under
SLLMWIKI_CACHE, or else $XDG_CACHE_HOME/sllmwiki or ~/.cache/sllmwiki, shared by every checkout on the
machine; a diagram that fails is never recorded, so it is rendered each time.
"""

import hashlib
import os
import re
import shutil
import subprocess
import tempfile

from . import figures
from .util import may_download, npx_install_flag

VERSION = '11.4.0'
TIMEOUT = 300  # seconds: the first run downloads mermaid-cli and a browser
SYNTAX = ('Parse error', 'Syntax error', 'Lexical error', 'Error: ')


def blocks(text):
    """[(first line, source)] for each ```mermaid block."""
    lines = text.split('\n')
    return [(first, '\n'.join(lines[first + 1:last])) for first, last, _ in figures.pictures(text)
            if figures._MERMAID.match(lines[first])]


CLICK = re.compile(r'\s*click\s+\S+\s+(?:href\s+)?"([^"]*)"')


def check_clicks(text):
    """[(severity, code, line, message)]: MERMAID_RELATIVE_CLICK for a `click` link that isn't an absolute URL.
    GitHub draws mermaid in an iframe on another host, where a relative link resolves to a page that isn't there
    (issue #199)."""
    out = []
    for first, source in blocks(text):
        for n, line in enumerate(source.split('\n'), first + 2):
            m = CLICK.match(line)
            if m and not re.match(r'(?:https?|mailto):', m.group(1)):
                out.append(('error', 'MERMAID_RELATIVE_CLICK', n, f'click "{m.group(1)}" is relative, so it breaks on GitHub, '
                                                                  'which draws mermaid on another host: use an https:// URL, '
                                                                  'or a markdown link beside the diagram'))
    return out


LABEL_WORDS = 6     # shared-guide.md, Pictures: "keep labels to a few words"; GitHub clips a long node label
MOST_NODES = 15     # "about a dozen elements at most", with room for the "about"
DARK_FILL = 0.5     # a fill's relative luminance below this hides dark text: "light classDef fills and dark text"
_SKIP = ('%%', 'classDef', 'class ', 'style ', 'linkStyle', 'click ', 'subgraph', 'end', 'direction')
_ARROW = re.compile(r'\s*<?(?:-{2,}|={2,}|-\.+-|~{3,})[->ox]?\s*|\s*&\s*')
_EDGE_TEXT = re.compile(r'(?:--|==)\s+([^-=>\s][^>]*?)\s+(?=-->|---|==>|===)')  # A -- label --> B
_NODE = re.compile(r'([A-Za-z_][\w-]*)(.*)$')
_FILL = re.compile(r'\bfill\s*:\s*#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})\b')


def _flowchart(source):
    first = next((line.strip() for line in source.split('\n') if line.strip() and not line.strip().startswith('%%')), '')
    return first.split()[0] in ('flowchart', 'graph') if first else False


def _luminance(hexcode):
    """A colour's relative luminance, 0 for black to 1 for white (WCAG)."""
    if len(hexcode) == 3:
        hexcode = ''.join(c * 2 for c in hexcode)
    lin = [(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4) for c in (int(hexcode[i:i + 2], 16) / 255 for i in (0, 2, 4))]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def _parts(line):
    """(the node ids, the labels) on a flowchart line: edge labels taken out, then each part between arrows read as
    an id and the shape holding its label; a label's <br> breaks split it into lines."""
    labels = []
    line = re.sub(r'\|([^|]*)\|', lambda m: labels.append(m.group(1)) or ' ', line)
    line = _EDGE_TEXT.sub(lambda m: labels.append(m.group(1)) or ' ', line)
    nodes = set()
    for part in _ARROW.split(line):
        m = _NODE.match(part.strip())
        if not m:
            continue
        nodes.add(m.group(1))
        shape = re.sub(r':::[\w-]+$', '', m.group(2)).strip()
        if shape:
            labels.append(shape.strip('[](){}>/\\"\' '))
    return nodes, [p.strip(' "') for label in labels for p in re.split(r'<br\s*/?>', label, flags=re.I) if p.strip(' "')]


def check_style(text):
    """[(severity, code, line, message)] for what shared-guide.md's Pictures asks of a mermaid diagram (issue #237):
    MERMAID_LABEL_LONG for a flowchart label over LABEL_WORDS words on a line; PICTURE_CROWDED for a flowchart of more
    than MOST_NODES nodes; MERMAID_FILL_DARK for a classDef or style fill too dark for the dark text a reader expects."""
    out = []
    for first, source in blocks(text):
        flow, nodes = _flowchart(source), set()
        for n, line in enumerate(source.split('\n'), first + 2):
            stripped = line.strip()
            for m in _FILL.finditer(line):
                if stripped.startswith(('classDef', 'style')) and _luminance(m.group(1)) < DARK_FILL:
                    out.append(('warning', 'MERMAID_FILL_DARK', n, f'fill #{m.group(1)} is dark: use a light fill, so dark text reads on it'))
            if not flow or not stripped or stripped.startswith(_SKIP):
                continue
            ids, labels = _parts(stripped)
            nodes |= ids
            for label in labels:
                if len(label.split()) > LABEL_WORDS:
                    out.append(('warning', 'MERMAID_LABEL_LONG', n, f'"{label}" is {len(label.split())} words: GitHub clips a long label; '
                                                                    f'keep it to {LABEL_WORDS} or fewer, put the rest in the text or caption, or draw an SVG'))
        if len(nodes) > MOST_NODES:
            out.append(('warning', 'PICTURE_CROWDED', first + 1, f'{len(nodes)} nodes: about a dozen at most; split it, '
                                                                 'or show the big picture with the details in later diagrams'))
    return out


def check_charts(text):
    """[(severity, code, line, message)] for the charts among the ```mermaid blocks (shared-guide.md, Pictures):
    CHART_PIE for a pie, whose angles readers compare worse than bars' lengths, and CHART_AXIS for an
    xychart axis with no title to say what it measures and in what unit."""
    out = []
    for first, source in blocks(text):
        body = [line.strip() for line in source.split('\n') if line.strip() and not line.strip().startswith('%%')]
        kind = body[0].split()[0] if body else ''
        if kind == 'pie':
            out.append(('warning', 'CHART_PIE', first + 1, 'a pie chart: draw bars (xychart-beta), whose lengths compare at a glance'))
        elif kind.startswith('xychart'):
            for axis in ('x-axis', 'y-axis'):
                if not any(re.match(axis + r'\s+"', line) for line in body):
                    out.append(('warning', 'CHART_AXIS', first + 1, f'the {axis} has no title: give it one, '
                                                                  f'with its unit ({axis} "Latency (ms)" …)'))
    return out


def _cache():
    base = os.environ.get('SLLMWIKI_CACHE') or os.path.join(os.environ.get('XDG_CACHE_HOME') or os.path.expanduser('~/.cache'), 'sllmwiki')
    return os.path.join(base, 'mermaid')


def _record(source):
    """The file that says this diagram rendered with this mermaid-cli."""
    return os.path.join(_cache(), hashlib.sha256(f'{VERSION}\n{source}'.encode('utf-8')).hexdigest())


def _remember(source):
    try:
        os.makedirs(_cache(), exist_ok=True)
        open(_record(source), 'w').close()
    except OSError:
        pass  # a cache that can't be written only means rendering again next time


def render(text):
    """[(severity, code, line, message)]: MERMAID_SYNTAX for each block that doesn't render, or one
    MERMAID_UNCHECKED warning when the renderer can't run; [] when every block renders or there are none.
    A block that rendered before, unchanged, isn't rendered again."""
    found = [(first, source) for first, source in blocks(text) if not os.path.isfile(_record(source))]
    if not found or os.environ.get('SLLMWIKI_MERMAID', '').lower() in ('off', '0', 'false', 'no'):
        return []
    npx = shutil.which('npx')
    if not npx:
        return [('warning', 'MERMAID_UNCHECKED', found[0][0] + 1, 'Node isn\'t installed, so the diagrams weren\'t rendered '
                 'here: look at each on GitHub before asking for review')]
    out = []
    with tempfile.TemporaryDirectory() as tmp:
        for first, source in found:
            src, svg = os.path.join(tmp, 'in.mmd'), os.path.join(tmp, 'out.svg')
            with open(src, 'w', encoding='utf-8') as f:
                f.write(source + '\n')
            try:
                p = subprocess.run([npx, npx_install_flag(), '-p', f'@mermaid-js/mermaid-cli@{VERSION}', 'mmdc', '-q', '-i', src, '-o', svg],
                                   capture_output=True, text=True, timeout=TIMEOUT)
            except (OSError, subprocess.TimeoutExpired) as e:
                return [('warning', 'MERMAID_UNCHECKED', first + 1, f'the renderer couldn\'t run ({e}): look at each diagram on GitHub')]
            said = (p.stderr or p.stdout).strip().splitlines()
            reason = next((s.strip() for s in said if s.strip().startswith(SYNTAX)), None)
            if p.returncode == 0 and os.path.isfile(svg):
                _remember(source)
                continue
            if not reason:
                tail = said[-1] if said else 'no output'
                ask = '' if may_download() else (f'; if mermaid-cli isn\'t installed, ask the user before installing it: '
                                                 f'npm install -g @mermaid-js/mermaid-cli@{VERSION}')
                return [('warning', 'MERMAID_UNCHECKED', first + 1, f'the renderer couldn\'t run ({tail}): look at each diagram '
                                                                    f'on GitHub{ask}')]
            out.append(('error', 'MERMAID_SYNTAX', first + 1, f'this diagram doesn\'t render: {reason}'))
    return out
