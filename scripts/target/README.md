# GarStreamRx-Lyra target adapter

This Product adapter owns native GStreamer compilation/runtime dependency
collection, Product wiring and SPI Device Tree overlay, and GAR artifact packaging.
It fixes the target to Luckfox Lyra Plus (`luckfox-rk3506`).

`board-env.sh` obtains the selected profile from `product.json` through
`tools/product.py`. The pinned `sources/board-lyra-plus` owns the CMake toolchain,
SDK layout, SPI routing, kernel module builder and runtime SPI preparation helper.
The helper and selected profile are copied into each target bundle. Hardware
preparation is not run by describe/validate/build tests.

The top-level RK3506 scripts remain compatibility dispatchers. Existing GAR
transport, install/start/stop and simulation providers remain in gar-tools.
