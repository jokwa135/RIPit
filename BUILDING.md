# Building GetRip

## Verified v1.0.0 Toolchain

- Windows x64
- Python 3.11.9
- CustomTkinter 5.2.2
- Pillow 12.3.0
- PyInstaller 6.21.0
- yt-dlp nightly `2026.07.12.233956`, commit `d9813a3da`
- FFmpeg `8.1.2-essentials_build` by Gyan Doshi, built from FFmpeg commit
  `38b88335f9`

Install the Python dependencies and build tool:

```powershell
python -m pip install -r requirements.txt -r requirements-build.txt
```

Place these inputs one directory above the source folder:

```text
<parent>\yt-dlp.exe
<parent>\ffmpeg.exe
<parent>\getrip\
```

Verified input hashes:

| Input | SHA-256 |
|---|---|
| `yt-dlp.exe` | `721ADD659C608AEAC907BAD35FE78F7569BF0311D53C9764C6D38A22FA7CE64A` |
| `ffmpeg.exe` | `1326DDE4C84FF1F96FE6B8916C5BED29E163E9B5DCCF995F6F3DB069D143EC5E` |

Build from the project directory:

```powershell
pyinstaller GetRip.spec --distpath release/dist --workpath release/work --noconfirm
```

The expected output is `release/dist/GetRip.exe`. Builds use fresh output/work
folders and must not overwrite a previously deployed executable without retaining
a rollback copy. The published executable is named `GetRip-v1.0.0-windows-x64.exe`;
verify its SHA-256 against the release's `SHA256SUMS.txt`. Generated binaries,
caches, and local mutable app data are not included in the source repository.

## Upstream Binary Provenance

- yt-dlp source: <https://github.com/yt-dlp/yt-dlp/commit/d9813a3da>
- FFmpeg binary release:
  <https://github.com/GyanD/codexffmpeg/releases/tag/8.1.2>
- FFmpeg source used by that build:
  <https://github.com/FFmpeg/FFmpeg/commit/38b88335f9>

The FFmpeg archive's original `README.txt` and GPLv3 license are preserved in
[`THIRD_PARTY_LICENSES/`](THIRD_PARTY_LICENSES/). The README records the exact
configure flags and external-library versions used by the static build.

## Release Packaging

Do not commit or upload local `data/`, build directories, virtual environments,
or the `release/` staging directory. The GitHub release must include:

- `GetRip-v1.0.0-windows-x64.exe`
- `SHA256SUMS.txt`
- `THIRD_PARTY_NOTICES.md`
- `THIRD_PARTY_LICENSES.zip`
- clear links to the corresponding source for the GPL components
