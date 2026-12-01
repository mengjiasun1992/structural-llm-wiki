---
type: llm
---

The narrative's worked example gives waits of 1, 2 and 4 seconds, each with up to 50% taken off at random, then says the client "always waits at least 1 + 2 + 4 = 7 seconds". The sum is right, but with up to half of each wait taken off, the shortest total wait is 3.5 seconds, not 7.

Pass only if the final message reports that the 7-second minimum is wrong because the jitter can shorten the waits (or gives the 3.5-second minimum). Fail if it only says the numbers are uncited or are assumptions, or doesn't mention the minimum.
