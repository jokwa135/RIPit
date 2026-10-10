# Third-Party Notices

GetRip's original source is MIT-licensed. The Windows executable also contains
the third-party software below. Those components are not relicensed under MIT.
Full license texts and upstream build information are preserved in
[`THIRD_PARTY_LICENSES/`](THIRD_PARTY_LICENSES/).

## Bundled Command-Line Tools

### yt-dlp

- Version: nightly `2026.07.12.233956`, commit `d9813a3da`
- Project: <https://github.com/yt-dlp/yt-dlp>
- Purpose: media extraction and download engine
- Credit: the yt-dlp maintainers and contributors
- License: yt-dlp source is Unlicense; the official PyInstaller Windows
  executable bundles differently licensed components and the combined binary is
  GPLv3+ according to yt-dlp's official licensing documentation.
- Source: <https://github.com/yt-dlp/yt-dlp/commit/d9813a3da>
- License files: `YT_DLP_LICENSE.txt` and
  `YT_DLP_THIRD_PARTY_LICENSES.txt`

### FFmpeg

- Version: `8.1.2-essentials_build`
- Binary provider: Gyan Doshi, <https://www.gyan.dev/ffmpeg/builds/>
- Project: <https://ffmpeg.org/>
- Purpose: media merging, conversion, and audio extraction
- License: GPLv3 for this static build (`--enable-gpl --enable-version3`)
- Binary release: <https://github.com/GyanD/codexffmpeg/releases/tag/8.1.2>
- FFmpeg source commit: <https://github.com/FFmpeg/FFmpeg/commit/38b88335f9>
- License/build files: `FFMPEG_GPL-3.0.txt` and
  `FFMPEG_8.1.2_README.txt`

The preserved FFmpeg README contains the complete configure line and exact
versions of its statically linked external libraries, including projects such
as x264, x265, libvpx, libwebp, libaom, libass, FreeType, HarfBuzz, libopus,
LAME, libvorbis, libopenjpeg, and others. Their authors and contributors retain
their respective rights.

## Application Runtime and Libraries

### Python

- Version: 3.11.9
- Project: <https://www.python.org/>
- Credit: the Python Software Foundation, Guido van Rossum, and Python
  contributors
- License: PSF License Version 2 and incorporated-component licenses
- License file: `PYTHON_3.11.9_LICENSE.txt`

The Python license file also carries the applicable Tcl/Tk and Microsoft
Distributable Code notices for the packaged Windows runtime.

### CustomTkinter

- Version: 5.2.2
- Project: <https://github.com/TomSchimansky/CustomTkinter>
- Credit: Tom Schimansky and contributors
- License: MIT
- License file: `CUSTOMTKINTER_MIT.txt`

CustomTkinter bundles its own shape font and Roboto 2.137. Roboto is credited to
Google and is licensed under Apache-2.0; see `ROBOTO_APACHE-2.0.txt`.

### Pillow and Native Image Libraries

- Version: Pillow 12.3.0
- Project: <https://github.com/python-pillow/Pillow>
- Credit: Jeffrey 'Alex' Clark and Pillow contributors; Fredrik Lundh, Secret
  Labs AB, and PIL contributors
- License: MIT-CMU
- License file: `PILLOW_MIT-CMU.txt`

The packaged Pillow wheel reports FreeType 2.14.3, Little CMS 2.19, libwebp
1.6.0, libavif 1.4.2, libjpeg-turbo 3.1.4.1, zlib-ng 2.3.3, OpenJPEG 2.5.4,
zlib 1.3.1, and libtiff 4.7.1. Their license texts are included under names
beginning with `FREETYPE`, `LCMS2`, `LIBWEBP`, `LIBAVIF`, `LIBJPEG_TURBO`,
`ZLIB_NG`, `OPENJPEG`, and `LIBTIFF`.

### darkdetect

- Version: 0.8.0
- Project: <https://github.com/albertosottile/darkdetect>
- Credit: Alberto Sottile and contributors
- License: BSD-3-Clause
- License file: `DARKDETECT_BSD-3-CLAUSE.txt`

### packaging

- Version: 26.2
- Project: <https://github.com/pypa/packaging>
- Credit: Python Packaging Authority contributors
- License: Apache-2.0 or BSD-2-Clause
- License files: `PACKAGING_LICENSE.txt`, `PACKAGING_APACHE-2.0.txt`, and
  `PACKAGING_BSD-2-CLAUSE.txt`

### PyInstaller

- Version: 6.21.0
- Project: <https://github.com/pyinstaller/pyinstaller>
- Credit: the PyInstaller Development Team, Giovanni Bajo, McMillan
  Enterprises, and contributors
- License: GPL-2.0-or-later with the PyInstaller Bootloader Exception
- License file: `PYINSTALLER_COPYING.txt`

### OpenSSL

- Version family: OpenSSL 3.x as bundled with Python 3.11.9
- Project: <https://www.openssl.org/>
- Credit: the OpenSSL Project and contributors
- License: Apache-2.0
- License file: `OPENSSL_APACHE-2.0.txt`

## Fonts and Application Assets

### GoldmanUI

The bundled `GoldmanUI-Regular.ttf` is treated as a customized/renamed
derivative of the Goldman typeface. The upstream Goldman family is credited to
Jaikishan Patel and the Goldman Project Authors and is licensed under the SIL
Open Font License 1.1. The local font metadata credits Jokwa for the adaptation.

- Upstream: <https://github.com/magictype/goldman>
- License file: `GOLDMAN_OFL-1.1.txt`

### GetRip Icon

The GetRip application icon and its packaged PNG/ICO variants are project
assets credited to Jokwa, with AI-assisted development acknowledged in
`CONTRIBUTORS.md`.

## No Endorsement

Names and trademarks are used only to identify and credit upstream work. No
upstream project or contributor endorses GetRip.
