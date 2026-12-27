import json
import unittest

from course_kit.deployment_wizard import CLASSROOM_CHECKS, GUEST_CHECKS, database_target, receipt


class DeploymentWizardTests(unittest.TestCase):
    def test_exact_supabase_project(self):
        ref = "abcdefghijklmnopqrst"
        self.assertEqual(
            database_target(f"postgresql://postgres:pw-never-echo@db.{ref}.supabase.co/postgres", ref), ref
        )
        self.assertEqual(
            database_target(f"postgresql://postgres.{ref}:private@aws-0-eu.pooler.supabase.com/postgres", ref),
            ref,
        )

    def test_wrong_project_and_redirect_options_fail_without_secrets(self):
        ref = "abcdefghijklmnopqrst"
        for uri in (
            "postgresql://postgres:pw-never-echo@db.zzzzzzzzzzzzzzzzzzzz.supabase.co/postgres",
            f"postgresql://postgres:pw-never-echo@db.{ref}.supabase.co/postgres?host=evil.example",
            f"postgresql://postgres:pw-never-echo@db.{ref}.supabase.co/postgres?service=other",
            "postgresql://postgres.wrong:pw-never-echo@aws-0-eu.pooler.supabase.com/postgres",
            f"postgresql://postgres:pw-never-echo@db.{ref}.supabase.co:bad/postgres",
        ):
            with self.subTest(uri=uri), self.assertRaises(ValueError) as error:
                database_target(uri, ref)
            self.assertNotIn("pw-never-echo", str(error.exception))

    def test_dedicated_postgres(self):
        self.assertEqual(
            database_target("postgresql://user:pw@db.example.org:5432/course?sslmode=require", "db.example.org"),
            "db.example.org",
        )
        with self.assertRaises(ValueError):
            database_target(
                "postgresql://postgres.wrong:pw@aws-0-eu.pooler.supabase.com/postgres",
                "aws-0-eu.pooler.supabase.com",
            )

    def test_receipt_requires_same_revision_and_all_checks(self):
        checks = dict.fromkeys(GUEST_CHECKS + CLASSROOM_CHECKS, True)
        args = dict(
            access="classroom",
            url="https://course-example.streamlit.app",
            repository="teacher/course",
            branch="main",
            expected_sha="a" * 40,
            observed_sha="a" * 40,
            checks=checks,
        )
        result = receipt(**args)
        self.assertEqual(result["status"], "owner_confirmed")
        self.assertEqual(result["evidence"], "manual_owner_attestation")
        self.assertEqual(receipt(**(args | {"observed_sha": "b" * 40}))["status"], "pending")
        checks[CLASSROOM_CHECKS[-1]] = False
        self.assertEqual(receipt(**args)["status"], "pending")
        checks["password"] = "private"
        self.assertNotIn("private", json.dumps(receipt(**args)))

    def test_guest_requires_no_classroom_checks(self):
        result = receipt(
            access="guest",
            url="https://guest.streamlit.app",
            repository="teacher/guest",
            branch="main",
            expected_sha="a" * 40,
            observed_sha="a" * 40,
            checks=dict.fromkeys(GUEST_CHECKS, True),
        )
        self.assertEqual(result["status"], "owner_confirmed")
        self.assertEqual(len(result["checks"]), len(GUEST_CHECKS))

    def test_invalid_receipt_target(self):
        with self.assertRaises(ValueError):
            receipt(
                access="guest",
                url="https://guest.streamlit.app.evil.example",
                repository="teacher/guest",
                branch="main",
                expected_sha="a" * 40,
                observed_sha="a" * 40,
                checks={},
            )
