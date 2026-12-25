# Changelog

Versions below are development milestones; formal release tags are applied after repository review.

## 0.3.1 — release candidate

### Release materials
- Added an original Usage Lens project cover (SVG source and PNG), a separate Chinese user guide, and aligned Chinese/English README navigation.
- Added the standard MIT license selected by the maintainer.

### Fixed
- Verify the full previously committed log prefix on append, preventing stale counts when a file is rewritten midstream and appended.
- Prefer the newest duplicate revision, then the complete record for matching versions; do not fill an updated or conflicting usage record with old amounts.
- Exclude future timestamps from today/rolling filters.
- Strengthen model-label filtering against email-like labels, URLs, local paths, IP addresses and common credential prefixes.
- Improve narrow-window control layout, large-number rendering, source/reading diagnostics, and cancellation of pending GUI callbacks on close.
- Validate the installed Python/Tkinter interpreter before opening the Windows GUI.

### Verified locally
- 27 test cases discovered: 26 passed, 1 platform-dependent symlink test skipped; real-mode and synthetic GUI smoke tests passed on the development Windows host.
- Windows demo launcher opened a responsive window and safely closed the test instance.
- Unchanged logs reused the cached aggregate with zero new payload bytes; controlled append tests separately checked prefix verification and newly parsed bytes.

## 0.3.0 — local visual milestone
- Introduced the original Usage Lens / 星澜 orbital mark, sidebar, rounded panels, light/dark themes, cache ring, daily trend and model distribution.
- Added shared-renderer synthetic previews and visual layout checks.

## 0.2.0 — local architecture milestone
- Separated JSONL telemetry reader from Tk GUI, added incremental file reuse, time/model views, diagnostics and synthetic regression fixture.

## Earlier prototype
- Established read-only local JSONL aggregation, duplicate handling and explicit missing-token data indicators.

Refer to PATCH-NOTES.md for the v0.3.1 technical review and known limitations.
