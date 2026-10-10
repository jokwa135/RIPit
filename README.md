# GetRip

GetRip is a standalone Windows desktop downloader powered by
[yt-dlp](https://github.com/yt-dlp/yt-dlp) and
[FFmpeg](https://ffmpeg.org/).

Paste a supported media URL, fetch its details, choose a format, and download.
GetRip stores its settings and history locally and does not include telemetry.

## Features

- Single-file Windows release; no Python installation required
- Best quality, 1080p, 720p, 480p, MP3, and M4A presets
- Batch downloads
- Optional browser-cookie access for content that requires an authenticated session
- Local download history
- Redesigned Downloads, History, and Settings views with a persistent sidebar
- Three-slot batch queue with explicit pending, processing, cancellation, and error states
- Searchable history and confirmed history clearing (downloaded files are retained)
- Light and dark themes, configurable palettes, keyboard focus, and reduced motion

## Verification Limits

Native Windows regression tests and a packaged startup smoke test are verified.
Live internet downloads, cancellation in the frozen executable, and comprehensive
DPI/accessibility coverage are not yet verified.

## Download

Download [`GetRip-v1.0.0-windows-x64.exe`](https://github.com/jokwa135/GetRip/releases/download/v1.0.0/GetRip-v1.0.0-windows-x64.exe)
from the [GitHub Releases page](https://github.com/jokwa135/GetRip/releases).
Download the accompanying checksums and third-party license materials as well.

The v1.0.0 executable is unsigned. Windows SmartScreen may show an
"Unknown publisher" warning. Verify the SHA-256 checksum shown in the release
notes before running it.

## Use

1. Run `GetRip-v1.0.0-windows-x64.exe`.
2. Paste a media URL.
3. Select **Preview**.
4. Choose a format.
5. Select **Download**.

Downloads are written to the configured output folder. Browser-cookie access is
off by default and must be enabled in Settings.

Please respect copyright, site terms, and applicable law. GetRip does not grant
permission to download content.

## Build From Source

See [BUILDING.md](BUILDING.md) for the pinned toolchain, dependency versions,
input hashes, and build command.

## Privacy and Security

Settings and history are stored locally beside the executable under
`getrip/data/`. GetRip sends URLs to the destination service through yt-dlp and
loads media thumbnails returned by that service. It does not include analytics
or telemetry.

Security reports are handled as described in [SECURITY.md](SECURITY.md).

## Credits

Project contributors and development assistants are listed in
[CONTRIBUTORS.md](CONTRIBUTORS.md). GetRip depends on work by the yt-dlp,
FFmpeg, Python, CustomTkinter, Pillow, PyInstaller, and font communities; see
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for exact versions,
attributions, source links, and license locations.

## License

GetRip's original source code is licensed under the [MIT License](LICENSE).
Bundled third-party components retain their own licenses. In particular, the
downloadable Windows binary contains GPL-licensed yt-dlp and FFmpeg executables;
redistribution of that binary must also satisfy those licenses.
