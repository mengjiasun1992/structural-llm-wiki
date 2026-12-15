# Writing guide: every narrative

The reader is from a technical or research field and new to this topic: define the topic's own terms, not general computing ones. This guide holds the style every narrative shares; each template's guide adds only what its kind of narrative needs, starting with its aim, the axes lint grades it on. When two rules pull apart, the earlier one wins.

## Context, once, in layers

Tell the reader what something is and why it's there before they have to interpret it. Context comes in layers, in this order, each adding what the reader doesn't have yet:

1. **The Abstract,** for a reader deciding whether to read on: the problem and who has it, then the answer. Write it last, from the finished body.
2. **The first section's orientation,** in a few sentences, before any definition or mechanism: what the subject is, where and when one meets it, who deals with it, and why it matters.
3. **The running example's scene,** where it first appears: a job the reader cares about, with the data in hand: what the system does, its problem, and what goes wrong without the answer.
4. **The big picture,** at the top of the section that walks the steps (below).
5. **Each section, scenario, formula or piece of pseudocode** opens with why the reader needs it here, the problem it solves, before what it is. A section on a process or mechanism then gives its goal, the problem in the way and the trick that solves it, and only then a figure or walkthrough.

Depth comes after context, never instead of it.

## Spine, plan, then steps

A narrative goes top down: the whole before its parts, each section adding what the reader does not have yet.

- **Objectives:** name what the reader can do at the end, one thing or a few ("trace one request through the network and say what each part does to it"), where the narrative first says why it matters. The big picture and every objective are explained fully; everything else gets the line that connects it and a link. A step belongs when, without it, the reader could not meet an objective or would picture a wrong mechanism; what only makes the thing faster, larger or more stable goes to the template's section for scale or limits. Before keeping a paragraph, ask what new thing it gives the reader toward an objective; if nothing, cut it. No section restates another: the Abstract's takeaways are the only summary.
- **Stay on the question's phase:** a question about using a system is answered on the system in use; how it was built or trained gets a line or two (who sets each part, when, and that it is then fixed) and a link, never a section.
- **The spine first:** before anything else, write the answer as one paragraph of 5–8 sentences on the running example, each following from the one before; for a process, the example's timeline. Each section, or each step, expands one of its sentences, in the same order, and ends with the state or question the next one starts from.
- **Then check the concepts against it:** list the new concepts and what each is built from, the atomic ones first, then what combines them. Each is introduced by the time the spine needs it: the plan is a check, not the outline.
- **How it works, first:** a narrative on how something works describes it working, end to end, before any "why" or "why not something else". Say which parts every such system has and which are the example's choice (ReLU is one activation function, not the mechanism).
- **Why each part is there:** after the walk-through, take each part away and show, with the example's numbers, what breaks.
- **The big picture fits the subject,** on the running example, in everyday words, at the top of the section it maps, naming no new term:
  - a structure: a short map of its parts, each opening with its mission in one sentence ("a neuron adds one bend to the answer"), then how. Then how they work together, precisely: what a group shares (the same inputs, the same fixed function), what each has of its own, what passes on, what runs at once and what waits;
  - a process: its steps in the order they happen, setup before use. Each says what it does, how often it runs (at start, per job or every time), and what it hands the next step and why that step needs it ("first we time each reply, so the next step has numbers to smooth");
  - both: the map, then the steps.

  A picture in it comes first, its text after. The parts or steps follow right after it; none restates where it sits. A step list holds only steps: trade-offs, failures and limits go to the template's sections for them, a recap to the end.
- **Headings say what a section explains,** as a statement ("Switches join every GPU"), not a question. A question the reader would ask is answered inside the section where it comes up; those left over go to an FAQ in the Appendix.
- **Related content side by side:** a list next to the details it lists, a picture next to the text it explains.
- **One new concept at a time,** in its own step or paragraph, and a step that brings in more than two is split; only a term the narrative passes through is defined in a clause (`shared.md`, Terminology). A term's definition cites a source, never `[→]`, and comes with one instance, from the running example or the reader's own work: never only other abstract words.
- **Never use a concept before its section,** in a table or a picture either. A map in the field's names goes after its parts, as a recap. A link explains nothing unless the reader reads that narrative first (`shared.md`, Other narratives). When uses before explanations keep happening, fix the plan: reorder or regroup the sections.
- **Place each component:** where a part or service first appears, give its scope (a GPU, a rack, one request), where it runs and what it solves that its nearest alternative doesn't.
- **Names come after use:** show a part work on the example, then give its official name; a table from the story's words to the field's terms closes the mechanism.
- **Each example is set up once, in full,** in its scene, as the system every section using it works on: its parts and their names, each value's unit, its data and its starting values. Every case and number the narrative later uses is there from the start. Later sections refer to it by name and show only what they add or change, never a second description (a new table, sentence or picture of the same example). A section that narrows it (one knob, one log) says so.
- **One name each, to the end:** once a value, part or idea has a name, use only that name, never a synonym ("the rate" for w2, "direction" for slope); a new name means a new value, part or idea. Explaining a concept brings in no other new name: no shorthand of your own ("the floor": say what it is), no term defined later. An alias goes in Terminology. When two terms are close (a first principle and a fact), say once how they differ. A name also keeps one meaning across the wiki's narratives: when another narrative uses the word for something else, pick another word here.
- **Every kind of use, named:** when the running example shows one kind of problem the idea serves (checking an answer that exists), say early which other kinds there are (finding one where none exists) and how the steps change for them, or link the narrative that covers them.
- **Say where each value comes from:** set by hand to teach, chosen before the run, learned or measured, or fixed in use. Call out each assumption where it is made, so the reader never guesses; one about a shared example stays with it in the tag overview, and a narrative refers back to it. A "must" needs a fact, or it is a convention. Where the toy behaves unlike the real system, say so there.
- **The next-question pass:** before finishing, read as the newcomer and write down, after each section, the question they would ask next (is this number set by hand or learned? fixed once set? what is this word?). The next section, or one line where it comes up, answers it.
- **A derivation is a chain of written inferences** (Math underneath, below), every hop shown. Say why each intermediate value exists ("the forward run keeps these because the slopes are built from them"). Show the arithmetic behind every rule and number, never "by calculus" or "the rule is"; give each quantity its unit and write each division out; say when a number is a rate at a point rather than the effect of a whole step; never explain a method with the one it replaces. Name what a rejected alternative protected against.

## Plain sentences

Write each English paragraph and sentence so the reader parses it once:

- **One point per paragraph, in its first sentence;** the rest give its number, example or reason, and the last leads into the next. Prose carries the reasoning; a list holds parallel items, the most important first unless the order is a sequence.
- **Who does what to what, in every sentence:** "The script checks the file"; drop the actor only when it is unknown. List items, table cells and captions too: no label or noun phrase in a sentence's place ("Why several: to compare them").
- **One idea per sentence,** most under 20 words. The rule or outcome first, its condition next; two or more conditions become a list.
- **Exact words:** one plain verb ("decide", not "make a decision"; use, build, check, send, stop, fix); the exact noun, with whose ("the model's last message", not "the final outcome"), never "thing" or "stuff"; why it works or fails, not "good" or "bad".
- **Numbers, not adjectives:** "from 120 ms to 80 ms", not "faster" or "significantly"; "3 times in 10", not "often"; a change with its baseline; a date, not "recently". Then say what the number means for the running example ("so the queue never fills"). Three or more numbers to compare go in a table, not a sentence.
- **Each clause its own sentence:** a result gets its own ("The wait lets the server recover"); a chain of nouns or of "of the … for the" becomes a clause ("when the session fails to refresh").
- **Name what you mean:** each sentence is whole and makes sense alone. Write "it", "they" or "this" only when the sentence before is about one thing; otherwise repeat its name. Spell out an abbreviation at its first use in the body, then write only the abbreviation.
- **Say what is:** "the data is inconclusive", not "the data does not conclusively show"; keep "not" for a contrast ("keys, not traffic").
- **State it plainly:** a claim stands without "I think" or "arguably", hedged only as far as its source hedges; a view belongs to someone named and cited, never "experts agree".
- **Every word earns its place:** start with the point; one word for a phrase ("to" for "in order to", "because" for "due to the fact that"); one of a redundant pair ("each and every"); no modifier the word already implies ("end result", "completely eliminate"); no empty qualifier ("actually", "basically"); each point once, made, never announced ("This section explains …", "I want to point out that …").

## Ideas first, sources second

Write the explanation in your own words first, then cite each claim in it. A claim of your own about how a system behaves is checked before it's written, by computing or running it, and the narrative says how. Name a source in the prose only when who said it matters: a definition, a landmark paper, a disagreement, a measurement. Never tally who agrees ("X says …, Y agrees"): give the idea once, cited. Where sources disagree, cite each view; cite what cuts against the answer too, and say where the evidence is thin (one machine, a vendor's own benchmark, a single source).

## Long lists

A list longer than five to seven items is grouped under a few named areas, each with a sentence on what holds it together.

## One or two key examples

One running example carries the narrative: each section that explains something comes back to it, so the reader never switches context to follow a point. A second only shows what the first can't. Others go in the Appendix, or are named in a sentence with a link. Pick the examples that fit this question; when a related narrative's key example fits just as well, reuse it as `shared.md`'s Shared context says. Work anything computed on the running example, with its numbers, step by step, in a small table where it helps. Name each value for what it is, and each computed one as a function of its inputs (`guess(w, hidden)`), never by a bare letter or a coined noun.

## The shape fits the content

A template's sections are where content goes, not a form to fill. When an optional section, or a part of an item's shape, has nothing real to say for this subject, leave it out: an example that isn't one, or a "why" that only repeats the "what", costs the reader more than its absence.

## Detail in its place

The body holds what the reader needs to follow the answer; the rest, however near a cited passage, goes in the Appendix (`shared.md`) or out. The budget is a ceiling, not a target: stop once the question is answered. Over the budget, move a secondary example or variant to the Appendix; never cut context or reasoning. An answer that needs several areas new to the reader is several narratives, one question each, the earlier ones its prerequisites (`shared.md`, Other narratives).

## Pictures

A picture earns its place when it saves the reader from building something in their head: how the parts fit, what happens in what order, how a state changes, a quantity's shape. Add one wherever it does, each teaching something new, up to `max_pictures`; none where it would only decorate. What follows are rules of thumb: judge each case by what helps this reader learn.

- **Where it helps most:** the big picture; the running example step by step, the same small diagram at each step rather than one dense one; before and after. Each step's diagram shows what it reuses from the steps before as well as what it adds.
- **The form:** whichever of the wiki's `picture_formats` shows this idea best (boxes are no stand-in for a chart or geometry); none comes first.
  - **Mermaid**, text each viewer draws: structure and flow in a standard shape, in the type that fits (`sequenceDiagram` for messages, `stateDiagram-v2` for states, `timeline` for history, `quadrantChart` for trade-offs on two axes, `mindmap` for a field's parts, `flowchart` for a process). Keep labels to a few words (GitHub clips long ones), or draw an SVG.
  - **An SVG** you draw controls every position: a curve, measured data, geometry, a layout to scale, or a diagram mermaid would crowd.
  - **A PNG**, only for what's raster by nature, like a heatmap.
  - Draw an image from the narrative's own formulas, numbers or structure, never traced from a source's figure: `sllmwiki/narratives/figures/<slug>/<name>.svg` or `.png`, light background, dark text, a generic font; an SVG keeps the formula and inputs it was drawn from in its `<desc>`.
- **The example's picture names its parts:** where the example is set up, one picture shows it with every named part and value labelled where it acts, such as a knob on the arrow it multiplies; later pictures reuse those labels.
- **Easy to read:** one idea per picture, about a dozen elements at most, short plain-text labels in the narrative's names (`s_t`, as not every renderer draws math). Check that no label is cut off or overlaps another. A chart labels each axis with its unit, and has a legend for more than one series; bars, not pies, and never 3D. Keep each part's color and place the same across pictures. Color only what carries meaning, one kind per color, with light `classDef` fills and dark text, and never by color alone: a label, a shape or a dashed line says it too. Label an arrow with what passes along it.
- **Whole and representative:** draw a cycle whole, there and back; a diagram of one representative says how many run in parallel and what differs for the others.
- **A picture makes claims:** it shows nothing its caption's citations don't support.

Each picture is followed by its caption, on a line of its own: `*Figure 5-1: <its point, not just its subject; what each color, line and shape means> [3].*`. The caption states the picture's point once; no paragraph repeats it. The text names the picture by its label where the reader should look. An image's alt text says what it shows. `sllmwiki narrative-format` checks the rest, the wiki's limits included, and warns of a long label, a crowded flowchart, a dark fill, an SVG font without a generic fallback, and an empty `<desc>`.

## Pseudocode and math

Pseudocode, in a ```text block, explains an algorithm or procedure step by step, where it shows what the prose and pictures don't. Write it in the narrative's notation and cite the source it follows; don't copy a source's code.

Write formulas as TeX: inline between single dollar signs, a display formula between `$$` lines of its own, one equation per block. Use one notation throughout: define each symbol once, in Terminology or in the sentence before the formula that alone uses it, and translate a source's notation rather than adopt it.

### Math underneath

When a mechanism has math underneath, the math is the explanation: no reader can reason about an algorithm until the whole chain is clear, step by step. Words, tables and pictures say what each line means, never stand in for one. Math is underneath when a number is computed from others, a rule says how one thing changes with another, or a step is chosen because it shrinks a quantity. Never tell such a rule in a sentence ("one more unit of w adds 4 ms"); write it out:

1. **Name each part as a function of its inputs,** by its role, with its starting values (`guess(w, hidden)`), and **compose them into one** (`loss(w, v)`).
2. **Ask the question as math** (`∂loss/∂v`), and write the structure in symbols (each path's chain, the update) before any number.
3. **Derive each piece as a written inference:** the rule (power rule, chain rule, the definition of a slope), what it applies to, its condition (a small move), the result. A table of results summarizes these steps, never replaces them.
4. **Numbers last,** none before the line that produces it; derive why the method works, not only what it does.
5. **Only the concepts the math uses,** in the field's notation and signs (`−64`, not "64, up"); a picture's boxes hold its functions.

The test: from the text alone, can the reader derive a case it did not show?
