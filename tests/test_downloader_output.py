import unittest

from core.downloader import (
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
