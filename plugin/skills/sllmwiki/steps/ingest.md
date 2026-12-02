# ingest: save the sources the questions need

## 1. Find

- Look for 3-5 good sources per question; fewer good ones beat many weak ones.
- First list what the question's narrative can't miss, by its likely template:
  - concept: the standard definition;
  - technical: the specification or paper the method comes from, and how it's used;
  - comparison: each common candidate, and every dimension the choice turns on;
  - survey: every main area of the field, and its official or classic lists;
  - case study: the primary accounts (the postmortem, the report) and the timeline they give;
  - a wiki's own template: what its guide's Evidence section asks for.
- Search for each, the source of record first, then widen, until a source covers it or the searches show none does. Keep the searches you ran.
- Rank candidates by, in order:
  1. **Relevance:** the most relevant to the question and its tags first.
  2. **Authority,** among the sources you have access and a license to use:
     - A: the code, specifications and standards, original papers or creators, official docs;
     - B: textbooks and references;
     - C: practitioner write-ups and encyclopedias; use an encyclopedia to get oriented and to find the sources it cites.
  3. **Recency:** among equally relevant and authoritative sources, the newest, for the latest understanding of the topic.
- Skip any source already saved (`sllmwiki search sources "<keywords>"`). To refresh, `sllmwiki check-upstream --tags <tags>`, then save each it marks changed again with `fetch-source … --refresh`.

## 2. Judge before saving

- **Read the source's license or terms.** Record what you find: an SPDX id such as CC-BY-4.0, or "proprietary", or "unknown".
  - An RFC: `LicenseRef-IETF-Trust`, with `--license-url https://trustee.ietf.org/license-info`.
  - A work of the US federal government, made by its employees: `public-domain`. Not a contractor's, a state's or another country's work, nor anything the page quotes or credits to others; record those by their own terms.
- **Personal data or secrets** (the source policy, `SKILL.md`): save only the parts without them, and mark where you left text out.

## 3. Save

- **A copy:** `sllmwiki fetch-source <topic>-<source-name> --url <url> --tags <tags> --license <id> [--license-url <url>] [--published YYYY-MM-DD] --print`; `--print` shows what it saved, to read in the same call (a long source by its sections' openings: read the ones you need with `sllmwiki search section`). Save several in one Bash command.
  - Add `--file <path>` for a copy you already have.
  - PDFs, EPUBs and LaTeX are converted; an EPUB whose chapters are encrypted (DRM) is refused, so record a link. A LaTeX source in several files: put them in one folder and pass the main one with `--file`.
  - A table or figure a page only links to ("Full size table"): when a question needs it, save the linked page too, as its own source.
  - When it refuses (the source policy, a login, a format it can't read), record a link instead.
- **A link:** `sllmwiki manifest put-source <slug> --kind link --url <url> --license <id> --tags <tags> --abstract "<abstract>"`. A saved copy the wiki may not keep (`wiki-check` reports `SOURCE_POLICY`) becomes one in place with `put-source <slug> --kind link --drop-copy`; then fix the narratives citing it.

## 4. Abstract

A saved source stays in the language it was written in: never translate it. Read each saved source once, and write its abstract, in the wiki's language: 150-250 words on what it says and covers, using the source's own abstract when it has one. Save them all in one call: `sllmwiki manifest set-abstract --file <abstracts.json>`, a file outside the wiki holding `{"<slug>": "<abstract>", …}`.

## 5. Summary

`sllmwiki publish commit ingest --tags <tags> --json '{...}'` with:
- `title`: "Sources";
- `checklist`: "Sources: each is one you'd trust";
- `decisions`: anything the owner must decide, such as permission to keep a copy, and each A source you couldn't use or save, with its link and why;
- `body`: what the question can't miss, each with the source that covers it or "none found"; the searches you ran;
- `sources`: `{"<slug>": "<why it was chosen, or kept as a link>"}`; the script adds the table of kind, words and license.
