"""Three-way merge of tags.yaml and the two manifests, entry by entry, for sllmwiki publish sync (issue #226).

Two runs in parallel each add entries to the same files, so git's line merge conflicts where the
entries meet, though no entry changed on both sides. Each file is a mapping of top-level keys (a
tag, a source's or a narrative's slug), so it is merged by key, each entry's text kept as written,
never re-serialized:

  - an entry only one side changed (added, edited or removed) takes that side's;
  - an entry both sides changed the same way is kept once;
  - an entry both sides changed differently is a conflict, left for the agent.

The merged file keeps our entries in our order, then the entries only theirs has, in their order.
"""

import re

from . import wikiyaml

_KEY = re.compile(r'(?:[A-Za-z0-9_.-]+|"[^"\n]+")\s*:')


def blocks(text):
    """(the header before the first entry, {key: the entry's text}) in file order."""
    lines = text.split('\n')
    starts = [i for i, line in enumerate(lines) if _KEY.match(line)]
    if not starts:
        return text, {}
    header = '\n'.join(lines[:starts[0]])
    out = {}
    for n, start in enumerate(starts):
        end = starts[n + 1] if n + 1 < len(starts) else len(lines)
        key = lines[start].split(':', 1)[0].strip().strip('"')
        out[key] = '\n'.join(lines[start:end]).rstrip('\n')
    return header, out


def merge(base, ours, theirs):
    """(the merged text, [keys both sides changed differently]); a conflicted key keeps our entry."""
    (bh, b), (oh, o), (th, t) = blocks(base or ''), blocks(ours), blocks(theirs)
    header = th if oh == bh else oh
    conflicts, merged = [], {}
    for key in list(o) + [k for k in t if k not in o]:
        mine, yours, was = o.get(key), t.get(key), b.get(key)
        if mine == yours or yours == was:
            pick = mine
        elif mine == was:
            pick = yours
        else:
            conflicts.append(key)
            pick = mine
        if pick is not None:
            merged[key] = pick
    text = header.rstrip('\n') + ('\n\n' if header.strip() else '') + '\n\n'.join(merged.values()) + '\n'
    wikiyaml.parse(text)  # a merge that doesn't read back fails loudly, never silently
    return text, conflicts
