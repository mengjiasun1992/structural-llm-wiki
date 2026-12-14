# Design: tag overviews, one home for the terms and examples a tag's narratives share

- **Status:** proposed and built in this pull request, for the owner to check
- **Wiki design:** [structural_llm_wiki_design.md](structural_llm_wiki_design.md) §4.4, §4.5.2, §4.5.4, §7.4
- **When one starts, and domain overviews:** [tag_overview_domains_design.md](tag_overview_domains_design.md) (issue #282)

## 1. Problem

`shared.md`'s "Fresh context" rule told every narrative to set its example up
again in full and to define again each term it uses. In a tag with several
narratives, the same terms and examples were then written out in each, each time
in slightly different words. A reader moving between them met one idea under
several definitions, and nothing caught the drift. Overlapping narratives were
also written side by side: nothing asked whether a new question was a section of
an existing narrative, and nothing merged two narratives once they overlapped.

## 2. Decisions

| Question | Decision | Why |
|---|---|---|
| Where do shared terms and examples live? | In one tag overview per parent tag: a narrative on the bundled `tag_overview` template, with Terminology, an Overview, Shared examples and a Glossary | One home per term and example, like every other rule of the skill. One page per tag, so a reader finds its map, examples and terms together |
| What does it cover? | Its first primary tag and that tag's descendants | It needs no new field: the tag tree already says what is under what. A narrative goes to the overview of its home tag or the nearest ancestor that has one |
| Where does a term live? | In exactly one Glossary in the wiki, the one for the tag that introduces it; other overviews and their narratives link to it. The checks look a term up in every Glossary | One definition per term across the wiki, not per tag |
| What if two tags use one word for different things? | Neither keeps the bare word: each gets a precise name ("policy model", "routing policy"), one row each. Two rows defining one name differently are an error | The precise names resolve the confusion in the narratives too |
| What does the Glossary look like? | Every term, A to Z, one table under a ### per first letter (0-9 for the rest), letters without terms left out, a letter past 15 rows split into ranges by the next letters (### Pa–Pl). Columns: Term (bold full name, abbreviation, similar terms after "also:"), Kind (one of a fixed list, `KINDS` in `lib/tagoverview.py`, which the guide lists), Definition (canonical, cited), Link (optional) | The owner's structure: the label sets the intuition, the letters break a long list, and a letter heading has an anchor a narrative can link |
| What does a narrative keep? | Terminology holds only terms a Glossary defines, bold under their primary names and not linked per row: one line before the table links the Glossary they come from, and each row's second column gives, when it has any, only what the term is in this narrative. A term it needs that no Glossary holds is added to the overview's Glossary in the same run. A shared example is recapped in a sentence or two, a diagram when it helps, and linked, then what this narrative zooms into; its own assumptions only, those of a shared example staying with it; the overview as a prerequisite | The definition and the situation each live in one place, and the narrative spends its words on what it adds. A link per row ("[Glossary](…#5-r). Here, …") repeated one pointer on every line; the owner chose one link for the section (§6, item 1) |
| Which name does a narrative use? | The Glossary row's primary name, its most precise. Its other names go after "also:"; a narrative using one gets `TERM_NOT_PRIMARY`, an abbreviation of the primary name aside. A bare word two precise names share is an alias of both | The vaguer word stays findable, and the check names the precise choices |
| What if the tag needs more than a paragraph? | The Overview gives one paragraph on what the tag is. When that and the shared examples can't make it clear, a "What is the tag?" concept narrative is written and linked from the Overview | The overview consolidates; it doesn't teach the concept |
| What counts toward the budget? | Only the Overview. Terminology isn't counted in any template; a section whose skeleton holds a `<reference: …>` line (Shared examples, Glossary) is reference content, reached by anchor | The examples and Glossary grow with the tag; the budget is for what a reader reads through |
| What does the Overview list? | The tag's narratives in reading order, each with its owns line, generated between markers by `finish-narrative` and `wiki-check --fix` | It is derived from the manifest, so it stays current. Like Before you read, it counts neither as words nor as a change |
| What does a shared example hold? | The situation only, set up clearly first: the scene, its parts with names and units, the values, every case the narratives use, its labelled picture; no mechanism, which the narrative that owns it works through. About 250 words; one that needs more moves to its own page, linked from the overview, with no template of its own | The details belong in the right narrative; the overview only makes the situation clear |
| What does a narrative own? | `owns`, one line in its manifest entry (`finish-narrative --owns`), shown on its tag pages and in its overview's list | Overlap shows at a glance, and lint compares the lines within a tag |
| What happens to overlapping narratives? | Before writing, a question that an existing narrative covers from another angle is asked about: expand, merge or new. A merge removes the absorbed one with `manifest remove narratives <key> --replaced-by <slug>` | The one question a build asks, like a bare topic. The command repoints every link, keeping an anchor only where the target has that section, and moves prerequisites and `built_on` |
| How does the book show it? | It opens its tag's part; its list becomes the part's contents, each narrative with its part and owns line; its Glossary moves to Appendix B, merged A to Z with every other overview's, with the kind and part of each term, and links to a letter go there ([book_design.md](book_design.md) §5) | A reader of the printed book finds every term in one place at the back, and each part opens with its map |

## 3. Data model

- **The tag overview:** a narrative with `template: tag_overview`; its first primary tag is the tag it covers.
- **`owns`:** an optional string in a narrative's manifest entry; kept across finishes unless `--owns` is given again.
- **A term cell,** in the Glossary or a narrative's Terminology: `**full name** (ABBR), also: other name`. Its names are the bold text without the parentheses, each abbreviation in them, and each name after "also:", compared case-insensitively.
- **A definition's canonical part:** the text before "here," (opening the cell, or after ";" or "."), empty when the row gives only the instance, with links to the overview (and their text), citations and markers removed, other links as their text, spaces collapsed, case and closing punctuation ignored. The Glossary's definition is its third column.
- **A Terminology row's context** (under a tag overview): its second column, compared through its canonical part. Where "here," still opens it, the part after it is context too.

## 4. Checks

- **`narrative-format`, for a narrative a tag overview covers, and the overview itself:**
  - `TERM_NOT_IN_GLOSSARY` (error): a Terminology row whose term, by any name, is in no Glossary; marker, annotation and abbreviation rows aside (an abbreviation row is `finish-narrative`'s bookkeeping, and it adds none for an abbreviation a Glossary gives its term).
  - `SHARED_TERM_DRIFT` (error): a row restating its Glossary definition (the covering overview's when it holds the term): it carries a citation, or its canonical part, compared word by word with punctuation aside, opens with the whole definition, is the definition's first three words or more, or shares its first five words. Context that names the instance passes: "the 8-billion-weight model that scores answers A and B" shares only "the" with "the model that …". The term's name alone (an abbreviation row) and an empty cell pass.
  - `TERMINOLOGY_LINK_MISSING` (warning): a Terminology table with rows and no line before it linking a tag overview's section (the overview's own: a `#` anchor).
  - `GLOSSARY_LETTER_LINK` (warning): a link to a tag overview's Glossary letter or range section (`#59-o`) instead of its Glossary section: adding a letter renumbers the letters after it, breaking such links in every narrative that has one. (A shifted anchor is still repaired by `finish-narrative`, as any `NARRATIVE_ANCHOR`.)
- **`narrative-format`, `SHARED_TERM_DRIFT` elsewhere (error):** in a narrative no overview covers, a Terminology row whose term is in a Glossary and whose canonical part is neither empty, the term's name, nor its definition there: such narratives still define their terms, and link and copy a Glossary's.
- **`narrative-format`, `TERM_NOT_PRIMARY`:** an "also:" alias instead of the primary name, an error in Terminology, a warning in prose (whole words, outside code and links, an abbreviation of the primary name aside).
- **`narrative-format`, in a tag overview (warnings):** `GLOSSARY_ORDER`, a row out of alphabetical order or under a ### that isn't its letter or range; `GLOSSARY_SECTION_LONG`, a section past 15 rows; `GLOSSARY_KIND_UNKNOWN`, a Kind not in the list; `SHARED_EXAMPLE_LONG`, a shared example past 250 words.
- **`wiki-check`, `TERM_NAME_CLASH` (error):** one name two Glossary rows, in one overview or two, define differently; `GLOSSARY_DUPLICATE` (warning), a term two Glossaries both hold.
- **`wiki-check`, `TERM_NOT_SHARED` (warning):** a term two or more narratives under the overview define in their Terminology that no Glossary holds; marker, annotation and abbreviation rows aside.
- **`wiki-check`, `TAG_OVERVIEW_LIST_OUTDATED` (error):** the overview's generated list isn't what the manifest gives; `--fix` rewrites it.
- **Lint:** compares the owns lines and Abstracts within a tag; two narratives explaining one mechanism, or one example set up twice, is a decision: merge, or move the example to the overview.

## 5. Instructions changed

- `shared.md`: "Fresh context" becomes "Shared context", the rule's one home, including Terminology under a tag overview.
- `shared-guide.md`: reusing a key example points to it.
- `steps/narrative.md` §1: the overlap question, and the rule for a section, an FAQ entry or a narrative of its own; §3, when to start or update the tag overview, and adding a new term to its Glossary in the same run; §4, `--owns`.
- `workflows/build.md` §1: the overlap question asked before the run starts.
- `steps/lint.md`: overlap across a tag.
- `tag_overview/template.md` and `tag_overview/guide.md`: the overview itself, and the matching rule in its Length section.

## 6. For the owner to weigh

1. **Terminology under a tag overview:** the owner's decision: every term is already in a Glossary, linked once for the section, each row adding only this narrative's context. A restatement in other words that shares neither the definition's opening nor a citation passes the check; lint's consistency review is the net for it.
2. **"also:" names are matched,** and clash like any name unless both rows list the word after "also:": a similar but different term belongs in its own row, or in the Link column, not after "also:".
3. **Nested overviews:** an overview under another's tag takes its narratives; the outer Glossary isn't checked for them.
4. **Merging deletes the figures folder** of the absorbed narrative: copy a figure into the absorbing narrative's folder first.
