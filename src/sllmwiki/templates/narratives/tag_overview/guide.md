# Writing guide: tag overview

## Audience and purpose

**Takeaway:** a reader of any narrative under the tag finds each shared term and example defined once, in one place.

**Aim:** canonical, complete, concise. Canonical: each term defined once, from the source that defines it most exactly, cited; each example set up once, with every value its narratives use. Complete: every term two or more of the tag's narratives define, and every example two or more reuse. Concise: an Overview a reader takes in at a glance.

A tag overview answers no question of its own: it is what the narratives under a parent tag share (`shared.md`, Shared context). It covers its first primary tag and every tag under it, so record that tag first (`--primary <parent tag>`); a narrative belongs to the overview of its own tag or its nearest ancestor that has one. Each term lives in exactly one overview. Title it "What do the narratives on <tag> share?".

## Voice and tone

Present tense, neutral: a reference, not a story. Definitions in the defining source's own terms where they are exact.

## Structure

- **Terminology:** only the terms the Overview and the Shared examples need, as in any narrative, each copied from the Glossary.
- **Overview:** what the tag covers and how its narratives connect, with its map. `finish-narrative` and `wiki-check --fix` write the list of its narratives after your text, in reading order, each with its owns line: never edit it.
- **Shared examples:** one ### each, for an example two or more narratives reuse; one only one narrative uses stays in it. Set it up in full, as `shared-guide.md` asks of any key example: scene, named parts with units, starting values, every case a narrative uses, a labelled picture. One that grows past about 400 words or needs several figures may move to a narrative of its own, linked from here.
- **Glossary:** every term of the tag, A to Z, under a ### per first letter (### A, ### B, …; ### 0-9 for the rest), letters with no terms left out; it replaces the Appendix's Glossary, which you leave out. Its four columns:
  1. **Term:** the full name in bold, its abbreviation in parentheses, then similar terms, the other names it goes by, after "also:": `**Proximal policy optimization** (PPO), also: clipped policy gradient`;
  2. **Kind:** a short label that sets the intuition: algorithm, library, API, RL concept, hardware;
  3. **Definition:** the full canonical definition, cited; no instance, no "here", no `[→]`;
  4. **Link:** the narrative or section that explains it, or an external document; empty when there is none.

## Examples

The overview's examples are the tag's shared ones, each set up in its ### and nowhere else; the Overview names them in a sentence each.

## Evidence

Cite each definition and each fact of an example to the section that states it, as in any narrative. A term the narratives define differently gets the definition of the most authoritative source; the others are aligned to it.

## Length

Only the Overview counts toward the budget, and Terminology, as in every template, doesn't; the Shared examples and the Glossary are reference, as long as the tag needs.

`narrative-format` compares each Terminology row of a narrative under the tag with the Glossary's row of the same term (`SHARED_TERM_DRIFT`): any of their names match, case aside, and the narrative's definition, up to "; here," or ". Here,", must be the Glossary's, word for word, links to the overview, citations, markers, case, spaces and the closing period aside. What follows "here," is the narrative's own instance. It warns on a Glossary row out of order or under another letter (`GLOSSARY_ORDER`). `wiki-check` warns on a term two or more narratives under the tag define that the Glossary lacks (`TERM_NOT_SHARED`), abbreviations aside: add it here.

## Checklist

- [ ] Its first primary tag is the parent tag it covers.
- [ ] Every term two or more of its narratives define is in the Glossary, A to Z, with its kind, one cited definition and no instance.
- [ ] Every example two or more narratives reuse is set up once, with every case and value they use, and its picture.
- [ ] The Overview is short, with its map, and says how the narratives connect.
