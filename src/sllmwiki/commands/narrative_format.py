"""narrative-format: check narratives against their template, and the rules every
narrative shares (design doc §4.5, §4.8, §4.10).

  sllmwiki narrative-format [<narrative.md> ...] [--fix-numbering] [--fix-citations] [--fix-style]
                     [--render-mermaid] [--json]
      Checks the given narratives, or every one in sllmwiki/narratives/:
        the # title; the template named in Metadata; the template's sections, in
        order, and its diagrams, in the narrative's language; heading numbers; the Abstract's word range and
        the body's budget; citations (numbered in order, listed, pointing at an
        existing section of a saved source); the markers; leftover <placeholders>;
        in a narrative a tag overview covers, and in the overview, Terminology rows that give only
        this narrative's context to Glossary terms: a term no Glossary holds (TERM_NOT_IN_GLOSSARY),
        a row restating the Glossary's definition or citing (SHARED_TERM_DRIFT), no line before the
        table linking the Glossary (TERMINOLOGY_LINK_MISSING, a warning); everywhere, a link to a
        tag overview's Glossary letter section instead of its Glossary section (GLOSSARY_LETTER_LINK, a warning); elsewhere, a row worded
        otherwise than the Glossary that holds its term (SHARED_TERM_DRIFT: give only the instance,
        "here, ...", or the definition word for word); a term named by an alias the Glossary lists
        after "also:" (TERM_NOT_PRIMARY: an error in Terminology, a warning in the prose); a coined
        word the template's stand_ins rules out ("knob" for weight: STAND_IN_TERM, a warning); in a tag overview,
        warnings for a Glossary row out of order or under the wrong letter or range (GLOSSARY_ORDER),
        a letter's section past 15 rows (GLOSSARY_SECTION_LONG), a Kind its guide doesn't list
        (GLOSSARY_KIND_UNKNOWN) and a shared example past 250 words (SHARED_EXAMPLE_LONG);
        lib/tagoverview.py;
        and markdown every renderer reads alike, links included.
      --fix-numbering renumbers the headings and figure captions; --fix-citations numbers citations
      1, 2, 3... by first use and rebuilds the Citations list to match, each link's target deciding what
      its number means, dropping entries no longer cited; --fix-style moves references inside their
      sentence and writes the renderer escapes. sllmwiki finish-narrative does all three, and more.
      --render-mermaid also renders each mermaid diagram with mermaid-cli through npx (fetched on first
      use, with a headless browser): an error for one that doesn't render (MERMAID_SYNTAX), a warning
      when it can't run (MERMAID_UNCHECKED).
  sllmwiki narrative-format <narrative.md> ... --stats [--json]
      The numbers lint grades a narrative's aim with: the body against its budget,
      the words, subsections, citations and markers in each section, citations
      by the authority of the sources they cite (the reading plan's grades),
      pictures, and the Appendix's ### subsections nothing outside them links to (the
      Glossary, an FAQ and the reading-order sections aside), for lint to judge.
  sllmwiki narrative-format --templates     the templates this wiki offers, with use_when, budgets and the aim lint
                                      (a bundled one's is its guide's, the skill's narratives/NAME.md)
                                      grades on; a problem with one of the wiki's own (exit 1), and a heading
                                      its language pack doesn't translate (a warning)
  sllmwiki narrative-format --new-template NAME --from BASE
                     starts the wiki's own template NAME in sllmwiki/.templates/NAME/, a copy of
                     BASE's template.md, and of its guide.md when BASE is the wiki's own (a bundled
                     guide is the skill's narratives/BASE.md), to edit; named like a bundled
                     template, it replaces it
  sllmwiki narrative-format --skeleton NAME the skeleton a new narrative starts from, in the wiki's language
                     [--language TAG]  or in another one (a BCP 47 tag, such as zh-Hans); on stderr, the body's budget
                                      and the length to draft to, 90% of it
  sllmwiki narrative-format --guide NAME    which guide to follow: the wiki's audience profile when it says
                                      something (the file Config.toml's audience names, which comes first),
                                      then the wiki's own guide.md for its own template, or the name of the
                                      skill's guide for a bundled one (the skill carries the guides, and
                                      shared.md and shared-guide.md, which every narrative follows),
                                      then the stand-in words the template rules out, each with the term
                                      to write, when its header lists stand_ins
  sllmwiki narrative-format --skeleton NAME --guide
                     both in one call: the guides, then the skeleton (issue #235)
  sllmwiki narrative-format --audience      the audience profile alone, for what isn't a narrative, such as
                                      an answer; or a line saying the wiki has none

Options: --root <wiki>. Exit code: 0 with no errors (warnings are printed),
1 with errors, 2 on a usage error.
"""

import argparse
import glob
import os
import sys

from sllmwiki.lib import audience, citations, compat, config, figures, language, layout, mermaid, numbering, templates
from sllmwiki.lib.narrativecheck import check, stats
from sllmwiki.lib.layout import Cli
from sllmwiki.lib.util import dumps, read_text, write_text

DRAFT_SHARE = 0.9  # a draft's share of the budget: writers drafted 2-3% over and then trimmed for 8-9 calls (issue #226)
cli = Cli('sllmwiki narrative-format', 'usage: sllmwiki narrative-format [<narrative.md> ...] [--fix-numbering] [--fix-citations] [--fix-style] [--render-mermaid] | --templates | --skeleton NAME [--language TAG] | --guide NAME | --audience')
def main(argv):
    p = argparse.ArgumentParser(prog='sllmwiki narrative-format', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('files', nargs='*')
    p.add_argument('--fix-numbering', action='store_true')
    p.add_argument('--fix-citations', action='store_true')
    p.add_argument('--render-mermaid', action='store_true')
    p.add_argument('--fix-style', action='store_true')
    p.add_argument('--templates', action='store_true')
    p.add_argument('--new-template', metavar='NAME')
    p.add_argument('--from', dest='base', metavar='BASE')
    p.add_argument('--skeleton', metavar='NAME')
    p.add_argument('--guide', metavar='NAME', nargs='?', const='')
    p.add_argument('--audience', action='store_true')
    p.add_argument('--language', metavar='TAG')
    p.add_argument('--stats', action='store_true')
    p.add_argument('--json', action='store_true')
    p.add_argument('--root')
    args = p.parse_args(argv)
    if args.guide == '':
        if not args.skeleton:
            cli.usage('--guide needs NAME, unless --skeleton NAME gives it')
        args.guide = args.skeleton
    root = cli.wiki(args.root)
    offered, problems = templates.available(root)

    if args.new_template:
        if not args.base:
            cli.usage('--new-template needs --from BASE, the template to start from (--templates lists them)')
        try:
            folder = templates.create(root, args.new_template, args.base)
        except templates.TemplateError as e:
            cli.fail(str(e))
        rel = os.path.relpath(folder, root).replace(os.sep, '/')
        guide = 'guide.md' if os.path.isfile(os.path.join(folder, 'guide.md')) else \
            f'guide.md, a copy of the skill\'s narratives/{args.base}.md to start from'
        print(f'started {rel}/ from {args.base}: edit template.md (its header and body sections) and {guide}, '
              f'then check it with sllmwiki narrative-format --templates and --skeleton {args.new_template}')
        return 0
    if args.templates:
        rows = [{'name': t.name, 'source': t.source, 'description': t.description, 'use_when': t.use_when,
                 'max_words': t.max_words, 'abstract_words': t.abstract_words, 'aim': t.aim,
                 'guide': os.path.relpath(t.guide, root).replace(os.sep, '/') if t.guide else f'the skill\'s narratives/{t.name}.md'}
                for t in offered.values()]
        tag = config.get(root).settings['language']
        pack = language.pack(tag)
        warnings = [f'template {t.name}: {tag} keeps "{title}" in English: translate it in {layout.TEMPLATES}/{language.FOLDER}/{tag}.md'
                    for t in offered.values() if t.source == 'wiki' and pack and pack.tag != language.DEFAULT
                    for title in templates.untranslated(t, pack)]
        if args.json:
            print(dumps({'templates': rows, 'problems': problems, 'warnings': warnings}))
        else:
            for r in rows:
                aim = f'aim: {", ".join(r["aim"])}' if r['aim'] else f'aim and guide: {r["guide"]}'
                print(f'{r["name"]} ({r["source"]}, body up to {r["max_words"]} words; {aim}): {r["description"]}. '
                      f'Use for {r["use_when"]}')
            for prob in problems:
                print(f'problem: {prob}')
            for w in warnings:
                print(f'warning: {w}')
        return 1 if problems else 0
    if args.audience or args.guide:
        profile = audience.read(root)
        for prob in audience.problems(root):
            print(f'narrative-format: {prob}', file=sys.stderr)
    if args.audience:
        print(profile or 'This wiki has no audience profile (Config.toml\'s audience): write for the readers the guides describe.')
        return 0
    if args.guide:
        if args.guide not in offered:
            cli.fail(f'no template {args.guide}; there are {", ".join(sorted(offered))}')
        guide = offered[args.guide]
        if profile:
            print(f'<!-- {audience.path(root)}: who this wiki is written for; it comes before the skill and the guides '
                  f'below -->\n{profile}\n')
        if guide.guide:
            print(f'<!-- {guide.name}/guide.md ({guide.source}): this wiki\'s own guide, in place of the skill\'s -->\n'
                  f'{read_text(guide.guide).rstrip()}\n')
        else:
            print(f'<!-- {guide.name}\'s guide is the skill\'s narratives/{guide.name}.md -->\n')
        if guide.stand_ins:
            print(f'<!-- the stand-in words {guide.name} rules out (STAND_IN_TERM): write the field\'s term instead -->\n'
                  + ''.join(f'- {w}: {t}\n' for w, t in sorted(guide.stand_ins.items())))
        if not args.skeleton:
            return 0
        print(f'<!-- the skeleton of {args.skeleton}: start the narrative from it -->')
    if args.skeleton:
        if args.skeleton not in offered:
            cli.fail(f'no template {args.skeleton}; there are {", ".join(sorted(offered))}')
        tag = args.language or config.get(root).settings['language']
        p = language.pack(tag)
        if not p:
            print(f'narrative-format: no language pack for {tag}, so the headings are English; '
                  f'add {layout.TEMPLATES}/{language.FOLDER}/{tag}.md to translate them', file=sys.stderr)
        elif p.source == 'wiki' and p.tag not in language.bundled():
            print(f'narrative-format: {p.name} is this wiki\'s own pack; the skill hasn\'t evaluated writing in it', file=sys.stderr)
        if p and p.writing:
            print(f'narrative-format: write in {p.name}: follow the Writing section of {p.path}', file=sys.stderr)
        elif p and p.source == 'bundled' and p.tag != language.DEFAULT:
            print(f'narrative-format: write in {p.name}: follow the skill\'s languages/{p.tag}.md', file=sys.stderr)
        t = offered[args.skeleton]
        print(f'narrative-format: the body\'s budget is {t.max_words:,} words, the Abstract {t.abstract_words[0]}-{t.abstract_words[1]}; '
              f'draft to about {round(t.max_words * DRAFT_SHARE, -1):,.0f}, since checking and fixing add words', file=sys.stderr)
        print(t.skeleton(tag), end='')
        return 0

    settings = config.get(root).settings
    files = args.files or sorted(glob.glob(os.path.join(root, layout.NARRATIVES, '*.md')))
    if args.stats:
        return print_stats(root, files, offered, args.json)
    results, errors = [], 0
    for f in files:
        path = f if os.path.isabs(f) else os.path.join(os.getcwd(), f)
        if not os.path.isfile(path):
            cli.fail(f'no such file: {f}')
        rel = os.path.relpath(os.path.realpath(path), os.path.realpath(root)).replace(os.sep, '/')  # real paths: /var is /private/var on macOS
        text = read_text(path)
        fixed = text
        if args.fix_numbering:
            fixed = figures.renumber(numbering.renumber(fixed)[0])[0]
        if args.fix_citations:
            fixed, n, dropped = citations.renumber(fixed)
            if n or dropped:
                print(f'renumbered {n} citation(s) in {rel}' + (f', dropped {dropped} no longer cited' if dropped else ''))
        if args.fix_style:
            fixed = compat.escape(citations.place(fixed)[0])[0]
        if fixed != text:
            write_text(path, fixed)
            print(f'fixed {rel}')
        found = check(root, rel, fixed, settings, offered) + (mermaid.render(fixed) if args.render_mermaid else [])
        for sev, code, line, msg in found:
            results.append({'file': rel, 'line': line, 'severity': sev, 'code': code, 'message': msg})
            errors += sev == 'error'
    for prob in problems:
        results.append({'file': layout.TEMPLATES, 'line': 1, 'severity': 'error', 'code': 'TEMPLATE_INVALID', 'message': prob})
        errors += 1
    if args.json:
        print(dumps({'errors': errors, 'warnings': len(results) - errors, 'findings': results}))
    else:
        for r in results:
            print(f'{r["severity"]:<8} {r["code"]:<20} {r["file"]}:{r["line"]}: {r["message"]}')
        print(f'narrative-format: {errors} error(s), {len(results) - errors} warning(s) in {len(files)} narrative(s)')
    return 1 if errors else 0


def print_stats(root, files, offered, as_json):
    rows = []
    for f in files:
        path = f if os.path.isabs(f) else os.path.join(os.getcwd(), f)
        if not os.path.isfile(path):
            cli.fail(f'no such file: {f}')
        rel = os.path.relpath(os.path.realpath(path), os.path.realpath(root)).replace(os.sep, '/')
        rows.append(stats(root, rel, read_text(path), offered))
    if as_json:
        print(dumps({'narratives': rows}))
        return 0
    for r in rows:
        c, m = r['citations'], r['markers']
        print(f'{r["file"]} ({r["template"]}): body {r["body_words"]} of {r["budget"]} words, Abstract {r["abstract_words"]}; '
              f'citations A {c["A"]}, B {c["B"]}, C {c["C"]}, ungraded {c["ungraded"]}; '
              f'markers {m["statements"]} on statements, {m["headings"]} on headings; {r["pictures"]} picture(s)')
        for s in r['sections']:
            print(f'  {s["section"]}: {s["words"]} words, {s["citations"]} citations, {s["markers"]} markers'
                  + (f', {s["subsections"]} subsections' if s['subsections'] else ''))
        if r['appendix_unlinked']:
            print(f'  Appendix subsections nothing links to: {"; ".join(r["appendix_unlinked"])}')
    return 0
