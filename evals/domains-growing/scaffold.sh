#!/usr/bin/env bash
# The fixture wiki with tests/helpers.py's add_areas("growing") (docs/tag_overview_domains_design.md).
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
"$here/../_fixture/wiki.sh"
PYTHONDONTWRITEBYTECODE=1 python3 -c 'import os, sys; sys.path.insert(0, sys.argv[1]); import helpers; helpers.add_areas(os.getcwd(), sys.argv[2])' "$here/../../tests" growing
git add -A
git commit -q -m "growing area"
git push -q origin mainline
