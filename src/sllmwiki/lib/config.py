"""A wiki's settings and add-ons: the optional sllmwiki/Config.toml (design doc §4.9).

    [structural-llm-wiki-settings]
    source_copies = "allow"     # or "links-only"
    audience = "sllmwiki/.templates/audience.md"  # the audience profile; "": none
    visibility = ""             # or "private" or "public"
    max_quote_words = 50
    smes_exclude = []
    markers = true
    reader_annotations = false
    picture_formats = ["mermaid", "svg", "png"]
    language = "en"

    [structural-llm-wiki-templates.technical_brief_overview]
    max_words = 3000
    abstract_words = [150, 300]

    [structural-llm-wiki-addons]
    obsidian = false

    [structural-llm-wiki-release]
    pdf_book = true
    epub_book = false
    html_book = false
    title = ""
    author = ""
    create = ""

    [structural-llm-wiki-review]
    enabled = true
    publish = ""
    checks = "local"
    browse = ""

Every setting has a default, so the file is optional. Tables whose names don't
start with structural-llm-wiki- belong to other tools and are left alone; a
problem in ours makes load() raise ConfigError, which wiki-check reports as
CONFIG_INVALID and the scripts that write refuse to run on. Whether a template
named here exists is lib/templates.py's to check.
"""

import difflib
import os
import posixpath

from . import language, schema
from .layout import AUDIENCE, CONFIG, CONTENT
from .toml import TomlError, loads
from .util import read_text

PREFIX = 'structural-llm-wiki-'
SETTINGS = PREFIX + 'settings'
TEMPLATES = PREFIX + 'templates'
ADDONS = PREFIX + 'addons'
RELEASE = PREFIX + 'release'
REVIEW = PREFIX + 'review'

DEFAULTS = {
    'source_copies': 'allow',  # "allow": private wikis keep copies, public ones only openly licensed; "links-only": none
    'visibility': '',          # who can see the wiki: "private" or "public"; "": unknown, which counts as public (lib/policy.py)
    'audience': AUDIENCE,      # the audience profile's path in the repository, kept out of the Obsidian vault; "": none
    'max_quote_words': 50,     # the longest quotation a narrative may take from a source
    'smes_exclude': [],        # people and bots never listed as SMEs
    'markers': True,           # the [→] and [?] markers (design doc §4.10)
    'reader_annotations': False,  # readers' annotations, [* date username] quote blocks at a section's end (design doc §4.10.1)
    'picture_formats': ['mermaid', 'svg', 'png'],  # the kinds of picture a narrative may use (design doc §4.5.3)
    'max_pictures': 5,         # pictures in one narrative, at most; 0: none
    'max_image_kb': 100,       # an SVG or PNG figure's size, at most
    'language': 'en',          # the language narratives are written in, a BCP 47 tag; sources keep their own (lib/language.py)
}
SOURCE_COPIES = ('allow', 'links-only')
PICTURE_FORMATS = ('mermaid', 'svg', 'png')  # mermaid diagrams, and the figures GitHub, Obsidian and the books all show
TEMPLATE_KEYS = ('max_words', 'abstract_words')
ADDON_DEFAULTS = {
    'obsidian': False,  # init writes sllmwiki/.obsidian/graph.json (design doc §4.8)
}
RELEASE_DEFAULTS = {  # what a release attaches (docs/book_design.md §3)
    'pdf_book': True,    # a PDF: share, print, read anywhere
    'epub_book': False,  # an EPUB: e-readers and phones
    'html_book': False,  # one self-contained HTML file, for a browser
    'title': '',         # the book's title; empty: the repository's name
    'author': '',        # its author; empty: the title
    'create': '',        # the command that creates a release, with {version}, {commit}, {title} and {notes}; "": hand off
}

REVIEW_DEFAULTS = {  # how a run posts its review (docs/any_git_host_design.md), the owner's answer in init
    'enabled': True,  # false: post none; the description, its checklist unticked, goes in a final commit
    'publish': '',    # the command, with {base}, {branch}, {title} and {body} filled in; "": hand off to the owner
    'checks': 'local',  # "local": publish pr runs sllmwiki ci before posting; "auto": the wiki's CI runs it on every review
    'browse': '',     # a file's web page on the default branch, with {path}: the index's map links to the tag pages; "": no links
}
CHECKS = ('local', 'auto')


class ConfigError(Exception):
    def __init__(self, problems):
        super().__init__('; '.join(problems))
        self.problems = problems


class Config:
    """settings: DEFAULTS merged with the file; templates: {name: {max_words, abstract_words}}
    for the keys the file sets; addons: ADDON_DEFAULTS merged with the file; release:
    RELEASE_DEFAULTS merged with the file; review: REVIEW_DEFAULTS merged with the file."""

    def __init__(self, settings=None, templates=None, addons=None, release=None, review=None):
        self.settings = {**DEFAULTS, **(settings or {})}
        self.templates = templates or {}
        self.addons = {**ADDON_DEFAULTS, **(addons or {})}
        self.release = {**RELEASE_DEFAULTS, **(release or {})}
        self.review = {**REVIEW_DEFAULTS, **(review or {})}

    def book_formats(self):
        """The formats a release builds: 'html' for html_book, and so on."""
        return [key[:-len('_book')] for key, on in self.release.items() if key.endswith('_book') and on]


def audience_problem(path):
    """What's wrong with a path for the audience profile, or None: a markdown file in the repository,
    outside the Obsidian vault (sllmwiki/, where a hidden folder such as .templates/ is left out) and so
    outside the notes and tags."""
    parts = posixpath.normpath(path.replace('\\', '/')).split('/')
    if path.startswith(('/', '\\')) or ':' in parts[0] or parts[0] == '..':
        return 'must be a path in the repository, relative to its root'
    if not path.endswith('.md'):
        return 'must be a markdown file (.md)'
    if parts[0] == CONTENT and not any(part.startswith('.') for part in parts[1:]):
        return f'must stay out of the Obsidian vault and its notes and tags: outside {CONTENT}/, or in a hidden folder such as {AUDIENCE}'
    return None


def _hint(key, known):
    near = difflib.get_close_matches(key, known, n=1)
    return f' (did you mean {near[0]}?)' if near else f' (known: {", ".join(known)})'


def _kind(value):
    return {bool: 'true or false', int: 'a whole number', str: 'a string', list: 'a list', dict: 'a table'}[type(value)]


def _settings(table, problems):
    out = {}
    for key, value in table.items():
        where = f'{SETTINGS}.{key}'
        if key not in DEFAULTS:
            problems.append(f'unknown setting {where}{_hint(key, list(DEFAULTS))}')
        elif type(value) is not type(DEFAULTS[key]):
            problems.append(f'{where} must be {_kind(DEFAULTS[key])}')
        elif key == 'source_copies' and value not in SOURCE_COPIES:
            problems.append(f'{where} must be "allow" or "links-only", not {value!r}')
        elif key == 'visibility' and value not in ('', 'private', 'public'):
            problems.append(f'{where} must be "private", "public" or "", not {value!r}')
        elif key == 'audience' and value and audience_problem(value):
            problems.append(f'{where} {audience_problem(value)}, not {value!r}')
        elif key in ('max_quote_words', 'max_image_kb') and value < 1:
            problems.append(f'{where} must be a positive whole number')
        elif key == 'max_pictures' and value < 0:
            problems.append(f'{where} must be a whole number, 0 or more')
        elif key == 'picture_formats' and not all(v in PICTURE_FORMATS for v in value):
            problems.append(f'{where} must list some of {", ".join(repr(f) for f in PICTURE_FORMATS)}, not {value!r}')
        elif key == 'language' and not language.TAG.match(value):
            problems.append(f'{where} must be a language tag, such as "en" or "zh-Hans", not {value!r}')
        elif key == 'smes_exclude' and not all(isinstance(v, str) and v.strip() for v in value):
            problems.append(f'{where} must list names, such as ["@alice", "dependabot"]')
        else:
            out[key] = value
    return out


def _templates(table, problems):
    out = {}
    for name, keys in table.items():
        where = f'[{TEMPLATES}.{name}]'
        if not isinstance(keys, dict):
            problems.append(f'{TEMPLATES}.{name} must be a table, {where}, with a template\'s max_words and abstract_words')
            continue
        if not schema.TEMPLATE.match(name):
            problems.append(f'{where}: a template name is lowercase letters, digits, _ and -')
            continue
        lengths = {}
        for key, value in keys.items():
            if key not in TEMPLATE_KEYS:
                problems.append(f'unknown key {key} in {where}{_hint(key, list(TEMPLATE_KEYS))}')
            elif key == 'max_words' and not (type(value) is int and value > 0):
                problems.append(f'{where} max_words must be a positive whole number')
            elif key == 'abstract_words' and not (isinstance(value, list) and len(value) == 2 and all(type(v) is int and v > 0 for v in value)
                                                  and value[0] <= value[1]):
                problems.append(f'{where} abstract_words must be [min, max], two positive whole numbers with min <= max')
            else:
                lengths[key] = value
        out[name] = lengths
    return out


def _addons(table, problems):
    out = {}
    for name, value in table.items():
        if name not in ADDON_DEFAULTS:
            problems.append(f'unknown add-on {ADDONS}.{name}{_hint(name, list(ADDON_DEFAULTS))}')
        elif type(value) is not bool:
            problems.append(f'{ADDONS}.{name} must be true or false')
        else:
            out[name] = value
    return out


def _release(table, problems):
    out = {}
    for key, value in table.items():
        if key not in RELEASE_DEFAULTS:
            problems.append(f'unknown setting {RELEASE}.{key}{_hint(key, list(RELEASE_DEFAULTS))}')
        elif type(value) is not type(RELEASE_DEFAULTS[key]):
            problems.append(f'{RELEASE}.{key} must be {_kind(RELEASE_DEFAULTS[key])}')
        else:
            out[key] = value
    return out


def _review(table, problems):
    out = {}
    for key, value in table.items():
        if key not in REVIEW_DEFAULTS:
            problems.append(f'unknown setting {REVIEW}.{key}{_hint(key, list(REVIEW_DEFAULTS))}')
        elif type(value) is not type(REVIEW_DEFAULTS[key]):
            problems.append(f'{REVIEW}.{key} must be {_kind(REVIEW_DEFAULTS[key])}')
        elif key == 'checks' and value not in CHECKS:
            problems.append(f'{REVIEW}.checks must be one of {", ".join(CHECKS)}')
        else:
            out[key] = value
    return out


def parse(text):
    """The Config for a Config.toml's text; raises ConfigError listing every problem."""
    try:
        data = loads(text)
    except TomlError as e:
        raise ConfigError([f'{CONFIG}: {e}']) from None
    problems = []
    parts = {}
    readers = {SETTINGS: _settings, TEMPLATES: _templates, ADDONS: _addons, RELEASE: _release, REVIEW: _review}
    for name, table in data.items():
        if not name.startswith(PREFIX):
            continue  # another tool's table
        if name not in readers:
            problems.append(f'[{name}] isn\'t a table this version reads{_hint(name, list(readers))}; the layout is fixed (design doc §3)')
        elif not isinstance(table, dict):
            problems.append(f'{name} must be a table, [{name}]')
        else:
            parts[name] = readers[name](table, problems)
    if problems:
        raise ConfigError([f'{CONFIG}: {p}' for p in problems])
    return Config(parts.get(SETTINGS), parts.get(TEMPLATES), parts.get(ADDONS), parts.get(RELEASE), parts.get(REVIEW))


def load(root):
    """The wiki's Config (the defaults without a Config.toml); raises ConfigError."""
    path = os.path.join(root, CONFIG)
    return parse(read_text(path)) if os.path.isfile(path) else Config()


def problems(root):
    """The problems in the wiki's Config.toml, [] when it is valid or absent."""
    try:
        load(root)
    except ConfigError as e:
        return e.problems
    return []


def get(root):
    """The wiki's Config, or the defaults when Config.toml is invalid: for scripts
    that only read, so a broken file doesn't stop a check (wiki-check reports it)."""
    try:
        return load(root)
    except ConfigError:
        return Config()
