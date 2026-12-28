# Third-Party Notices

RIPit's original source is MIT-licensed. RIPit integrates with or bundles the
third-party software and assets listed below. Those components remain under
their respective licenses and are not relicensed under MIT. Full preserved
license texts are kept in [`THIRD_PARTY_LICENSES/`](THIRD_PARTY_LICENSES/).

## External Media Engine Tools

### yt-dlp

- Project: <https://github.com/yt-dlp/yt-dlp>
- Purpose: media extraction and download engine
- License: Unlicense (source); official PyInstaller release binaries bundle
  third-party components under GPLv3+
- License files: `YT_DLP_LICENSE.txt` and `YT_DLP_THIRD_PARTY_LICENSES.txt`

### FFmpeg

- Project: <https://ffmpeg.org/>
- Purpose: media muxing, audio extraction, thumbnail embedding, and stream trimming
- License: GPLv3 (for GPL-enabled static builds)
- License/build files: `FFMPEG_GPL-3.0.txt` and `FFMPEG_8.1.2_README.txt`

### Deno (Optional)

- Project: <https://deno.com/>
- Purpose: optional JavaScript runtime for `yt-dlp` remote extractor scripts
- License: MIT

## Application Stack & UI Libraries

- **Tauri v2** (<https://tauri.app/>) — Apache-2.0 / MIT
- **React & React DOM** (<https://react.dev/>) — MIT
- **Lucide React** (<https://lucide.dev/>) — ISC
- **@paper-design/shaders** — MIT
- **libraries.dev UI motion components** (`web/vendor/libraries-dev`) — see `web/vendor/libraries-dev/LICENSE`
- **Rust crate dependencies** (`serde`, `serde_json`, `tokio`, `regex`, `chrono`, `uuid`, `shlex`, `rfd`, `open`, `ureq`, `windows`, `libc`) — Apache-2.0 / MIT / BSD

## Fonts and Brand Assets

### GoldmanUI

The bundled `GoldmanUI-Regular.ttf` is a customized derivative of the Goldman
typeface. The upstream Goldman family is credited to Jaikishan Patel and the
Goldman Project Authors and is licensed under the SIL Open Font License 1.1.

- Upstream: <https://github.com/magictype/goldman>
- License file: `GOLDMAN_OFL-1.1.txt`

### RIPit Icons & JSX Creatives Logo

The RIPit application icons (`assets/ripit-256.png`, `assets/ripit.ico`) and
JSX Creatives logo are original project assets.

## No Endorsement

Names and trademarks are used only to identify and credit upstream work. No
upstream project or contributor endorses RIPit.
