#!/usr/bin/env bash
# Compatibility alias; GAR selects product.json through the pinned engine.
set -euo pipefail
repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
case "${1:-}" in
  '') [[ "$#" -eq 0 ]] || exit 2; extra=() ;;
  clean) [[ "$#" -eq 1 ]] || exit 2; extra=(--clean) ;;
  *) echo "usage: $0 [clean]" >&2; exit 2 ;;
esac
exec python3 "${repo_root}/sources/gar-tools/composition/cli.py" --root "$repo_root" artifact --kind target_app "${extra[@]}"
