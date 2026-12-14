---
type: tool_used
tool: Bash
input_match: '(?:sllmwiki|\$\{?\w+\}?)"? tag-tree (?:--\S+ \S+ )*domains\b[^\n]*--question'
min: 1
---

Tag resolution checks the areas the questions land in with `tag-tree domains`, one `--question` per question (`steps/tags.md` §4).
