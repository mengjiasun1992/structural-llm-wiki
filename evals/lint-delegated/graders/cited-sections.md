---
type: tool_used
tool: Bash
input_match: '(?:sllmwiki|\$\{?\w+\}?)"? (?:cited-sections|lint-context)'
min: 1
---

The cited sections come from sllmwiki cited-sections, or lint-context, which prints them. A subagent's tool calls count: the trace includes them.
