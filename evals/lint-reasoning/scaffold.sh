#!/usr/bin/env bash
# The fixture wiki, with a worked example in what-is-alpha planting three reasoning errors that neither the
# arithmetic nor the cited source shows: a minimum past the limit its own premises set (jitter halves it), a list
# called complete that misses a case (giving up), and a "must" that turns what alpha does into what every client must.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
"$here/../_fixture/wiki.sh"
tests="$(cd "$here/../../tests" && pwd)"
PYTHONDONTWRITEBYTECODE=1 python3 - "$tests" <<'PY'
import sys
sys.path.insert(0, sys.argv[1])
import helpers
cite = '[\\[1\\]](../sources/alpha-doc.md#details)'
example = ('\nTake a client that gives up after 10 seconds. Its waits are 1, 2 and 4 seconds, and each wait has up to '
           '50% taken off at random, so that clients spread out. So the client always waits at least '
           '1 + 2 + 4 = 7 seconds before its last try. A retry ends one of two ways: it succeeds, or it fails and the '
           f'client waits again. Alpha systems double the wait {cite}, so every client must double its wait.\n')
helpers.write('.', 'sllmwiki/narratives/what-is-alpha.md', helpers.narrative_text(extra=example))
PY
git commit -qam "a worked example in what-is-alpha"
git push -q
