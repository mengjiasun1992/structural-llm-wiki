# tags: map questions to tags

1. **See the tree:** `sllmwiki tag-tree tree --brief`, and `sllmwiki search context "<keywords>"` for the closest tags.
2. **Choose, per question:**
   - **primary:** the most specific tags the question is about;
   - **supporting:** tags whose content it needs for context;
   - never a parent tag as supporting, since parents are noted, not read.
3. **Add what's missing** with `sllmwiki manifest add-tag <tag> --description "<one line>" --parent <tag>`:
   - kebab-case, as specific as the question needs;
   - under the closest existing parent;
   - a new root only for a new field;
   - then look down as well as up: an existing tag, a root above all, that is a kind of the new tag or built on it moves under it (`sllmwiki manifest move-tag`).
4. **Check the areas:** `sllmwiki tag-tree domains --question <primary tags>`, once per question, says where a tag overview starts, in this order:
   - `DOMAIN_MISSING`: propose the domain tag, its areas and overviews as a decision; move no tag.
   - `DOMAIN_WITHOUT_OVERVIEW`: write the domain overview (its guide says how).
   - `DOMAIN_GROWING`: start it from `--glossary <tag>`, one definition per term, and bring its narratives in line.
   - `DOMAIN_OPEN`: write it.

   The run writes these overviews first, and its summary says why.
5. **Review the tree,** at the end of a run that added a tag, once its narratives are written (`build` §8), or right after adding when run on its own: `sllmwiki tag-tree review`, which finds the tags the run added. Add a new tag to each narrative it says uses its subject, at least as supporting, with `finish-narrative --supporting`. For each new tag and each other finding, would a reader new to the area look for it under its parent, given its siblings and its narratives' subjects? Move one another parent fits better with `sllmwiki manifest move-tag <tag> --parent <tag>` (or `--no-parent`). When the roots don't run from foundations to what builds on them, order them with `sllmwiki manifest order-tags <root> <root> …`. Commit with `sllmwiki publish commit tags --json '{"title": "Tag tree review", ...}'`, listing each move and why, and each finding kept and why.
6. **Summary:** `sllmwiki publish commit tags --json '{...}'`, which commits any new tags, with:
   - `title`: "Tags";
   - `questions`: `[{"question", "primary": [...], "supporting": [...]}]`; the script builds the table, marks the tags this run added new, and adds a checklist item per question for the owner to confirm.

Run on its own (asked which tags a topic belongs to), reply with a table of question, primary and supporting tags instead; add tags only when the user confirms.
