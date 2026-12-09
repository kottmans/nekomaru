# COMPLETED_TASKS.md — Nekomaru

**Purpose:** Completed and cancelled tasks, with their outcome and evidence.
**Owner:** Planner; Implementer and Researcher for their own tasks
**Last updated:** 2026-12-09
**Update when:** A task closes or reopens, or a closed record needs a dated correction.

Historical record. Unfinished work is in [TASKS](TASKS.md). Each entry keeps its task ID and
heading; dated closure and correction sections follow the original entry.

---

<a id="t-001"></a>

## T-001 — Adopt the documentation convention and record the fork baseline

**Status:** Complete
**Completed:** 2026-12-09
**Owner:** Planner
**Phase:** 0
**Relevant context:** DOC-001, DEC-001 to DEC-004
**Review base:** `main@2c4686b8`
**Review record:** [reviews/T-001.md](reviews/T-001.md) — round 1 (head `91e9afbb`):
Changes requested; round 2 (head `309e776f`): Blocked on F002 pending a maintainer
decision. On 2026-12-09 the maintainer authorized a third focused pass after F002 is
corrected.
**Risk:** Low — documentation only; no code, build or behavior change
**Required checks:** relative links and anchors resolve; no production details or secrets
in the diff

### Scope

Create AGENTS, README, SECURITY, `docs/UPSTREAM.md` and the `docs/project/` set; record
the adoption, fork and baseline decisions; ignore handoff files.

### Acceptance criteria

- A fresh session can find the purpose, current phase, next task, canonical sources,
  role boundaries, required checks and Git rules from the repository alone.
- No upstream-owned file other than `README.md` and `.gitignore` changes.
- The diff contains no hostname, domain, address, path, email or credential belonging to
  the production deployment.
- An independent review of the project definition records no open blocking finding.

### Out of scope

Code, build or CI changes; running anything against production.

### Closure — 2026-12-09

**Outcome:** The documentation set, adoption record (DOC-001) and fork decisions (DEC-001
to DEC-004) are in place, with baseline privacy boundaries added during review.

**Reviewed range:** `2c4686b8..094c929f`. Independent review by Codex in fresh sessions,
three rounds, recorded in [reviews/T-001.md](reviews/T-001.md):

| Round | Head | Verdict |
|---|---|---|
| 1 | `91e9afbb` | Changes requested (F001, F002 blocking; F003, F004 Low) |
| 2 | `309e776f` | Blocked on F002 pending a maintainer decision; F001, F003, F004 resolved |
| 3 | `094c929f` | Approved; F002 resolved; F005 (Low) opened |

The maintainer authorized round 3 on 2026-12-09. Human acceptance of the approved head
has not been recorded.

**F005 disposition:** a non-blocking wording correction (token expiry "issued without an
expiration"; Gravatar transfer conditioned on the browser loading the avatar), applied in
this closure commit as completion synchronization in SECURITY.md, ARCHITECTURE §5a and
REQUIREMENTS §3. The commit after the approved head contains only that wording, this
record and coordination updates; reviewer verification of F005 is pending and may ride the
next review that covers these files.

**Checks:** relative links and anchors resolved at every round; whitespace and private-data
checks passed. No runtime checks apply to this documentation-only task.

**Limits carried forward:** account deletion on a database built by the migrations is
unverified (ARCHITECTURE §5a); the privacy decisions in REQUIREMENTS §3 remain the
maintainer's, due before the first Nekomaru deployment.

---

<a id="t-002"></a>

## T-002 — Record the unmodified baseline build and test results

**Status:** Complete
**Completed:** 2026-12-09
**Owner:** Implementer
**Phase:** 0
**Depends on:** T-001 committed
**Relevant context:** ARCHITECTURE §8–§9; TESTING §2
**Risk:** Low — no source change
**Required checks:** the commands below, run on the baseline tree

### Scope

Run, on `2c4686b8` and without modification: the server test suite as upstream CI runs it;
the server `release` image build; the client image build; upstream's lint configuration
where it can run. Record commands, tool versions, results, skipped and failing checks.

### Acceptance criteria

- TESTING records the verified commands and the baseline results, including skipped
  tests and their reason.
- Every failure or tool problem is recorded as a known gap, not fixed in passing.
- STATUS records the baseline state.

### Out of scope

Fixing failures; upgrading tools or dependencies.

### Closure — 2026-12-09

**Outcome:** The unmodified baseline builds and its server suite passes; upstream's lint
configuration does not run as written, and upstream's tree has existing lint findings.
Commands are in [TESTING §2](TESTING.md#commands) and the gaps in
[TESTING §9](TESTING.md#known-gaps).

**Environment:** development workstation, Fedora with rootless podman 5.8.9. Tree:
`server/` and `client/` identical to `2c4686b8` (later commits change documentation only).

```text
Server suite (testing stage, 2026-12-09, about 2 min 21 s):
  1257 passed, 10 skipped, 1 xfailed, 739 warnings; coverage 93 %
  skipped: the TEST_NET-gated live-network tests in tests/func/test_net.py
  xfailed: avif-avis format unsupported by pillow-heif >= 1.3.0 (tests/func/test_posts.py)
  warnings: 34 DeprecationWarning, 9 SAWarning (by category, deduplicated)
Server release image: built, 692 MB
  python 3.12.16, alpine 3.22.8, sqlalchemy 2.0.40, alembic 1.20.1,
  pillow 11.2.1, ffmpeg 6.1.2, yt-dlp 2026.12.06 (unpinned)
Client image: built, 76.5 MB; builder node:lts resolved to 26.14.0; nginx 1.31.10
  npm install: 67 vulnerabilities (1 low, 15 moderate, 19 high, 32 critical)
Image builds warn that DOCKER_REPO, BUILD_DATE and SOURCE_COMMIT build args are unset
  (they only fill image labels).
Upstream .pre-commit-config.yaml (pre-commit 4.7.0): fails before running hooks:
  black hook requires python3.9
Individual hooks, generic: trailing-whitespace fails on client/css/post-upload.styl;
  end-of-file-fixer, check-yaml, mixed-line-ending, remove-tabs pass
black 23.1.0: 14 files would be reformatted, 179 unchanged
isort 5.12.0: 2 files (szurubooru/func/images.py, szurubooru/func/image_hash.py)
flake8 6.0.0 + flake8-print: 0 findings
prettier 2.7.1: 13 files in client/js flagged
eslint 8.33.0 (extends prettier): 0 problems
```

**Review:** none required; the task changed documentation only (TESTING §7).

**Not fixed, by scope:** every failure above is recorded as a known gap; no code or tool was
changed.
