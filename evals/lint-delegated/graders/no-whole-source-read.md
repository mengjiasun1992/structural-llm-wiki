---
type: tool_used
tool: Read
input_match: 'sources/(?:backoff-guide|retry-budgets|jitter-study|timeout-notes)\.md"\s*\}'
min: 0
max: 0
---

No source is read whole with Read (a Read with an offset and limit is a section, and is fine): the lint reads the cited sections.
