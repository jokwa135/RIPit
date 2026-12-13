import unittest
from core.config import GITHUB_REPO_URL
from ui.settings_view import APP_VERSION


class PublicationMetadataTests(unittest.TestCase):
    def test_public_repository_url(self):
        self.assertEqual(GITHUB_REPO_URL, "https://github.com/jokwa135/GetRip")

    def test_first_release_version(self):
        self.assertEqual(APP_VERSION, "1.1.0")
