import runpy
import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

_publish = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/ekf/build.py"))["_publish"]


class TestEKFPublication(TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        parent = Path(folder.name)
        self.root = parent / "staging"
        self.root.mkdir()
        self.dest = parent / "estimation"
        self.plan = parent / "grading-plan.json"

    def publish(self):
        _publish(self.root, self.dest, self.plan, "{}")

    def test_retry_after_rename_failure(self):
        with patch.object(Path, "rename", side_effect=PermissionError), self.assertRaisesRegex(OSError, "retry"):
            self.publish()
        self.assertFalse(self.plan.exists())
        self.publish()
        self.assertEqual(self.plan.read_text(), "{}")
        self.assertEqual(list(self.dest.iterdir()), [])

    def test_existing_plan(self):
        self.plan.write_text("original")
        with self.assertRaises(OSError):
            self.publish()
        self.assertEqual(self.plan.read_text(), "original")
        self.assertTrue(self.root.exists())

    def test_existing_course(self):
        self.dest.mkdir()
        with self.assertRaises(OSError):
            self.publish()
        self.assertFalse(self.plan.exists())
        self.assertTrue(self.root.exists())
        self.assertTrue(self.dest.exists())

    def test_write_failure(self):
        with self.assertRaisesRegex(OSError, "retry"):
            _publish(self.root, self.dest, self.plan, "\ud800")
        self.assertFalse(self.plan.exists())
        self.assertTrue(self.root.exists())
