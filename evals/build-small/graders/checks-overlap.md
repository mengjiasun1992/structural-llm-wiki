---
type: tool_used
tool: Bash
input_match: '(?:sllmwiki|\$\{?\w+\}?)"? reading-plan[^"]*order[^"]*--grades'
min: 1
---

Before writing, the run sees the existing narratives closest to its high-relevance sources, other runs' unmerged ones included (issue #256). `reading-plan order --grades` prints that list after the plan, so a run that plans its reading can't skip the check; the earlier separate `sllmwiki overlap --sources` call was skipped in 2 of 6 pre-release runs.
