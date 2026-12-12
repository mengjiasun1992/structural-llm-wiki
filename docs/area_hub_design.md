# Design: area hubs, one home for an area's shared terms and examples

- **Status:** proposed and built in this pull request, for the owner to check
- **Wiki design:** [structural_llm_wiki_design.md](structural_llm_wiki_design.md) §4.4, §4.5.2, §4.5.4, §7.4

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
| Where do shared terms and examples live? | In one hub per area: a narrative on the bundled `area` template, with an Overview, Shared terms and Shared examples | One home per term and example, like every other rule of the skill. One page per area, not one per kind, so a reader finds the area's map, terms and examples together |
| What is an area? | A parent tag and its descendants, declared by the hub's first primary tag | It needs no new field: the tag tree already says what is under what. A narrative goes to the hub of its home tag's nearest area, so each term lives in exactly one hub |
| What does a narrative keep? | Terminology highlights the terms most relevant to it: a hub term copied word for word, linked to the hub, then its own instance after "; here,"; a reused example linked, recapped in one or two sentences, and worked on; the hub as a prerequisite | The reader still never needs the link to follow, and every copy of a term says the same |
| How are term rows linked? | To the hub's Shared terms section, or the ### sub-area under it | A table row has no anchor in the syntax all four renderers share (`lib/compat.py`) |
| What counts toward the hub's budget? | Only the Overview. A section whose skeleton holds a `<reference: …>` line is reference content, reached by anchor | The terms and examples grow with the area; the budget is for what a reader reads through |
| What does the Overview list? | The area's narratives in reading order, each with its owns line, generated between markers by `finish-narrative` and `wiki-check --fix` | It is derived from the manifest, so it stays current. Like Before you read, it counts neither as words nor as a change |
| When is an example its own page? | Past about 400 words or several figures, as an exception, linked from the hub; no separate template | Most examples are a few paragraphs |
| What does a narrative own? | `owns`, one line in its manifest entry (`finish-narrative --owns`), shown on its tag pages and in its hub's list | Overlap shows at a glance, and lint compares the lines within a tag |
| What happens to overlapping narratives? | Before writing, a question that an existing narrative covers from another angle is asked about: expand, merge or new. A merge removes the absorbed one with `manifest remove narratives <key> --replaced-by <slug>` | The one question a build asks, like a bare topic. The command repoints every link, keeping an anchor only where the target has that section, and moves prerequisites and `built_on` |

## 3. Data model

- **The hub:** a narrative with `template: area`; its first primary tag is the area's tag.
- **`owns`:** an optional string in a narrative's manifest entry; kept across finishes unless `--owns` is given again.
- **A term row:** `| **name** (alias, alias) | definition |`. Its names are the bold text without the parentheses, and each alias, compared case-insensitively.
- **A definition's canonical part:** the text before "; here," or ". Here,", with links to the hub (and their text), citations and markers removed, other links as their text, spaces collapsed, case and closing punctuation ignored. What follows is the narrative's instance.

## 4. Checks

- **`narrative-format`, `SHARED_TERM_DRIFT` (error):** a Terminology row of a narrative in an area whose term, by name or alias, is in the hub's Shared terms, and whose canonical part differs from the hub's definition.
- **`wiki-check`, `TERM_NOT_SHARED` (warning):** a term two or more narratives of an area define in their Terminology that the hub lacks; marker, annotation and abbreviation rows aside.
- **`wiki-check`, `AREA_LIST_OUTDATED` (error):** the hub's generated list isn't what the manifest gives; `--fix` rewrites it.
- **Lint:** compares the owns lines and Abstracts within a tag; two narratives explaining one mechanism, or one example set up twice, is a decision: merge, or move the example to the hub.

## 5. Instructions changed

- `shared.md`: "Fresh context" becomes "Shared context", the rule's one home.
- `shared-guide.md`: reusing a key example points to it.
- `steps/narrative.md` §1: the overlap question, and the rule for a section, an FAQ entry or a narrative of its own; §3, when to start or update the hub; §4, `--owns`.
- `workflows/build.md` §1: the overlap question asked before the run starts.
- `steps/lint.md`: overlap across a tag.
- `area/template.md` and `area/guide.md`: the hub itself, and the matching rule in its Length section.

## 6. For the owner to weigh

1. **The instance separator:** "; here," and ". Here,". A narrative that wants a different phrasing must use one of these, or its row is drift.
2. **Nested areas:** a hub under another hub's area takes its narratives; the outer hub's terms are not checked for them. A term both need lives in the outer hub, and the inner narratives copy it there by hand.
3. **Merging deletes the figures folder** of the absorbed narrative: copy a figure into the absorbing narrative's folder first.
