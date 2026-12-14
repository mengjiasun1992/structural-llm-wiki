# template: make or change one of this wiki's narrative templates

A wiki can bring its own templates, for kinds of answers the bundled ones don't fit: a folder in `sllmwiki/.templates/<name>/` with a `template.md` and a `guide.md`, offered next to the bundled ones; one named like a bundled template replaces it. A wiki that only wants a different length sets `max_words` or `abstract_words` in `Config.toml` instead (`[structural-llm-wiki-templates.<name>]`); do that, and stop here.

**The wiki's audience** isn't a template but one file before the skill and every guide, the one `Config.toml`'s `audience` names (init starts it empty in `sllmwiki/.templates/audience.md`; another path must stay out of the Obsidian vault, and `""` turns it off). Write the owner's description there (who the readers are, what they already know, what they need from an answer), at most 1000 words; rules a writer can check go in a closing `## Checklist`, which every narrative goes over before it is finished. `sllmwiki wiki-check` must not report `AUDIENCE_TOO_LONG`. End with `sllmwiki publish commit template --json` titled `"Audience"`, its body the profile in a sentence, and stop here.

## 1. Start from the closest template

From what the owner describes (the questions it answers, its reader, what each answer must contain), pick the closest template in `sllmwiki narrative-format --templates`. Then `sllmwiki narrative-format --new-template <name> --from <closest>` copies its `template.md` into `sllmwiki/.templates/<name>/` for you to change; copy the closest's guide next to it as `guide.md`: this skill's `narratives/<closest>.md`, or the wiki's own `guide.md`, which the command copies. To change a bundled template for this wiki only, give its own name. Choose a short noun for a new name, such as `postmortem`.

## 2. Shape the template

`template.md` is a header and the body sections; every narrative also gets the shared sections around them (Abstract and Terminology before; the optional Appendix and SMEs, References and Metadata after), so leave those out.

- **Header:** `description`, one line of what the template produces; `use_when`, the questions it fits, with two or three examples in the owner's words, and how it differs from the closest bundled template; `max_words` for the body and `abstract_words`, `[min, max]`. For readers new to the field, `stand_ins` may list the coined words narratives must not write, one `word: the field's term` line each, indented under it.
- **Body:** one `## N. Title` section per part every answer needs, in reading order, each with a `<…>` line saying what goes there. Mark a section a narrative may leave out `(optional)`. Where every answer needs a picture, give that section a `<picture: what it must show>` line, with the kinds of picture that fit (a timeline, a flowchart, a chart), not image formats: Config.toml's `picture_formats` sets those.

`guide.md` is how to write it, with at least these `##` sections: Audience and purpose, Voice and tone, Structure, Evidence, Length, Checklist (the bundled guides add Examples). Audience and purpose opens with a `**Takeaway:**` line, what the reader takes away, and an `**Aim:**` line, the axes lint grades every narrative of this kind on (`**Aim:** exact, safe. Exact: … Safe: …`), then what each means. Keep what still holds from the template you copied, and change what the owner's description changes. Say each rule once: what every narrative shares stays in this skill's `narratives/shared.md` and `narratives/shared-guide.md`.

## 3. Check it

`sllmwiki narrative-format --templates` must list it, with its aim, and no problem. `sllmwiki narrative-format --skeleton <name>` must show the skeleton you meant. In a wiki whose `language` isn't English, `--templates` warns of each new heading the wiki's language pack (`sllmwiki/.templates/languages/<tag>.md`) doesn't translate; narratives keep it in English until it does: say so in the summary.

## 4. Summary

`sllmwiki publish commit template --json '{...}'` with:
- `title`: `"Template: <name>"`;
- `checklist`: `"Template <name>: its use_when picks the right questions, and its sections are what every answer needs"`;
- `decisions`: what the description left open, and the choice you made;
- `body`: what it's for, the template it started from, and its sections.
