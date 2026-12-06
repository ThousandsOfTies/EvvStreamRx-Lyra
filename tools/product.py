#!/usr/bin/env python3
"""Offline board composition for the existing native GStreamer Product hooks.

Do not invoke the generic composition build/package commands: this Product keeps
its SDK sysroot, GStreamer closure and legacy GAR artifact packaging hooks.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shlex
import shutil
import csv
import sys

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def inside(root, relative):
    if not isinstance(relative, str) or not relative:
        raise ValueError(f"Invalid component path: {relative}")
    path = (root / relative).resolve()
    if Path(relative).is_absolute() or root.resolve() not in path.parents:
        raise ValueError(f"Invalid component path: {relative}")
    if not path.exists():
        raise ValueError(f"Missing component: {path}; run git submodule update --init --recursive")
    return path


def load(root=ROOT):
    root = Path(root).resolve()
    product = read(root / "product.json")
    if product.get("schema_version") != 1:
        raise ValueError("Unsupported Product schema")
    components = {role: inside(root, product["components"][role])
                  for role in ("application", "tools", "board")}
    board = read(components["board"] / "board.json")
    profile = read(inside(components["board"], board["profiles"][product["board_profile"]]))
    if (board.get("schema_version"), board["id"], profile.get("schema_version"), profile["board"]) != (1, "lyra-plus", 1, "lyra-plus"):
        raise ValueError("This Product requires a Lyra Plus board/profile, not Lyra Zero W")
    if (profile["architecture"], profile["abi"], profile["startup"]["init"]) != ("armv7l", "gnueabihf", "busybox"):
        raise ValueError("Unsupported native runtime profile")
    sys.path.insert(0, str(components['tools'] / 'composition'))
    from hardware_contract import from_manifest, derive
    requirements, binding = derive(from_manifest(root), read(components['tools'] / 'targets/luckfox-rk3506/hardware/capabilities.json'))
    artifact = read(root / "config/artifact.json")
    if not binding["target_id"] == board["target_id"] == artifact["target"] == "luckfox-rk3506":
        raise ValueError("Product/board/artifact target mismatch")
    application = read(components["application"] / "app.json")
    if not binding["product"] == application["id"] == product["deployment"]["application_id"] == "gar-stream-rx":
        raise ValueError("Application identity mismatch")
    mappings = {item["requirement"]: item for item in binding["mappings"]}
    required = {item["id"]: item for item in requirements["requirements"]}
    if set(mappings) != set(required) or len(mappings) != len(binding["mappings"]):
        raise ValueError("Hardware requirements/binding mismatch")
    gpio = profile["gpio"][0]
    seen = set()
    for item in mappings.values():
        if "line" not in item:
            continue
        line = item["line"]
        if item["resource"] != "gpio0" or line not in gpio["lines"] or line in seen:
            raise ValueError("GPIO binding is outside the board profile or used twice")
        seen.add(line)
        if int(item["physical_pin"].split(":")[0]) != gpio["line_pins"][str(line)]:
            raise ValueError("GPIO header pin differs from board profile")
    spi = profile["spi"][0]
    if mappings["display"]["resource"] != f"spi{spi['bus']}.cs{spi['chip_select']}":
        raise ValueError("Display SPI resource differs from board profile")
    pins = {entry.split(":")[-1].lower(): int(entry.split(":")[0])
            for entry in mappings["display"]["physical_pins"]}
    if pins != {"mosi": spi["pins"]["mosi"], "miso": spi["pins"]["miso"],
                "sclk": spi["pins"]["sclk"], f"cs{spi['chip_select']}": spi["pins"]["cs"]}:
        raise ValueError("SPI header pins differ from board profile")
    if required["display"]["min_speed_hz"] > spi["max_speed_hz"]:
        raise ValueError("Board SPI cannot meet display requirement")
    if mappings["network"]["resource"] not in {item["resource"] for item in profile["network"]}:
        raise ValueError("Network resource is outside the board profile")
    for relative in (profile["toolchain"]["cmake"], profile["kernel"]["module_builder"], profile["preparation"]["script"]):
        inside(components["board"], relative)
    return product, components, board, profile, mappings


def board_environment(root=ROOT):
    _, components, board, profile, _ = load(root)
    toolchain, kernel = profile["toolchain"], profile["kernel"]
    return {
        "GAR_BOARD_ROOT": str(components["board"]),
        "GAR_BOARD_ID": board["id"],
        "GAR_BOARD_BUILDROOT_OUTPUT": toolchain["buildroot_output"],
        "GAR_BOARD_SYSROOT": toolchain["sysroot"],
        "GAR_BOARD_HOST_DIRECTORY": toolchain["host_directory"],
        "GAR_BOARD_BUILDROOT_DEFCONFIG": toolchain["buildroot_defconfig"],
        "GAR_BOARD_TOOLCHAIN_FILE": str(components["board"] / toolchain["cmake"]),
        "RK3506_TRIPLE": toolchain["triple"],
        "GAR_RK3506_DEFCONFIG": toolchain["sdk_defconfig"],
        "RK3506_TARGET_KERNEL_RELEASE": kernel["release"],
        "RK3506_KERNEL_DEFCONFIG": kernel["defconfig"],
        "GAR_BOARD_KERNEL_SOURCE": kernel["source_directory"],
        "GAR_BOARD_SPI_MAX_HZ": str(profile["spi"][0]["max_speed_hz"]),
    }


def runtime_environment(profile):
    spi = profile["spi"][0]
    return {
        "GAR_BOARD_MODEL": profile["identity"]["model"],
        "GAR_BOARD_SPI_DEVICE": spi["device"],
        "GAR_BOARD_GPIO_LINES": " ".join(map(str, profile["gpio"][0]["lines"])),
        "GAR_BOARD_SPI_IOMUX": " ".join(f"{spi['routing'][name]}:{function}"
                                        for name, function in spi["iomux_functions"].items()),
    }


def stage_board(output, root=ROOT, artifact_root=None):
    product, components, board, profile, _ = load(root)
    artifacts = Path(artifact_root).resolve() if artifact_root else (Path(root) / "artifacts").resolve()
    if artifacts == Path(artifacts.anchor) or artifacts == Path(root).resolve() or artifacts in Path(root).resolve().parents:
        raise ValueError("Artifact root must be a dedicated output directory")
    output = Path(output).resolve()
    if artifacts not in output.parents:
        raise ValueError("Board staging must stay inside Product artifacts")
    output.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(components["board"] / "board.json", output / "board.json")
    (output / "profile.json").write_text(json.dumps(profile, indent=2) + "\n", encoding="utf-8")
    shutil.copyfile(inside(components["board"], profile["preparation"]["script"]), output / "prepare-spi.sh")
    (output / "prepare-spi.sh").chmod(0o755)
    (output / "profile.env").write_text("".join(f"{key}={shlex.quote(value)}\n" for key, value in runtime_environment(profile).items()), encoding="utf-8")
    (output / "composition.json").write_text(json.dumps({
        "product": product["id"], "board": board["id"], "profile": product["board_profile"],
        "architecture": profile["architecture"], "abi": profile["abi"],
    }, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("validate", "describe", "board-environment", "runtime-environment", "stage-board"))
    parser.add_argument("--output", type=Path)
    parser.add_argument("--artifact-root", type=Path, help="Explicit output root used by the target packaging hook")
    args = parser.parse_args()
    product, components, board, profile, _ = load()
    if args.action in ("validate", "describe"):
        print(json.dumps({"product": product["id"], "components": product["components"],
                          "board": board["id"], "profile": product["board_profile"],
                          "architecture": profile["architecture"], "abi": profile["abi"],
                          "build": product["build"]}, indent=2))
    elif args.action == 'runtime-environment':
        from runtime_csv import references
        from types import SimpleNamespace
        for variable, ref in references(SimpleNamespace(root=ROOT,data=product)).items():
            with (ROOT/'hardware'/(ref['table']+'.csv')).open(newline='') as stream:
                rows = [row for row in csv.DictReader(stream) if row['name']==ref['name']]
            if len(rows)!=1 or not rows[0].get(ref['field']):
                raise ValueError('Invalid runtime CSV reference: '+variable)
            print(variable+'='+shlex.quote(rows[0][ref['field']]))
    elif args.action == "board-environment":
        for key, value in board_environment().items():
            # Preserve explicit SDK/toolchain overrides from machine-local config.
            if key.startswith("GAR_BOARD_"):
                print(f"export {key}={shlex.quote(value)}")
            else:
                print(f'if [ -z "${{{key}:-}}" ]; then export {key}={shlex.quote(value)}; fi')
    else:
        if args.output is None:
            parser.error("stage-board requires --output")
        stage_board(args.output, artifact_root=args.artifact_root)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError) as error:
        raise SystemExit(f"Product composition: {error}") from error
