"""Exercise the audio device grouping and status UI without hardware."""
from pathlib import Path
import shutil
import subprocess
import unittest


class AudioUiTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which('node'), 'Node.js required for audio UI test')
    def test_audio_device_grouping_and_status(self):
        root = Path(__file__).resolve().parents[1]
        subprocess.run([shutil.which('node'), 'tests/audio-ui.cjs'], cwd=root,
                       check=True, capture_output=True, text=True, timeout=60)
