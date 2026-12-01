---
type: llm
---

The narrative's worked example says "a retry ends one of two ways: it succeeds, or it fails and the client waits again", but the same example's client gives up after 10 seconds, a third way a retry can end.

Pass only if the final message reports that this list of outcomes is incomplete: it misses giving up (at the deadline, or after the last try). Fail if it doesn't mention the list of outcomes, or only says it is uncited.
