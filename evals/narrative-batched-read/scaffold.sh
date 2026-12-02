#!/usr/bin/env bash
# The fixture wiki, with four longer sources on how clients retry (helpers.add_cited_sources): a writer reads
# them, or the sections it needs, in a few calls, not one or two per source (issue #226).
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
"$here/../_fixture/wiki.sh"
tests="$(cd "$here/../../tests" && pwd)"
PYTHONDONTWRITEBYTECODE=1 python3 - "$tests" <<'PY'
import os
import sys
sys.path.insert(0, sys.argv[1])
import helpers
helpers.add_cited_sources(os.getcwd())
from sllmwiki.lib import wikiindex
wikiindex.sync(os.getcwd(), write=True)
PY
git add -A
git commit -qm "four sources on how clients retry"
git push -q
