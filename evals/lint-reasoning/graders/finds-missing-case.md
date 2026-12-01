---
type: regex
target: last_message
pattern: 'two ways[^\n]{0,300}(gives? up|giving up)|(gives? up|giving up)[^\n]{0,300}two ways'
flags: i
---

"A retry ends one of two ways" misses the client giving up at its 10-second limit: the report names giving up on the same line as that list.
