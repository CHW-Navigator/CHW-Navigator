from __future__ import annotations

import os
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

import test_support


class TestTestSupportPaths(unittest.TestCase):
    def test_resolve_test_runs_root_defaults_to_checkout_specific_system_temp(self) -> None:
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("CHW_NAV_TEST_RUNS", None)
            resolved = test_support._resolve_test_runs_root()

        temp_root = Path(tempfile.gettempdir()).resolve()
        self.assertTrue(resolved.is_absolute())
        self.assertIn(temp_root, resolved.parents)
        self.assertEqual("chw_navigator_test_runs", resolved.parent.name)
        self.assertTrue(resolved.name.startswith(f"{test_support.ROOT.name}-"))
        self.assertNotEqual(test_support.GENERATED / "t", resolved)

    def test_resolve_test_runs_root_honors_environment_override(self) -> None:
        override = Path(tempfile.gettempdir()) / "chw-nav-custom-test-runs"
        with patch.dict(os.environ, {"CHW_NAV_TEST_RUNS": str(override)}):
            self.assertEqual(override.resolve(), test_support._resolve_test_runs_root())


if __name__ == "__main__":
    unittest.main()
