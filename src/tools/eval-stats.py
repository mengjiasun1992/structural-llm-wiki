#!/usr/bin/env python3
"""eval-stats: what each eval case cost, in time, turns, tokens and money, and how that moved (issue #226).

Usage: python3 eval-stats.py RESULTS [--baseline FILE] [--save FILE] [--json]

RESULTS is the results.json `claude plugin eval --json` writes, or a folder
holding one (the Evals workflow's artifact, or evals/results/). For each case
and arm (with the plugin, and without it when the run had a baseline) it prints
the mean over the case's runs of:

  - seconds: wall time;
  - turns: the main session's turns (a subagent's aren't counted);
  - tokens: input, cache and output tokens, from each run's trace: the "result"
    event's modelUsage, which counts every model the run used, subagents
    included (its usage counts the main session only, the fallback); "-" when no
    trace is found. A trace is
    looked for at the run's tracePath, then in a traces/ folder beside
    results.json, named after the run's folder (as the Evals workflow saves them);
  - cost: dollars, judge included.

--baseline FILE compares with a baseline --save wrote: each mean's change in
percent, and a case or arm the baseline doesn't have marked new. --save FILE
writes this run's means as a baseline, to keep with the change it measures.

Exit code: 0, or 2 on a usage error or a results file it can't read.
"""

import sys

sys.dont_write_bytecode = True

import argparse  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402

METRICS = ('seconds', 'turns', 'tokens', 'cost')


def _find(path):
    if os.path.isdir(path):
        path = os.path.join(path, 'results.json')
    with open(path, encoding='utf-8') as f:
        return path, json.load(f)


def _trace(results_path, trace_path):
    """The trace file for a run, or None."""
    if not trace_path:
        return None
    if os.path.isfile(trace_path):
        return trace_path
    folder = os.path.basename(os.path.dirname(os.path.dirname(trace_path)))  # <run folder>/out/trace.jsonl
    saved = os.path.join(os.path.dirname(results_path), 'traces', folder + '.jsonl')
    return saved if os.path.isfile(saved) else None


def tokens(trace):
    """Input, cache and output tokens from a trace's last "result" event, subagents' included, or None."""
    result = None
    with open(trace, encoding='utf-8') as f:
        for line in f:
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if isinstance(event, dict) and event.get('type') == 'result':
                result = event
    if result is None:
        return None
    models = result.get('modelUsage')
    if isinstance(models, dict) and models:
        return sum(m.get(k) or 0 for m in models.values() for k in ('inputTokens', 'cacheCreationInputTokens', 'cacheReadInputTokens', 'outputTokens'))
    usage = result.get('usage')
    if not isinstance(usage, dict):
        return None
    return sum(usage.get(k) or 0 for k in ('input_tokens', 'cache_creation_input_tokens', 'cache_read_input_tokens', 'output_tokens'))


def _mean(values):
    values = [v for v in values if v is not None]
    return round(sum(values) / len(values), 2) if values else None


def stats(results_path, results):
    """{case: {arm: {'runs': n, 'seconds': …, 'turns': …, 'tokens': … or None, 'cost': …}}}."""
    out = {}
    for case in results.get('cases') or []:
        for arm, runs in sorted((case.get('arms') or {}).items()):
            if not runs:
                continue
            found = [_trace(results_path, r.get('tracePath')) for r in runs]
            out.setdefault(case['name'], {})[arm] = {
                'runs': len(runs),
                'seconds': _mean([r.get('durationSeconds') for r in runs]),
                'turns': _mean([r.get('turns') for r in runs]),
                'tokens': _mean([tokens(t) if t else None for t in found]),
                'cost': _mean([(r.get('costUsd') or 0) + (r.get('judgeCostUsd') or 0) for r in runs]),
            }
    return out


def compare(now, base):
    """{case: {arm: {metric: percent change, or None}}}, or 'new' for what the baseline lacks."""
    out = {}
    for case, arms in now.items():
        for arm, m in arms.items():
            b = (base.get(case) or {}).get(arm)
            if b is None:
                out.setdefault(case, {})[arm] = 'new'
                continue
            out.setdefault(case, {})[arm] = {k: (round((m[k] - b[k]) * 100 / b[k]) if m.get(k) is not None and b.get(k) else None)
                                             for k in METRICS}
    return out


FORMATS = {'seconds': '{:.0f}', 'turns': '{:.1f}', 'tokens': '{:,.0f}', 'cost': '{:.2f}'}


def _cell(metric, value, change):
    text = '-' if value is None else FORMATS[metric].format(value)
    if change is not None:
        text += f' ({change:+d}%)'
    return text


def table(now, changes=None):
    rows = ['| Case | Arm | Runs | Seconds | Turns | Tokens | Cost ($) |', '|---|---|---|---|---|---|---|']
    for case in sorted(now):
        for arm, m in now[case].items():
            c = (changes or {}).get(case, {}).get(arm)
            cells = [_cell(k, m[k], c.get(k) if isinstance(c, dict) else None) for k in METRICS]
            rows.append(f'| {case}{" (new)" if c == "new" else ""} | {arm} | {m["runs"]} | ' + ' | '.join(cells) + ' |')
    return '\n'.join(rows)


def main(argv):
    p = argparse.ArgumentParser(prog='eval-stats.py', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('results')
    p.add_argument('--baseline')
    p.add_argument('--save')
    p.add_argument('--json', action='store_true')
    args = p.parse_args(argv)
    try:
        path, results = _find(args.results)
        now = stats(path, results)
        base = _find(args.baseline)[1] if args.baseline else None
    except (OSError, ValueError) as e:
        print(f'eval-stats: {e}', file=sys.stderr)
        return 2
    changes = compare(now, base) if base is not None else None
    if args.save:
        with open(args.save, 'w', encoding='utf-8') as f:
            json.dump(now, f, indent=2, sort_keys=True)
            f.write('\n')
    if args.json:
        print(json.dumps({'stats': now, 'changes': changes} if changes is not None else {'stats': now}, indent=2, sort_keys=True))
    else:
        print(table(now, changes))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
