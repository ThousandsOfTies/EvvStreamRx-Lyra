from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]


class ProductBuildHookTests(unittest.TestCase):
    def test_sim_runtime_packages_shared_browser_components(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            (root / "scripts").mkdir()
            shutil.copy2(REPOSITORY_ROOT / "scripts/product-sim-env-build.sh", root / "scripts")
            (root / "Dockerfile").touch()
            tools = root / "sources/gar-tools"
            runtime = tools / "targets/linux-device/runtime"
            for name in ("Makefile", "i2c-stub/cuse_i2c", "ili9341-stub/cuse_spi_ili9341", "web-bridge/bridge.py"):
                file = runtime / name
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text("fixture", encoding="utf-8")
            shared = tools / "web-simulator/components"
            shared.mkdir(parents=True)
            (shared / "sg90.js").write_text("shared servo", encoding="utf-8")
            executables = root / "bin"
            executables.mkdir()
            docker = executables / "docker"
            docker.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            docker.chmod(0o755)
            result = self._run(root / "scripts/product-sim-env-build.sh", {
                "PATH": str(executables) + os.pathsep + os.environ["PATH"],
            })
            self.assertEqual(0, result.returncode, result.stderr)
            output = root / "artifacts/from-codespace"
            self.assertEqual("shared servo", (output / "files/web-bridge/gar-components/sg90.js").read_text(encoding="utf-8"))
            manifest = json.loads((output / "artifact.json").read_text(encoding="utf-8"))
            self.assertIn({"src": "files/web-bridge", "dest": "~/web-bridge"}, manifest["deploy"]["sim_env"]["files"])

    def _run(
        self, script: Path, environment: dict[str, str] | None = None
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["bash", str(script)],
            cwd=script.parents[1],
            text=True,
            capture_output=True,
            env={**os.environ, **(environment or {})},
            check=False,
        )

    def test_sim_service_is_connection_neutral(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            (root / "scripts").mkdir()
            shutil.copy2(
                REPOSITORY_ROOT / "scripts" / "product-sim-build.sh", root / "scripts"
            )
            (root / "scripts" / "build-native-rx.sh").write_text(
                '#!/bin/sh\nmkdir -p "$(dirname "$1")"\nprintf binary > "$1"\n',
                encoding="utf-8",
            )
            (root / "scripts" / "build-native-rx.sh").chmod(0o755)
            (root / "sources/gar-stream-rx/native").mkdir(parents=True)
            (root / "sources/gar-stream-rx/native/CMakeLists.txt").touch()
            (root / "sources/gar-tools/targets/linux-device/runtime").mkdir(
                parents=True
            )
            shutil.copytree(REPOSITORY_ROOT / 'hardware', root / 'hardware')
            shutil.copytree(REPOSITORY_ROOT / 'sources/gar-tools/targets/linux-device/runtime/hardware-csv',
                            root / 'sources/gar-tools/targets/linux-device/runtime/hardware-csv')
            (root / "panel").mkdir()

            result = self._run(
                root / "scripts/product-sim-build.sh",
                {"GAR_STREAM_DISCOVERY_PEERS": "192.0.2.10"},
            )

            self.assertEqual(0, result.returncode, result.stderr)
            service = (
                root / "artifacts/from-codespace/files/gar-sim-app.service"
            ).read_text(encoding="utf-8")
            packaged = root / 'artifacts/from-codespace/files/gar-stream-rx'
            for name in ('gpio.csv', 'spi.csv', 'environment.csv', 'connections.csv'):
                self.assertEqual((root/'hardware'/name).read_bytes(),(packaged/'hardware'/name).read_bytes())
            self.assertIn('/hardware-csv/hardware-run.sh',service)
            self.assertNotIn('Environment=GAR_LCD_DC_GPIO=',service)
            self.assertNotIn('Environment=GAR_ENC_CLK_GPIO=',service)
            environment_file = "EnvironmentFile=-/etc/gar/system/gar-stream-rx.env"
            self.assertIn(environment_file, service)
            self.assertGreater(
                service.index(environment_file),
                service.index("Environment=GAR_STREAM_DISCOVERY_PORT=5601"),
                "the GAR topology port must override the static fallback",
            )
            self.assertGreater(
                service.index(environment_file),
                service.index("Environment=GAR_STREAM_RX_PORT=5600"),
                "the GAR topology port must override the static fallback",
            )
            self.assertNotIn("GAR_STREAM_DISCOVERY_PEERS", service)
            self.assertNotIn("/etc/gar/gar-stream-rx.env", service)
            self.assertNotIn("192.0.2.10", service)
            self.assertIn(
                "Environment=GAR_STREAM_METRICS_PATH=/run/gar/metrics/gar-stream-rx.json",
                service,
            )
            manifest = json.loads(
                (root / "artifacts/from-codespace/artifact.json").read_text(
                    encoding="utf-8"
                )
            )
            files = manifest["deploy"]["app"]["files"]
            self.assertFalse(
                any(item["dest"] == "/etc/gar/gar-stream-rx.env" for item in files)
            )

    def test_target_manifest_never_deploys_untracked_environment_file(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            capsule = root / "scripts/target"
            capsule.mkdir(parents=True)
            shutil.copy2(
                REPOSITORY_ROOT
                / "scripts/target/package.sh",
                capsule,
            )
            # The actual packaging hook must resolve and stage its pinned board.
            shutil.copy2(REPOSITORY_ROOT / "scripts/target/board-env.sh", capsule)
            shutil.copytree(REPOSITORY_ROOT / "tools", root / "tools", ignore=shutil.ignore_patterns("__pycache__"))
            shutil.copy2(REPOSITORY_ROOT / "product.json", root)
            shutil.copytree(REPOSITORY_ROOT / "hardware", root / "hardware")
            shutil.copytree(REPOSITORY_ROOT / "sources/board-lyra-plus", root / "sources/board-lyra-plus", ignore=shutil.ignore_patterns(".git", "__pycache__"))
            for relative in ('composition','targets/luckfox-rk3506/hardware','targets/linux-device/runtime/hardware-csv'):
                shutil.copytree(REPOSITORY_ROOT / 'sources/gar-tools' / relative, root / 'sources/gar-tools' / relative,
                                ignore=shutil.ignore_patterns('__pycache__'))
            app = root / "sources/gar-stream-rx"
            app.mkdir()
            shutil.copy2(REPOSITORY_ROOT / "sources/gar-stream-rx/app.json", app)
            (capsule / "configure-target").touch()
            (capsule / "configure-target").chmod(0o755)
            (capsule / "rk3506-gar-stream-rx-spi0-overlay.dts").touch()
            (root / "config").mkdir()
            shutil.copy2(REPOSITORY_ROOT / "config/artifact.json", root / "config")
            (root / "config/gar-stream-rx.target.env").write_text(
                "GAR_STREAM_DISCOVERY_PEERS=192.0.2.10\n", encoding="utf-8"
            )
            builder = root / "fake-builder.sh"
            builder.write_text('#!/bin/sh\nprintf binary > "$1"\n', encoding="utf-8")
            builder.chmod(0o755)

            result = self._run(
                capsule / "package.sh",
                {"GAR_RX_TARGET_BUILDER": str(builder)},
            )

            self.assertEqual(0, result.returncode, result.stderr)
            manifest = json.loads(
                (root / "artifacts/from-codespace/artifact.json").read_text(
                    encoding="utf-8"
                )
            )
            files = manifest["deploy"]["app"]["files"]
            self.assertFalse(
                any(item["dest"] == "/etc/gar/gar-stream-rx.env" for item in files)
            )
            self.assertFalse(
                (
                    root
                    / "artifacts/from-codespace/files/gar-stream-rx/gar-stream-rx.env"
                ).exists()
            )
            packaged = root / "artifacts/from-codespace/files/gar-stream-rx"
            for name in ('gpio.csv', 'spi.csv', 'environment.csv', 'connections.csv'):
                self.assertEqual((root/'hardware'/name).read_bytes(),(packaged/'hardware'/name).read_bytes())
            board = json.loads((packaged / "board/composition.json").read_text())
            self.assertEqual("lyra-plus", board["board"])
            self.assertTrue((packaged / "board/prepare-spi.sh").is_file())
            self.assertIn("GAR_BOARD_SPI_IOMUX='7:82 6:83 5:84 4:85'", (packaged / "board/profile.env").read_text())
            self.assertIn('"$app_dir/board/prepare-spi.sh"', (packaged / "run-configured").read_text())


if __name__ == "__main__":
    unittest.main()
