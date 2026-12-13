import json
import os
from datetime import datetime

from core.paths import app_dir, default_download_dir

_APP_DIR = app_dir()
_DATA_DIR = _APP_DIR / "data"

GITHUB_REPO_URL = "https://github.com/jokwa135/GetRip"


class Config:
    def __init__(self):
        _DATA_DIR.mkdir(parents=True, exist_ok=True)
        self._path = _DATA_DIR / "config.json"
        self._defaults = {
            "output_dir": str(default_download_dir()),
            "default_format": "best",
            "filename_template": "%(title)s.%(ext)s",
            "theme": "dark",
            "accent": "cyan",
            "backdrop": "graphite",
            "reduced_motion": True,
            "cookies_browser": "none",
        }
        self._data = {}
        self.load()

    def load(self):
        if self._path.exists():
            try:
                with open(self._path, "r", encoding="utf-8") as f:
                    self._data = json.load(f)
            except (json.JSONDecodeError, OSError):
                self._data = dict(self._defaults)
                self.save()
        else:
            self._data = dict(self._defaults)
            self.save()

    def save(self):
        tmp = self._path.with_suffix(".json.tmp")
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self._data, f, indent=2)
            os.replace(tmp, self._path)
        except OSError:
            pass

    def get(self, key, default=None):
        return self._data.get(key, self._defaults.get(key, default))

    def set(self, key, value):
        self._data[key] = value
        self.save()


class History:
    def __init__(self):
        _DATA_DIR.mkdir(parents=True, exist_ok=True)
        self._path = _DATA_DIR / "history.json"
        self._entries = []
        self.load()

    def load(self):
        if self._path.exists():
            try:
                with open(self._path, "r", encoding="utf-8") as f:
                    self._entries = json.load(f)
            except (json.JSONDecodeError, OSError):
                self._entries = []
                self.save()
        else:
            self._entries = []
            self.save()

    def save(self):
        tmp = self._path.with_suffix(".json.tmp")
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self._entries, f, indent=2)
            os.replace(tmp, self._path)
        except OSError:
            pass

    def add(self, entry):
        self._entries.insert(0, entry)
        self.save()

    def get_all(self):
        return self._entries

    def search(self, query):
        q = query.lower()
        return [e for e in self._entries if q in e.get("title", "").lower()]

    def clear(self):
        self._entries = []
        self.save()

    def remove_entry(self, entry):
        if entry not in self._entries:
            return False
        self._entries.remove(entry)
        self.save()
        return True
