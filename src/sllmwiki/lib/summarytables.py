"""A step's summary tables, built from what the run recorded and the judgment the agent gives (issue #231).

sllmwiki publish summary and publish commit pass each step's summary through build(), which reads the
structured field its step takes, renders the step's table from it and the manifests, and appends the
table to the body, so the agent never copies recorded data into markdown or numbers findings by hand:

  ingest      "sources": {"<slug>": "<why chosen, or kept as a link>"}
              -> slug, kind, words, license (from the manifest), why
  smes        "smes": {"<tag>": {"<person>": "<the question to ask them>"}}
              -> tag, person, evidence (from tags.yaml), question
  tags        "questions": [{"question": ..., "primary": [...], "supporting": [...]}]
              -> question, primary and supporting tags, each one new on this branch marked "(new)";
                 and a checklist item per question naming its tags
  lint        "aims": [{"narrative", "axis", "grade": met|partly|missed, "evidence"}]
              -> narrative, axis, grade, evidence
              "findings": [{"severity": H|M|L, "narrative", "line", "finding", "fixed": true|false}]
              -> numbered H1, H2, M1, L1, ... in that order; number, where, finding, fixed or decision;
                 each finding not fixed is added to the decisions with its number

A summary without these fields is kept as given.
"""

import os

from . import language, layout, manifest, search, tagtree

SEVERITIES = ('H', 'M', 'L')
GRADES = ('met', 'partly', 'missed')


class SummaryError(ValueError):
    pass


def cell(value):
    """A table cell: one line, its pipes escaped."""
    return ' '.join(str(value if value is not None else '').split()).replace('|', '\\|')


def table(head, rows):
    out = ['| ' + ' | '.join(head) + ' |', '|' + '---|' * len(head)]
    return '\n'.join(out + ['| ' + ' | '.join(cell(v) for v in r) + ' |' for r in rows])


def _mapping(data, key, what):
    value = data.get(key)
    if not isinstance(value, dict) or not value:
        raise SummaryError(f'"{key}" is {what}')
    return value


def sources(root, given):
    recorded = manifest.load(root, 'sources')
    unknown = [s for s in given if s not in recorded]
    if unknown:
        raise SummaryError(f'"sources" names no source {", ".join(unknown)}')
    rows = []
    for slug, why in given.items():
        e = recorded[slug]
        rel = layout.in_content(e['file']) if e.get('file') else None
        words = language.words(search.read_file(root, rel)) if rel and os.path.isfile(os.path.join(root, rel)) else None
        rows.append((slug, e.get('kind', ''), f'{words:,}' if words is not None else '-', e.get('license', ''), why))
    return table(('Source', 'Kind', 'Words', 'License', 'Why'), rows)


def smes(root, given):
    tags = manifest.load(root, 'tags')
    rows = []
    for tag, people in given.items():
        if tag not in tags:
            raise SummaryError(f'"smes" names no tag {tag}')
        if not isinstance(people, dict):
            raise SummaryError(f'"smes"\'s {tag} is {{"<person>": "<question>"}}')
        evidence = dict(e.split(':', 1) for e in tags[tag].get('smes') or [] if ':' in e)
        for person, question in people.items():
            if person not in evidence:
                raise SummaryError(f'{person} isn\'t an SME of {tag}: record them first (sllmwiki manifest put-tag {tag} --smes …)')
            rows.append((tag, person, evidence[person].strip(), question))
    return table(('Tag', 'Person', 'Evidence', 'Question'), rows)


def questions(root, given):
    if not isinstance(given, list) or not given:
        raise SummaryError('"questions" is [{"question": ..., "primary": [...], "supporting": [...]}, ...]')
    tags, added = manifest.load(root, 'tags'), set(tagtree.added(root, tagtree.load(root))[0])
    rows, items = [], []
    for q in given:
        if not isinstance(q, dict) or not isinstance(q.get('question'), str) or not q.get('primary'):
            raise SummaryError('each of "questions" has a "question" and its "primary" tags')
        primary, supporting = list(q['primary']), list(q.get('supporting') or [])
        unknown = [t for t in primary + supporting if t not in tags]
        if unknown:
            raise SummaryError(f'"questions" names no tag {", ".join(unknown)}')
        mark = lambda ts: ', '.join(t + (' (new)' if t in added else '') for t in ts)  # noqa: E731
        rows.append((q['question'], mark(primary), mark(supporting) or '-'))
        items.append(f'{q["question"]}: {", ".join(primary)}' + (f'; supporting {", ".join(supporting)}' if supporting else ''))
    return table(('Question', 'Primary', 'Supporting'), rows), items


def aims(given):
    if not isinstance(given, list):
        raise SummaryError('"aims" is [{"narrative", "axis", "grade", "evidence"}, ...]')
    for a in given:
        if not isinstance(a, dict) or a.get('grade') not in GRADES or not a.get('narrative') or not a.get('axis'):
            raise SummaryError(f'each of "aims" has a narrative, an axis and a grade: {", ".join(GRADES)}')
    return table(('Narrative', 'Axis', 'Grade', 'Evidence'), [(a['narrative'], a['axis'], a['grade'], a.get('evidence', '')) for a in given])


def findings(given):
    """(the table, [decisions]): each finding numbered by severity, in the order given within one."""
    if not isinstance(given, list):
        raise SummaryError('"findings" is [{"severity", "narrative", "line", "finding", "fixed"}, ...]')
    for f in given:
        if not isinstance(f, dict) or f.get('severity') not in SEVERITIES or not f.get('finding') or not isinstance(f.get('fixed'), bool):
            raise SummaryError('each of "findings" has a severity (H, M or L), the finding, and "fixed": true or false')
    rows, decisions = [], []
    for sev in SEVERITIES:
        for n, f in enumerate((f for f in given if f['severity'] == sev), 1):
            where = f'{f.get("narrative", "")}:{f["line"]}' if f.get('line') else f.get('narrative', '')
            rows.append((f'{sev}{n}', where, f['finding'], 'fixed' if f['fixed'] else 'decision'))
            if not f['fixed']:
                decisions.append(f'{sev}{n} ({where}): {cell(f["finding"])}')
    return table(('#', 'Where', 'Finding', 'Fixed or decision'), rows), decisions


def build(root, step, data):
    """The summary with its step's tables appended to the body, and the checklist items and decisions they add."""
    parts, checklist, decisions = [], [], []
    if step == 'ingest' and 'sources' in data:
        parts.append(sources(root, _mapping(data, 'sources', '{"<slug>": "<why>", ...}')))
    elif step == 'smes' and 'smes' in data:
        parts.append(smes(root, _mapping(data, 'smes', '{"<tag>": {"<person>": "<question>"}, ...}')))
    elif step == 'tags' and 'questions' in data:
        t, checklist = questions(root, data['questions'])
        parts.append(t)
    elif step == 'lint' and ('aims' in data or 'findings' in data):
        if 'aims' in data:
            parts.append(aims(data['aims']))
        if 'findings' in data:
            t, decisions = findings(data['findings'])
            parts.append(t)
    if not parts:
        return data
    body = '\n\n'.join([(data.get('body') or '').strip()] + parts).strip()
    out = dict(data, body=body)
    out['checklist'] = list(dict.fromkeys(list(data.get('checklist') or []) + checklist))
    out['decisions'] = list(dict.fromkeys(list(data.get('decisions') or []) + decisions))
    return out
