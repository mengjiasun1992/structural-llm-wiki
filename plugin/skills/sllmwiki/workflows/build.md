# build: research questions and add the answers

The input is one or more questions; a request that names only a topic is asked about first (`SKILL.md`), and so is a question an existing narrative covers from another angle (§1). After that, don't pause.

## 1. What already answers them

For each question, `sllmwiki search narratives "<keywords>"`. Decide, without asking:

- **reuse:** an existing narrative asks this question, not just touches it in passing (`steps/narrative.md` §1); write nothing for it, and say so in the summary;
- **expand:** one answers part of it, or has newer sources to take in; update that narrative;
- **new:** no narrative asks this question, and `steps/narrative.md` §1's rule doesn't make it a section or FAQ entry of one (an expand); write one.

Then check each new or expanded question for overlap, with `sllmwiki overlap --branches --sources <the saved sources it will rely on most>` before there is a plan, and the questions against each other: two answered by one mechanism are one question. When an existing narrative covers one from another angle, ask the owner, before step 2, whether to expand it, merge the two or write a new one: the one question a build asks.

Stop if every question is a reuse: reply with the narratives that answer them.

## 2. Start the run

`sllmwiki publish start <slug> --title "<the questions, short>" --prompt "<the user's request, verbatim>"`.

Builds on different questions can run at once, each in its own worktree (`git worktree add ../<wiki>-<slug>`), each its own run and pull request. When another run's pull request merged first, `sllmwiki publish sync` brings this one up to date: tags, manifests and generated pages merge on their own; resolve what it lists, then go on.

## 3. Tags

Follow `steps/tags.md` for the questions. Its summary goes into the run as `tags`.

## 4. Sources

Follow `steps/ingest.md` for the questions and their tags.

## 5. SMEs

Follow `steps/smes.md` for the questions' tags; it says when there's no one to find.

## 6. Narratives

Write the overviews `steps/tags.md` §4 started first. For each question that isn't a reuse, follow `steps/narrative.md`, reading the closest narratives its reading plan lists; don't pause for what they show: when it finds a narrative this build already wrote, expand that one; when it finds another run's unmerged one (`<slug>@<branch>`), write this one and list the pair in the summary's decisions, for the owner to merge or keep.

## 7. Lint

Follow `steps/lint.md` for the narratives this run wrote or updated, inside this run: its one commit and its findings go on this pull request. Never skip it, however short the narratives or sure the writing: it is the only check of each claim against the section it cites.

## 8. Hand off

If the run added a tag, review the tree (`steps/tags.md` §5). Then `sllmwiki publish pr`, which posts the review now that everything is done (no step posts it before). It runs `wiki-check --fix` first and commits the fixes, then the checks (`sllmwiki ci`) unless the wiki's CI runs them; when it refuses over a problem in what the run changed, fix it, commit, and run it again. Reply with the pull request's link, the questions answered and reused, and the decisions left for the owner.
