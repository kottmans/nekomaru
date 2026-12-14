# REVIEWS.md — Nekomaru

**Purpose:** Navigation to canonical independent review records.
**Owner:** Reviewer
**Last updated:** 2026-12-14
**Update when:** A task receives its first formal review or its canonical record moves.

Review policy is in [TESTING §7](TESTING.md#review-policy). Each linked record holds its
reviewed commits, rounds, findings, checks, limits and dispositions.

| Task | Scope | Canonical record |
|---|---|---|
| T-001 | Documentation convention and fork baseline | [T-001 review](reviews/T-001.md) |
| T-003 | Isolated development instance | [T-003 review](reviews/T-003.md) |
| T-004 | Triage upstream issues and pull requests at the baseline | [T-004 review](reviews/T-004.md) |
| T-005 | Replace upstream CI workflows and enable Actions | [T-005 review](reviews/T-005.md) |
| T-006, T-007 | URL download characterization and import design, including the companion contract | [Combined review](reviews/T-007.md) |
| T-008 | Guarded downloads, sandbox and attribution | [T-008 review](reviews/T-008.md) |
| T-009 | Danbooru URL resolution | [T-009 review](reviews/T-009.md) |
| T-010 | Concurrent upload checksum uniqueness | [T-010 review](reviews/T-010.md) · [Round 3](reviews/T-010.md#round-3) |
| T-011 | Negated string filters | [T-011 review](reviews/T-011.md) |
| T-012 | PostgreSQL 19 upgrade preparation | [T-012 review](reviews/T-012.md) · [Round 3](reviews/T-012.md#round-3) |
| T-013 | Rehearse and document rotating the server secret | [T-013 review](reviews/T-013.md) |
| T-014 | yande.re URL resolution | [T-014 review](reviews/T-014.md) |
| T-015 | Gelbooru URL resolution | [T-015 review](reviews/T-015.md) |
| T-016 | Zerochan URL resolution | [T-016 review](reviews/T-016.md) |
| T-017 | Typed tag import and upload-page review | [T-017 review](reviews/T-017.md) |
| T-018 | Offline fetch regression checks | [T-018 review](reviews/T-018.md) |
| T-019 | yande.re visibility filtering | [T-019 review](reviews/T-019.md) |
| T-020 | Default category changes during import | [T-020 review](reviews/T-020.md) |
| T-021 | API route parameter decoding | [T-021 review](reviews/T-021.md) |
| T-022 | Sandbox startup and library scans, site-local IPv6 and tag type ordering | [T-022 review](reviews/T-022.md) |
| T-023 | WEB_SPEC for the Sticker identity and homepage | [T-023 review](reviews/T-023.md) |
| T-024 | Client theme and brand assets | [T-024 review](reviews/T-024.md) |
| T-025 | Homepage | [T-025 review](reviews/T-025.md) |
| T-026 | Post-list safety filter controls | [T-026 review](reviews/T-026.md) |
| T-027 | Translucent category label fallback | [T-027 review](reviews/T-027.md) |
| T-028 | Current descriptive tags for featured artwork | [T-028 review](reviews/T-028.md) |
| T-029 | Server-side tag implications | [T-029 review](reviews/T-029.md) |
| T-030 | Safebooru URL resolution | [T-030 review](reviews/T-030.md) |
| T-031 | Konachan URL resolution | [T-031 review](reviews/T-031.md) |
| T-033 | Unsupported page refusals and Gelbooru retirement | [T-033 review](reviews/T-033.md) · [Round 2](reviews/T-033.md#round-2) |
| T-034 | Publish replaced post files after commit | [T-034 review](reviews/T-034.md) · [Round 2](reviews/T-034.md#round-2) · [Round 3](reviews/T-034.md#round-3) · [Round 4](reviews/T-034.md#round-4) · [Round 5](reviews/T-034.md#round-5) · [Round 6](reviews/T-034.md#round-6) · [Round 7](reviews/T-034.md#round-7) |
| T-035 | Downloader proxy request authority | [T-035 review](reviews/T-035.md) · [Round 2](reviews/T-035.md#round-2) · [Round 3](reviews/T-035.md#round-3) |
| T-036 | Search cache isolation in tests | [T-036 review](reviews/T-036.md) |
| T-037 | Search cache session ownership | [T-037 review](reviews/T-037.md) |
| T-038 | Post-search vote privacy | [T-038 review](reviews/T-038.md) · [Round 2](reviews/T-038.md#round-2) |
| T-039 | Result cache consistency across threads | [T-039 review](reviews/T-039.md) |
| T-040 | Versioned release image publication | [T-040 review](reviews/T-040.md) · [Round 2](reviews/T-040.md#round-2) · [Round 3](reviews/T-040.md#round-3) |
| T-041 | Deployment, backup and rollback | [T-041 review](reviews/T-041.md) · [Round 2](reviews/T-041.md#round-2) · [Round 3](reviews/T-041.md#round-3) · [Round 4](reviews/T-041.md#round-4) · [Round 5](reviews/T-041.md#round-5) · [Round 6](reviews/T-041.md#round-6) · [Round 7](reviews/T-041.md#round-7) |
| T-042 | Versioned media names during secret rotation | [T-042 review](reviews/T-042.md) |
| T-043 | Administrator release tag ruleset gate | [T-043 review](reviews/T-043.md) · [Round 2](reviews/T-043.md#round-2) |
| T-044 | Require a verified handover before reopening the client | [T-044 review](reviews/T-044.md) · [Round 2](reviews/T-044.md#round-2) · [Round 3](reviews/T-044.md#round-3) |
| T-046 | Navigation wordmark | [T-046 review](reviews/T-046.md) |
| T-047 | Featured artwork sizing and post link | [T-047 review](reviews/T-047.md) · [Round 2](reviews/T-047.md#round-2) |
| T-048 | First deployment lessons and the release update procedure | [T-048 review](reviews/T-048.md) · [Round 2](reviews/T-048.md#round-2) · [Round 3](reviews/T-048.md#round-3) · [Round 4](reviews/T-048.md#round-4) |
| T-050 | Production container names, Unraid icon and names-only updates | [T-050 review](reviews/T-050.md) · [Round 2](reviews/T-050.md#round-2) · [Round 3](reviews/T-050.md#round-3) · [Round 4](reviews/T-050.md#round-4) |
| T-052 | Keep the wordmark inside the Home pill | [T-052 review](reviews/T-052.md) · [Round 2](reviews/T-052.md#round-2) · [Round 3](reviews/T-052.md#round-3) |
