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
