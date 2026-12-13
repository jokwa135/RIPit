from io import StringIO
import unittest
from unittest.mock import patch

from core.downloader import (
    DownloadTask,
    Downloader,
    _stem,
    build_metadata_command,
    parse_metadata_stdout,
    parse_output_filepath,
    summarize_ytdlp_error,
)


class DownloaderOutputTests(unittest.TestCase):
    def test_parses_download_destination_line(self):
        line = "[download] Destination: D:\\Videos\\clip.webm"

        self.assertEqual(parse_output_filepath(line), "D:\\Videos\\clip.webm")

    def test_parses_extract_audio_destination_line(self):
        line = "[ExtractAudio] Destination: D:\\Music\\song.mp3"

        self.assertEqual(parse_output_filepath(line), "D:\\Music\\song.mp3")

    def test_parses_merger_output_line(self):
        line = '[Merger] Merging formats into "D:\\Videos\\clip.mp4"'

        self.assertEqual(parse_output_filepath(line), "D:\\Videos\\clip.mp4")

    def test_parses_already_downloaded_line(self):
        line = "[download] D:\\Videos\\clip.mp4 has already been downloaded"

        self.assertEqual(parse_output_filepath(line), "D:\\Videos\\clip.mp4")

    def test_parses_moving_file_line(self):
        line = '[MoveFiles] Moving file "D:\\Videos\\clip.temp.mp4" to "D:\\Videos\\clip.mp4"'

        self.assertEqual(parse_output_filepath(line), "D:\\Videos\\clip.mp4")

    def test_stem_strips_compound_format_and_temp_suffix(self):
        self.assertEqual(_stem("D:\\Videos\\clip.f313+140.mp4"), "D:\\Videos\\clip")
        self.assertEqual(_stem("D:\\Videos\\clip.temp.mp4"), "D:\\Videos\\clip")
        self.assertEqual(_stem("D:\\Videos\\clip.mp4"), "D:\\Videos\\clip")

    def test_run_once_parses_prefixed_and_raw_progress_json(self):
        class FakeProc:
            def __init__(self, lines):
                self.pid = 1234
                self.stdout = StringIO(lines)
                self.stderr = StringIO("")
                self.returncode = 0

            def poll(self):
                return self.returncode

            def wait(self):
                return self.returncode

        lines = (
            'download:{"downloaded_bytes": 0, "total_bytes": 1000, "_speed_str": "1.0MiB/s", "_eta_str": "00:01", "status": "downloading"}\n'
            '{"downloaded_bytes": 500, "total_bytes_estimate": 1000, "_speed_str": "2.0MiB/s", "_eta_str": "00:01", "status": "downloading"}\n'
            '[download] D:\\Videos\\clip.mp4 has already been downloaded\n'
        )
        d = Downloader(ytdlp_path="yt-dlp.exe", ffmpeg_path="D:\\tools")
        task = DownloadTask("https://example.com/v", "best")
        progress = []
        with patch("core.downloader.subprocess.Popen", return_value=FakeProc(lines)):
            rc, stderr_text, files, last_error = d._run_once(
                ["yt-dlp.exe"], task, lambda *a: progress.append(a), None
            )
        self.assertEqual(rc, 0)
        self.assertEqual(stderr_text, "")
        self.assertIsNone(last_error)
        self.assertEqual(files, ["D:\\Videos\\clip.mp4"])
        self.assertEqual(len(progress), 2)
        self.assertEqual(progress[0][0], 0.0)
        self.assertEqual(progress[1][0], 50.0)

    def test_ignores_non_path_line(self):
        self.assertIsNone(parse_output_filepath("[download] 47.2% of 10.00MiB"))

    def test_metadata_command_uses_single_video_mode(self):
        cmd = build_metadata_command("yt-dlp.exe", "https://youtube.com/watch?v=abc&list=xyz")

        self.assertIn("--no-playlist", cmd)
        self.assertIn("--dump-single-json", cmd)

    def test_metadata_command_omits_cookies_when_disabled(self):
        cmd = build_metadata_command("yt-dlp.exe", "https://youtube.com/watch?v=abc")

        self.assertNotIn("--cookies-from-browser", cmd)

        cmd_none = build_metadata_command("yt-dlp.exe", "https://x", cookies_from_browser="none")
        self.assertNotIn("--cookies-from-browser", cmd_none)

    def test_metadata_command_adds_cookies_when_browser_set(self):
        cmd = build_metadata_command("yt-dlp.exe", "https://x", cookies_from_browser="firefox")

        self.assertIn("--cookies-from-browser", cmd)
        self.assertEqual(cmd[cmd.index("--cookies-from-browser") + 1], "firefox")
        self.assertEqual(cmd[-1], "https://x")

    def test_parses_first_json_object_from_multiline_output(self):
        stdout = '{"id":"abc","title":"One"}\n{"id":"def","title":"Two"}\n'

        self.assertEqual(parse_metadata_stdout(stdout)["id"], "abc")

    def test_summarizes_private_video_error(self):
        message = summarize_ytdlp_error(
            "ERROR: [youtube] abc: Private video. Sign in if you've been granted access."
        )

        self.assertEqual(message, "Private video. Sign in or use cookies.")

    def test_summarizes_cookies_error(self):
        message = summarize_ytdlp_error("ERROR: [youtube] abc: Sign in to confirm you are not a bot")

        self.assertEqual(message, "YouTube needs sign-in/cookies for this video.")


if __name__ == "__main__":
    unittest.main()
