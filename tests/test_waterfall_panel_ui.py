"""Exercise the production RF waterfall history and CAT-2 panel code."""
from pathlib import Path
import shutil
import subprocess
import unittest


class WaterfallPanelTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which('node'), 'Node.js required for waterfall UI test')
    def test_rf_history_and_cat2_settings(self):
        root = Path(__file__).resolve().parents[1]
        subprocess.run([shutil.which('node'), 'tests/waterfall-panel-ui.cjs'], cwd=root,
                       check=True, capture_output=True, text=True, timeout=60)
