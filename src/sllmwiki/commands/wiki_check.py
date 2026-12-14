"""wiki-check: is the wiki consistent? (design doc §4, §7.2)

  sllmwiki wiki-check [--fix] [--json] [--visibility public|private] [--root <wiki>]

Errors:
  CONFIG_INVALID            Config.toml has a problem
                            (warning; rerun /sllmwiki:init, which moves them)
  LANGUAGE_PACK_INVALID     a language pack in sllmwiki/.templates/languages/ can't be read
  LANGUAGE_PACK             Config.toml's language has no pack, so headings stay English (warning)
  AUDIENCE_TOO_LONG         the audience profile (the file Config.toml's audience names) is over its 1000 words
  TEMPLATE_INVALID          one of the wiki's templates in sllmwiki/.templates/ doesn't load (so it isn't
                            offered), or Config.toml sets budgets for a template there isn't
  YAML_INVALID              tags.yaml or a manifest can't be read
  MISSING_FIELD, UNKNOWN_FIELD, BAD_TYPE, BAD_VALUE, BAD_ENTRY
                            an entry doesn't match the schema (lib/schema.py)
  UNKNOWN_PARENT, TAG_CYCLE, UNKNOWN_TAG
                            the tag tree is broken, or a manifest names a tag that isn't one
  SOURCE_UNRECORDED, SOURCE_MISSING, NARRATIVE_UNRECORDED, NARRATIVE_MISSING, FILE_NAME
                            a file and its manifest entry don't match
  PIN_UNKNOWN               a narrative is pinned to a source that isn't recorded or has no copy
  SOURCE_ATTRIBUTION        a saved source lacks its footer, or the footer's URL isn't its recorded URL
  SOURCE_POLICY             a saved copy the source policy doesn't allow (design doc §4.7)
  VISIBILITY_MISMATCH       Config.toml declares visibility = "private", but the repository is public
  INDEX_OUTDATED, TAG_PAGE_OUTDATED, TAG_PAGE_ORPHAN
                            a generated page is out of date (--fix rewrites it)
  READING_ORDER_OUTDATED    a narrative's Before you read, Where to go next or Read first line
                            isn't what its prerequisites give (--fix rewrites it)
  TAG_OVERVIEW_LIST_OUTDATED
                            a tag overview's list of the narratives it covers, in its Overview,
                            isn't what the manifest gives (--fix rewrites it)
  TERM_NAME_CLASH           one name two Glossary rows, in one tag overview or two, define differently:
                            give each a precise name (lib/tagoverview.py)
  PREREQUISITE_UNKNOWN, PREREQUISITE_CYCLE
                            a recorded prerequisite that is no narrative; narratives that are,
                            through their prerequisites, each other's
  NARRATIVE_ANCHOR          a link to a section of another narrative that isn't there
                            (--fix repairs one whose section was only renumbered)
  BOOK_LINK, BOOK_CYCLE, BOOK_FIGURE
                            what the wiki shows but its book can't (docs/book_design.md §7):
                            a link to a section the narrative lacks, or to its Metadata,
                            or to a narrative with no chapter; narratives built on each
                            other in a cycle
  WIKILINK, HIGHLIGHT, CALLOUT, DOLLAR_MATH, LINK_PATH, ...
                            on any page under sllmwiki/ but the sources, markdown a
                            renderer would show wrong: GitHub, Obsidian or a book
                            (lib/compat.py; their warnings are warnings here too)
  SMES_RANKED               a tag's SME entry scores, ranks or numbers the people it names (lib/smes.py)
  MERMAID_RELATIVE_CLICK    on the same pages, a mermaid click link that isn't an https:// URL:
                            GitHub draws mermaid on another host, so it breaks there
  MD001, MD038, MD051, ...  markdownlint's rules, as the wiki's CI runs them on every .md file but the
                            sources and .templates/ (lib/markdownlint.py; needs Node's npx)
Warnings:
  MARKDOWNLINT_SKIPPED      markdownlint couldn't run here (no Node, or offline): CI still runs it;
                            SLLMWIKI_MARKDOWNLINT=off skips it on purpose
  NARRATIVE_SOURCE_CHANGED  a narrative was built on an older version of a source: recheck it
  NARRATIVE_BASE_CHANGED    a narrative it builds on changed since, or is gone: recheck the wording it reuses
  PREREQUISITE_CHANGED      a narrative it needs read first changed since: check it still explains what it uses
  PREREQUISITE_INDIRECT     a prerequisite listed as direct that another of its prerequisites already needs
  SOURCE_UPSTREAM_CHANGED   check-upstream found the original changed: re-ingest it
  ABSTRACT_DRAFT            a source still has its starter abstract
  PAGE_HANDWRITTEN          a page where a generated one would go, left alone
  FIGURE_UNUSED             a figure in narratives/figures/ that no narrative shows
  TERM_NOT_SHARED           a term two or more narratives under a tag overview define in their
                            Terminology that no Glossary holds (lib/tagoverview.py)
  AREA_WITHOUT_OVERVIEW     3 or more terms defined again across 4 or more narratives meet at a tag
                            no tag overview covers: start one (sllmwiki tag-tree domains lists
                            the terms, and more)
  GLOSSARY_DUPLICATE        a term two tag overviews' Glossaries both hold: keep it in one, link it from the other
  TAG_OTHER_ROOT            a tag most of whose narratives sit under another root: a reader may not
                            look for it where it is (sllmwiki tag-tree review lists it, and more)

--visibility stands for who can see the wiki, as CI knows it; otherwise
Config.toml's visibility decides, and a wiki with a remote and none declared
counts as public. Exit code: 0 with no
errors, 1 with errors, 2 on a usage error.
"""

import argparse
import os

from sllmwiki.lib import audience, book, compat, domains, markdownlint, config, figures, footer, language, layout, manifest, mermaid, policy, prerequisites, schema, smes, tagoverview, tagtree, templates, wikiindex, wikiyaml, xrefs
from sllmwiki.lib.layout import Cli
from sllmwiki.lib.util import dumps, read_bytes, read_text, source_hash

cli = Cli('sllmwiki wiki-check', 'usage: sllmwiki wiki-check [--fix] [--json] [--visibility public|private]')


def check(root, fix=False, seen_by=None):
    """[(severity, code, file, message)] for the whole wiki; with fix, the generated pages are rewritten first."""
    out = []
    add = out.append
    for p in config.problems(root):
        add(('error', 'CONFIG_INVALID', layout.CONFIG, p))
    settings = config.get(root).settings
    for p in language.use(root):
        add(('error', 'LANGUAGE_PACK_INVALID', f'{layout.TEMPLATES}/{language.FOLDER}', p))
    for p in audience.problems(root):
        add(('error', 'AUDIENCE_TOO_LONG', audience.path(root), p))
    for p in templates.available(root)[1]:
        name = p.split(':', 1)[0].split()[-1]
        add(('error', 'TEMPLATE_INVALID', layout.CONFIG if p.startswith('Config.toml') else f'{layout.TEMPLATES}/{name}', p))
    if not language.pack(settings['language']):
        add(('warning', 'LANGUAGE_PACK', layout.CONFIG, f'no language pack for {settings["language"]}: narratives\' headings stay English; '
                                                       f'add {layout.TEMPLATES}/{language.FOLDER}/{settings["language"]}.md to translate them'))
    data = {}
    for kind in ('tags', 'sources', 'narratives'):
        rel = manifest.FILES[kind]
        try:
            data[kind] = manifest.load(root, kind)
        except wikiyaml.YamlError as e:
            add(('error', 'YAML_INVALID', rel, str(e)))
            data[kind] = {}
            continue
        for f in schema.validate(kind, data[kind], rel):
            add(('error', f['code'], rel, f['message']))
    if any(f[1] == 'YAML_INVALID' for f in out):
        return out  # the rest reads these files
    for tag, entry in data['tags'].items():
        for _, msg in smes.check_entries((entry or {}).get('smes') or []):
            add(('error', smes.CODE, layout.TAGS, f'{tag}: {msg}'))
    tree = tagtree.Tree(data['tags'], data['sources'], data['narratives'])
    for code, _, msg in tree.problems():
        add(('error', code, layout.TAGS, msg))
    if not tree.problems():
        for code, _, msg in tree.review():
            if code == 'TAG_OTHER_ROOT':  # a tag with no narrative yet is normal mid-way: tag-tree review lists those
                add(('warning', code, layout.TAGS, msg))

    sources, narratives = data['sources'], data['narratives']
    saved = {f for f in os.listdir(os.path.join(root, layout.SOURCES))} if os.path.isdir(os.path.join(root, layout.SOURCES)) else set()
    recorded_files = {os.path.basename(e['file']) for e in sources.values() if e.get('file')}
    for name in sorted(saved - recorded_files - {'manifest.yaml'}):
        if name.endswith('.md'):
            add(('error', 'SOURCE_UNRECORDED', f'{layout.SOURCES}/{name}', f'{name} isn\'t in the sources manifest; save sources with sllmwiki fetch-source'))
    seen = seen_by or (policy.observed(root) if any(e.get('file') for e in sources.values()) else 'private')
    why = policy.mismatch(seen, settings['visibility'])
    if why:
        add(('error', 'VISIBILITY_MISMATCH', layout.CONFIG, why))
    seen_by = policy.resolve(seen, settings['visibility'])
    for slug, e in sources.items():
        if e.get('upstream_changed'):
            add(('warning', 'SOURCE_UPSTREAM_CHANGED', layout.SOURCES_MANIFEST, f'{slug}: the original changed on {e["upstream_changed"]}; re-ingest it (sllmwiki fetch-source --refresh)'))
        if e.get('abstract_draft'):
            add(('warning', 'ABSTRACT_DRAFT', layout.SOURCES_MANIFEST, f'{slug}: still the starter abstract; read it and run sllmwiki manifest set-abstract'))
        if not e.get('file'):
            continue
        rel = layout.in_content(e['file'])
        if os.path.basename(e['file']) != f'{slug}.md':
            add(('error', 'FILE_NAME', rel, f'{slug}: its file should be sources/{slug}.md'))
        if not os.path.isfile(os.path.join(root, rel)):
            add(('error', 'SOURCE_MISSING', rel, f'{slug}: no saved file {rel}'))
            continue
        foot = footer.read(read_bytes(os.path.join(root, rel)))
        if not foot or foot['url'] != e.get('url'):
            add(('error', 'SOURCE_ATTRIBUTION', rel, f'{slug}: its footer must give its URL, {e.get("url")} (sllmwiki fetch-source --refresh rewrites it)'))
        ok, why = policy.may_copy(settings['source_copies'], seen_by, e.get('license'), e.get('permission'))
        if not ok:
            add(('error', 'SOURCE_POLICY', rel, f'{slug}: {why}; keep a link instead: sllmwiki manifest put-source {slug} --kind link --drop-copy'))

    folder = os.path.join(root, layout.NARRATIVES)
    written = {f[:-3] for f in os.listdir(folder) if f.endswith('.md')} if os.path.isdir(folder) else set()
    for slug in sorted(written - set(narratives)):
        add(('error', 'NARRATIVE_UNRECORDED', f'{layout.NARRATIVES}/{slug}.md', f'{slug} isn\'t recorded; run sllmwiki finish-narrative {slug}'))
    for slug, e in narratives.items():
        if slug not in written:
            add(('error', 'NARRATIVE_MISSING', layout.NARRATIVES_MANIFEST, f'{slug}: no file {layout.NARRATIVES}/{slug}.md'))
        for src, pin in (e.get('read') or {}).items():
            s = sources.get(src)
            if not s or not s.get('file'):
                add(('error', 'PIN_UNKNOWN', layout.NARRATIVES_MANIFEST, f'{slug}: read {src}, which isn\'t a saved source'))
                continue
            path = os.path.join(root, layout.in_content(s['file']))
            if os.path.isfile(path) and source_hash(read_bytes(path)) != pin:
                add(('warning', 'NARRATIVE_SOURCE_CHANGED', f'{layout.NARRATIVES}/{slug}.md',
                     f'{slug} was built on an older version of {src}: lint it against the new one'))
        for base, pin in (e.get('built_on') or {}).items():
            path = os.path.join(root, layout.NARRATIVES, f'{base}.md')
            if not os.path.isfile(path) or not manifest.pin_matches(read_text(path), pin):
                add(('warning', 'NARRATIVE_BASE_CHANGED', f'{layout.NARRATIVES}/{slug}.md',
                     f'{slug} builds on {base}, which ' + ('changed since' if os.path.isfile(path) else 'is gone')
                     + ': recheck the wording it reuses, and lint it'))

    out += prerequisites.check(root, narratives)
    out += prerequisites.sync(root, fix)[0]  # before the links: a new Appendix renumbers the sections after it
    out += tagoverview.sync(root, fix)[0]
    out += tagoverview.unshared(root)
    out += domains.unconsolidated(root)
    out += tagoverview.clashes(root)
    out += figures.unused(root)
    out += xrefs.check_all(root, fix)
    out += book.check(root)
    findings, changed = wikiindex.sync(root, fix)
    out += [(sev, code, rel, msg) for sev, code, rel, msg in findings if not (fix and rel in changed)]
    for rel in pages(root):  # after --fix, so a page it regenerates is checked as it now is
        text = read_text(os.path.join(root, rel))
        for sev, code, line, msg in (compat.check(text) + compat.check_links(text, os.path.dirname(os.path.join(root, rel)), root)
                                     + mermaid.check_clicks(text)):
            out.append((sev, code, f'{rel}:{line}', msg))
    out += markdownlint.run(root)  # as the wiki's CI runs it, after --fix
    return out


def pages(root):
    """Every markdown page under sllmwiki/ but the saved sources (verbatim), the templates (skeletons, not pages)
    and hidden folders such as .obsidian."""
    out = []
    for folder, dirs, files in os.walk(os.path.join(root, layout.CONTENT)):
        rel_dir = os.path.relpath(folder, root).replace(os.sep, '/')
        dirs[:] = sorted(d for d in dirs if not d.startswith('.') and f'{rel_dir}/{d}' not in (layout.SOURCES, layout.TEMPLATES))
        out += [f'{rel_dir}/{f}' for f in sorted(files) if f.endswith('.md')]
    return out


def main(argv):
    p = argparse.ArgumentParser(prog='sllmwiki wiki-check', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--fix', action='store_true')
    p.add_argument('--json', action='store_true')
    p.add_argument('--visibility', choices=['public', 'private'])
    p.add_argument('--root')
    args = p.parse_args(argv)
    root = cli.wiki(args.root)
    found = check(root, args.fix, args.visibility)
    errors = sum(1 for f in found if f[0] == 'error')
    if args.json:
        print(dumps({'errors': errors, 'warnings': len(found) - errors,
                     'findings': [dict(zip(('severity', 'code', 'file', 'message'), f)) for f in found]}))
    else:
        for sev, code, rel, msg in found:
            print(f'{sev:<8} {code:<26} {rel}: {msg}')
        print(f'wiki-check: {errors} error(s), {len(found) - errors} warning(s)')
    return 1 if errors else 0
