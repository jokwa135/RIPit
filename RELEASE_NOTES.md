# GetRip v1.0.0

First public release of GetRip, a standalone Windows downloader powered by
yt-dlp and FFmpeg.

## Included

- Single and batch downloads
- Video quality and audio extraction presets
- Optional browser-cookie support
- Local history and configurable output folder
- Redesigned Downloads, History, and Settings with a persistent sidebar
- Three-slot queue with explicit processing, cancellation, and error states
- Searchable history, confirmed clearing, light/dark palettes, and keyboard focus

## Verification Limits

Native regression tests and packaged Windows startup smoke are verified. Live
internet downloads, frozen-executable cancellation, and comprehensive
DPI/accessibility testing remain unverified.

## Download Safety

The executable is unsigned, so Windows SmartScreen may warn on first launch.
Verify it against `SHA256SUMS.txt` before running it.

`GetRip-v1.0.0-windows-x64.exe` SHA-256:
`837742a59b906b0ee699bb094b7115bc091604fbef47825cb9c34cdc9f298a1f`

The Windows suite passed 48 tests. Tk emitted teardown callback warnings in the
multi-window test run; the packaged startup smoke rendered a native 960×680
window and closed gracefully with exit code 0.

## Licensing and Source

GetRip's original source is MIT-licensed. The Windows executable contains
separate GPL-licensed yt-dlp and FFmpeg executables and other open-source
components. Download `THIRD_PARTY_NOTICES.md` and
`THIRD_PARTY_LICENSES.zip` with the application.

- yt-dlp source used by this release:
  <https://github.com/yt-dlp/yt-dlp/commit/d9813a3da>
- FFmpeg source used by the bundled Gyan build:
  <https://github.com/FFmpeg/FFmpeg/commit/38b88335f9>
- Original FFmpeg binary release and build documentation:
  <https://github.com/GyanD/codexffmpeg/releases/tag/8.1.2>

The publisher must keep equivalent access to the complete corresponding source
for the GPL components while offering the binary.
