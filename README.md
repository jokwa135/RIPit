<p align="center">
  <img src="assets/ripit-256.png" alt="RIPit Icon" width="112" />
</p>

<h1 align="center">RIPit</h1>

<p align="center">
  <strong>Fast, commercial-grade Rust &amp; Tauri v2 desktop media downloader with live ISLEit island sync</strong>
</p>

<p align="center">
  <a href="https://www.jsxcreatives.com"><img src="assets/jsx-creatives-logo.png" alt="JSX Creatives" height="36" /></a>
</p>

<p align="center">
  <a href="https://github.com/jokwa135/RIPit/releases/latest"><img src="https://img.shields.io/github/v/release/jokwa135/RIPit?style=flat-square&color=111111" alt="Latest Release" /></a>
  <img src="https://img.shields.io/badge/Platform-Windows%20%7C%20macOS%20%7C%20Linux-111111?style=flat-square" alt="Windows, macOS, Linux" />
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-E05A5A?style=flat-square" alt="MIT License" /></a>
  <a href="https://buymeacoffee.com/jokwa135"><img src="https://img.shields.io/badge/Buy_Me_a_Coffee-FFDD00?style=flat-square&logo=buymeacoffee&logoColor=black" alt="Buy Me a Coffee" /></a>
</p>

<p align="center">
  <img src="docs/screenshots/downloads.png" alt="RIPit Downloads" width="760" />
</p>

**RIPit** (formerly GetRip) is a sleek, native Rust + Tauri v2 desktop media downloader built for speed, precision, and zero clutter. Grab 4K video, lossless audio, playlists, and exact time-range clips across 1,000+ sites with live queue controls and optional **ISLEit** Dynamic Island progress tracking.

## More Views

<table>
  <tr>
    <td align="center" width="50%">
      <img src="docs/screenshots/history.png" alt="RIPit History" /><br />
      <sub>Searchable History</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/screenshots/settings.png" alt="RIPit Appearance Settings" /><br />
      <sub>Appearance &amp; Surface Controls</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="docs/screenshots/downloads-light.png" alt="RIPit Studio Light Mode" /><br />
      <sub>Studio Light Mode</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/screenshots/about.png" alt="RIPit About" /><br />
      <sub>About</sub>
    </td>
  </tr>
</table>

## Highlights

- **Single, Playlist &amp; Batch Queue**: Paste one URL or a list of links, probe rich metadata (title, creator, duration, max resolution, codecs, approximate size), and run parallel downloads with per-item Pause, Resume, Cancel, Retry, and Clear Done.
- **Video &amp; Lossless Audio Presets**: Pick `Best`, `4K · 2160p`, `1440p`, `1080p`, `720p`, `480p`, `360p` in `MP4`, `MKV`, or `WebM`, or extract `MP3`, `M4A`, `FLAC`, `OPUS`, `WAV`, or original audio.
- **Exact Time-Range Clipping**: Toggle `Trim` and set `Start` and `End` timestamps (`MM:SS` or `HH:MM:SS`) to cut and download only the section you need with keyframe-accurate cuts.
- **Smart Media Options**: One-click toggles for `Subtitles`, `Thumbnail`, `Metadata`, `Chapters`, `Playlists` (with item ranges like `1-5`), and `SponsorBlock`, plus custom filename templates and speed limits.
- **Built-In Engine Health &amp; One-Click Updater**: Inspect live versions of `yt-dlp`, `FFmpeg`, `FFprobe`, and `Deno`, switch between `Stable` and `Nightly` channels, and install or update `yt-dlp` right inside Settings.
- **Browser Cookies &amp; Impersonation**: Optional cookie import from Chrome, Edge, Firefox, Brave, Opera, or Vivaldi (or a custom cookies file), automatic Chrome impersonation retry on strict sites, proxy support, and geo-bypass.
- **Carbon Dark &amp; Studio Light UI**: Pure neutral surfaces (`R=G=B`), GoldmanUI typography, custom 2D spectrum surface picker, and smooth motion controls with Reduced Motion support.
- **Cross-Platform Process Safety**: Windows Job Objects and POSIX process groups (`setpgid`/`kill`) guarantee clean cancellation and zero orphaned child processes on Windows, macOS, and Linux.
- **Seamless GetRip Upgrade**: Automatically migrates existing GetRip settings and download history into RIPit on first launch.

## ISLEit Integration

When [ISLEit](https://github.com/jokwa135/isleit) is running, RIPit connects automatically over ISLEit's local loopback JSON-RPC 2.0 API (zero configuration, 250ms timeout, non-blocking):

- **Auto-Registration**: Registers RIPit as a native ISLEit plugin on startup (`%LOCALAPPDATA%\ISLEit\plugins\ripit.json` + `isleit.registerPlugin`).
- **Live Progress Card**: Streams active download progress, speed, ETA, and title to the island (`isleit.pushWidget` + `isleit.activityUpdate`) and clears automatically when idle or on exit.
- **Completion &amp; Error Toasts**: Fires crisp Dynamic Island notifications (`isleit.toast`) the moment a download finishes or fails.
- **Send to Shelf**: Push any completed download from Queue or History straight onto your ISLEit Shelf (`isleit.shelfAdd`) for instant drag-and-drop.

## Download & Install

Grab the latest release from [GitHub Releases](https://github.com/jokwa135/RIPit/releases):

- **Windows (x64)**: Run `RIPit-Setup-3.0.0-x64.exe` or extract `ripit-3.0.0-win-x64.zip` and launch `ripit.exe`.
- **macOS (Apple Silicon &amp; Intel)**: Open `RIPit_3.0.0_*.dmg` and drag `RIPit.app` to Applications.
- **Linux (x64)**: Install the `.deb` package or run the `.AppImage`.

## Building & Testing

```powershell
npm ci
npm run build:web
cargo test --manifest-path src-tauri/Cargo.toml
cargo build --release --manifest-path src-tauri/Cargo.toml
```

To build the Windows portable ZIP, Inno Setup installer, and `SHA256SUMS.txt`:

```powershell
.\installer\build-win-dist.ps1
```

## License

MIT — see [LICENSE](LICENSE) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Support

RIPit is free and open-source, built by [JSX Creatives](https://www.jsxcreatives.com). If it saved you time, you can support development on [Buy Me a Coffee](https://buymeacoffee.com/jokwa135).
