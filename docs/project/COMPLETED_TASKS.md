# COMPLETED_TASKS.md — Nekomaru

**Purpose:** Completed and cancelled tasks, with their outcome and evidence.
**Owner:** Planner; Implementer and Researcher for their own tasks
**Last updated:** 2026-12-14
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

---

<a id="t-003"></a>

## T-003 — Isolated development instance

**Status:** Complete
**Completed:** 2026-12-09
**Owner:** Implementer
**Phase:** 0
**Depends on:** T-002
**Relevant context:** REQ-010, REQ-011; ARCHITECTURE §3, §8; AGENTS §7 (Production
instance); OPS-001
**Review base:** `main@ac1df3f2`
**Review record:** [reviews/T-003.md](reviews/T-003.md) — round 1 (head `2e476646`):
Changes requested (F001 Critical, F002 High, F003 to F006 Medium, F007 Low); round 2
(head `98c49285`): Changes requested (F004, F007 resolved; F001, F002 open; F008 High
new; F003, F005, F006 Medium open); round 3 (head `dbb1c1f5`, maintainer-authorized for
the Medium findings): Changes requested (F002, F003, F005 resolved; F001, F008 open;
F006 Medium open); round 4 (head `3dd1082f`, maintainer-authorized for F006): Blocked on
F006 (F001, F008 resolved); the maintainer authorized a fifth pass, the last
**Risk:** Medium — must not be reachable from the network or touch production data
**Required checks:** instance smoke test; `ss -tlnp` shows only loopback bindings

### Scope

A development instance for rootless podman on Fedora with SELinux enforcing:
loopback-only port, PostgreSQL 11 to match production, named volumes, a generated secret,
and a development `config.yaml` template carrying the production privilege policy as
stated in the project brief (not copied from production). A seed command creates an
administrator and a regular user and uploads synthetic images; a smoke command checks the
instance. `docs/DEVELOPMENT.md` documents setup and teardown.

**Scope change, 2026-12-09:** the first definition called for an override of upstream's
`docker-compose.dev.yml`. The implementation uses locally built release images instead,
for the reasons in OPS-001 (proposed); upstream's compose files are unchanged. During the
round 2 corrections the tool's own `dev/compose.yml` was replaced by direct podman calls
(OPS-001 amendment).

### Acceptance criteria

- The instance starts from a clean checkout with documented commands and its own
  database and media volume.
- Ports are bound to 127.0.0.1 only.
- Signed-out access is refused for posts, tags, pools, comments and users, as in
  production.
- A recorded smoke test covers sign-in, browsing, file upload, direct media URL upload,
  and rejection of an exact duplicate.
- No generated secret, password or token is committed.

### Out of scope

Production data; upstream compose files themselves.

### Implementation evidence (implementer, 2026-12-09)

Files: `dev/compose.yml`, `dev/config.yaml.template`, `dev/nekomaru-dev`, `.gitignore`
(`/dev/local/`), `docs/DEVELOPMENT.md`. From empty volumes, `init`, `up`, `seed` and
`smoke` succeeded; `smoke` passed 15 of 15 checks twice in a row, including signed-out
refusal for posts, tags, pools, comments and users, and the port listening only on
`127.0.0.1:8180`. `reset` refuses without `--yes`. `dev/nekomaru-dev` passes black, isort
and flake8 at 79 columns. Problems found and handled while building it are listed in
DEVELOPMENT, Known problems.

### Corrections for review round 1 (implementer, 2026-12-09)

Each blocking finding was reproduced or confirmed in source before correcting it.

- **F001:** one project per checkout (`nekomaru-dev-<hash of the dev/ path>`), passed to
  podman-compose with `-p`; `COMPOSE_*` and remote-engine variables removed from child
  processes; every podman call forced local with `--remote=false`, including
  podman-compose's through `dev/podman-local` (its `--podman-args` are placed after the
  subcommand, where podman rejects them). Containers are verified by their compose labels
  for this checkout before any action; `reset` deletes only `<project>_data` and
  `<project>_sql` after checking their labels, driver, options and mountpoint; the
  ownership change requires the server's `/data` mount to be that volume.
  Checked: `reset --yes` with `COMPOSE_PROJECT_NAME` set to a decoy project deleted only
  this project's two volumes and kept the decoy volume; a decoy container claiming this
  project from another path made `reset` refuse before deleting anything; a same-named
  volume with foreign labels was refused; `CONTAINER_HOST` pointing to a remote address
  was ignored.
- **F002:** redirects are refused; the port must be an integer from 1024 to 65535; seed
  and smoke first verify that this checkout's client publishes `127.0.0.1:<port>` and that
  the API reports this instance's name. Checked: a redirect to another address made the
  helper stop; a tampered port value and an absent stack were refused before any request.
- **F003:** `dev/local` must be a real directory owned by the user with mode 0700, or every
  command refuses; files are created exclusively with their final modes and without
  following links; `init --port` sets the port on first use. Checked: mode 0755 and a
  symlinked directory refused; fresh modes 0700, 0644 (config.yaml) and 0600.
- **F004:** `up` recreates all containers and verifies that server and client run the
  images just built. Checked: a source-only change produced a new server image that the
  running container used, with the seeded posts kept; removing it reverted the image.
- **F005:** the database health check probes TCP (`pg_isready -h 127.0.0.1`); `up` waits a
  bounded time for each service and fails with a pointer to the logs. Checked: from empty
  volumes the server started with zero restarts.
- **F006:** smoke images are random 48x48 PNGs, distinct from the 64x64 seed images and
  earlier runs; every created post, including an unexpectedly accepted duplicate, is
  deleted in a `finally` block; a leftover URL fixture is deleted first. Checked: an
  injected failure after the first upload still deleted that post; a planted leftover
  fixture was removed and the run passed.
- **F007:** DEVELOPMENT states that authentication uses HTTP Basic and that the URL
  upload is the only check leaving the workstation; TESTING §3 names that exception.

Fresh gate after the corrections: `reset --yes`, `init`, `up`, `seed`, `smoke` from empty
volumes, 15 of 15 passing. `dev/nekomaru-dev` passes black, isort and flake8 at 79
columns.

### Corrections for review round 2 (implementer, 2026-12-09)

`dev/compose.yml` and `dev/podman-local` are removed; `dev/nekomaru-dev` builds the images
and runs the network, volumes and containers with podman directly (OPS-001 amendment).
The containers, volumes and network it previously created under compose were removed
after their labels were checked.

- **F001:** every expected container, volume and network name is checked whether or not
  it carries labels; a container labelled for the project under another name is refused;
  this happens before anything is built, started, stopped, mounted or removed, and again
  before use. Removals use verified IDs. `reset` proves both volumes before deleting
  either. Checked in a scratch copy with its own project: an unlabelled container named
  `<project>-sql` stopped `up`, `down` and `reset`; a stray labelled container stopped
  `reset`; an unlabelled volume named `<project>-database` stopped `up` and `reset`; with
  the first volume owned and the second foreign, `reset` deleted neither. Nothing was
  created or removed in any of these cases.
- **F002:** `verify_target` fixes the client container ID and port once; every request
  uses that origin, and every request with credentials first rechecks that container's
  labels, state and exact `127.0.0.1:<port>` mapping, stopping if they changed. One command
  runs at a time (`flock` on `dev/local/.lock`). Checked: `up` and `reset` started during
  a smoke run were refused while the smoke run passed; a recheck against another port,
  and against an unknown container ID, stopped.
- **F003:** every generated file must be a regular file owned by the user with its exact
  mode before it is kept by `init` or used by any command. Checked: a symlinked `db.env`
  stopped `init` and `up`; `config.yaml` with mode 0600 stopped `init`; a symlinked
  `settings.json` stopped `seed`.
- **F005:** compose's unbounded waits are gone; `up` starts each container itself, waits
  at most 120 s for the database and 300 s for the server, and stops at once when a
  container has exited. Checked: a never-healthy container stopped the wait after 8 s
  with an 8 s limit; an exited container stopped it after 0.1 s.
- **F006:** each cleanup deletion runs in its own `try`, so one failure does not prevent
  the rest or the summary. Checked: with the first deletion raising, the second post was
  still deleted and the summary printed; the leftover was then deleted by hand.
- **F008:** every smoke post carries the source `nekomaru-dev smoke run <id>`; a conflicting
  URL-fixture post is deleted only when it carries that marker. Checked: an ordinary post
  uploaded from the fixture URL was left untouched and the URL check failed naming it; a
  post with the marker was deleted and the run passed.
- Found while testing: on an empty named volume, every container that mounts it takes
  ownership. The server mounts the media volume with `:U` and creates `/data/posts`
  before the client mounts it read-only with `nocopy`.

Final gate: `reset --yes`, `init`, `up` (server restart count 0), `seed`, `smoke` 15 of 15;
then `down`, `up`, `seed` (6 already present), `smoke` 15 of 15. `dev/nekomaru-dev` passes
black, isort and flake8 at 79 columns.

### Corrections for review round 3 (implementer, 2026-12-09)

- **F001:** `exists()` treats only podman's exit 1 as absent and stops on any other exit
  status. `require_shared()` requires the network and both volumes to be present and
  proved this checkout's; `up` runs it with a fresh preflight immediately before starting
  each of the three containers, including after the database wait. DEVELOPMENT documents
  that volumes are removed by name and that the lock coordinates only this tool.
  Checked: a stand-in podman returning exit 125 for one volume lookup stopped `status`
  and `reset`; `require_shared()` refused a missing volume and a missing network; an
  unlabelled container with an expected name still stopped `up`.
- **F006:** request-path refusals (target recheck, redirect) raise `Refusal` instead of
  exiting. `cleanup()` records each deletion, continues after an ordinary failure, stops
  sending requests after a refusal or exit, marks the rest as not attempted, and always
  reports the remaining post IDs before the summary. Checked: with the first deletion
  refused, the second was not attempted, the summary printed and named both remaining
  posts, which were then deleted by hand.
- **F008:** smoke never deletes a post it did not create in the current run; a fixture
  conflict fails the URL check with instructions. The source label remains, described as
  not used for deletion. Checked: an ordinary fixture post and one carrying the smoke label
  were both left untouched, each with the URL check failing and naming the post; both were
  then deleted by hand.

Gate: `reset --yes`, `init`, `up` (server restart count 0, media owned by the server
user), `seed`, `smoke` 15 of 15. `dev/nekomaru-dev` passes black, isort and flake8 at 79
columns.

### Correction for review round 4 (implementer, 2026-12-09)

- **F006:** a refusal, exit or interrupt during the smoke checks now sets the stop reason
  that `cleanup()` starts with, so no request is sent after it and every tracked post is
  reported as not attempted and remaining. After an ordinary error the target is still
  verified and cleanup proceeds. Checked with temporary copies of the tool that flag any
  HTTP request after the injected stop: a refusal and an interrupt after the first upload
  sent no further request and reported the post as remaining (deleted by hand
  afterwards); an ordinary error after the first upload still deleted the post.

Gate: `reset --yes`, `init`, `up` (server restart count 0), `seed`, `smoke` 15 of 15.
`dev/nekomaru-dev` passes black, isort and flake8 at 79 columns. Awaiting the final focused
review.

### Closure — 2026-12-09

**Outcome:** `dev/nekomaru-dev` runs an isolated instance of this checkout with locally
built release images, PostgreSQL 11 and its own volumes, published on loopback only. It
proves ownership of every resource before acting, uses only the local rootless podman
engine, and its smoke test checks access control, uploads, duplicates and URL import and
removes only the posts it created. Design: [OPS-001](DECISIONS.md#ops-001), accepted by
the maintainer.

**Reviewed range:** `ac1df3f2..6469f653`; approved implementation head `6469f653`.
Independent review by Codex in fresh sessions, five rounds, recorded in
[reviews/T-003.md](reviews/T-003.md):

| Round | Head | Verdict |
|---|---|---|
| 1 | `2e476646` | Changes requested: F001 Critical, F002 High, F003 to F006 Medium, F007 Low |
| 2 | `98c49285` | Changes requested: F004, F007 resolved; F008 High opened |
| 3 | `dbb1c1f5` | Changes requested: F002, F003, F005 resolved |
| 4 | `3dd1082f` | Blocked on F006: F001, F008 resolved |
| 5 | `6469f653` | Approved: F006 resolved |

The maintainer authorized rounds 3 to 5 for the Medium findings under TESTING §7, round 5
as the last. Human acceptance of the approved head has not been recorded. Commits after
the approved head contain only review records, the OPS-001 acceptance and this closure.

**Checks:** the implementer's gates and negative cases are recorded above for each round;
the reviewer ran the live smoke test in round 5 (15 of 15, post count unchanged).

**Limits carried forward:** no live reload (OPS-001); the smoke test authenticates with
HTTP Basic only and its URL check needs internet access; the command lock coordinates
only this tool, not other podman users; podman removes volumes by name.

---

<a id="t-004"></a>

## T-004 — Triage upstream issues and pull requests at the baseline

**Status:** Complete
**Completed:** 2026-12-09
**Owner:** Researcher
**Phase:** 0
**Relevant context:** DEC-004; `docs/UPSTREAM.md`
**Risk:** Low — documentation; proposals only

### Scope

Read every open issue and pull request in `rr-/szurubooru` as of the baseline, check each
claimed defect against `2c4686b8`, and record a disposition in the register. Propose tasks
for entries that meet the task-creation threshold.

### Acceptance criteria

- Every open issue (149) and pull request (51) at the baseline has a register entry with
  a disposition and, where it affects this deployment, a one-line reason.
- Claims marked "fixed at baseline" or "not applicable" cite the evidence.
- Proposed tasks are listed for the maintainer's decision; none is created without it.

### Closure — 2026-12-09

**Outcome:** All 149 open issues and 51 open pull requests at the baseline have a register
entry in [UPSTREAM](../UPSTREAM.md#register), with a disposition and the evidence or reason
for it. The triage produced three tasks (T-010 to T-012), seven
[configuration checks](../UPSTREAM.md#configuration-checks) for the maintainer and a
grouping of the 108 feature requests as candidates. It also corrected `SECURITY.md` and
ARCHITECTURE §6: the URL-fetch weakness is described per route and privilege, with two
places that keep fetched bytes unchecked (temporary uploads and custom thumbnails);
password reset is three separate risks; and failed webhook calls log their URL.

**Reviewed range:** `508e2a6e..95a58bab`. Independent review by Codex in fresh sessions,
three rounds, recorded in [reviews/T-004.md](reviews/T-004.md):

| Round | Head | Verdict |
|---|---|---|
| 1 | `c350f6a9` | Changes requested: F001 High, F002 to F005 Medium |
| 2 | `b397e44b` | Changes requested: F001, F002, F004, F005 resolved; F003 open |
| 3 | `2522f62b` | Blocked, needs a maintainer decision: F003 open (custom thumbnails) |

The maintainer authorized round 3 under TESTING §7 as the last pass.

**F003 disposition:** correction `95a58bab`, made after the final pass, records custom
thumbnails as the second unchecked path and describes what each fetching handler does
with fetched data. On 2026-12-09 the maintainer delegated pending decisions to the
Planner's recommendation; under that delegation the correction was accepted without a
further independent review. Confirming each handler's behavior by running it is routed to
T-006, which exercises the download path in the development instance.

**Tasks chosen:** P-1 became T-010, P-2 became T-011 and P-3 became T-012, chosen under the
same delegation. This is the maintainer's choice that the Phase 0 exit criteria require.

**Checks:** relative links, `git diff --check` and a private-data scan on every round. The
reviewer matched all 200 IDs against GitHub's open items and reproduced the bundle search
behind PR #610's disposition.

**Limits carried forward:** the triage read code and did not run it; the configuration
checks are unanswered; the access proxy's route coverage is unverified; each fetching
handler's behavior is to be confirmed in T-006.

---

<a id="t-013"></a>

## T-013 — Rehearse and document rotating the server secret

**Status:** Complete
**Completed:** 2026-12-09
**Owner:** Implementer; the maintainer performs every production step
**Phase:** 5 (operations), brought forward under the maintainer's delegation of
2026-12-09
**Depends on:** T-003 (development instance)
**Relevant context:** `SECURITY.md` (media names, password hashes and reset tokens derive
from the secret); PR #580; [configuration checks](../UPSTREAM.md#configuration-checks)
**Risk:** Medium — the procedure renames every media file and invalidates every password

### Scope

Provide a rotation tool (`ops/secret-rotation.py`) with tests that plans every rename,
refuses on conflicts, moves files without ever replacing one and verifies the result
against the database, because `szuru-admin --reset-filenames` can overwrite files.
Rehearse the rotation and its rollback in the development instance with the API stopped
and the instance closed, record the procedure in `docs/OPERATIONS.md`, and correct
`SECURITY.md`, which said no code renames the stored files.

### Acceptance criteria

- The rehearsal shows media served under the new names, the old names returning 404,
  login tokens surviving, and password sign-in restored by an administrator reset.
- The tool refuses a planted rename conflict without renaming anything, and its tests
  show that a target appearing during the run is never replaced.
- The rollback is rehearsed and restores the original names and bytes.
- `docs/OPERATIONS.md` and the tool's output contain no production values.

### Closure — 2026-12-09

**Outcome:** a rotation tool, `ops/secret-rotation.py`, with 23 tests, and a rehearsed
procedure in [OPERATIONS](../OPERATIONS.md#rotate-secret). The tool plans every rename,
refuses conflicts, moves files without ever replacing one, verifies every post against
the database, checks readiness strictly and never prints a secret. The procedure closes
the instance and stops the server and the database for the backup and the rename, proves
that closure before any restore, reconciles names after a restore, and returns the
restart policies at the end. `SECURITY.md` no longer says that no code renames the stored
files. The production rotation is the maintainer's step and has not been run.

**Reviewed range:** `2900c30f..322e2651`. Independent review by Codex in fresh sessions,
eight rounds, recorded in [reviews/T-013.md](reviews/T-013.md):

| Round | Head | Verdict |
|---|---|---|
| 1 | `0eeb40b6` | Changes requested: F001 Critical, F002 High, F003 and F004 Medium |
| 2 | `6bd7e3f2` | Changes requested: F004 resolved; F005 High opened |
| 3 | `c8b86fc1` | Changes requested: F001, F002, F003, F005 open |
| 4 | `8ae3174a` | Changes requested: F005 resolved |
| 5 | `fd357949` | Changes requested: F001 and F003 resolved; F002 open |
| 6 | `498f27de` | Changes requested: F002 open (database write proof) |
| 7 | `958d9ae4` | Changes requested: F002 open (parent mounts, external storage) |
| 8 | `c7bb8e78` | Changes requested: F002 open (fail-closed checks, nested mounts) |

Rounds continued without separate authorization while a Critical or High finding was
open (TESTING §7).

**F002 disposition:** commit `322e2651`, made after round 8, makes the overlap check fail
closed and adds the database layout gate; both were rehearsed, including failure
injection and negative controls. Under the maintainer's delegation of pending decisions
(2026-12-09), the Planner closed the task without a ninth review: since round 3 each round
found a narrower case in the restore path, a fallback that a closure proof now guards. The
correction has not been independently re-reviewed, and the remaining limits are listed in
[OPERATIONS](../OPERATIONS.md#known-limits).

**Checks:** 23 tool tests with the server image and no network; black 23.1.0, isort
5.12.0 and flake8 6.0.0 at 79 columns; relative links, `git diff --check` and a
private-data scan on every round. Rehearsals on the development instance, recorded with
the procedure: two full operations, closure, recovery-point restorability, overlap and
check failures.

**Limits carried forward:** see [Known limits](../OPERATIONS.md#known-limits); the
production rotation has not been run.

---

<a id="t-005"></a>

## T-005 — Replace upstream CI workflows and enable Actions

**Status:** Complete
**Completed:** 2026-12-10
**Owner:** Implementer
**Phase:** 0
**Depends on:** T-002
**Relevant context:** ARCHITECTURE §8; DEC-001
**Risk:** Medium — a wrong workflow could publish or leak secrets
**Required checks:** workflow syntax check; one successful run on the fork after enabling

### Scope

Keep the unit-test workflow, updated as needed. Remove the Docker Hub publishing workflow
(image publishing is designed in Phase 5). Enable Actions on the fork only after the
change is pushed with the maintainer's approval.

### Acceptance criteria

- No workflow can push images or use upstream's registry.
- The server test workflow passes on the fork.

### Closure — 2026-12-10

**Outcome:** upstream's Docker Hub publishing workflow is removed and
`.github/workflows/run-unit-tests.yml` tests and builds only: the server suite in the
`testing` image without network, the operations tool's tests in the server image without
network, the client image build, and lint of Nekomaru's Python tooling. It has read-only
repository access, uses no secrets and pins actions to commit hashes. Actions is enabled on
the fork with only GitHub-owned actions allowed and commit pinning required; the default
workflow token is read-only and cannot approve pull requests.

**Reviewed range:** `82373e01..d0d2025a`. Independent review by Codex in a fresh session,
one round, approved at `d0d2025a` ([reviews/T-005.md](reviews/T-005.md)).

**First run on the fork:**
[run 48443707420](https://github.com/kottmans/nekomaru/actions/runs/48443707420), manual
dispatch on `d06bd78a`, all four jobs successful: server suite 1257 passed, 10 skipped,
1 xfailed in 1 minute 40 seconds; operations tool tests 23 passed; client image built;
lint passed.

**Limits carried forward:** the lint job uses the floating `python:3.11-slim` image with
pinned tool versions; the client build still uses the floating `node:lts` image and
installs an unpinned yt-dlp in the server image, both Phase 5 pinning work (NFR-004).

---

<a id="t-007"></a>

## T-007 — Design the source-aware resolver and fetch protections

**Status:** Complete
**Completed:** 2026-12-09
**Owner:** Planner
**Phase:** 1
**Depends on:** T-006
**Relevant context:** REQ-020 to REQ-032; ARCHITECTURE §6, §10; upstream issue #674
(a `Referer` equal to the URL makes some hosts answer with HTML). Each site's own API
documentation, read on 2026-12-10: yande.re runs Moebooru's API ("mostly compatible with
Danbooru API"; login optional); Gelbooru's API looks a post up by ID with JSON output, and
"occasionally" requires an account's API key and user ID; Zerochan's read-only API serves
`/<id>?json`, requires a User-Agent naming the project and a Zerochan username, and limits
clients to 60 requests per minute.

### Scope

Propose where the resolver sits, how post URLs from each of the four sites are recognized
and resolved, how per-site credentials and identification (such as Gelbooru's key and
Zerochan's User-Agent) are configured per instance and kept out of the repository and the
logs, how each site's rate limits are respected, how a resolved post carries its tags and
their types (REQ-030), how names from sites other than Danbooru are brought to Danbooru's
naming and matched against the instance's aliases, including whether Danbooru's own alias
data should be consulted (REQ-031), who may categorize the tags an import creates, how
the upload page presents imported tags for review, where the setting that enables or
disables tag transfer lives and how the companion extension learns it and hands its
scraped tags and types to the server so both paths apply one set of rules (REQ-032), how
every
outbound fetch validates scheme, resolved address, redirects, time and size, how yt-dlp is
invoked safely, and how errors reach the user. Record the alternatives and, after the
maintainer's decision, an `ARC-` or `SEC-` decision entry.

### Acceptance criteria

- The maintainer has approved the design before implementation starts.

### Closure — 2026-12-09

**Outcome:** the design is [ARCHITECTURE §6a](ARCHITECTURE.md#arch-url-import-design),
decided in [ARC-001](DECISIONS.md#arc-001) (resolvers, tag rules, API, upload page,
setting) and [SEC-001](DECISIONS.md#sec-001) (guarded fetch, yt-dlp), each with the
alternatives considered. It rests on the T-006 characterization and on read-only requests
to each site's API on 2026-12-09. The acceptance criteria of T-008, T-009, T-017 and T-014
to T-016 are finalized from it.

**Approval:** accepted by the Planner under the maintainer's delegation of pending
decisions, which covers this design. Documentation only; it is part of the combined review
the maintainer chose on 2026-12-09.

**Decided against, and why,** is in the two decision entries. The choices most likely to
be revisited: Danbooru's tag and alias data is not consulted for other sites' tags, so
Zerochan tags get a category only by matching an existing tag; a site's rating is not
imported as safety.

**Not verified:** Gelbooru's response format, which needs an account's API key (T-015);
Zerochan's behavior for a missing entry and for the media host (T-016).

### Review round 1 — 2026-12-09

The combined review found two Critical and five High findings in this design
([record](reviews/T-007.md#round-1)), so its approval holds only once the review passes.
The corrections are in [ARCHITECTURE §6a](ARCHITECTURE.md#arch-url-import-design), the
round 1 amendments to [ARC-001](DECISIONS.md#arc-001-review-1) and
[SEC-001](DECISIONS.md#sec-001-review-1), and the criteria of T-008, T-009, T-017 and
T-014 to T-016.

### Review round 2 — 2026-12-09

Round 2, the last correction round, resolved F003 and F006, accepted F004, F005 and F007
as limits tracked by T-018 to T-020, and kept F001 and F002 Critical
([record](reviews/T-007.md#round-2)). Their corrections are the round 2 amendment to
[SEC-001](DECISIONS.md#sec-001-review-2), with §6a and the criteria of T-008 and T-017.
They await verification of those two findings only.

The verification pass resolved F001 in design and kept F002 Critical for fetch URLs
inside composed, multi-entry sources and for token uploads. Its correction is SEC-001's
[verification amendment](DECISIONS.md#sec-001-verification).

The second F002 verification found that redirects and content-addressed staging still let
a fetch URL through. The correction is SEC-001's
[per-upload tokens and whole fetch chain](DECISIONS.md#sec-001-verification-2) amendment.

The third F002 verification (2026-12-09, [record](reviews/T-007.md#f002-per-upload-verification))
approved the design: F001 and F002 are resolved in design, F003 and F006 are resolved, and
F004, F005 and F007 are accepted limits whose follow-ups, T-018 to T-020, are done. The
design's approval stands without open findings.

---

<a id="t-006"></a>

## T-006 — Characterize the current URL download path

**Status:** Complete
**Completed:** 2026-12-09
**Owner:** Implementer
**Phase:** 1
**Depends on:** T-003
**Relevant context:** REQ-020 to REQ-028; ARCHITECTURE §6; `SECURITY.md`; T-004 review
finding F003: record what each of the six fetching handlers keeps, including custom
thumbnails that stay stored when processing fails

### Scope

In the development instance, exercise the existing path end to end: a direct image URL, a
URL handled by yt-dlp, the Danbooru post URL from the brief, a redirect, an oversized file
and an unreachable host, for a user with and without `uploads:use_downloader`. Record what
each produces. Add offline tests that pin the current behavior where the redesign must
preserve it.

### Acceptance criteria

- The behavior of each case is recorded with the exact error returned.
- Offline characterization tests run in the server suite without internet access.

### Characterization record — 2026-12-09

**Setup.** The development instance, from release images built from this checkout. The
download code, the six handlers and the error mapping (`func/net.py`, `rest/context.py`,
`rest/app.py`, `facade.py`, `api/upload_api.py`, `api/post_api.py`, `api/user_api.py`,
`func/posts.py`, `func/users.py`, `func/file_uploads.py`) are unchanged from the upstream
baseline `2c4686b8`. yt-dlp 2026.12.06, Python 3.12.16. Configuration defaults:
`max_dl_filesize` 25,000,000 bytes, `user_agent` unset (urllib sends
`Python-urllib/3.12`), `delete_source_files: no`. `dev-user` is a regular user, without
`uploads:use_downloader`; `dev-admin` is an administrator, with it. Only public URLs were
fetched. Every post and user created was deleted again.

**Cases** through the three content routes, for both users unless a cell says otherwise.
Statuses are HTTP statuses; errors are the API's `name` and `description`.

| Case | `POST /api/uploads` | `POST /api/posts` | `POST /api/posts/reverse-search` |
|---|---|---|---|
| Direct image: a 1,848-byte PNG on `www.w3.org` | 200; the PNG is stored | 200; an `image/png` post | 200; no matches |
| Page that yt-dlp handles: an `archive.org` item | user: 200, the 188,440-byte HTML page is stored; admin: 200, the 5,253,880-byte MP4 that yt-dlp printed is stored | user: 400 `InvalidPostContentError` "Unhandled file type: 'application/octet-stream'"; admin: 200, a `video/mp4` post whose source is the page URL | 200; no matches (yt-dlp is never used here) |
| YouTube video: yt-dlp fails, as the image has no JavaScript runtime | user: 200, the 1,414,155-byte HTML page is stored; admin: 500 `ThirdPartyError` "Could not extract content location from URL." | user: 400 `InvalidPostContentError` as above; admin: 500 `ThirdPartyError` as above | 200; no matches |
| Danbooru post page, `https://danbooru.donmai.us/posts/12732020?q=rating%3Ag`: urllib receives the post's HTML page; yt-dlp is refused by Cloudflare (HTTP 403) | user: 200, the 35,325-byte HTML page is stored; admin: 500 `ThirdPartyError` as above | user: 400 `InvalidPostContentError` as above; admin: 500 `ThirdPartyError` as above | 200; no matches |
| Redirect: `https://github.com/github.png`, 302 to a 13,138-byte PNG | 200; the PNG is stored | 200; an `image/png` post | 200; no matches |
| Oversized: a 100 MB file, over the 25,000,000-byte limit | 400 `DownloadTooLargeError` "Download target exceeds maximum. (25000000)", after reading the limit (5 to 7 s) | as uploads | as uploads |
| Host that refuses urllib's User-Agent: an `upload.wikimedia.org` PNG | 400 `DownloadError` "Download target returned HTTP 403. (Forbidden)" | as uploads | as uploads |
| Unresolvable host under `.invalid` | 500 with waitress's plain-text "Internal Server Error" page, not JSON; the log shows `urllib.error.URLError` "[Errno -2] Name does not resolve" | as uploads | as uploads |
| Address that never answers, `192.0.2.1` (uploads only) | The client gave up after 60 s. The server kept the worker until the system's connection timeout and logged `URLError` "[Errno 110] Operation timed out" about 136 s (user) and 158 s (admin, yt-dlp first) after the request | — | — |

`DownloadTooLargeError` and `DownloadError` have the title "Processing error";
`ThirdPartyError` has the title "Server configuration error". With the downloader
privilege, each request first runs yt-dlp, which adds about 1 s when it fails. A repeat of
the oversized case once received HTTP 429 from the test host; rerun, it gave the error
above.

**The other handlers**, as `dev-admin` unless stated, with a web page
(`https://www.w3.org/`) as the non-media URL:

| Request | Result | What stays stored |
|---|---|---|
| Post creation with an image as content and the page as `thumbnailUrl` | 200 | The page as received, 48,807 bytes of HTML, under `posts/custom-thumbnails/`; the post shows a 43-byte GIF placeholder. The file is still there after the post is deleted. |
| Post edit with the page as `contentUrl` | 500 `ThirdPartyError` "Could not extract content location from URL." | Nothing changes. |
| Post edit with the page as `thumbnailUrl` | 200 | As for creation, including after deletion. |
| User creation with a manual avatar from the page | 400 `ProcessingError` "Error while processing image." followed by ffmpeg's diagnostic output, which names a temporary file | No user and no avatar. |
| User creation with a manual avatar from the image | 200 | A 61,462-byte PNG under `avatars/`, still there after the user is deleted. |
| `dev-user` setting a manual avatar from the page | 400 `ProcessingError` as above | Nothing. |
| `dev-user` choosing Gravatar with a missing image's URL as `avatarUrl` | 400 `DownloadError` "Download target returned HTTP 404. (Not Found)" | Nothing; the URL is fetched although a Gravatar change discards it. |

Deleting a post removes its content and generated thumbnail only when
`delete_source_files` is on, and never its custom thumbnail (`_before_post_delete` in
`func/posts.py`). Post creation fetches the URL before it reads the tags, safety and other post
parameters (`create_post` in `api/post_api.py`, from the code).

**For the redesign** (not changed here): failures to reach a host are unhandled and
return waitress's 500 page; `ThirdPartyError` is reported as a server configuration
error; without the downloader privilege a page is stored by `POST /api/uploads` and
rejected by post creation only as an unknown file type; reverse search reports no matches,
not an error, for anything that is not an image; the release image's yt-dlp cannot
extract YouTube and is refused by Cloudflare on Danbooru, and the server does not look
inside the Danbooru post page that urllib receives; some hosts refuse urllib's default User-Agent; a host that never
answers holds a worker for minutes; custom thumbnails and manual avatars outlive their
post or user; image-processing errors return ffmpeg's diagnostics.

**Offline tests.** `server/szurubooru/tests/func/test_net_download.py` serves files from
a loopback HTTP server inside the test and pins: the body is returned; the configured
User-Agent and a `Referer` equal to the URL are sent; a redirect to the file is
followed; a file exactly at the limit is accepted and one byte over raises
`DownloadTooLargeError` with its message and URL; an HTTP error raises `DownloadError`
with the status; yt-dlp is not run without the downloader flag; with it, the URL yt-dlp
prints is fetched, a yt-dlp failure still returns media from the URL itself, and a page
raises `ThirdPartyError`. `server/szurubooru/tests/api/test_url_download_handlers.py` pins
that temporary uploads use yt-dlp only with `uploads:use_downloader` and accept no token,
and that reverse search never uses yt-dlp. Post creation and editing were already covered
(`test_post_creating.py`, `test_post_updating.py`). Behavior the redesign is to change is
not pinned.

### Closure — 2026-12-09

**Outcome:** the characterization record above, and 14 offline tests in
`server/szurubooru/tests/func/test_net_download.py` and
`server/szurubooru/tests/api/test_url_download_handlers.py`.

**Reviewed range:** `bd84fe65..deb3c24e`, in the combined review the maintainer chose, round
1: T-006 approved ([record](reviews/T-007.md#round-1)). The reviewer reran the 14 tests
with networking disabled. The full suite (1271 passed, 10 skipped, 1 xfailed) and the four
mutation controls are implementer evidence.

**Carried forward:** the tests' loopback transport moves behind the guarded fetch's
injected resolver and connector in T-008, as its criteria state.

---

<a id="t-011"></a>

## T-011 — Make negated source filters include posts without a source

**Status:** Complete; approved in the combined review (round 1)
**Completed:** 2026-12-09
**Owner:** Implementer
**Phase:** 1 (carried in from the upstream triage; not a Phase 1 deliverable)
**Depends on:** Phase 0 complete
**Relevant context:** upstream #486, the source case of #619 and PR #627; triage proposal
P-2 in [UPSTREAM](../UPSTREAM.md#proposed-tasks)
**Risk:** Low — search results change only for negated string filters on columns that can
be empty

### Scope

Adopt PR #627, which makes a negated string filter also match rows where the column is
NULL, and add the regression test it lacks. The named-uploader case in #619 is a separate
defect and out of scope.

### Acceptance criteria

- `-source:*` returns posts without a source, and `-source:x` returns every post whose
  source does not match, including posts without one; positive filters are unchanged.
- Server tests cover both cases.
- Every other filter built on `create_str_filter` is checked for changed results, and the
  changes are recorded.

### Closure — 2026-12-09

**Outcome:** `apply_str_criterion_to_column` (`server/szurubooru/search/configs/util.py`)
now requires a value for a match, as PR #627 does, written with `isnot(None)` so flake8
passes. A negated string filter therefore also matches rows whose column is NULL:
`-source:*` returns posts without a source, and `-source:x` returns every post whose source
does not match, including those without one. Positive filters are unchanged, because
NULL never matched them.

**Other filters checked.** Every filter built on `create_str_filter` or
`apply_str_criterion_to_column` was reviewed. Filters that match through a subquery (tags,
pools, notes, comments, favorites, uploaders, tag and pool names) apply negation outside
the subquery and are unchanged, as are direct filters on columns declared `NOT NULL`
(post type, safety, SHA-1 checksum and MIME type; user and snapshot fields). Negated
filters change, now including rows without a value, on three other nullable columns:
`-md5:x` includes posts whose MD5 has not been computed yet, `-flag:x` includes posts
whose flags column is NULL from older migrations, and a negated comment `text:` filter
includes comments without text.

**Tests:** `test_filter_by_source_including_posts_without_one` (6 cases: positive and
negated, plain and alternatives). With the previous function, the 3 negated cases fail.
The full server suite passes offline: 1277 passed, 10 skipped, 1 xfailed. black 23.1.0,
isort 5.12.0 and flake8 6.0.0 are clean on the changed files.

**Review:** part of the maintainer's combined review, chosen on 2026-12-09.

---

<a id="t-018"></a>

## T-018 — Reconcile the offline fetch regression checks with redacted errors

**Status:** Complete; approved in the combined review (round 2)
**Completed:** 2026-12-09
**Owner:** Implementer
**Phase:** 1
**Related task:** T-008
**Source:** [Combined review round 2, F004](reviews/T-007.md#round-2)

### Acceptance criteria

- Update the two T-006 error assertions that expect a URL in `extra_fields`.
  Keep checks for the error class, HTTP status or file-size limit as applicable,
  and assert that diagnostics contain no submitted URL.
- Account for these assertion changes in the T-008 regression gate alongside
  the referrer and extraction-error changes. Run the cases through the guarded
  fetch with its offline resolver and connector fixtures.

### Closure — 2026-12-09

Done within T-008: `server/szurubooru/tests/func/test_net_download.py` runs the T-006
cases through the guarded fetch with the injected resolver and connector. The oversize
and HTTP-error cases assert their error class and message, no `extra_fields` and no URL
in the message; the `Referer` case expects the origin; the yt-dlp failure cases expect a
`DownloadError`.

**Review round 1 correction, 2026-12-10:** the HTTP failure check serves a reason phrase
that repeats the request URL with a synthetic marker, and expects
"Download target returned HTTP 404." without it ([T-008](#t-008), F004).

---

<a id="t-009"></a>

## T-009 — Implement the Danbooru resolver

**Status:** Complete; approved in the combined review (round 1)
**Completed:** 2026-12-10
**Owner:** Implementer
**Phase:** 1
**Depends on:** T-008
**Relevant context:** REQ-020 to REQ-025

### Acceptance criteria

From [ARC-001](DECISIONS.md#arc-001) as amended and [ARCHITECTURE §6a](ARCHITECTURE.md#arch-url-import-design):

- `func/sources/` has the registry and the Danbooru resolver for both of its origins.
  Offline tests with synthetic answers cover:
  - recognition: each host and the post route, the default port only, the ID grammar
    (ASCII digits, no leading zero, 1 to 12), extra segments, look-alike hosts and
    sub-domains, and that query and fragment are ignored only after the URL rules pass;
  - an invalid ID on a post route failing as "not a valid Danbooru post URL", with no
    fallback;
  - the API being asked at the submitted origin, so a Safebooru URL uses Safebooru;
  - a missing post; `is_deleted`; `is_banned`; an answer without `file_url`, which fails
    as restricted and never uses `large_file_url`, a preview or the page;
  - a refused, rate-limited, slow and malformed answer, and an API redirect, which fails;
  - a file that does not match `md5`;
  - that a post URL never reaches yt-dlp or a page fetch.
- The same resolution serves `POST /api/posts/import-preview` (no media download, nothing
  stored, a post creation privilege needed), reverse search, post creation, post content
  edits and temporary uploads; thumbnails and avatars are not resolved.
- A resolved post's saved source is the canonical post page.
- Credentials: Danbooru's optional login is sent as Basic authentication to its API
  origin only. With synthetic markers as the login and key, no marker reaches a media
  request, a log, an error, an exception or a response.
- The limiter: concurrent tests show reserved slots keep Danbooru's interval across
  threads, the busy failure past 5 s, and a 429 cooldown shared by all callers with
  `Retry-After` honored.
- `config.yaml.dist` carries the `url_import` keys with empty values; `GET /api/info`
  lists `importSites`.
- In the development instance a Danbooru post URL imports end to end through the upload
  page's existing requests, and importing it again is refused as a duplicate.

### Closure — 2026-12-10

**Outcome:** `server/szurubooru/func/sources/` holds the registry, the shared limiter and
the Danbooru resolver for `danbooru.donmai.us` and `safebooru.donmai.us`. A content URL
on a post route (`/posts/<id>`) is resolved through `/posts/<id>.json` at the submitted
origin, over the guarded fetch with no redirects, and its `file_url` is fetched with the
canonical page as `Referer` and checked against `md5`. It never reaches yt-dlp or a page
fetch. Resolution serves post creation, post content edits, temporary uploads, reverse
search and the new read-only `POST /api/posts/import-preview`, and not thumbnails or
avatars. A resolved post's source is its canonical page, on creation and on a content edit
without a source. Optional Danbooru credentials go as Basic authentication to the API
origin only. `GET /api/info` lists `importSites`; `config.yaml.dist` carries the
`url_import.sites.danbooru` keys empty. Every failure in the design's list has its own
error, naming the origin that was asked.

**Tests:** `tests/func/test_sources.py` (recognition, the ID grammar and invalid post
routes, resolution at each origin, every error, the checksum, credentials with synthetic
markers on success and failure paths, and the limiter's interval, busy failure, shared
cooldown and `Retry-After`) and `tests/api/test_import_preview.py`, plus the
content-only resolution test in `tests/rest/test_context.py`. The fake web answers for the
real booru host names with a throwaway test CA. The full server suite passes offline under
rootless podman: 1455 passed, 10 skipped, 1 xfailed, before the Safebooru naming test.

**End to end in the development instance** (rebuilt from this checkout), with the
requests the upload page sends: `https://danbooru.donmai.us/posts/12732020?q=rating%3Ag`,
the URL that failed in T-006, previewed as Danbooru post 12732020; reverse search found
nothing; post creation imported the original `image/png` of 7,597,794 bytes whose MD5
matched Danbooru's, with source `https://danbooru.donmai.us/posts/12732020`. Reverse search
then found that post, and a second import by either user was refused as
`PostAlreadyUploadedError`. A missing post and an invalid post URL gave their own errors.
The test post was deleted.

**Observed:** Safebooru's API refuses anonymous requests (HTTP 403, reported as Safebooru
refusing); whether a configured account changes that is not verified.

**Not done here:** the import preview returns no tags yet, and the upload page does not
call it; both come with T-017. Direct URLs keep today's source behavior until the F002
verification settles the source rules.

---

<a id="t-020"></a>

## T-020 — Serialize tag import with changes to the instance default category

**Status:** Complete; approved in the combined review (round 2)
**Completed:** 2026-12-10
**Owner:** Implementer
**Phase:** 1
**Related task:** T-017
**Source:** [Combined review round 2, F007](reviews/T-007.md#round-2)

### Acceptance criteria

- The default-category check and an existing tag's move remain consistent
  when an administrator changes the instance default during import. The move
  either occurs while the tag is still in the effective default or is skipped
  or retried from fresh state.
- A concurrent transaction test covers the default changing after the first
  read. The existing tests for concurrent tag recategorization and tag edit
  privilege continue to pass.

### Closure — 2026-12-10

Done within T-017 (`_locked_default_category` in `server/szurubooru/func/tag_import.py`):
the import locks every tag category row, then reads the default in a new statement. A
transaction changing the default is waited out and its result seen; one starting later
waits for the import to commit. `tests/func/test_tag_import_concurrency.py` covers both
orders with two real transactions; the first fails against the previous lock.

### Review round 1 correction — 2026-12-10

**F001** ([review](reviews/T-020.md#round-1)): the post handlers add new tags before tag
import, and each insert's foreign-key check takes `FOR KEY SHARE` on its category row. The
import's `FOR UPDATE` on every category row conflicted with that lock held by another
import, so two imports that both added tags could deadlock. Tag import, and a change of
the default, now lock every category row with `FOR NO KEY UPDATE` in id order
(`tag_categories.lock_all_categories`), which foreign-key checks do not conflict with.
These two still exclude each other because both take the same lock in the same order.
Every category column a change writes is outside the unique indexes, so the change's own
updates take that same lock strength. The set-default handler takes this lock
before reading either category, in place of its two `FOR UPDATE` lookups, which could
deadlock with an import in the same way. The import's lock on an existing tag's row is
`FOR NO KEY UPDATE` too. New tests with one transaction per thread: two imports that both
add tags before importing, and the set-default handler running while an import that has
added a tag waits to import. Both fail with PostgreSQL's `DeadlockDetected` against the
previous locks. Renaming or deleting a category keeps upstream's row lock.

---

<a id="t-019"></a>

## T-019 — Verify yande.re visibility filtering before enabling its resolver

**Status:** Complete; approved in the combined review (round 1)
**Completed:** 2026-12-10
**Owner:** Implementer
**Phase:** 1
**Related task:** T-014
**Source:** [Combined review round 2, F005](reviews/T-007.md#round-2)

### Acceptance criteria

- Establish the provider's supported visibility-filter contract and use it for
  preview and media resolution. If its restrictions cannot be established,
  leave the resolver unavailable on that configuration.
- With synthetic provider responses, verify that a post withheld from the
  configured account produces the typed visibility error without an alternate
  fetch. Keep the existing missing-post and missing-original cases.

### Closure — 2026-12-10

**Contract:** Moebooru's post index applies its visibility check (`can_be_seen_by`, which
calls the site's `can_see_post` rule) to API answers only when the request carries
`filter=1` (`app/controllers/post_controller.rb`, index action; `app/models/post.rb`,
`can_be_seen_by?`, read on 2026-12-10). The yande.re resolver sends `filter=1` on every
request, for the preview and for media resolution alike, so a post withheld from this
instance's account is left out of the answer, and an empty answer is reported as "not
found or not visible", with no other request.

**Observed on 2026-12-10, anonymously:** the API answered the same with and without
`filter=1` for active posts, and returned nothing for several old IDs in both cases, so
deleted posts are not distinguishable from missing ones without an account; `deleted:true`
is not a supported query there.

**Tests:** in `tests/func/test_sources_yandere.py`, the request carries `filter=1`; an
empty answer fails as not found or not visible without a media request; `status` of
`deleted` and a missing original keep their errors.


---

<a id="t-014"></a>

## T-014 — Implement the yande.re resolver

**Status:** Complete; approved in the combined review (round 1)
**Completed:** 2026-12-10
**Owner:** Implementer
**Phase:** 1
**Depends on:** T-017 (the resolver and tag-import structure it completes)
**Relevant context:** REQ-029 to REQ-031; REQ-021 to REQ-028 as they apply to yande.re

### Acceptance criteria

From [ARC-001](DECISIONS.md#arc-001) as amended and [ARCHITECTURE §6a](ARCHITECTURE.md#arch-url-import-design):

- The yande.re resolver joins the registry: one request returns the post and its typed tags, including `circle` and `faults`; `status` of `deleted` fails as deleted; an empty answer fails as not found or not visible; an answer without `file_url` fails as restricted.
- Offline tests with synthetic answers cover the exact hosts and post route, the ID
  grammar and an invalid ID on the post route, look-alikes, an omitted original, a
  refused, rate-limited, slow and malformed answer, an API redirect, and a checksum
  mismatch where a checksum applies.
- With synthetic markers as configured values, no marker reaches a media request, log,
  error, exception or response.
- Every yande.re API request counts in the limiter, and a 429 starts the shared cooldown.
- A yande.re post imports end to end in the development instance with its tags under the
  tag rules, and importing it again is refused as a duplicate.

### Closure — 2026-12-10

**Outcome:** `server/szurubooru/func/sources/yandere.py` joins the registry: `yande.re`
post routes (`/post/show/<id>`, optionally followed by `/` and one title segment) resolve
through `/post.json?tags=id:<id>&api_version=2&include_tags=1&filter=1`, one request
giving the post and its typed tags (general, artist, copyright, character, circle,
faults). The `filter=1` switch and the empty-answer rule are T-019's. `status` of
`deleted` fails as deleted, an answer without `file_url` as restricted; `md5` is checked;
every API request counts in the limiter at 1 s, and a 429 starts the shared cooldown. The
import preview now also returns the site's display name (`siteName`), which the upload
page shows.

**Tests:** `tests/func/test_sources_yandere.py` (recognition and the ID grammar, look-alikes,
the invalid post route, resolution with typed tags, the visibility filter, a withheld post,
each failure, a malformed answer, an API redirect, the checksum, the cooldown and the
interval). The full server suite passes offline: 1506 passed, 10 skipped, 1 xfailed.

**End to end in the development instance:** yande.re post 1274048 previewed with its 7
typed tags; in headless Chrome, the upload page listed them by type, and uploading with
`sweater` unticked created the artist, copyright and four character tags in their
categories, with the source `https://yande.re/post/show/1274048`. Through the API the post
imported its original JPEG of 2,132,798 bytes, matching yande.re's MD5, and a second
import was refused as `PostAlreadyUploadedError`. Post 100 gave "yande.re post 100 was not
found or is not visible to this instance." The test posts were deleted.

---

<a id="t-008"></a>

## T-008 — Implement fetch protections for server-side downloads

**Status:** Complete; approved in the combined review (round 2). Its two High findings left open were closed by [T-022](#t-022)
**Completed:** 2026-12-10
**Owner:** Implementer
**Phase:** 1
**Depends on:** T-007
**Relevant context:** REQ-026 to REQ-028; upstream issue #792, including reading fetched
content back through `POST /api/uploads` (`SECURITY.md`)

### Acceptance criteria

From [SEC-001](DECISIONS.md#sec-001) as amended and [ARCHITECTURE §6a](ARCHITECTURE.md#arch-url-import-design):

- **One guarded fetch.** Every download for a `…Url` parameter and every site API request
  goes through it, with an injectable resolver and connector. No handler opens a
  connection another way.
- **Refusals, offline, with real literal addresses:** a scheme other than `http` or
  `https`; a URL with user information; each refused IPv4 and IPv6 class, including
  scoped, IPv4-mapped, NAT64, 6to4 and Teredo forms; a host resolving to a public and a
  refused address; a range in `url_import.refused_networks`; a forbidden redirect target
  at any hop; a sixth redirect.
- **Connection identity:** the connection goes to the checked address even when a second
  lookup would answer differently, and TLS verifies the original host name. Tests use a
  local TLS fixture with a certificate for a test name, and fail for a certificate of
  another name.
- **Deadlines and limits:** one deadline covers DNS (the bounded resolver pool), waiting,
  connecting, TLS, headers, the body and redirects. Tests prove each budget with fixtures
  that stall at each stage, prove a busy failure when the resolver pool is full, and prove
  the size limit while streaming. Proxy settings in the environment are ignored.
- **yt-dlp sandbox:** yt-dlp, its relay and their children run in the bubblewrap
  sandbox of SEC-001's round 2 amendment, whose only socket is the downloader proxy's.
  Isolation tests with synthetic resources prove that inside the sandbox direct IPv4 and
  IPv6 connections fail, a canary file in the data and configuration directories is
  absent, a canary Unix socket outside is unreachable, a canary environment variable and
  a canary open descriptor are absent, and the proxy socket is reachable. The same checks
  run as the fail-closed probe at startup. Tests also prove that the proxy refuses
  forbidden destinations, other ports and over-long or oversized tunnels; that plain
  `http` through it works for a public destination; that the process group is killed at
  its limit; that a `--` precedes the URL and configuration files are ignored; and that
  the URL yt-dlp prints is fetched by the guarded fetch. When bubblewrap cannot start the
  sandbox or any probe check fails, yt-dlp does not run, the error says the video
  downloader is unavailable, and `videoDownloader` in `GET /api/info` is false.
- **Diagnostics:** with synthetic secret markers in a submitted URL's query and path and
  in configured values, forced failures at each stage (DNS, connect, TLS, timeout, HTTP
  error, redirect, oversize, yt-dlp failure) put no marker in a log line, error response,
  exception message, saved source or `Referer`. Error responses carry no URL field.
  Network failures are HTTP 400 `DownloadError`, and a page yt-dlp cannot extract is a
  `DownloadError`.
- **No fetch URL as source** (SEC-001's verification amendment): each `source` entry the
  same as any URL of the fetch chain (redirect targets included) is removed, under the
  defined URL comparison; `POST /api/uploads` issues a random token per request with its
  own file and a record of the chain's HMACs, without the URLs, and posts using the token
  are checked against it; a token without its record fails as expired and creates no
  post; a content edit without `source` keeps the old
  source, and an explicit `source` needs `posts:edit:source`. With synthetic markers in a
  fetch URL's path and query, tests cover a coincident page and media URL, a multi-entry
  source holding the fetch URL among other entries, a redirect from a marked URL to a clean
  one with the marked URL in the source, the edit cases, a token staged by URL and then
  posted, two uploads of identical bytes (one by marked URL, one as bytes) each filtered by
  its own record, and a token without a record, each through a successful save, its snapshot and a later post read,
  with no marker stored or returned. The staging record is purged with its file and
  holds no URL.
- **Staged bytes:** the shipped nginx refuses `/data/temporary-uploads/` and
  `/data/posts/custom-thumbnails/`, checked against the built client image.
- **T-006 tests:** their behavior checks run against the guarded fetch through the
  injected resolver and connector. Only the checks this design changes are updated: the
  `Referer`, now the origin, and the error type for a page yt-dlp cannot extract.
- **Development instance:** the direct image, redirect, yt-dlp page and oversized cases
  behave as recorded in T-006. The unresolvable host is a `DownloadError`; a refused
  destination such as `192.0.2.1` is refused at once. The video downloader runs in its
  namespace. Timing budgets are verified by the offline fixtures, because every address a
  local fixture could use is one the protections refuse, and an override for testing
  would be a bypass in production code.
- `SECURITY.md` and ARCHITECTURE §6 describe the implemented protections.

### Implementation record — 2026-12-09

**Done:** the guarded fetch (`server/szurubooru/func/fetch.py`) with every refusal, the
pinned connection and TLS identity, redirects, deadlines, the bounded DNS pool and size
limits; `net.download` on it; yt-dlp in the bubblewrap sandbox with the downloader proxy
and the fail-closed probe (`func/video_downloader.py`, `func/sandbox_relay.py`,
`bubblewrap` in the image); `videoDownloader` in `GET /api/info`; network failures and
yt-dlp failures as `DownloadError` naming at most the host; the nginx refusals; the
`url_import.refused_networks` setting; the T-006 tests carried onto the injected resolver
and connector, which is T-018. The sandbox's `/dev` holds only `null`, `zero`, `random`
and `urandom`, because a rootless container refuses to mount devpts.

**Source rules, done 2026-12-10, after the F002 verification approved the design:** the
download collects its fetch chain (the submitted URL, each redirect target, a site's media
URL and the URL yt-dlp printed); `POST /api/uploads` gives each request a random 43-character
token with its own content file and a provenance record (bytes, or fetch with HMACs of
the chain under a per-record key, and a resolved post's canonical page), written before
the token is returned and purged together; a token whose file or record is missing,
unreadable or inconsistent, and any malformed token, is unavailable
(`server/szurubooru/func/file_uploads.py`); each source entry the same URL as one of the
chain is removed (`server/szurubooru/func/attribution.py`); a new post without a source,
or whose entries were all removed, gets a resolved post's canonical page and otherwise
none; a content edit without a source keeps it, and an explicit one needs
`posts:edit:source` (`server/szurubooru/api/post_api.py`). Two baseline defects were found
and fixed on the way: the staged-upload path was built from the client's token unchecked,
so a crafted token could read another `.dat` file from the data directory; and an
unavailable token raised "Required file is missing" instead of
`MissingOrExpiredRequiredFileError`, which the web client re-uploads on, whenever no
default was given (`server/szurubooru/rest/context.py`).

Tests: `tests/api/test_post_source_rules.py` runs the real handlers, guarded fetch and
staging with synthetic markers in a fetch URL's path and query: the URL as source, a
multi-entry source, a redirect chain, a direct URL without a source, a resolved post with
and without its canonical page, a token staged by URL and by bytes, identical bytes staged
twice, a missing and an unreadable record (expired, no snapshot), malformed tokens,
purging, and content edits with and without a source; each reads the source and snapshots
back. The full server suite passes offline: 1571 passed, 10 skipped, 1 xfailed. In the
development instance a direct URL given as its own source saved none, a second entry was
kept, a token staged by URL filtered its URL, an old SHA-1 token was answered as expired,
and a Danbooru post without a source got its canonical page.

**Tests:** `test_fetch.py` (74), `test_video_downloader.py` (30, including the real
sandbox's probe and kill limit), `test_net_download.py` (13), and the info test. The
full server suite passes offline under rootless podman: 1380 passed, 10 skipped, 1
xfailed before the Host header fix below, which added 4 tests.

**Development instance** (rebuilt from this checkout): `videoDownloader` is true; the
temporary-upload and custom-thumbnail paths return 404 through nginx; the yt-dlp page
imports its MP4 through the sandbox; the direct image, the redirect and the oversized file
behave as recorded in T-006; the unresolvable host is a `DownloadError` (HTTP 400) and
`192.0.2.1` is refused at once, where T-006 recorded a bare 500 and a worker held for
136 s. YouTube and Danbooru pages still fail with "Could not extract content location
from URL.", now as HTTP 400. The first run found the guarded fetch sending
`Host: <host>:443` on https, which a CDN refused with 403; the connection now names a
port only when it is not the default, with a test.

### Review round 1 corrections — 2026-12-10

From the [combined review](reviews/T-008.md#round-1):

- **F001.** `url_import.refused_networks` now applies to the address as dialed before an
  IPv4-mapped, NAT64 or 6to4 address is judged by the IPv4 address it carries, and still
  applies to that IPv4 address too. The downloader proxy shares the check. Tests refuse a
  NAT64, a 6to4 and a mapped address, and a single /128, by an IPv6 exclusion while
  the IPv4 address they carry is public.
- **F002.** The guarded fetch reads every response through a reader that sets the time
  left before each receive, so a response head that keeps trickling ends at the deadline
  as a body does. The downloader proxy sets the time left before every receive of a
  request head and before every write, reads at most the bytes still allowed, and never
  forwards a byte beyond its limit. Tests: a head of 60 header lines at 0.2 s each with a
  1 s deadline, a request head sent a byte at a time, a 10 000-byte tunnel limit against
  a 200 000-byte body, and each write bounded by the time left.
- **F003.** bubblewrap is asked for the user, network, PID, IPC, UTS and cgroup namespaces
  outright, so it refuses to start rather than run with fewer. Instead of all of `/usr`,
  `/lib` and `/bin`, the root holds the interpreter at `/usr/bin/python3`, Python's
  standard-library and package directories, the shared libraries `ldd` lists for the
  interpreter and its extension modules, the CA bundle and the relay script. The probe
  holds its process open while the server compares all seven of that process's
  namespaces, by bubblewrap's `--info-fd` child PID, with its own. A run whose relay never
  wrote its start marker counts as a sandbox that failed to start: after a passed probe
  that disables yt-dlp until the next probe is due. Tests cover the namespace flags and
  binds, a stand-in that shares every namespace, a missing start marker and a start
  failure after a passed probe. The real sandbox passes its probe and starts yt-dlp in the
  testing image under rootless podman.
- **F004.** `DownloadHTTPError` carries the numeric status and a fixed message, never the
  status line's reason phrase. The T-018 check now serves a reason phrase that repeats the
  request URL with a synthetic marker ([T-018](#t-018)).

Each new test fails against the code before its correction. The full server suite passes
offline in the testing image after all round 1 corrections (T-008, T-017, T-020, T-021):
1614 passed, 10 skipped, 1 xfailed. In a throwaway container from the development image,
the narrowed sandbox passed its probe in 0.2 s with 44 binds (the interpreter,
`/usr/lib/python3.12`, the musl loader and 41 shared libraries), and yt-dlp found an
archive.org sample video's MP4 through it in 1.8 s. The development instance, rebuilt from
`37af4541`, reports `videoDownloader: true` from its startup probe, and its smoke test
passes 15 of 15.

---

<a id="t-017"></a>

## T-017 — Import tags with their types

**Status:** Complete; approved in the combined review (round 2). Its High finding left open was closed by [T-022](#t-022)
**Completed:** 2026-12-10
**Owner:** Implementer
**Phase:** 1
**Depends on:** T-009
**Relevant context:** REQ-030 to REQ-032; the companion extension uses this through
nekomaru-importer T-008, and its own fix for other instances is nekomaru-importer T-007

### Acceptance criteria

From [ARC-001](DECISIONS.md#arc-001) as amended and [ARCHITECTURE §6a](ARCHITECTURE.md#arch-url-import-design):

- `func/tag_import.py` implements name normalization, the type mapping and the four rules,
  only for names sent with a `tagTypes` entry. Offline tests cover:
  - a mapped type, an unmapped type falling back to the category of the same name, an
    entry naming a missing category, and a `null` type, each selecting as designed;
  - a name matching any name of an existing tag attaching that tag;
  - creation in the selected category, needing `tags:create`;
  - a default-category tag moving only with `tags:edit:category` and only if still in the
    default category when rechecked under the row lock, with negative cases for a user
    without the privilege and for a tag recategorized meanwhile;
  - a tag in another category unchanged;
  - rejected names, and names that normalize to, or alias, the same tag being merged;
  - names without an entry, and requests without `tagTypes`, behaving exactly as before;
  - a content-only edit leaving tags alone, and tag edits still needing `posts:edit:tags`.
- The same rules apply for content sent as a URL, a token or bytes. The response's
  `tagImport` has the keys of §6a; with tag transfer off it is `{"enabled": false}` and
  the tags are stored as plain tags.
- `POST /api/posts/import-preview` returns each tag's normalized name and type, and only to
  holders of `tags:view` whether it exists, its category and the category it would get. It
  never creates or changes a tag, and neither does reverse search.
- `GET /api/info` reports `importTags`. Contract tests cover a legacy client sending no
  `tagTypes`, and requests from the extension's three branches.
- The upload page calls the preview when a URL is added, shows errors on the row, lists the
  tags by type with a checkbox each, has a source field per URL row (the canonical page for
  a resolved post, empty for a direct URL) and never copies the URL into the source,
  uploads as today with the checked names and their types, and reports `tagImport`. It no longer needs
  `uploads:create` for URL posts.
- `docs/DATA_SOURCES.md` records each site's type mapping and becomes its home.
- In the development instance a Danbooru post imports with its tags in the categories the
  instance has and maps, and with the setting off it imports without them.

### Implementation record — 2026-12-10

**Done, server side:** `server/szurubooru/func/tag_import.py` (normalization, the
`url_import.type_categories` mapping, the four rules, the report, the preview's tag list);
`tagTypes` on `POST /api/posts` and `PUT /api/post/<id>` with `tagImport` in the response;
the tag list in `POST /api/posts/import-preview`, with existence and categories only for
holders of `tags:view`; `importTags` in `GET /api/info`; `url_import.tags` and
`url_import.type_categories` in `config.yaml.dist`; `docs/DATA_SOURCES.md`. T-020 is done
with it: before reading the default category, the import locks every category row, so a
concurrent change of the default is either waited out and seen, or held off until the
import commits.

**Tests:** `tests/api/test_post_tag_import.py` (each rule, privileges with negative cases,
the setting, requests without types, creation and edits, the preview) and
`tests/func/test_tag_import_concurrency.py` (two real transactions: a default changed
during an import, and a default change waiting for one). With the previous default lock
(`get_default_category(lock=True)`), the first concurrency test fails: Postgres re-checks
the locked row, finds it no longer default, and the old lookup falls back to the first
category. The full server suite passes offline: 1477 passed, 10 skipped, 1 xfailed.

**Development instance:** with categories default, artist, character and copyright, the
preview of Danbooru post 12732020 listed its 24 tags with their types and planned
categories; importing it with those tags and types created the artist, copyright and
character tags in their categories and left the general and meta tags in the default
category, as `tagImport` reported. The test post was deleted.

**Upload page, done 2026-12-10:** adding a URL asks `POST /api/posts/import-preview`; a
failure shows on the row; a resolved post's row names the site and post and lists its
tags grouped by type (artist, copyright, character, general, meta, then others), each with
a checkbox, ticked by default, marking new tags and their planned category; uploading
adds the ticked tags with `tagTypes` and uses the canonical post page as the source; the
success message reports the tags created and left in the default category
(`client/js/controllers/post_upload_controller.js`, `client/js/views/post_upload_view.js`,
`client/html/post_upload_row.tpl`, `client/js/models/post.js`, `client/js/api.js`,
`client/css/post-upload.styl`). Changed files are formatted with Prettier 2.7.1 and the
client's configuration; the client image builds.

**Browser check** (headless Chrome with a throwaway profile, against the development
instance, logged in as `dev-user`): for Danbooru post 12732687 the row listed its 18 tags
by type, all ticked, new ones marked with their planned category; uploading imported the
artist and copyright tags into their categories and the rest into the default category,
with the source `https://danbooru.donmai.us/posts/12732687`, and the posts page said
"Posts uploaded. Imported tags: 15 created, 16 left in the default category." On a second
import with `flower` unticked, the post had 17 tags and no `flower`. A first run showed
the checkboxes drawn unticked although ticked; the row now uses the client's own
checkbox helper. Not checked: the dark theme and narrow screens.

**Source field, done 2026-12-10:** each URL row has a source field, filled with a
resolved post's canonical page when the preview arrives and empty for a direct URL; the
page sends what the field holds and never copies the URL into the source. Checked in
headless Chrome: a Danbooru link saved `https://danbooru.donmai.us/posts/12732687`; a
direct image with the field left empty saved no source; the same image with a typed source
saved `https://artist.example/works/1`.

### Review round 1 corrections — 2026-12-10

From the [combined review](reviews/T-017.md#round-1):

- **F001.** The names that resolve to one existing tag become one candidate before any
  type is applied, typed by the first of them that came with a known type, as ARCHITECTURE
  §6a states. Previously an untyped first alias settled the tag and a typed later alias
  was dropped. Test: an untyped `kawaragi_momoka` and a `character`-typed `momoka`, names
  of one default-category tag, move it to `character`, with `momoka` reported as merged.
- **F002.** Moving an existing tag sets its version to one more than the version read
  under the row lock, in the same transaction, as an ordinary tag edit bumps it. Test:
  after an import moves a tag, a tag edit sent with the version read before the import
  is refused with `IntegrityError` and the category stays.

---

<a id="t-021"></a>

## T-021 — Decode each API route parameter once

**Status:** Complete; approved in the combined review (round 2)
**Completed:** 2026-12-10
**Owner:** Implementer
**Phase:** 1 (raised by nekomaru-importer T-009; not a Phase 1 deliverable)
**Depends on:** Phase 0 complete
**Relevant context:** nekomaru-importer T-009 and its T-007 review finding F002 (round 4)
**Risk:** Low — changes only how a route parameter holding a percent escape or an
encoded slash is read; every other request matches as before

### Scope

The server decoded API route parameters twice: Waitress decodes the request path into
`PATH_INFO`, as WSGI requires, and `rest/app.py` (upstream code) unquoted each captured
parameter again. A tag, user or category name holding a literal percent escape, such as
`sample%20tag`, was therefore looked up as another name (`sample tag`) by the web client
and the importer alike, and an encoded slash could split a parameter. Decide where to
fix it, as importer T-009 asked, and fix it.

### Acceptance criteria

- A name that both clients encode once with `encodeURIComponent` reaches its handler
  unchanged, including percent escapes, an encoded slash and non-ASCII text.
- Routing and query strings otherwise behave as before.
- A test drives the encoding and the release's server, Waitress, together.

### Closure — 2026-12-10

**Decision (under the maintainer's delegation):** fix it in the server. Both clients
already encode each name once; only the server's second decode was wrong, and no client
can encode around it reliably on every stack.

**Outcome:** `_route_path` in `server/szurubooru/rest/app.py` routes on the raw request
target Waitress passes as `REQUEST_URI` (origin or absolute form, query removed, any
`SCRIPT_NAME` prefix removed), so the existing single `unquote` of each captured parameter
is the only decode. Under a WSGI server without `REQUEST_URI`, the decoded `PATH_INFO` is
escaped again first, which gives the same single decode. The "path not found" error now
quotes the path as requested, still encoded. Every route pattern was checked: their fixed
parts are ASCII letters, digits and hyphens, which neither client encodes. The web client
builds every API path with `formatApiLink`, which encodes each part once; none is
escaped beforehand.

**Tests:** `server/szurubooru/tests/rest/test_app_paths.py` (20) runs the application
behind a real Waitress server on loopback and sends request lines as a client encodes
them: twelve names (percent escapes, a bare `%`, encoded slashes, spaces, `?`, `#`, `+`,
backslash, non-ASCII), an encoded slash between two parameters, a query string and the
not-found message; and, without Waitress, a server lacking `REQUEST_URI`, an absolute-form
target and a `SCRIPT_NAME` prefix. With the previous dispatcher, 7 fail. The testing
image now installs Alpine's `py3-waitress`, the package the release image runs. The full
server suite passes offline: 1591 passed, 10 skipped, 1 xfailed. black 23.1.0, isort
5.12.0 and flake8 6.0.0 are clean on the changed files.

**Development instance:** after `dev/nekomaru-dev up` (smoke 15 passed), tags named
`t021_sample%20tag`, `t021_a/b`, `t021_100%` and `t021_ü%C3%BC` were created, read,
updated and deleted through nginx and Waitress by their encoded paths, each with its
literal name; a missing user `nobody%20here` is reported under that name.

**Review:** part of the maintainer's combined review.

### Review round 1 correction — 2026-12-10

**F001** ([review](reviews/T-021.md#round-1)): the mount prefix was cut off the raw path
by comparing it, escaped again, with the start of the raw path. A first segment that only
began with the prefix was cut inside the segment, and a prefix spelled with an escaped
unreserved character was left in place. The WSGI server matched SCRIPT_NAME on the decoded
path, so the raw path's leading segments are now compared one by one with SCRIPT_NAME's,
each decoded first; the rest keeps its raw spelling for the one decode. A path not under the
prefix is left as it is. Tests: `/%61pi/echo/a%2Fb` under `/api` routes with the name
`a/b`, and `/apiecho/x` under `/api` is not found where it used to route to `/echo/x`.
Both fail against the previous comparison.

---

<a id="t-022"></a>

## T-022 — Close the High findings the combined review left open

**Status:** Complete; approved in its own review (round 4, the final pass)
**Completed:** 2026-12-10
**Owner:** Implementer
**Phase:** 1 (follow-up to the combined review; not a Phase 1 deliverable)
**Depends on:** T-008, T-017
**Relevant context:** [T-008-F003 and T-008-F005](reviews/T-008.md#round-2),
[T-017-F001](reviews/T-017.md#round-2); SEC-001; ARCHITECTURE §6a
**Risk:** Medium — sandbox availability, the outbound address policy and tag
categorization
**Required checks:** server suite, lint on changed files; independent review

### Scope

The three High findings round 2 of the combined review left open below the final-round
threshold, under the maintainer's delegation.

### Acceptance criteria

- A sandbox run that ends at its time limit before the relay's start marker is a failed
  start: after a passed probe it disables yt-dlp until the next probe is due.
- A library scan counts as complete only when `ldd` listed every library, and only a
  complete scan is kept. A failure of the scan is told apart from the errors musl's `ldd`
  prints after listing everything.
- The deprecated IPv6 site-local range (`fec0::/10`) is refused without configuration.
- When normalization and alias merging both apply, a tag takes the known type whose name
  came first in the submitted list.
- Each correction has a test that fails without it.

### Implementation record — 2026-12-10

- **T-008-F003, start timeouts.** `_kill` returns what the sandbox wrote to stderr. A run
  that times out without the start marker raises `_StartFailed`, so `extract_url`
  invalidates availability as it does for a start without the marker. A timeout after
  the marker stays an extraction error.
- **T-008-F003, library scans.** In the server image, musl's `ldd` exits 127 for 167 of
  the 174 files scanned, after listing every library: run on its own, a Python extension
  module lacks the interpreter's symbols. Scanned on its own, a library that a wheel
  bundles (the Pillow AVIF and HEIF plugins) cannot find the bundled libraries beside it
  either. `_shared_libraries` accepts exactly these two errors, the second only when the
  library is in the same directory, which is bound whole. Any other error, a failure that
  prints nothing, or a library listed as `not found` returns None. `_runtime_binds` then
  keeps nothing, as before.
- **T-008-F005.** `fec0::/10` is in `_ALWAYS_REFUSED`, which the guarded fetch and the
  proxy share.
- **T-017-F001.** `Plan.type_positions` records where in the submitted list each known
  type's name was, also when a later spelling's type fills an earlier untyped one.
  `apply` merges aliases by the smallest position, not by the order of `Plan.typed`.

**Tests:**
- `tests/func/test_video_downloader.py`:
  - a fake bubblewrap that hangs before the marker (a failed start), and one that hangs
    after it (an extraction error);
  - a start that runs out of time after a passed probe, which disables the downloader;
  - `ldd` answers: relocation errors only (complete); a missing library, an unreadable
    file, glibc's `not found` and an unexplained failure (each incomplete); a bundled
    library beside the one needing it (complete);
  - an incomplete scan is not kept;
  - this image's real scan is complete and kept.
- `tests/func/test_fetch.py`: `fec0::1` and `feff:ffff::1` refused.
- `tests/api/test_post_tag_import.py`, through the post edit handler:
  - an untyped first spelling, an alias typed `artist`, then a later spelling typed
    `character`: the tag goes to `artist`;
  - the same with the spelling's type first: the tag goes to `character`.

**Mutation check:** against the previous source, 9 of the 15 new tests fail. The 6 that
pass on both are guards: the timeout after the marker, the accepted `ldd` output, the
scan not kept, the real scan and the second tag order.

**Checks:** the full server suite offline in a fresh testing image: 1629 passed, 10
skipped (network tests), 1 xfailed. The real-sandbox tests ran there. black, isort and
flake8 are clean on the changed files.

**Development instance,** rebuilt at `62372910`: `/api/info` reports `videoDownloader`
true and the smoke test passes 15 of 15. Inside the server container the probe passed in
0.2 s, the library scan was complete and kept (44 binds), and yt-dlp found an archive.org
sample video's MP4 through the sandbox in 1.9 s.

### Review round 1 correction — 2026-12-10

[T-022-F001](reviews/T-022.md#round-1): the missing-library exception accepted any file
of that name beside the library needing it, including a library bound on its own outside
the directories bound whole. The sibling was then absent from the sandbox, and the scan
was kept.

- `_runtime_binds` computes the covered files before scanning: the files it scans from
  the directories bound whole whose real path, after symbolic links, is also inside one
  of them. Such a file is in the sandbox at the same path, and its own scan lists its
  libraries.
- `_shared_libraries` accepts musl's missing-library error only when the sibling's path
  is a covered file. Any other sibling makes the scan incomplete, so nothing is kept.

**Tests** (`tests/func/test_video_downloader.py`):
- the sibling check alone: a covered sibling (complete), and an existing sibling that is
  not covered (incomplete);
- through `_runtime_binds` over a synthetic runtime:
  - a bundled library in a directory bound whole keeps the scan;
  - a bundled sibling that is a symbolic link to a file outside that directory is not
    kept;
  - a library outside the directories bound whole, whose existing sibling ldd cannot
    load, is not kept.

The fake-ldd test that ignored its arguments now accepts the second one.

**Mutation check:** against `62372910`, 4 of the 6 new or changed tests fail. The covered
sibling test fails only because the old function takes one argument. The two that pass
on both are guards: the bundled library in a directory bound whole, and the incomplete
scan not kept.

**Checks:**
- The full server suite offline in a fresh testing image: 1633 passed, 10 skipped
  (network tests), 1 xfailed. This image's real scan is still complete and kept.
- black, isort and flake8 are clean on the changed files.
- This image has no symbolic links in its Python directories.

**Development instance,** rebuilt at `7a446633`: `/api/info` reports `videoDownloader`
true and the smoke test passes 15 of 15. Inside the server container the library scan
was complete and kept (44 binds, 0.2 s), the probe passed, and `extract_url` returned the
same archive.org sample's MP4 in 13.2 s, including its probe from a fresh process.

### Review round 2 correction — 2026-12-10

[T-022-F001](reviews/T-022.md#round-2) stayed open for two path cases that still let an
incomplete bind list be kept:
- a covered sibling whose final target was inside a directory bound whole, reached
  through a link outside it;
- a needing library that musl named by its run-path spelling. Read lexically, a link
  followed by `..` pointed at a different directory.

The listed libraries had the same weakness: `_shared_libraries` normalized every path
ldd gave. In the testing image, 6 of the 51 distinct paths ldd lists are spelled with
`..`, from `$ORIGIN/../…` run paths and `/usr/lib/../lib`.

- **Covered files** are the scanned files with no symbolic link anywhere in their path:
  not a link, and their real path equal to their path.
- **The sibling exception** applies only when ldd names the needing library by a
  normalized path, without `.`, `..` or doubled separators. The sibling beside it
  must be covered. Nothing is normalized before the comparison.
- **Every library path ldd lists** is kept as spelled. `_runtime_binds` builds the
  bind list, then checks each spelling with `_opens_alike`, which follows it part by
  part:
  - Each directory it passes through, including one it leaves by `..`, must be a real
    directory here, not a link. It must also be present in the sandbox: a directory
    bound whole, inside one, or a parent of a bind destination.
  - A file inside a directory bound whole must be a regular file.
  - Any other file must be bound on its own. Only such a file may be a link here,
    because bubblewrap resolves the link when it binds it.
  - A file under a later mount (`/etc/ssl/certs`, `/dev`, `/tmp`, the sandbox's own
    directory) does not count.
  - Any spelling that fails leaves the scan unkept.

In the testing image every directory in a listed path is a real directory, and all 10
missing-library errors name the needing library by a normalized path.

**Tests** (`tests/func/test_video_downloader.py`). The round 1 tests through
`_runtime_binds` are replaced by a synthetic runtime whose ldd listing uses the loader's
spellings (`…/pkg/../pkg.libs/…` and `…/lib/../lib/…`):
- the wheel layout keeps the scan and binds the outside library;
- seven layouts leave it unkept:
  - a sibling linked outside;
  - a sibling linked through a link outside (round 2's first case);
  - a needing library spelled through a link and `..` (round 2's second case);
  - a listed library spelled through a link and `..`;
  - a listed library spelled through a directory the sandbox lacks;
  - a library under a later mount;
  - a library bound on its own with an unbound sibling;
- the sibling check alone rejects a needing library spelled with `..`.

**Mutation check:** against `7a446633`, with the test copy tolerating that the old
module has no `_MOUNTED_AFTER`, 6 of the 9 new tests fail. The 3 that pass on both are
guards: the wheel layout, the sibling linked outside and the unbound sibling, which
round 1 already fixed.

**Checks:**
- The full server suite offline in a fresh testing image: 1639 passed, 10 skipped
  (network tests), 1 xfailed. The real scan, which includes musl's `..` spellings, is
  still complete and kept.
- black, isort and flake8 are clean on the changed files.

**Development instance,** rebuilt at `96d5205b`: `/api/info` reports `videoDownloader`
true and the smoke test passes 15 of 15. Inside the server container, `extract_url` from
a fresh process returned the archive.org sample's MP4 in 2.3 s, probe included. The scan
was complete and kept with 44 binds, and a second scan took 0.2 s.

### Review round 3 correction — 2026-12-10

[T-022-F001](reviews/T-022.md#round-3) stayed open because the later mounts were
applied only to a path's final file:
- a directory a later mount covers could still be traversed and left by `..`;
- a covered sibling under a later mount could still qualify for the exception.

- `_hidden(path)` says whether a mount made after the runtime's binds covers a path.
  `_MOUNTED_AFTER` also names `/etc/ssl/cert.pem`, the CA link `_bwrap_command`
  makes.
- `_opens_alike` rejects a spelling that passes through a hidden directory, as well
  as one that ends at a hidden file.
- Covered files exclude hidden ones.
- A scan whose bind list has a hidden destination is not kept.

**Tests** (`tests/func/test_video_downloader.py`):
- Two more unkept layouts:
  - a listed library spelled through a hidden directory and out of it by `..`;
  - a covered sibling under a later mount.
- A directory bound whole under a later mount leaves the scan unkept even when no path
  ldd gives leads there.
- Every mount `_bwrap_command` adds after the runtime binds is covered by `_hidden`.
  An option the test does not classify fails it.

**Mutation check:** against `96d5205b`, all 4 new tests fail. The later-mount case from
round 2 passes on both.

**Checks:**
- The full server suite offline in a fresh testing image: 1643 passed, 10 skipped
  (network tests), 1 xfailed. The real scan is still complete and kept.
- black, isort and flake8 are clean on the changed files.

**Development instance,** rebuilt at `90151b71`: `/api/info` reports `videoDownloader`
true and the smoke test passes 15 of 15. Inside the server container, `extract_url` from
a fresh process returned the archive.org sample's MP4 in 6.0 s, probe included. The scan
was complete and kept with 44 binds.

### Closure — 2026-12-10

The independent review approved T-022 in round 4
([record](reviews/T-022.md#round-4)). That was the final pass the maintainer authorized,
with Critical as the closure threshold. T-022-F001 is resolved, which closes T-008-F003,
T-008-F005 and T-017-F001. In the shipped testing image, all 52 library paths musl lists
were read inside the real sandbox, and each matched its contents on the host.

**Accepted limit, under the maintainer's delegation: T-022-F002 (Medium).**
- **Cause:** the `ldd` listing parser assumes file names without whitespace.
- **Effect:** a library whose file name contains a space is left out of the listing, so a
  scan can be kept without its bind. That library then fails to load in the sandbox,
  which makes the downloader unavailable. It never widens what the sandbox can reach.
- **Extent:** no shared library in the testing image or the release server image has
  such a name (checked 2026-12-10).

Pushed with the maintainer's approval on 2026-12-10 (`ed3b60a6`).

---

<a id="t-023"></a>

## T-023 — Write WEB_SPEC for the Sticker identity and homepage

**Status:** Complete; approved with follow-ups in its own review (round 3, the final pass)
**Completed:** 2026-12-10
**Owner:** Planner
**Phase:** 3
**Depends on:** [PRD-001](DECISIONS.md#prd-001); the maintainer's accessibility target
**Relevant context:** REQ-040 to REQ-046; `client/css/colors.styl`, `client/html/home.tpl`
**Risk:** Low — documentation

### Acceptance criteria

- `docs/WEB_SPEC.md` specifies:
  - the theme's colours for light and dark, each with its role;
  - the type scale, and the self-hosted fonts with their licence;
  - the shared components: navigation (including its phone menu), buttons, inputs and
    cards;
  - each homepage section and where its data comes from;
  - the layout at desktop and phone widths;
  - what signed-out visitors see;
  - the accessibility target and how each new or changed view is checked against it.
- Every colour pair used for text is listed with its measured contrast ratio, and each
  meets the target.
  - *Clarified 2026-12-10, after review round 2:* the list is WEB_SPEC §3 with its appendix
    of rendered pairs, measured by the §9 checks.
  - Control boundaries and focus indicators are measured too, against 3:1.
  - Tag and pool category names count as text. Because no single colour reaches 4.5:1 in
    both themes, the theme shows each category colour at a lightness that does (§3).
  - Text drawn over post images is listed, not measured, because the image under it
    varies.
- The homepage shows nothing beyond `GET /api/info` and searches the viewer can already
  run.

### Implementation record — 2026-12-10

[WEB_SPEC](../WEB_SPEC.md) is written. It covers:
- the accessibility target, WCAG 2.2 AA, which the maintainer accepted on 2026-12-10;
- the light and dark tokens, with every text and boundary pair measured (§3);
- the fonts, the shared components and the homepage's sections with their data sources;
- the layout, the brand assets and the NEKO-001 browser matrix.

REQ-046 and PRD-001 record the target. The AGENTS context table now points to WEB_SPEC.

### Corrections for review round 1 (implementer, 2026-12-10)

Review: [reviews/T-023.md](reviews/T-023.md#round-1).

- **T-023-F001:** [WEB_SPEC](../WEB_SPEC.md) now covers the rendered form states.
  - §2 adds tokens for placeholders, invalid and valid fields, and the current-page chip.
  - §3 lists their pairs: placeholders, text and placeholder on both validation fills,
    both borders against the surface and their own fill, and the current-page chip and
    outline.
  - §3 no longer claims to list every rendered pair. The rendered sweep in §9 measures
    what the browser draws, which is how the two missed pairs were found.
  - §5 specifies the validation states, the focus ring on marked fields and the
    current-page treatment.
  - §9 now requires:
    - every combination visited, with its outcome recorded;
    - a rendered-contrast sweep in each combination;
    - a form pass covering login, registration and account editing in both themes, with
      focused invalid and valid fields;
    - an accessible-name check;
    - the homepage route-change and resize check.
- **T-023-F002:** §6 now says the deployment's anonymous privileges decide what signed-out
  visitors see. It gives the outcome under the development template and under upstream's
  shipped defaults.
- **The 84 combinations of round 1:** the 88 combinations minus login while signed in at
  both widths and in both themes. Those 4 were skipped because opening the login page
  signs the user out (upstream's `LoginController` calls `api.forget()`). Round 2 visits
  all 92 and signs in again after that page.

The checks this plan specifies ran for T-024 and T-025; their results are recorded there.

### Corrections for review round 2 (implementer, 2026-12-10)

Review: [reviews/T-023.md](reviews/T-023.md#round-2). T-023-F002 was resolved there.

- **T-023-F001 (narrowed):**
  - WEB_SPEC now records the measured rendered pairs.
    [Appendix A](../WEB_SPEC.md#rendered-pairs) lists 69 distinct pairs, each with its
    lowest ratio and where it was seen. Every pair appeared in both browsers. The only
    three below target are the T-026 exception.
  - [Appendix B](../WEB_SPEC.md#focus-indicators) records the focus indicators.
  - The acceptance criterion now says how category colours and text over images are
    treated. Category names count as text and are shown in per-theme colours, made by
    T-024 below. Text over images is listed rather than measured, and none was found.
  - §9 adds control-boundary contrast and a keyboard focus pass over 18 pages, with every
    indicator measured.
  - The new checks found two failures besides the review's, both corrected under T-024:
    the phone menu button had no focus ring, and checked boxes in dark measured 2.95:1.
  - They also found an upstream control the theme does not change: the post list's safety
    toggles. They are now [T-026](TASKS.md#t-026), listed as the one known exception.

### Closure — 2026-12-10

The independent review approved T-023 with follow-ups in round 3
([record](reviews/T-023.md#round-3)), the final pass authorized under the maintainer's
delegation. T-023-F001 and T-023-F002 are resolved.

**Accepted limit, under the maintainer's delegation: T-023-F003 (Medium).** The post
list's safety toggles are an upstream control the theme does not change. They have no
accessible name or exposed state, and their fills measure 1.29:1 to 2.00:1 on the light
ground. WEB_SPEC §9 lists them as the one known exception. [T-026](TASKS.md#t-026)
tracks them.

Pushed with the maintainer's approval on 2026-12-10 (`7d8bd616`).

<a id="t-024"></a>

## T-024 — Bring the Sticker theme and brand assets into the client

**Status:** Complete; approved with follow-ups in its own review (round 3, the final pass)
**Completed:** 2026-12-10
**Owner:** Implementer
**Phase:** 3
**Depends on:** T-023
**Relevant context:** PRD-001; REQ-040, REQ-043 to REQ-045
**Risk:** Medium — restyles every view through the shared colour variables

### Acceptance criteria

- The two fonts are self-hosted under the SIL Open Font License, with their licence files,
  and their addition is stated with a reason.
- `client/css/colors.styl` and the shared styles carry the theme for light and for
  `.darktheme`, as WEB_SPEC specifies.
- The header shows the logo. A favicon set made from a simplified mark replaces the
  current favicon.
- Every main view (post list, post, upload, tags, pools, comments, users, settings) still
  works and stays readable in both themes, checked in the development instance (REQ-044).

### Implementation record — 2026-12-10

- **Theme:** `client/css/nekomaru-theme.styl` layers the theme over upstream's styles.
  `build.js` bundles it last, and upstream's view styles keep their layout.
  `client/css/colors.styl` takes the WEB_SPEC §2 values under its existing names, plus
  the new roles.
  - Link colours use zero-specificity `:where()` selectors, so the tag and pool category
    colours, which are single-class rules added at run time, still win.
  - Upstream uses the muted colour in 18 places, some without a dark-theme counterpart.
    Its old mid-grey read on both grounds, but no colour reaches 4.5:1 on both pale sky
    and navy, so the theme adds the dark values. Icon links lose upstream's half opacity,
    which put them under 3:1.
  - Buttons get an explicit focus ring: upstream sets `outline: 0` on them with a more
    specific selector.
- **Fonts:** Fredoka and Nunito, variable WOFF2, Latin and Latin Extended subsets plus
  Nunito italic for Latin; 150 KB in all. They are in `client/fonts/` with their OFL
  licence files.
  - The reason for the new dependency: PRD-001's rounded type, served by the instance
    itself so no outside font service sees visitors.
  - The files come from the Google Fonts API, and the licences from the google/fonts
    repository, on 2026-12-10.
- **Brand assets:** derived from the maintainer's logo, with the alpha of its
  near-opaque body pixels raised to fully opaque.
  - `logo.png` and `logo-small.png`.
  - The favicon, a draft simplified mark: the cat's face and paws in a rounded square.
  - `app.png` and `splash.png`, from which the build generates the web-app icons and
    splash screens.
  - The manifest is named Nekomaru, and the theme colour is the accent blue.
- **Navigation:**
  - The Home item shows the small logo, and keeps "Home" as its accessible name. On
    phones it shows the text.
  - The settings item had no accessible name, because its title was only an icon. It now
    carries "Settings": hidden visually on desktop, shown beside the icon in the phone
    menu.
  - The phone menu's instance name stays on one line.
- **`index.htm`:** declares `lang='en'`, the new theme colour and the 64 px favicon.

**Checks:**
- The client image builds. prettier 2.7.1 and eslint 8.33.0 are clean on `client/js`.
- Contrast: every pair in WEB_SPEC §3 measured, plus the disabled input, the dark input
  border and the autocomplete highlight. All pass.
- **Browser matrix** (WEB_SPEC §9) in headless Chrome and headless Firefox against the
  development instance: 84 combinations in each browser, all rendered, none with horizontal scrolling.
  - Covered: 11 views, at 375 and 1280 px, light and dark, signed in as a regular user and
    signed out.
  - Upload, pools, comments, users, help and settings were reviewed by eye in both
    themes. Tag colours keep their categories in dark.

### Corrections for review round 1 (implementer, 2026-12-10)

Review: [reviews/T-024.md](reviews/T-024.md#round-1). Both findings were reproduced before
being corrected (see the self-test under Checks).

- **T-024-F001, cause:**
  - Upstream's `form.show-validation .input input:invalid` and `:valid` rules set
    `outline: 0`. At specificity (0,3,2) they beat the theme's `:focus-visible` (0,1,0).
  - Their light fills sat under the theme's dark-theme text colour, giving 1.06:1.
  - The homepage placeholder kept the browser default `#757575`: 3.77:1 on the dark
    input.
- **T-024-F001, correction** (`nekomaru-theme.styl`, `colors.styl`):
  - The theme restores the ring on marked fields at equal specificity; it is bundled
    last.
  - Dark marked fields get their own borders and fills, and text keeps the theme's text
    colour in both themes.
  - The light borders now reach 3:1: `#FCC` becomes `#C42B2B`, and `#D3E3D3` becomes
    `#2B7A3D`.
  - Placeholders use the muted colour at full opacity.
- **T-024-F002:**
  - On its own page, an Account, Register or Log in chip inverts: navy with white text in
    light, the active-tab fill with a pink outline in dark.
  - Every current-page pill also gets a 2 px inset outline.
  - `TopNavigationView.activate` sets `aria-current="page"` on the current link and
    removes it from the others.

**Checks** (development instance; headless Chrome over CDP, headless Firefox over WebDriver
BiDi):
- The client image builds. eslint 8.33.0 is clean on the changed files, and prettier 2.7.1
  is clean on them except `post_content_control.js`. That file keeps upstream's unformatted
  lines from `4b6b231f`, which this change does not touch.
- **Rendered-contrast sweep** (WEB_SPEC §9): 92 combinations in each browser, with 2,088
  (Chrome) and 2,073 (Firefox) text runs, values and placeholders measured.
  - None is below target, and none scrolls horizontally.
  - Signed in, all 46 rendered. Signed out, under the development policy, 18 rendered
    (home, help, login, settings) and 28 showed the permission message.
  - Opening login while signed in signed the user out, 4 times in each browser, and the
    harness signed in again.
  - Instance data: three tag categories in the development data measure under 4.5:1 on
    the light ground of the tag list. They are artist `#E57373` (2.70), character
    `#81C784` (1.82) and copyright `#BA68C8` (3.22). These are administrator settings, and
    they pass in dark.
- **Form pass**, both browsers and both themes:
  - forms: login, account editing, and registration;
  - for registration, self-registration was enabled on the development instance for the
    run, then restored, and no account was created;
  - at each state, the focused field showed a 3 px ring, at 5.16:1 in light and 8.11:1 in
    dark;
  - no text or placeholder was below target;
  - the homepage search, reached by keyboard, shows its ring in both themes.
- **Self-test:** with the reviewed build's rules put back in the page, the same checks
  report the missing ring, 1.06:1 for the invalid field and 3.77:1 for the placeholder.
- **Navigation:**
  - the current link has `aria-current="page"`, and no other link has it;
  - the current Log in or Account chip is navy with white text in light, and `#22355A`
    with light text and a pink outline in dark;
  - the other chips are unchanged.
- The matrix sweeps ran before a prettier line wrap in `home_view.js`. The form, name,
  resize, registration and self-test passes ran after the image was rebuilt from the
  final tree.

### Corrections for review round 2 (implementer, 2026-12-10)

Review: [reviews/T-024.md](reviews/T-024.md#round-2). T-024-F001 and T-024-F002 were
resolved there. Under the maintainer's delegation, T-024-F003 goes into round 3 alongside
the High findings of T-023 and T-025, as the final pass.

- **T-024-F003:** upstream marks focus in compact tag and pool lists with an inset shadow
  in the main colour, which measured 2.95:1 in dark. The theme now uses the dark focus
  pink there, at 8.11:1, keeping an inset ring because the lists clip overflow.
- **Phone menu button** (found by the new focus pass): upstream's
  `nav.buttons ul :focus { outline: 0 }` also covered the button, so it had no focus
  indicator. The theme's focus rule now includes it.
- **Checked boxes and radios in dark** (found by the new control check): upstream draws
  the checked border and mark in the main colour, 2.95:1 on the dark panel. Upstream's
  lighter main colour had passed. In dark they now use the link colour, `#7CC4FA`, for
  the checked, hovered and focused states, but not when disabled.
- **Category colours,** decided under the maintainer's delegation:
  - No single colour reaches 4.5:1 on both the light ground and the dark surface: it would
    need a luminance of at most 0.16 for one and at least 0.26 for the other.
  - `client/js/util/category_colors.js` gives each theme the category's hue and saturation
    at the nearest lightness reaching 4.5:1 on that theme's binding background.
  - `tags.js` and `pools.js` now emit one rule per theme. The dark rule uses
    `:where(.darktheme)`, so specificity stays as upstream's.
  - A value the browser does not parse as an opaque colour keeps upstream's single rule.
  - The development categories become `#CA2626`, `#357637` and `#9F40AF` in light. In
    dark they become `#E78080`, `#81C784` (unchanged) and `#C786D3`.

**Checks** (development instance rebuilt from the final tree; Chrome over CDP, Firefox
over WebDriver BiDi):
- eslint 8.33.0 and prettier 2.7.1 are clean on the new and changed files.
- **Rendered sweep with control boundaries:** 92 combinations in each browser, with 2,352
  (Chrome) and 2,337 (Firefox) measurements.
  - No failures, and no horizontal scrolling.
  - The safety toggles are listed as the T-026 exception: 3 toggles in light, at 1280 and
    375 px.
  - Signed in, 46 rendered; signed out, 18 rendered and 28 showed the permission message.
- **Focus pass:** 954 stops in Chrome and 950 in Firefox, over 18 pages and both themes.
  Every stop had an indicator of at least 2 px reaching 3:1, the lowest being 4.24:1.
- **Form and registration passes**, both browsers and themes: every ring check and
  contrast sweep passed. Self-registration was enabled on the development instance for
  the run, then restored to `nobody`; no account was created.
- **Self-test**, with the earlier rules put back in the page:
  - the earlier failures are reported: the missing ring, 1.06:1, and 3.77:1;
  - upstream's dark compact-tag shadow is reported at 2.95:1;
  - the phone menu button without its outline is reported as having no indicator.
  - The checked-box failure was reported by the run before its correction (2.95:1 on
    account editing and settings).
- **Development data added** for the focus pass: the tag `focus_check`, which implies
  `sample_artwork` and suggests `pepper_and_carrot`, and the pool `focus_check_pool` with
  post 181.

### Closure — 2026-12-10

The independent review approved T-024 with follow-ups in round 3
([record](reviews/T-024.md#round-3)), the final pass. T-024-F001 to T-024-F003 are
resolved.

**Accepted limit, under the maintainer's delegation: T-024-F004 (Medium).** The colour
validators accept non-opaque values such as `transparent` and `#0000`. Those keep
upstream's raw rule, which can make a category label unreadable. [T-027](TASKS.md#t-027)
tracks a readable fallback.

Pushed with the maintainer's approval on 2026-12-10 (`7d8bd616`).

<a id="t-025"></a>

## T-025 — Implement the homepage

**Status:** Complete; approved with follow-ups in its own review (round 3, the final pass)
**Completed:** 2026-12-10
**Owner:** Implementer
**Phase:** 3
**Depends on:** T-024
**Relevant context:** PRD-001; REQ-042 to REQ-046; `client/js/views/home_view.js`
**Risk:** Medium — the first page every signed-in user sees

### Acceptance criteria

- The homepage renders PRD-001's layout from WEB_SPEC:
  - the logo, and a search using the existing syntax;
  - the featured post and the statistics from `GET /api/info`;
  - recent uploads through the existing post search, under the viewer's privileges and
    content-safety settings;
  - quick links to the main areas.
- It works at desktop and phone widths, in light and dark themes.
- It passes the accessibility checks for the chosen target and the browser matrix in
  TESTING.
- Signed-out visitors see nothing new.

### Implementation record — 2026-12-10

- `home.tpl` renders, in order:
  - the logo as the `h1`, with the instance's name as alternative text;
  - the search, with a visible label, tag completion and the existing submit behaviour,
    then links to all posts and to the search help;
  - the featured post card (`home_featured_post.tpl`) beside the statistics
    (`home_stats.tpl`, a `dl`) and the quick links, each under its own privilege;
  - the recent uploads (`home_recent_posts.tpl`);
  - the footer.
- Without a featured post, the statistics and quick links share the row.
- `home_controller.js` asks for the 12 newest posts through `PostList.search` with the
  fields `id` and `thumbnailUrl`, only when the viewer may list posts. That search
  applies the viewer's safety settings exactly as the post list does. A failed search
  leaves one line in that section.
- The featured post keeps upstream's post content control, now sized to the card's width.
- The footer no longer repeats the statistics, and credits szurubooru. Its build link
  points to the fork's commits, since the version string is a fork commit.
- No new API endpoint or response field.

**Checks:**
- Homepage screenshots at 1280, 375 and 320 px, light and dark, signed in and out, in
  Chrome and Firefox; no horizontal scrolling at any width.
- Signed out, the development instance's anonymous rank shows the logo and the statistics
  only, as upstream's footer did.
- In the development instance, sample posts were uploaded with free artwork
  (Pepper&Carrot by David Revoy, CC BY 4.0), and one was featured, to check the card with
  a real wide image.
- **Keyboard pass**, in Chrome, light and dark:
  - 36 stops in a logical order, each with a 3 px focus ring: the navigation, search,
    links, featured caption, quick links, every recent post and the footer;
  - every homepage target is at least 24 px, except links inside a sentence (the
    caption's user and post links, the footer links), which WCAG 2.5.8 exempts.

### Corrections for review round 1 (implementer, 2026-12-10)

Review: [reviews/T-025.md](reviews/T-025.md#round-1). Both findings were reproduced before
being corrected.

- **T-025-F001:**
  - `PostContentControl` takes an optional text alternative. `post_content.tpl` uses it as
    the image's `alt`, and as the accessible name of a video or Flash object.
  - The alternative is empty unless given, so the post view is unchanged.
  - The homepage passes "Post #<id>, tagged <tags>": underscores read as spaces, at most
    20 tags, then "and <n> more". The viewer can already read the post and its tags on
    the post's page.
- **T-025-F002 had three causes:**
  1. The homepage's size callback looked up `.post-container` live. It now uses the node
     captured when the control was made.
  2. `PostContentControl` tried to unsubscribe a fresh arrow function, so its callback
     stayed registered for good. It now keeps the function it registered and removes that
     one. This also releases the post view's callback when a post is left.
  3. `optimized_resize` reset its "running" flag only after every callback returned, so
     one throwing callback blocked all later resizes. It now resets first and runs each
     callback on its own, logging any error.

**Checks** (headless Chrome, development instance, final tree):
- **Accessible names**, both themes, signed in and out:
  - the featured image's name is "Post #181, tagged pepper and carrot, sample artwork";
  - the homepage logo's name is the instance's name;
  - the navigation logo is ignored, and the Home and Settings links are named "Home" and
    "Settings".
  - Signed out, the development policy shows no featured post.
- **Lifecycle:**
  - Home with the featured post, then Help through the navigation, then a resize to 375 px
    and back: no script errors.
  - Three more Home and Help visits, then four resizes: no errors.
  - The post view then refits on a resize to 900 px, at the same 535 px as a fresh load
    at that width.
  - Back on Home, the featured card refits from 829 to 296 px.
- Not run against the reviewed build: the review reproduced F002 there. The self-test
  under T-024 covers the stylesheet findings only.
- Contrast, form and matrix results for the homepage are under T-024.

### Corrections for review round 2 (implementer, 2026-12-10)

Review: [reviews/T-025.md](reviews/T-025.md#round-2). T-025-F002 was resolved there.

- **T-025-F001 (narrowed),** decided under the maintainer's delegation: featured artwork
  must be tagged. Tags are how the collection describes artwork, and nothing else
  describes an untagged post.
  - The post view's feature action loads the saved post. If it has no tags, the action
    refuses with: "Tag this post and save it before featuring it: the homepage describes
    featured artwork by its tags."
  - The homepage does not show the featured card for a featured post without tags. This
    covers tags removed later and posts featured through the API.
  - The alternative-text function no longer has an untagged branch.

**Checks** (Chrome, development instance, final tree):
- An untagged post (#6) featured through the API (HTTP 200): in both themes, the homepage
  showed no featured card or media. The container was empty, and the statistics and
  quick links shared the row.
- The feature action on #6 showed the refusal above. On the tagged #181 it reached the
  server, which answered "Post 181 is already featured."
- The featured post was restored to #181 and checked afterwards.
- The accessible names, the lifecycle sequence and the homepage contrast passed again (see
  T-024).

### Closure — 2026-12-10

The independent review approved T-025 with follow-ups in round 3
([record](reviews/T-025.md#round-3)), the final pass. T-025-F002 is resolved, and
T-025-F001 is resolved for untagged posts.

**Accepted limit, under the maintainer's delegation: T-025-F003 (Medium).**
- The feature action can read cached tags after another session has edited the post.
- A tag made only of underscores gives an empty description once underscores become
  spaces.
- [T-028](TASKS.md#t-028) tracks both.

Pushed with the maintainer's approval on 2026-12-10 (`7d8bd616`).

---

<a id="t-026"></a>

## T-026 — Make the post list's safety filter buttons accessible

**Status:** Complete; review correction accepted under the maintainer's delegation
**Completed:** 2026-12-10
**Owner:** Implementer
**Phase:** 3
**Depends on:** T-024
**Relevant context:** `client/html/posts_header.tpl`,
`client/js/views/posts_header_view.js`, `client/css/post-list-view.styl`; WEB_SPEC §1 and §9
**Risk:** Low — one upstream control on the post list

Found on 2026-12-10 by the control-boundary check added in T-024's round-2 corrections. The
controls are upstream's, and the theme does not change them.

The post list's three safety toggles are coloured squares without text:
- they have no accessible name, and their on or off state is not exposed;
- on the light theme their fills measure 1.29:1 to 2.00:1 against the ground, below
  1.4.11's 3:1;
- their state is shown only by the strength of the fill.

### Acceptance criteria

- Each toggle has an accessible name (Safe, Sketchy, Unsafe) and exposes its state with
  `aria-pressed`.
- Its boundary and its on or off state reach 3:1 against the adjacent colours in both
  themes, and the state is not conveyed by colour alone.
- Keyboard operation and the existing shortcuts keep working.
- The WEB_SPEC §9 checks pass without the exception for these toggles.

### Implementation record — 2026-12-10

- `posts_header.tpl`: each toggle is a `<button type='button'>` named Safe, Sketchy or
  Unsafe. It carries `aria-pressed` and an `aria-hidden` check icon. It keeps upstream's
  `data-safety`, `mousetrap` and `disabled` classes, so upstream's handling and styles
  still apply.
- `posts_header_view.js`: the click handler uses `currentTarget`, so a click on the icon
  toggles the button. It keeps `aria-pressed` in step with the `disabled` class.
- `nekomaru-theme.styl`:
  - every toggle has a 2 px outline in the sticker outline colour: 14.44:1 on the light
    ground, 13.24:1 on the dark one;
  - a shown rating has its safety colour and the check mark, with text at least 8.99:1
    (light) and 9.79:1 (dark);
  - a hidden rating has no fill, muted text and no check mark;
  - the selectors match upstream's specificity, and the theme is bundled last.
- **Phone width:** upstream's header never wraps. Firefox does not break at the
  template's `<wbr>` under `nowrap`, so the wider labelled toggles scrolled the 375 px
  post list sideways. The header's search form now wraps at 1000 px and below, and each
  toggle and link stays on one line.

**Checks** (Chrome, development instance, final tree):
- Both themes at 1280 and 375 px: names, `aria-pressed`, the check mark matching the
  state, outline and text contrast as above, and no horizontal scrolling.
- Accessibility tree: `button "Safe" pressed=true`, `button "Sketchy" pressed=true`,
  `button "Unsafe" pressed=false`.
- Mouse: a click toggles a rating, and so does a click on its icon. Keyboard: Tab reaches
  each toggle; Space and Enter toggle it.
- Upstream's shortcuts still work: `p` focuses the first post, `q` the search field.

**Regression for T-026 to T-028** (WEB_SPEC §9, Chrome and Firefox, the same build):
- **Rendered and control sweep:** 92 combinations in each browser, with 2,388 and 2,383
  measurements. No failures and no horizontal scrolling. The safety-toggle exception is
  removed from the check.
- **Appendices:** Appendix A now has 65 distinct pairs, all meeting their target and seen
  in both browsers. Appendix B has 962 focus stops in Chrome and 958 in Firefox, all with
  an indicator.
- **Other passes:**
  - forms and registration in both browsers, with self-registration enabled on the
    development instance for the run, restored to `nobody`, and no account created;
  - accessible names, the resize lifecycle, the self-test and the untagged-featured
    check.
- eslint 8.33.0 is clean on the changed files. prettier 2.7.1 is clean on them, apart from
  upstream's existing lines in `post_main_controller.js`.

### Correction for review round 1 (implementer, 2026-12-10)

Review: [reviews/T-026.md](reviews/T-026.md#round-1), the final pass the maintainer
designated.

- **T-026-F001:** above 1000 px the header still kept the search and bulk forms on one
  line. With the wider toggles, an administrator's "Mass edit safety" and "Mass delete"
  ran off the page from 1024 to 1150 px.
  - The theme now lets the whole `.post-list-header` wrap between controls at every width.
    Each toggle, link, submit button and button stays on one line.
  - At 1024 px the two bulk editors move to a second row. A regular user's header still
    fits one row on desktop.

**Checks** (development instance, final tree):
- **Header widths, administrator and regular user,** in Chrome and Firefox at 320, 375,
  800, 1000, 1001, 1024, 1050, 1100, 1150, 1200, 1280 and 1440 px: no horizontal
  scrolling, and no header control ends outside the viewport.
- **The rest of the T-026 checks and the regression**, rerun on this build:
  - rendered sweep: 2,388 and 2,378 measurements, no failures;
  - focus: 962 and 960 stops, all passing;
  - forms, accessible names, resize, self-test and the untagged-featured check.
- Appendices A and B are regenerated: 65 pairs, unchanged.


### Closure — 2026-12-10

The independent review ([record](reviews/T-026.md#round-1)) was the final pass the
maintainer designated. It verified the toggles' names, states, keyboard operation and
shortcuts, and requested one change: T-026-F001 (Medium).
- The correction above was checked by the implementer in Chrome and Firefox.
- It was accepted under the maintainer's delegation without a further independent review.

Pushed with the maintainer's approval on 2026-12-10 (`d32641dd`).

<a id="t-027"></a>

## T-027 — Keep translucent category labels readable

**Status:** Complete; approved in its own review (round 1, the final pass)
**Completed:** 2026-12-10
**Owner:** Implementer
**Phase:** 3 (follow-up to T-024)
**Depends on:** T-024
**Risk:** Low — display rules for category text
**Review:** [T-024-F004](reviews/T-024.md#t-024-f004)

The colour validators accept transparent and alpha hex values. The browser keeps those
raw declarations, which can make a category label unreadable. The final review accepts
this limit for Phase 3 and records this follow-up.

### Acceptance criteria

- Category labels remain readable in both themes for accepted non-opaque colours such
  as `transparent` and `#0000`, using an accessible fallback while leaving the stored
  value and settings preview intact.
- The adjusted opaque colours retain their contrast and runtime specificity.
- The check covers real tag and pool labels with an opaque colour, a non-opaque colour,
  and the default value. WEB_SPEC describes the resulting fallback.

### Implementation record — 2026-12-10

- `category_colors.js`: a value that is not an opaque colour now gets no rule. Before, it
  kept upstream's raw rule.
  - That covers a value the browser rejects (such as `default`) and one with any
    transparency (`transparent`, `#0000`, `#ff000080`).
  - Its names take the theme's link colour, like the default category's.
  - The canvas parse already rejected translucent values, so opaque colours keep their
    adjusted rules and `:where(.darktheme)` specificity.
- The stored value, and the settings page's field and preview, are untouched.
- WEB_SPEC §3 describes the fallback.

**Checks** (Chrome, development instance, final tree):
- **Fixtures:** tag categories `focus_clear` (`transparent`), `focus_zero` (`#0000`),
  `focus_alpha` (`#ff000080`) and `focus_opaque` (`#81c784`), each with a tag; pool
  categories `focus_clear` and `focus_opaque`, each with a pool; and the default
  categories.
- **Labels on the tag list, the pool list and post 180**, in both themes:
  - non-opaque and default names show the link colour, 4.67:1 in light and 9.22:1 in
    dark;
  - the opaque one shows `#357637` (5.00:1) in light and `#81C784` (8.64:1) in dark.
- **Runtime rules:** only the opaque fixtures get rules, two each.
- **Settings pages:** they show each stored value with its preview, for example
  `transparent` and `rgba(255, 0, 0, 0.5)`.


### Closure — 2026-12-10

The independent review approved T-027 in round 1, the final pass
([record](reviews/T-027.md#round-1)).

Pushed with the maintainer's approval on 2026-12-10 (`d32641dd`).

<a id="t-028"></a>

## T-028 — Check current descriptive tags before featuring artwork

**Status:** Complete; review corrections accepted under the maintainer's delegation
**Completed:** 2026-12-10
**Owner:** Implementer
**Phase:** 3 (follow-up to T-025)
**Depends on:** T-025
**Risk:** Low — client feature action and accessible label
**Review:** [T-025-F003](reviews/T-025.md#t-025-f003)

The client can check cached tags after another session edits the post. A nonempty list
of tags can also yield an empty description after underscores are turned into spaces.
The final review accepts these narrow limits and records this follow-up.

### Acceptance criteria

- The feature action checks the current saved tag list, including after another
  session adds or removes tags, and ignores unsaved edits in the current view.
- The action refuses when no tag supplies visible text after normalization. Home hides
  featured records in the same state, including a post whose only tag is `___`.
- A post with a descriptive tag is still eligible and has a nonempty description.
  The existing API contract and privilege checks remain in force.

### Implementation record — 2026-12-10

- **`client/js/util/featured_artwork.js` (new):** one rule for both the homepage and the
  feature action.
  - A tag is descriptive if it leaves visible text once underscores are read as spaces,
    with whitespace, control and format characters and combining marks removed.
  - The pattern is a `RegExp` object with Unicode property escapes, so the build's Babel 6
    leaves it alone.
  - It builds the alternative text from descriptive tags only.
- **`home_view.js`** hides the featured card for a post without a descriptive tag.
- **`post_main_controller.js`** reads the post with `{ noCache: true }`, so it gets the
  saved state now, not the client's cached copy or unsaved edits.
- **`api.js`:** `get` takes a `noCache` option, which asks the server even when a response
  is cached and caches the new one. No server or API change.

**Checks** (Chrome, development instance, final tree; the fixture post #5 is tagged only
`___`):
- **#5, featured through the API (HTTP 200):** in both themes, Home shows no featured
  card. The feature action on #5 refuses it.
- **Another session's edits:**
  - another session tagged the untagged #4 after the view had loaded it; the action then
    featured it;
  - another session removed #179's tags after load; the action refused.
  - Both posts and the featured post were restored afterwards.
- **Unsaved tags:** a tag typed but not saved on the untagged #3 did not count; the action
  refused.
- **A described post:** on #181 the action reached the server ("Post 181 is already
  featured"), and Home names its image "Post #181, tagged pepper and carrot, sample
  artwork". Firefox shows the same alternative text.
- **Unit check:** `___`, `_<zero-width space>_` and a lone combining mark are not
  descriptive. `__a__` and `a__b` are, read as "a" and "a b", and a list over 20 tags is
  cut short.

### Corrections for review round 1 (implementer, 2026-12-10)

Review: [reviews/T-028.md](reviews/T-028.md#round-1), the final pass the maintainer
designated.

- **T-028-F001:** the fresh read bypassed the client's cache, but not the browser's HTTP
  cache. A response a proxy marked cacheable could still be reused stale. With
  `noCache`, `api.js` now:
  - adds a `_fresh` query parameter that has not been used before, so the browser cannot
    answer from its HTTP cache;
  - sends `Cache-Control: no-cache` and `Pragma: no-cache`, so caches on the way
    revalidate.
  - The result is still stored under the stable key. The API ignores the extra parameter.
- **T-028-F002:** U+2800 (Braille pattern blank) and U+3164 (Hangul filler) passed the
  visibility rule.
  - The rule now also removes default-ignorable characters, which include U+3164,
    U+115F, U+1160 and U+FFA0, and removes U+2800.
  - Eligibility and the alternative text still share the one filter.
  - A character that only some fonts draw blank cannot be detected; WEB_SPEC §6 says so.

**Checks** (Chrome, development instance, final tree):
- **HTTP cache:** a local proxy in front of the instance marked post responses
  `Cache-Control: private, max-age=600`.
  - The view of #179 loaded through it, then another session removed #179's tags.
  - Control: a plain request for the view's URL returned the old two tags from the
    browser's cache, with no request reaching the proxy.
  - The feature action sent `/api/post/179?_fresh=…` through the proxy, saw no tags and
    refused. The tags were restored afterwards.
- **Blank tags:** #6, tagged only `⠀` (U+2800) and then only `ㅤ` (U+3164), was
  featured through the API.
  - In both themes Home showed no featured card, and the feature action refused it.
  - The featured post and #6 were restored.
- **Unit check:** U+2800, U+3164, U+115F, U+1160, U+FFA0, U+180E, U+034F, U+00AD, U+200B
  and U+3000 alone are not descriptive. `ㅤa`, `cat` and `ア` are.
- The T-028 eligibility checks and the regression under T-026 pass again on this build.

### Closure — 2026-12-10

The independent review ([record](reviews/T-028.md#round-1)) was the final pass the
maintainer designated. It requested two changes: T-028-F001 and T-028-F002 (both Medium).
- The corrections above were checked by the implementer.
- They were accepted under the maintainer's delegation without a further independent
  review.

Pushed with the maintainer's approval on 2026-12-10 (`d32641dd`).

---

<a id="t-032"></a>

## T-032 — Evaluate gallery-dl as a fallback for sites without a resolver

**Status:** Cancelled before it started
**Completed:** 2026-12-10
**Owner:** Researcher
**Phase:** 4
**Depends on:** T-008, T-022
**Relevant context:** [DEC-006](DECISIONS.md#dec-006); REQ-026 to REQ-028, REQ-036;
[SEC-001](DECISIONS.md#sec-001); upstream PR #727; AGENTS §7 (dependencies)
**Risk:** Low — an evaluation; it changes no behaviour

The maintainer wants gallery-dl considered as a fallback behind the dedicated resolvers.
This task finds out whether that can be done within the project's rules, and recommends.

### Acceptance criteria

A written evaluation in this record answers:
- **Confinement:** can gallery-dl run inside the yt-dlp sandbox and filtering proxy, with
  every request it makes passing the guarded fetch rules (REQ-026, REQ-027)?
- **Site control:** how the fallback is limited to sites the instance allows, so it can
  never fetch from an extension-only site (REQ-036). An allow-list set in configuration
  is the expected shape.
- **Terms:** for each site proposed for the allow-list, what its terms and API rules say.
- **Tags:** what gallery-dl reports per site, whether types are available, and how that
  maps to REQ-030 and REQ-031.
- **Order:** how it sits with the resolvers and yt-dlp, and which errors the user sees.
- **Cost:** its size, licence (GPL-2.0), release cadence, how a version is pinned, and what
  upstream PR #727 teaches.

It ends with a recommendation to adopt, adopt with limits, or decline. The maintainer
decides; an adoption becomes its own task.

### Cancellation — 2026-12-10

The maintainer imports only from sites Phase 4 already covers, and traces images found
elsewhere to their Pixiv or Danbooru source. So a fallback would serve no site in use.
gallery-dl was declined ([DEC-006 amendment](DECISIONS.md#dec-006-gallery-dl)), and this
evaluation was not started.

---

<a id="t-015"></a>

## T-015 — Implement the Gelbooru resolver

**Status:** Cancelled after implementation
**Completed:** 2026-12-10
**Owner:** Implementer
**Phase:** 4 (moved from Phase 1 by the maintainer, 2026-12-10)
**Depends on:** T-017
**Relevant context:** REQUIREMENTS §4 future scope (deferred from REQ-029); REQ-030,
REQ-031; REQ-021 to REQ-028 as they apply to Gelbooru;
the API key and user ID Gelbooru may require are instance configuration, never committed

### Acceptance criteria

From [ARC-001](DECISIONS.md#arc-001) as amended and [ARCHITECTURE §6a](ARCHITECTURE.md#arch-url-import-design):

- The Gelbooru resolver joins the registry: the post request and the tag-type requests carry the configured key, bound to the API origin; tag types are fetched in requests of at most 100 names within a URL length limit, checked for completeness, and a failed or partial lookup imports the rest with `null` types and reports it; without a configured key the link fails with an error that says so; the response format and type codes are verified against the live API with an account.
- Offline tests with synthetic answers cover the exact hosts and post route, the ID
  grammar and an invalid ID on the post route, look-alikes, an omitted original, a
  refused, rate-limited, slow and malformed answer, an API redirect, and a checksum
  mismatch where a checksum applies.
- With synthetic markers as configured values, no marker reaches a media request, log,
  error, exception or response.
- Every Gelbooru API request counts in the limiter, and a 429 starts the shared cooldown.
- A Gelbooru post imports end to end in the development instance with its tags under the
  tag rules, and importing it again is refused as a duplicate.

### Implementation record — 2026-12-10

`server/szurubooru/func/sources/gelbooru.py` joins the registry. `gelbooru.com`
`/index.php` with exactly one each of `page=post`, `s=view` and `id=<id>` is a post URL;
a missing or repeated selector or an invalid ID there is an error. Without
`url_import.sites.gelbooru.user_id` and `api_key`, a link fails with "Importing from
Gelbooru needs settings this instance does not have." before any request, and Gelbooru
is not listed in `importSites`. With them, the post request and the tag-type requests (at
most 100 names and about 1,800 characters of names each) carry the key in the query
string, as Gelbooru documents, to the API origin only, with no redirects; neither the key
nor the user ID appears in an error, a log or a media request. Type codes 0, 1, 3, 4 and
5 map to general, artist, copyright, character and meta; a name a type request did not
answer gets no type, and the preview then says `typesIncomplete`, which the upload page
shows. `md5` is checked.

Tests: `tests/func/test_sources_gelbooru_zerochan.py`, with synthetic answers shaped
after Gelbooru's documentation. In the development instance an unconfigured Gelbooru link
is refused with that error.

**Not verified:** the live response format and type codes, and an end-to-end import, both
of which need the account values in the development instance's configuration.

### Cancellation — 2026-12-10

The maintainer decided on 2026-12-10 that Gelbooru stays extension-only
([DEC-006](DECISIONS.md#dec-006), REQ-036). Gelbooru's terms of service, read that day,
forbid using "any automated process to retrieve or index any portion of the site", except
public search engines. The resolver was never configured with an account, so it refused
every link and was never verified live. Its review ([round 1](reviews/T-015.md#round-1))
was blocked on that verification and was not completed.

[T-033](TASKS.md#t-033) retired the resolver, its configuration keys and its tests.
Gelbooru links are now refused before any request, with a message that points to the
browser extension.

The status before cancellation read: "Blocked; to be cancelled by T-033", followed by the
reason above.

---

<a id="t-016"></a>

## T-016 — Implement the Zerochan resolver

**Status:** Complete; approved in its own review (round 2)
**Completed:** 2026-12-11
**Owner:** Implementer
**Phase:** 4 (moved from Phase 1 by the maintainer, 2026-12-10)
**Depends on:** T-017
**Relevant context:** REQUIREMENTS §4 future scope (deferred from REQ-029); REQ-030,
REQ-031; REQ-021 to REQ-028 as they apply to Zerochan;
the User-Agent with a Zerochan username that its API requires is instance configuration,
never committed

### Acceptance criteria

From [ARC-001](DECISIONS.md#arc-001) as amended and [ARCHITECTURE §6a](ARCHITECTURE.md#arch-url-import-design):

- The Zerochan resolver joins the registry: requests carry the User-Agent Zerochan requires, built from the configured username and bound to the API origin; without a configured username the link fails with an error that says so; tags arrive with `null` types and normalized names; the meaning of `hash` and the answer for a missing entry are established against the live API, and `hash` is used as a checksum only if it is the file's MD5.
- Offline tests with synthetic answers cover the exact hosts and post route, the ID
  grammar and an invalid ID on the post route, look-alikes, an omitted original, a
  refused, rate-limited, slow and malformed answer, an API redirect, and a checksum
  mismatch where a checksum applies.
- With synthetic markers as configured values, no marker reaches a media request, log,
  error, exception or response.
- Every Zerochan API request counts in the limiter, and a 429 starts the shared cooldown.
- A Zerochan post imports end to end in the development instance with its tags under the
  tag rules, and importing it again is refused as a duplicate.

### Implementation record — 2026-12-10

`server/szurubooru/func/sources/zerochan.py` joins the registry. `www.zerochan.net` and
`zerochan.net` `/<id>` are post URLs (other single segments are tag pages and are not
recognized); a malformed ID there is an error. The API is asked at `www.zerochan.net`,
because `zerochan.net` only redirects there. Without `url_import.sites.zerochan.username`,
a link fails with "Importing from Zerochan needs settings this instance does not have."
before any request; with it, the API request carries the User-Agent
`Nekomaru - <username>` that Zerochan's rules require, and media requests carry the
general User-Agent. Tags arrive without types and are normalized by the tag rules; the
upload page lists them under "no type".

**Established on 2026-12-10:** `hash` is the MD5 of the full file (it matched a downloaded
file), so it is checked; a missing entry is HTTP 404 with an empty JSON object.

Tests: `tests/func/test_sources_gelbooru_zerochan.py`, renamed
`tests/func/test_sources_zerochan.py` when T-033 removed the Gelbooru tests. In the
development instance an unconfigured Zerochan link is refused with that error.

**Not verified:** an end-to-end import, which needs the username in the development
instance's configuration.

### End-to-end import — 2026-12-10

The maintainer's Zerochan username was set as `url_import.sites.zerochan.username` in the
development instance's local configuration only, which git ignores. Then, through the
upload page in headless Chrome, signed in as a regular user:

- **Preview:** a public Zerochan entry showed 27 tags, all under "no type", all ticked.
- **Upload:** it succeeded with "Posts uploaded. Imported tags: 25 created, 27 left in
  the default category."
  - The post is a 2976 × 4055 image of 5,707,035 bytes.
  - Its source is the entry's `www.zerochan.net` URL.
  - The file's MD5 was checked against Zerochan's `hash` field.
  - Two of the 27 tags already existed. All 27 are in the default category, as REQ-030
    requires for tags without a type.
- **Again:** importing the same link was refused with "Post already uploaded", and only
  one post has that source.
- The test post was deleted afterwards. The 25 tags it created remain in the development
  data.
- The server and web logs do not contain the username.

For production, the same key is set in the instance's configuration at deployment.

### Closure — 2026-12-11

The independent review approved T-016 in round 2 ([record](reviews/T-016.md#round-2)).
Round 1 had found its offline behaviour sound and waited for the end-to-end import with
the maintainer's Zerochan username, recorded above.

At deployment, production needs `url_import.sites.zerochan.username` in its
configuration. The username is never committed.

Pushed with the maintainer's approval on 2026-12-11 (`7d0d44c5`).

---

<a id="t-029"></a>

## T-029 — Apply tag implications on the server

**Status:** Complete; approved in its own review (round 1, the final pass)
**Completed:** 2026-12-11
**Owner:** Implementer
**Phase:** 4
**Depends on:** T-017
**Relevant context:** REQ-037; [DEC-006](DECISIONS.md#dec-006); upstream #556 and #664;
`server/szurubooru/func/tags.py`, `server/szurubooru/func/posts.py`,
`server/szurubooru/func/tag_import.py`; the web client's tag input, which adds implied
tags itself today
**Risk:** Medium — changes what every post create and update stores

Only the web client's tag input adds implied tags today. Uploads from the extension, URL
imports and direct API calls get none.

### Acceptance criteria

- When tags are added to a post through the API, the server also adds every tag they
  imply, following implications of implications, and stops safely on a cycle.
- This holds for post creation and update, for URL import with tag import on, and for the
  companion extension, each shown by a test.
- Removing a tag does not remove tags it implied, as in the web client today.
- The web client shows the same result as before: no tag is added twice, and its preview
  of implied tags still matches what is saved.
- Bulk operations and tag merges keep their current behaviour, or the difference is
  stated.

### Implementation record — 2026-12-11

The rule was decided under the maintainer's delegation as [ARC-002](DECISIONS.md#arc-002)
and is described in [ARCHITECTURE](ARCHITECTURE.md#arch-implied-tags).

**Server.** `posts.update_post_tags` now adds every tag implied by a named tag the post
did not have before the request. `tags.get_implied_tags` follows implications breadth
first and visits each tag once, so a cycle ends.
- Tags the post already had bring no implications, so an implied tag removed earlier
  stays removed.
- Removing a tag never removes what it implied.
- Post creation, post edits, URL import and the extension's uploads all use this
  function, so one change covers every path.

**Web client.** The tag input still adds implied tags as the user types. One difference
showed in the development instance. A user adds a tag, removes one of its implied tags
in the same edit, and saves. The server keeps the implied tag, but the edit page went on
showing the list without it. The edit page now redraws its tag list from the stored tags
after a save or a merge (`TagInputControl.refresh`). That edge case is the only
difference from before (ARC-002), and removing the tag in a later edit sticks.

**Unchanged, as stated in ARC-002:**
- tag merges (shown by a test);
- changes to a tag's implications, which do not touch posts;
- bulk tagging, which already sends implied tags;
- the tag-import report, which covers the submitted tags only.

**Tests.**
- `tests/func/test_post_tag_implications.py` (10):
  - implications of implications, and a cycle;
  - no duplicates, including through an alias;
  - new tags bring none;
  - only added tags bring implications;
  - removal keeps implied tags;
  - a tag added again brings them again;
  - traversal through a tag already present;
  - breadth-first order;
  - tag merges unchanged.
- `tests/api/test_post_tag_implications.py` (7), through the real create and edit
  paths:
  - post creation and a post edit;
  - URL import with tag import;
  - the extension's request fields;
  - the web client's request with implied tags already listed;
  - no `tags:create` needed;
  - the post snapshot.
- **Negative controls:**
  - with the previous `update_post_tags`, 12 of the 17 fail; the 5 that pass check
    unchanged behaviour;
  - applying the implications of every submitted tag fails the two tests of that rule.
- Server suite: 1735 passed, 10 skipped, 1 xfailed, both against PostgreSQL 19 and the
  image's own PostgreSQL.
- Client: prettier and eslint pass on the changed lines.
  `post_edit_sidebar_control.js` already failed prettier at the baseline on one other
  line, which was left alone.

**Development instance** (checked on 2026-12-11):
- **API:**
  - test tags in a chain, character implies copyright implies franchise;
  - an upload with the extension's fields got all three;
  - an edit that removed the implied tags kept them removed;
  - adding another tag brought none back;
  - a client-style full list was stored once.
- **Edit page, in headless Chrome:**
  - adding the character tag listed copyright and franchise;
  - the save stored exactly that list, and the page showed it;
  - removing franchise before saving: the server kept it, and the page then showed it.
- The test posts and tags were deleted.

### Closure — 2026-12-11

The independent review approved T-029 in round 1, the final pass
([record](reviews/T-029.md#round-1)).

Pushed with the maintainer's approval on 2026-12-11 (`7d0d44c5`).

---

<a id="t-030"></a>

## T-030 — Import Safebooru links through Danbooru's API

**Status:** Complete; approved in its own review (round 1, the final pass)
**Completed:** 2026-12-11
**Owner:** Implementer
**Phase:** 4
**Depends on:** T-009
**Relevant context:** REQ-033; `server/szurubooru/func/sources/danbooru.py`; T-009's
record, which found that Safebooru's own API refuses anonymous requests (HTTP 403)
**Risk:** Low — one resolver's choice of API origin

Safebooru links are recognized today but asked at Safebooru's own API, which refuses them.

### Acceptance criteria

- A `safebooru.donmai.us` post URL imports the same post as its Danbooru URL, end to end
  in the development instance.
- Only a post Safebooru itself shows is imported. A post it filters out is refused with a
  message that says so. What Safebooru shows is checked against its current behaviour and
  recorded.
- Errors still name Safebooru for a Safebooru link. Danbooru links are unchanged.
- REQ-021 and REQ-023 to REQ-028 hold, with offline tests for success, a filtered post and
  a missing post.

### Implementation record — 2026-12-10

Built overnight under the maintainer's instruction to work through what needs no input.

**What Safebooru shows, as found on 2026-12-10:**
- `safebooru.donmai.us` answers programs only with a browser challenge ("Just a
  moment… Enable JavaScript and cookies", HTTP 403), so its behaviour cannot be read
  directly. The import does not try to get past that (REQ-025).
- Danbooru's `help:safe_mode` page, read through Danbooru's API, says: "Safe mode is a
  version of Danbooru that shows only rating:general posts. rating:sensitive,
  rating:questionable, and rating:explicit posts are completely hidden from view. Safe
  mode is accessible at https://donmai.moe or https://safebooru.donmai.us."
- REQ-033 now names `donmai.moe` as well, and the rule above.

**Changes:**
- `func/sources/danbooru.py`:
  - `safebooru.donmai.us` and `donmai.moe` post links are recognized with
    Danbooru's API as their origin, and the submitted link as their page.
  - The resolver refuses a safe-mode link whose post is not rated `g`, before any media
    request, with the new `PostNotShownError`: "Safebooru does not show post N; it shows
    only posts rated general."
  - Danbooru links are unchanged.
  - Errors for a Safebooru link still name Safebooru.
- ARCHITECTURE §6a and an [ARC-001 amendment](DECISIONS.md#arc-001-safebooru) record
  the change from "asked at the submitted host".

**Checks:**
- **Offline tests** (`tests/func/test_sources.py`):
  - both hosts, with and without query, fragment or trailing slash, are recognized;
    look-alikes and other ports are not;
  - a general post imports through `danbooru.donmai.us`;
  - posts rated `s`, `q`, `e`, missing, `G` or empty are refused, with no media request;
  - Danbooru links import whatever the rating;
  - a missing post and a refusal name Safebooru.
- The resolver, import-preview and source-rule tests pass: 188 passed.
- **Server suite:** 1670 passed, 10 skipped, 1 xfailed, on PostgreSQL 19 and on the
  image's own PostgreSQL. black, isort and flake8 are clean.
- **End to end** in the development instance, against the live sites, with a regular
  account:
  - a general-rated Danbooru post's `safebooru.donmai.us` and `donmai.moe` links both
    previewed as Safebooru with its 22 tags;
  - importing it through `donmai.moe` created a post with that link as its source;
  - the same post through `safebooru.donmai.us` was then "already uploaded";
  - Danbooru post 1, rated sensitive, was refused through its Safebooru link with the
    message above, in the preview and on upload.
  - The test post was deleted.

### Closure — 2026-12-11

The independent review approved T-030 in round 1, the final pass
([record](reviews/T-030.md#round-1)).

Pushed with the maintainer's approval on 2026-12-11 (`7d0d44c5`).

---

<a id="t-031"></a>

## T-031 — Implement the Konachan resolver

**Status:** Complete; approved in its own review (round 1, the final pass)
**Completed:** 2026-12-11
**Owner:** Implementer
**Phase:** 4
**Depends on:** T-014, T-019
**Relevant context:** REQ-034; ARC-001; `server/szurubooru/func/sources/yandere.py`
(Moebooru); REQ-021 to REQ-028 and REQ-030 to REQ-032
**Risk:** Low to medium — a second site on an engine already supported

### Acceptance criteria

- Konachan's terms and API rules are read first and recorded with their date. If they
  forbid automated retrieval, the task stops and reports.
- Post page URLs on Konachan's exact host names resolve through its API to the original
  file, with tags and their types, sharing yande.re's Moebooru code where it applies.
- Its visibility filter, rate limit and errors are handled as for yande.re (T-019).
- Offline tests cover success, failure, malformed responses and the security rules. One
  import is verified end to end in the development instance.

### Implementation record — 2026-12-10

**Konachan's terms and API rules, read on 2026-12-10:**
- **Terms of service** (`konachan.com/static/terms_of_service`, and the wiki page of the
  same name): they cover accounts, uploads, prohibited content and copyright notices.
  They say nothing about automated retrieval or API use.
- **API help** (`/help/api`, Moebooru 1.13.0+update.3): the API exists "to make scripting
  easy". It documents logging in for actions that change data, which reading does not
  need. It states no rate limit.
- **robots.txt** (the same on both hosts): only Cloudflare's content-signal preamble. It
  sets no signal and has no rules.
- **Hosts:** `konachan.net` is Konachan's safe mode. Its API answered an empty list for
  an explicit post that `konachan.com` returned, and for a search of posts rated
  questionable. `www.konachan.com` and `www.konachan.net` serve the same sites.

Nothing forbids the resolver, so the task went ahead.

**Shared Moebooru code.** yande.re's resolver moved to `func/sources/moebooru.py`, which
takes the site's name and a map of accepted hosts to API origins. `yandere.py` and the
new `konachan.py` are thin wrappers over it. yande.re's behaviour and tests are
unchanged.

**Konachan** (`func/sources/konachan.py`):
- **Hosts:** `konachan.com` and `konachan.net`, each also with `www.`, on `/post/show/<id>`
  with at most one title segment, as for yande.re.
- **Where it asks:** each link is asked at its own site, `konachan.com` or
  `konachan.net`, with `filter=1`. The `www.` hosts are asked at the bare host. The page
  kept as the post's source is that site's `/post/show/<id>`.
  - A `konachan.net` link to a post not rated safe is therefore "Konachan post N was not
    found or is not visible to this instance.", as it is on that site.
- **Rate limit:** both hosts share the limiter key `konachan`, at a 1 s interval as for
  yande.re, with the shared cooldown on HTTP 429 or 503.
- **Checksum and tags:** `md5` is checked. Tag types pass through by name, as for
  yande.re. A sample of 100 recent posts had general, artist, copyright, character,
  style and circle. A type without a category of that name goes to the default category,
  unless `url_import.type_categories` maps it.

**Test fixtures.** The fake web's TLS certificate had to name the Konachan hosts, and its
CA key had been discarded. A new throwaway CA reissued all three test certificates, with
its key discarded again. The booru certificate drops the retired Gelbooru hosts.

**Tests** (`tests/func/test_sources_konachan.py`):
- post URLs on all four hosts, with their origins and pages;
- look-alikes, other routes, ports and a media URL not recognized;
- invalid IDs refused before any request;
- an import with typed tags, the API and media on the link's host, and the page as
  Referer;
- `konachan.net` links asked at `konachan.net`;
- an empty answer is "not visible", and `filter=1` is sent;
- deleted, restricted, mismatched, 401, 403, 404 and 500 answers;
- malformed, oversized and redirected answers;
- checksum mismatch, and a malformed checksum ignored;
- a 429 cooling down both hosts, and the shared limiter key;
- `importSites` lists `konachan`.

Server suite: 1718 passed, 10 skipped, 1 xfailed, both against PostgreSQL 19 and the
image's own PostgreSQL.

**Development instance** (checked on 2026-12-10, through the API):
- **Previews:** `konachan.com`, `konachan.net` and `www.konachan.com` post 1 each showed
  its 8 tags with their types. Artist, character and copyright tags were planned for
  those categories, and general tags for the default.
- **Upload:** `konachan.net` post 1 uploaded as a 1280 × 1024 image of 364,870 bytes.
  Its MD5 matched Konachan's, and its tags went to those categories.
- **Duplicate:** the same post through `konachan.com` was refused with "Post already
  uploaded". The test post was then deleted.
- **Safe mode:** `konachan.net` post 411685, rated explicit, was refused as "not found or
  not visible".
- **Upload page:** in headless Chrome, the preview showed "Importing Konachan post 1",
  with its tags grouped under Artist, Copyright, Character and General.
- **yande.re,** through the shared code: a post preview still showed its typed tags.

**Records.** ARCHITECTURE §6a and DATA_SOURCES list Konachan. ARCHITECTURE also no longer
says Zerochan's `hash` waits on T-016, which confirmed it as the file's MD5.

### Closure — 2026-12-11

The independent review approved T-031 in round 1, the final pass
([record](reviews/T-031.md#round-1)).

Pushed with the maintainer's approval on 2026-12-11 (`7d0d44c5`).

---

<a id="t-033"></a>

## T-033 — Refuse unsupported page links clearly and retire the Gelbooru resolver

**Status:** Complete; approved with a follow-up in its own review (round 2, the final pass)
**Completed:** 2026-12-11
**Owner:** Implementer
**Phase:** 4
**Depends on:** T-015 (the code it retires)
**Relevant context:** REQ-036; [DEC-006](DECISIONS.md#dec-006);
`server/szurubooru/func/sources/`, `server/config.yaml.dist`; the upload page's error
display
**Risk:** Low — removes one unused resolver and adds refusals

### Acceptance criteria

- A Gelbooru or Pixiv post page link submitted for import is refused before any request
  is made to that site. The message names the site and points to the companion extension.
- A page link that no resolver handles and that is neither direct media nor a yt-dlp
  source ends in a clear message, not the generic download error. The message says that
  page links from that site are not supported, and suggests the direct image link, file
  upload or the companion extension ([DEC-006 amendment](DECISIONS.md#dec-006-gallery-dl)).
- Twitter/X links and direct media URLs keep today's behaviour (REQ-022).
- The Gelbooru resolver, its configuration keys and its tests are removed. T-015 moves to
  COMPLETED_TASKS as Cancelled, with this reason.
- Exact host names are matched. Tests cover both sites and a look-alike host.

### Implementation record — 2026-12-10

**Extension-only sites.** `sources.EXTENSION_ONLY` lists `gelbooru.com`,
`www.gelbooru.com`, `pixiv.net` and `www.pixiv.net`. `sources.recognize` refuses those
hosts before any resolver runs, so neither the preview nor an upload makes a request.
The message (`ExtensionOnlySiteError`) is: "This instance does not import Gelbooru page
links, because Gelbooru's terms forbid automated retrieval. Import the post with the
Nekomaru Importer browser extension while viewing its page, or upload the file."
- Hosts are compared exactly, after the guarded fetch's URL rules lowercase them.
- Media hosts such as `img3.gelbooru.com` and `i.pximg.net` are not listed, so a direct
  media link behaves as before (REQ-022).

**Pages no site resolves.** `net.download` now checks what it fetched. A result with no
media signature and either an HTML content type or a body starting `<!doctype html` or
`<html` is refused with `UnsupportedPageError`:
- "Page links from example.com cannot be imported. Paste the link of the image itself,
  upload the file, or use the Nekomaru Importer browser extension while viewing the
  page."
- On a supported site's host, such as a yande.re tag search, the first sentence is
  instead "This yande.re link is not a post page the instance can import."
- When yt-dlp ran and could not extract, the same message replaces its error. When
  yt-dlp is unavailable, that is still what is reported. Content that is not a page and
  not media keeps today's error.

**Gelbooru retired.** Removed: `func/sources/gelbooru.py`, the `url_import.sites.gelbooru`
keys in `config.yaml.dist`, its fake-web hosts, and its tests. The Zerochan tests from the
shared file moved to `tests/func/test_sources_zerochan.py`. T-015 moved to COMPLETED_TASKS
as cancelled. The resolver interface's `types_complete` flag, and the upload page's
"types incomplete" note, are now unused. They are kept for later resolvers.

**Records.** ARCHITECTURE §6a and DATA_SOURCES describe the refusals and drop Gelbooru.
DATA_SOURCES had also kept two older errors, now corrected. It still described Safebooru
links as asked "at the submitted origin" (T-030 changed that). It still called Zerochan
"not yet verified end to end", which T-016's end-to-end import had settled.

**Tests.**
- `tests/func/test_unsupported_links.py`:
  - both sites and both host forms, with and without the post route, refused before
    any request;
  - look-alike hosts and media hosts not refused;
  - the page message by content type and by body;
  - the supported-site wording;
  - media labelled `text/html` still accepted;
  - unknown non-page content unchanged;
  - yt-dlp's extraction failure on a page;
  - yt-dlp unavailable.
- `tests/api/test_import_preview.py`: an extension-only link refused by the preview.
- `tests/func/test_net_download.py`: the yt-dlp fallback test now expects the page
  message.
- Server suite: 1671 passed, 10 skipped, 1 xfailed, both against PostgreSQL 19 and the
  image's own PostgreSQL.

**Development instance** (rebuilt from this tree; checked on 2026-12-10):
- **API:** Gelbooru and Pixiv post links are refused by the preview and by an upload,
  with the message above. `https://example.com/` and a yande.re tag search are refused
  with the page message, both for the regular user and for the administrator. The
  administrator's upload ran yt-dlp first.
- **Upload page:** in headless Chrome, the Gelbooru message appears on the link's row as
  soon as the link is added, and again on submit. The `example.com` message appears on
  upload.
- **Smoke test:** 15 passed, including a direct media URL upload.

### Review round 1 corrections — 2026-12-11

[T-033-F001](reviews/T-033.md#t-033-f001), the extension-only check covered neither every
spelling of a host nor every destination. Two changes:
- **Spellings:** the policy compares the host without a trailing root dot
  (`sources.extension_only_site`). Case, ports, user information and IDNA were already
  handled by the guarded parser.
- **Destinations:** the check is enforced where requests leave, not only on the link.
  - `fetch.fetch` takes `check_destination`, called with the URL and with each redirect
    target before it is requested.
  - A link import passes `sources.refuse_extension_only` for the URL yt-dlp prints, for
    the plain fetch of the link, for a site's API requests and for its media fetch. The
    media fetch lets the refusal through instead of turning it into a media error.
  - The yt-dlp sandbox proxy refuses these hosts for CONNECT and plain http.
  - Thumbnails and avatars (`resolve_posts` false) keep the rules of any other download,
    as REQ-022 asks.

[T-033-F002](reviews/T-033.md#t-033-f002) (Low) concerns a link in the T-015 review
record, which the reviewer owns, so it is not edited here. The file it pointed to is at
`server/szurubooru/func/sources/gelbooru.py` in `b977a55f`, the last commit before T-033.

**Tests.**
- `tests/func/test_unsupported_links.py`:
  - five more spellings refused before any request: root dot, upper case with root dot,
    explicit port, another port, full-width letters;
  - a redirect to `www.pixiv.net` or `gelbooru.com.` is not followed, the extension-only
    hosts being made reachable in the fake web so that only the policy can stop it;
  - a URL yt-dlp prints on such a host is not fetched;
  - a resolver's media fetch passes the refusal on;
  - a thumbnail is still fetched through such a redirect.
- `tests/func/test_video_downloader.py`: the proxy refuses five such requests, CONNECT and
  plain http, with the hosts reachable.
- **Mutation check:** against the previous `fetch.py`, `net.py`, `video_downloader.py`
  and `sources/__init__.py`, 11 of the new tests fail.
- **Results:** the server suite on PostgreSQL 19.0 and on the image's own PostgreSQL, both
  1767 passed, 10 skipped, 1 xfailed. black, isort and flake8 pass on the changed files.

### Closure — 2026-12-11

The independent review approved T-033 in round 2, the final pass
([record](reviews/T-033.md#round-2)), after the corrections to T-033-F001 above.
- T-033-F002 was resolved in the reviewer's own record.
- [T-033-F003](reviews/T-033.md#t-033-f003) (Medium) stays open as non-blocking: the
  video downloader's proxy checks only the connection's authority, with its own host
  parsing, and forwards a plain request's original `Host` header. It is tracked as
  [T-035](TASKS.md#t-035).

Pushed with the maintainer's approval on 2026-12-11 (`7d0d44c5`).

---

<a id="t-036"></a>

## T-036 — Clear the search result cache between tests

**Status:** Complete; approved in its own review (round 1)
**Completed:** 2026-12-11
**Owner:** Implementer
**Phase:** 5 (CI reliability)
**Depends on:** none
**Relevant context:** CI run 48839823537 for `7d0d44c5`, whose PostgreSQL 19 job failed
once and passed when run again; inherited from upstream
**Risk:** Low — tests only

### Problem

The search executor caches results under a key built from `id(self.config)`
(`search/executor.py`). Tests create a search configuration each, and Python can give a
new one the address of one already freed, so a test can be given another test's cached
results. `test_pool_search_config.py::test_escaping` received comments that way. The
search tests never clear the cache. In the server, each configuration lives as long as
the process, so its address is never reused.

### Scope

Clear the cache before each test (an autouse fixture in `tests/conftest.py`). The
executor's key stays as it is.

### Acceptance criteria

- The search configuration tests pass in any order. A test that caches a search under
  one configuration and then searches with a configuration created at the same address
  shows the cache cleared.

### Implementation record — 2026-12-11

- `tests/conftest.py`: an autouse fixture, `purge_cache_between_tests`, clears the cache
  before each test.
- `tests/test_cache_isolation.py`: the first test leaves an entry in the cache, the next
  finds it gone. The suite runs in one process, in file order, so the pair is
  deterministic; without the fixture the second fails.
- **Results:** the server suite on PostgreSQL 19.0 and on the image's own PostgreSQL, both 1794
  passed, 10 skipped, 1 xfailed; no test database was left on PostgreSQL 19.

### Closure — 2026-12-11

The independent review approved T-036 in round 1 ([record](reviews/T-036.md#round-1)):
real searches sharing a forced cache identity were isolated, and both orders of the search
suite passed.

---

<a id="t-035"></a>

## T-035 — Check the video downloader's proxy requests as the guarded fetch does

**Status:** Complete; approved in its own review (round 3)
**Completed:** 2026-12-11
**Owner:** Implementer
**Phase:** 4 (follow-up of T-033)
**Depends on:** T-033
**Relevant context:** [T-033-F003](reviews/T-033.md#t-033-f003) (Medium, non-blocking in
T-033's final pass); REQ-036; SEC-001
**Risk:** Medium — the outbound request policy

### Problem

The video downloader's proxy refuses the extension-only hosts (T-033) at the connection
it is asked to open. For CONNECT it parses the host itself, without the guarded URL
parser's full normalization. For plain HTTP it checks the authority of the absolute
request target, then forwards the request's original `Host` header, which can name
another host. Requests inside a CONNECT tunnel are not visible to it, as expected.

### Scope

Normalize CONNECT and plain HTTP destinations with the guarded parser's host rules, and
bind a plain request's forwarded `Host` to the checked authority, or refuse a request
whose `Host` differs.

### Acceptance criteria

- CONNECT and plain HTTP destinations are compared as the guarded fetch compares hosts:
  case, IDNA, a trailing root dot and a port.
- A plain HTTP request whose `Host` header differs from its checked target cannot reach
  another host through the proxy.
- Offline tests with the real proxy cover each case, and the `Host` case fails against
  the previous code.

### Implementation record — 2026-12-11

- **CONNECT:** `_connect_authority` reads the target with `fetch.parse_url`, as the guarded
  fetch reads a URL's authority (case, IDNA, no user information), and requires an
  explicit port of at most five digits and no path. Anything else gets 400 before any
  connection. The extension-only check and the address rules then apply as before.
- **Plain HTTP:** every `Host` header the client sent is dropped, and the request carries
  the checked authority as its `Host` (with the port only when it is not the default).
  This also fixes an inherited fault: a request with no headers at all was forwarded with
  an empty line after its request line, which ended its head early.
- **Tests** (`tests/func/test_video_downloader.py`, 9 more):
  - a request naming `www.pixiv.net` and `gelbooru.com` in its `Host` headers reaches the
    checked host as `Host: media.test`, its other headers kept;
  - a request without headers is sent with its `Host`;
  - CONNECT with user information, without a port, with a path, without a host or with a
    six-digit port is refused before any connection;
  - CONNECT to a host named in capitals still tunnels.
  - **Mutation check:** the previous proxy fails 4: both `Host` tests, the user
    information and the oversized port. The other refusals were already made, by the
    resolver or the earlier parsing.
- **Results:** the server suite on PostgreSQL 19.0 and on the image's own PostgreSQL, both 1794
  passed, 10 skipped, 1 xfailed; no test database was left on PostgreSQL 19. black,
  isort and flake8 pass.


### Review round 1 corrections — 2026-12-11

[Review round 1](reviews/T-035.md#round-1) found that the plain request's other header
fields went to the receiving server unchecked ([T-035-F001](reviews/T-035.md#t-035-f001)),
so the authority guarantee depended on how that server read malformed or ambiguous
fields.

- `_forwarded_fields` checks the request before any connection: the method is a token
  and the version HTTP/1.0 or HTTP/1.1; every field is a token, a colon and a value of
  visible characters and blanks (no blank before the colon, no folded line, no control
  character, no bare CR or LF); a request with `Transfer-Encoding`, or with more than
  one `Content-Length` or one that is not a number, is refused. Anything else gets 400.
- Fields are forwarded in one form, the name, `: ` and the trimmed value. `Host`,
  `Connection` and `Proxy-*` fields are dropped, and the checked authority is the one
  `Host`.
- **Tests** (13 more): ten malformed or ambiguous field sets and two malformed request
  lines are refused before any connection; well-formed fields with a length are
  forwarded trimmed. The round-1 proxy fails all 13.
- **Results:** the server suite on PostgreSQL 19.0 and on the image's own PostgreSQL, both 1814
  passed, 10 skipped, 1 xfailed; no test database was left on PostgreSQL 19. black,
  isort and flake8 pass.


### Review round 2 corrections — 2026-12-11

[Review round 2](reviews/T-035.md#round-2) resolved the header syntax and found that the
relay forwarded bytes after the request's declared body
([T-035-F002](reviews/T-035.md#t-035-f002)).

- `_forwarded_fields` also returns the body's length, `Content-Length` or 0. The request
  goes on with exactly that many bytes: those already read are cut at it, and `_relay`
  reads at most the rest from the client, then stops reading the client while the
  server's answer still comes back.
- **Tests** (3 more, with an upstream that records every byte it receives): bytes after a
  declared body, a second request after one without a body, and a body arriving in parts.
  The round-2 proxy fails the first two; the third passes on both.
- **Results:** the server suite on PostgreSQL 19.0 and on the image's own PostgreSQL, both 1814
  passed, 10 skipped, 1 xfailed; no test database was left on PostgreSQL 19. black,
  isort and flake8 pass.

### Closure — 2026-12-11

The independent review approved T-035 in round 3 ([record](reviews/T-035.md#round-3)):
the proxy enforces the declared body length across partial reads.

<a id="t-034"></a>

## T-034 — Write a post's replaced files only once the change commits

**Status:** Complete; approved in its own review (round 7)
**Completed:** 2026-12-11
**Owner:** Implementer
**Phase:** 1 (found during T-010's review; not a Phase 1 deliverable)
**Depends on:** T-010
**Relevant context:** inherited from upstream; [T-010 review round 2](reviews/T-010.md#round-2)
("Adjacent inherited data-integrity limit")
**Risk:** High — post media

### Problem

`after_update` (`func/posts.py`, `_sync_post_content`) writes a post's new content and
regenerates its thumbnail when the change is flushed, before the transaction commits.
The post's paths depend on its ID, the server secret and the file type. If a later
step rejects the edit and the transaction rolls back, the database keeps the old checksum
and type. When the new file has the same type, the old file is already overwritten at
the same path. The reviewer reproduced it through the post edit handler. It does not
depend on `delete_source_files`.

### Scope

Write replaced content, custom thumbnails and regenerated thumbnails so that a rollback
leaves the stored files as they were, using the same per-transaction approach as T-010's
deletions. Whether a new post's files also wait is decided in the task: within one
database a rolled-back insert's ID is not given out again, so its file is only unused
space.

It also clears any deletion entry still waiting when the outermost transaction ends,
which T-010's round 3 found after a savepoint closed out of order.

### Acceptance criteria

- An edit rolled back after its flush, at any point up to the commit, leaves the post's
  content and thumbnail files byte-for-byte as they were.
- A committed edit serves the new files, including when the type changes.
- Savepoints behave as in T-010: only the outermost commit makes the change.
- Tests with real commits cover rollback, a savepoint closed or rolled back, and a
  committed change; the previous code fails them.

### Implementation record — 2026-12-11

- **One queue of file changes.** T-010's queue of deletions becomes a queue of changes kept
  with the transaction that made them: `("delete", path)` or `("replace", staged, path)`.
  The rules are T-010's: a released savepoint hands its changes to the transaction it was
  begun in, only the outermost commit applies them, and any other end drops the
  transaction's own. Dropping a replacement removes its staged file.
- **Edits are staged.** `_sync_post_content(post, replace)` runs from `after_update` with
  `replace=True`: the new content, a new custom thumbnail and the generated thumbnail are
  written to `temporary-uploads/replace-<random>.dat` (not served, on the media volume,
  purged after an hour like old uploads), and removing a custom thumbnail is queued. The
  commit moves each staged file over the post's file with `files.replace` (`os.replace`).
  A failed move after the commit is logged.
- **The generated thumbnail** is made from the files as they will be: the custom thumbnail
  or the content just given, or else what an earlier flush of the same transaction
  staged, or else the stored file (`_pending_content`). `generate_post_thumbnail`, which
  `szuru-admin --regenerate-thumbnails` uses outside any transaction, still writes at once.
- **New posts** (`after_insert`, `replace=False`) are written at once, as before: their ID
  is never given out again, so a rollback leaves only unused files. In the server, whose
  sessions do not autoflush, a new post is inserted with its content, so its files are
  written then. A post inserted before its content is given, as in tests that autoflush,
  gets its files at the commit.
- **Transaction ends identified robustly.** Writing the tests showed that the test suite's
  savepoint listener begins a savepoint while the outermost transaction commits, so the
  current savepoint at `after_commit` was not the transaction committing, and the one it
  leaves behind was still named as the session's savepoint. Now `after_commit` only notes
  the commit, and `after_transaction_end`, which names the transaction ending, applies,
  hands on or drops its changes. A savepoint counts as current only if it belongs to the
  current outermost transaction.
- **Tests.**
  - `tests/func/test_post_file_replacement.py` (10), with real commits in a schema of its
    own:
    - an edit rolled back after its flush leaves every file byte for byte, staged files
      removed;
    - an edit through the post edit handler, rejected by a later step (an invalid safety
      after the tags step's flush), keeps the files and the checksum;
    - a committed edit replaces content and thumbnail, also of another type;
    - an edit in a savepoint closed or rolled back keeps the files; one in a released
      savepoint waits for the outer commit;
    - the generated thumbnail follows content staged by an earlier flush;
    - a removed custom thumbnail comes back with a rollback;
    - a new post has its files once flushed;
    - a move that fails after the commit is logged.
  - `tests/func/test_posts.py`: 21 tests that checked an existing post's files right
    after a flush now commit first, as the API handlers do.
  - **Mutation check:** the previous `posts.py` fails 9 of the 10 (the new post's case
    behaves as before). Edits written at flush fail 6; staged files not removed fail 3;
    the thumbnail made from the stored files only fails 1.
- **Results:** the server suite on PostgreSQL 19.0 and on the image's own PostgreSQL, both 1794
  passed, 10 skipped, 1 xfailed; no test database was left on PostgreSQL 19. black,
  isort and flake8 pass on the changed files. In the development instance, rebuilt
  (smoke 15 of 15), an edit through the API whose safety was invalid, after the tags
  step's flush, answered 400 and left the post's file, thumbnail and checksum as they
  were; an accepted edit replaced the file and the thumbnail. No staged file was left.


### Review round 1 corrections — 2026-12-11

[Review round 1](reviews/T-034.md#round-1) found that publishing the files after the
commit was not safe:
- **[T-034-F001](reviews/T-034.md#t-034-f001) (Critical):** the row lock was released
  before the files moved, so a second edit could read the first one's commit, commit and
  publish, and the first's late publication then overwrote the newer file;
- **[T-034-F002](reviews/T-034.md#t-034-f002) (Critical):** a move that failed after the
  commit left a committed row without its media, with no durable record to recover from,
  and the upload purge could remove a staged file before its transaction committed;
- **[T-034-F003](reviews/T-034.md#t-034-f003):** `_pending_content` searched every queued
  change, including those of a savepoint abandoned when a savepoint around it closed.

The mechanism moves to `func/post_files.py`, shared by deletions (T-010) and edits:
- **Publication before the commit.** The engine's `commit` event, just before the
  database commits the outermost transaction and while its row locks still hold, writes
  and syncs a journal of the steps with the transaction's ID (`txid_current()`, taken at
  the first queued change), keeps each replaced file as a hard-linked backup (the old
  file stays served until renamed over), renames each staged file into place and each
  deleted file to a backup, and syncs the directories. A second edit of the same post
  waits for the row, so it reads and publishes only after these files are in place. A
  failed step raises, which stops the commit, and the steps before it are undone.
- **After the end:** a commit removes the backups and the journal; a rollback puts the
  backups back (a backup still linked to its target is only removed, since renaming one
  link over another does nothing).
- **Recovery.** `post_files.recover()` runs in `create_app` before any request: each
  journal is settled by `txid_status`. A committed one is completed (a staged file still
  there is moved, a deleted file still there removed) and its backups dropped; an aborted
  one is undone; one whose status is unknown is left with its files and logged. Every
  other file in `post-changes/` is removed.
- **Storage.** Staged files, backups and journals are in `post-changes/`, which the
  upload purge does not scan; `client/nginx.conf.docker` answers 404 for it.
- **Current transaction only (F003).** Pending content is read only from the current
  savepoint, the savepoints around it and the root. When the outermost transaction ends,
  changes left with an abandoned savepoint are dropped and their staged files removed.
- A session joined to its caller's transaction, as in the test suite, has no database
  commit of its own and publishes when it commits.

**Tests** (`tests/func/test_post_file_replacement.py`, 8 more):
- a failed second move stops the commit and leaves every file and the row as they were;
- two edits of the same post, the first paused in its publication: the second is
  refused once it gets the row, and the file on disk matches the row;
- an abandoned savepoint gives no bytes to a later generated thumbnail;
- recovery undoes an aborted transaction's files, keeps a committed one's, finishes a
  committed step left undone, and leaves an undecidable journal with its files while
  removing a stray file;
- the upload purge leaves `post-changes/` alone.
The earlier test of a failed move after the commit is replaced by the first.

- **Mutation check:** each fails at least one test:
  - publishing after the commit, as round 1 did, fails the race and the failed move (2);
  - renaming a linked backup over its target fails the failed move (1);
  - pending content from every queued change fails the abandoned savepoint (1), and so
    does keeping abandoned changes (1);
  - recovery with committed and aborted swapped fails 3.
- **Results:** the server suite on PostgreSQL 19.0 and on the image's own PostgreSQL, both 1814
  passed, 10 skipped, 1 xfailed; no test database was left on PostgreSQL 19. black,
  isort and flake8 pass on the changed files. The development instance, rebuilt with the
  nginx rule, passed smoke 15 of 15; through the API, an edit refused after the tags
  step's flush left the post's file, thumbnail and checksum as they were, an accepted
  edit replaced both, `post-changes/` was empty afterwards, and a file placed there was
  answered 404. The start's recovery ran without error.


### Review round 2 corrections — 2026-12-11

[Review round 2](reviews/T-034.md#round-2) resolved F001 for successful commits and F003,
and found that publishing on fixed names still could not be made safe:
- **[T-034-F004](reviews/T-034.md#t-034-f004) (Critical):** the new file was on the served
  path before PostgreSQL committed, so nginx could serve bytes of an edit that was then
  refused;
- **[T-034-F002](reviews/T-034.md#t-034-f002) (Critical), still open:** a commit whose
  acknowledgment was lost restored the old files under a committed row; a partial backup
  copy was restored as if complete; a recovery interrupted after restoring could delete
  the restored file on its next run; staged data and copies were not synced.

A fixed name cannot change together with a row. Each change of an existing post's files
now gets names of its own instead ([ARC-003](DECISIONS.md#arc-003)), and the
publication, backups, journal and recovery of round 1 are removed:
- `post.file_token` (migration `9c3f6a1e2d47`) holds a random 128-bit token; the post's
  file names gain `_<token>` after the hash once its files change. `_new_file_version`,
  called by `update_post_content` and `update_post_thumbnail` for a post that has a row,
  records the current names and sets a new token.
- At the flush, `_sync_post_content` writes the new version with `post_files.write_new`
  (created only where no file has the name, synced, directory synced), links an
  unchanged content or custom thumbnail with `post_files.carry`, and generates the
  thumbnail from the new files. Each new file is queued for deletion unless the change
  commits, each replaced one for deletion after it commits.
- `post_files` keeps only the two kinds of deletion with each transaction, under T-010's
  savepoint rules; changes of a savepoint left without an end are treated as not
  committed when the outermost transaction ends.
- Nothing names the new files before the commit, and nothing is renamed or overwritten.
  A lost commit acknowledgment now leaves the new files and the old ones; whichever the
  row names is served, and the other takes space only.
- `ops/secret-rotation.py` and `szuru-admin --reset-filenames` keep a name's token when
  they rename its hash; the rotation tool's `inventory` shows only whether a name has
  one. `client/nginx.conf.docker` loses the round-1 rule, and `create_app` the recovery.
- **Tests:**
  - `tests/func/test_post_file_replacement.py`, rewritten (15):
    - a rolled-back edit and one rejected through the edit handler leave every file;
    - a reader of the committed row gets the committed files while an edit is flushed;
    - a committed edit gets new names, carries the custom thumbnail and deletes the old
      files; a thumbnail-only change carries the content;
    - two changes in one transaction leave only the last;
    - savepoints closed, rolled back, released or abandoned;
    - two concurrent edits of one post;
    - a failed write leaves nothing new; an old file that cannot be deleted is logged;
    - a new post keeps the name without a token; a new version never writes over a file.
  - `tests/func/test_posts.py`: tests that named an edited post's files by a fixed name
    now ask the post for them.
  - `ops/test_secret_rotation.py`: a versioned name keeps its token through a rotation;
    the round-2 tool fails it.
- **Mutation check:** writing edits in place fails 12; no new token 12; new files kept
  after a rollback 6; old files kept after a commit 6; abandoned savepoints kept 1;
  overwriting instead of creating 1; the custom thumbnail not carried 1.
- **Results:** the server suite on PostgreSQL 19.0 and on the image's own PostgreSQL, both 1814
  passed, 10 skipped, 1 xfailed; no test database was left on PostgreSQL 19. The
  operations tool's tests passed (24). black, isort and flake8 pass on the changed files.
  The development instance, rebuilt, applied migration `9c3f6a1e2d47` and passed smoke
  15 of 15; through the API, an edit refused after the tags step's flush left the
  post's files and checksum as they were, and an accepted edit got new content and
  thumbnail addresses with the new bytes, while both old addresses answered 404.


### Review round 3 corrections — 2026-12-11

[Review round 3](reviews/T-034.md#round-3) resolved F004 and kept F001 resolved, and found
two remaining faults:
- **[T-034-F002](reviews/T-034.md#t-034-f002) (Critical):** when PostgreSQL committed but
  its answer was lost, the session rolled back and the cleanup deleted the new files the
  committed row named. A new directory's entry in its parent was not synced either.
- **[T-034-F003](reviews/T-034.md#t-034-f003) (Critical, reopened):** closing a savepoint
  does not restore the post objects it changed, so the same object, edited again before
  the outermost transaction ended, carried the abandoned version's content under a new
  token while the row kept the original checksum.

Now:
- Each queued deletion records its post, the post's ID (taken at once) and the version it
  concerns: the new file token, or none for the post's deletion.
- **Uncertain outcomes.** When the outermost transaction ends without a commit the session
  saw, `_settle` reads each changed post's row again (on a new connection, or on the
  caller's for a joined session) and deletes only what the committed version no longer
  names: the old files when the row has the new token (or, for a deletion, no row), the
  new ones otherwise. If the rows cannot be read, nothing is deleted and both versions
  stay, logged.
- **Savepoints.** A savepoint that ends without being released also takes the changes of
  savepoints begun inside it, which get no end of their own then, deletes their new files
  and expires the posts they changed, so that the same object is read again as the
  database has it.
- **Durability.** Directories a write creates are synced in their parents, and a write or
  link that fails after creating its file removes it.
- **Tests** (4 more): the same post object edited again after a savepoint around an
  abandoned one closed, without an expire; a commit whose answer is lost; the same with
  the rows unreadable, which keeps both versions; a sync that fails after the file was
  created. The round-2 code fails all four.
- **Mutation check:** treating an unheard commit as a rollback fails 2; not taking the
  inner savepoints' changes 1; not expiring the posts 1; deleting when the rows cannot be
  read 1; keeping a file whose sync failed 1.
- **Results:** the server suite on PostgreSQL 19.0 and on the image's own PostgreSQL, both
  1818 passed, 10 skipped, 1 xfailed; no test database was left on PostgreSQL 19. black,
  isort and flake8 pass on the changed files. The development instance, rebuilt, passed
  smoke 15 of 15 and the live edit check again (a refused edit kept the files and
  checksum; an accepted one got new addresses, the old ones answering 404).

### Review round 4 corrections — 2026-12-11

[Review round 4](reviews/T-034.md#round-4) found two remaining faults, both Critical:
- **[T-034-F002](reviews/T-034.md#t-034-f002):** a session joined to a transaction its
  caller owns deleted the old files at its own commit, which commits nothing yet; the
  caller then rolled back and the row named missing files. Reading the row again after an
  unheard commit could also show the old row while the commit was still under way, so the
  new files went and the commit then landed.
- **[T-034-F003](reviews/T-034.md#t-034-f003):** a change not flushed yet waits on the
  post object itself. Closing its savepoint left it there, and a later edit of the same
  post committed the abandoned custom thumbnail.

Now:
- **Only a commit the database answered is certain.** The replaced and deleted files go at
  once only when a session bound to the engine sees its own commit, which is how the
  server's request sessions work. A session bound to a connection may have joined its
  caller's transaction, and its commit then releases a savepoint at most.
- **The database's record decides the rest.** The first change of a transaction notes the
  database transaction's ID (`pg_current_xact_id()`), before any of its files is written.
  In any other end of the outermost transaction (a rollback, a lost answer, a joined
  session's commit), `pg_xact_status` read on a connection of its own decides: committed,
  the replaced and deleted files go; aborted, the new ones; in progress or not known, both
  versions stay, logged. The row is no longer read again.
- **Pending changes.** Taking a new version registers the post with the savepoint or
  transaction it is made in. A savepoint that ends without being released, or a
  transaction that rolls back, forgets the post's pending content, thumbnail and replaced
  names, and a savepoint's end also expires the post, so that its token is read again.
- **PostgreSQL 13 or later** is needed for these functions. Production moves from 11 to 19
  before the new images start ([T-010's deployment plan](TASKS.md#t-010), steps 2 and 3).
- **Tests** (10 more, counting parameters): a commit still under way when its answer is
  lost; an edit through a joined session, in both join modes, with the caller rolling back
  or committing; a post's deletion through a joined session; a custom thumbnail abandoned
  before its flush by closing or rolling back its savepoint, or by rolling back the
  transaction, then a content edit. The round-3 code fails all 10: a commit still under
  way left the committed row naming missing content, and a joined session's rollback left
  the post's original files deleted.
- **Mutation check:** treating a joined session's commit as certain fails 6; taking "in
  progress" for "aborted" 5; reading the status on the session's own connection 4;
  keeping a savepoint's pending changes 2; keeping a rolled-back transaction's 1; not
  expiring a post whose pending change was forgotten 1. Noting the transaction's ID only
  when the first deletion is queued, not before writing, fails none: queueing notes it as
  well. The earlier call is a second layer, so that a failed read of the ID stops the edit
  before any file exists.
- **Results:** the server suite on PostgreSQL 19.0 and on the image's own PostgreSQL, both
  1828 passed, 10 skipped, 1 xfailed, with the same warnings as before; no test database
  was left on PostgreSQL 19. black, isort and flake8 pass on the changed files. The
  development instance, rebuilt, passed smoke 15 of 15 and the live edit check, and no
  media file the checks created was left behind.

### Review round 5 corrections — 2026-12-11

[Review round 5](reviews/T-034.md#round-5) found two remaining faults, both Critical:
- **[T-034-F002](reviews/T-034.md#t-034-f002):** a savepoint whose release the database
  carried out, but whose answer the session never received, was taken for rolled back.
  SQLAlchemy sends nothing after a failed release, so the edit stayed in the transaction,
  while its new files were deleted at once, and the commit then named missing files.
- **[T-034-F003](reviews/T-034.md#t-034-f003):** closing the outermost transaction, unlike
  a rollback, leaves the session's objects as they were. Its end forgot a post's pending
  files but left the new token on the post, and the session's next commit stored it.

Now:
- **A savepoint's end counts only as the database answered it.** A listener on
  SQLAlchemy's `after_execute`, which runs only once the database answered, notes each
  `RELEASE SAVEPOINT` and `ROLLBACK TO SAVEPOINT` by name in the connection's info, and
  each `SAVEPOINT` clears the name's earlier answer. `after_begin` ties each savepoint of
  the session to its name. Released, the changes wait with the enclosing transaction;
  rolled back to, the new files go at once, as before.
- **No answer keeps both versions.** After a release or rollback that failed or went
  unanswered, the database may have released the savepoint, rolled it back or still hold
  it. The savepoint's new files then wait with the enclosing transaction and go only if
  it does not commit; the files it replaced are kept, and the case is logged.
- **The session reads the posts again.** Every savepoint end not seen as a release, and
  every end of the outermost transaction other than a commit, forgets the pending changes
  and expires the posts changed, so that a later flush cannot store a version the
  database never kept.
- **Tests** (18 more, counting parameters): a release or a rollback to a savepoint that
  fails before the database gets it, after the database answered but before the driver
  returns, or after the driver returned, with the outermost transaction committing or
  rolling back; an earlier savepoint's answer under the same name; a post's thumbnail
  edit before or after its flush, the outermost transaction closed, then a commit with or
  without another edit; and closing the outermost transaction before a later edit.
  The round-4 code fails 10 of them; 8 commit a row naming content that does not
  exist: a release never sent, answered but lost, or answered but unheard; a rollback
  never sent; and a closed transaction followed by a commit or by another edit. The
  other 2 fail on the new warning and on the new answers' name.
- **Mutation check:** taking an unanswered end for a rollback fails 4; ignoring an
  answered release 1; keeping the replaced files of an unanswered savepoint 5; dropping
  its new files 4; not expiring the posts when the outermost transaction closes 4;
  keeping a name's earlier answer when a savepoint is begun under it again 1. Expiring
  only the posts with pending changes, not those with queued files as well, fails none:
  every edit that queued files stays pending until its transaction ends, and a deleted
  post is not expired. The wider expiry is a second layer.
- **Results:** the server suite on PostgreSQL 19.0 and on the image's own PostgreSQL, both
  1846 passed, 10 skipped, 1 xfailed, with the same warnings as before; no test database
  was left on PostgreSQL 19. black, isort and flake8 pass on the changed files. The
  development instance, rebuilt, passed smoke 15 of 15 and the live edit check; no media
  file the checks created was left behind, and the server logged no warning.

### Review round 6 corrections — 2026-12-11

[Review round 6](reviews/T-034.md#round-6) found F003 resolved and
[T-034-F002](reviews/T-034.md#t-034-f002) still open at the outermost transaction's end.
A savepoint still open when its root closes gets no end of its own, and the root's end
deleted its new files at once. Closing the root of a session joined to its caller's
transaction in `rollback_only` mode sends the database nothing, so the caller's commit
then stored the savepoint's change, naming files that no longer existed.

Now:
- **An open savepoint is settled with its transaction.** At the outermost transaction's
  end, the new files of savepoints that got no end of their own join the transaction's
  own changes, and go only if the transaction does not commit: for a joined session, only
  once `pg_xact_status` records it as aborted. The files they replaced are kept, and the
  case is logged. Their posts are expired as the transaction's own are. The helper that
  deleted them at once is removed.
- **Tests** (5 more, counting parameters): a joined session, in both join modes, closes
  its root over a savepoint holding a flushed content change, and the caller then commits
  or rolls back; every file the committed row names exists. A session bound to the engine
  closing its root the same way leaves every file as it was. The
  round-5 code fails the 4 joined cases: the caller's commit after a `rollback_only` close
  left the row naming missing content; the other 3 fail only on the new warning.
- **Mutation check:** deleting an open savepoint's new files at once again fails 1;
  not deleting them when the transaction rolls back fails 1. Two survive, both
  equivalent: keeping an open savepoint's entries for the replaced files (open savepoints
  are left only when the transaction did not commit, since a commit releases them first,
  and those files go only on a commit), and not expiring its posts (each of its edits is
  also pending, and every pending post is expired).
- **Results:** the server suite on PostgreSQL 19.0 and on the image's own PostgreSQL, both
  1851 passed, 10 skipped, 1 xfailed, with the same warnings as before; no test database
  was left on PostgreSQL 19. black, isort and flake8 pass on the changed files. The
  development instance, rebuilt, passed smoke 15 of 15 and the live edit check; no media
  file the checks created was left behind, and the server logged no warning.

<a id="t-037"></a>

## T-037 — Stop serving search results bound to an earlier request's session

**Status:** Complete; approved in its own review (round 1)
**Completed:** 2026-12-11
**Owner:** Implementer
**Phase:** 5
**Depends on:** none
**Relevant context:** found while building T-036 (2026-12-11); inherited from upstream;
`search/executor.py`, `middleware/cache_purger.py`
**Risk:** Medium — list and search requests

### Problem

The search executor caches each search's count and result objects, keyed by the search
configuration, the query, the offset and the limit, but not the fields asked for. The
cache is cleared before every request other than GET. So a second identical search, in
another request, gets the objects the first one loaded, whose session has been closed
since. When it serializes something the first did not load, such as a tag's category, the
request fails with HTTP 500 (`DetachedInstanceError`). The development instance logged
it twice on 2026-12-11, for `GET /posts/`, during a run of the extension's Firefox
harness. The objects are also shared between the server's threads.

### Scope

Keep in the cache only what a session does not own, such as the count and the matching
IDs in order, and load the objects in the current request's session. Or drop the cache if
measurement shows it is not worth it.

### Acceptance criteria

- The same search run twice, in two sessions, the first with few fields and the second
  with all, answers both; a test shows it, and fails against the current executor.
- No result object outlives the request whose session loaded it.

### Implementation record — 2026-12-11

- **The cache keeps no entity** (`search/executor.py`): for each search, its count and
  the IDs of its results, in order. A search answered from the cache loads its results by
  those IDs in the current request's session, through the configuration's own query, so
  with the same eager loads, puts them back in the kept order, and leaves out any deleted
  since. A deletion clears the cache before it commits, so a search in between can cache
  the post it deletes.
- **The cache stays.** A repeated search is spared its count query and its filters; the
  reload is a lookup by primary key. Not measured: the scope's alternative, dropping the
  cache, needs a measurement first.
- **Tests** (`tests/search/test_executor.py`, 2 more): two post list requests, each in a
  session closed when it ends, the first asking for IDs only, the second for the tags
  too, whose category the first never loaded: both answer, in the search's order, and the
  cache holds only the count and the IDs; and a post deleted after its search was cached
  is left out. The current executor fails both: the second request raises
  `DetachedInstanceError` on the tag's category, the error behind the HTTP 500, and the
  deleted post is still served. `test_retrieving_from_cache` now gives its mocked cache a
  count and IDs.
- **Mutation check:** reloading without the kept order fails 1; serving a result deleted
  since fails 1.
- **Results:** the server suite on PostgreSQL 19.0 and on the image's own PostgreSQL, both
  1853 passed, 10 skipped, 1 xfailed; the new tests add 3 deprecation warnings, from the
  cache's `utcnow()`, and a concurrency test varies by one. No test database was left on
  PostgreSQL 19. black, isort and flake8 pass on the changed files. The development
  instance, rebuilt, passed smoke 15 of 15. The extension's Firefox harness, whose run
  first showed the HTTP 500, passed 25 of 26 and then 26 of 26: the first run's
  `restart-keeps-history` read the popup as empty right after the restart, an extension
  check unrelated to the server. Neither run left an HTTP 500 or a
  `DetachedInstanceError` in the server log.

<a id="t-039"></a>

## T-039 — Make the result cache consistent and safe across threads

**Status:** Complete; approved in its own review (round 1)
**Completed:** 2026-12-11
**Owner:** Implementer
**Phase:** 5
**Depends on:** none
**Relevant context:** found while building T-037 (2026-12-11); inherited from upstream;
`func/cache.py`
**Risk:** Low to medium — list and search requests

### Problem

- `cache.remove()` deletes a key from the cache's table but leaves its item in the
  eviction list. When that item is evicted later, it deletes the table entry of a newer
  item under the same key, and that item's own eviction then fails with `KeyError`.
  The default tag category's name is removed this way when categories change.
- The cache is used by every thread of the server without a lock. Two requests putting
  the same key at once can both insert it, with the same failure on eviction, and a purge
  can interleave with an insertion.
- Both were found by reading; neither has been reproduced.

### Scope

Keep the table and the eviction order consistent on every operation, under a lock.

### Acceptance criteria

- Removing a key, putting it again and filling the cache past its length raises nothing,
  and the cache holds at most its length; a test shows it, and fails against the current
  cache.
- Puts, gets, removals and purges from several threads at once raise nothing and leave
  the table and the eviction order consistent; a test runs them.

### Implementation record — 2026-12-11

- **One table under a lock** (`func/cache.py`): the cache keeps an ordered table, least
  recently put first, and nothing else, so a removal or an eviction cannot leave a key
  behind. Putting a key again moves it to the end with its new value; the old cache kept
  the first value, a third fault found by the tests. Every operation holds the cache's
  lock, and the cache holds at most its length (the old one one more).
- **A read in one step:** `get` gives None for a missing key, and its callers (the
  search executor, the default tag and pool category names) read once and check the
  value, instead of `has` then `get`, between which another thread could purge the cache.
- **Tests** (`tests/func/test_cache.py`, 4): a key removed and put again, then the cache
  filled three times over, raises nothing and the cache stays within its length; a key put
  again keeps one entry, with its new value, and becomes the newest; a missing key gives
  None; and six threads putting, reading, removing and purging at once raise nothing. The
  old cache fails all 4: the eviction raises `KeyError: 'default'`, a key put again keeps
  its first value, a missing key raises, and the threads met `KeyError`s.
- **Mutation check:** putting a key again without moving it fails 1. Removing the lock
  fails none: each step is a single operation on one table, which CPython's interpreter
  lock already keeps whole; the lock keeps `put`'s steps together, a second layer.
- **Results:** the server suite on PostgreSQL 19.0 and on the image's own PostgreSQL, both
  1861 passed, 10 skipped, 1 xfailed; the warnings fall from 891 to 308, the old cache's
  `utcnow()` deprecation warning having come with every put. No test database was left on
  PostgreSQL 19. black, isort and flake8 pass on the changed files. The development
  instance, rebuilt with T-037 to T-039, passed smoke 15 of 15, the live edit check and
  the extension's Firefox harness, 26 of 26, and logged no error. On it, the regular
  account's `liked:<the administrator>` was refused before and after the
  administrator's own `special:liked`, which answered the post just liked (T-038).

<a id="t-038"></a>

## T-038 — Keep votes private in post searches

**Status:** Complete; approved in its own review (round 2)
**Completed:** 2026-12-11
**Owner:** Implementer
**Phase:** 5
**Depends on:** T-037 (the same function)
**Relevant context:** found while building T-037 (2026-12-11); inherited from upstream;
`search/executor.py`, `search/configs/post_search_config.py`, `api/post_api.py`
**Risk:** High — a privacy boundary: who liked or disliked a post

### Problem

Votes are private. A search for `liked:<name>` or `disliked:<name>` is refused ("Votes
cannot be seen publicly"); only `special:liked` and `special:disliked` search one's own
votes. Two inherited faults break that:

- **The cache answers before the checks.** The executor looks a search up in its cache
  before it builds the query, and the refusal happens while the query is built. The key
  is the query's hash, which does not tell a typed `liked:alice` from the `liked:alice`
  that Alice's own `special:liked` becomes. Once Alice has searched `special:liked`,
  anyone searching `liked:alice` gets her liked posts until the cache is next cleared,
  which any request other than GET does. Reproduced on 2026-12-11 with a scratch test
  through `get_posts`: the search was refused before Alice's own, and answered with her
  liked post after it.
- **The search configuration's user is shared.** `get_posts` and `get_posts_around` set
  the requesting user on one post search configuration that all of the server's threads
  share, and `special:liked` reads it while the query is parsed. Two requests at once can
  search one user's votes for the other. Found by reading; not reproduced.

The production instance runs this code until the Phase 5 deployment; its users are the
invited ones behind the access proxy.

### Scope

- Build and check a search's query before the cache is consulted, so that a refused
  search is refused every time.
- Give each request its own user for the search, not a shared attribute.

### Acceptance criteria

- `liked:<name>` and `disliked:<name>` for another user are refused whether or not that
  user's own search is cached; a test shows it, and fails against the current executor.
- Concurrent requests for `special:liked` each search their own user's votes; a test
  shows it.

### Implementation record — 2026-12-11

- **The search is checked before the cache is read** (`search/executor.py`): the filter
  and count queries are built first, and building them refuses a search its filters
  refuse, such as `liked:<another user>`. Only then is the cache consulted. A search
  answered from the cache now also builds its queries, which runs no statement.
- **Each thread keeps its own user** (`search/configs/post_search_config.py`): the post
  search configuration's `user` is kept per thread (`threading.local`). The server serves
  one request at a time on each thread, and `get_posts` and `get_posts_around` set the
  user before they search, so a request reads only its own.
- **Tests** (4 more; 1 adjusted): Bob's `liked:alice` and `disliked:alice` are refused
  before and after Alice's own `special:liked` or `special:disliked`, which answers her;
  the executor refuses an unknown token while the cache holds its key, without reading
  the cache; and two requests for `special:liked`, made to set their users before either
  parses its query, each get their own user's liked post. The T-037 code fails all 4;
  with either half restored, its own tests fail: the cache read first fails 3, the shared
  user 1. `test_retrieving_from_cache` uses a valid search, since an invalid one is now
  refused before the cache.
- **Results:** the server suite on PostgreSQL 19.0 and on the image's own PostgreSQL, both
  1857 passed, 10 skipped, 1 xfailed, with no new warnings but the new tests'; no test
  database was left on PostgreSQL 19. black, isort and flake8 pass on the changed files.

### Review round 1 corrections — 2026-12-11

[Review round 1](reviews/T-038.md#round-1) found two faults left:
- **[T-038-F001](reviews/T-038.md#t-038-f001) (Critical):** the vote filter joined every
  vote on a post and negated the match of value and voter. A negated personal search,
  `-special:liked` or `-special:disliked`, therefore left out posts nobody had voted on
  and kept a post the user had liked once anyone else had voted on it: other accounts'
  votes changed the results and the count, in the list and in navigation alike.
- **[T-038-F002](reviews/T-038.md#t-038-f002) (High):** personal results were still
  cached, under a key built from the account's name, which can change hands; and the
  voter was matched by a name pattern, whose exactness depends on the configured name
  rules.

Now:
- **The account's own vote, by its ID** (`search/configs/post_search_config.py`): the
  internal criterion carries the requesting account's ID, and the filter asks whether
  that account's vote of the given value exists on the post (`EXISTS`); negated, whether
  it does not. No join, so no other vote takes part.
- **Personal searches are never cached** (`search/executor.py`): a search holding a token
  made for the requesting account (`special:fav`, `special:liked`, `special:disliked`)
  neither reads nor fills the cache. Navigation never used it.
- **Tests** (8 more; 2 adjusted): each of the four personal vote searches gives the
  account's own posts, in the list, its count and navigation, and stays the same when
  another account votes on every post; an account given a name another had, then
  searching its own likes, gets its own; an account whose name is `a*` does not get the
  votes of `alice`; and the six personal special searches neither read nor fill the
  cache, replacing the test that expected a cache entry per account. The round-1 code
  fails 10 of them: the two negated searches, the name passed on, the wildcard name and
  the six cache cases. The concurrent test now passes saved accounts, as the API does.
- **Mutation check:** matching the voter by name again fails 1; caching personal searches
  again fails 7.
- **Results:** the server suite on PostgreSQL 19.0 and on the image's own PostgreSQL, both
  1867 passed, 10 skipped, 1 xfailed, with the same warnings as at T-039; no test database
  was left on PostgreSQL 19. black, isort and flake8 pass on the changed files. The
  development instance, rebuilt, passed smoke 15 of 15 and the extension's Firefox
  harness, 26 of 26, and logged no error. On it, the administrator's `special:liked` and
  `-special:liked` stayed the same after the regular account voted on both posts
  concerned, `-special:liked` left out the post the administrator liked, and the regular
  account's `liked:<the administrator>` was refused; the votes were then removed.

<a id="t-042"></a>

## T-042 — Name posts' files with their version token in the rotation tool

**Status:** Complete; approved in its own review (round 1)
**Owner:** Implementer
**Phase:** 5
**Depends on:** none
**Relevant context:** found while rehearsing [T-041](#t-041) (2026-12-11);
`ops/secret-rotation.py` (T-013); [T-034](COMPLETED_TASKS.md#t-034), which put a version
token in a changed post's file names
**Risk:** Medium — the secret rotation in the Phase 5 window

### Problem

The rotation tool's `verify` and `sample` name each post's files from a stand-in that
holds only the post's ID and MIME type. Since T-034 the server's path functions also read
the post's version token, `file_token`, so on Nekomaru's server both commands fail with
`AttributeError`, and the rotation stops at its step 2. Nothing is renamed by then.
Upstream's baseline server, which has no token, is unaffected.

### Scope

Read the version token with the ID and MIME type, where the server's model has one.

### Acceptance criteria

- `verify` and `sample` name posts' files as the server does, with and without a token,
  and still run against a model without tokens; tests show it, and fail against the
  current tool.

### Implementation record — 2026-12-11

- `post_rows` reads `file_token` with the post's ID and MIME type when the server's
  model has the column, and gives its stand-ins a `file_token` of `None` otherwise, so
  `verify` and `sample` name each post's files as the server does
  (`ops/secret-rotation.py`).
- **Tests** (`ops/test_secret_rotation.py`, 3 more, with a stand-in database session):
  `verify` finds the files of a post without a token and of one with a token, named by
  the server's own path functions; `sample` prints a name with the token; and against a
  model without the column the tool asks for two columns and gives no token. The
  current tool fails all 3, the first two with the `AttributeError` the rehearsal met.
- **Results:** the operations tool's 39 tests pass in the release server image without
  network; black, isort and flake8 pass at CI's settings. The rehearsal of T-041 runs
  `verify` again on the release image and on upstream's baseline image.

<a id="t-040"></a>

## T-040 — Build versioned, reproducible release images

**Status:** Complete; approved in its own review (round 3, the final pass)
**Owner:** Implementer
**Phase:** 5
**Depends on:** none
**Relevant context:** NFR-004, REQ-004; [OPS-002](DECISIONS.md#ops-002)
**Risk:** Medium — the images production will run

### Problem

The Dockerfiles build from moving base tags (`alpine:3.22`, `node:lts`, `nginx:alpine`)
and unpinned Python packages, among them yt-dlp; the client installs with `npm install`
rather than from its lockfile; the images' labels name upstream. Nothing records a
version, and nothing publishes the images: CI only builds them.

### Scope

- Pin base images by digest, Python packages by version, and the client's packages by its
  lockfile (`npm ci`).
- Label both images as Nekomaru's, with the version, revision and source, and show the
  version in the client's build information.
- A release workflow that, on a release tag, builds both images, publishes them to the
  registry OPS-002 names and records their digests, with no third-party action.

### Acceptance criteria

- Two builds of the same commit, each from scratch, install the same Python packages and
  the same client files.
- The server suite passes on the pinned server image, and the client image builds.
- The release workflow passes actionlint and its build steps run locally; nothing is
  published until the maintainer pushes a release tag.

### Implementation record — 2026-12-11

- **Pinned** ([OPS-002](DECISIONS.md#ops-002)):
  - base images by digest: `alpine:3.22.8`, `node:26.15.0` (the client's builder, the
    `lts` tag's image) and `nginx:1.31.11-alpine3.24`;
  - Python packages by exact version, with the dependencies Alpine does not provide:
    alembic 1.20.1, Mako, MarkupSafe, typing_extensions, coloredlogs 5.0, humanfriendly,
    yt-dlp 2026.12.6, pillow-heif 1.4.0 and pillow-avif-plugin 1.6.0, the versions the
    images held; the test image's own packages likewise;
  - the client's packages from its lockfile, with `npm ci`.
  - The development stages, which nothing builds (OPS-001), are left as they were.
- **Deterministic client:** `build.js` takes the build date from `BUILD_DATE` when it is
  set, and gzips with `-n`, which leaves out the file's name and time.
- **Labels:** both release images name Nekomaru's repository and carry the version,
  commit and date; the client shows the version as its build information.
- **Release workflow** (`.github/workflows/release.yml`), for a tag
  `vMAJOR.MINOR.PATCH` only:
  - checks that the tag is annotated, well formed and on `main`;
  - refuses a version already in the registry;
  - runs the server suite without network;
  - builds both images with the version, commit and the commit's date;
  - pushes them to `ghcr.io/kottmans/nekomaru-server` and `-client` under the version,
    never `latest`, and writes their digests to the run's summary.
  - Its token may write packages and nothing else; it uses no third-party action, and
    the CI workflow's comment points to it.
- **Docs:** ARCHITECTURE §8 describes releases; DEVELOPMENT, how to update a pin; TESTING,
  the workflow lint and the reproducibility check.
- **Reproducibility:** two builds of each image, each with `--no-cache` (and a fresh
  pull of the bases), installed the same 25 Python packages and 216 Alpine packages; the
  two client images held the same 47 files. Before the client changes, the 12 gzipped
  files and `app.min.js`, which carried the build time, differed.
- **Workflow:** actionlint 1.7.12 passes both workflows, and reports a deliberately broken
  one. In a scratch clone with `docker` run as podman, the tag check accepted an
  annotated `v0.0.1` on `main` and refused a lightweight `v0.0.3`, a tag not on `main`,
  `v1.0` and another tag name; the build step built both images, labelled with the
  version, commit and commit date. The registry login, the published-version check and
  the push run only on GitHub's runner.
- **Results:** the server suite on the pinned test image, on PostgreSQL 19.0 and on the
  image's own PostgreSQL, both 1867 passed, 10 skipped, 1 xfailed, with the same warnings
  as before; no test database was left on PostgreSQL 19. The development instance,
  rebuilt from the pinned Dockerfiles, passed smoke 15 of 15 and the extension's Firefox
  harness, 26 of 26, and logged no error; without `BUILD_DATE` the client still shows the
  build's time.

### Pre-review corrections — 2026-12-11

A reading of the change before its review found these; each is corrected.
- **The tag check** would have refused every release: `actions/checkout` can leave an
  annotated tag as a plain one. The step now fetches the tag as it was pushed. In a
  scratch clone, a tag made plain was a `tag` object again after that fetch.
- **The published-version check** counted any failure to look the version up as "not
  published", so during an outage a version could be pushed twice. It now goes on only
  when the registry answers that there is no such manifest, or refuses to show it:
  GHCR refused even an anonymous lookup of a package that does not exist (a probe,
  2026-12-11), and a token that may not read a version cannot overwrite it either. Any
  other answer stops the release. The step, run with a stand-in `docker`, refused a
  version that exists, a failed name lookup, a 503 and a rate limit, and went on for
  "no such manifest", "manifest unknown", "denied" and "unauthorized".
- **RELEASE:** the label check's command had doubled backslashes, which the shell does
  not read as line continuations. A known limit now says that a release image built
  locally with podman needs `--no-cache`. Building rehearsal 2's images (T-041), podman
  reused a cached label layer, so an image built from one commit carried an earlier
  commit's revision. The workflow does not need it: each run starts without a cache,
  and Docker treats a changed build argument as a cache miss.
- **A second reading** found three more; each is corrected:
  - The check's bare `not found` matched any 404 page, so a proxy's error page let a
    release go on. It is dropped.
  - The check ran minutes before the push, ahead of the suite and the build. It now runs
    just before the push.
  - Nothing checked that the tag still named the commit being built: a tag moved while
    the run waited would have been checked, and its old commit built. The tag step now
    compares the two.
  - With the stand-in `docker`, a 404 page now stops the release, and the other answers
    go as before. In a scratch repository, a tag moved after the run started was refused
    and one left in place accepted.
- **Results:** actionlint 1.7.12 passes both workflows.

### Review round 1 corrections — 2026-12-12

[Round 1](reviews/T-040.md#round-1) requested changes; both findings are corrected.
- **[T-040-F001](reviews/T-040.md#t-040-f001), an inconclusive lookup could permit a
  push.** The workflow no longer reads `docker manifest inspect`'s text. For each image,
  just before its push, it asks the registry itself with a token issued to the run's own
  credentials for pulling and pushing. Only a 200 (published: stop) or a 404 counts.
  `MANIFEST_UNKNOWN` means the package exists without the version. `NAME_UNKNOWN`, a
  package that does not exist, is accepted only while the repository has no GitHub
  release, which marks the first publication. `DENIED`, `UNAUTHORIZED`, an outage, a 404
  page without a registry error, and no answer all stop the run. After both pushes,
  each version must name the digest this run pushed. The digests reach the summary only
  then. GitHub's registry has no immutable tags (a request for them is open:
  [community discussion 181783](https://github.com/orgs/community/discussions/181783)),
  so [OPS-002's amendment](DECISIONS.md#ops-002-writers) makes the workflow the
  packages' only writer. [RELEASE](../RELEASE.md#first) gives the settings that keep it
  so.
- **[T-040-F002](reviews/T-040.md#t-040-f002), the push could outlive the tag check.**
  The workflow refuses to run unless an active tag ruleset covers every `v*` tag,
  excludes none, and restricts both updates and deletions; RELEASE gives the ruleset to
  create. The tag check records the tag object. Before each image's push the tag is
  fetched again and must be the same object and name the run's commit. A moved, deleted
  or re-made plain tag stops the run.
- **Found while correcting:** the version pattern accepted leading zeros (`v01.0.0`),
  which semantic versions exclude. It now refuses them.
- **Checks:** actionlint 1.7.12 passes both workflows. GHCR's answers were probed
  anonymously on a public package on 2026-12-12: 200 with `docker-content-digest` equal
  to the manifest's SHA-256, 404 `MANIFEST_UNKNOWN` for a missing version, and a refused
  token (`DENIED`) for a package that does not exist. The steps were taken from the
  workflow file and run in scratch repositories against a scratch registry (`registry:2`),
  with stand-ins for GitHub's API, GHCR's token service and Docker's push:
  - The ruleset step accepted a ruleset for `refs/tags/v*` and one for all tags. It
    refused no ruleset, a failed API call, a ruleset without the update rule or without
    the deletion rule, `evaluate` and `disabled` enforcement, another pattern, an
    exclusion, and a branch ruleset.
  - The tag step accepted `v1.0.0` and `v0.0.0`, and refused `v01.0.0`, `v1.0.07`,
    `v1.0`, a plain tag and a tag off `main`.
  - The publication step published a first release, and a next release over existing
    packages, recording both digests. It accepted `NAME_UNKNOWN` before any GitHub
    release and refused it after one. It refused a published version, `DENIED`,
    `UNAUTHORIZED`, a 503, a 404 page, no answer, a refused token, and a failed
    releases lookup. It also refused a tag moved, deleted or re-made plain before the
    push. When another writer replaced the server's version after its push, the run
    failed and recorded no digest.
- **Not verified:** what GHCR answers the run's own token for a package not yet created.
  The first release tag finds out; any answer but a 404 stops it before it pushes.

### Review round 2 corrections — 2026-12-13

[Round 2](reviews/T-040.md#round-2) resolved T-040-F001 and left F002 open: the ruleset
check accepted a ruleset with bypass actors, and GitHub hides a ruleset's bypass list
from callers without administrator access, so the workflow cannot see it.
- **The workflow** now also refuses a ruleset whose bypass list it can see that is not
  empty, and one that its own token may bypass (`current_user_can_bypass` other than
  `never`). When the list is hidden it says so in its log, naming RELEASE step 3.
- **The evidence** that the list is empty is the maintainer's check with their own
  administrator credentials, before pushing the tag. RELEASE step 3 gives the command,
  which prints `bypass list 0`, or `not shown` without administrator access (no evidence).
  [OPS-002](DECISIONS.md#ops-002-writers) records it, dated.
- **After publication**, RELEASE step 7 checks that the tag still names the commit the
  images carry before the GitHub release is created. That covers a change between the
  last fetch and the push, which only someone able to change the ruleset could make.
- **Checks:** actionlint 1.7.12 passes. On fixtures, the ruleset step accepted a hidden
  list (with its log line), an empty list shown, and a token that never bypasses. It
  refused an always-bypass actor, a pull-request bypass actor, a token that may bypass,
  and a ruleset without the deletion rule. The maintainer's command printed `bypass list
  not shown`, `0` and `1` for a hidden, an empty and a one-actor list.
- **Not verified:** the answer for this repository's real ruleset, which needs
  administrator credentials.

### Review round 3 — 2026-12-13

[Round 3](reviews/T-040.md#round-3), the final pass, approved T-040. T-040-F002 stays
open as a Medium, accepted under the review cap: the administrator's check before tagging
tested the ruleset's name, enforcement and bypass count, not that the same ruleset covers
release tags with both restrictions, and the tag command ran whatever it printed. Its
follow-up is [T-043](#t-043).

<a id="t-043"></a>

## T-043 — Make the administrator's ruleset check before tagging strict and blocking

**Status:** Complete; approved in its own review (round 2)
**Owner:** Implementer; the maintainer runs the check before each release tag
**Phase:** 5
**Depends on:** T-040
**Relevant context:** [T-040-F002](reviews/T-040.md#round-3); RELEASE step 3
**Risk:** Low — the maintainer's release checklist

### Problem

T-040's final review left a Medium finding open, accepted under the review cap. GitHub
shows a ruleset's bypass list only to administrators, so the maintainer's check with
their own credentials is the evidence that no one can move a release tag. That check
printed a ruleset's name, enforcement and bypass count. It did not show that the same
ruleset covers release tags and restricts both updates and deletions; a ruleset for
another pattern printed the same line. The tag was then made and pushed whatever it
printed.

### Scope

RELEASE step 3 only: the check, and running the tag commands only after it passes.

### Acceptance criteria

- The check names, by ID, an active ruleset covering `refs/tags/v*` (or all tags) with
  no exclusion, the update and deletion rules, and a bypass list that is shown and
  empty.
- It refuses, and nothing is tagged, when the rulesets cannot be read, the list is
  hidden or not empty, or no ruleset matches.

### Implementation record — 2026-12-13

- **RELEASE step 3** defines `tagrules`, which reads every tag ruleset with the
  maintainer's credentials and prints `ruleset <ID>, <name>: active, covers v* tags,
  restricts updates and deletions, bypass list empty` for one that qualifies. Any
  failed read, or no such ruleset, ends it non-zero. The tag commands follow
  `tagrules &&`, so they run only after it passes.
- **Checks:** the block was taken from RELEASE and run with a stand-in for `gh`
  answering with examples of GitHub's ruleset responses, and `git` stubbed. It tagged
  for a qualifying ruleset, and for the second of two when only that one qualified. It
  refused, with no tag, a hidden list, an always-bypass actor, another tag pattern, a
  missing deletion rule, an exclusion, `evaluate` enforcement, a failed listing and a
  failed ruleset read. This repository's block differs from the other's only in names.
- **Not verified:** the answer for the real ruleset, which needs the maintainer's
  administrator credentials.

### Review round 1 corrections — 2026-12-13

[Round 1](reviews/T-043.md) requested one change and noted one non-blocking point; both
are done.
- **T-043-F001:** `has("bypass_actors")` with `length == 0` also accepted `null`, an
  empty object and an empty string. The filter now requires `(.bypass_actors | type) ==
  "array"` with length 0.
- **T-043-F002:** the listing now reads every page (`gh api --paginate`).
- **Checks:** the block was run again with the `gh` stand-in, now also accepting flags
  before the endpoint, and `git` stubbed. An empty array tagged. `null`, `{}`, `""`, an
  absent list, one actor and a failed listing each refused without tagging. Both
  repositories' blocks behaved the same.

Review round 2 approved T-043 ([record](reviews/T-043.md#round-2)).

<a id="t-041"></a>

## T-041 — Write and rehearse the deployment, backup and rollback procedure

**Status:** Complete; approved in its own review (round 7, under the Critical-only cap)
**Owner:** Implementer; the maintainer performs every production step
**Phase:** 5
**Depends on:** T-040 (the images it deploys)
**Relevant context:** NFR-005, REQ-003; [T-010's deployment plan](TASKS.md#t-010);
[T-012](TASKS.md#t-012); [OPERATIONS](../OPERATIONS.md) (the secret rotation)
**Risk:** High — production data

### Problem

NFR-005 requires a tested upgrade and rollback procedure for every release, including a
database backup. The Phase 5 window moves production from upstream's images on
PostgreSQL 11 to Nekomaru's on PostgreSQL 19 in five steps (T-010), and T-012 found that a
rollback must restore the database and the media store as a pair.

### Scope

- `docs/DEPLOYMENT.md`: the window step by step, for the maintainer: read-only commands
  that find the containers, images and paths; the backup of the database and the media
  together; the restore into PostgreSQL 19; the new images, pinned by digest; the secret
  rotation (OPERATIONS); the final checks; and the rollback. Every step that changes
  something is followed by a check with its expected result.
- `docs/RELEASE.md`: how a release is cut, published and recorded.
- Tools in `ops/`, with tests, for the checks that are easy to get wrong by hand: a
  manifest of the media store compared before and after, and the row counts of every
  table compared between the old and the new database.
- A rehearsal of the whole procedure, forward and back, on a throwaway instance that
  starts as production does: upstream's code at the baseline (`2c4686b8`) on PostgreSQL
  11, with synthetic data. The rehearsal on a copy of production data waits for the
  maintainer's recorded decision (T-012, AGENTS §7).

### Acceptance criteria

- Followed as written on the throwaway instance, DEPLOYMENT moves it to Nekomaru on
  PostgreSQL 19 with every table's rows and every media file accounted for, the
  migrations applied and the smoke test passing; and the rollback returns it to the
  original images on PostgreSQL 11 with its original database and media, as the tools
  confirm.
- The tools have tests; the rehearsal's results are recorded.

### Implementation record — 2026-12-11

- **`deploy/docker-compose.yml` and `deploy/env.example`:** the new instance's three
  services, every image by digest from `.env`, PostgreSQL 19's data mounted at
  `/var/lib/postgresql`, the old instance's database settings and published address
  kept. Compose refuses to start with any setting missing.
- **`ops/deployment-check.py`:** `manifest` lists every entry under a directory, top
  included, with its type, permissions, owner, size and SHA-256, links listed and not
  followed; `compare-manifests` and `compare-counts` exit 0 only when the two match, and
  print counts unless asked for the differences, since a manifest names files whose names
  derive from the secret; `count-query` prints the SQL that counts every table's rows on
  PostgreSQL 11 and 19 alike.
- **`docs/DEPLOYMENT.md`:** before the window (what is needed, finding the old instance,
  the duplicate count, the helpers); eight steps, each change followed by a check and its
  expected result; the rollback, which checks the old stores before anything old writes
  again; and the rehearsal record and its limits.
- **`docs/RELEASE.md`:** the version rules, the steps from tag to recorded digests, the
  packages' visibility at the first release, and what to do when the workflow fails.
- **The release's settings:** step 4 adds `name: Nekomaru`, the Zerochan username and a
  review of `url_import.refused_networks` to the copied `config.yaml`, and step 5 checks
  the server's report of them and of the video downloader, whose sandbox Docker's
  default seccomp profile may refuse (SEC-001); allowing it is left to a separate
  decision. Added after the rehearsal; the report's command ran as written on the
  development instance.
- **The Compose project's name:** `env.example` sets `COMPOSE_PROJECT_NAME=nekomaru`, and
  DEPLOYMENT finds the old instance's project and checks that the two differ, since
  Compose identifies containers by project and would otherwise take over the old ones.
  Found reading the procedure after the rehearsal, whose directories had different
  names; podman-compose honoured the setting from `.env` in a probe.
- **OPERATIONS:** `dbcheck` accepts PostgreSQL 18's layout, where `PGDATA` lies inside the
  mount, and prints the major version, which replaces step 4's `cat`; the change is
  recorded with its rehearsal.
- AGENTS lists the new documents; ARCHITECTURE §8 describes the deployment's layout.
- **Rehearsal** ([DEPLOYMENT](../DEPLOYMENT.md#rehearsal)): forward through all eight
  steps, the secret rotation's 17 included, then back, on a throwaway instance set up as
  production is, with synthetic data across 20 of the 23 tables. Every check passed: 23
  tables and 162 rows identical after the restore and after the migrations, 31 media
  entries identical after the copy and after the rollback, the migrations to
  `9c3f6a1e2d47`, the rotation's renames with 0 conflicts and identical inventories, and
  reads and writes on the new instance and on the old one after going back.
- **Faults the rehearsal found,** corrected before the recorded run: the database
  directory's mode under `umask 077`, which kept PostgreSQL 19 from starting;
  `dbcheck`, which refused PostgreSQL 19's layout; and the rotation tool's `verify`,
  which failed on Nekomaru's server ([T-042](COMPLETED_TASKS.md#t-042)).
- **Negative checks:** a copy of the media made without root differed in all 31 entries;
  `dbcheck` refused a mount inside `PGDATA` and data from another host path, and still
  accepted PostgreSQL 11's layout.
- **Tests** (`ops/test_deployment_check.py`, 12): an exact copy is identical; changed
  bytes, a missing or an extra file, a changed permission and a retargeted link are each
  different; names are withheld unless asked for; a link is listed, not followed; a
  missing directory and malformed input are refused; equal and different row counts.
- **Mutation check:** leaving out the top directory fails 1; comparing only sizes and
  hashes fails 1; following links fails 2.
- **Results:** the operations tools' 39 tests pass in the release server image without
  network; black, isort and flake8 pass at CI's settings; the document links resolve. The
  server's code is unchanged, so its suites were not run again.

### Pre-review corrections — 2026-12-11

A reading of the change before its review found these; each is corrected, and the whole
procedure was rehearsed again as corrected.
- **Paths:** `<new>`, `<backup>` and `<tools>` must be absolute, since commands run from
  other directories and Docker reads a bare name after `-v` as a volume's name. The
  media's host path is named once, `<old media path>`.
- **A media path that is a link:** `cp -a` would have copied the link, and the new
  instance would have written to the old store. Step 3 now resolves the path first,
  checks that the copy is a directory with its own device and inode, and makes the
  manifests from the resolved path, as the rollback now does too.
- **The published address:** recorded before the window (`ports-old.txt`). Step 7 checks
  that the new client publishes exactly the same, so the access proxy stays the only way
  in.
- **Empty restart policies:** a container started without one reports an empty name.
  Step 1's record then had the retry count where the policy belongs, and the rollback
  would have set that as the policy. DEPLOYMENT's step 1 and OPERATIONS's step 1 now
  record `no` for it, with a note in OPERATIONS.
- **Step 2** prints `dump complete` only when `pg_dump` succeeds.
- **Step 4:**
  - It clears an exported `COMPOSE_PROJECT_NAME`, which would override `.env`'s.
  - It checks that no `<` is left from the template, and that the project has no
    container yet, since upstream's file uses the same service names.
  - Its wait asks over TCP, as the database's user, and says whether the database
    became ready. The image's first-start setup answers on the socket only, so the old
    wait could end during that setup.
  - The restore runs as a single transaction and prints `restore complete`. A failed
    restore keeps nothing, and the step says how to start it again.
- **Step 5** starts with `cd <new>`, which the second rehearsal showed to be missing.
- **Step 6** runs the rotation as root, whose checks read the new database's private
  directory.
- **Rolling back** from before step 3 skips the comparisons, which have nothing to
  compare against.
- **`ops/deployment-check.py`:**
  - `manifest` refuses a directory it cannot read. It used to skip that directory, which
    left its files out of both manifests and so out of the comparison.
  - `compare-manifests` refuses a file that lists no top directory, such as the empty
    file a failed `manifest` leaves.
  - Two more tests (14). The committed tool fails both. The test of an unreadable
    directory is skipped as root, who reads every directory.
- **Second rehearsal** ([DEPLOYMENT](../DEPLOYMENT.md#rehearsal)): every command block of
  DEPLOYMENT and the rotation, taken from the pages and run unchanged, forward and back,
  with the media path a symbolic link and the release's settings added at step 4. Every
  check passed:
  - the link resolved, and the copy was a directory with 31 entries identical;
  - the database became ready, the restore completed, and 162 rows were identical;
  - the server reported its name, the video downloader and four import sites;
  - the rotation's checks as in the first run;
  - `same address`, then reads and writes;
  - the rollback restored identical stores, the recorded policies, and the old password
    with all 24 media files.
  In a control, step 3 as first written copied the link, and the manifest check refused
  that copy.
- **A second reading** found two more; each is corrected:
  - **Exported variables.** Compose prefers a variable exported in the shell to `.env`'s,
    and upstream's `.env` uses the same names, so an exported `MOUNT_DATA` or `MOUNT_SQL`
    would have given the new instance the old stores. Every block that runs Compose now
    starts in `<new>` and clears the variables `.env` sets, so it also works in a new
    shell. Steps 4 and 5 create the containers first and show their mounts before any
    starts, and the head of the steps says why.
  - **Step 3's checks.** The check passed a copy that was never made, since `[ ! -L ]` is
    true of a missing path, and a repeated step 3 copied into the earlier copy. The copy
    is now made only where none exists, the check asks for a directory, and the page
    says to remove `<new>/data` before repeating the step.
  - The rehearsal record now gives the step-5 fault's real cause: each block ran in a
    shell of its own.
  - **Tests, with podman-compose, the lines taken from the page:** with `MOUNT_DATA`,
    `MOUNT_SQL` and the project's name exported, containers created without the `unset`
    mounted the old stores, and the `inspect` line showed it; with it, every mount was
    under `<new>`. Step 3 copied through a link, declined to copy a second time, and,
    given a mistyped path, printed no `the copy is a directory` while the comparison
    refused. These lines were not rehearsed in a third full run.
- **Results:** the operations tools' 41 tests pass in the release server image without
  network, as root (1 skipped) and as an ordinary user; black, isort and flake8 pass at
  CI's settings; the document links resolve.

### Review round 1 corrections — 2026-12-12

[Round 1](reviews/T-041.md#round-1) requested changes; all five findings are corrected,
and the procedure was rehearsed again, forward, back, and back from six points part-way
through ([DEPLOYMENT](../DEPLOYMENT.md#rehearsal)).
- **[T-041-F001](reviews/T-041.md#t-041-f001), Compose could change the old instance
  before the checks.** Compose now runs only through `newcompose`, which names the
  project, compose file and settings file and runs under `env -i`, so no variable from
  the shell reaches it (`COMPOSE_ENV_FILES` and every other one included). It only
  creates containers (`up --no-start --no-deps --no-recreate`), and in its own blocks.
  Before anything is created, step 4 checks that the settings are complete, that no old
  container is in project `nekomaru`, and that the project is empty. Before any new
  container starts, `newgate` runs a new command of the tool, `containers`, on `docker
  inspect` of the project. It requires exactly the services named, each running the
  release's image by ID (from `images.txt`, recorded from the digests you pulled), with
  exactly its own mounts under `<new>`, none of them an old store, as written or as
  resolved, and no host network, privilege or borrowed mounts. Only then does `docker
  start` start that one container: no Compose command starts anything.
- **[T-041-F002](reviews/T-041.md#t-041-f002), the client opened before its binding was
  checked.** The new client is created on a check address, `127.0.0.1:<check port>`,
  which the access proxy does not reach, so the instance stays closed through the
  rotation and the checks. `newgate` requires the client to publish exactly that address
  and nothing else, and runs again just before the rotation's step 15 starts it. Step 8
  checks through the check address, from the host and in a browser through an SSH
  tunnel. Step 9 is the decision to accept: it re-creates the client with the old
  address, checks it, starts it, and compares the address with the old client's. The
  page says that reopening is acceptance, and that a rollback after it discards users'
  writes.
- **[T-041-F003](reviews/T-041.md#t-041-f003), an early rollback could leave
  PostgreSQL stopped.** The rollback now acts on what exists, not on how far the window
  got. It stops the project's containers with plain Docker (none before step 5), always
  starts the old database and waits until it answers, and compares the database and
  the media store only against the records the window made. It says so when there is
  none. It checks that the old stores are closed before it starts the old server and
  client. Step 3 records the old store before copying, so a failed copy leaves the
  record in place. Step 1 changes the policies only after recording all three.
- **[T-041-F004](reviews/T-041.md#t-041-f004), the media comparison accepted incomplete
  records.** A manifest ends with a record of its entry count and the SHA-256 of its
  lines. `compare-manifests` refuses a manifest without it, one cut anywhere, one with a
  line removed or changed under it, malformed lines, and a path listed twice. `manifest`
  supports regular files and directories only: it refuses a store holding a symbolic
  link or a special file, or that is itself a link. Before the window, the page has the
  maintainer look for such entries.
- **[T-041-F005](reviews/T-041.md#t-041-f005), nothing excluded other writers.** A new
  helper, `oldclosed`, lists every container that mounts an old store, as written or
  resolved, and every container on the old database's networks. It also reports the
  database's published ports and network mode, and host processes with a file open in a
  store. It passes only when that is the old instance alone. It runs at step 1, before
  the backup, and again before a rollback reopens. Step 2 refuses another database
  session. The counts now carry a digest of each table's rows, so a row changed with its
  table's count unchanged shows. Taken before and after the dump, they show that nothing
  was written while it ran. The page says what the digests cover (rows as PostgreSQL
  prints them) and what they do not (sequences, indexes, permissions). Step 6 compares
  counts alone, since the migrations change rows' contents. Before the window, the
  page lists the host's scheduled jobs that name the stores, for the maintainer to pause
  any that write.
- **Rehearsal, third run** (2026-12-12): every block of the page as written, with
  podman, podman-compose and the release images built from scratch from `46b6f260`.
  Steps 5 and 6 ran in a shell exporting upstream's settings. Forward to the reopening,
  then back. The six partial windows each rolled back to identical stores and the old
  instance in service: after step 1, after step 2, during the copy, while recording the
  old store, with the new database running, and with the new server running. The
  negative checks were refused as they should be: `newgate` refused a `PORT` without an
  address, `MOUNT_DATA` and `MOUNT_SQL` at the old stores, and upstream's image. Step 4
  noticed a container already in the project. `oldclosed` refused a host process with a
  file open, another container mounting the store, and another on the database's
  network. A row changed under an unchanged count was found. The contents digests of all
  23 tables matched between PostgreSQL 11.22 and 19.0. The run found two faults, both
  corrected and run again: `newgate` named old stores only as resolved, and a rollback
  without a record printed the tool's error.
- **Results:** the operations tools' 56 tests (41 before, 15 new) pass in the release
  server image without network, as root (1 skipped) and as an ordinary user. black,
  isort and flake8 pass at CI's settings, and the document links resolve.
- **Not verified:** Docker Engine and Docker Compose v2 themselves, which this machine
  does not have; a copy of production's data; and the browser and access proxy, for
  which API requests stood in.

### Review round 2 corrections — 2026-12-13

[Round 2](reviews/T-041.md#round-2) resolved T-041-F004 and left four findings open;
each is corrected, and the procedure was rehearsed a fourth time
([DEPLOYMENT](../DEPLOYMENT.md#rehearsal)).
- **[T-041-F001](reviews/T-041.md#t-041-f001), creation before the checks.**
  - The compose file uses the long bind syntax with `create_host_path: false`, so a
    missing source stops the creation instead of being made on the host.
  - Before every creation, `newplan` runs the tool's new `compose-config` on what
    `newcompose config` resolved. It requires the three services, images by digest,
    exactly the expected binds (none that creates its source, none in the short syntax)
    and the expected published address.
  - It then checks on the host that `<new>` and its three paths exist without links,
    lie neither in nor around an old store, and are not the same directory as one
    (device and inode).
  - `newgate` now checks, on the host, that every inspected mount source exists without
    links. Step 4 checks that `mkdir` made the database directory and that it is empty.
  - One Docker daemon: Prepare requires no `DOCKER_` variable and records the daemon's
    ID. `samedaemon`, run by `newcompose` and `newgate`, requires both the shell's Docker
    and Compose's (under `env -i`) to answer that ID.
- **[T-041-F002](reviews/T-041.md#t-041-f002), the reopening gate took a typed
  address.** A new tool command, `old-binding`, reads the old client's saved
  `docker port` output. It supports only one binding of port 80 to one IPv4 address that
  is not every interface's, and refuses anything else; Prepare runs it, so an
  unsupported setup stops before the window. Every gate (`compose-config`,
  `containers`) takes `--old-ports` and `--publish old`, so at reopening the expected
  address comes from that file, never from what is typed. A check address must be
  `127.0.0.1:PORT` and differ from the old address. Step 9 also sets `PORT` from the
  file.
- **[T-041-F003](reviews/T-041.md#t-041-f003), the rollback misread interrupted records
  and stopped others' containers.** Every record a rollback reads is written to a
  `.tmp` file and renamed when complete: the restart policies, counts, dump, manifests
  and container lists. The rollback compares only against complete records and tells a
  failed read ("repeat this step") from a difference ("stop"). It stops only the
  containers recorded as the window's own: `newrecord` after each creation, and the
  dump's copy container. Step 5's creation requires the project to be empty, so nothing
  else is ever recorded.
- **[T-041-F005](reviews/T-041.md#t-041-f005), writers to the old stores.** The old
  database is stopped at the start of step 2 and stays stopped until acceptance or
  rollback, so nothing reaches it from a container or the host. `olddbcheck` confirms its
  directory holds the whole database. The directory is copied, and the counts and dump
  come from that copy, run by the old database's image in a container without network,
  then removed. The media store is recorded before the copy, checked again after it, and
  again before reopening. `oldclosed` must run as root, and refuses a process scan that
  could not read every process.
- **Tests:** the ops tests grow from 56 to 64. New: `old-binding`'s accepted and refused
  bindings; reopening from the saved ports (an all-interface address typed in both
  places is refused); check addresses; and `compose-config` on Compose v2's and
  podman-compose's forms, refusing the short syntax, `create_host_path`, other sources,
  writable config, named volumes, images without a digest, another project or service,
  privilege, host network and other ports.
- **Rehearsal, fourth run** (2026-12-13), with release images built from scratch from
  `70043de2`, GNU `find` and `grep`, and every block as written:
  - forward through reopening, steps 5 and 6 in a shell exporting upstream's settings,
    then the full rollback;
  - rollbacks after step 1, after step 2, during step 2, with the count file cut short,
    during the copy, after step 4 refused an occupied project, after step 5, and after
    step 6;
  - negative checks for each new gate.
  The run found three things, each changed and run again: wording, step 5's emptiness
  check, and the stand-in scan. The third run had used compatible substitutes for
  `find` and `grep` from the machine's tooling; this run used GNU's.
- **Results:** 64 ops tests pass in the release server image without network, as root
  (1 skipped) and as an ordinary user. black, isort and flake8 pass at CI's settings,
  and the document links resolve.
- **Not verified:** Docker Engine and Compose v2 (their resolved configuration's form
  from documentation, tested on an example); `oldclosed`'s whole-host scan as root;
  production data; the access proxy and browser.

### Review round 3 corrections — 2026-12-13

[Round 3](reviews/T-041.md#round-3), the final pass, left two Critical findings, which
justify a fourth round, and one High accepted as non-blocking; all three are corrected,
and the procedure was rehearsed a fifth time ([DEPLOYMENT](../DEPLOYMENT.md#rehearsal)).
- **[T-041-F001](reviews/T-041.md#t-041-f001), writes before isolation, and shared
  subtrees.**
  - The helpers are defined before Prepare. Prepare runs `apart` before creating
    anything: `<new>` and `<backup>` must not exist, and the directory each is made in
    must exist without links, lie in no old store by path, and be no directory of an
    old store under another name (`find -samefile` compares device and inode, so a bind
    mount of a store's directory is found).
  - `nomounts` refuses a file system mounted at or under a directory. It runs before
    each copy (step 2 into `<backup>`, step 3 into `<new>`), in `newplan` for both
    directories, and in `newgate` for `<new>`.
  - Copies are always fresh: step 3 stops at an existing `<new>/data`, as one chain in
    which `identical` describes a copy made by that run. Repeating a step removes a copy
    only through `removecopy`, which accepts only the window's three copies, as
    directories without links and with nothing mounted in them, and removes with
    `--one-file-system`.
  - Prepare checks this host's Compose: a probe binding a missing source with
    `create_host_path: false` must be refused and create nothing.
- **[T-041-F002](reviews/T-041.md#t-041-f002), the check address on older Engines.**
  The procedure requires Docker Engine 28.0.0 or later. Prepare checks the server's
  version and stops on an older one, since before 28.0.0 a port published on
  `127.0.0.1` can be reached from the same network segment and the client serves media
  without a sign-in. A known limit now says that reopening proves binding continuity
  only: the host's network and firewall decide who else reaches that address, as before
  the window.
- **[T-041-F003](reviews/T-041.md#t-041-f003), unrecorded starts and an optimistic
  stop.** `newgate` refuses any project container missing from `new-containers.txt`, so
  nothing unrecorded starts. The rollback's first step is `stopwindow`, on the recorded
  daemon: it reads each recorded container's state. A container that no longer exists
  is reported gone; any other failed read stops it. It ends `the window's containers
  are stopped` only when each one is stopped.
- **Rehearsal, fifth run** (2026-12-13), with release images built from scratch from
  `4cbc7523`:
  - every block as written, forward through reopening and back;
  - rollbacks after Prepare, after a repeated step 3, and after step 6;
  - negative checks for `apart` (existing, linked, inside, bind-mount alias),
    `nomounts` and `removecopy` with a mount inside the copy, `removecopy` on other
    paths, `newgate` with an unrecorded container, `stopwindow` with a failing daemon,
    an older Engine, and the Compose probe against a source-creating file.
  The run found one fault, changed and run again: step 3, repeated with its copy in
  place, skipped the copy but still compared the old one.
- **Results:** the tool is unchanged this round; its 64 tests passed as before. The
  document links resolve.
- **Not verified:** Docker Engine and Compose v2 themselves (the Engine version and
  daemon ID were stand-ins); `oldclosed`'s whole-host scan as root; production data;
  the access proxy and browser.

### Review round 4 corrections — 2026-12-13

[Round 4](reviews/T-041.md#round-4) found both Critical findings still open; both are
corrected, and the procedure was rehearsed a sixth time
([DEPLOYMENT](../DEPLOYMENT.md#rehearsal)).
- **[T-041-F001](reviews/T-041.md#t-041-f001), writes after a refusal, and escaped mount
  paths.**
  - Prepare is one function, `prepare`, which stops at its first failure. It checks the
    `DOCKER_` variables and `apart` before creating anything. Then it creates the two
    directories, records their device and inode in `dirs.txt`, and records the images
    atomically.
  - `ourdirs` checks that `<new>` and `<backup>` are still those directories (not
    links, the recorded device and inode, nothing mounted in them). Every later block
    that writes to them runs only after it passes: a chain beginning with it, or an
    `if ourdirs; then … fi`. The same goes for `newplan`, `newgate`, `newrecord`,
    `removecopy`, `stopwindow` and the rollback's comparisons. The rotation's backup
    folder is now `<backup>/rotation`, inside the checked directory.
  - The paths (`<new>`, `<backup>`, `<tools>` and the old stores, resolved) may hold
    only letters, digits, `.`, `_`, `-` and `/`; `apart` and `nomounts` refuse others.
    The kernel escapes only other characters in mount paths, so a mount at or under a
    plain path always shows its plain prefix; `nomounts` compares the kernel's fields
    as written.
- **[T-041-F002](reviews/T-041.md#t-041-f002), ingress before acceptance.** Nothing of
  the new instance publishes a port before reopening, so no check of Docker's routing
  policy is needed for the window.
  - The check address is gone. Step 4 sets `PORT` from the old client's saved ports.
    Step 6 creates the client on that address but does not start it; the rotation's
    step 15 does not start it either. Step 9 checks it with `newgate` and starts it,
    which reopens.
  - Step 8 checks through a copy of the client created with `--network none`, gated on
    having no network, no published port and only `<new>/data` read-only, and probed
    with `docker exec … wget`.
  - The Engine minimum was there only for the check address, and is dropped. A known
    limit now says that the host's network, firewall and Docker settings, an Engine
    before 28.0.0 included, decide who else reaches the reopened address and the bridge
    network, as they do for the old instance.
- **Rehearsal, sixth run** (2026-12-13), with release images built from scratch from
  `0d6c7677`:
  - every block as written, forward through reopening and back;
  - rollbacks during step 8 and after Prepare;
  - negative checks: Codex's case of `<backup>` a link into the old store (Prepare
    refused and the old store was unchanged), a mount under a name with a tab and a
    backslash, a path with a space, `<backup>` swapped during the window, and a check
    client created with a network.
  The rehearsal driver first ran two rollbacks with the wrong block numbers; they were
  repeated.
- **Results:** the tool is unchanged; the document links resolve.
- **Not verified:** Docker Engine and Compose v2 themselves (the daemon ID was a
  stand-in); `oldclosed`'s whole-host scan as root; production data; the access proxy
  and browser.

### Review round 5 corrections — 2026-12-13

[Round 5](reviews/T-041.md#round-5) found both Critical findings still open; both are
corrected. For F002 the maintainer chose, of three options offered, to isolate the
backend rather than check Docker's settings or accept the risk. The procedure was
rehearsed a seventh time ([DEPLOYMENT](../DEPLOYMENT.md#rehearsal)).
- **[T-041-F001](reviews/T-041.md#t-041-f001), writes through links inside the
  directories.** `ourdirs` now also refuses any symbolic link, and any regular file with
  more than one name, anywhere inside `<new>` or `<backup>`. Either could lead a write,
  or a removal, to an old store's file. Every write still runs only after it passes,
  step 4's copies included.
  - Step 7 first requires `<backup>/rotation` not to exist yet, so the rotation makes
    its folder fresh inside the checked directory. It then runs `ourdirs` before each of
    the rotation's steps, which go on only when it prints `directories as made`.
- **[T-041-F002](reviews/T-041.md#t-041-f002), the backend reachable before
  acceptance.**
  - The compose file adds two services in the profile `closed`: `sql-closed`, with
    `network_mode: none`, and `server-closed`, sharing only `sql-closed`'s loopback
    (`network_mode: service:sql-closed`, `POSTGRES_HOST: 127.0.0.1`). They use the same
    images and binds and never restart by themselves.
  - Steps 5 to 8 run on them: restore, migrations, the rotation and the checks. So
    until acceptance nothing outside the host can reach the database or the API,
    whatever Docker's routing allows.
  - At step 9, the closed services stop, and the production `sql`, `server` and
    `client` are created over the same data, gated, and started. The database starts
    only after both closed containers are checked stopped; then the server, then the
    client on the old address.
  - The tool's `compose-config` checks the five services: the closed ones' network
    modes, profile and restart, and that the production ones have no network mode and
    no profile. `containers` requires `sql-closed`'s network mode `none`, and
    `server-closed`'s `container:` followed by `sql-closed`'s ID. It refuses a
    production service with `none`, `host` or `container:`.
- **Tests:** 66 ops tests (64 before), as root (1 skipped) and as an ordinary user.
  black, isort and flake8 pass at CI's settings.
- **Rehearsal, seventh run** (2026-12-13), with release images built from scratch from
  `8dc8a530`:
  - every block as written, forward through reopening and back;
  - the closed containers had only a loopback interface, and nothing published a port
    before step 9;
  - rollbacks with the closed services running and part-way through step 9, repeated
    after the rehearsal driver's own cleanup first failed;
  - negative checks for a link and a second name planted inside the directories.
- **Not verified:** Docker Engine and Compose v2 themselves (the daemon ID was a
  stand-in); `oldclosed`'s whole-host scan as root; production data; the access proxy
  and browser.

### Review round 6 corrections — 2026-12-13

[Round 6](reviews/T-041.md#round-6) resolved T-041-F001 and kept the isolated design; it
left F002 open at step 9's handover. Both points are corrected, with the availability
limit it noted.
- **[T-041-F002](reviews/T-041.md#t-041-f002), the handover.**
  - `closedstopped` reads each closed container on its own and requires exactly one of
    each, reporting `false`. A read that fails is not a stop; `sort -u` over several
    answers is gone.
  - `handover`, one function that stops at its first failure, gates the five
    containers and checks the closed ones stopped, then starts the production
    database. It requires it to answer within two minutes, then checks the gate and the
    stop again, then starts the server, waits for it and runs `verify`. The client's
    start is chained on the gate and the stop check too. Run again after a failure, it
    starts nothing unchecked.
  - The acceptance boundary is the production database's start, since on a host whose
    Docker lets other machines reach bridge networks the database or the API could be
    reached before the client starts. Step 9, "How it stays reversible" and the
    rollback's opening say so.
- **The availability limit F001 noted:** an interrupted rotation can leave a file with
  two names in `<new>/data`, which `ourdirs` refuses. `ourdirs` is now two checks of one
  directory each (`ourdir`). The rollback, which writes only to `<backup>`, checks only
  `<backup>`, so such a pair no longer holds it up. Step 7 says how to finish the
  rotation's move, after which `ourdirs` passes again.
- **Rehearsal, eighth run** (2026-12-13), with release images built from scratch from
  `9bbc917f`:
  - every block as written, forward through reopening and back;
  - `handover` refused, starting nothing, with the closed services running, a
    container missing from the record, and the closed server removed;
  - with a database that never answers, it stopped before the server's start;
  - with an interrupted rotation's second name in `<new>/data`, `ourdirs` refused and
    `ourdir <backup>` passed;
  - the rollback after the closed server's removal ended as the full one did.
- **Results:** the tool is unchanged; the document links resolve.

Review round 7 approved T-041 ([record](reviews/T-041.md#round-7)). Its non-blocking finding [T-041-F006](reviews/T-041.md#t-041-f006), the stop check's exit status and the client start's dependence on a completed handover, is accepted under the review cap; its follow-up is [T-044](TASKS.md#t-044).

<a id="t-044"></a>

## T-044 — Require explicit handover success before reopening the client

**Status:** Complete; approved in its own review (round 3, the final pass)
**Owner:** Implementer
**Phase:** 5 follow-up
**Priority:** Non-blocking for Phase 5
**Depends on:** T-041
**Relevant context:** [T-041-F006](reviews/T-041.md#t-041-f006)

### Acceptance criteria

- The stopped-state gate requires a successful inspection and exactly
  one stopped result per closed container. A synthetic inspection
  that prints `false` and exits nonzero prevents startup.
- The client start requires a successful handover for the current
  window and its recorded containers. A failed or interrupted readiness
  or media verification prevents the client start when its block is
  run separately. A completed handover still permits the client to open.

### Built — 2026-12-13

All in [DEPLOYMENT](../DEPLOYMENT.md#steps)'s shell, step 9; the tool is unchanged.

- **The stop check:** `closedstopped` keeps each closed container's inspection in a
  variable and requires the command to succeed as well as answer `false`. A read that
  fails is not a stop, whatever it printed.
- **The handover's record:** each run of `handover` first withdraws an earlier run's
  record. Only a run that ends with `verify` passing writes
  `<backup>/handover.txt`, a copy of `new-containers.txt` written whole
  (`.tmp` and `mv`), after `ourdir <backup>`.
- **The client's start:** step 9's client block begins with `handedover`. It requires
  `<backup>` as Prepare made it, and the record, identical to the containers the window
  has recorded. A handover leaves a record only once it renames it into place, its last
  action. A run that failed or was interrupted before then leaves no record, even one run
  again after an earlier completion, so the client does not start. One interrupted after
  the rename has verified the containers, and its record stands (round 1's checks).
- **Checks:** 34 controls, run again just before the commit, ran the helper block and
  step 9's client block as published, extracted from DEPLOYMENT, with a stand-in for
  `docker`. `newgate`, which T-044 does not change, was a stub that passes. Everything
  else ran for real: `ourdir`, `find`, `stat`, `cmp`, `cp`, `mv` and `rm` on real
  directories. All 34 passed. The controls covered:
  - the stop check: a read that prints `false` and fails, for either closed service;
    a running, a missing and a duplicate closed container; a handover after a failed
    read starting nothing;
  - the client after a handover that stopped at the database's readiness, the server's
    start, the tool's copy, the API's readiness or `verify`, or that was killed during
    `verify`: no record, the client not started;
  - a completed handover: the database, then the server started, the record naming
    the recorded containers, and the client opening on the same address;
  - a completed handover followed by a run that failed at the stop check, the
    database's readiness, the API's readiness or `verify`; a record for other
    containers; a record that is a link; no record at all: each refused.
- **Mutations:** each of four changes made controls fail (5, 6, 14 and 1 of 34): the
  earlier stop check, no withdrawal at the start, the record written before `verify`,
  and `handedover` without the comparison.
- **Not verified:** no podman rehearsal of the changed step: Docker and the
  containers were a stand-in. The record and its check are plain files in `<backup>`,
  and the commands around them are unchanged from the eighth run.

### Review round 1 corrections — 2026-12-13

[Round 1](reviews/T-044.md#round-1) passed the stop check and found three Medium findings
and one Low. Each is corrected in DEPLOYMENT's shell and prose; the tool is unchanged.
- **[T-044-F001](reviews/T-044.md#t-044-f001), rollback.** `stopwindow` withdraws
  `handover.txt` before it stops anything, so after rollback step 1 the client cannot
  start until a new `handover` completes. `handedover` also requires the handed-over
  database and server to be running, one of each, each read succeeding.
- **[T-044-F002](reviews/T-044.md#t-044-f002), the media check.** `handover` captures
  `verify`'s report and prints it. It records only when `verify` exits zero and the
  report is identical to the rotation's step 13 report,
  `<backup>/rotation/verify-after.txt`, which must exist and not be empty. A report that
  exits zero with a missing generated thumbnail no longer passes.
- **[T-044-F003](reviews/T-044.md#t-044-f003), overlapping work.** DEPLOYMENT now states
  the rule the helpers rely on: one block at a time, in one session, and nothing else
  creating, removing or recording the project's containers. It also gives the check
  before going on after a lost session: `ps -s <session ID>` lists no process of it.
  Within `handover`, the record is the copy of `new-containers.txt` it took at its
  start, renamed into place only if that file is unchanged at the end, so it names the
  containers it gated and verified. A lock was considered and not adopted: under
  podman, a lock held while starting a container stays held by the container's monitor
  for the container's lifetime (shown on this machine).
- **[T-044-F004](reviews/T-044.md#t-044-f004), the temporary name.** The copy is a new
  file from `mktemp` in `<backup>`, renamed with `mv -T`, which refuses a directory at
  `handover.txt`. Each run first removes `handover.txt` and any earlier run's copy, and a
  directory at either name stops it before anything starts.
- **Checks:** the harness now has 61 controls, run on the published blocks with
  the same stand-ins, and all 61 passed. It covers the round 1 cases: rollback step 1
  with the same IDs, including the backends started again by hand; either backend
  stopped or unreadable, and two databases; a zero-exit report with a missing
  thumbnail; no or an empty step 13 report; a re-record during `verify`; a directory
  appearing at the record's name during `verify`, and one there before the start; a
  directory at an earlier copy's name; and an earlier run's copy removed by the retry.
  Nine mutations each made controls fail: the four above (5, 8, 20 and 2 failures), and
  five more:
  - `stopwindow` keeping the record (2);
  - no running check (2);
  - exit status without the report (3);
  - the record copied from the current file at the end (3);
  - `mv` without `-T` (1).
- **Not verified:** no podman or Docker rehearsal of the changed steps; `newgate` and
  `samedaemon`, which T-044 does not change, were stubs that pass.

### Review round 2 corrections — 2026-12-13

[Round 2](reviews/T-044.md#round-2) resolved T-044-F001 and T-044-F004 and kept F002
and F003 open as Medium, with no Critical finding. This is the last correction round
under the review cap.
- **[T-044-F002](reviews/T-044.md#t-044-f002), the rotation's other branches.** Step 7
  now allows the rotation only its own steps, or that same operation's *Finish*. Both
  leave the step 13 report in `<backup>/rotation`, the report `handover` compares with.
  Any other branch of its rollback section is not followed inside the window: a new
  recovery point in a new backup folder, a new operation, or a restore of its recovery
  point. The whole window is rolled back instead, which the window's copies always
  allow before the handover, and a new window planned. The comparison stays against a
  report accepted while closed.
- **[T-044-F003](reviews/T-044.md#t-044-f003), Docker's outstanding work.**
  - The rule now applies after every interrupted block, not only a lost session:
    Ctrl-C, a kill, or a lost session. Before anything else the operator runs a new
    helper, `settled`. It requires the recorded daemon, then queries `docker events`
    over fixed time bounds for the project's containers and for the copy and the check
    client. It returns only after five whole minutes, all after its own start, with no
    event from any of them. A start, stop, exit or command in a container that Docker
    finishes later shows as an event and holds it. The rollback's opening and step 9's
    retry point to it.
  - The session ID is noted in the root bash that runs the blocks, after any `sudo` or
    `su`.
  - DEPLOYMENT's known limits say that Docker does not show requests still under way.
    `settled` covers a request that finishes within five minutes of the interruption,
    and the helpers do not detect overlapping work.
- **Checks:** the harness has 70 controls, all passed. The nine new ones cover
  `settled`:
  - no event: it returns, not before five minutes after it started, and its first
    query starts no earlier than its own start;
  - an event before it started does not hold it;
  - a start finishing 100 s in holds it to 400 s or more, and it shows that event;
  - a check-client event holds it to 500 s or more;
  - it refuses when the events cannot be read, or on another daemon.

  All eleven mutations made controls fail. The nine of round 1 gave 5, 8, 20, 2, 2,
  2, 3, 3 and 1. The two new ones: querying before five minutes had passed (5), and
  leaving out the copy's and check client's events (1). `docker events` with these
  time bounds and filters was run on podman: it exited 0, printed nothing with no
  event, and listed a probe container's events. The published `settled` also ran live
  on podman (`docker` as podman, `samedaemon` stubbed). A container labelled as the
  project ran 61 s in. `settled` printed its events while they were within five
  minutes, and returned at 391 s, the first 30 s check after five minutes had passed.
- **Not verified:** no Docker or podman rehearsal of the changed steps; no live `sudo`
  or `su` disconnect; Docker's own `events` query was not run (taken from its
  documentation; podman's was).

Review round 3, the final pass, approved T-044 ([record](reviews/T-044.md#round-3)).
Its finding [T-044-F003](reviews/T-044.md#round-3-f003), recovery after an interrupted
block, is a Medium limit accepted under the review cap: `settled` cannot prove that
Docker's outstanding work has ended, and its filters do not cover the old services or
the rotation's one-off container. Its follow-up is [T-045](TASKS.md#t-045).

<a id="t-046"></a>

## T-046 — Show the wordmark alone in the navigation

**Status:** Complete; approved in review round 1 (2026-12-14)
**Owner:** Implementer
**Phase:** post-launch (after Phase 5)
**Priority:** Maintainer's request after launch
**Relevant context:** [PRD-001, after the first deployment](DECISIONS.md#prd-001-after-launch), [WEB_SPEC §5, §8](../WEB_SPEC.md#components)

### Acceptance criteria

- The navigation's Home item shows the wordmark ("Nekomaru" with the paw-print "o")
  without the cat, legible at its rendered height, in both themes.
- "Home" stays the item's accessible name; the logo stays hidden below 1001 px as before.

### Built — 2026-12-14

- `client/img/logo-small.png` (365 × 96, RGBA) is the wordmark cut from
  `client/img/logo.png`. The letters are taken by colour right of the cat; pieces smaller
  than 2000 px (whisker tips) are dropped; the white sticker outline is redrawn as a
  12 px dilation of the letters. A palette PNG left a rough edge on the dark theme, so it
  stays full colour (about 20 KB).
- The template and styles are unchanged: the image keeps `height: 2.3em`.
- **Checks** (development instance, signed in, headless Chrome and Firefox): at 1280 px
  the wordmark renders 139 × 36 in both themes; at 375 px it is hidden, as before.

Review round 1 approved T-046 ([record](reviews/T-046.md)): the asset is the wordmark
alone, 365 × 96 RGBA, and the Home link keeps its accessible name and the narrow-window
fallback. It ships in release 1.1.0.

<a id="t-047"></a>

## T-047 — Fit the featured frame to the artwork, and link it to its post

**Status:** Complete; approved in review round 2 (2026-12-14)
**Owner:** Implementer
**Phase:** post-launch (after Phase 5)
**Priority:** Maintainer's request after launch
**Relevant context:** [PRD-001, after the first deployment](DECISIONS.md#prd-001-after-launch), [WEB_SPEC §6](../WEB_SPEC.md#homepage)

### Acceptance criteria

- The featured artwork keeps its own shape: no box or bars behind an image that is not
  4:3, nothing cropped, at most as wide as the card and no taller than two thirds of the
  window.
- For a viewer who may view posts, a featured image or animation links to its post; video
  and Flash keep their controls. The link's name is the artwork's alternative text, and
  keyboard focus shows a ring around the artwork.

### Built — 2026-12-14

- `home_view.js`: the content control is given the card's width and two thirds of the
  window's height (at least 200 px), so its fit keeps the image's shape. A viewer with
  `posts:view` gets `featuredPostUrl` for an image or animation, and the template renders
  the container as a link (`a.post-container.home-featured-link`). A linked image skips
  the notes overlay, since notes can hold links.
- `home-view.styl`: the container has no background; the artwork has the 18 px corners;
  a focused link draws the focus ring on the artwork.
- **Checks** (development instance, signed in as an administrator; a 900 × 1500 and an
  1800 × 700 test post, tagged, each featured in turn):
  - Chrome, both themes, 1280 and 375 px: the tall image 396 × 660 centred in an 828 px
    card at 1280, 296 × 493 at 375; the wide one 828 × 322 and 296 × 115; the container
    background transparent; no horizontal scrolling. Link `post/<id>`, named
    "Post #<id>, tagged …"; no notes overlay; clicking opens `/post/<id>`.
  - Chrome, keyboard: 17 Tab presses reach the link; the artwork shows a 3 px solid ring,
    offset 3 px, in the focus colour (light `#0b6fc2`, dark `#f7a8b0`).
  - Firefox, wide image, both themes and widths: the same measurements, link, name and
    navigation. Two of eight Firefox loads showed no featured card at all: see T-049.
  - prettier and eslint pass on `home_view.js`.
- **Not verified:** a featured video or Flash post (not linked by design); Firefox's
  keyboard focus ring (the style is the same rule Chrome showed).

### Review round 1 corrections — 2026-12-14

- **F001, the link's privilege.** `api.hasPrivilege` matches by prefix, so `posts:view`
  also counted `posts:view:featured`. New `api.hasExactPrivilege(name)` checks the one
  named privilege, as the server does; the homepage uses it for both the artwork's link
  and the caption's post link, which the template now writes itself instead of
  `makePostLink`. A viewer with `posts:view:featured` but not `posts:view` gets the
  artwork unlinked, with its notes, and a plain post number.
- **F002, the height cap.** The 200 px floor is gone: the frame's limits are the card's
  width and `floor(innerHeight × 2 / 3)`, in any window.
- **F003, the specification.** WEB_SPEC §6 says video and Flash show no notes on the
  homepage, as before; it describes the card width as a maximum, small images at their
  own size with upscaling off (the default), and the featured-only viewer. §9's check
  covers that viewer.
- **Checks** (development instance rebuilt from this tree; post 572, 900 × 1500, with a
  note, featured; the instance's policy split for the run, `posts:view` regular and
  `posts:view:featured` anonymous, then restored; headless Chrome):
  - signed out, 1280 × 900 and 375 × 800: the featured card shows, its container a
    `div`, six notes nodes, caption "… · @572" with no link; the server answers
    `/api/post/572` with 403 for the same viewer;
  - signed in as administrator, 1280 × 900: a link to `post/572`, no notes, the caption
    linking to `user/…` and `post/572`;
  - short windows: 375 × 250 gives a 100 × 166 frame (cap 166), 1280 × 300 gives
    120 × 200 (cap 200), 375 × 251 gives 100 × 167 (cap 167); no horizontal scrolling;
  - each load signed out logs two unhandled "Insufficient privileges" rejections, from
    startup's tag- and pool-category requests under this policy (upstream's
    `main.js`), not from the homepage;
  - prettier and eslint pass on `api.js` and `home_view.js`.

Review round 2 approved T-047 ([record](reviews/T-047.md#round-2)): the artwork and the
caption use the exact `posts:view` decision, a featured-only viewer keeps the notes and
gets no post link, and the frame keeps the two-thirds cap in short windows. Firefox's
featured-only case is unverified. It ships in release 1.1.0.

<a id="t-048"></a>

## T-048 — Fold the first deployment's lessons into the procedure, and document updates

**Status:** Complete; approved in review round 4 under the maintainer's decision (2026-12-14)
**Owner:** Planner
**Phase:** post-launch (after Phase 5)

The first production deployment (2026-12-14) followed DEPLOYMENT and needed these
changes, made by hand during the window. They go into the procedure:
- **Unstable inode numbers.** On a union filesystem such as Unraid's user shares, the
  device and inode a path reports can change between lookups, so `ourdirs` would refuse
  later in the window. The new and backup directories go on a filesystem with stable
  inodes (there, the disk's own path). Add a check before Prepare.
- **The old database publishes a port.** `oldclosed` refuses while the old database
  publishes one; remove the publication before the window.
- **The old client publishes on every interface.** `old-binding` refuses; publish the old
  client on the one address the access proxy uses before the window.
- **Step 8 starts its requests before the check client answers.** Wait for it first.
- **No `secret:` line in `config.yaml`.** The old value is then the built-in default;
  OPERATIONS' rotation steps 5 and 11 handle it (step 11 adds the line).
- **Rotation step 14 takes the account name**, not a password; say so.
- **Compose v5** rendered the plan in a form `compose-config` accepted.
- **Updating to a later release** is not documented: add a short procedure for releases
  without a migration (image digests in `.env`, recreate, check, way back).

### Written — 2026-12-14

- DEPLOYMENT, *What you need*: Compose v2 or later (v5.8.1 in production), `findmnt`, the
  hand-installed Compose plugin lost on a reboot, and stable inode numbers for `<new>`
  and `<backup>`. `apart` refuses a parent on a FUSE file system (`findmnt`'s last line,
  for stacked mounts); checked here on an ext4 mount (accepted) and a FUSE one (refused).
- DEPLOYMENT, *Find the old instance*: the old database publishes no port, and the old
  client publishes on exactly one IPv4 address, both settled before the window.
- DEPLOYMENT step 8 waits up to 30 s for the check client before its requests.
- OPERATIONS rotation step 5 takes the built-in default `change` when `config.yaml` has no
  `secret:` line; step 11 then adds the line; step 14 says `<administrator>` is the
  account's name and the passwords are typed at prompts.
- DEPLOYMENT, new *Updating to a later release*: prepare and check the images, back up
  `.env` and a database dump, switch the digests, recreate `server` and `client` with
  `--no-deps`, check, and the way back. Its blocks parse (`bash -n`); it has not run
  yet: release 1.1.0 is its first use.
- DEPLOYMENT's rehearsal record notes the production deployment and the five changes.

### Review round 1 corrections — 2026-12-14

- **F001, schema.** *Updating* now requires, before anything changes, that the
  database's Alembic revision is the one head of both the running server image and the
  new one (`sameschema`). Each head is read with `alembic heads` from the image, with its
  entrypoint replaced, no network and placeholder database settings. Otherwise it says
  to plan a window.
- **F002, recovery point.** `backup` makes a new private folder per attempt
  (`mktemp -d`), refuses unless `.env` names the running images, refuses a second backup
  in one session, and marks the folder `complete` only after the settings and a dump
  that `pg_restore --list` reads. `switch` and the way back need a complete folder;
  `switch` also needs `.env` unchanged since the backup.
- **F003, Unraid views.** `apart` reads the file system type with `stat -f`, whose
  status is kept and which reports the file system the path is on: FUSE is type
  `65735546`. On a host whose `/mnt/user` is FUSE, it also compares paths within their
  shares (the part after `/mnt/<view>/`), so a new folder that lies in, or would hold, an
  old store's share path is refused whatever the views. The prerequisites say where to
  put the new folders on Unraid; `findmnt` is no longer needed.
- **F004, one daemon.** Every update command goes through `dk` (`env -i` Docker), and
  `current` proves the three services are single running containers created from
  `<new>`'s compose file, with the server and client on the images `.env` names.
- **F005, configuration.** Rotation step 5 now prepares the new `config.yaml` (the old
  one without `secret:` lines, a final line break, then the new `secret:`); step 6 checks
  it with the server's own loader (`yaml.SafeLoader`) before anything is renamed: every
  other setting equal and the new secret in effect. Step 11 installs that file with
  `cat >`, keeping the file's owner and mode.
- **F006, bounds.** Step 8's requests are bounded (`timeout 15`, `wget -T 5`, a 30 s
  deadline). The update's `ready` gives each request 5 s and gives up after two minutes;
  steps 4 and 5 chain every command with `&&`, and the way back runs the same checks.
- **Notes.** The old-instance settings paragraph says which check refuses each
  (`old-binding` in Prepare, `oldclosed` at step 1). STATUS gives the production
  database's revision after the deployment.
- **Checks:**
  - **Update rehearsal**, on an isolated Podman 5.8.9 engine driven by Docker CLI 29.5.3
    and Compose v5.8.1, the versions on the production host. Its five blocks ran as
    written, placeholders substituted, from release 1.0.0's published images to a
    candidate built from this tree and pushed by digest to a local registry; 31 checks
    passed. They cover refusals and recovery:
    - refusals: `sameschema` with the database set back to `a26be277dcfd`; `current`
      through a symbolic link to `<new>`; `switch` without a complete backup; a second
      `backup` in the session; a retry's `backup` after `switch`;
    - one daemon: `current` with a stray `DOCKER_HOST` in the shell;
    - an interrupted dump: no `complete`, `u` unset;
    - forward: same database container, `schema 9c3f6a1e2d47`, `ready`, both containers
      `1.1.0-rehearsal`;
    - the way back: 1.0.0 again, `.env` identical to the original;
    - an unpullable image: step 4 stopped at `up` with no check after it, then the way
      back; `ready` with the client stopped gave up at 121 s.
  - **`apart`**, as written: a real FUSE parent (`fuse.portal`, type `65735546`) refused.
    In a simulated Unraid tree (`/mnt` rewritten to a test root, `/mnt/user`'s probe
    pointed at a FUSE mount), separate shares passed and a new folder or backup inside
    a store, or holding one, through the other view was refused; 8 cases.
  - **Rotation config**, steps 5 and 6 as written on 11 YAML fixtures with the server
    image's PyYAML:
    - checked: plain, no final newline, no secret, comment last, empty, quoted key,
      two `secret:` lines, a nested `secret`;
    - not checked: flow mapping and a document end marker (parse errors), a block-scalar
      secret (`differs`).
  - Every `sh` block in DEPLOYMENT (36) and OPERATIONS (21) parses with `bash -n`.
- **Not verified:** Unraid itself (its views were simulated); the rehearsal used Podman's
  Docker-compatible API, not Docker Engine.

### Review round 2 corrections — 2026-12-14

*Updating* is rebuilt so that every check runs immediately before the change it guards,
in four steps: prepare, back up, `update`, `back`.
- **F001, F002: checks before changes, bound to this instance.**
  - The backup's `record` names `<new>`, the daemon's ID and the database container's
    full ID. It also keeps the settings, the compose file and Compose's resolved
    configuration.
  - `ours` checks the record against the live daemon and the one database container,
    which must be running.
  - `update` runs, in order, before any change: `ours`; `current`; `.env` equal to the
    backup's; the new settings resolving to the backed-up configuration but for the two
    images; `sameschema` of the database against the running and new server images.
    Only then does it publish the settings and recreate.
  - `back` runs before any change: `ours`; `.env` being the backup's or this update's;
    the saved settings still resolving as at the backup; `sameschema` against the
    backup's own server image; at most one server and one client container, in any
    state. Then it publishes and recreates.
  - Settings are published by copying beside `.env` and renaming over it, so `.env` is
    always one whole file.
  - The introduction says the site stays open: users and the server's own jobs keep
    writing, the way back keeps their writes, and the dump is for a damaged database
    only.
- **F003: Unraid's views.** Unraid is recognised by `/etc/unraid-version`; if
  `/mnt/user` cannot then be read as FUSE, `apart` stops. Paths `apart` cannot compare
  are refused: an old store or new folder at a view's root (such as all of `/mnt/user`
  or `/mnt/user0`), or under `/mnt/disks`, `/mnt/remotes`, `/mnt/addons` or
  `/mnt/rootshare`.
- **F004: the configuration Compose applies.** `current` compares each container's
  `com.docker.compose.config-hash` label with `config --hash` for the settings in place.
  The hash covers images, mounts, ports and environment, and Compose uses it to decide
  what to recreate. It looks containers up by label including stopped ones (`oneid`:
  exactly one per service) and keeps every lookup's status.
- **F005: the configuration install.**
  - Step 6's check compares type and value (`canon`) and exits non-zero with a reason;
    on a YAML error it names only the file and line, never its contents.
  - Step 11 copies beside `config.yaml`, with its owner and mode, then renames, then
    `cmp`, then `rotate status`, each only after the one before succeeded.
- **F006: readiness.**
  - `ready` needs both `curl -f` requests to succeed with 200, each given what is left of
    the two minutes.
  - Step 8's `status` marks a 200 whose body did not arrive whole (`200-incomplete`),
    each request gets what is left of the 30 s, and the link samples run only after
    `page: 200`.
- **Checks:**
  - **Update rehearsal** (same engine, CLI and Compose as round 1; Podman's daemon ID,
    new at every call, replaced by a fixed stand-in). Its four blocks ran as written;
    43 checks passed.
    - Every refusal below left `.env` and the three containers' IDs unchanged. `update`
      or `back` was refused with: no backup; the database moved off the head after the
      backup; `.env` changed after it; the compose file changed after it; a backup of
      another database container; a backup from another daemon; the database stopped.
    - `current` refuses after `.env`'s `PORT` changes, after the compose file changes a
      mount, and with a stopped duplicate container; it passes with a stray
      `DOCKER_HOST`.
    - An interrupted dump leaves no complete backup; a second backup is refused.
    - Forward: the same database container, both containers `1.1.0-rehearsal`, only the
      two image lines changed, `.env` keeps its mode; `update` again is refused.
    - `ready` refuses requests that print 200 but fail.
    - Back: with the client stopped it returns to 1.0.0, with `.env` byte-identical; an
      unpullable image stops `update` at `up`, and `back` recovers; a second update
      passes.
  - **`apart`**: 18 cases, as written, in a simulated Unraid tree. Refused: overlaps
    through another view (disk, pool, `user0`), a share root holding a store, a store at
    all of `/mnt/user` or `/mnt/user0`, a target under `/mnt/disks`, Unraid with
    `/mnt/user` not FUSE or missing, and a real FUSE parent. Accepted: separate shares,
    beside a store in its share, outside `/mnt`, and, without Unraid, the other-view
    overlap, which then cannot exist.
  - **Rotation config**: 18 fixtures and 4 installs.
    - Step 5 as written, then step 6 (11 fixtures): the 11 cases of round 1, with the
      same results; the step 6 messages hold no secret.
    - Hand-written candidates (7 fixtures): int to float, bool to int, string to int,
      and list order are refused; key order is accepted; a file broken after the
      secret is refused, naming its line only; a wrong secret is refused.
    - Step 11 with `rotate` stubbed: it works; a failed copy or rename leaves the old
      file and skips `rotate`; a failed `cmp` skips `rotate`.
  - **Step 8**, as written, with a stand-in `docker` on `PATH`:
    - a whole 200 runs the samples;
    - a 200 cut short gives `200-incomplete` at 30 s, with no samples;
    - no answer gives `none` at 30 s;
    - refused until 20 s, then 200, answers at 20 s.
  - Every `sh` block in DEPLOYMENT (35) and OPERATIONS (21) parses with `bash -n`.
- **Not verified:** Docker Engine and its daemon ID; Unraid itself.

### Review round 3 and the maintainer's decision — 2026-12-14

Review round 3, the final pass under the cap, resolved F001, F002, F005 and F006 and left
F003 and F004 High ([record](reviews/T-048.md#round-3)). **The maintainer decided**
(2026-12-14): correct both. Codex then makes one focused check of F003 and F004 only.
Any non-Critical finding left after it is recorded as a known limit, with no further
round.

### Round 3 corrections — 2026-12-14

- **F003: a path written another way.** `apart` requires each new folder to be written
  in its plain form (`readlink -m` of it is itself: no `//`, `.` or `..` part, no
  trailing `/`), before any comparison and before anything is written. A share root
  spelled with `//` is refused.
- **F004: what the hash leaves out.**
  - `pinned`: `<new>/docker-compose.yml` must be the new release's own, byte for byte,
    downloaded from its tag in step 1. Compose's service hash does not cover the
    project's networks, dependencies or scaling, but these come from that file alone.
    The settings can then change services only through `.env`'s variables, which the
    hash covers. A release that changes its compose file needs a window.
  - `current` runs `pinned`, and requires each container to be attached to
    `nekomaru_default` alone, the one network that file gives every service.
  - `update` no longer compares the resolved configuration with image references
    replaced across the whole text. Each line by which the new settings differ from the
    backed-up ones must be `SERVER_IMAGE=` or `CLIENT_IMAGE=`, and the compose file is
    pinned, so the new settings can change only the services' images.
  - `back` runs `pinned`. A server or client container that exists must carry
    `<new>`'s compose file and the configuration hash of the saved settings or of this
    update's; a missing or stopped one is still accepted.
  - `ours` and `back` capture each command's status before comparing its output
    (`ours`: the record and the database's state; `back`: `config`). The new `samedb`
    does the same for the after-check.
- **Checks:**
  - **Update rehearsal** (same engine, CLI, Compose and daemon stand-in as round 2;
    `<tag>` was `v1.0.0`, whose compose file is this tree's): 47 checks passed.
  - The new cases. `current` refuses when the compose file renames the default network,
    and when the server is also on a second network. `update` is refused, with nothing
    changed, when an image variable is added to another setting. `back` is refused, with
    nothing changed, when a lone server container was not made by Compose. `back` then
    runs with the server missing and the client stopped.
  - **`apart`**: 22 cases, as written. Added: a share root written with `//`, a
    trailing `/`, a `/./` part, and `//` in the backup's path, all refused.
  - Every `sh` block in DEPLOYMENT (35) and OPERATIONS (21) parses with `bash -n`.
- **Not verified:** Docker Engine and its daemon ID; Unraid itself; the download of a
  tag's compose file on the production host.

Review round 4, the focused check the maintainer decided on, approved T-048
([record](reviews/T-048.md#round-4)): F003 is resolved, and F004's High cases are
resolved for the 1.0.0 to 1.1.0 release pair, whose compose files are identical. Two
Medium limits are accepted risks under that decision, recorded in DEPLOYMENT's known
limits:
- **`.env` interpolation.** `update` compares `.env`'s lines, so another setting that
  expands `${SERVER_IMAGE}` or `${CLIENT_IMAGE}` would change with the images unnoticed;
  the stock settings have none.
- **The installed compose file is the baseline.** `pinned` compares it with the new
  release's; a later release's file put in place before the update would pass. Releases
  that change the compose file belong in a window.

<a id="t-050"></a>

## T-050 — Name the production containers, give them an icon, and let the update apply that

**Status:** Complete; approved in review round 4 under OPS-004's amendment (2026-12-14)
**Owner:** Implementer
**Phase:** post-launch (after Phase 5)
**Priority:** Maintainer's request after launch
**Relevant context:** [OPS-004](DECISIONS.md#ops-004), [DEPLOYMENT, Updating](../DEPLOYMENT.md#updating)

### Acceptance criteria

- `deploy/docker-compose.yml` names the containers `nekomaru`, `nekomaru-api` and
  `nekomaru-db`, and gives each the label `net.unraid.docker.icon` with the address of
  `deploy/nekomaru-icon.png` on `main`. Nothing else in it changes.
- `deploy/nekomaru-icon.png` is a square icon of the logo's cat with its picture,
  legible at 48 px on light and dark backgrounds.
- DEPLOYMENT's update applies a new release whose compose file differs from the running
  release's only in `container_name` and `net.unraid.docker.*` labels. It checks that
  difference, and that the running release's own compose file is in place, before
  anything changes. Its way back restores both files. The recovery point names the
  database by its data directory.
- The update is rehearsed from 1.1.0 to a candidate with the new compose file and back,
  with the earlier refusals still refusing before any change.

### Built — 2026-12-14

- **`deploy/docker-compose.yml`:** `container_name` `nekomaru-api`, `nekomaru` and
  `nekomaru-db` on `server`, `client` and `sql`. Each also gets the label
  `net.unraid.docker.icon`, the address of `deploy/nekomaru-icon.png` on `main`. The
  closed services are unchanged, and so is everything else.
- **`deploy/nekomaru-icon.png`** (256 × 256, RGBA): the logo's cat with its picture.
  Each opaque pixel goes to the nearest art, the cat's or the N's; the N's share is
  cleared, so the cat keeps its own white edge. Checked by eye at 256 and 48 px on light
  and dark.
- **DEPLOYMENT, Updating:**
  - New placeholder `<old tag>`. Step 1 downloads both releases' compose files.
  - `current <file> [settings]` pins the compose file in place to the file given: the
    running release's before the update, the new release's after it, and the backup's
    after the way back.
  - `onlynames` resolves both compose files with the same settings, every profile
    included, as JSON. It compares them in the new server image's Python without
    network, after removing each service's `container_name` and `net.unraid.docker.*`
    labels. It prints `compose: the same` or `compose: names and Unraid labels change,
    nothing else`.
  - The record names the database by its data directory (`dbdir`: the source of the
    mount at `/var/lib/postgresql`, with its device and inode); `ours` and `samedb`
    check that.
  - `update` also requires `.env` and the compose file in place to be the backup's, and
    refuses when another line of `.env` names an image variable. It then publishes the
    new compose file and settings by rename, and runs `nk up -d`. Compose recreates what
    changed, all three containers when the names change.
  - `back` accepts the backup's compose file or the new release's, and the backup's
    settings or this update's. The saved files must still resolve as at the backup.
    Every existing container, the database's included, must carry `<new>`'s file and
    the hash of the saved files or of this update's. Then it publishes both saved files
    and runs `nk up -d`.
  - `nkf` resolves paths from `<new>` (`--project-directory`), so the saved and
    downloaded copies resolve as the file in place does. In the sandbox, this gave
    identical `config` output and hashes.
  - Known limits: the two limits T-048 accepted are closed.
- **Checks:**
  - **Rehearsal**, as before: Docker CLI 29.5.3 and Compose v5.8.1 on an isolated
    Podman engine, with the fixed daemon ID stand-in. It went from released 1.1.0 (GHCR
    digests, v1.1.0's compose file downloaded) to a 1.2.0 candidate (local registry, this
    tree's compose file), and back. 53 checks passed:
    - `onlynames` refuses a changed port, an added proxy label, a mount made writable,
      and the closed database given a network. It accepts other `net.unraid.docker.*`
      labels, and reports the same file as `the same`.
    - `current` refuses: the new release's file before the update, an edited file in
      place, a changed `PORT`, a second network, a stopped duplicate. It passes with a
      stray `DOCKER_HOST`.
    - With nothing changed, `update` or `back` refuses:
      - without a backup;
      - with the database off the head;
      - after `.env` or the compose file changed after the backup;
      - with another `.env` line naming an image variable;
      - with a backup of another database directory or daemon;
      - with a new compose file that changes the port;
      - with the database stopped;
      - with a lone server container Compose did not make;
      - when run again after the update.
    - Forward: the containers become `nekomaru`, `nekomaru-api` and `nekomaru-db`, each
      with the icon label, on 1.2.0-rehearsal, with the same database directory; the
      compose file in place is the new release's, and `.env` changed only in its image
      lines.
    - Back, with the server missing and the client stopped: the old names, 1.1.0, both
      files byte-identical to the originals.
    - The way back also recovers with only the new compose file in place, and after an
      unpullable image stopped the update at `up`. A second update passes.
  - `deployment-check.py compose-config` accepts the new compose file as it did v1.1.0's,
    with all five services `as expected`. Its 39 tests pass.

### Review round 1 corrections — 2026-12-14

The update now replaces the containers itself instead of letting Compose recreate
them. `switchto` stops the three containers (`stop -t 60`), removes them, and checks
that none is left and that no container at all uses the data directory. It then
publishes the files and starts `sql` alone. It waits for the database (`dbready`),
checks its schema against the server image that will start, and only then starts
`server` and `client`. Every start names its services. `update` and `back` both end in
it, and the site is down for about half a minute.
- **F001 (Critical), two databases.**
  - `nocompose` refuses settings that set any `COMPOSE_` or `DOCKER_` option but
    `COMPOSE_PROJECT_NAME=nekomaru`. Prepare checks `.env`, `update` checks the new
    settings, and `back` checks the saved ones.
  - Every start names its services, so no profile's service is selected.
  - `mounting` lists every container, in any state, that mounts the recorded data
    directory. `samedb` requires it to be the database container alone; `update` checks
    it before any change and after. `back` requires none but the database's.
    `switchto` requires none at all before the database is created.
- **F002 (High), an interrupted recreation.** Compose no longer recreates a container in
  place: the containers are removed before new ones are created, so its temporary
  replacement does not arise. `ours` accepts no database container, when the recorded
  directory is still the same. `back` accepts every service missing, stopped, or made
  from either release's files. It checks the schema before any change when the database
  runs; otherwise `switchto` checks it after starting the database alone, before the
  server. Duplicates of a service are still refused.
- **F003 (High), other profiles.** `onlynames` resolves both files with `--profile '*'`,
  every profile enabled; `--profile closed` left out a service of another profile.
- **F004, database readiness.** `dbready` waits up to two minutes for `pg_isready`
  after the database starts, before the schema check and the other services.
- **F005, publication.** `publish` writes a fresh `mktemp` file beside the destination,
  gives it the destination's owner and mode, and renames it over the destination. A
  failure removes the temporary file.
- **F006, names on the network.** `onlynames` refuses a container name that is another
  service's name, container name or network alias.
- **Checks:**
  - **Rehearsal** as before (Docker CLI 29.5.3, Compose v5.8.1, isolated Podman engine,
    fixed daemon ID stand-in), from released 1.1.0 to the 1.2.0 candidate and back:
    65 checks passed:
    - `onlynames` refuses a changed port, an added proxy label, a service added under a
      `maintenance` profile, and the server named `sql`; it accepts other
      `net.unraid.docker.*` labels. `nocompose` refuses `COMPOSE_PROFILES=closed` (with
      or without `export`), `COMPOSE_REMOVE_ORPHANS` and `DOCKER_HOST`, and accepts the
      stock settings.
    - With nothing changed, `update` or `back` refuses:
      - with the running database off the head;
      - with `COMPOSE_PROFILES` in `.env` or in the backed-up settings;
      - with another `.env` line naming an image variable;
      - with a backup of another database directory or daemon;
      - after `.env` or the compose file changed after the backup;
      - with a new compose file that changes the port;
      - with a stopped closed database container on the data directory (made with
        `--profile closed create sql-closed`);
      - with a second database container;
      - with the server stopped (`update`), or a lone server container Compose did not
        make (`back`).
    - Forward: `database ready` before the server starts; the names `nekomaru`,
      `nekomaru-api` and `nekomaru-db` with the icon label, on 1.2.0-rehearsal; the
      database alone on its directory; `.env` changed only in its image lines.
    - Back, with the server missing and the client stopped: the old names, 1.1.0, both
      files byte-identical to the originals.
    - Back after `switchto` was interrupted after the removal, after the publication,
      and after the database started: each time the old names, `ready`. Also run again
      when already back, and with the database stopped.
    - An unpullable image stops `update` after the database started; `back` recovers. A
      second update passes.
  - `publish`: a symlink at `<destination>.next` is left alone and the destination
    replaced; a failed rename leaves the live file and no temporary file; a failed
    comparison is reported.
  - Compose 5.8.1: `--profile closed` resolves five services, `--profile '*'` the
    added one too.
  - Every `sh` block in DEPLOYMENT parses with `bash -n`.

### Review round 2 corrections — 2026-12-14

- **F001 (Critical), a server reaching the cluster another way.**
  - `servers` (as root) lists every host process whose working directory holds the
    recorded cluster. A cluster is known by the system identifier in
    `global/pg_control`, the first eight bytes, read through `/proc/<pid>/cwd`. Every
    PostgreSQL server process keeps its working directory in its data directory,
    whatever container runs it and whatever bind, parent or subdirectory, or share view
    reaches the files.
  - `onlyours` requires each such process to be the database container's first process
    (`.State.Pid`) or a child of it.
  - `samedb` adds `onlyours`, so `update` checks it before any change and after.
  - `back` runs `onlyours` when the database container runs; otherwise it requires
    `servers` to be empty.
  - `switchto` requires `servers` to be empty before it starts the database.
  - The exact-mount check (`mounting`) stays, for containers that are stopped.
- **F007 (High), settings Compose reads differently.** `plainenv` replaces `nocompose`.
  - Every line of the settings must be blank, a full-line comment, or
    `NAME=value` with a value of `[A-Za-z0-9@:/._+-]` only, checked bytewise
    (`LC_ALL=C`). In that form a line means to Compose what it means to the check.
  - Of those names, `COMPOSE_` and `DOCKER_` ones are refused but
    `COMPOSE_PROJECT_NAME=nekomaru`.
  - Every `up` passes `--remove-orphans=false`.
  - `update` checks the backed-up settings and the new ones; `back` checks the saved
    ones.
- **F004, readiness on the way back.** With the database running, `back` waits for it
  (`dbready`) before its schema check. The text now tells a different revision (plan a
  restore) from a revision that could not be read, or a database that never became
  ready (read its log, stop it if needed, run `back` again).
- **F006, DNS names.** `onlynames` compares names and aliases without case.
- TASKS no longer ends in an extra blank line.
- **Checks:** the rehearsal as before, run as root in the sandbox engine's user
  namespace (`podman unshare`) so `servers` reads every process: 79 checks passed.
  The new ones:
  - `servers` finds a foreign container's process whose working directory is the
    cluster's, reached through a bind of the instance directory (a parent) or of
    `19/docker` itself (a subdirectory). With either, `update` and `back` refuse with
    nothing changed; so does `back` with no containers left.
  - `plainenv` refuses each of these added to `.env`:
    - `COMPOSE_PROFILES=closed`, with and without `export`, behind a UTF-8 byte order
      mark, or behind a nonbreaking space;
    - `COMPOSE_REMOVE_ORPHANS=true`, and the same after `A="x"` on one line;
    - `DOCKER_HOST`;
    - a quoted value;
    - a line ending in CR.

    It accepts the stock settings.
  - `onlynames` refuses the server named `SQL`.
  - A container of the project that no service owns survives the update (orphan
    removal off).
  - Every earlier check passes as before: the gates, the update to the new names, the
    way back from the updated state and from each interruption point, after a failed
    update, and a second update.

### Review round 3 corrections and the maintainer's decision — 2026-12-14

- **F001 (Critical), what the scan cannot see.** The maintainer decided that only the
  instance's database container runs a server on its files is a rule the host keeps
  ([OPS-004, amendment](DECISIONS.md#ops-004-exclusive-database)). The host already
  depends on it at every reboot, when Docker restarts the database unchecked. The
  update's checks for another server stay as they are, a best effort that refuses what
  it sees, and are not hardened further. DEPLOYMENT's known limits say what they do
  not see: a process they cannot read, or a server started after they looked.
- **F007 (High), a NUL byte.**
  - `plainenv` refuses a file it cannot read, and any byte outside printable ASCII,
    tab and line end (counted with `tr`). Its greps read text (`grep -a`).
  - `update` runs `plainenv` on the backed-up settings, and on the new ones, before its
    other checks of them, whose greps also read text.
- **Checks:**
  - `plainenv`, as written: it refuses a NUL in a comment followed by
    `COMPOSE_PROFILES=closed`, a NUL in a comment followed by `BASE_URL` naming the
    server image, a missing file, a control byte in a value, and a file of one NUL. It
    accepts the stock settings.
  - **Rehearsal** as in round 2, as root in the sandbox engine's user namespace:
    83 checks passed. Added: `update` refuses, with nothing changed, backed-up
    settings with a NUL in a comment hiding `COMPOSE_PROFILES`, or hiding a line that
    names an image variable.

Review round 4 approved T-050 under [OPS-004's amendment](DECISIONS.md#ops-004-exclusive-database)
([record](reviews/T-050.md#round-4)). F001 is closed because the scope changed, and F007
is resolved. Two non-blocking items, F008's wording and a read-error gap in `plainenv`,
are [T-051](TASKS.md#t-051). T-050 ships in release 1.2.0.

<a id="t-052"></a>

## T-052 — Keep the wordmark inside the Home pill

**Status:** Complete; approved in review round 3 (2026-12-14)
**Owner:** Implementer
**Phase:** post-launch (after Phase 5)
**Priority:** Maintainer's report after release 1.2.0: minor
**Relevant context:** [WEB_SPEC §5](../WEB_SPEC.md#components), [T-046](COMPLETED_TASKS.md#t-046)

On the homepage, where Home is the current page, the pill's 2 px outline crossed the
wordmark's first and last letters (maintainer's screenshot, 2026-12-14).

### Acceptance criteria

- The wordmark sits wholly inside the Home pill, clear of the current page's outline and
  of the rounded ends, in both themes. The navigation bar keeps its height.

### Built — 2026-12-14

- **Cause:** the wordmark filled the link's full 2.3em height, and sat only 0.6em from
  each end of a pill whose ends are semicircles of half that height. The outline ran
  along its top and bottom and across its corners.
- `client/css/nekomaru-theme.styl`: the wordmark is 2em tall, and the Home link pads it
  0.15em above and below, so the pill stays 2.3em tall. It pads 1.25em at each end,
  more than the ends' 1.15em radius.
- WEB_SPEC §5 states the rule.
- **Checks** (development instance rebuilt from this tree, headless Chrome, signed in):
  - On the homepage at 1280 px, the pill is 162 × 37 px (159 × 37 before). The wordmark
    is 121.7 × 32 px at 20 px from each end and 2.4 px from the top and bottom (before:
    139.9 × 36.8 at 9.6 px, touching both). Light and dark were captured at 3× and
    compared by eye with the before capture.
  - On the posts page, where Home has no outline, the sizes are the same.
  - At 375 px the wordmark stays hidden and the Home text keeps its padding.
  - The bar's height is unchanged at 1280, 1366 and 1440 px, measured with the old sizes
    injected for comparison.
- **Observation, not changed:** signed in as an administrator, at 1280 px the settings
  gear wraps onto a second row of the bar. The old sizes wrap the same way; at 1366 px
  and wider the bar is one row.

### Review round 1 corrections — 2026-12-14

- **F001, small font sizes.** The outline is a fixed 2 px, so em padding alone thins
  below it. The padding above and below is now `calc(2px + 0.05em)`, and the wordmark is
  `calc(2.2em - 4px)` tall, so the pill stays exactly 2.3em at every size. The ends pad
  1.15em, the ends' radius: the image's corners stay inside the rounded ends.
- **F002, width.** The Home link drops its 0.1em side margins while it shows the
  wordmark (restored at 1000 px and below). Pill and margins together take
  `10.66em - 15.2 px`, against `10.14em` before: no more room up to a font size of
  about 29 px.
- **Checks** (development instance rebuilt; headless Chrome; standard font size set
  with `Page.setFontSizes`; the built CSS keeps both `calc()` expressions):

  | Font | Pill | Gap to the outline (top, bottom, corners) | Ends vs radius |
  |---|---|---|---|
  | 10 px | 91.4 × 23 (2.3em) | 0.5 px | 0 |
  | 12 px | 112.7 × 27.6 (2.3em) | 0.59 px | 0 |
  | 16 px | 155.3 × 36.8 (2.3em) | 0.8 px | 0 |
  | 20 px | 198.1 × 46 (2.3em) | 1 px | 0 |
  | 24 px | 240.7 × 55.2 (2.3em) | 1.19 px | 0 |

  - The narrowest window with a one-row bar on `/posts`, as administrator, with the
    old sizes injected for comparison:

    | Font | Old | New |
    |---|---|---|
    | 12 px | 901 px | 901 px |
    | 16 px | 1291 px | 1285 px |
    | 20 px | 1614 px | 1609 px |
    | 24 px | 1937 px | 1934 px |

    The bar's height there is the same for both.
  - Captured by eye: 12 px at 4×; 16 px in both themes at 3×.
  - 375 px: the bar is 46 px tall, and Home keeps its text, padding and margins.

### Review round 2 corrections — 2026-12-14

Under the maintainer's delegation, F002 is corrected rather than recorded as a limit, and
the Low F003 is corrected with it. This is the second and last correction round.

- **F002, large font sizes.** Without its side margins, the pill grew by more than the
  margins saved from a font size of about 29 px. The wordmark now stops at 2.05em tall:
  `min(calc(2.2em - 4px), 2.05em)`, with `max(calc(2px + 0.05em), 0.125em)` above and
  below. Both switch at the same font size, about 26.7 px, so the pill stays 2.3em tall.
  Home then takes `10.09em`, against `10.14em` before T-052. Stylus's own `min()` and
  `max()` would evaluate the CSS functions, so `unquote()` passes them through.
- **F003, focus.** The bar's items are floats, painted in turn, so a later item's pill
  covered part of a focused item's ring. A focused item in the bar is now
  `position: relative; z-index: 1`, and draws above its neighbours.
- **Checks** (development instance rebuilt; headless Chrome; standard font size set with
  `Page.setFontSizes`; the built CSS keeps `min()`, `max()` and the focus rule):
  - On the homepage, Home current. Room is the pill plus its side margins, against the
    pre-T-052 sizes injected:

    | Font | Pill | Wordmark | Gap to the outline | Room, new − old |
    |---|---|---|---|---|
    | 10 px | 91.4 × 23 | 18 | 0.5 px | −10 px |
    | 16 px | 155.3 × 36.8 | 31.2 | 0.8 px | −6.9 px |
    | 24 px | 240.7 × 55.2 | 48.8 | 1.19 px | −2.7 px |
    | 27 px | 272.5 × 62.1 | 55.3 | 1.38 px | −1.35 px |
    | 32 px | 323 × 73.6 | 65.6 | 2 px | −1.6 px |
    | 48 px | 484.5 × 110.4 | 98.4 | 4 px | −2.45 px |

    The pill is 2.3em tall at every size from 10 to 48 px, the ends match the radius,
    and the corners clear the outline by the same gap.
  - The narrowest window with a one-row bar on `/posts`, as administrator, found by
    resizing in place, with the old sizes injected for comparison:

    | Font | Old | New |
    |---|---|---|
    | 12 px | 1002 px | 1002 px |
    | 16 px | 1291 px | 1285 px |
    | 20 px | 1614 px | 1609 px |
    | 24 px | 1937 px | 1934 px |
    | 32 px | 2582 px | 2581 px |
    | 48 px | 3873 px | 3871 px |

    The bar's height there is the same for both. At 12 px the bar is one row down to the
    1000 px mobile layout.
  - Keyboard focus, 16 px, `/posts` (Posts current), Home reached by a real Tab: the ring
    is 3 px at a 2 px offset, and with the new rule it is whole and draws over the edge
    of Posts' outline in both themes. Captured at 4×, with the rule and with it disabled.
    The gap from Home to Posts is 1.6 px.
  - 375 px: the bar is 46 px tall; Home keeps its text and margins; the wordmark is
    hidden.

Review round 3 approved T-052 ([record](reviews/T-052.md#round-3)). F001, F002 and F003
are resolved; F002's correction was made under the maintainer's delegation rather than
recorded as a limit. Firefox keyboard focus passed in the reviewer's check; production is
unverified until the release. T-052 ships in the next release, with T-049 and T-051.
