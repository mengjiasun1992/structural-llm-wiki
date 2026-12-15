"""The instructions every run pays for in tokens (design doc §9): each file within
its word budget, and every script, subcommand and option they name real."""

import glob
import os
import re
import unittest

import helpers
import sllmwiki

SKILL = helpers.SKILL_DIR
COMMANDS = os.path.join(os.path.dirname(os.path.dirname(SKILL)), 'commands')
BUDGETS = {  # words per file; a run loads SKILL.md, a workflow, its steps, shared.md, shared-guide.md and one template with its guide
    'SKILL.md': 1200,  # room to grow; 900 until the bootstrap that installs the package moved in (#145), 1000 until #203
    'workflows/*.md': 1200,
    'steps/*.md': 1620,  # 1600 until lint flags labels in a sentence's place and nouns that leave "of what?" open; 1570 until lint flags an example leaning on another narrative and an example picture without its parts' labels; 1550 until lint audits reasoning from first principles: premises, rebuilding toward them, limits, complete lists; 1430 until lint checks names in explanations, legends, close terms, definitions' instances, kinds of use, step outputs, and asks the reader's questions; 1400 until lint runs the tag review and fixes missing tags (#204); 1380 until lint reviews tag-tree findings (#204); 1350 until lint checks prerequisites, used and missing (#205); 1270 until lint checks the writing standard: hedges, thin and contrary evidence, the Abstract, paragraphs, numbers, charts; 1240 until lint's whole-narrative coherence check (#194); 1210 until statement headings and re-planning a rework (#188); 1200 until the big picture moved to the steps it lists
    'narratives/shared.md': 1010,  # 1000 until a shared example keeps the overview's numbers; 740 until the owner raised it (#184); 600 until readers' annotations (#176); 720 until the reading-time line (#182)
    'narratives/shared-guide.md': 3270,  # 3230 until whole sentences in lists, cells and captions, and nouns with whose; 2900 until top down from the wiki's intro_101 (one objective, the question's phase, missions, each part taken away, the next-question pass); 2665 until math underneath is written out, step by step (the wiki's 101 reviews); 2650 until each component placed (the wiki's reviews); 2610 until the example's picture names its parts; 2495 until no new names in an explanation, close terms told apart, a definition's instance, every kind of use, each step's output, legends and arrow labels, nothing the answer doesn't need; 2460 until "often" beside "faster", tables for three or more numbers, only the abbreviation once defined, modifiers the word implies; 2220 until paragraphs, numbers over adjectives, plain claims, cut words, evidence against and thin, charts (the writing-standard audit); 2150 until the spine first, section links, write then cite (#194); 2090 until each narrative frames its example, the picture first, how often a step runs, whole and representative diagrams (#190); 2020 until how it works first, map or steps, statement headings (#188); 2000 until the big picture moved to the steps it lists, and related content side by side; 1900 until plain sentences (#184); 1850 until why each concept is here; 1800 until maps and links count as uses; 1730 until concepts in dependency order; 900 until Pictures became a judgment rule (#156); 1060 until Tell it as a story; 1300 until the foundations lessons; 1450 until the reasoning lessons; 1560 until one example, one name; 1670 until the goal first and one meaning per word (#182)
    'narratives/*.md': 1100,  # each bundled template's guide, read with its template.md (TEMPLATE_AND_GUIDE)
    'languages/*.md': 400,  # how to write in a bundled language, read when the wiki writes in it
}
TEMPLATE_AND_GUIDE = 1500  # 1400 until the owner raised it (#184)
BUILD_LOAD = 9500  # 9400 until areas and domain overviews start at tag resolution (#282); 9050 until top down (intro_101's lessons); 9000 until math underneath (the wiki's 101 reviews); SKILL.md, build, its steps, shared.md, shared-guide.md and the largest template with its guide
QUERY_LOAD = 2500  # SKILL.md and query


def words(path):
    with open(path, encoding='utf-8') as f:
        return len(f.read().split())


def bundled():
    """{name: (its template.md in the package, its guide in the skill)}"""
    folders = glob.glob(os.path.join(helpers.TEMPLATES, 'narratives', '*', ''))
    return {os.path.basename(os.path.dirname(f)): (os.path.join(f, 'template.md'), os.path.join(helpers.GUIDES, os.path.basename(os.path.dirname(f)) + '.md'))
            for f in folders}


def instruction_files():
    files = [os.path.join(SKILL, 'SKILL.md')] + glob.glob(os.path.join(helpers.GUIDES, '*.md')) + glob.glob(os.path.join(SKILL, 'languages', '*.md'))
    files += glob.glob(os.path.join(SKILL, 'workflows', '*.md')) + glob.glob(os.path.join(SKILL, 'steps', '*.md'))
    files += glob.glob(os.path.join(helpers.TEMPLATES, 'narratives', '*', '*.md')) + glob.glob(os.path.join(COMMANDS, '*.md'))
    return sorted(files)


class Budgets(unittest.TestCase):
    def test_each_file(self):
        for pattern, budget in BUDGETS.items():
            paths = glob.glob(os.path.join(SKILL, pattern))
            self.assertTrue(paths, pattern)
            for path in paths:
                rel = os.path.relpath(path, SKILL).replace(os.sep, '/')
                if '*' in pattern and rel in BUDGETS:
                    continue  # a file with a budget of its own
                with self.subTest(file=rel):
                    self.assertLessEqual(words(path), budget)

    def test_each_template_with_its_guide(self):
        for name, (template, guide) in bundled().items():
            with self.subTest(template=name):
                self.assertLessEqual(words(template) + words(guide), TEMPLATE_AND_GUIDE)

    def test_what_a_run_loads(self):
        skill = words(os.path.join(SKILL, 'SKILL.md'))
        steps = sum(words(os.path.join(SKILL, 'steps', f'{s}.md')) for s in ('tags', 'ingest', 'narrative'))
        largest = max(words(t) + words(g) for t, g in bundled().values())
        build = skill + words(os.path.join(SKILL, 'workflows', 'build.md')) + steps + words(os.path.join(helpers.GUIDES, 'shared.md')) + largest \
            + words(os.path.join(helpers.GUIDES, 'shared-guide.md'))
        self.assertLessEqual(build, BUILD_LOAD)
        self.assertLessEqual(skill + words(os.path.join(SKILL, 'workflows', 'query.md')), QUERY_LOAD)


COMMAND = re.compile(r'\bsllmwiki ([a-z][a-z-]*)\b')
SPAN = re.compile(r'`([^`\n]+)`')


def commands_named(text):
    """[(command, subcommand or None, [options])] for each code span that runs `sllmwiki <command>`."""
    out = []
    for span in SPAN.findall(text):
        m = COMMAND.search(span)
        if not m:
            continue
        rest = span[m.end():].split()
        sub = rest[0] if rest and re.fullmatch(r'[a-z][a-z-]*', rest[0]) else None
        out.append((m.group(1), sub, re.findall(r'(?<![\w-])(--[a-z][a-z-]*)', span[m.end():])))
    return out


def command_path(name):
    """The module behind `sllmwiki <name>`, or None."""
    path = os.path.join(helpers.PACKAGE, 'commands', name.replace('-', '_') + '.py')
    return path if os.path.isfile(path) else None


class References(unittest.TestCase):
    def test_every_script_subcommand_and_option_exists(self):
        checked = 0
        for path in instruction_files():
            with open(path, encoding='utf-8') as f:
                text = f.read()
            for name, sub, options in commands_named(text):
                where = f'{os.path.relpath(path, os.path.dirname(SKILL))}: {name}'
                with self.subTest(where=where):
                    source_path = command_path(name)
                    self.assertIsNotNone(source_path, f'{where}: no such command')
                    with open(source_path, encoding='utf-8') as f:
                        source = f.read()
                    if sub and ("add_parser(" in source or "choices=" in source):
                        self.assertIn(f"'{sub}'", source, f'{where}: no subcommand {sub}')
                    for opt in options:
                        self.assertIn(f"'{opt}'", source, f'{where}: no option {opt}')
                    checked += 1
        self.assertGreater(checked, 20)  # the instructions do name commands

    def test_skill_md_installs_this_version(self):
        with open(os.path.join(SKILL, 'SKILL.md'), encoding='utf-8') as f:
            text = f.read()
        versions = re.findall(r'(?<![\w.])\d+\.\d+\.\d+(?!\w|\.\d)', text)  # one ending a sentence too
        self.assertGreaterEqual(len(versions), 3)  # the package's, --version's and sllmwiki=='s
        self.assertEqual(set(versions), {sllmwiki.__version__})

    def test_the_parser(self):
        self.assertEqual(commands_named('Run `sllmwiki search section "x#y" --json` and `sllmwiki wiki-check`, not `x.md`.'),
                         [('search', 'section', ['--json']), ('wiki-check', None, [])])


class Commands(unittest.TestCase):
    def test_each_command_routes_to_a_file_that_exists(self):
        for path in glob.glob(os.path.join(COMMANDS, '*.md')):
            with open(path, encoding='utf-8') as f:
                text = f.read()
            with self.subTest(command=os.path.basename(path)):
                self.assertTrue(text.startswith('---\ndescription: '))
                for ref in re.findall(r'`((?:workflows|steps)/[a-z]+\.md)`', text):
                    self.assertTrue(os.path.isfile(os.path.join(SKILL, ref)), ref)


if __name__ == '__main__':
    unittest.main()
