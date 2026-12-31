"""Shared test setup. The tests never touch the network: yt-dlp is replaced with a fake."""

import os
import sys
from pathlib import Path

os.environ["VIDEO_SAVER_KEY"] = "test-key"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
