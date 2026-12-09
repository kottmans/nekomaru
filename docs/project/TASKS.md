# TASKS.md — Nekomaru

**Purpose:** Unfinished work: ready, active, blocked or in review.
**Owner:** Planner (definitions); Implementer and Researcher (status of their own tasks)
**Last updated:** 2026-12-09
**Update when:** A task is added, starts, is blocked, changes scope, or closes.

Closed tasks move to `COMPLETED_TASKS.md` in the same update that closes them (created
when the first task closes). Statuses: Proposed · Ready · In Progress · Blocked · In
Review · Complete · Cancelled. Review policy: [TESTING §7](TESTING.md#review-policy).

---

## Phase 0 — Repository and environment setup

<a id="t-001"></a>

## T-001 — Adopt the documentation convention and record the fork baseline

**Status:** In Review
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

---

<a id="t-002"></a>

## T-002 — Record the unmodified baseline build and test results

**Status:** In Progress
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

---

<a id="t-003"></a>

## T-003 — Isolated development instance

**Status:** Blocked — needs `podman-compose` installed by the maintainer (requires sudo)
**Owner:** Implementer
**Phase:** 0
**Depends on:** T-002
**Relevant context:** REQ-010, REQ-011; ARCHITECTURE §3, §8; AGENTS §7 (Production
instance)
**Risk:** Medium — must not be reachable from the network or touch production data
**Required checks:** instance smoke test; `ss -tlnp` shows only loopback bindings

### Scope

A compose override on top of upstream's unchanged `docker-compose.dev.yml` for rootless
podman on Fedora with SELinux enforcing: loopback-only ports, volume labels, PostgreSQL 11
to match production, named volumes, a generated secret, and a development `config.yaml`
template carrying the production privilege policy as stated in the project brief (not
copied from production). A seed script creates an administrator and a regular user and
uploads synthetic images. `docs/DEVELOPMENT.md` documents setup and teardown.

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
