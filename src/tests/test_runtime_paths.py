import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import runtime_paths
import save_paths


class RuntimePathTests(unittest.TestCase):
    def test_source_resources_use_the_project_root(self):
        with patch.object(sys, "frozen", False, create=True):
            self.assertEqual(
                runtime_paths.resource_root(),
                Path(__file__).resolve().parents[2],
            )

    def test_frozen_resources_use_the_pyinstaller_bundle_root(self):
        with tempfile.TemporaryDirectory() as bundle_dir:
            with patch.object(sys, "frozen", True, create=True):
                with patch.object(sys, "_MEIPASS", bundle_dir, create=True):
                    self.assertEqual(
                        runtime_paths.resource_root(),
                        Path(bundle_dir),
                    )

    def test_source_saves_stay_in_the_project_gamefile_directory(self):
        with patch.object(save_paths.sys, "frozen", False, create=True):
            self.assertEqual(
                save_paths._default_gamefile_dir(),
                save_paths.PROJECT_ROOT / "gamefile",
            )

    def test_frozen_saves_use_the_user_appdata_directory(self):
        with tempfile.TemporaryDirectory() as app_data:
            with patch.object(save_paths.sys, "frozen", True, create=True):
                with patch.dict(os.environ, {"APPDATA": app_data}):
                    self.assertEqual(
                        save_paths._default_gamefile_dir(),
                        Path(app_data) / "2D_PROJECT" / "gamefile",
                    )
