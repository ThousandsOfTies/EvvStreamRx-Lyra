#!/usr/bin/env bash
# GaplessAgentRuntime invokes scripts/product-sim-build.sh for `gar sim build`.
# GarStreamRx uses one native C++ source tree for the simulator and physical
# target.  This hook tests the host-independent core and cross-compiles the
# Ubuntu/aarch64 binary used on the EC2 simulation runtime.  `gar sim env
# build` builds the separate Linux device stubs and web bridge.
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if [[ -f "${repo_root}/config/product.env" ]]; then
  # shellcheck disable=SC1091
  source "${repo_root}/config/product.env"
fi

app_dir="${repo_root}/${GAR_SIM_APP_DIR:-sources/gar-stream-rx}"
tools_dir="${repo_root}/${GAR_TOOLS_DIR:-sources/gar-tools}"
target="${GAR_SIM_TARGET:-luckfox-rk3506}"
artifact_root="${repo_root}/${GAR_SIM_ARTIFACT_ROOT:-artifacts/from-codespace}"
artifact_dir="${artifact_root}/files/gar-stream-rx"
panel_dir="${artifact_root}/files/panel"
panel_dest="/usr/local/share/gar/panels/gar-stream-rx"
deploy_dest="${GAR_SIM_ARTIFACT_DEST:-/usr/local/lib/gar/apps/gar-stream-rx}"
service_file="${artifact_root}/files/gar-sim-app.service"
service_dest="/etc/systemd/system/gar-sim-app.service"

if [[ "$#" -gt 1 || ( "$#" -eq 1 && "$1" != "clean" ) ]]; then
  echo "usage: $0 [clean]" >&2
  exit 2
fi

if [[ "${1:-}" == "clean" ]]; then
  rm -rf "${artifact_root}"
  echo "Removed simulation artifact: ${artifact_root}"
  exit 0
fi

if [[ ! -f "${app_dir}/native/CMakeLists.txt" || ! -d "${repo_root}/panel" || ! -d "${tools_dir}/targets/linux-device/runtime" ]]; then
  echo "missing simulation sources; run: git submodule update --init --recursive" >&2
  exit 1
fi

rm -rf "${artifact_dir}" "${panel_dir}"
mkdir -p "${artifact_dir}"

"${repo_root}/scripts/build-native-rx.sh" "${artifact_dir}/gar-stream-rx"
cp -a "${repo_root}/panel" "${panel_dir}"
cp -a "${repo_root}/hardware" "${artifact_dir}/hardware"
cp -a "${tools_dir}/targets/linux-device/runtime/hardware-csv" "${artifact_dir}/hardware-csv"

printf '%s\n' "${panel_dest}" > "${artifact_root}/files/panel-dir"

cat > "${service_file}" <<EOF
[Unit]
Description=GarStreamRx simulation application
After=network-online.target gar-gpio-sim.service gar-cuse-spi@spidev0.0.service gar-bridge.service
Wants=network-online.target gar-gpio-sim.service gar-cuse-spi@spidev0.0.service gar-bridge.service
PartOf=gar-sim.target

[Service]
Type=simple
WorkingDirectory=${deploy_dest}
Environment=GAR_ENC_DEBOUNCE_US=0
Environment=GAR_STREAM_RECEIVER_ID=gar-stream-rx-sim
Environment=GAR_STREAM_DISCOVERY_PORT=5601
Environment=GAR_STREAM_RX_PORT=5600
# The Bridge exposes this atomic application observation through its node
# metrics endpoint.  The path is runtime-owned; it is not part of the artifact.
Environment=GAR_STREAM_METRICS_PATH=/run/gar/metrics/gar-stream-rx.json
# System topology values are materialised here by gar system deploy.  Keep
# this after the static fallbacks: systemd applies assignments in declaration
# order, so a non-default link port takes precedence at runtime.
EnvironmentFile=-/etc/gar/system/gar-stream-rx.env
ExecStartPre=/bin/sh -c 'for n in \$(seq 1 50); do [ -S /run/gar/hw_sim.sock ] && exit 0; sleep 0.1; done; exit 1'
ExecStart=/bin/sh ${deploy_dest}/hardware-csv/hardware-run.sh ${deploy_dest}/hardware ${deploy_dest}/gar-stream-rx
Restart=on-failure
RestartSec=1
EOF

python3 - "${artifact_root}/artifact.json" "${target}" "${deploy_dest}" "${panel_dest}" "${service_dest}" <<'PY'
from __future__ import annotations

import json
import sys
from pathlib import Path

output, target, destination, panel_destination, service_destination = sys.argv[1:]
output_path = Path(output)
try:
    payload = json.loads(output_path.read_text(encoding="utf-8"))
except FileNotFoundError:
    payload = {"name": "gar-stream-rx-simulation", "deploy": {}}

payload["name"] = "gar-stream-rx-simulation"
payload["target"] = target
deploy = payload.setdefault("deploy", {})
deploy["app"] = {
    "files": [
        {
            "src": "files/gar-stream-rx",
            "dest": destination,
            "mode": "0755",
        },
        {"src": "files/panel", "dest": panel_destination},
        {"src": "files/panel-dir", "dest": "/etc/gar/panel-dir", "mode": "0644"},
        {"src": "files/gar-sim-app.service", "dest": service_destination, "mode": "0644"},
    ]
}
output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
PY

echo "Target: ${target}"
echo "Artifact: ${artifact_root}"
