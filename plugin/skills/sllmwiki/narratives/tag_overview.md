# Writing guide: tag overview

## Audience and purpose

**Takeaway:** a reader of any narrative under the tag finds each shared term and example defined once, in one place.

**Aim:** canonical, complete, concise. Canonical: each term defined once, from the source that defines it most exactly, cited, under a name that means one thing; each example's situation set up once, with every value its narratives use. Complete: every term the tag's narratives list in Terminology, and every example two or more reuse. Concise: an Overview a reader takes in at a glance, and examples that set the scene without explaining it.

A tag overview answers no question of its own: it is what the narratives under a parent tag share (`shared.md`, Shared context). It covers its first primary tag and every tag under it, so record that tag first (`--primary <parent tag>`); a narrative belongs to the overview of its own tag or its nearest ancestor that has one. Title it "What do the narratives on <tag> share?".

**A domain overview** sits on a tag whose children's overviews are its areas (`DOMAIN_WITHOUT_OVERVIEW`). Its Overview says how the areas divide the domain, in a third of the budget, and its list puts them first, in reading order. Its Glossary holds only the domain's own terms; a shared one stays in the area that introduces it.

## Voice and tone

Present tense, neutral: a reference, not a story. Definitions in the defining source's own terms where they are exact.

## Structure

- **Terminology:** only the terms the Overview and the Shared examples need, as in any narrative under the tag (`shared.md`, Shared context): its line before the table links this page's own Glossary section by its anchor.
- **Overview:** one paragraph on what the tag is, then what it covers and how its narratives connect, with its map. When that paragraph and the shared examples can't make the tag clear, write a "What is <tag>?" narrative on `concept_brief_overview` and link it here; otherwise there is none. `finish-narrative` and `wiki-check --fix` write the list of its narratives after your text, in reading order, each with its owns line: never edit it.
- **Shared examples:** one ### each, for an example two or more narratives reuse; one only one narrative uses stays in it. It sets up the situation only, clearly and first: the scene and what goes wrong without the answer, its parts with names and units, the starting values and the assumptions behind them, every case a narrative uses, and its labelled picture. Narratives recap it and refer back here for its values and assumptions. It explains no mechanism: the working-through belongs in the narrative that owns that mechanism. About 250 words each; one that needs more moves to a page of its own, linked from here.
- **Glossary:** every term the tag introduces, A to Z, under a ### per first letter (### A, ### B, …; ### 0-9 for the rest), letters with no terms left out. A letter past 15 rows splits into ranges by the next letters (### Pa–Pl, ### Pm–Pz). It replaces the Appendix's Glossary, which you leave out. Its four columns:
  1. **Term:** the primary name in bold, the most precise one, its abbreviation in parentheses, then the other names it goes by after "also:": `**Policy model** (PM), also: policy`. Narratives write the primary name; an alias in their Terminology is an error, in their prose a warning (`TERM_NOT_PRIMARY`), an abbreviation of the primary name aside. So list the bare, vaguer word as an alias, and the check catches it;
  2. **Kind:** one label that sets the intuition. **Kinds:** concept, algorithm, model, library, framework, service, API or protocol, hardware, metric, data.
  3. **Definition:** the full canonical definition, cited; no instance, no "here", no `[→]`;
  4. **Link:** the narrative or section that explains it, or an external document; empty when there is none.

**One term, one row, one meaning.** A term lives in exactly one Glossary in the wiki, the one for the tag that introduces it; another overview, and its narratives, link to that Glossary instead of repeating it. When two tags use one word for different things ("policy"), neither keeps the bare word: give each a precise name ("policy model", "routing policy"), one row each, and list the bare word as an alias of both, so `TERM_NOT_PRIMARY` names the choices wherever it appears.

## Examples

The overview's examples are the tag's shared ones, each set up in its ### and nowhere else; the Overview names them in a sentence each.

## Evidence

Cite each definition and each fact of an example to the section that states it, as in any narrative. A term the narratives define differently gets the definition of the most authoritative source; the others are aligned to it.

## Length

Only the Overview counts toward the budget, and Terminology, as in every template, doesn't; the Glossary is reference, as long as the tag needs.

The checks: `narrative-format` reads each Terminology row under the tag, this overview's included, against the Glossaries, matching any of a term's names, case aside: a term in none is an error (`TERM_NOT_IN_GLOSSARY`), abbreviation rows aside; a row restating its Glossary definition, by citing or by opening with the definition's words, is an error (`SHARED_TERM_DRIFT`); a table with no line before it linking a Glossary is a warning (`TERMINOLOGY_LINK_MISSING`), and so is a link to a letter's section (`GLOSSARY_LETTER_LINK`). `finish-narrative` adds no Terminology row for an abbreviation a Glossary gives its term. Here it warns on a row out of order or under the wrong letter or range (`GLOSSARY_ORDER`), a section past 15 rows (`GLOSSARY_SECTION_LONG`), a Kind not listed (`GLOSSARY_KIND_UNKNOWN`) and an example past 250 words (`SHARED_EXAMPLE_LONG`). `wiki-check` reports one name two rows define differently (`TERM_NAME_CLASH`, an error), a term in two Glossaries (`GLOSSARY_DUPLICATE`), and a term two narratives under the tag define that no Glossary holds (`TERM_NOT_SHARED`), abbreviations aside: add it here.

## Checklist

- [ ] Its first primary tag is the parent tag it covers.
- [ ] Every term its narratives list in Terminology is in one Glossary, A to Z, with its kind, one cited definition and no instance, under a name that means one thing.
- [ ] Every example two or more narratives reuse sets up its situation once, with every case and value they use and its picture, and explains no mechanism.
- [ ] The Overview is short, with its map, and says how the narratives connect.
