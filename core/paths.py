import shutil
import sys
from pathlib import Path


def app_dir():
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / "getrip"
    return Path(__file__).resolve().parent.parent


def bundled_root():
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS)
    return app_dir().parent


def bin_dir():
    """Writable folder for tools the user updated from inside GetRip."""
    return app_dir() / "bin"


def tool_path(name):
    """Prefer a user-updated copy in bin/, then executable dir, bundled root, or PATH."""
    updated = bin_dir() / name
    if updated.is_file():
        return updated
    if getattr(sys, "frozen", False):
        sibling = Path(sys.executable).resolve().parent / name
        if sibling.is_file():
            return sibling
    bundled = bundled_root() / name
    if bundled.is_file():
        return bundled
    found = shutil.which(name)
    if found:
        return Path(found)
    return bundled


def asset_path(name):
    local_asset = app_dir() / "assets" / name
    if local_asset.exists():
        return local_asset
    return bundled_root() / "assets" / name


def default_download_dir():
    downloads = Path.home() / "Downloads"
    if downloads.exists():
        return downloads / "GetRip"
    return Path.home() / "GetRip"
