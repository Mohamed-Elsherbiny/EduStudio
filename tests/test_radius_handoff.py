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

    def test_account_change_clears_estimate_before_render(self):
        import numpy as np

        root = Path(__file__).resolve().parents[1]
        ui = MagicMock()
        ui.session_state = {}
        ui.slider.return_value = 0.0
        ui.button.return_value = True
        modules = {
            "numpy": np,
            "streamlit": ui,
            "course_kit.ui.catalog": MagicMock(),
            "course_kit.ui.app": MagicMock(),
            "course_kit.registry": MagicMock(),
            "course_kit.classroom.service": MagicMock(),
            "course_kit.classroom.ui": MagicMock(),
        }
        with patch.dict(sys.modules, modules):
            activity = runpy.run_path(str(root / "scripts/ekf/player.py"))["activity"]
            catalog = runpy.run_path(str(root / "src/course_kit/ui/catalog.py"))
        catalog["_switch"]("ekf", "learner-a")
        activity("A03")
        activity("A04")
        ui.caption.assert_called_with("Radius 0.300 m · Session 3")
        modules["course_kit.classroom.ui"].classroom_session.return_value = ({}, None, "learner-b")
        entry = catalog["Course"](root, activity, access="signed_in")
        spec = MagicMock(title="EKF", parts={"one": "Radar"})
        with patch.dict(catalog["run_catalog"].__globals__, catalog_entries=lambda _: {"ekf": (spec, entry)}):
            catalog["run_catalog"]([entry])
        modules["course_kit.ui.app"].run.assert_not_called()
        self.assertNotIn("s3_r_hat", ui.session_state)
        catalog["_switch"]("ekf", "learner-b")
        activity("A04")
        ui.caption.assert_called_with("Radius 0.300 m · Example")
