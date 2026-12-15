# Design: starting tag overviews when tags are resolved

- **Status:** proposed, and built in this pull request once the owner agreed (issue #282)
- **Wiki design:** [structural_llm_wiki_design.md](structural_llm_wiki_design.md) §4.2, §4.5.2
- **Builds on:** [tag_overview_design.md](tag_overview_design.md) (what an overview is),
  [tag_tree_review_design.md](tag_tree_review_design.md) (reviewing the tree)
- **Companions:** #264 (orientation: foundations and engineering)

## 1. Problem

A tag overview holds the terms and examples a tag's narratives share. But
nothing in the skill starts one at the right time:

- `steps/narrative.md` starts one when two narratives under a tag would define
  the same term (`TERM_NOT_SHARED`), "when there is none".
- `tagoverview.unshared()`, which finds those terms, only looks under tags an
  overview already covers. Under any other tag the signal never fires.

So an area grows narrative by narrative, each defining its terms again, until
the owner consolidates it by hand. In the owner's wiki, reinforcement learning
grew across five tags until issue mengjia-sllmwiki#131 re-bucketed it under
`rl-foundations` and `rl-engineering`. That took five pull requests
(mengjia-sllmwiki#133 to mengjia-sllmwiki#138), and two more consolidated ML
engineering (mengjia-sllmwiki#145) and the foundations (mengjia-sllmwiki#147):
seven overviews over 59 narratives, each written after the fact. That is the
cost this design removes: starting an overview with an area is cheap, and
consolidating dozens of narratives afterwards isn't.

## 2. Evidence

The same measure on the wiki before and after those consolidations. For each Terminology term
that two or more narratives define, which no Glossary holds and which isn't an
abbreviation, take the lowest tag shared by the defining narratives' home tags
(`readingorder.homes`): the tag where the term "meets".

**Before (`6df9ada`, 67 narratives, no overview):**

| Where terms meet | Terms | Narratives | For example |
|---|---|---|---|
| `machine-learning` (a root) | 50 | 50 | sandbox (18 narratives), trajectory (18), policy (16), verifier (14) |
| `agent-sandboxes` | 20 | 8 | egress (7), start time (6), gVisor (6), cold start (4) |
| `rl-training-systems` | 8 | 5 | trainer (3), colocated placement (2), FSDP (2) |
| `post-training` | 6 | 5 | value model, reward model, PPO, GRPO |
| `ml-infra` | 3 | 5 | PCIe (3), managed cluster (2), NVLink Switch (2) |
| `ml-operations` | 3 | 4 | drain (3), cordon (2), hot spare (2) |
| `ml-systems` | 2 | 7 | rollout engine (5) |
| `llm-agents` | 3 | 3 | tool result (3) |
| 15 other tags | 1 or 2 each | 2 or 3 each | |

**After (82 narratives, 7 overviews):** nothing meets under a covered tag; the
existing check keeps those areas consolidated. What's left is small: 3 terms
across 3 narratives at the `distributed-systems` root, and one or two terms
under `consistent-hashing`, `ewma`, `llm-wiki` and a psychology tag.

Three things follow:

- **The signal is real and quiet.** Five of the seven areas the owner later
  consolidated stood out, directly (`ml-infra`, `ml-operations`) or through
  the narrower tags they now cover (`agent-sandboxes` and
  `rl-training-systems` under `rl-engineering`, `post-training` under
  `large-language-models`). The other two, `ml-foundation` and
  `large-language-models` on their own, had a term or two each: the owner
  consolidated them with the rest of the root, not because they had drifted.
  Small tags, and tags whose narratives share no vocabulary, don't stand out.
- **A root is where a missing domain shows.** Fifty terms met only at
  `machine-learning`: the narratives shared a domain the tree didn't have. The
  owner's fix was a new tag, `reinforcement-learning`, with two children.
- **Overviews land below a root.** None of the seven sits on a root, and
  several cover narrower tags that had a signal of their own.

Grouping narratives by the rare terms they share (weighted like `overlap`'s
sections, joined at a weight of 12 or more) found the domain unaided before the
consolidation: 21 narratives across five tags, on sandbox, trajectory, training
step, turn and policy. It also found two smaller groups, GPU hardware and
networking (5) and GPU cluster operations (4).

## 3. Decisions

| Question | Decision | Why |
|---|---|---|
| When does a run decide? | At tag resolution, in a new `steps/tags.md` §4, after the run's tags are chosen and added and before any source is fetched | It's the last point where the run knows where its questions land and hasn't written anything. An overview decided here is written first, and the run's narratives use it from their first draft |
| What finds the areas? | A script, `sllmwiki tag-tree domains` (§4) | Finding them is counting: the same files always give the same areas. Choosing what to do is judgment, and stays with the agent |
| What counts as shared vocabulary? | Terminology terms by their main name, defined in two or more narratives, held by no Glossary, abbreviations aside | The same rows `TERM_NOT_SHARED` already reads, so the two never disagree |
| Where does an area sit? | On the lowest tag where its terms meet, never a root | None of the owner's seven overviews sits on a root. A root means a missing domain (case 3) |
| Which areas does a run act on? | Only those its questions land in: the tag of a question's primary tag or an ancestor of it | A run acts where it writes, and a domain the owner declined doesn't come back on every run, only when one adds to it |
| Opening an area (case 1) | The run adds a tag that 3 or more of its questions have as primary, or that becomes a parent, and no overview covers it: it writes the overview first | It costs one Overview paragraph and a Glossary of the terms the questions need, and saves defining them in each narrative |
| Growing an area (case 2) | 3 or more terms meet across 4 or more narratives under a tag no overview covers: the run starts the overview before its own narrative, and brings the covered narratives in line in the same pull request | Once an overview covers a narrative, every term in its Terminology must be in a Glossary (`TERM_NOT_IN_GLOSSARY`), so the area is consolidated in one go, with a script doing the mechanical part (§4) |
| Spanning areas (case 3) | 10 or more terms meet only at a root: the run proposes a domain tag, its members, its areas and their overviews as a decision in the pull request, and doesn't move tags itself | Re-bucketing moves many narratives and the book's parts. The owner accepts it in review; a later run, or the owner, carries it out |
| What about the domain tag itself? | It gets a domain overview once two or more of its children have their own (§5): a map of its areas and the order to read them, with no Glossary of its own beyond the domain's own terms | The areas under it depend on each other one way, and nothing says so today (§5) |
| Does a root get a domain overview? | No, even with several areas under it, as `machine-learning` has | The owner's decision on this pull request. The book already opens each root's volume with its tag description and a map of its chapters |
| Which case first? | Case 3, then 2, then 1 | A new domain tag changes where cases 2 and 1 sit: in mengjia-sllmwiki#138, `agent-sandboxes` and `rl-training-systems` were covered by `rl-engineering`, not given their own |
| Does a run ask first? | No for cases 1 and 2: it decides, and says why in the review. Case 3 is a decision for the owner | An overview is additive and reversible, like every other choice a build makes on its own (design doc §7.4) |
| What about lint and CI? | `wiki-check` warns `AREA_WITHOUT_OVERVIEW` for case 2, once per tag; lint runs `tag-tree domains` with no questions for the whole wiki | A wiki that grew before this design, or by hand, is found too. One function computes it for both |

## 4. The script

```text
sllmwiki tag-tree domains [--question <tags>]... [--new a,b] [--json]
```

- `--question <tags>`, once per question: its primary tags, comma-separated.
  Without any, it reports every area in the wiki (lint).
- `--new`: the tags this run added; by default those the branch added to
  `tags.yaml` against the default branch, as `tag-tree review` finds them.

For each area the run's questions land in, it prints one finding, the scores
behind it, and what it rests on, then exits 1 (0 when there is none):

- `DOMAIN_OPEN` (case 1): the new tag, its questions, and its children.
- `DOMAIN_GROWING` (case 2): the tag, its narratives, and each shared term with
  the narratives that define it, rarest first.
- `DOMAIN_WITHOUT_OVERVIEW`: a non-root tag two or more of whose children have
  an overview, with none of its own (§5), with the reading order between its
  areas.
- `DOMAIN_MISSING` (case 3): the root, the number of terms meeting there, and
  the vocabulary groups among the run's narratives' neighbours: each group's
  narratives, their home tags, and its top terms. The agent names the domain
  tag and picks its members; a group is a hint, since grouping can chain two
  areas through one shared term.

The thresholds are constants in `lib/domains.py` (3 questions, 3 terms,
4 narratives, 10 terms at a root, a group weight of 12), and the JSON carries
the raw scores, so they can be tuned on other wikis without guessing.

**Seeding a Glossary.** `sllmwiki tag-tree domains --glossary <tag>` prints the
Glossary rows an overview of that tag would start from: every term in the
Terminology of the narratives it would cover, A to Z under its letter, with each
narrative's definition and citations. A term defined differently in two
narratives is marked for the agent, which writes the one canonical definition.
Sorting, grouping by letter and finding the differences are mechanical; the
definition is judgment. A build gets it with the findings, from the one call it
makes (`--glossary --question …`), so it never needs a second command to skip,
`reading-plan order` ends with the areas still waiting for an overview, and
`finish-narrative` refuses a new narrative in one until that overview is
recorded, so a run that skipped the check can't skip the overview. It does for case 2 what mengjia-sllmwiki#135,
mengjia-sllmwiki#145 and mengjia-sllmwiki#147 did by hand.

## 5. Domain overviews

**The case.** `reinforcement-learning` is a domain tag: it groups two areas,
`rl-foundations` and `rl-engineering`, each with its own overview, and has no
overview itself. Measured on the owner's wiki (`6355ffb`), the two areas don't
overlap, but they aren't independent either:

| Between the two areas | Result |
|---|---|
| Glossary terms in both | none (44 in foundations, 117 in engineering) |
| Narratives with primary tags in both | none |
| Cited sources, mean weighted similarity | 0.004 across, against 0.024 within each |
| Engineering narratives using foundations Glossary terms | 10 of 14: trajectory, training step, policy, prompt group, verifier |
| Foundations narratives using engineering Glossary terms | 4 of 8, mostly sandbox |
| Links | 23 from engineering to foundations, 20 back |

So the split works: each term and source has one side. What's missing is the
page that says the domain has two areas, what each is for, and that
foundations comes first. A reader landing on `reinforcement-learning` today
finds two overviews and no map.

**What a domain tag is.** A tag, not a root, two or more of whose children have
an overview. Case 3, once the owner accepts it, makes one: it adds the domain
tag, its areas, and their overviews together.

**What its overview holds.** It's a narrative on the same `tag_overview`
template, so nothing new to learn or check, with:

- **Overview:** one paragraph on what the domain is and how its areas divide it
  (here, the method and the systems that run it), then the areas in reading
  order, each with its overview's owns line, like a narrative in any list. The
  list is generated, like a tag overview's list of narratives. The order comes
  from the one-way use of terms: an area whose narratives use another area's
  Glossary terms far more than the reverse comes after it (10 of 14 against 4
  of 8 here). `tag-tree domains` prints the counts, and the agent writes the
  paragraph.
- **Shared examples:** only one that two areas both reuse, such as one agentic
  RL training step that foundations explains and engineering runs. Usually
  none at first.
- **Glossary:** only the domain's own terms, those that define the domain
  rather than an area ("reinforcement learning" itself). A term both areas use
  stays in the area that introduces it, as today, and the other links it.

**What it covers.** `tagoverview.members()` doesn't change: a narrative still
goes to its nearest overview, so the domain overview covers only narratives
filed on the domain tag itself. What's new is that its list names its areas'
overviews. In the book, it opens the domain's part and each area's overview
opens its chapter.

**Its budget.** The Overview only, like every tag overview; a domain one
should need about a third of the 600 words.

## 6. Instruction changes

- **`steps/tags.md`:** a new §4, "Check the areas": run `tag-tree domains` with
  each question's primary tags and act on each finding as §3 says, in that
  order. The tree review becomes §5 and the summary §6.
- **`workflows/build.md`:** §6 writes the overviews `steps/tags.md` §4 started
  before the questions' narratives, and §8's pointer moves to `steps/tags.md`
  §5.
- **`narratives/tag_overview.md`:** a few lines on a domain
  overview: its areas in reading order and only the domain's own terms.
- **`steps/narrative.md`:** the tag overview bullet keeps its rule for a
  covered tag and drops "or start one … when there is none", which `steps/tags.md` §4 now
  decides.
- **`steps/lint.md`:** an overview to start is a decision for the owner, like a
  tag to move. `lint-context` adds a part, "Areas", with `tag-tree domains` run
  on the narratives' primary tags, so lint reads it with the rest.
- **`wiki-check`:** `AREA_WITHOUT_OVERVIEW`, a warning on `tags.yaml`, for each
  growing area in the wiki.
- **Design doc:** §4.2 (when an overview starts), and the tag overview design
  points to this one.

What a build loads rises from 9,400 to 9,500 words: `steps/tags.md` gains its
§4 (80 words), and the `tag_overview` guide, the largest template, a paragraph
on domain overviews (50). `steps/lint.md` stays within its budget.

## 7. Tests and evals

- **Unit tests,** in `tests/test_domains.py`,
  on the shared fixture wiki (`tests/helpers.py`), each test adding the tags
  and narratives it needs:
  - each finding fires at its threshold and not one below it;
  - a covered tag, a Glossary term and an abbreviation never count;
  - an area the questions don't land in is left out, and reported without
    questions;
  - `DOMAIN_WITHOUT_OVERVIEW` at two covered children and not at one, never on
    a root, with the reading order from the term counts, and a domain
    overview's generated list naming its areas;
  - `--glossary` output: letters, order, the marked differences, and the same
    output on Python 3.9 and the latest 3.
- **Evals:** one case per finding, tagged `full` and `tags`:
  - `domains-open`: a build of three questions under one new tag writes the
    overview first, and its narratives' Terminology links it;
  - `domains-growing`: a build adding to an uncovered tag with four narratives
    sharing terms starts the overview and brings them in line;
  - `domains-missing`: terms meeting at a root are proposed as a domain tag in
    the review, and no tag is moved;
  - `domains-domain`: a build under a domain tag with two covered areas and no
    overview of its own writes the domain overview, with the areas in the
    right order.

## 8. For the owner to weigh

1. **The thresholds** fit one wiki at two points in time. They're constants
   with their scores printed, so tuning needs no design change.
2. **Case 2's size.** Bringing eight narratives in line is a large pull
   request. The alternative is to start the overview with only the run's
   narrative and the shared terms, and let `AREA_WITHOUT_OVERVIEW` become
   per-narrative findings that later runs fix. I'd rather consolidate once,
   since that's the point of the issue.
3. **Case 3 carried out by the run.** The run could add the domain tag and move
   its members itself, since the owner reviews the pull request anyway. I'd
   propose only: a re-bucketing is the one change here the owner can't judge
   from a diff alone.
4. **Orientation (#264).** RL split into foundations and engineering. When a
   case 3 group mixes the two, the proposal should probably offer that split;
   that belongs with #264's decision.
