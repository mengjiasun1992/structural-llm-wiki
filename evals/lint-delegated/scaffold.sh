#!/usr/bin/env bash
# The fixture wiki, with a narrative citing twelve sections of four longer sources (helpers.add_cited_narrative):
# a lint reads the sections sllmwiki cited-sections prints, about 2,200 words, not the sources, about 5,500.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
"$here/../_fixture/wiki.sh"
tests="$(cd "$here/../../tests" && pwd)"
PYTHONDONTWRITEBYTECODE=1 python3 - "$tests" <<'PY'
import os
import sys
sys.path.insert(0, sys.argv[1])
import helpers
helpers.add_cited_narrative(os.getcwd())
PY
git add -A
git commit -qm "a narrative citing twelve sections of four sources"
git push -q
