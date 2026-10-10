# v1.0.0 Release Checklist

## Repository

- [ ] Confirm the final repository owner/name and update `GITHUB_REPO_URL` if it
  is not `https://github.com/jokwa135/GetRip`.
- [ ] Create the empty GitHub repository.
- [ ] Review `git status` before the first commit; no executable, runtime data,
  build output, `docs/`, or `tasks/` content may be tracked.
- [ ] Confirm README, MIT license, contributors, changelog, security policy,
  build instructions, and third-party notices render correctly on GitHub.

## Verification

- [ ] Run `python -m unittest discover -s tests -v`.
- [ ] Compile/parse every Python source and test file.
- [ ] Confirm the release executable launches on a clean Windows account.
- [ ] Perform one real metadata fetch and one real download with the exact
  release executable.
- [ ] Confirm the executable is unsigned and record its SHA-256 hash.

## License and Source Compliance

- [ ] Attach `THIRD_PARTY_NOTICES.md` and `THIRD_PARTY_LICENSES.zip`.
- [ ] Place clear corresponding-source links next to the binary download for
  yt-dlp and FFmpeg.
- [ ] Ensure equivalent access to the complete corresponding source for the
  static GPLv3 FFmpeg build, including the external-library/build information
  recorded in `FFMPEG_8.1.2_README.txt`.
- [ ] Keep the source and license materials available for as long as the binary
  is offered.

## GitHub Release

- [ ] Tag `v1.0.0` from the reviewed commit.
- [ ] Upload `release/GetRip-v1.0.0-windows-x64.exe`.
- [ ] Upload `release/SHA256SUMS.txt`.
- [ ] Upload `release/THIRD_PARTY_LICENSES.zip` and
  `THIRD_PARTY_NOTICES.md`.
- [ ] State that the executable is unsigned and may trigger SmartScreen.
- [ ] Verify all release assets and source links with a read-after-write check.
