# EvvStreamRx-Lyra Agent Rules

This Product repository fixes `evv-app-stream-rx` to `luckfox-rk3506`. Do not add another
physical target or restore a Deployment dispatcher. Create another Product
repository when the same application needs a different physical target.

- `repos`: independently pinned application, reusable tools, and Lyra Plus board submodules
- `product.json`: component/profile selection; `tools/product.py` validates the native-hook composition
- `hardware`: common authored hardware CSVs; JSON contracts are generated
- `config/artifact.json`: fixed target artifact contract
- `scripts/target`: Product-specific physical target implementation

Keep board/OS identity, SDK/compiler layout and SPI driver support in
`repos/board`. Keep reusable transport/lifecycle/simulator support in
`repos/tools`. Product wiring and GStreamer runtime closure stay here. Commit and push child
repository changes before updating parent submodule pointers. Generated
artifacts are not committed.

## Web simulator

For any GAR App simulator, read `repos/tools/AGENTS.md`
before editing the panel. If the pinned copy lacks it, consult the latest
evv-tools guide; update the pin when using newer shared components. Build
reusable device UI and interactions as shared Web
Components in `repos/tools/web-simulator/components/`; keep Product
mapping, bridge protocol, and commands in the Product adapter.

## Declared build recipes

GAR selects the pinned shared `composition/cli.py artifact` entry through
`build.recipes`. Product SDK/BSP/runtime-closure packaging remains an explicit
adapter under scripts/target; it is not a second artifact/lifecycle entry point.
`product-target-build.sh` is a compatibility forwarder only. Do not add build
logic there. Environment providers return JSON and validate the selected board;
clean must not compile or generate hardware bindings.
