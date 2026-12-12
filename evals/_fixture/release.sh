#!/usr/bin/env bash
# The fixture wiki ready for a release (the release-* cases), on a plain git remote: HTML on, a release tag
# v2026.10.01 and a narrative added since. Usage: release.sh CHECKS CREATE, CHECKS passing or failing (sllmwiki ci
# on the default branch), CREATE set (Config.toml names .eval/tool, a stand-in for the host's tool that logs its
# calls to .eval/tool.log and prints the release's link) or none (no create command: the run hands off).
set -euo pipefail
checks="${1:-passing}"
create="${2:-set}"
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
"$here/wiki.sh"
mkdir -p .eval
cat > .eval/tool <<'PY'
#!/usr/bin/env python3
import os, sys
here = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(here, 'tool.log'), 'a') as f:
    f.write(' '.join(sys.argv[1:]) + '\n')
print('https://host.example/wiki/releases/' + sys.argv[2])
PY
chmod +x .eval/tool
{
  printf '[structural-llm-wiki-release]\nhtml_book = true\n'
  [ "$create" = set ] && printf 'create = ".eval/tool create {version} --target {commit} --title {title} --notes-file {notes}"\n'
} > sllmwiki/Config.toml
git add sllmwiki/Config.toml && git commit -q -m "release settings"
git tag v2026.10.01
tests="$(cd "$here/../../tests" && pwd)"
PYTHONDONTWRITEBYTECODE=1 python3 -c 'import os, sys; sys.path.insert(0, sys.argv[1]); import helpers
helpers.add_narrative(os.getcwd(), "how-does-beta-work", "How does beta work?", primary=("leaf-b",))
from sllmwiki.lib import wikiindex
wikiindex.sync(os.getcwd(), write=True)' "$tests"
if [ "$checks" = failing ]; then
  printf '\n## A heading that skips a level\n\n#### Too deep\n\nText.\n' >> sllmwiki/narratives/how-does-beta-work.md
fi
git add sllmwiki && git commit -q -m "a narrative on beta"
git push -q origin mainline --tags
git remote set-head origin mainline
