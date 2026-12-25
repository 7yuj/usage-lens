# v3.1 pre-release review

The original v3 directory is retained unchanged. v3.1 keeps the same default visual system.

Confirmed by synthetic reproduction in v3:
1. First/last chunk guard missed a middle rewrite followed by append. v3.1 hashes the entire previously committed prefix on append, then parses only the tail; no-change refresh still reuses metadata with zero log I/O. The diagnostic separates bytes parsed from bytes hashed.
2. A newer duplicate with a smaller usage object lost to an older richer record. Revision timestamp now precedes completeness; old missing fields are not merged into a conflicting or newer revision.
3. "Today" included future timestamps. Date and rolling ranges now stop at current time and account for timezone conversion.
4. Email/URL-like model labels could be surfaced as metadata. Labels are sanitized for common secrets, email, URLs, local paths and IPs; this is defense-in-depth, not a guarantee that arbitrary user-controlled labels contain no sensitive content.

Additional hardening: very narrow control hitboxes, compact large numbers, explicit missing source/unstable input state, GUI close cancels pending timers, manual refresh performs a full check, Windows launcher validates interpreter and Tkinter. Synthetic tests cover malformed/oversized records, UTF-8 tail recovery, rotation, revisions, cache and invalid number handling, stale-on-error, and the detected regressions. No raw conversations or credentials in fixtures.

Limits: preserved file metadata can hide same-size malicious changes until periodic/manual full refresh. Concurrent file writes may yield a stale snapshot warning and retry. Model labels do not prove upstream routing or billing, and JSONL remains a local and untrusted source. Symlink tests require OS permission. Other OS and physical multi-monitor DPI behavior are not fully verified. At the time of this code review, public release was pending. The maintainer subsequently selected the MIT license; this review note describes the local audit.
