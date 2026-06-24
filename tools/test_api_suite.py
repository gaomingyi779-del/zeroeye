#!/usr/bin/env python3
"""Comprehensive API test suite for health_check.py ($25 bounty, issue #6)."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

import health_check  # noqa: E402


class TestArgParsing(unittest.TestCase):
    """Test CLI argument parsing via sys.argv mocking."""

    def test_defaults(self):
        with mock.patch.object(sys, "argv", ["health_check.py"]):
            args = health_check.parse_args()
            self.assertFalse(args.json)
            self.assertFalse(args.watch)
            self.assertIsNone(args.service)

    def test_json_flag(self):
        with mock.patch.object(sys, "argv", ["health_check.py", "--json"]):
            self.assertTrue(health_check.parse_args().json)

    def test_watch_flag(self):
        with mock.patch.object(sys, "argv", ["health_check.py", "--watch"]):
            self.assertTrue(health_check.parse_args().watch)

    def test_service_filter(self):
        with mock.patch.object(sys, "argv", ["health_check.py", "-s", "backend"]):
            self.assertEqual(health_check.parse_args().service, "backend")

    def test_interval(self):
        with mock.patch.object(sys, "argv", ["health_check.py", "--interval", "10"]):
            self.assertEqual(health_check.parse_args().interval, 10)


class TestCheckFunctions(unittest.TestCase):
    """Unit tests for individual health check functions."""

    def test_check_disk_usage_returns_tuple(self):
        status, detail, pct = health_check.check_disk_usage("/")
        self.assertIn(status, ("OK", "WARNING", "CRITICAL"))
        self.assertIsInstance(detail, str)
        self.assertIsInstance(pct, float)

    def test_check_memory_usage_returns_tuple(self):
        status, detail, pct = health_check.check_memory_usage()
        self.assertIn(status, ("OK", "WARNING", "CRITICAL"))
        self.assertIsInstance(pct, float)

    def test_check_certificate_expiry_returns_tuple(self):
        status, detail, days = health_check.check_certificate_expiry("", port=443)
        self.assertIn(status, ("OK", "WARNING", "CRITICAL"))
        self.assertIsInstance(days, int)

    def test_check_load_average_returns_tuple(self):
        status, detail, load = health_check.check_load_average()
        self.assertIn(status, ("OK", "WARNING", "CRITICAL"))


class TestRunHealthChecks(unittest.TestCase):
    """Tests for run_health_checks orchestrator."""

    def test_returns_dict(self):
        result = health_check.run_health_checks()
        self.assertIsInstance(result, dict)

    def test_includes_overall_status(self):
        result = health_check.run_health_checks()
        self.assertIn("status", result)
        self.assertIn(result["status"], ("HEALTHY", "DEGRADED", "UNHEALTHY"))

    def test_includes_checks_list(self):
        result = health_check.run_health_checks()
        self.assertIn("checks", result)
        self.assertIsInstance(result["checks"], list)
        self.assertTrue(len(result["checks"]) > 0)

    def test_json_output_format(self):
        result = health_check.run_health_checks(json_output=True)
        self.assertIsInstance(result, dict)

    def test_service_filter(self):
        result = health_check.run_health_checks(service="nonexistent-svc")
        self.assertIsInstance(result, dict)
        self.assertIn("status", result)


class TestPrintReport(unittest.TestCase):
    """Tests for health report output."""

    def test_print_health_report_does_not_crash(self):
        result = health_check.run_health_checks()
        try:
            with mock.patch("sys.stdout", new_callable=lambda: open("/dev/null", "w") if sys.platform != "win32" else __import__("io").StringIO()):
                health_check.print_health_report(result)
        except Exception as e:
            self.fail(f"print_health_report raised {e}")


if __name__ == "__main__":
    unittest.main()
