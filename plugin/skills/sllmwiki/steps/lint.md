# lint: check narratives against their sources, the code and each other

## 1. Scope

- **A narrative:** its slug. **A tag:** the narratives `sllmwiki reading-plan list --primary <tag>` lists. **A description:** `sllmwiki search narratives "<keywords>"`.
- Inside a run (`build`, or a rework of an open pull request), lint that run's narratives. Alone, a narrative in an open pull request is linted on it (`sllmwiki publish resume <slug>`); otherwise it's a run of its own (`SKILL.md`).

## 2. Read each section once

`sllmwiki lint-context <slug> …` prints, in one call, everything this lint reads: for each narrative, every section it cites, once, with the claims citing it (a code source's lines come numbered); the Abstract and Terminology of the narratives sharing its tags, for consistency; the checks' findings and numbers; and its prerequisite candidates. Read those, not whole sources, and open another narrative only for the paragraphs on a term they share. A cited target it lists as missing, as a whole file or as the page's title is a finding.

## 3. Check

| Category | Look for |
|---|---|
| Accuracy | a claim its section doesn't support, overstates or gets a number wrong; a picture showing what its caption's citations don't support; a number computed from a cited formula, or a term's definition, marked `[→]` instead of cited; a hedge stronger or weaker than its source's; thin evidence not called thin; evidence against the answer that a cited source gives, left out |
| Code | a symbol, file or line that isn't there; design intent presented as current behavior |
| Consistency | within the narrative, one thing called by two names, or a term not by its tag overview Glossary's primary name (`TERM_NOT_PRIMARY` and `STAND_IN_TERM` find the words listed; judge the rest), or an example stated in more than one place (consolidate it, below); a contradiction, a different term, or one word with two meanings across narratives sharing tags; a concept another narrative covers, explained again, described in a way that contradicts it, or mentioned without a link to it; a shared example's numbers changed from its tag overview's, unexplained |
| Language | grammar, spelling and wording wrong for the narrative's language (its Metadata's `Language`); a sentence left in another language, other than a quotation |
| Annotations | a reader's annotation that no longer fits its section, or that the sources contradict: remove it and list it, with its text, in the summary's decisions so it can be restored, or rework a contradicted one with its reader |
| Reasoning | what the audit below finds in each section that reasons or computes |
| Reader | the whole: an Abstract the finished body doesn't match; summarize each section in one sentence and read them in order; flag one that doesn't follow from the one before, a section the spine doesn't need, and a subject that isn't the actor of its steps; a concept used before one it is built from, against the concept plan, tables, pictures and maps included (several mean regrouping the sections, not a clause at each use); a term used unexplained that another narrative explains, which isn't a prerequisite, and a prerequisite it never uses (lint-context lists both); a concept or paragraph arriving without why the reader needs it here; one thing in different colors, or one color for different scopes or kinds, across a narrative's pictures, or no legend; a new name inside an explanation, a term never defined, two close terms never told apart, a definition with no instance (only other abstract words); a running example showing one kind of use with the others unnamed; a "why" before the narrative has described how it works; a big picture missing from the top of what it maps; an Appendix item the body needs but never links (`--stats` lists them); a step list mixing parts, setup, failures or recaps, or out of real time order; a step restating where it sits, bringing in more than two new concepts, or not saying what it hands the next step and why; an example or term leaning on another narrative instead of set up here, or taken from the tag overview (`shared.md`, Shared context); an example with named parts and no picture labelling each where it acts; a case or number in the example that its scene did not set up, an assumption not called out, a worked value named by a bare letter, a claim of the narrative's own about how a system behaves with no check behind it; English that isn't plain (a passive, nested or noun-stacked sentence; a label or noun phrase in a sentence's place; a noun that leaves "of what?" open; a paragraph whose point isn't its first sentence; a number with no baseline or meaning; three or more numbers outside a table; reasoning in a list: rewrite it as the guide's Plain sentences says); a chart without its point in the caption, axis units or a legend for several series; anything that breaks the wiki's audience profile (each item of its Checklist), the template's guide or `narratives/shared-guide.md` (already read when this run wrote the narrative), and content that doesn't serve the question, however near the cited passage it sits |

**Consolidate each example** stated, in whole or in part, in more than one place (text, a table or a picture), as `shared-guide.md`'s "Each example is set up once" says: one full statement where it is first set up, and every other place a reference plus only what it adds. Fix it, as a small finding (M), whatever the number of places.

**Check overlap.** Run `sllmwiki overlap --slug <slug> --branches` for each narrative (for a tag, `--tag <tag> --branches`), and read its closest ones' owns lines and Abstracts. `--branches` adds other runs' unmerged narratives (`<slug>@<branch>`), so builds running at once see each other. Two narratives explaining the same mechanism, or setting up the same example, is a decision (M): merge them (`steps/narrative.md` §1), or move the example to the tag overview's Shared examples.

**Ask the reader's questions.** Read the narrative as its audience, new to the topic, and after each paragraph write the question that reader would ask next (why this step, what a word means, whether an aside matters). Each question the text doesn't answer, where it arises or in the next paragraph, is a finding (M); fix it by answering it there.

**Audit the reasoning from first principles.** For each section that reasons or computes (a derivation, a worked example, a chain of "so", a table of computed values), at full effort and before reading its conclusion:

1. **Premises:** each fact it stands on, cited or set up earlier, and each assumption it names. A "must" resting only on habit breaks the guide.
2. **Rebuild** it from the premises toward what they give, not the narrative's answer: every step with its reason, every number recomputed in code, asserting the limits the premises set (a share at most 100%, parts at most their total). List every case a claimed whole ("one of two ways") must cover.
3. **Compare.** A finding (M, or H when a number or conclusion is wrong): each step you supplied, a step that holds only because it lands on the answer, a result that differs, a number past its limit, a whole that misses a case, a later sentence contradicting an earlier one or a worked check. Write the step in, never cut the reasoning, then reread the section as fixed.

Formatting, links and numbering, figure captions included, are `sllmwiki narrative-format`'s and `sllmwiki wiki-check`'s, and tags are `sllmwiki tag-tree review`'s, all in lint-context's output: don't check by hand, and judge each warning as a finding. A figure's caption and alt text say what it shows; open its file only to check its numbers against the source.

## 4. Grade the aim

A template's aim is its guide's `**Aim:**` line (`sllmwiki narrative-format --templates` names the guide), which says what each axis means. Grade each narrative on each axis of its template's aim: **met**, **partly** or **missed**, with the evidence in a line. lint-context's `--stats` part gives the numbers (for depth, the core sections' share; for faithful, what is cited and what is ours). An axis partly met or missed is an M finding: fix what a sentence fixes, and report the rest as a decision.

## 5. Fix the small, report the big

- **Small** (a sentence, a number, a link, a term, a tag a narrative uses without it): fix them all, then once `sllmwiki finish-narrative <slug> --bump minor --note "Lint: <what changed>"`, with `--supporting <its supporting tags>,<tag>` for a tag.
- **Big** (a missing or wrong section, a changed answer, a source to re-ingest, a tag to move or reorder or an overview to start, unless the tags step does, `steps/tags.md` §4–5): don't fix it; it's a decision for the owner.
- Give each finding a severity: H for a wrong or unsupported claim, M for a misleading or inconsistent one or a missing link, L for wording and reader aids.

## 6. Summary and commit

`sllmwiki publish commit lint --tags <tags> --json '{...}'`, one commit, with `--pr` only when lint is a run of its own (inside `build`, its §8 opens the pull request), and:
- `title`: "Lint: " and what this lint checked, so a later lint in the same run keeps its own section;
- `checklist`: "Lint: every H finding fixed or decided";
- `aims`: §4's grades, `[{"narrative", "axis", "grade": "met|partly|missed", "evidence"}]`;
- `findings`: `[{"severity": "H|M|L", "narrative", "line", "finding", "fixed": true|false}]`; the script numbers them H1, M1, L1, …, builds both tables and adds each one not fixed to the decisions.
