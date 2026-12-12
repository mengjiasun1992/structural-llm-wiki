"""Tests for lib/config.py: Config.toml's settings, template budgets and add-ons."""

import unittest

import helpers
from sllmwiki.lib import config
from sllmwiki.lib.config import ConfigError, parse


def problems(text):
    with unittest.TestCase().assertRaises(ConfigError) as e:
        parse(text)
    return e.exception.problems


class Defaults(helpers.WikiTestCase):
    def test_no_file_means_the_defaults(self):
        c = config.load(self.root)
        self.assertEqual(c.settings, {'source_copies': 'allow', 'visibility': '', 'audience': 'sllmwiki/.templates/audience.md', 'max_quote_words': 50, 'smes_exclude': [], 'markers': True, 'reader_annotations': False, 'picture_formats': ['mermaid', 'svg', 'png'], 'max_pictures': 5, 'max_image_kb': 100, 'language': 'en'})
        self.assertEqual((c.templates, c.addons), ({}, {'obsidian': False}))
        self.assertEqual(config.problems(self.root), [])

    def test_the_review_table(self):
        # how a run posts its review, the owner's answer in init (docs/any_git_host_design.md)
        self.assertEqual(config.Config().review, {'enabled': True, 'publish': '', 'checks': 'local', 'browse': ''})
        c = config.parse('[structural-llm-wiki-review]\nenabled = false\npublish = "tool create {branch}"\n')
        self.assertEqual(c.review, {'enabled': False, 'publish': 'tool create {branch}', 'checks': 'local', 'browse': ''})
        with self.assertRaises(config.ConfigError) as e:
            config.parse('[structural-llm-wiki-review]\nenabled = "no"\npublsh = "x"\n')
        self.assertTrue(any('review.enabled must be' in p for p in e.exception.problems))
        self.assertTrue(any('unknown setting structural-llm-wiki-review.publsh' in p and 'publish' in p for p in e.exception.problems))
        self.assertEqual(config.parse('[structural-llm-wiki-review]\nchecks = "auto"\n').review['checks'], 'auto')
        with self.assertRaises(config.ConfigError) as e:
            config.parse('[structural-llm-wiki-review]\nchecks = "sometimes"\n')
        self.assertIn('review.checks must be one of local, auto', str(e.exception))

    def test_a_file_overrides_what_it_sets(self):
        self.write('sllmwiki/Config.toml', '[structural-llm-wiki-settings]\nmarkers = false\n\n[structural-llm-wiki-addons]\nobsidian = true\n')
        c = config.load(self.root)
        self.assertEqual((c.settings['markers'], c.settings['max_quote_words'], c.addons['obsidian']), (False, 50, True))

    def test_get_falls_back_to_the_defaults(self):
        self.write('sllmwiki/Config.toml', '[structural-llm-wiki-settings]\nmarkers = "no"\n')
        self.assertEqual(config.problems(self.root), ['sllmwiki/Config.toml: structural-llm-wiki-settings.markers must be true or false'])
        self.assertTrue(config.get(self.root).settings['markers'])
        with self.assertRaises(ConfigError):
            config.load(self.root)


class Settings(unittest.TestCase):
    def test_every_setting(self):
        c = parse('[structural-llm-wiki-settings]\nsource_copies = "links-only"\nvisibility = "private"\naudience = "docs/readers.md"\nmax_quote_words = 25\n'
                  'smes_exclude = ["@owner", "dependabot"]\nmarkers = false\nreader_annotations = true\n')
        self.assertEqual(c.settings, {'source_copies': 'links-only', 'visibility': 'private', 'audience': 'docs/readers.md', 'max_quote_words': 25,
                                      'smes_exclude': ['@owner', 'dependabot'], 'markers': False, 'reader_annotations': True,
                                      'picture_formats': ['mermaid', 'svg', 'png'], 'max_pictures': 5, 'max_image_kb': 100, 'language': 'en'})

    def test_audience_paths_allowed(self):
        for path in ('', 'sllmwiki/.templates/audience.md', 'sllmwiki/.private/readers.md', 'docs/readers.md', 'AUDIENCE.md'):
            with self.subTest(path=path):
                self.assertEqual(parse(f'[structural-llm-wiki-settings]\naudience = "{path}"\n').settings['audience'], path)

    def test_bad_values(self):
        cases = [
            ('source_copies = "none"', 'source_copies must be "allow" or "links-only"'),
            ('source_copies = true', 'source_copies must be a string'),
            ('visibility = "internal"', 'visibility must be "private", "public" or ""'),
            ('visibility = false', 'visibility must be a string'),
            # the audience profile: a markdown file in the repository, out of the Obsidian vault and its notes and tags
            ('audience = "sllmwiki/narratives/readers.md"', 'audience must stay out of the Obsidian vault'),
            ('audience = "sllmwiki/tags/readers.md"', 'audience must stay out of the Obsidian vault'),
            ('audience = "sllmwiki/readers.md"', 'audience must stay out of the Obsidian vault'),
            ('audience = "sllmwiki/./readers.md"', 'audience must stay out of the Obsidian vault'),
            ('audience = "/etc/readers.md"', 'audience must be a path in the repository'),
            ('audience = "../readers.md"', 'audience must be a path in the repository'),
            ('audience = "docs/../../readers.md"', 'audience must be a path in the repository'),
            ('audience = "C:/readers.md"', 'audience must be a path in the repository'),
            ('audience = "docs/readers.txt"', 'audience must be a markdown file (.md)'),
            ('audience = 1', 'audience must be a string'),
            ('max_quote_words = 0', 'max_quote_words must be a positive whole number'),
            ('max_quote_words = "50"', 'max_quote_words must be a whole number'),
            ('max_quote_words = true', 'max_quote_words must be a whole number'),
            ('smes_exclude = "@a"', 'smes_exclude must be a list'),
            ('smes_exclude = ["@a", ""]', 'smes_exclude must list names'),
            ('smes_exclude = [1]', 'smes_exclude must list names'),
            ('markers = 1', 'markers must be true or false'),
            ('max_pictures = -1', 'max_pictures must be a whole number, 0 or more'),
            ('max_image_kb = 0', 'max_image_kb must be a positive whole number'),
            ('picture_formats = ["gif"]', "picture_formats must list some of 'mermaid', 'svg', 'png'"),
            ('picture_formats = "svg"', 'picture_formats must be a list'),
            ('marker = true', 'unknown setting structural-llm-wiki-settings.marker (did you mean markers?)'),
            ('zzz = true', 'unknown setting structural-llm-wiki-settings.zzz (known: source_copies, visibility, audience, max_quote_words'),
        ]
        for line, msg in cases:
            with self.subTest(line=line):
                found = problems(f'[structural-llm-wiki-settings]\n{line}\n')
                self.assertEqual(len(found), 1, found)
                self.assertIn(msg, found[0])
                self.assertTrue(found[0].startswith('sllmwiki/Config.toml: '))


class Templates(unittest.TestCase):
    def test_budgets(self):
        c = parse('[structural-llm-wiki-templates.technical_brief_overview]\nmax_words = 3000\nabstract_words = [150, 300]\n\n'
                  '[structural-llm-wiki-templates.runbook]\nmax_words = 800\n')
        self.assertEqual(c.templates, {'technical_brief_overview': {'max_words': 3000, 'abstract_words': [150, 300]},
                                       'runbook': {'max_words': 800}})

    def test_bad_tables(self):
        cases = [
            ('[structural-llm-wiki-templates.x]\nmax_words = 0\n', 'max_words must be a positive whole number'),
            ('[structural-llm-wiki-templates.x]\nmax_words = "3000"\n', 'max_words must be a positive whole number'),
            ('[structural-llm-wiki-templates.x]\nabstract_words = [300, 150]\n', 'abstract_words must be [min, max]'),
            ('[structural-llm-wiki-templates.x]\nabstract_words = [150]\n', 'abstract_words must be [min, max]'),
            ('[structural-llm-wiki-templates.x]\nabstract_words = [0, 10]\n', 'abstract_words must be [min, max]'),
            ('[structural-llm-wiki-templates.x]\nmax_word = 1\n', 'unknown key max_word in [structural-llm-wiki-templates.x] (did you mean max_words?)'),
            ('[structural-llm-wiki-templates.Bad]\nmax_words = 1\n', 'a template name is lowercase'),
            ('[structural-llm-wiki-templates]\ndefault = "x"\n', 'structural-llm-wiki-templates.default must be a table'),
        ]
        for text, msg in cases:
            with self.subTest(text=text):
                found = problems(text)
                self.assertEqual(len(found), 1, found)
                self.assertIn(msg, found[0])


class Addons(unittest.TestCase):
    def test_bad_addons(self):
        self.assertIn('unknown add-on structural-llm-wiki-addons.mdbook (known: obsidian)',
                      problems('[structural-llm-wiki-addons]\nmdbook = true\n')[0])
        self.assertIn('did you mean obsidian?', problems('[structural-llm-wiki-addons]\nobsidan = true\n')[0])
        self.assertIn('obsidian must be true or false', problems('[structural-llm-wiki-addons]\nobsidian = "yes"\n')[0])


class Release(unittest.TestCase):
    def test_the_book_formats(self):
        self.assertEqual(parse('').book_formats(), ['pdf'])  # the PDF by default
        c = parse('[structural-llm-wiki-release]\nhtml_book = true\npdf_book = false\n')
        self.assertEqual((c.release, c.book_formats()), ({'pdf_book': False, 'epub_book': False, 'html_book': True, 'title': '', 'author': '', 'create': ''}, ['html']))

    def test_bad_release_settings(self):
        self.assertIn('unknown setting structural-llm-wiki-release.zzz (known: pdf_book, epub_book, html_book, title, author, create)',
                      problems('[structural-llm-wiki-release]\nzzz = true\n')[0])
        self.assertIn('html_book must be true or false', problems('[structural-llm-wiki-release]\nhtml_book = "yes"\n')[0])
        self.assertIn('title must be a string', problems('[structural-llm-wiki-release]\ntitle = true\n')[0])
        c = parse('[structural-llm-wiki-release]\ntitle = "Notes on systems"\nauthor = "Mengjia"\n')
        self.assertEqual((c.release['title'], c.release['author'], c.book_formats()), ('Notes on systems', 'Mengjia', ['pdf']))


class Tables(unittest.TestCase):
    def test_other_tools_tables_are_left_alone(self):
        c = parse('[tool.ruff]\nline-length = 200\n\n[structural-llm-wiki-addons]\nobsidian = true\n')
        self.assertTrue(c.addons['obsidian'])

    def test_unknown_or_retired_tables(self):
        found = problems('[structural-llm-wiki-paths]\ncontent = "kb"\n')
        self.assertIn('[structural-llm-wiki-paths] isn\'t a table this version reads', found[0])
        self.assertIn('the layout is fixed', found[0])
        self.assertIn('did you mean structural-llm-wiki-settings?', problems('[structural-llm-wiki-setting]\nmarkers = true\n')[0])
        self.assertIn('must be a table', problems('structural-llm-wiki-settings = 1\n')[0])

    def test_every_problem_is_listed(self):
        found = problems('[structural-llm-wiki-settings]\nmarkers = 1\nmax_quote_words = 0\n\n[structural-llm-wiki-addons]\nx = true\n')
        self.assertEqual(len(found), 3)

    def test_a_toml_error(self):
        self.assertEqual(problems('[structural-llm-wiki-settings]\nmax_quote_words = 1.5\n'),
                         ['sllmwiki/Config.toml: line 2: expected a string, a whole number, true or false, or an array (Config.toml uses no other values)'])


if __name__ == '__main__':
    unittest.main()
