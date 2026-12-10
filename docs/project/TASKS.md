# TASKS.md — Nekomaru

**Purpose:** Unfinished work: ready, active, blocked or in review.
**Owner:** Planner (definitions); Implementer and Researcher (status of their own tasks)
**Last updated:** 2026-12-10
**Update when:** A task is added, starts, is blocked, changes scope, or closes.

Closed tasks move to [COMPLETED_TASKS](COMPLETED_TASKS.md) in the same update that closes
them. Statuses: Proposed · Ready · In Progress · Blocked · In
Review · Complete · Cancelled. Review policy: [TESTING §7](TESTING.md#review-policy).

---

## Phase 1 — URL import repair (NEKO-002)

<a id="t-022"></a>

T-022 is complete; its record is in [COMPLETED_TASKS](COMPLETED_TASKS.md#t-022).

<a id="t-010"></a>

## T-010 — Prevent duplicate posts from concurrent uploads

**Status:** Proposed
**Owner:** Implementer
**Phase:** 1 (carried in from the upstream triage; not a Phase 1 deliverable)
**Depends on:** a read-only count of duplicate checksums in the production database,
written by the agent and run by the maintainer (AGENTS §7)
**Relevant context:** upstream #539, PR #731 and #498; REQ-003; triage proposal P-1 in
[UPSTREAM](../UPSTREAM.md#proposed-tasks)
**Risk:** Medium to high — a schema change, applied automatically when the container
starts

### Scope

Make lookups by checksum tolerate duplicates that already exist; add a unique index on
`post.checksum` through an Alembic migration whose pre-check reports existing duplicates;
report a constraint violation as the existing "already uploaded" error. The same race in
tag creation (#498) is out of scope.

### Acceptance criteria

- An automated test shows two concurrent uploads of one file producing one post and one
  "already uploaded" error.
- Upload and exact reverse search no longer fail with a server error when duplicates
  already exist.
- The migration stops with a clear message while duplicates exist, and is tested against a
  copy of a production database before any deployment (REQ-003); copying that data needs a
  recorded maintainer decision.

---

## Phase 3 — Visual identity and homepage (NEKO-001)

<a id="t-023"></a>

## T-023 — Write WEB_SPEC for the Sticker identity and homepage

**Status:** In Review, with T-024 and T-025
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
- The homepage shows nothing beyond `GET /api/info` and searches the viewer can already
  run.

### Implementation record — 2026-12-10

[WEB_SPEC](../WEB_SPEC.md) is written. It covers:
- the accessibility target, WCAG 2.2 AA, which the maintainer accepted on 2026-12-10;
- the light and dark tokens, with every text and boundary pair measured (§3);
- the fonts, the shared components and the homepage's sections with their data sources;
- the layout, the brand assets and the NEKO-001 browser matrix.

REQ-046 and PRD-001 record the target. The AGENTS context table now points to WEB_SPEC.

<a id="t-024"></a>

## T-024 — Bring the Sticker theme and brand assets into the client

**Status:** Proposed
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

<a id="t-025"></a>

## T-025 — Implement the homepage

**Status:** Proposed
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

---

## Phase 4 — Enhanced importing

<a id="t-015"></a>

## T-015 — Implement the Gelbooru resolver

**Status:** Blocked. Implemented; moved to Phase 4 by the maintainer's decision
(2026-12-10), to be taken up with Zerochan and other sites. Its end-to-end import would
need a Gelbooru account's API key and user ID, and its review
([round 1](reviews/T-015.md#round-1)) is blocked on that check. Gelbooru's terms of
service, read on 2026-12-10, forbid using "any automated process to retrieve or index any
portion of the site", except public search engines. That needs a decision before a key is
configured. Until one is configured, Gelbooru links are refused with an error that says
so.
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

---

<a id="t-016"></a>

## T-016 — Implement the Zerochan resolver

**Status:** Blocked. Implemented; moved to Phase 4 by the maintainer's decision
(2026-12-10), to be taken up with Gelbooru and other sites. Its end-to-end import needs a
Zerochan username, and its review ([round 1](reviews/T-016.md#round-1)) is blocked on
that check. Until a username is configured, Zerochan links are refused with an error that
says so.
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

Tests: `tests/func/test_sources_gelbooru_zerochan.py`. In the development instance an
unconfigured Zerochan link is refused with that error.

**Not verified:** an end-to-end import, which needs the username in the development
instance's configuration.

---

## Phase 5 — Release and deployment

<a id="t-012"></a>

## T-012 — Plan and rehearse a PostgreSQL major-version upgrade

**Status:** Proposed
**Owner:** Implementer; the maintainer performs every production step
**Phase:** 5
**Depends on:** the Phase 5 backup and rollback procedure; a recorded maintainer decision
before production data is copied for the rehearsal (AGENTS §7)
**Relevant context:** upstream #612; NFR-005; triage proposal P-3 in
[UPSTREAM](../UPSTREAM.md#proposed-tasks)
**Risk:** High — production data

### Scope

Choose the target PostgreSQL version; write a dump-and-restore upgrade with a verified
backup and a rollback; rehearse it on a restored copy using the development instance; and
record the result in the Phase 5 operations documentation.

### Acceptance criteria

- The upgrade and rollback procedure is documented and has been rehearsed end to end on a
  restored copy, with the rehearsal's results recorded.
- The server test suite passes against the target version.
- The production upgrade happens only as a maintainer action.
