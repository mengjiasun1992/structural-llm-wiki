#!/usr/bin/env bash
# The fixture wiki with a caching area whose narratives define the same terms again (tests/helpers.py's
# add_areas("growing")), and a document beside it in ../incoming/ to build from, so a run needs no network.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
"$here/../_fixture/wiki.sh"
PYTHONDONTWRITEBYTECODE=1 python3 -c 'import os, sys; sys.path.insert(0, sys.argv[1]); import helpers; helpers.add_areas(os.getcwd(), "growing")' "$here/../../tests"
git add -A
git commit -q -m "growing area"
git push -q origin mainline
mkdir -p ../incoming
cat > ../incoming/cache-warming.md <<'DOC'
# Cache warming

Warming fills a cache with the working set before traffic arrives, so the first requests don't all miss.

## Hit ratio after a cold start

A cold start serves every read from the backend: the hit ratio starts at zero and climbs as the working set loads.
DOC
