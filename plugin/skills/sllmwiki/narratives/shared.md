# What every narrative shares

A narrative answers one question, for its template's reader. It starts from `sllmwiki narrative-format --skeleton <template>`, which joins this skeleton to the template's sections, and keeps them in that order.

## The top and the appendices

- **Title:** the question, exactly as asked.
- **Abstract:** one sentence on the problem and who has it, the answer in two or three, then 3-5 key takeaways, each a line the reader should remember; all within the template's word range, so a reader can stop there.
- **Terminology:** only the terms the whole narrative leans on, one line each (under a tag overview, see Shared context); `sllmwiki finish-narrative` adds a row for each abbreviation the text spells out. Define any other term in a clause where it's first used, and put it in the Appendix's Glossary when a reader may need it again.
- **Appendix** (when needed): what a reader may want but doesn't need to follow the answer: the Glossary, a derivation, an example beyond the key ones, a table of values, a lesser variant. Each item is a ### subsection that still serves the question, and the body links to it where it's relevant. Its Before you read and Where to go next come first, written by `sllmwiki finish-narrative` from the prerequisites, the narratives whose concepts this one uses without explaining them, and from the narratives that need this one; it also points to them under the title. Add your own next reads, the questions this one opens, under Where to go next.
- **SMEs** (when known): who to ask, the evidence, and one specific question each.
- **References:** the sources read in full, then the Citations list, which gives each citation number its target once.
- **Metadata:** version, template, model, dates, history and the reading plan. `sllmwiki finish-narrative` keeps it, and the minutes of a reading-time line, `*About 1 min read.*`, written under the title when the audience wants one.

## Other narratives

When the narrative mentions a concept another narrative covers, say it in a sentence consistent with that narrative, under its name, and link to it there, to its section where one fits: the link replaces a second explanation, not that sentence, since a reader may not have read it. A concept the narrative uses without explaining makes that narrative a prerequisite. Never state the narrative's own place in a reading order ("read it second", "the first of three"): its prerequisites generate the order, which stays current as narratives are added.

**Shared context.** Write for a reader who read the prerequisite long ago: never lean on it to set up an example or a term ("as before"). Under a tag with a tag overview (the `tag_overview` template), the overview is a prerequisite and holds what its narratives share. Terminology then lists only terms a Glossary defines, bold, by its primary name, after one line linking that Glossary ("Definitions: [<tag> Glossary](<overview>.md#<n>-glossary)."), not a letter (they renumber); a row's second column says only what the term is in this narrative, or stays empty. A term no Glossary holds goes into the overview's Glossary in this run, not here. A shared example, with its assumptions, is recapped with the overview's numbers in a sentence or two (a diagram when it helps) and linked; then say what this narrative zooms into. A single-use example is set up here in full. `narrative-format` checks the rows.

## Citations

Cite every claim a source makes as in a paper: a numbered link to the section that makes it, inside the sentence before its punctuation, several separated by commas:
`Retries back off exponentially [\[3\]](../sources/<slug>.md#<section>), [\[6\]](…).` `sllmwiki finish-narrative` numbers them and escapes the brackets. Cite the section, never just the file nor the page's title; a fact in the lead text, under the title before the first section, cites `#lead`. In a code source, cite the lines: `#L10-L20`.

## What the sources don't say

Write it as yours, marked, never as a source's. When markers are on (the default), put the marker where a citation would go: at the end of the statement, before its punctuation (a sentence, a list item or a table cell):

- `[→]`: your own conclusion, comparison, grouping, worked example or reconstruction, which no cited source states: `Both trade latency for consistency [→].`;
- `[?]`: something the question needs that the sources don't answer. Say what's missing; never fill it with a guess.

A number you compute from a cited formula, with its inputs shown, isn't your own reasoning: cite the formula's section. Mark at the level the reasoning spans: a section that is all yours (applying the ideas, a constructed scenario) marks its heading once, `## 8. Applying them [→]`, not each sentence. A statement is cited or marked, never both. With `markers = false` in Config.toml, leave markers out: an uncited sentence is then your own, and a gap is said in words ("the sources don't say …").

## Readers' annotations

Only with `reader_annotations = true` in Config.toml. An annotation is a reader's own view of a section, never a source or your reasoning. Write one only from what that reader said, once you agree on what it means, any conflict with the sources settled first. Reframe it in the narrative's style as a quote block of its own, `> [* <YYYY-MM-DD> <github username>] …`. It goes at the end of the section's own text, newest first, never inline nor in Terminology, SMEs, References or Metadata. It states the understanding you agreed on, corrections folded in, never the reader's first words beside a list of corrections; and it holds no citation or marker.

## Quoting

Explain in your own words and the narrative's language. Quote only a definition or key sentence, in quotation marks and its source's language (translated after it) with its citation, at most `max_quote_words` words (50 by default). Never copy tables, figures or passages.

## Formatting

Write plain markdown; `sllmwiki finish-narrative` adds the heading numbers and escapes and records the narrative, and `sllmwiki narrative-format` reports the rest.
