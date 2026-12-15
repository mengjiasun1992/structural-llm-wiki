# {📖} Structural LLM Wiki

![Structural LLM Wiki. You ask your agent one question, "How does the gateway retry?", and your agent does the rest: 1, it finds and saves the sources, a paper, code, a web page, a design doc; 2, it writes the answer, an open book in braces, every claim tied by a thread to its source; 3, it opens one pull request on project-foobar-sllmwiki.git; 4, you review and merge; 5, each release attaches the wiki as a book, in PDF, EPUB and HTML. The repository is git, which your group and their agents clone, share and grow. Answers you can check; written to teach; knowledge that compounds; stays true as sources change; reviewed like code; kept in git, shared as a book.](docs/images/hero.svg)

[![Claude Code plugin](https://img.shields.io/badge/Claude%20Code-plugin-d97757.svg)](#setup)
[![License: GPL v3+](https://img.shields.io/badge/license-GPL--3.0--or--later-blue.svg)](LICENSE)
[![PyPI](https://img.shields.io/pypi/v/sllmwiki.svg)](https://pypi.org/project/sllmwiki/)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)](#setup)
[![Scripts](https://github.com/mengjiasun1992/structural-llm-wiki/actions/workflows/check-scripts.yml/badge.svg?branch=mainline)](https://github.com/mengjiasun1992/structural-llm-wiki/actions/workflows/check-scripts.yml?query=branch%3Amainline)
[![Book](https://github.com/mengjiasun1992/structural-llm-wiki/actions/workflows/check-book.yml/badge.svg?branch=mainline)](https://github.com/mengjiasun1992/structural-llm-wiki/actions/workflows/check-book.yml?query=branch%3Amainline)

**Your group's knowledge, researched by your coding agent, cited to the exact source, and reviewed like code.**

Structural LLM Wiki is an agent skill, packaged as a Claude Code plugin. The skill turns a git repository into a wiki that your coding agent researches and keeps current. You ask a question. The agent saves the *sources* that answer it: verbatim copies of code, design docs, specifications, papers or web pages. Then the agent writes a *narrative*: an account, told in order, of what happened or how something works. Every claim in a narrative links to the section of a source that supports it. Each run arrives as one pull request for you to review. The skill builds on Andrej Karpathy's [LLM wiki pattern](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f). It adds what a group needs: claims you can check, review before anything lands, and a book at each release.

**See one.** An unattended run researched and wrote every narrative in [the demo wiki](https://github.com/mengjiasun1992/sllmwiki-demo), and each arrived as a pull request to review. Three of its runs, one question each:

| Question | Model | Kind | Sources saved | Narrative | Time | Tokens | Pull request |
|---|---|---|---|---|---|---|---|
| [How does Raft elect a leader and keep every server's log consistent?](https://github.com/mengjiasun1992/sllmwiki-demo/blob/main/sllmwiki/narratives/how-does-raft-elect-a-leader-and-keep-every-servers-log-consistent.md) | Opus 5.5 | how it works | 3 (99 KB): two dissertation chapters, etcd's README | 1,799 words | 10 min | 6.0M in, 51K out | [#22](https://github.com/mengjiasun1992/sllmwiki-demo/pull/22) |
| [What are the classic failure modes of large distributed systems, and their mitigations?](https://github.com/mengjiasun1992/sllmwiki-demo/blob/main/sllmwiki/narratives/what-are-the-classic-failure-modes-of-large-scale-distributed-systems-and-their-mitigations.md) | Opus 5.5 | survey | 4 (43 KB), and 2 papers as links | 1,937 words | 8 min | 8.7M in, 42K out | [#23](https://github.com/mengjiasun1992/sllmwiki-demo/pull/23) |
| [How does classic attention compare with paged attention?](https://github.com/mengjiasun1992/sllmwiki-demo/blob/main/sllmwiki/narratives/how-does-classic-attention-compare-with-paged-attention-in-transformers.md) | Haiku 5.5 | comparison | 4 (290 KB), and 1 paper as a link | 982 words | 7 min | 4.6M in, 57K out | [#24](https://github.com/mengjiasun1992/sllmwiki-demo/pull/24) |

Each run reports its own time and tokens in its pull request. The tokens count the main session only. About 98% of the input is cached. Start at [the demo's index](https://github.com/mengjiasun1992/sllmwiki-demo/blob/main/sllmwiki/.SLLMWIKI_INDICES.md), or download its book as a PDF, EPUB or HTML file from [its latest release](https://github.com/mengjiasun1992/sllmwiki-demo/releases/latest).

## Why use it

- **Builders** need to understand a system before they change it. But the why is in a design doc that drifted and a chat thread nobody can find. And an AI's answer can't say which parts it read and which it guessed.
- **Tech leads** need what the group knows to outlive who knows it. Onboarding runs through the same few seniors. Nobody can say which docs are still true.
- **Researchers** have more papers than time. Summaries by large language models (LLMs) cite sections that don't say what they claim.

What the wiki does about it:

- **Every claim can be checked.** Each one cites the exact section of a saved source, one click away. The narrative marks what no source states, as its own reasoning (`[→]`) or as a gap (`[?]`), and never fills it with a guess. The skill's lint step checks every claim and quotation against the section it cites.
- **Nothing lands unreviewed.** The agent researches on its own and delivers one pull request. The pull request has a checklist on top, the decisions the agent couldn't make, and what the run cost. Your seniors review instead of writing from scratch.
- **Knowledge compounds.** One narrative per question, kept in git. A new answer builds on what the wiki already explains, and the next person who asks gets the reviewed answer.
- **Answers stay true.** Each narrative records the source versions it read. When code or a doc changes, exactly the narratives that rest on it are flagged.
- **It teaches.** Each answer's shape fits its question, and each answer is written for a reader new to the topic. You can describe your own kind of answer, such as a postmortem or a ten-minute primer on a paper.
- **It reads in order.** Each narrative says what to read before it and where to go next, and the index gives each area a reading path. The terms and examples an area's narratives share are defined once, in its tag overview. A run starts the overview as soon as the area needs one, instead of leaving you to consolidate later.
- **One answer per idea.** Before writing, a run finds the narratives that already cover its question. It asks you whether to expand one, merge two or write a new one, so the wiki doesn't fill with near-duplicates.
- **It knows who to ask.** Each topic lists the people behind its code and docs, with the evidence from git history and code owners, never scored or ranked.
- **A book with every release.** Each release attaches the whole wiki as a PDF, an EPUB or one HTML file. Its chapters come in teaching order, with diagrams and math drawn as on GitHub. The book is an onboarding pack, current as of that day.

![Every kind of question gets the shape that teaches it. What is X? In short, then rigorously, and its edge cases. How does X work? One real example, walked through with its numbers. Principles of X? The field mapped first, then each idea in brief. X or Y? Every option compared, and the rule for when each wins. What happened? The timeline, the chain of causes, and the lessons. Your own kind? A postmortem, a primer: a template you describe.](docs/images/answer-shapes.svg)

The wiki is plain Markdown and YAML in git. You can browse it on GitHub, open it in Obsidian, or use it from any agent that supports Agent Skills. Scripts do everything mechanical, so your tokens go to judgment.

## Setup

You need an agent that runs [Agent Skills](https://agentskills.io), such as [Claude Code](https://docs.claude.com/en/docs/claude-code), plus git and Python 3.9 or later. The plugin's code is the [`sllmwiki` package](https://pypi.org/project/sllmwiki/), at the plugin's version: you add it yourself (step 2), and the plugin installs nothing; a run says when its version doesn't match. When a tool is missing, a run shows the command to add it, for you to run.

The wiki can live on any git host. `init` asks how your host takes a review, such as `gh pr create` on GitHub, and each run posts its pull request with that command. Without one, a run pushes its branch and hands you the title and description to post yourself. On GitHub, the wiki's continuous integration (CI) checks and the release workflow that attaches the book run on GitHub Actions. Elsewhere, a run runs the same checks (`sllmwiki ci`) before it posts, and a release uses your host's command.

1. Create an empty repository (for example `project-foobar-sllmwiki`), clone it and start Claude Code in it.
2. Install the plugin into it:

   ```bash
   claude plugin marketplace add mengjiasun1992/structural-llm-wiki --scope project
   claude plugin install sllmwiki@structural-llm-wiki --scope project
   pipx install sllmwiki    # the plugin's code; after a plugin update, pipx upgrade sllmwiki
   ```

3. Run `/sllmwiki:init`. It asks your preferences (how reviews are posted, language, source policy, the book), lays out the wiki, installs its CI checks and makes the first commit. Rerun it after a plugin update.
4. Ask your first questions: `/sllmwiki:build "How does our gateway route requests?" "Why does it retry?"`

**Join a wiki:** open the wiki in Claude Code and accept the plugin it offers. The wiki's README, which `init` writes, says the rest.

**Other agents** (Codex, Cursor, Copilot): add the skill with the [`skills` CLI](https://skills.sh), `npx skills add mengjiasun1992/structural-llm-wiki -g`. Then add the package the same way, `pipx install sllmwiki`. After that, ask in your own words ("lint the gateway narratives").

<details>
<summary>Installing git, Python and, for GitHub, gh</summary>

```bash
brew install git python gh                                   # macOS
winget install Git.Git Python.Python.3.13 GitHub.cli         # Windows
sudo apt-get install -y git python3 gh                       # Debian / Ubuntu
gh auth login && gh auth setup-git                           # then, everywhere
```

</details>

## Usage

![Four moments, from your side. Ask anything: an answer in seconds, each claim cited, and who to ask. Grow it by asking: it researches while you're away, and you review one pull request; nothing lands till you merge. It stays true: when a source changes, exactly the answers that rest on it are flagged, and the rest stay untouched. Share it as a book: each release, such as v2026.10.24, attaches the whole wiki as a PDF to print and share, an EPUB for e-readers and phones, and one HTML file for a browser; read it offline, or hand it on.](docs/images/four-moments.svg)

| I want to… | Run |
|---|---|
| Set up a wiki (start here, in an empty repository) | `/sllmwiki:init` |
| Ask the wiki: a cited answer in seconds, or a DRAFT and an offer to research it | `/sllmwiki:query "How does the gateway retry failed backends?"` |
| Research questions unattended: sources saved, a cited answer each, one pull request to review | `/sllmwiki:build "How does the gateway route requests?" "Why does it retry?"` |
| Publish the wiki as a book (PDF, EPUB, HTML) in a dated release | `/sllmwiki:release` |

For everything else, ask in your own words: "Lint the gateway narratives", "Who knows the gateway?", "Make a template for postmortems of our incidents", or "What can sllmwiki do?".

**[The manual](docs/manual.md)** has the rest: reviewing a run, what's in your wiki, templates, citations, books, settings, languages, Obsidian, teams, and an FAQ.

## Licenses and your data

The skill is open source under the [GPL 3.0 or later](LICENSE). The templates it puts in your wiki and book are under [MIT-0](src/sllmwiki/templates/LICENSE), with no conditions. Your wiki is yours. Each source stays its authors': the wiki keeps it with its URL and license, quotes at most 50 words of it by default, and never fetches it past a login or paywall.

An LLM writes the narratives. Every claim is cited, but review each pull request before you merge it. The plugin runs on your machine, and its authors collect nothing ([Privacy](PRIVACY.md)). The details are in [the manual, §12](docs/manual.md#12-licenses-sources-and-your-responsibility).

## Design

[docs/structural_llm_wiki_design.md](docs/structural_llm_wiki_design.md) has the architecture and the decisions behind it. [docs/book_design.md](docs/book_design.md) describes the book that a release attaches. The other designs in [docs/](docs/) each record one larger change, such as [tag overviews](docs/tag_overview_design.md) and [a wiki on any git host](docs/any_git_host_design.md). [docs/skill_execution_plan.md](docs/skill_execution_plan.md) and [docs/book_execution_plan.md](docs/book_execution_plan.md) say how each was built.

## Developing

```text
plugin/                the plugin: instructions only
├── skills/sllmwiki/   the skill: SKILL.md, workflows/, steps/, narratives/ (the writing guides), languages/
└── commands/          Claude Code commands: init, query, build, release
src/sllmwiki/          the sllmwiki package: every command, lib/, templates/ (what init installs, the book)
tests/                 unit tests for the package
src/actions/           the GitHub actions a wiki's CI calls
src/tools/             development and CI tools (eval-plugin.sh, eval-stats, bump-version, check-yaml, check-book, pypi-readme)
evals/                 behavior evals, run through src/tools/eval-plugin.sh
docs/                  the manual, the designs, their plans, and their figures
```

`AGENTS.md` has the rules for changing this repository. The rules include tests with every logic change, coverage at 95% or above, instruction word budgets, and evals for behavior changes. To run the tests and try the plugin from a checkout:

```bash
python3 -m venv .venv && . .venv/bin/activate
python3 -m pip install -e . "coverage[toml]==7.6.10"
python3 tests/run.py --coverage
claude --plugin-dir plugin             # runs the sllmwiki on PATH: this checkout's
```

## License

Copyright 2026 Mengjia Sun. The code is licensed under the [GNU General Public License, version 3 or later](LICENSE). The templates in `src/sllmwiki/templates/` are licensed under [MIT-0](src/sllmwiki/templates/LICENSE). Versions up to 1.2.0 were released under Apache 2.0. See [NOTICE](NOTICE).
