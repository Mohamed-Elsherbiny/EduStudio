import runpy
import sys
from pathlib import Path
from unittest import TestCase
from unittest.mock import MagicMock, patch

import numpy as np


class TestRadarTrack(TestCase):
    def test_reference_flights(self):
        script = Path(__file__).resolve().parents[1] / "scripts/ekf/player.py"
        with patch.dict(sys.modules, {"streamlit": MagicMock(), "course_kit.ui.catalog": MagicMock()}):
            track = runpy.run_path(str(script))["radar_track"]
        # Reference run_radar_simulation, seed 42, 120 samples, 0.1 s.
        for h, q, r, expected in [
            (1000, 1, 25, [1165.9307647, 92.23246331, 1006.74833934]),
            (300, 0, 1, [-1167.42211162, -91.02383401, 316.08249109]),
            (500, 5, 100, [1166.16344331, 92.23019536, 513.30092255]),
        ]:
            truth, states, cov, nis, gradients = track(h, q, r)
            self.assertEqual(len(truth), 120)
            np.testing.assert_allclose(states[-1], expected, atol=1e-6, rtol=0)
            np.testing.assert_allclose(np.linalg.norm(gradients, axis=1), 1)
            self.assertTrue(np.all(np.linalg.eigvalsh(cov) > 0))
            self.assertTrue(np.all(np.isfinite(nis) & (nis >= 0)))
            predicted = np.hypot(8, h - 40)
            residual = np.hypot(100, h) + np.random.default_rng(42).normal(0, 5) - predicted
            spread = (505 + q) * (8 / predicted) ** 2 + (500 + 0.1 * q) * ((h - 40) / predicted) ** 2 + r
            self.assertAlmostEqual(nis[0], residual**2 / spread)
