import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core.paths import app_dir, asset_path, default_download_dir, tool_path


class PathTests(unittest.TestCase):
    def test_asset_path_resolves_inside_app_assets(self):
        path = asset_path("getrip-icon-polished.ico")

        self.assertEqual(path.name, "getrip-icon-polished.ico")
        self.assertEqual(path.parent, app_dir() / "assets")

    def test_default_download_dir_is_named_getrip_under_home(self):
        path = default_download_dir()

        self.assertEqual(path.name, "GetRip")
        self.assertTrue(str(path).startswith(str(Path.home())))

    def test_tool_path_prefers_bin_dir_over_bundled_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bdir = root / "bin"
            bdir.mkdir()
            bundled = root / "bundled"
            bundled.mkdir()
            updated_tool = bdir / "yt-dlp.exe"
            updated_tool.write_bytes(b"new")
            bundled_tool = bundled / "yt-dlp.exe"
            bundled_tool.write_bytes(b"old")
            with patch("core.paths.bin_dir", return_value=bdir), patch("core.paths.bundled_root", return_value=bundled):
                self.assertEqual(tool_path("yt-dlp.exe"), updated_tool)


if __name__ == "__main__":
    unittest.main()
