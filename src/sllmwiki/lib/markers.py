"""The two markers a narrative puts after what its sources don't say (design doc
§4.10): where they may go, their Terminology rows, and [->] written as [→].

A marker sits where a citation would: at the end of the statement it covers,
before its closing punctuation ("… opposite directions [→]."), or at the end of
a heading, where it covers the whole section.
"""

import re

from . import numbering
from .citations import CITE
from .compat import mask_spans, scan

MARKERS = {
    '[→]': 'Our own reasoning, after a statement or on a section\'s heading: a conclusion, comparison or example no cited source states.',
    '[?]': 'A gap, after a statement or on a heading: something the question needs that the sources don\'t answer.',
}
ASCII = {'[->]': '[→]'}  # the reasoning marker as typed without the arrow; finish-narrative writes the arrow
LEVEL_HINT = 4  # this many statement markers of a kind in one uncited section: mark its heading instead
_ANY = re.compile(r'\[→\](?!\()|\[\?\](?!\()')
_ASCII = re.compile(r'\[->\](?!\()')
_SENTENCE_END = re.compile(r'[.!?][)"”’*]*(?=\s|\Z)|[。！？][)"”’*）」]*')
_HEADING = re.compile(r' {0,3}#{1,6}[ \t]')


def uses(text):
    """[(line, column, marker)] for every marker in the narrative's prose, the Terminology table aside."""
    lines = text.split('\n')
    kinds, _ = scan(lines)
    span = numbering.section(text, 'Terminology')
    out = []
    for i, line in enumerate(lines):
        if kinds[i] == 'text' and not (span and span[0] <= i < span[1]):
            out += [(i, m.start(), m.group(0)) for m in _ANY.finditer(mask_spans(line))]
    return out


def unmark(title):
    """A heading's title without the marker at its end."""
    return re.sub(r'\s*(?:\[→\]|\[->\]|\[\?\])\s*\Z', '', title)


def statement(line, column):
    """The statement a marker at column of line covers, without the marker: from
    the end of the sentence (or table cell) before it, list bullets trimmed."""
    ends = [m.end() for m in _SENTENCE_END.finditer(line[:column])
            if not re.match(r'\s+[a-z0-9]', line[m.end():column])]  # "et al. argue" doesn't end a sentence
    start = max(ends + [line.rfind('|', 0, column) + 1])
    text = line[start:column]
    text = re.sub(r'\A\s*(?:>\s*)*(?:[-*+]|[0-9]+[.)])?\s+', '', ' ' + text)
    text = text.strip()
    return text.replace('**', '') if text.count('**') % 2 else text  # emphasis cut in half by the sentence's start


def defined(text):
    """The markers the Terminology table defines."""
    body = '\n'.join(_section_lines(text, 'Terminology'))
    return {m for m in MARKERS if f'**{m}**' in body}


def _section_lines(text, name):
    span = numbering.section(text, name)
    return text.split('\n')[span[0]:span[1]] if span else []


def check(text, on=True):
    """Findings (severity, code, line, message) about markers; on is Config.toml's markers setting."""
    lines = text.split('\n')
    kinds, _ = scan(lines)
    out = [('error', 'MARKER_ASCII', i + 1, '[->] is written [→] (sllmwiki finish-narrative converts it)')
           for i, line in enumerate(lines) if kinds[i] == 'text' for _ in _ASCII.finditer(mask_spans(line))]
    used = uses(text)
    if not on:
        return out + [('error', 'MARKER_OFF', i + 1, f'{m}: Config.toml turns markers off; say it in words instead') for i, _, m in used]
    have = defined(text)
    statements = []
    for i, col, m in used:
        line = mask_spans(lines[i])
        before, after = line[:col], line[col + len(m):]
        if _HEADING.match(line):
            if after.strip():
                out.append(('error', 'MARKER_PLACEMENT', i + 1, f'{m} on a heading goes at its end, after the title'))
        elif not before.strip() or re.fullmatch(r'\s*(?:[-*+]|[0-9]+[.)]|>|\|)\s*', before) or not before.endswith(' ') \
                or re.match(r'\s*[a-z]', after):
            out.append(('error', 'MARKER_PLACEMENT', i + 1, f'{m} goes at the end of the statement it covers, like a citation: "… statement {m}."'))
        else:
            statements.append((i, m))
            if re.search(CITE.pattern + r'[ \t]*\Z', before) or re.match(r'\s*' + CITE.pattern, after):  # a citation sits where the marker does
                out.append(('error', 'MARKER_AND_CITATION', i + 1, f'a statement is cited or marked {m}, never both'))
        if m not in have:
            out.append(('error', 'MARKER_UNDEFINED', i + 1, f'{m} isn\'t defined in Terminology (sllmwiki finish-narrative adds it)'))
    return out + _level_hints(text, lines, statements)


def _level_hints(text, lines, statements):
    """A warning for a section whose statements are mostly marked one way and none cited: mark its heading instead."""
    heads = [h for h in numbering.headings(text) if h.level >= 2]
    out = []
    for j, h in enumerate(heads):
        end = heads[j + 1].line if j + 1 < len(heads) else len(lines)
        inside = [m for i, m in statements if h.line < i < end]
        cited = any(CITE.search(lines[i]) for i in range(h.line + 1, end))
        for m in MARKERS:
            if inside.count(m) >= LEVEL_HINT and not cited:
                out.append(('warning', 'MARKER_LEVEL', h.line + 1, f'"{unmark(h.title)}" marks {inside.count(m)} statements {m} and cites nothing: '
                                                                   f'mark its heading once instead'))
    return out


def arrows(text):
    """(text, markers converted): each [->], the reasoning marker typed without its arrow, written [→]."""
    lines = text.split('\n')
    kinds, _ = scan(lines)
    converted = 0
    for i, line in enumerate(lines):
        if kinds[i] != 'text':
            continue
        spans = [m.span() for m in _ASCII.finditer(mask_spans(line))]
        for a, b in reversed(spans):
            line = line[:a] + ASCII['[->]'] + line[b:]
        lines[i], converted = line, converted + len(spans)
    return '\n'.join(lines), converted


def add_rows(text, pack=None):
    """(text, rows added): a Terminology row for each marker the narrative uses and doesn't define yet,
    in the language pack's words when there is one."""
    t = pack.t if pack else (lambda s: s)
    need = [m for m in MARKERS if m in {u[2] for u in uses(text)} and m not in defined(text)]
    if not need or not numbering.section(text, 'Terminology'):
        return text, 0
    return append_rows(text, [f'| **{m}** | {t(MARKERS[m])} |' for m in need], pack), len(need)


def append_rows(text, rows, pack=None):
    """text with rows added after the Terminology table's last row, or in a new table when it has none."""
    span = numbering.section(text, 'Terminology')
    if not rows or not span:
        return text
    t = pack.t if pack else (lambda s: s)
    lines = text.split('\n')
    last_row = max((i for i in range(span[0], span[1]) if lines[i].lstrip().startswith('|')), default=None)
    if last_row is None:
        rows = [f'| {t("Term")} | {t("Definition")} |', '|---|---|'] + rows
        at = span[0] + 1
        lines[at:at] = [''] + rows
    else:
        lines[last_row + 1:last_row + 1] = rows
    return '\n'.join(lines)
