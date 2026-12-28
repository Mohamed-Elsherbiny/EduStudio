import runpy
import sys
from pathlib import Path
from unittest import TestCase
from unittest.mock import MagicMock, patch


class TestRadiusHandoff(TestCase):
    def test_radius_and_caption_share_the_same_source(self):
        script = Path(__file__).resolve().parents[1] / "scripts/ekf/player.py"
        modules = {name: MagicMock() for name in ("numpy", "streamlit", "course_kit.ui.catalog")}
        with patch.dict(sys.modules, modules):
            resolve = runpy.run_path(str(script))["radius_for_activity"]
        self.assertEqual(resolve({"dataset": "synthetic", "value": 0.42}), (0.42, "Session 3"))
        self.assertEqual(resolve({"dataset": "other", "value": 0.42}), (0.3, "Example"))
        for saved in (None, {}, {"dataset": "synthetic"}):
            self.assertEqual(resolve(saved), (0.3, "Example"))
        for value in (True, "0.5", 0, -1, float("nan"), float("inf")):
            self.assertEqual(resolve({"dataset": "synthetic", "value": value}), (0.3, "Example"))
