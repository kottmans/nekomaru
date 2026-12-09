# TESTING.md — Nekomaru

**Purpose:** Required checks, test conventions and the review policy.
**Owner:** Reviewer (policy); Implementer (adds checks a change introduces)
**Last updated:** 2026-12-09
**Update when:** A check, command, gate or review rule changes, or a known gap is found
or closed.

<a id="required-checks"></a>

## 1. Required checks by change type

| Change | Required |
|---|---|
| Documentation only (Markdown, comments) that no build reads | Relative links and anchors resolve; no private data in the diff. No test run. |
| Server code, migrations or server dependencies | Full server suite (§2). New behavior has new tests; security-relevant code has negative tests. |
| A migration | Server suite plus an upgrade of a database at the previous head; before deployment, an upgrade of a restored copy of the production database (Phase 5). |
| Client code, templates or styles | Client image build (§2) and the browser checks in §5 for the affected views. |
| Dockerfiles, compose files, CI | The affected image builds; for CI, a workflow run on the fork. |
| Anything heading for a released image | Full server suite, both image builds and the release gate (§6). |

Report what actually ran, its result and its limits. A check that could not run is
reported as not run, never as passed.

<a id="commands"></a>

## 2. Commands

As upstream CI runs them, from the repository root. Verified results at the baseline are
recorded by [T-002](TASKS.md#t-002).

```bash
# Server test suite (builds the Dockerfile's testing stage; needs no internet at test time)
podman build --target testing -t localhost/nekomaru-server-test ./server
podman run --rm localhost/nekomaru-server-test --color=no \
  --cov-report=term-missing:skip-covered --cov=szurubooru szurubooru/

# Release images
podman build --target release -t localhost/nekomaru-server ./server
podman build -t localhost/nekomaru-client ./client
```

`TEST_NET=1` enables upstream's live-internet tests of the URL downloader
(`podman run -e TEST_NET=1 …`). They depend on third-party sites and are not a required
gate; new download tests must run offline.

**Lint and format.** Upstream configures black (79 columns), isort and flake8 for
`server/`, and prettier and eslint for `client/js/`, in `.pre-commit-config.yaml`,
`server/.flake8`, `client/.prettierrc.yml` and `client/.eslintrc.yml`. Changed code
follows them. Whether that configuration runs as-is is established by T-002.

<a id="test-conventions"></a>

## 3. Test conventions

- Server tests live in `server/szurubooru/tests/`, mirroring the package layout, and use
  the fixtures in `tests/conftest.py`.
- Tests never reach the internet or the production instance. Network behavior is tested
  against local servers, stubs or injected resolvers.
- Fixtures and media are synthetic or freely licensed; no production content.

<a id="mocking"></a>

## 4. Mocking policy

Mock at process boundaries: HTTP responses, DNS resolution, subprocesses (yt-dlp) and the
clock. Do not mock the database; the suite provides a real PostgreSQL per run.

<a id="manual"></a>

## 5. Manual browser checks

For client changes, check the affected views in current Firefox at a narrow (about
375 px) and a wide (1280 px or more) viewport, signed in as a regular user and signed out,
and in light and dark theme where the change touches theming. Interactive changes also get
a keyboard-only pass. Record the views, widths, states and result in the task. The full
browser matrix for NEKO-001 is defined with `docs/WEB_SPEC.md`.

<a id="release-gate"></a>

## 6. Release gate

Defined in Phase 5 with `docs/RELEASE.md`. At minimum: full suite and both image builds on
the release commit, migration rehearsal on a restored production copy, rollback procedure
checked, and the maintainer's approval.

<a id="review-policy"></a>

## 7. Review policy

**When.** An independent formal review is required for: every task that changes behavior,
build, CI or dependencies, before it closes and before it is pushed; the project
definition (T-001); and any change the maintainer asks to have reviewed. Security-relevant
changes (authentication, privileges, outbound requests, file handling) name security as an
explicit review focus.

**Independence.** The Reviewer is a different agent from the one that did the work, in a
fresh session, or the maintainer. The Reviewer inspects the exact base and head commits
against requirements, decisions, architecture, the task's acceptance criteria and this
file, and does not accept the implementer's explanation as evidence.

**Review request.** The implementer's request states: task ID and acceptance criteria;
exact base and head commits; the original problem and root cause if established; summary
of changes and files; decisions made; tests added; checks run with actual results; known
limitations; security, compatibility and deployment implications; and areas to examine
closely. The request itself is transient and is not committed.

**Severity**, by consequence if shipped:

- **Critical** — irreversible harm: data loss or corruption, a breached security or
  privacy boundary, exposed credentials, a licence violation, or silently wrong results.
- **High** — functionality the task exists to deliver is broken; a requirement or
  acceptance criterion is not met; an architecture invariant is violated.
- **Medium** — a correctness or robustness gap with a narrow trigger or a workaround,
  including a check that does not check what it claims to.
- **Low** — quality, clarity, maintainability, or test strength where behavior is correct.
- **Note** — context requesting no change.

**Blocking.** Critical always blocks and cannot be accepted as risk by an agent. High
blocks; downgrading needs a stated reason and the maintainer's approval. Medium blocks when
it violates an acceptance criterion, required check, architecture invariant, security
boundary, data-integrity rule or observable correctness. Low and Note do not block.

**Verdicts:** Approved · Approved with follow-ups (only when scheduled work survives the
task-creation threshold) · Changes requested · Blocked (needs a maintainer decision).

**Finding status:** Open · Resolved · Accepted Risk (maintainer only; never Critical) ·
Won't Fix (maintainer only for a valid finding; never Critical) · Superseded.

**Convergence.** One initial comprehensive review and one focused re-review of the
corrections. If only Medium-or-lower blocking findings remain after that, stop and ask the
maintainer to authorize another pass, accept the risk, change scope or schedule a
follow-up. Critical and High findings continue through focused correction and
re-verification until resolved or decided by the maintainer.

**Task-creation threshold.** A finding becomes a new task only when it is independently
actionable, worth scheduling, and has clear acceptance criteria and priority. Otherwise it
is fixed within the task, folded into existing work, recorded as a Note, or given an
explicit maintainer disposition.

**Records.** One file per reviewed task at `docs/project/reviews/T-###.md`, created at the
first review and holding every round, with stable finding IDs. `docs/project/REVIEWS.md`
indexes them and is created with the first record. Each round names the actual reviewer
and mode, the exact base and head, the verdict, findings, checks run and limits. Human
acceptance is recorded separately and only when it occurred.

<a id="evidence-formatting"></a>

## 8. Captured evidence

Captured command output and transcripts use plain `text` fences and are never reformatted.
No Markdown formatter is configured. Upstream's pre-commit hooks are not run on files that
contain captured evidence.

<a id="known-gaps"></a>

## 9. Known gaps

- The client has no automated tests.
- The URL downloader has no offline tests at the baseline (ARCHITECTURE §9).
- `.pre-commit-config.yaml` pins old tool versions (black for Python 3.9); whether it runs
  is unverified until T-002.
- No CI runs on the fork until T-005.
