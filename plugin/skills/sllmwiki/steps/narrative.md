# narrative: write or update the narrative answering one question

Inside a run (`build`, a filed query, or a rework), write within it; asked for alone, it's a run of its own (`SKILL.md`).

## 1. Reuse, expand or merge first

Inside `build`, its step 1 has decided this: use that. Otherwise, `sllmwiki search narratives "<keywords>"`, and read the owns lines on the question's tag pages. If a narrative already asks this question, or one close to it, update it. **Check overlap before writing.** `reading-plan order` (§2) ends with the existing narratives citing the most of its high-relevance sources, other runs' unmerged ones (`<slug>@<branch>`) included. Read the top ones' owns lines, Terminology and headings against the planned owns line, key terms and outline. When one covers the same mechanism or topic from a different angle, ask the owner before writing whether to expand it, merge the two into one re-focused narrative, or write a new one. A merge removes the absorbed one with `sllmwiki manifest remove narratives <slug> --replaced-by <the merged slug>`, which repoints its links.

**Section, FAQ entry or narrative.** An FAQ entry, in the Appendix, when the answer fits in about 150 words and links to the sections that explain it. A section of an existing narrative when it needs that narrative's example to make sense, is one mechanism step or one variant, or would be under about 400 words. Its own narrative when a reader would ask it cold, it has its own mechanism or example, and less than half its body would repeat another narrative's terms or example. The test: can its Abstract be written without first setting up another narrative's example? If not, it is a section. So a narrower question, such as how a mechanism works where "What is X?" defines it, gets its own narrative.

Say which you chose, and why, in the summary.

## 2. Plan the reading

1. `sllmwiki reading-plan list --primary <tags> --supporting <tags>` lists the candidates.
2. Grade each saved source in a JSON file outside the wiki, in a temporary folder: `{"<slug>": {"relevance": "high|medium|low", "authority": "A|B|C"}}`. A source that defines the subject is high relevance even when the rest of it is about something else. Grade each existing narrative by relevance only, `{"<slug>": {"relevance": "high"}}`: high when this narrative builds on it, relying on its definition or linking to what it explains.
3. `sllmwiki reading-plan order --primary <tags> --supporting <tags> --grades <file>` prints the plan, even for one source.

Read in that order, each source once, and only what the plan says: whole sources for high and medium relevance, or the sections that matter, and abstracts only for low. Read it all before you start writing, in few calls: `sllmwiki search outline` with every source you'll read in part, then one `sllmwiki search section` with every section you chose, and one `cat` of the whole sources, in the plan's order.

## 3. Write

- **Template:** pick one with `sllmwiki narrative-format --templates`, by its use_when; when none fits the subject, take the closest. Then `sllmwiki narrative-format --skeleton <template> --guide` prints, in one call, the audience profile when there is one, which guide to follow (this skill's `narratives/<template>.md`, or the wiki's own) and the skeleton to start from. Read that guide, then this skill's `narratives/shared.md` and `narratives/shared-guide.md`: every narrative follows them.
- **Language:** write in the wiki's language (Config.toml's `language`, English by default), or in the one the user asks for: add `--language <tag>`, which writes it into Metadata, puts the headings in that language and names the rules for writing in it (this skill's `languages/<tag>.md` for a bundled language).
- **Where:** save the narrative as `sllmwiki/narratives/<question-slug>.md`.
- **Updating:** keep the narrative's version history and say what changed. After a guide change, or when asked to rework it, plan it again: a new spine and outline from the guides, with the old text only a quarry of cited facts. Keep no heading, question form or section boundary because it was there.
- **Tag overview:** under a tag with a tag overview (`shared.md`, Shared context), use its Glossary and examples, and add each term this narrative needs that no Glossary holds to the overview's Glossary in this run. When two narratives under it would define the same term or reuse an example (`wiki-check`'s `TERM_NOT_SHARED`), move it into the overview; where none covers them, `wiki-check`'s `AREA_WITHOUT_OVERVIEW` and `steps/tags.md` §4 start one.
- **Readers' annotations** (when `reader_annotations` is on): add the ones a reader gave, as `shared.md` says. Inside a run, one whose meaning is unclear or that conflicts with the sources waits: it goes in the summary's decisions.

## 4. Finish

1. Go over the checklists, and fix what fails: each Checklist of the profile and the guides you read.
2. Check it against the spine and `shared-guide.md`'s Spine, plan, then steps, reading as the reader, new to the topic: they always know where they are on the path and why each paragraph is there. Recompute every worked number, and look at every picture as rendered (`finish-narrative`, below, renders the mermaid ones; when it can't, look at them on GitHub before asking for review). After any rewrite, read it again: a fix can contradict what was there.
3. Run `sllmwiki finish-narrative <slug> --primary <tags> --supporting <tags> --read <the slugs read in full> --grades <file> --owns "<what it covers, one line>"`, with the grades file from §2. The owns line names the mechanism or topic this narrative owns, so overlaps show on its tag page.
   - On an update, add `--bump minor --note "<what changed>"`, or `major` for a new answer.
4. Choose its prerequisites: each term or idea it uses without explaining it, and the narrative that explains it, from the candidates and evidence `finish-narrative` lists when none are recorded. Keep the direct ones: not one another prerequisite already needs, nor one that is only related, which goes under the Appendix's Where to go next.
5. Fix every error it reports in one pass, then run it again with one `--prerequisite <slug>` per prerequisite (`--no-prerequisites` when there are none) (`SKILL.md`, Batch your calls).

## 5. Summary

`sllmwiki publish commit narrative --tags <its primary tags> --json '{...}'` with:
- `title`: the question;
- `checklist`: `"<the question>: answers it, every claim cited or marked, reads well"`, and `"Annotations: each says what you meant"` when it added or reframed a reader's annotation;
- `body`:
  - reuse, expand or new, and why;
  - the template, and why it fits the subject; or, when none fits, that none does, the closest taken, what it leaves out, and how to add one: ask `make a template for <this kind of answer>`;
  - the reading plan's table;
  - the spine paragraph, and the narrative's outline, with a link to it.
