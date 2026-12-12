# Writing guide: area hub

## Audience and purpose

**Takeaway:** a reader of any narrative in the area finds each shared term and example defined once, in one place.

**Aim:** canonical, complete, concise. Canonical: each term defined once, from the source that defines it most exactly, cited; each example set up once, with every value its narratives use. Complete: every term two or more of the area's narratives define, and every example two or more reuse. Concise: an Overview a reader takes in at a glance, a definition in a line.

A hub answers no question of its own: it is what the area's narratives share (`shared.md`, Shared context). Its area is its first primary tag and every tag under it, so record that tag first (`--primary <parent tag>`); a narrative belongs to the hub of its own tag's nearest area. Each term lives in exactly one hub. Title it "What do the narratives on <area> share?".

## Voice and tone

Present tense, neutral: a reference, not a story. Definitions in the defining source's own terms where they are exact.

## Structure

- **Terminology:** only what the Overview needs that Shared terms doesn't hold, often just the rows `finish-narrative` adds; when there is none, one line pointing to Shared terms.
- **Overview:** what the area covers and how its narratives connect, with its map. `finish-narrative` and `wiki-check --fix` write the list of its narratives after your text, in reading order, each with its owns line: never edit it.
- **Shared terms:** one row per term. The first cell is the term in bold, its aliases in parentheses after it: `**reward model** (RM, preference model)`. The definition is canonical: it holds no instance, no "here", and no `[→]`; cite its source. Used by links each narrative that uses it. Group rows under ### sub-areas when the table grows long, so a narrative links the nearest section.
- **Shared examples:** one ### each, for an example two or more narratives reuse; one only one narrative uses stays in it. Set it up in full, as `shared-guide.md` asks of any key example: scene, named parts with units, starting values, every case a narrative uses, a labelled picture. One that grows past about 400 words or needs several figures may move to a narrative of its own, linked from here.

## Examples

The hub's examples are the area's shared ones, each set up in its ### and nowhere else; the Overview names them in a sentence each.

## Evidence

Cite each definition and each fact of an example to the section that states it, as in any narrative. A term the area's narratives define differently gets the definition of the most authoritative source; the others are aligned to it.

## Length

Only the Overview counts toward the budget; the terms and examples are reference, as long as the area needs.

`narrative-format` compares each Terminology row of a narrative in the area with the hub's row of the same term (`SHARED_TERM_DRIFT`): their names or aliases match, case aside, and the narrative's definition, up to "; here," or ". Here,", must be the hub's word for word, links to the hub, citations, markers, case, spaces and the closing period aside. What follows "here," is the narrative's own instance. `wiki-check` warns on a term two or more narratives of the area define that the hub lacks (`TERM_NOT_SHARED`), abbreviations aside: add it here.

## Checklist

- [ ] Its first primary tag is the area's parent tag.
- [ ] Every term two or more narratives of the area define is a row, with aliases, one cited definition and no instance.
- [ ] Every example two or more narratives reuse is set up once, with every case and value they use, and its picture.
- [ ] The Overview is short, with its map, and says how the narratives connect.
