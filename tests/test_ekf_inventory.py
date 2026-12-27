import importlib.util
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/ekf/inventory.py"
SPEC = importlib.util.spec_from_file_location("ekf_inventory", SCRIPT)
inventory = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(inventory)


class ReferenceInventoryTests(unittest.TestCase):
    def test_registry_drift_and_no_execution(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            core = root / "core"
            core.mkdir()
            registry = {}
            graders = {}
            for session, module, prefix, grader_prefix, exercises in inventory.SESSIONS:
                code = ["raise RuntimeError('must never execute')"]
                for i, exercise in enumerate(exercises, 1):
                    grader = f"grade_{grader_prefix}_step{i}"
                    registry[exercise] = session
                    graders[exercise] = grader
                    code.extend(
                        [
                            f"{prefix}STEP{i}_STARTER = 'pass'",
                            f"{prefix}STEP{i}_SOLUTION = 'pass'",
                            f"def {grader}(code): pass",
                        ]
                    )
                (core / f"{module}.py").write_text("\n".join(code), encoding="utf-8")
            (core / "auth_progress.py").write_text("EXERCISES = " + repr(registry), encoding="utf-8")
            grader_source = "GRADERS = {" + ", ".join(f"{k!r}: {v}" for k, v in graders.items()) + "}"
            (core / "regrade.py").write_text(grader_source, encoding="utf-8")
            result = inventory.audit(root)
            self.assertEqual(len(result["exercises"]), 14)
            self.assertFalse(result["errors"])
            (core / "regrade.py").write_text(grader_source.replace("grade_circ_step1", "grade_circ_step2"))
            self.assertTrue(inventory.audit(root)["errors"])
