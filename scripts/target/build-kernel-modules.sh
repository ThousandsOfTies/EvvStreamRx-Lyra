#!/usr/bin/env bash
# Product adapter for the pinned board module builder.
set -euo pipefail
repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
if [[ "$#" -gt 1 ]]; then
  echo "usage: $0 [output-directory]" >&2
  exit 2
fi
source "${repo_root}/scripts/target/board-env.sh"
export RK3506_KERNEL_SOURCE="${RK3506_KERNEL_SOURCE:-${RK3506_SDK_ROOT:-${LUCKFOX_LYRA_SDK_ROOT:-}}/${GAR_BOARD_KERNEL_SOURCE}}"
exec "${GAR_BOARD_ROOT}/scripts/build-kernel-modules.sh" "${1:-${repo_root}/artifacts/native/rk3506/modules}"
