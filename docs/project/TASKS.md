# TASKS.md — Nekomaru

**Purpose:** Unfinished work: ready, active, blocked or in review.
**Owner:** Planner (definitions); Implementer and Researcher (status of their own tasks)
**Last updated:** 2026-12-09
**Update when:** A task is added, starts, is blocked, changes scope, or closes.

Closed tasks move to [COMPLETED_TASKS](COMPLETED_TASKS.md) in the same update that closes
them. Statuses: Proposed · Ready · In Progress · Blocked · In
Review · Complete · Cancelled. Review policy: [TESTING §7](TESTING.md#review-policy).

---

## Phase 0 — Repository and environment setup

<a id="t-003"></a>

## T-003 — Isolated development instance

**Status:** In Review
**Owner:** Implementer
**Phase:** 0
**Depends on:** T-002
**Relevant context:** REQ-010, REQ-011; ARCHITECTURE §3, §8; AGENTS §7 (Production
instance); OPS-001
**Review base:** `main@ac1df3f2`
**Review record:** [reviews/T-003.md](reviews/T-003.md) — round 1 (head `2e476646`):
Changes requested (F001 Critical, F002 High, F003 to F006 Medium, F007 Low)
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
`docker-compose.dev.yml`. The implementation uses its own `dev/compose.yml` with locally
built release images instead, for the reasons in OPS-001 (proposed); upstream's compose
files are unchanged.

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
columns. Awaiting focused re-review.

---

<a id="t-004"></a>

## T-004 — Triage upstream issues and pull requests at the baseline

**Status:** Ready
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

---

<a id="t-005"></a>

## T-005 — Replace upstream CI workflows and enable Actions

**Status:** Ready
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

---

## Phase 1 — URL import repair (NEKO-002)

<a id="t-006"></a>

## T-006 — Characterize the current URL download path

**Status:** Proposed
**Owner:** Implementer
**Phase:** 1
**Depends on:** T-003
**Relevant context:** REQ-020 to REQ-028; ARCHITECTURE §6; `SECURITY.md`

### Scope

In the development instance, exercise the existing path end to end: a direct image URL, a
URL handled by yt-dlp, the Danbooru post URL from the brief, a redirect, an oversized file
and an unreachable host, for a user with and without `uploads:use_downloader`. Record what
each produces. Add offline tests that pin the current behavior where the redesign must
preserve it.

### Acceptance criteria

- The behavior of each case is recorded with the exact error returned.
- Offline characterization tests run in the server suite without internet access.

---

<a id="t-007"></a>

## T-007 — Design the source-aware resolver and fetch protections

**Status:** Proposed
**Owner:** Planner
**Phase:** 1
**Depends on:** T-006
**Relevant context:** REQ-020 to REQ-028; ARCHITECTURE §6, §10

### Scope

Propose where the resolver sits, how Danbooru URLs are recognized and resolved, how every
outbound fetch validates scheme, resolved address, redirects, time and size, how yt-dlp is
invoked safely, and how errors reach the user. Record the alternatives and, after the
maintainer's decision, an `ARC-` or `SEC-` decision entry.

### Acceptance criteria

- The maintainer has approved the design before implementation starts.

---

<a id="t-008"></a>

## T-008 — Implement fetch protections for server-side downloads

**Status:** Proposed
**Owner:** Implementer
**Phase:** 1
**Depends on:** T-007
**Relevant context:** REQ-026 to REQ-028; upstream issue #792

### Acceptance criteria

To be finalized from the approved design. At minimum, offline tests prove refusal of each
forbidden scheme and destination class for IPv4 and IPv6, after DNS resolution and on
redirect, and prove time and size limits.

---

<a id="t-009"></a>

## T-009 — Implement the Danbooru resolver

**Status:** Proposed
**Owner:** Implementer
**Phase:** 1
**Depends on:** T-008
**Relevant context:** REQ-020 to REQ-025

### Acceptance criteria

To be finalized from the approved design. At minimum, offline tests cover recognized and
rejected URLs, API errors, missing or restricted files, and an end-to-end import verified
in the development instance, with duplicate detection unchanged.
