import importlib.util
import json
from pathlib import Path
import shutil
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('product_composition', ROOT / 'tools/product.py')
product = importlib.util.module_from_spec(spec)
spec.loader.exec_module(product)


class BoardCompositionTests(unittest.TestCase):
    def fixture(self, root):
        shutil.copy2(ROOT / 'product.json', root)
        for directory in ('config', 'hardware', 'sources/board-lyra-plus'):
            shutil.copytree(ROOT / directory, root / directory,
                            ignore=shutil.ignore_patterns('.git', '__pycache__', '*.env'))
        shutil.copytree(ROOT / 'sources/gar-tools/composition', root / 'sources/gar-tools/composition',
                        ignore=shutil.ignore_patterns('__pycache__'))
        capability = 'sources/gar-tools/targets/luckfox-rk3506/hardware'
        shutil.copytree(ROOT / capability, root / capability)
        app = root / 'sources/gar-stream-rx'
        app.mkdir()
        shutil.copy2(ROOT / 'sources/gar-stream-rx/app.json', app)

    def test_describes_real_board_without_sdk_or_device(self):
        data, components, board, profile, mappings = product.load()
        self.assertEqual('sources/board-lyra-plus', data['components']['board'])
        self.assertEqual('Luckfox Lyra Plus', board['name'])
        self.assertEqual('armv7l', profile['architecture'])

    def test_rejects_zero_board_or_foreign_gpio(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.fixture(root)
            path = root / 'sources/board-lyra-plus/board.json'
            original = path.read_text()
            data = json.loads(original)
            data['id'] = 'lyra-zero-w'
            path.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, 'Lyra Plus'):
                product.load(root)
            path.write_text(original)
            binding = root / 'hardware/gpio.csv'
            binding.write_text(binding.read_text().replace('lcd_dc,/dev/gpiochip0,3,','lcd_dc,/dev/gpiochip0,23,'))
            with self.assertRaisesRegex(ValueError, 'disagree'):
                product.load(root)

    def test_profile_changes_reach_sdk_and_runtime_outputs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.fixture(root)
            path = root / 'sources/board-lyra-plus/profiles/buildroot-spinand.json'
            profile = json.loads(path.read_text())
            profile['kernel']['release'] = '6.1.99'
            profile['spi'][0]['iomux_functions']['sclk'] = 99
            path.write_text(json.dumps(profile))
            self.assertEqual('6.1.99', product.board_environment(root)['RK3506_TARGET_KERNEL_RELEASE'])
            output = root / 'artifacts/test-board'
            product.stage_board(output, root)
            environment = (output / 'profile.env').read_text()
            self.assertIn('7:99', environment)
            self.assertNotIn('gar-stream-rx', environment)
            self.assertFalse((output / 'profile.json').read_text().find(str(root)) >= 0)
            with self.assertRaisesRegex(ValueError, 'inside Product artifacts'):
                product.stage_board(root / 'outside', root)
            external = root / 'explicit-custom-output'
            product.stage_board(external / 'files/board', root, artifact_root=external)
            self.assertTrue((external / 'files/board/profile.env').is_file())


if __name__ == '__main__':
    unittest.main()
