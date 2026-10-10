import unittest
from pathlib import Path

from core.paths import app_dir, asset_path, default_download_dir


class PathTests(unittest.TestCase):
    def test_asset_path_resolves_inside_app_assets(self):
        path = asset_path("getrip-icon-polished.ico")

        self.assertEqual(path.name, "getrip-icon-polished.ico")
        self.assertEqual(path.parent, app_dir() / "assets")

    def test_default_download_dir_is_named_getrip_under_home(self):
        path = default_download_dir()

        self.assertEqual(path.name, "GetRip")
        self.assertTrue(str(path).startswith(str(Path.home())))


if __name__ == "__main__":
    unittest.main()
