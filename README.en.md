![Usage Lens cover](docs/cover.png)

# Usage Lens

Usage Lens is an independent, local-only usage dashboard for the **new CodeArts desktop JSONL log format**. It is not an official CodeArts or CodeArts Bar product and does not query server billing or quotas.

**Status:** v0.3.1 release candidate · [MIT License](LICENSE). [Chinese user guide / 中文使用说明](docs/USER-GUIDE.md).

## Quick start

Requires Windows and Python 3.11+ with Tkinter. No third-party runtime dependencies or administrator access.

- Start-Usage-Lens.cmd: read existing local usage logs.
- Start-Demo.cmd: view the synthetic fixture only.
- Test.cmd: run synthetic regression and GUI smoke tests.

    python -m codearts_usage
    python -m codearts_usage --demo

The default source is the current user's home directory, .codearts/kernel/sessions. This tool reads JSONL, not the legacy opencode.db database. Use --root PATH_TO_SESSIONS for another local directory, or --demo for the included synthetic fixture.

## Data and privacy

Token values and client-side model labels are derived from recorded metadata, not upstream billing or verified server routing. Missing fields are shown as unavailable, not invented. Cache ratios apply only to valid paired samples. The tool cannot trigger context compaction or modify CodeArts.

No networking, telemetry, upload, persistent cache or CodeArts writes. JSON lines are parsed locally to extract limited metadata; conversation bodies, prompts, tool payloads and credentials are never displayed or persisted. Do not publish real log files or real diagnostic snapshots; use the demo when reporting issues.

## Development

    python -B -m unittest discover -s tests -v
    python -B -m codearts_usage --demo --benchmark
    python -B -m codearts_usage --demo --smoke-ui

Optional preview regeneration (Pillow 9.1+ for development only):

    python -B -m codearts_usage --demo --preview

Generated dashboard images use the same vector layout as the desktop UI, with fictional sample data only, not a desktop capture. The original [cover source](docs/cover.svg) can be regenerated locally with python -B docs/render_cover.py (optional Pillow).

For field semantics and limits see the [Chinese README](README.md) and [complete user guide](docs/USER-GUIDE.md). This independent project is licensed under the standard [MIT License](LICENSE).
