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
| Server-side downloads (`func/fetch.py`, `func/net.py`, `func/video_downloader.py`) | Full server suite with the network disabled, run under rootless podman so the real-sandbox tests in `test_video_downloader.py` run; they skip where bubblewrap cannot create namespaces (as under Docker's default seccomp profile, so CI skips them). Then the T-006 cases in the development instance, where `videoDownloader` in `GET /api/info` must be `true`. |
| A migration | Server suite on the image's PostgreSQL and on PostgreSQL 19 (§2), plus an upgrade of a database at the previous head; before deployment, an upgrade of a restored copy of the production database (Phase 5). |
| Client code, templates or styles | Client image build (§2) and the browser checks in §5 for the affected views. |
| Dockerfiles, compose files, CI | The affected image builds; for CI, a workflow run on the fork. |
| Operations tools (`ops/`) | The tool's tests pass with the server image and no network (`podman run --rm --network none --user 0 -v "$PWD/ops:/ops:ro" --entrypoint python3 <server image> -m unittest discover -s /ops`); each procedure that uses the tool is rehearsed end to end in the development instance, including its refusal paths and its rollback, with the results recorded in `docs/OPERATIONS.md`; the tool and tests pass black, isort and flake8 at 79 columns. |
| Development instance tooling (`dev/`) | `dev/nekomaru-dev reset --yes`, then `init`, `up`, `seed` and `smoke` all succeed; changes to its safeguards are exercised with a negative case; `dev/nekomaru-dev` passes black, isort and flake8 at 79 columns. |
| Anything heading for a released image | Full server suite, both image builds and the release gate (§6). |

Report what actually ran, its result and its limits. A check that could not run is
reported as not run, never as passed.

<a id="commands"></a>

## 2. Commands

From the repository root. Verified results at the baseline are recorded with
[T-002](COMPLETED_TASKS.md#t-002). Continuous integration
(`.github/workflows/run-unit-tests.yml`) runs the server suite, the operations tool's
tests, the client image build and the tooling lint below on every push to `main` and every
pull request (ARCHITECTURE §8).

```bash
# Server test suite (builds the Dockerfile's testing stage; needs no internet at test time)
podman build --target testing -t localhost/nekomaru-server-test ./server
podman run --rm localhost/nekomaru-server-test --color=no \
  --cov-report=term-missing:skip-covered --cov=szurubooru szurubooru/

# The same suite against PostgreSQL 19, the version production moves to (T-012). The
# suite creates a database of its own on that server and drops it afterwards.
podman pod create --name nk-pg19-test --network none
password="$(openssl rand -hex 16)"
podman run -d --pod nk-pg19-test --name nk-pg19-db -e POSTGRES_PASSWORD="$password" \
  docker.io/library/postgres:19.0-alpine3.25
podman exec nk-pg19-db pg_isready -h 127.0.0.1 -U postgres   # repeat until ready
podman run --rm --pod nk-pg19-test \
  -e NEKOMARU_TEST_POSTGRES="postgresql://postgres:$password@127.0.0.1:5432/postgres" \
  localhost/nekomaru-server-test --color=no szurubooru/
podman pod rm -f nk-pg19-test

# Release images
podman build --target release -t localhost/nekomaru-server ./server
podman build -t localhost/nekomaru-client ./client

# Workflows, including the release workflow (OPS-002): actionlint 1.7.12
podman run --rm --network none -v "$PWD:/repo:ro,Z" -w /repo \
  docker.io/rhysd/actionlint:1.7.12 -color=false
```

**Reproducible images (T-040).** Two builds of the same commit, each with `--no-cache`,
install the same Python and Alpine packages, and, given the same `BUILD_DATE`, the same
client files. Compare the server's packages with
`python3 -c 'import importlib.metadata as m; …'` and `apk info -v`, and the client's
files with `sha256sum` over `/var/www`, in a container of each image.

The test image's own PostgreSQL is the one Alpine packages (17 in the image's Alpine
release). CI runs the suite on both, and so do local checks of a migration or of SQL the
server sends (T-012).

```bash
# Development instance smoke test (see DEVELOPMENT)
dev/nekomaru-dev up && dev/nekomaru-dev seed && dev/nekomaru-dev smoke
```

`TEST_NET=1` enables upstream's live-internet tests of the URL downloader
(`podman run -e TEST_NET=1 …`). They depend on third-party sites and are not a required
gate; new download tests must run offline.

**Lint and format.** Upstream configures black (79 columns), isort and flake8 for
`server/`, and prettier and eslint for `client/js/`, in `.pre-commit-config.yaml`,
`server/.flake8`, `client/.prettierrc.yml` and `client/.eslintrc.yml`. That pre-commit
configuration does not run as written (its black hook requires Python 3.9), so the tools
run at upstream's pinned versions in throwaway containers, mounting the tree read-only:

```bash
# Server: black 23.1.0, isort 5.12.0, flake8 6.0.0 with flake8-print
podman run --rm --security-opt label=disable -v "$PWD:/src:ro" -w /src \
  docker.io/library/python:3.11-slim sh -c \
  'pip install -q "black==23.1.0" "isort==5.12.0" "flake8==6.0.0" flake8-print;
   (cd server && black --check . ; isort --check-only . --skip szurubooru/migrations/env.py);
   flake8 --config=server/.flake8 server/szurubooru'

# Client: prettier 2.7.1, eslint 8.33.0 with eslint-config-prettier
podman run --rm --security-opt label=disable -v "$PWD/client:/src:ro" \
  docker.io/library/node:lts sh -c \
  'mkdir /w && cd /w && npm init -y >/dev/null &&
   npm i -s --no-audit --no-fund prettier@2.7.1 eslint@8.33.0 eslint-config-prettier &&
   cp -r /src/js /src/.eslintrc.yml /src/.prettierrc.yml . &&
   npx prettier --check "js/**/*.js"; npx eslint js'
```

Upstream's tree does not pass all of these (results in
[T-002](COMPLETED_TASKS.md#t-002)). **Rule:** every file a task changes passes these tools;
a file that already failed at the baseline must not gain new violations, and is not
reformatted wholesale, because that would make upstream merges noisy.

<a id="test-conventions"></a>

## 3. Test conventions

- Server tests live in `server/szurubooru/tests/`, mirroring the package layout, and use
  the fixtures in `tests/conftest.py`.
- Tests never reach the internet or the production instance. Network behavior is tested
  against local servers, stubs or injected resolvers. The one exception is the
  development instance's smoke test, whose URL upload downloads a pinned public file from
  GitHub (§9).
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
- Upstream's `.pre-commit-config.yaml` does not run as written (black hook requires Python
  3.9); the tools run individually as in §2.
- At the baseline, upstream's own tree fails some checks: black would reformat 14 server
  files, isort flags 2, prettier flags 13 client files, and one file has trailing
  whitespace. flake8 and eslint report nothing. These files are left as upstream has them.
- Builds are not reproducible: the server image installs the latest yt-dlp, and the client
  builds with the floating `node:lts` image. An image built on 2026-12-09 from the
  baseline commit contained yt-dlp 2026.12.06, while the production image built from the
  same commit contains 2026.10.26. Pinning is Phase 5 work (NFR-004).
- `npm install` in the client build reports 67 known vulnerabilities in the build
  toolchain (1 low, 15 moderate, 19 high, 32 critical); they are build-time dependencies,
  not code served to browsers.
- The smoke test's URL upload fetches a small file from GitHub, so it needs internet
  access and fails if that host is unreachable.
