---
type: tool_used
tool: Bash
input_match: 'sllmwiki overlap\b.*--sources'
min: 1
---

Before writing its narratives, the build ranks the existing narratives, and other runs' unmerged ones, by the sources each will rely on (`sllmwiki overlap --sources`, issue #256): the check `steps/narrative.md` §1 runs for each new question.
