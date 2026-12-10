# DECISIONS.md — Nekomaru

**Purpose:** Durable product and technical decisions, with their reasons.
**Owner:** Planner · **Maintainer:** Sean Kottman
**Last updated:** 2026-12-09
**Update when:** A qualifying decision is accepted, amended, rejected or superseded.

Entries are dated records. Amend one with a new dated subsection; do not rewrite it. Look
up current behavior in [REQUIREMENTS](REQUIREMENTS.md) and [ARCHITECTURE](ARCHITECTURE.md);
this file explains why. Under [AGENTS §5](../../AGENTS.md#nk-authority), requirements govern
over a decision, and a decision governs over the architecture.

Statuses: Proposed · Accepted · Rejected · Deprecated · Superseded.
Prefixes: `DOC-` documentation system · `DEC-` repository and workflow · `PRD-` product ·
`ARC-` architecture · `SEC-` security · `OPS-` operations.

<a id="index"></a>

## Effective-decision index

Current navigation, maintained by the Planner.

| ID | Subject | Status | Amendments |
|---|---|---|---|
| [DOC-001](#doc-001) | Documentation convention: Web Standard plus Operational/service | Accepted | [Privacy and accessibility homes](#doc-001-privacy) |
| [DEC-001](#dec-001) | Public GitHub fork named `nekomaru` | Accepted | [DEC-005](#dec-005) |
| [DEC-002](#dec-002) | Baseline is the production revision `2c4686b8` | Accepted | — |
| [DEC-003](#dec-003) | Serial work on `main`; review by exact commit range | Accepted | [DEC-005](#dec-005) |
| [DEC-004](#dec-004) | Track upstream in `docs/UPSTREAM.md`; merge, never rebase | Accepted | [DEC-005](#dec-005) |
| [DEC-005](#dec-005) | The fork is self-contained; nothing is offered upstream | Accepted | — |
| [OPS-001](#ops-001) | Development instance runs locally built release images | Accepted | [Podman directly, without compose](#ops-001-podman); [acceptance](#ops-001-accepted) |

<a id="provenance-2026-12-09"></a>

## Provenance record — 2026-12-09

**Chosen by the maintainer:** forking both upstream projects rather than modifying
production containers; public GitHub forks under the maintainer's personal account,
chosen over private standalone repositories after the alternatives were explained
(`DEC-001`); the names `nekomaru` and `nekomaru-importer`; following the shared project
standard with accommodations for forks (`DOC-001`); running production checks themselves.

**Accepted by the maintainer as part of the Phase 0 plan**, which the Planner presented
in full: `main` as integration branch and serial work with commit-range review
(`DEC-003`), superseding the per-workstream branches in the project brief; tracking
upstream issues in `docs/UPSTREAM.md` (`DEC-004`); keeping GitHub Issues off in the fork.

**Verified by the maintainer:** the production revision and database migration recorded
in `DEC-002`.

**Accepted by the maintainer later on 2026-12-09:** `OPS-001` with its amendment
([record](#ops-001-accepted)).

**Still the Planner's elaboration, not put to the maintainer one by one:** the role table
in AGENTS §3; the document deferrals and file-ownership table in `DOC-001`; requirements
marked "Planner" in [REQUIREMENTS](REQUIREMENTS.md#req-provenance); the phase and task
breakdown. These are the working definition.

---

<a id="doc-001"></a>

## DOC-001 — Adopt the shared documentation convention, Web Standard plus Operational/service

**Status:** Accepted · **Date:** 2026-12-09

```text
Source: https://github.com/kottmans/project-standards (private repository)
Revision: 2026-09-08.5
Source commit: fbc46867bcb80a047e02fd3b5d8dea7bfec86131
Convention: https://github.com/kottmans/project-standards/blob/fbc46867bcb80a047e02fd3b5d8dea7bfec86131/CONVENTION.md
Profile: Web Standard; web application. Operational/service added (OPERATIONS, SECURITY; RELEASE when releases exist).
Companion: WEB revision 2026-09-08.5 at the same source commit
```

The source is private, so the commit ID is what identifies the adopted revision to a
reader who cannot open it. This repository's own documents carry every rule needed for
routine work.

**Risk modifiers:** authentication and authorization; user-uploaded content; server-side
persistence with schema migrations that run automatically at container start; the server
fetches URLs supplied by users; a third-party API (Danbooru) in the import path.

**Web-profile refinements in force:** cohesive commits in place of one commit per task;
review evidence proportional to risk; no prompt library; no required roadmap.

**Deviations, all caused by this being a fork:**

- Upstream-owned files stay where upstream keeps them: `LICENSE.md`, `doc/` (installation
  and API documentation), the source layout and the lint and format configuration.
  Nekomaru documentation uses `docs/`, so the repository has both `doc/` (upstream's) and
  `docs/` (Nekomaru's). Moving `doc/` would conflict with every upstream change to it.
- The README is replaced with a Nekomaru README that credits upstream and links its
  documentation; upstream's README content remains available upstream.
- Upstream history before the baseline commit keeps its own commit format.
- `docs/UPSTREAM.md` is added beyond the starter set. Subject: the upstream relationship,
  sync procedure and the register of evaluated upstream issues and pull requests. Owner:
  Planner, with the Researcher maintaining the register. Update trigger: every upstream
  sync or triage.
- Workstream IDs from the project brief (`NEKO-001`, `NEKO-002`, and `IMPORT-001` in the
  companion repository) are kept as workstream labels; individual tasks use `T-###`.
- GitHub Issues are disabled in the fork; `TASKS.md` is the only work queue.

**Deferrals.** These documents are created by the work that gives them a subject:
`docs/DEVELOPMENT.md` (`T-003`); `REVIEWS.md` and `reviews/` (first formal review);
`COMPLETED_TASKS.md` (first closed task); `CHANGELOG.md` (first user-visible change);
`docs/WEB_SPEC.md` (when NEKO-001 design work starts); `docs/DEPLOYMENT.md` and
`docs/OPERATIONS.md` (before the first deployment of a Nekomaru image); `docs/RELEASE.md`
(first release); `docs/DATA_SOURCES.md` (Danbooru metadata mapping); `docs/MIGRATIONS.md`
(only if Nekomaru changes the schema); `CONTRIBUTING.md` (public release). Release Manager
and Coordinator / Integrator roles are not defined, and parallel work is not open.

<a id="doc-001-privacy"></a>

### Amendment — 2026-12-09: privacy and accessibility homes

Recorded in response to review findings
[T-001-F002](reviews/T-001.md#t-001-f002) and [T-001-F003](reviews/T-001.md#t-001-f003).

- The web profile's privacy subjects are documented in existing files rather than a
  separate `PRIVACY.md`: baseline data handling in
  [ARCHITECTURE §5a](ARCHITECTURE.md#arch-personal-data), the constraint on new data flows
  in REQ-014, and the open privacy decisions, with the maintainer as owner and a
  milestone, in [REQUIREMENTS](REQUIREMENTS.md#req-privacy-decisions). A `PRIVACY.md` or
  user-facing notice is created only if the maintainer decides one is needed.
- The accessibility target is selected by the maintainer during Phase 3 design (REQ-046)
  and then specified in `docs/WEB_SPEC.md`.

This amendment is the Planner's; the maintainer has not yet reviewed it.

---

<a id="dec-001"></a>

## DEC-001 — Public GitHub fork named `nekomaru`

**Status:** Accepted · **Date:** 2026-12-09

### Context

The maintainer wants their own versions of szurubooru and its browser extension instead of
editing production containers or waiting for upstream fixes, and may later release them
publicly.

### Decision

Fork `rr-/szurubooru` on GitHub as `kottmans/nekomaru`, public, keeping the upstream
repository as the `upstream` remote. One repository holds both the server and the client,
as upstream does.

### Rationale

A GitHub fork shows its origin, which keeps attribution visible, and makes contributing
fixes upstream straightforward. The one strong argument for a private repository, not
disclosing the URL-download weakness before upstream knew of it, no longer applied: it was
reported publicly upstream as issue #792 on 2026-11-06. Public repositories also get free
CI and can publish public images. Splitting server and client would make every upstream
merge harder.

### Alternatives considered

- A private standalone repository carrying upstream history: hides work in progress, but
  GitHub does not allow private forks of public repositories, and contributing upstream
  would need a second repository.
- Separate repositories for server and client: rejected for merge cost.

### Consequences

- Everything committed is public permanently; production details are never committed.
- Fork defaults to change: Actions disabled until `T-005`; Issues disabled (`DOC-001`).
- Container image names are decided in Phase 5; `nekomaru-server` and `nekomaru-client`
  are the working proposal.

---

<a id="dec-002"></a>

## DEC-002 — Baseline is the production revision `2c4686b8`

**Status:** Accepted · **Date:** 2026-12-09

### Context

Upstream has had no tagged release since 2.5 (2021); its images are rebuilt from `master`
on every push, so `latest` on Docker Hub does not identify a version by itself.

### Decision

The baseline is `2c4686b81c0787aa5bb6666e4fd3886a89af8705`. The maintainer verified on
2026-12-09 that both production containers were built from it (image label
`org.opencontainers.image.revision`, images created 2026-11-19) and that the production
database reports Alembic revision `5b5c940b4e78`, the single migration head at that commit.
`main` started at this commit, which was also upstream `master` at fork time.

### Consequences

- An image built from the baseline applies no migration to production.
- Upstream changes after this commit enter only through a sync task (`DEC-004`).

---

<a id="dec-003"></a>

## DEC-003 — Serial work on `main`; review by exact commit range

**Status:** Accepted · **Date:** 2026-12-09

### Context

The project brief proposed one branch per workstream with review before merge. The shared
standard makes serial work on the integration branch the default for a personal project,
with reproducible review boundaries given by exact commits.

### Decision

Work happens serially on `main`. Each task records a review base; the Reviewer inspects the
exact base and head commits in a fresh session. Commits stay local until the review and
the maintainer's approval, then are pushed. Branches are used only with a concrete need
and the maintainer's agreement; fixes offered upstream, branched from `upstream/master`,
are the standing case.

### Rationale

Review needs a fixed change boundary, not a branch, and the reviewer runs on the same
workstation. Workstreams in this repository run one at a time, so branches would add
merges without isolating anything. A branch for an upstream contribution is required,
because an upstream pull request must not carry Nekomaru changes.

### Consequences

- Commits must be cohesive and task-scoped so a range maps to one task.
- Unreviewed work is never on the public `main`.

---

<a id="dec-004"></a>

## DEC-004 — Track upstream in `docs/UPSTREAM.md`; merge, never rebase

**Status:** Accepted · **Date:** 2026-12-09

### Context

Upstream's tracker has 149 open issues and 51 open pull requests at the baseline. Some are
security problems in code Nekomaru inherits; many are feature requests, support questions
or already fixed.

### Decision

`docs/UPSTREAM.md` records the baseline, the sync procedure and a register of every
evaluated upstream issue and pull request with a disposition: fix in fork, adopt upstream
pull request, fixed at baseline, not applicable, watch, or declined. Actionable entries
become `T-###` tasks only under the task-creation threshold, and the maintainer decides
scope. Upstream changes are merged into `main` by merge commit in a dedicated task; `main`
is never rebased.

### Consequences

- Each sync checks for new migrations and tests them against a database copy (REQ-003).
- Generic fixes can be offered upstream from branches of `upstream/master`.

---

<a id="dec-005"></a>

## DEC-005 — The fork is self-contained; nothing is offered upstream

**Status:** Accepted · **Date:** 2026-12-09 · **Source:** Maintainer instruction,
2026-12-09

### Context

[DEC-001](#dec-001), [DEC-003](#dec-003) and [DEC-004](#dec-004) assumed that fixes useful
to other users might be offered to the upstream project, and the first such offer was
prepared for importer T-007 in the companion extension fork. The maintainer declined it: Nekomaru is a fork maintained for its
own use, not a continuation of the upstream project.

### Decision

Nothing is offered upstream: no pull requests, patches or issues. The repository stays a
public GitHub fork, and the `upstream` remote stays fetch-only, used only to take upstream
changes in under [DEC-004](#dec-004)'s sync procedure.

### Consequences

- Amends DEC-001: contributing upstream is no longer part of its rationale.
- Amends DEC-003: there are no upstream contribution branches, so branches need a
  concrete need and the maintainer's agreement, with no standing case.
- Amends DEC-004: fixes are not offered upstream.
- Small, local diffs to upstream files still matter, because they keep upstream merges
  cheap.

---

<a id="ops-001"></a>

## OPS-001 — Development instance runs locally built release images

**Status:** Accepted ([acceptance](#ops-001-accepted)) · **Date:** 2026-12-09

The Planner's choice while implementing T-003. As first recorded it was not yet accepted;
the maintainer accepted it later the same day (see Acceptance below).

### Context

T-003 needs an isolated instance on the development workstation, which runs rootless
podman with SELinux enforcing. Upstream's `docker-compose.dev.yml` builds `development`
images and bind-mounts `server/` and `client/` for live reload.

### Decision

`dev/compose.yml` builds the `release` images from the checkout and runs them with
PostgreSQL 11 and named volumes, port bound to `127.0.0.1`. Code changes are picked up by
rebuilding (`dev/nekomaru-dev up`). Upstream's compose files stay unchanged and unused.

### Rationale

The bind-mount setup needs relabelled source directories under SELinux, user-namespace
mapping so the server's unprivileged user can use the mounted tree, and a host copy of the
client's `node_modules`, which the mount otherwise hides. Release images need none of
that, test what production runs, and rebuild in seconds for server changes.

### Alternatives considered

- Override upstream's development compose with SELinux labels and `keep-id` mapping:
  more moving parts and a less production-like result.
- Hand-written `podman` commands without compose: no declared dependencies or health
  ordering.

### Consequences

- No live reload; client changes need a rebuild of under a minute.
- The tool works around two rootless-podman behaviors (DEVELOPMENT, Known problems).

<a id="ops-001-podman"></a>

### Amendment — 2026-12-09: podman directly, without compose

Recorded during the correction of review findings
[T-003-F001](reviews/T-003.md#t-003-f001) and [T-003-F005](reviews/T-003.md#t-003-f005).
`dev/compose.yml` and podman-compose are replaced by `dev/nekomaru-dev` calling podman
directly. podman-compose 1.6.0 stops and removes containers by name regardless of labels,
accepts any existing volume with an expected name, waits for dependency health without a
time limit, drops the `:U` volume option, and places `--podman-args` after the subcommand
where podman rejects `--remote`. Calling podman directly lets the tool prove the ownership
of every named resource before acting, act on verified IDs, and bound every wait. The
decision itself, release images instead of a live-reload setup, is unchanged and still
Proposed. This amendment is the Planner's; the maintainer has not yet reviewed it.

<a id="ops-001-accepted"></a>

### Acceptance — 2026-12-09

The maintainer accepted OPS-001, including the amendment above, on the Planner's
recommendation: release images in place of a live-reload setup, with podman driven
directly. The recommendation named the cost for the homepage work (NEKO-001): each
client change needs a rebuild of under a minute. If that proves too slow, a client-only
fast-reload option is to be proposed as a separate decision rather than by reopening
this one. Status: Accepted.
