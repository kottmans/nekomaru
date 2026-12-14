# IMPLEMENTATION_PLAN.md — Nekomaru

**Purpose:** Delivery sequence, phase goals and exit criteria.
**Owner:** Planner · **Maintainer:** Sean Kottman
**Last updated:** 2026-12-13
**Update when:** Phase scope, order, dependencies or exit criteria change.

Phase numbers follow the project brief, which covers both this repository and
[nekomaru-importer](https://github.com/kottmans/nekomaru-importer). Phases owned by the
companion repository appear here only where this repository supports them. Tasks are in
[TASKS](TASKS.md).

<a id="phase-0"></a>

## Phase 0 — Repository and environment setup

**Goal:** A documented fork with a recorded baseline, an isolated development instance,
known upstream problems triaged and CI that cannot publish by accident.

**Deliverables:** adoption of the documentation convention; baseline build and test
results; isolated development instance with `docs/DEVELOPMENT.md`; upstream issue and
pull-request register; replacement CI workflow.

**Exit criteria:**

- The unmodified server suite, client build and release images build and their results
  are recorded.
- The development instance runs with its own database and media storage, bound to the
  local machine only, and a smoke test (sign-in, browse, file upload, direct media URL
  upload, duplicate rejection) has been recorded.
- The upstream register lists every open upstream issue and pull request at the baseline
  with a disposition, and the maintainer has chosen which become tasks.
- Actions are enabled with a workflow that tests and does not publish.
- The project definition has an independent review with no open blocking finding.

<a id="phase-1"></a>

## Phase 1 — URL import repair (NEKO-002)

**Goal:** Post URLs from Danbooru and yande.re import through each site's official API,
with their tags and tag types, and every server-side URL fetch is protected against
reaching internal resources.

**Prerequisites:** Phase 0 complete.

**Deliverables:** an end-to-end characterization of the current download path; an approved
design for the resolver and the fetch protections; the protections; resolvers for
Danbooru and yande.re; import of every tag with its type, following
Danbooru's naming and the instance's aliases, with the per-site type mapping recorded in
`docs/DATA_SOURCES.md`; offline automated tests for success, failure, malformed input and
security cases; a verified end-to-end import in the development instance.

**Exit criteria:** REQ-020 to REQ-032 are met and verified, existing direct-media and
yt-dlp uploads still work, duplicate detection is unchanged, and the work has an
independent review with no open blocking finding.

**Amended 2026-12-10 by the maintainer:** Gelbooru and Zerochan moved to Phase 4, to be
taken up with other sites. Their resolvers (T-015, T-016) are implemented and refuse
links until a site account is configured.

**Status:** complete on 2026-12-10, `ed3b60a6`; see [STATUS](STATUS.md).

<a id="phase-2"></a>

## Phase 2 — Extension reliability (IMPORT-001)

Owned by nekomaru-importer. This repository provides the development instance the
extension is tested against, and takes any server-side fix that investigation shows is
needed as its own task.

<a id="phase-3"></a>

## Phase 3 — Visual identity and homepage (NEKO-001)

**Goal:** Nekomaru looks and feels like its own application without losing szurubooru
behavior.

**Prerequisites:** Phase 0 complete. Independent of Phase 1 in code, but scheduled after it.

**Deliverables:** design concepts for maintainer approval; the maintainer's choice of
accessibility target (REQ-046), made before implementation; logo and favicon;
`docs/WEB_SPEC.md`; the implemented homepage and theme; responsive and accessibility
checks against that target.

**Exit criteria:** REQ-040 to REQ-046 are met, the browser matrix in TESTING passes, no new
information reaches signed-out visitors, and the work has an independent review.

<a id="phase-4"></a>

## Phase 4 — Enhanced importing

**Goal:** Further sources, where their terms allow it, and implied tags on every import.

**Deliverables (scoped by the maintainer, 2026-12-10;
[DEC-006](DECISIONS.md#dec-006)):**
- tag implications applied by the server on every path (REQ-037; T-029);
- Safebooru links through Danbooru's API (REQ-033; T-030);
- a Konachan resolver (REQ-034; T-031);
- Zerochan end to end with the maintainer's Zerochan username (REQ-035; T-016);
- Gelbooru and Pixiv post links refused with a pointer to the extension, and the
  Gelbooru resolver retired (REQ-036; T-033).

A gallery-dl fallback was declined the same day
([amendment](DECISIONS.md#dec-006-gallery-dl)).

Gelbooru, Pixiv and Twitter/X stay extension-only (REQ-036). Metadata beyond tags is
left out.

**Exit criteria:** REQ-033 to REQ-037 are verified end to end in the development
instance, and the work has an independent review.

<a id="phase-5"></a>

## Phase 5 — Release and deployment

**Goal:** Nekomaru images replace upstream's in production, with a tested way back.

**Deliverables:** pinned, versioned image builds; registry and version scheme;
`docs/DEPLOYMENT.md`, `docs/OPERATIONS.md` and `docs/RELEASE.md`; a migration test on
a restored copy of the production database, inside the window before acceptance
([OPS-003](DECISIONS.md#ops-003)); backup, upgrade and rollback procedure; a
PostgreSQL major-version upgrade from the end-of-life version 11 (T-012); rotating the
server secret with the procedure in `docs/OPERATIONS.md` (T-013), in the same maintenance
window, as the maintainer decided on 2026-12-09.

**Exit criteria:** the maintainer has approved and performed the deployment, post-deploy
checks pass, and rollback has been rehearsed.

**Phase-level risks:** automatic migrations at container start; PostgreSQL 11 is past end
of life; the client build depends on an old toolchain (Babel 6, browserify 16).
