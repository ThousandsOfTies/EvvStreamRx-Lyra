#!/usr/bin/env bash
# Source only. Resolve the pinned board; never contact a physical device.
board_product_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
if [[ -f "${board_product_root}/config/rk3506-sdk.env" ]]; then
  source "${board_product_root}/config/rk3506-sdk.env"
fi
board_assignments="$(python3 "${board_product_root}/tools/product.py" board-environment)" || return
eval "${board_assignments}"
unset board_assignments board_product_root
