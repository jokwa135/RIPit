import unittest
import os

from core.downloader import (
    Downloader,
    _classify_url,
    summarize_ytdlp_error,
)


class ClassifyUrlTests(unittest.TestCase):
    def test_youtube_watch(self):
        self.assertEqual(_classify_url("https://www.youtube.com/watch?v=abc"), "youtube")

    def test_youtu_be(self):
        self.assertEqual(_classify_url("https://youtu.be/abc"), "youtube")

    def test_tiktok(self):
        self.assertEqual(_classify_url("https://www.tiktok.com/@user/video/123"), "tiktok")

    def test_twitter(self):
        self.assertEqual(_classify_url("https://x.com/user/status/123"), "twitter/x")

    def test_other(self):
        self.assertEqual(_classify_url("https://vimeo.com/123"), "other")

    def test_none_url(self):
        self.assertEqual(_classify_url(None), "other")


class DiagnosticsTests(unittest.TestCase):
    def test_log_diagnostic_stores_entry(self):
        d = Downloader(ytdlp_path="fake", ffmpeg_path="fake")
        d._log_diagnostic({"op": "test", "result": "ok"})
        entries = d.last_diagnostics
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["op"], "test")
        self.assertIn("ts", entries[0])

    def test_diagnostics_capped_at_20(self):
        d = Downloader(ytdlp_path="fake", ffmpeg_path="fake")
        for i in range(25):
            d._log_diagnostic({"i": i})
        self.assertEqual(len(d.last_diagnostics), 20)
        self.assertEqual(d.last_diagnostics[0]["i"], 5)

    def test_diagnose_env_reports_paths(self):
        d = Downloader(ytdlp_path="fake", ffmpeg_path="fake")
        env = d.diagnose_download_env()
        self.assertIn("ytdlp_path", env)
        self.assertIn("ffmpeg_dir", env)
        self.assertIn("ytdlp_exists", env)
        self.assertIn("ffmpeg_exists", env)
        self.assertFalse(env["ytdlp_exists"])
        self.assertFalse(env["ffmpeg_exists"])


class DownloadCommandTests(unittest.TestCase):
    def test_mp3_command_includes_audio_flags(self):
        d = Downloader(ytdlp_path="yt-dlp.exe", ffmpeg_path="D:\\tools")
        cmd = d.build_download_command(
            "https://youtube.com/watch?v=abc", "mp3", "D:\\out", "%(title)s.%(ext)s")
        self.assertIn("-x", cmd)
        self.assertIn("--audio-format", cmd)
        self.assertIn("mp3", cmd)
        self.assertNotIn("--merge-output-format", cmd)

    def test_mp3_command_includes_ffmpeg_location(self):
        d = Downloader(ytdlp_path="yt-dlp.exe", ffmpeg_path="D:\\tools")
        cmd = d.build_download_command(
            "https://youtube.com/watch?v=abc", "mp3", "D:\\out", "%(title)s.%(ext)s")
        idx = cmd.index("--ffmpeg-location")
        self.assertEqual(cmd[idx + 1], "D:\\tools")

    def test_video_command_includes_merge_format(self):
        d = Downloader(ytdlp_path="yt-dlp.exe", ffmpeg_path="D:\\tools")
        cmd = d.build_download_command(
            "https://youtube.com/watch?v=abc", "best", "D:\\out", "%(title)s.%(ext)s")
        self.assertIn("--merge-output-format", cmd)
        self.assertIn("mp4", cmd)

    def test_download_command_includes_double_prefixed_progress_template(self):
        d = Downloader(ytdlp_path="yt-dlp.exe", ffmpeg_path="D:\\tools")
        cmd = d.build_download_command(
            "https://youtube.com/watch?v=abc", "best", "D:\\out", "%(title)s.%(ext)s")
        idx = cmd.index("--progress-template")
        self.assertEqual(cmd[idx + 1], "download:download:%(progress)j")

    def test_command_includes_no_playlist(self):
        d = Downloader(ytdlp_path="yt-dlp.exe", ffmpeg_path="D:\\tools")
        cmd = d.build_download_command(
            "https://youtube.com/watch?v=abc", "best", "D:\\out", "%(title)s.%(ext)s")
        self.assertIn("--no-playlist", cmd)

    def test_download_command_trims_long_filenames(self):
        d = Downloader(ytdlp_path="yt-dlp.exe", ffmpeg_path="D:\\tools")
        cmd = d.build_download_command(
            "https://youtube.com/watch?v=abc", "best", "D:\\out", "%(title)s.%(ext)s")
        self.assertIn("--trim-filenames", cmd)
        idx = cmd.index("--trim-filenames")
        length = int(cmd[idx + 1])
        self.assertTrue(50 <= length <= 200)

    def test_filename_trim_shrinks_for_deep_output_dirs(self):
        from core.downloader import _filename_trim_length
        shallow = _filename_trim_length("D:\\out")
        deep = _filename_trim_length("D:\\" + ("verylongfolder\\" * 12))
        self.assertGreaterEqual(shallow, deep)
        self.assertGreaterEqual(deep, 50)

    def test_download_command_omits_cookies_by_default(self):
        d = Downloader(ytdlp_path="yt-dlp.exe", ffmpeg_path="D:\\tools")
        cmd = d.build_download_command(
            "https://youtube.com/watch?v=abc", "best", "D:\\out", "%(title)s.%(ext)s")
        self.assertNotIn("--cookies-from-browser", cmd)

    def test_download_command_adds_cookies_when_browser_set(self):
        d = Downloader(ytdlp_path="yt-dlp.exe", ffmpeg_path="D:\\tools")
        cmd = d.build_download_command(
            "https://youtube.com/watch?v=abc", "best", "D:\\out", "%(title)s.%(ext)s",
            cookies_from_browser="chrome")
        idx = cmd.index("--cookies-from-browser")
        self.assertEqual(cmd[idx + 1], "chrome")


class StderrErrorTests(unittest.TestCase):
    def test_summarize_extracts_ffmpeg_error(self):
        stderr = ("WARNING: Some warning\n"
                  "ERROR: Postprocessing: ffmpeg not found. "
                  "Please install or provide the path using --ffmpeg-location.\n")
        msg = summarize_ytdlp_error(stderr)
        self.assertIn("ffmpeg", msg.lower())

    def test_summarize_unavailable_video(self):
        msg = summarize_ytdlp_error("ERROR: [youtube] abc: Video unavailable")
        self.assertEqual(msg, "Video unavailable.")


if __name__ == "__main__":
    unittest.main()
