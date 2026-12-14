# DECISIONS.md — Nekomaru

**Purpose:** Durable product and technical decisions, with their reasons.
**Owner:** Planner · **Maintainer:** Sean Kottman
**Last updated:** 2026-12-13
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
| [DEC-006](#dec-006) | Phase 4 scope: implied tags, three more sources, gallery-dl evaluated as a fallback | Accepted | [gallery-dl declined](#dec-006-gallery-dl) |
| [ARC-001](#arc-001) | URL import: per-site resolvers over official APIs, with one set of tag rules | Accepted | [Type-to-category mapping](#arc-001-type-mapping); [review round 1](#arc-001-review-1); [Safebooru at Danbooru](#arc-001-safebooru) |
| [ARC-002](#arc-002) | Implied tags: the server adds the implications of the tags a request adds | Accepted | — |
| [ARC-003](#arc-003) | A post's changed files get names of their own, with a random version token | Accepted | — |
| [SEC-001](#sec-001) | Every download goes through one guarded fetch; yt-dlp inside an isolated network namespace | Accepted | [Review round 1: enforced boundary, credentials, deadlines](#sec-001-review-1); [review round 2: full sandbox, no fetch URL as source](#sec-001-review-2); [verification: fetch URLs in automatic sources](#sec-001-verification); [per-upload tokens, whole fetch chain](#sec-001-verification-2) |
| [OPS-001](#ops-001) | Development instance runs locally built release images | Accepted | [Podman directly, without compose](#ops-001-podman); [acceptance](#ops-001-accepted) |
| [OPS-002](#ops-002) | Released images: semantic versions, GitHub's registry, pinned by digest | Accepted | [Who may write a version](#ops-002-writers) |
| [PRD-001](#prd-001) | Visual direction "Sticker", built around the Nekomaru logo | Accepted | [Accessibility target and variants](#prd-001-accessibility); [after the first deployment](#prd-001-after-launch) |
| [OPS-003](#ops-003) | First deployment: migrated inside the window, on PostgreSQL 19.0, from public packages | Accepted | — |
| [OPS-004](#ops-004) | Container names and an Unraid icon; the update may change names and labels | Accepted | — |
| [PRD-002](#prd-002) | First deployment keeps today's privacy behavior | Accepted | — |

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

<a id="dec-006"></a>

## DEC-006 — Phase 4 scope: implied tags, three more sources, gallery-dl evaluated as a fallback

**Status:** Accepted · **Date:** 2026-12-10 · **Source:** Maintainer, choosing from the
Planner's options in conversation on 2026-12-10

### Context

Phase 4 was left to be scoped after Phases 1 and 3. The candidates were the 108 feature
requests in [UPSTREAM](../UPSTREAM.md#feature-candidates), metadata beyond tags, further
sources, and an evaluation of gallery-dl. Most of the maintainer's collection comes from
Danbooru and yande.re, which already import.

### Decision

**In scope:**
- Tag implications applied by the server on every path (REQ-037).
- Safebooru links through Danbooru's API (REQ-033).
- A Konachan resolver, sharing yande.re's engine (REQ-034).
- Zerochan end to end, with the maintainer's Zerochan username as instance configuration
  (REQ-035).
- An evaluation of gallery-dl as a fallback for sites without a resolver. Dedicated
  resolvers stay the first choice, because they carry each tag's type from the site's
  own API. Whether to adopt the fallback is decided after the evaluation.

**Extension-only (REQ-036):** Gelbooru, Pixiv and Twitter/X. Gelbooru's and Pixiv's terms
forbid automated retrieval, Pixiv would also need the maintainer's login on the server,
and Twitter/X offers only a restricted, paid API. The companion extension imports from
all three while the user browses. The implemented Gelbooru resolver is retired. Direct
media URLs and yt-dlp sources keep their behaviour (REQ-022), so a Twitter/X video link
still goes to yt-dlp as before.

**Left out:** metadata beyond tags (pools, relations, notes); tag search by relation and
single-item history; pool navigation. They stay feature candidates.

### Consequences

- A fallback must never reach an extension-only site. gallery-dl supports all three, so
  the evaluation has to show how the fallback is confined to sites the instance allows.
- gallery-dl fetches from the network, so it would run under the same sandbox and
  filtering proxy as yt-dlp ([SEC-001](#sec-001)). It is a new dependency, which needs a
  stated reason and a pinned version.
- A fallback import may carry tags without types. Those land in the default category
  unless the instance already has them (REQ-030).
- Each new site's terms and API rules are checked and recorded before its resolver is
  built.

<a id="dec-006-gallery-dl"></a>

### Amendment — gallery-dl declined (2026-12-10)

**Source:** Maintainer, the same day, before the evaluation started.

The maintainer imports only from sites Phase 4 already covers. Images found elsewhere,
such as on Reddit or Imgur, are traced to their Pixiv or Danbooru source first. A
fallback would therefore serve no site in use. It would still cost a large, frequently
updated dependency, a sandbox configuration of its own and an allow-list to keep up.

gallery-dl is declined, and its evaluation (T-032) is cancelled before it starts.

The maintainer then asked about other people using the instance. The Planner's answer:
- invited users can still import direct image links from any site, upload files, and use
  the companion extension, which reads many more sites in the user's own browser;
- what they lose is pasting a page link from a site without a resolver.

Under the maintainer's delegation, that gap gets a clear message rather than a fallback.
A page link from such a site is refused with a pointer to the direct image link, file
upload and the extension (T-033). Inviting users who regularly bring art from such sites
is a reason to revisit this decision.

---

<a id="arc-001"></a>

## ARC-001 — URL import: per-site resolvers over official APIs, with one set of tag rules

**Status:** Accepted · **Date:** 2026-12-09 · **Source:** Planner, under the maintainer's
delegation of pending decisions (design approval for T-007)

### Context

Post page URLs from Danbooru, yande.re, Gelbooru and Zerochan must import the post's
original file with its tags and tag types (REQ-020 to REQ-032). [T-006](COMPLETED_TASKS.md#t-006)
showed why they fail today: the server fetches the page, or hands it to yt-dlp, which
Cloudflare refuses, and never asks the site's API. Read-only requests on 2026-12-09
confirmed what each API gives: Danbooru and yande.re return the file and typed tags in one
request; Gelbooru needs an account's key for every request and a second request for tag
types; Zerochan requires a User-Agent naming a Zerochan user and returns tag names without
types.

### Decision

The design in [ARCHITECTURE §6a](ARCHITECTURE.md#arch-url-import-design):

1. A resolver per site recognizes exact host names and post page forms and asks the
   site's official API. A recognized URL never falls back to yt-dlp or a page fetch.
2. Resolution happens where post content is fetched. Resolvers need no new privilege.
3. One rule set for tags, applied by the server whether it resolved the tags or a client
   submitted them with `tagTypes`: names are normalized to Danbooru's form and matched
   against every name of the instance's tags; a type selects the category of the same
   name; tags in a non-default category are never changed.
4. Creating a tag in its type's category needs `tags:create`. Moving an existing
   default-category tag needs `tags:edit:category`.
5. The upload page resolves a URL when it is added, shows the tags for review, and
   uploads with the returned token.
6. `url_import.tags` in the instance configuration is the one setting, published through
   `GET /api/info` for the client and the companion extension.
7. Site credentials and identification are instance configuration. A site that needs one
   refuses with a clear error until it is configured.

### Alternatives considered

- **gallery-dl for resolution.** One tool for many sites, but REQ-020 and REQ-029 ask for
  each site's official API, it adds a dependency whose requests the server does not
  control, and it does not return tag types uniformly. Its evaluation stays in the future
  scope.
- **Resolving in the browser.** Of the four APIs only Danbooru's allows requests from
  another origin (checked on 2026-12-09; Gelbooru could not be checked without a key),
  and site credentials would have to reach every user's browser.
- **Attaching tags on the server without review.** One request fewer, but REQ-031 and
  T-017 ask that the user sees the tags before posting.
- **Consulting Danbooru's tag and alias data for other sites' tags.** It would bring
  Zerochan and Gelbooru names to Danbooru's canonical names and give Zerochan tags a type.
  Deferred: it makes every other site's import depend on Danbooru's availability and rate
  limits, and REQ-031 names the instance's own aliases as the means. It can be added
  behind the same rules later.
- **A per-user or database-stored setting.** The server has no per-user settings, and a
  settings table is a larger change than REQ-032 needs. The instance configuration is
  where every other server setting lives.
- **A new privilege for resolvers.** A resolver makes a bounded request to a fixed public
  host, which is less than the route already allows its users.
- **Importing the site's rating as safety.** Left in the future scope of REQUIREMENTS §4;
  safety stays the user's choice.

### Consequences

- Zerochan tags get a category only by matching a tag the instance already has. New ones
  stay in the default category and are reported.
- Gelbooru imports need a Gelbooru account's API key, and Zerochan imports a Zerochan
  username, in the instance configuration; the Gelbooru response format is verified in
  T-015.
- A URL added to the upload page is fetched when it is added, once, instead of twice at
  upload time.
- The open question in REQUIREMENTS §9 about ranks for the resolver is answered: the
  route's own privilege.

<a id="arc-001-type-mapping"></a>

### Amendment — 2026-12-09: a type can be mapped to any category

**Source:** Maintainer, who asked for a way to map tag types to the categories set in the
instance.

`url_import.type_categories` in the instance configuration maps a tag type to one of the
instance's categories. A type with an entry goes to the category it names; a type without
one goes to the category of the same name, as decided above. This replaces "a type selects
the category of the same name" in point 3. It serves an instance whose categories are
named differently from the sites' types or that has no category for some type, for
example sending `meta` to a category of another name. It applies to types the server
resolves and to types a client submits. It cannot give Zerochan tags a category, because
Zerochan's API reports no types.

A mapping edited on the tag categories page, stored in the database, was considered: it
needs a schema change and client work for a value an administrator sets once, next to the
other import settings.

<a id="arc-001-review-1"></a>

### Amendment — 2026-12-09: corrections from review round 1

**Source:** Planner, correcting T-007-F003, F005, F006 and F007 of the combined review
([record](reviews/T-007.md#round-1)). [ARCHITECTURE §6a](ARCHITECTURE.md#arch-url-import-design)
holds the corrected design. These points replace the ones above:

- **No staging before upload** (replaces point 5). The upload page asks a new read-only
  `POST /api/posts/import-preview`, which makes the site API requests and downloads no
  media, then uploads with the URL as today. The page no longer needs `uploads:create`,
  no bytes are stored before the user uploads, and nothing is left behind by abandoned
  rows. The preview needs a post creation privilege and shows existing tags and their
  categories only to holders of `tags:view`.
- **Tags change only on request** (refines point 3). Resolution decides only which file is
  fetched. Tags are imported only for names a client sends with a `tagTypes` entry; other
  names, and content-only edits, behave as today. `tagImport` in the response reports
  created, categorized, left-in-default, merged and rejected names. A default-category tag
  is moved only after a recheck under a row lock. `posts:edit:tags` still governs edits.
- **Each origin's restrictions hold** (refines point 1). The API is asked at the host
  submitted, so Safebooru's filtering applies. Only an original file the site's answer
  offers is imported; an omitted original is "restricted", never replaced by a page,
  sample or other origin. Deleted and restricted are told apart only from the site's own
  fields. The post route and an ASCII ID grammar are exact, and an invalid ID on a post
  route is a typed error without fallback. The MD5 check uses only fields documented as
  the file's MD5.
- **Request limits are shared and complete** (refines point 7). Slots are reserved
  atomically; a 429 or 503 starts a cooldown shared by all callers; every API request
  counts. Gelbooru's tag types are fetched in requests of at most 100 names until every
  name has an answer. A type that cannot be known is `null` and selects no category.
- **Withdrawn consequence:** a URL on the upload page is no longer fetched once when added;
  the file is fetched at reverse search and at post creation, as today. Staging on
  addition was dropped because it stored bytes before the user uploaded and required
  `uploads:create` where post creation may not.

<a id="arc-001-safebooru"></a>

### Amendment — Safebooru links asked at Danbooru (2026-12-10)

**Source:** REQ-033, which the maintainer chose with Phase 4 ([DEC-006](#dec-006)).
Implemented by T-030.

The original design asked each link's API at the host submitted. A Safebooru link was
asked at Safebooru, and a refusal there was never retried at Danbooru.

Safebooru, at `safebooru.donmai.us` and also `donmai.moe`, is Danbooru's safe mode:
Danbooru's posts under the same numbers. It shows only posts rated general, according
to Danbooru's `help:safe_mode` page, read through Danbooru's API on 2026-12-10. Programs
now reach it only through a browser challenge, which the import does not get around
(REQ-025).

- **Decision:** a Safebooru link is asked at Danbooru's API, under the same post number.
  It is imported only when the post is rated general, the one rating Safebooru shows.
  Otherwise it is refused with a message that says so.
- **Records:** the post keeps the Safebooru link as its page, and errors name Safebooru.
- **Danbooru links** are unchanged and imported whatever their rating.

The rule "a refusal is never retried at another origin" still holds for every other
case. Here Danbooru is the origin asked from the start, and Safebooru's own filter is
applied to its answer.

---

<a id="arc-002"></a>

## ARC-002 — Implied tags: the server adds the implications of the tags a request adds

**Status:** Accepted · **Date:** 2026-12-11 · **Source:** Implementer, under the
maintainer's delegation of pending decisions (T-029)

### Context

REQ-037 asks that tags added to a post through any path get the tags they imply, added
by the server. Until now only the web client's tag input added them, as the user typed
each tag. The user could then remove an implied tag before saving, or in a later edit,
and it stayed removed. Every save sends the post's whole tag list, so the server cannot
tell a removed implied tag from one that was never added.

### Decision

- **Which tags:** when a post is created or its tags are set, the server adds every tag
  implied by a tag the post did not have before the request. Implications of implied
  tags follow, and each tag is visited once, so a cycle ends.
  - Tags the post already had bring no implications. So an implied tag removed in a later
    edit stays removed, as in the web client before.
  - Removing a tag never removes the tags it implied.
- **Where:** in `posts.update_post_tags`, which post creation, post edits, URL import and
  the companion extension's uploads all use.
- **The web client** after a save shows the tags the server stored. Its edit page used to
  keep showing the list as the user left it.

### Alternatives considered

- **Apply the implications of every submitted tag.** Rejected: an implied tag the user
  removed would come back on every later save.
- **Let the web client tell the server it applied implications itself.** Rejected: it
  needs a new request field, and REQ-037 asks for the server to add them on every path.
- **Skip the implications of a tag when the request already names some of them.**
  Rejected: imported posts often carry a character's copyright tag too, and would then
  miss that character's other implications.

### Consequences

- **One edge case:** adding a tag and removing one of its implied tags in the same edit
  keeps the implied tag. The edit page shows it after saving, and removing it in a later
  edit sticks.
- **Unchanged:**
  - tag merges move posts to the target tag without its implications;
  - changing a tag's implications does not change existing posts (upstream #664 asks
    for that);
  - bulk tagging from the post list already sends implied tags, as the tag input adds
    them.
- The tag-import report covers only the submitted tags, not the implied ones.

---

<a id="arc-003"></a>

## ARC-003 — A post's changed files get names of their own, with a random version token

**Status:** Accepted · **Date:** 2026-12-11 · **Source:** Implementer, under the
maintainer's delegation of pending decisions (T-034)

### Context

Upstream writes an edited post's new file over the old one at its fixed name
(`<id>_<hash>.<ext>`) as the change is flushed, before the database commits. A later
step that rejects the edit leaves the old row naming the new bytes. Moving the write
after the commit lets a later edit's files be overwritten by an earlier one's and can
leave a committed row without its file; moving it just before the commit makes the
uncommitted file visible, because nginx serves the media directly. A fixed name cannot
change together with a database row ([T-034 reviews](reviews/T-034.md)).

### Decision

- A post's files keep the name without a token until they first change. Each change of
  an existing post's content or custom thumbnail gives it a new random token
  (`post.file_token`, 128 bits), and its files are written under
  `<id>_<hash>_<token>.<ext>` while the change is flushed: created only where no file
  has the name, synced to disk, an unchanged file linked.
- The replaced version's files are deleted after the change commits; the new ones are
  deleted when it does not. Nothing serves the new files before the row naming them
  commits, since none names them and the token cannot be guessed.
- The secret-derived hash stays in every name, so rotating the secret still changes every
  media address; the rotation tool and `szuru-admin --reset-filenames` keep the token.

### Alternatives considered

- **Publish after the commit.** Rejected: a later edit can commit and publish first and
  then be overwritten, and a failed move leaves a committed row without its file.
- **Publish just before the commit, with backups and a journal.** Rejected: the new file
  is served before the database commits, and backups and recovery add failure modes of
  their own.
- **Tokens without the hash.** Rejected: a secret rotation would no longer change the
  addresses of changed posts.

### Consequences

- An edited post's media address changes with every change of its files; an old address
  stops working once the change commits. Browsers no longer keep showing a replaced file
  from their cache.
- One new nullable column, added by migration `9c3f6a1e2d47` at the server's start.
  Going back to an earlier server means restoring the database and media taken together
  before the upgrade, since it does not know the tokens.
- A crash or a failed deletion can leave a file no row names; it takes space only.
- Upstream changes to the post file functions need merging with care.

### Amendment — 2026-12-11 (review round 4)

Which files go when the session cannot tell how its transaction ended is decided by the
database's record of that transaction (`pg_xact_status`, by the ID noted before the
first files are written), not by reading the post's row, which shows the old row while a
commit is under way. Only an engine-bound session's own commit is taken as certain. The
server therefore needs PostgreSQL 13 or later; production moves to 19 before the new
images start ([T-034](TASKS.md#t-034), [T-012](TASKS.md#t-012)).

### Amendment — 2026-12-11 (review round 5)

A savepoint's end, too, counts only as the database answered it. When its release or
rollback failed or went unanswered, the savepoint's new files go only if the outermost
transaction does not commit, and the files it replaced are kept. Any end of the
outermost transaction other than a commit expires the posts it changed, as a rollback
does, so that no version the database never kept is written later
([T-034](TASKS.md#t-034)).

### Amendment — 2026-12-11 (review round 6)

A savepoint still open when the outermost transaction ends is settled with that
transaction, as one whose end the database did not answer: its new files go only once
the database records the transaction as rolled back, and the files it replaced are kept.
Closing a session joined to its caller's transaction sends the database nothing, so the
caller can still commit the savepoint's change ([T-034](TASKS.md#t-034)).

<a id="sec-001"></a>

## SEC-001 — Every download goes through one guarded fetch; yt-dlp through a filtering proxy

**Status:** Accepted · **Date:** 2026-12-09 · **Source:** Planner, under the maintainer's
delegation of pending decisions (design approval for T-007)

### Context

Every route that takes a `…Url` parameter makes the server fetch it with no check on
scheme, destination or redirects and no time limit (`SECURITY.md`, upstream #792).
REQ-026 to REQ-028 require that URL import cannot reach internal resources, including
after DNS resolution and on every redirect, for URLs users type and URLs remote services
return. yt-dlp makes its own requests, which the server's checks cannot see.

### Decision

**One guarded fetch** in `func/net.py` performs every download: user-typed URLs, site API
requests, media URLs returned by a site, and the URL yt-dlp prints. For every request and
every redirect it:

1. accepts only `http` and `https`, and refuses a URL that carries a user name or password;
2. resolves the host name and refuses unless every address it resolves to is a public
   one: loopback, private, link-local (which includes the cloud metadata address),
   carrier-grade NAT, multicast, reserved and unspecified addresses are refused for IPv4
   and IPv6, and an IPv6 address that embeds an IPv4 address is judged by that address;
3. connects to the address it checked, keeping the host name for TLS and the `Host`
   header, so a second DNS answer cannot redirect the connection;
4. follows at most 5 redirects itself, applying rules 1 to 3 to each;
5. ignores proxy settings from the environment;
6. limits the connection time, the time between reads and the total time, and stops at
   `max_dl_filesize` (site API answers have a smaller limit).

**yt-dlp** runs only for holders of `uploads:use_downloader`, as today, and:

1. receives only a URL that passed rules 1 and 2, after a `--` separator, with its
   configuration files ignored and a time limit on the process;
2. makes all its requests through a proxy inside the server process, listening on
   loopback, that accepts only `CONNECT` and applies rules 2 and 3 to every destination.
   Plain `http` requests through it are refused;
3. has the URL it prints fetched by the guarded fetch like any other.

Failures are reported without credentials (REQ-028): errors and logs carry the URL the
user submitted and never a site API URL.

### Alternatives considered

- **Checking the URL and then fetching with urllib as today.** The check and the
  connection would resolve the name separately, so a changing DNS answer defeats it, and
  urllib follows redirects on its own.
- **An allow-list of download hosts.** Safe, but REQ-022 keeps direct media URLs from any
  public host working.
- **Relying on the network** (container egress rules, an external filtering proxy). Useful
  in addition, but a deployment detail the code cannot assume, and a new component.
- **Validating only the URL given to yt-dlp.** yt-dlp follows redirects and embedded links
  itself, so a public page could still send it to an internal address.
- **Removing yt-dlp's generic extractor, or allowing only listed extractors.** Simpler
  than a proxy, but some site extractors accept any host, and pages with embedded media
  would stop working, against REQ-022.

### Consequences

- The `Referer` equal to the URL is kept for URLs users type; media URLs a site returns
  are fetched with the post page as `Referer`.
- A video site that serves only plain `http` no longer works through yt-dlp.
- Fetched data can still be stored unchecked by temporary uploads and custom thumbnails,
  but it can only come from public addresses. Custom thumbnails and avatars that outlive
  their post or user ([T-006](COMPLETED_TASKS.md#t-006)) are a separate matter, not changed here.
- Webhooks are configured by the administrator and are not covered.

<a id="sec-001-review-1"></a>

### Amendment — 2026-12-09: corrections from review round 1

**Source:** Planner, correcting T-007-F001, F002 and F004 of the combined review
([record](reviews/T-007.md#round-1)). These points replace or extend the ones above.

**yt-dlp runs inside an enforced network boundary** (replaces the yt-dlp points 2 and 3).
A proxy setting only asks yt-dlp to route its requests, so it is not the boundary. The
boundary is a network namespace of its own, holding only a loopback interface, in which
yt-dlp and every process it starts run:

1. A helper creates the namespace (an unprivileged user and network namespace), brings up
   loopback, and listens on a loopback port inside it. It relays each connection to a
   filesystem Unix socket of the server's downloader proxy, which the namespace can reach
   because only network and user namespaces are new.
2. yt-dlp runs in the namespace with that port as its proxy. Any request that ignores the
   proxy finds no route: in the development instance on 2026-12-09, direct connections
   from such a namespace failed with "Network unreachable" for IPv4 and IPv6.
3. The proxy accepts `CONNECT` and absolute-form plain `http` requests, for ports 80 and
   443 only, and applies the destination rules to each. For a tunnel it can check only
   the host, port and resolved address; it cannot see inside TLS. Plain `http` stays
   possible, as REQ-022 needs.
4. Each tunnel or request is limited to `max_dl_filesize` plus 1 MiB and to the process's
   remaining time, at most 8 at once per process. The whole process group is killed at
   60 s.
5. Before each run the server checks that the namespace could be created and has no
   route. If not, yt-dlp is not run: a URL that would need it fails with "the video
   downloader is not available on this instance", and `GET /api/info` reports
   `videoDownloader: false`. This narrows REQ-022 on such deployments (see Consequences).

**Credentials and diagnostics** (replaces the error and log points). Logs, error
responses and exception messages carry fixed fields only: site key or `direct`, post ID,
error class, remote HTTP status, and for a direct download the destination host. They
never carry a submitted or API URL, path, query, header or configured value. Error
responses stop echoing the URL. Configured site credentials and identification are bound
to the site API's exact `https` origin, never sent on media requests, and API requests
follow no redirects. The `Referer` is the URL's origin for direct downloads and the
canonical post page for site media.

**Deadlines** (extends rule 6). Each download has one deadline covering DNS, waiting for
a limiter slot, connecting, TLS, headers, the body and every redirect: 120 s for media,
15 s for a site API request, within which connecting may take at most 10 s and the gap
between reads at most 30 s. DNS runs through `getaddrinfo` in a dedicated pool of at most
4 threads, awaited for the remaining time; a lookup still running at the deadline fails
the request and keeps its thread until the system resolver returns, and when all four are
busy the request fails as busy. This uses the standard library only (NFR-002).

**Addresses** (extends rule 2). Addresses are parsed and normalized with `ipaddress`. An
address is public only if `is_global` holds and it is in no refused range: IPv6 scoped
addresses (with a zone) are refused; IPv4-mapped, NAT64 well-known (`64:ff9b::/96`) and
6to4 (`2002::/16`) addresses are judged by the IPv4 address they carry; Teredo
(`2001::/32`), NAT64 local-use (`64:ff9b:1::/48`) and the deprecated site-local range
(`fec0::/10`, which `ipaddress` counts as global; added by T-022) are refused.
`url_import.refused_networks`
adds ranges a deployment routes to internal services, such as the host's own public
address; the Phase 5 deployment checks confirm it for production.

**Staged bytes are not served.** The shipped nginx refuses `/data/temporary-uploads/` and
`/data/posts/custom-thumbnails/`, which no client reads; the server reads them from disk.
Temporary uploads keep their digest token and 60-minute purge.

**Tests.** T-008 verifies the boundary itself (a direct connection from inside the
namespace fails), not only the proxy route, and the refusal to run without it. The
guarded fetch takes an injectable resolver and connector, so behavior tests can reach a
loopback fixture while the address check sees a public address, and refusal tests use real
literal addresses. Failure-path tests configure synthetic secret markers and assert that
none reaches a log, error, exception, saved source, `Referer`, media request or redirect
target.

**Consequences, added.** Where the runtime cannot create the namespace, yt-dlp is off and
URLs that need it fail clearly. The rootless podman development instance can create it.
Docker's default seccomp profile may refuse it; the production runtime is checked in
Phase 5, where a seccomp profile allowing it is one option. Media URLs from sites are
still fetched by the guarded fetch outside the namespace.

---

<a id="sec-001-review-2"></a>

### Amendment — 2026-12-09: corrections from review round 2

**Source:** Planner, correcting T-007-F001 and F002 of the combined review
([record](reviews/T-007.md#round-2)).

**yt-dlp runs in a full sandbox** (replaces points 1 and 5 of the yt-dlp boundary in the
round 1 amendment; points 2 to 4 stand). A network namespace stops IP connections but
not access through the filesystem, inherited descriptors or the environment, so yt-dlp,
its relay and every process they start run in a sandbox built by bubblewrap:

1. **Namespaces:** new user, network, mount, PID, IPC, UTS and cgroup namespaces, with
   all capabilities dropped, a new session, and the sandbox killed with its parent.
2. **Filesystem:** an empty root holding only read-only binds of what yt-dlp needs to run
   (the Python runtime and installed packages, shared libraries, the CA bundle and the
   relay script), a private `/tmp` of at most 64 MiB, and a minimal `/dev`. The media
   store, the server's code and configuration, `/run`, `/var` and every other directory
   are absent. There is no `/proc`: a rootless container cannot mount a new one, and
   yt-dlp does not need it.
3. **One way out:** the only socket in the sandbox is the downloader proxy's Unix
   socket, bound alone at a fixed path from a private per-run directory. That socket is
   the guarded proxy itself, so a process that reaches it directly gets the same
   destination checks as through the relay. The relay inside the sandbox listens on
   loopback and forwards each connection to that socket; it has no other access.
4. **Descriptors and environment:** the sandbox inherits only its standard input (empty)
   and the output pipes, and starts with a cleared environment holding `PATH`, `HOME`
   (the private `/tmp`) and `LANG`. No database password, configuration value or server
   descriptor reaches it.
5. **Fail closed:** at startup, and before the next run after any failed check, the
   server runs a probe in the identical sandbox. It must find only the loopback interface;
   direct IPv4 and IPv6 connections failing; a canary file the server places in its data
   and configuration directories absent; a canary Unix socket the server listens on
   outside unreachable; a canary environment variable absent; a canary descriptor the
   server holds open absent; and the proxy socket reachable. Any other result, or
   bubblewrap failing to start, disables yt-dlp with the error and `videoDownloader:
   false` of the round 1 amendment.

bubblewrap is a new dependency (NFR-002): building mount, PID and user namespaces safely
by hand is a larger and less reviewed body of code than this small, widely used tool,
packaged by Alpine. Evidence from the rootless podman development container on
2026-12-09: a user namespace could mount a tmpfs, bind `/usr` read-only and start a PID
namespace; mounting a new `/proc` failed, hence point 2.

**A direct download's URL is not saved as its source** (replaces "a direct download's
saved source stays the submitted URL"). The URL used to fetch content is never stored or
returned as attribution, because its path or query can carry credentials:

- For a resolved post, the source is the canonical post page built from the site and ID.
- For a direct download or a yt-dlp page, the server sets no source.
- A `source` parameter identical to `contentUrl` is treated as automatic and not stored,
  which covers clients that copy the URL into the source. Any other `source` is the
  client's chosen attribution and is stored as given, as today.
- The upload page stops copying the URL into the source. Its row has a source field,
  holding the canonical page for a resolved post and empty for a direct URL, which the
  user may fill in.

This narrows REQ-022: pasting a direct image URL no longer records that URL as the
source by itself.

**Tests, added.** T-008 runs the probe's checks as isolation tests with synthetic
resources: the canary file, socket, variable and descriptor, plus the direct IP
connections. It also runs synthetic secret markers in a direct `contentUrl`'s path and
query through a successful post creation, a successful content edit and a following post
read, asserting that no marker appears in the stored or returned source, a snapshot, a log
or a response.

---

<a id="sec-001-verification"></a>

### Amendment — 2026-12-09: fetch URLs in automatic sources, after the verification pass

**Source:** Planner, correcting T-007-F002 as kept Critical by the verification pass
([record](reviews/T-007.md)). This replaces the source rules of the round 2 amendment.

A source is a list of entries, one per line, and clients compose it automatically, so
removing the fetch URL has to work per entry, for URL and token uploads alike, on both
sides. A **fetch URL** is any URL the server or the client downloaded the content from:
the submitted `contentUrl`, and for a resolved post also the media URL the site returned.

**Comparison.** Two URLs are the same when their scheme and host (lowercased, the host in
its IDNA form), port (with the scheme's default removed), path and query are equal; the
fragment is ignored. Entries are trimmed, and blank entries dropped.

**Server, for every post creation and content edit:**

1. The `source` parameter is split into entries, and each entry that is the same as a
   fetch URL of the request is removed. The rest are stored in their order.
2. Fetch URLs of a URL request are known directly. For a token, `POST /api/uploads`
   records, next to the staged file, an HMAC-SHA256 under the server secret of each fetch
   URL it used, and the canonical page of a resolved post. The record holds no URL, is
   purged with the staged file, and is unreadable through nginx, which refuses the
   staging directory. A post request using the token compares entries against those
   HMACs. A token staged from uploaded bytes has no fetch URL on the server; its client
   is responsible, as below.
3. With no `source` parameter, a new post gets the canonical page of a resolved post,
   known from the URL or the token's record, and no source otherwise.
4. On a content edit, an omitted `source` leaves the existing source unchanged: the
   baseline's replacement of the source by `contentUrl`, which needed no source
   privilege, is removed. An explicit `source` needs `posts:edit:source`, as today, and
   rule 1 applies to it.
5. Legacy clients get the same rules. Where the server knows no fetch URL (a token staged
   from bytes), it cannot recognize one and stores the client's entries; it never adds an
   entry of its own except a canonical page.

**Clients.** The web upload page sends only its source field, which is empty for a
direct URL and holds the canonical page for a resolved post. The companion extension,
before sending, removes from its automatically composed entries every entry that is the
same as the URL it fetched or asks the server to fetch, including when the scraper gives
the same URL as page and media. If no entry remains it sends no source. This applies
equally when it uploads by token.

A source entry the same as a fetch URL is never stored, even when a user types it.

**Tests, added.** With synthetic markers in a fetch URL's path and query: a coincident page
and media URL; a multi-entry source holding the fetch URL among other entries; a content
edit without `source`, which keeps the old source, and with `source`, which needs the
privilege; and the token path, staged by URL and then posted. Each runs through a
successful save, its snapshot and a later post read, asserting that no marker is stored or
returned. The companion's tests assert the same for the request it sends, for URL and
token uploads.

---

<a id="sec-001-verification-2"></a>

### Amendment — 2026-12-09: per-upload tokens and the whole fetch chain

**Source:** Planner, correcting the two gaps the second F002 verification found
([record](reviews/T-007.md)). This replaces the definition of a fetch URL and server rule 2
of the previous amendment; the rest of it stands.

**Fetch URLs are the whole chain.** The fetch URLs of an upload are every URL requested to
obtain its content: the submitted URL, each redirect target the guarded fetch followed,
the media URL a site returned and that URL's redirect targets, and the URL yt-dlp printed
and its redirect targets. The companion likewise keeps every URL it requested or was
redirected to for a post's content: the scraped content and extra content URLs and each
final URL a request reached. A later replacement never drops an earlier URL from the set.
Source entries are removed if they are the same as any URL in the set.

**Staged uploads are per request** (replaces rule 2). `POST /api/uploads` gives each
request a new random token (32 bytes from `secrets`, URL-safe), in place of the content's
SHA-1. Each token has its own staged file and its own record, written together, so two
uploads of identical bytes share nothing. The record states how the content arrived: as
uploaded bytes, or by fetch, with an HMAC-SHA256 of each fetch URL in the chain under a
random key kept in the record, and the canonical page of a resolved post. A per-record
key, not the server secret, keeps matching correct across a secret rotation. The record
holds no URL, is purged with its file, and sits in the directory nginx refuses. Tokens stay opaque strings to
clients, which only send them back, so the API is unchanged in form (REQ-002).

**Missing provenance is an expired upload.** A token whose file or record is missing,
including any token staged before this change, is answered with the existing
`MissingOrExpiredRequiredFileError`. The web client already uploads again on that error;
the companion retries once by staging again. No post is created from content whose
provenance the server does not hold.

**Tests, added.** A fetch that redirects from a marker-bearing URL to a clean one, on the
server and in the companion, with the earlier URL in the composed source; two uploads of
identical bytes, one by marker-bearing URL and one as bytes, posted with their own
tokens, each filtered by its own record; and a token without a record, which fails as
expired and creates no post. Each successful case runs through save, snapshot and a later
post read with no marker stored or returned.

---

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

<a id="ops-002"></a>

## OPS-002 — Released images: semantic versions, GitHub's registry, pinned by digest

**Status:** Accepted · **Date:** 2026-12-11 · **Source:** Planner, under the maintainer's
delegation of pending decisions (defining T-040, the maintainer having asked for the
Phase 5 preparation to be done overnight)

### Context

NFR-004 requires versioned, reproducible images, with production not depending only on a
mutable `latest` tag; REQUIREMENTS lists the registry and version scheme as open until
Phase 5. Production runs upstream's `szurubooru/server` and `szurubooru/client` images.
CI builds both images and publishes nothing.

### Decision

- **Version:** semantic versions, `MAJOR.MINOR.PATCH`, for the server and the client
  together. The first Nekomaru release deployed to production is `1.0.0`. A release is
  the annotated tag `vMAJOR.MINOR.PATCH` on `main`. A schema migration makes at least a
  minor release; one that cannot be rolled back without restoring the backup is named in
  the release notes.
- **Registry:** GitHub's container registry, `ghcr.io/kottmans/nekomaru-server` and
  `ghcr.io/kottmans/nekomaru-client`. Only the release workflow publishes, from a
  release tag, with the repository's own token; no `latest` tag is pushed. Whether the
  packages are public or private is the maintainer's choice at the first publication;
  DEPLOYMENT covers both.
- **Pinning:** base images by digest; Python packages by exact version; the client's
  packages by its lockfile. Alpine's own packages come from the pinned Alpine release,
  not one by one: its mirrors keep only current builds, so a per-package pin would break
  rebuilds. Production refers to each image by digest, recorded in the release notes.

### Rationale

Semantic versions say what an operator needs to know, whether a release migrates the
database. GitHub's registry sits beside the repository and needs no further account or
third-party action. A digest is the only reference no later push can change.

### Consequences

- Publishing is outward-facing; it happens only when the maintainer pushes a release tag.
- Pinned packages are updated deliberately, at a release, with the suites run again.

<a id="ops-002-writers"></a>

### Amendment — 2026-12-12: who may write a version

From T-040's first review (T-040-F001, F002). GitHub's registry has no immutable tags,
so a version is protected by who may write it and by checks at the moment of writing:
- Release tags are protected by a repository ruleset that forbids moving and deleting
  them; the release workflow refuses to run without it.
- The release workflow is the packages' only writer: no personal token may write
  packages, and nothing is pushed by hand.
- Each image is pushed only when its tag still names the checked commit and the
  registry, asked with the run's own token, answers that the version does not exist; a
  package that does not exist is accepted only before the first GitHub release. After
  the pushes each version must name what the run pushed.
- The digests in the run's summary are the release; production deploys them, so a later
  write to a version cannot change what production runs.

**Added 2026-12-13** (T-040-F002, round 2): the ruleset has no bypass list. GitHub shows
that list only to administrators, so the evidence is the maintainer's check with their own
credentials before each tag (RELEASE step 3). The workflow refuses a bypass list it can
see that is not empty, and a ruleset its own token may bypass.

<a id="prd-001"></a>

## PRD-001 — Visual direction "Sticker", built around the Nekomaru logo

**Status:** Accepted · **Date:** 2026-12-10 · **Source:** Maintainer, choosing among three
concepts (REQ-041)

### Context

REQ-040 to REQ-043 ask for a distinct Nekomaru identity and a homepage with prominent
search, featured artwork, recent uploads, collection statistics and quick navigation, in
light and dark themes. REQ-041 asks that concepts are approved before a final identity is
built. The maintainer chose the logo on 2026-12-10: a smiling cat holding a picture, beside
the wordmark "Nekomaru" in bright blue and navy, with a white sticker outline. On the same
day the Planner presented three homepage directions built around that logo, with stand-in
artwork under a free licence:
- Sticker, playful;
- Gallery, quiet and content-first;
- Night, dark-first.

### Decision

Sticker:
- **Colour:** taken from the logo. Navy carries text and outlines, white surfaces sit on a
  pale sky-blue ground, a darker shade of the logo's blue fills buttons, and the logo's
  pink marks focus and accents. The dark theme keeps the same shapes on a navy ground with
  light outlines.
- **Shape:** cards and controls carry thick navy outlines and a solid offset shadow, like
  the logo's sticker edge. Buttons and inputs are fully rounded.
- **Type:** a rounded display face for headings and buttons and a rounded text face for
  everything else, self-hosted with the client. No third-party font service is used, so no
  outside service learns visitors' addresses.
- **Homepage:**
  - the logo and a large search, centred;
  - the featured post beside the collection statistics and quick links;
  - a grid of recent uploads;
  - szurubooru's own navigation, with its phone menu.
- **Statistics:** only what `GET /api/info` already reports: the post count, disk usage and
  the featured post.

### Alternatives considered

- **Gallery.** Calmer and led by the artwork, but with less of the logo's character.
- **Night.** It carries the brand well on a dark ground. That role is taken by Sticker's
  dark theme, which REQ-043 requires anyway.

### Consequences

- `docs/WEB_SPEC.md` records the exact colours with their contrast ratios, the type scale,
  the components and the homepage's behaviour.
- The client's colour variables carry both themes. Existing views keep working (REQ-044).
- The two fonts are new dependencies under the SIL Open Font License, added with a stated
  reason.
- The logo needs a clean export: its body pixels are 98–99% opaque. The favicon needs a
  simpler mark, such as the cat's head, because the wordmark does not read at that size.
- The accessibility target (REQ-046) is still the maintainer's choice; the Planner proposes
  WCAG 2.2 level AA.

<a id="prd-001-accessibility"></a>

### Accessibility target and variants — 2026-12-10

The maintainer accepted WCAG 2.2 level AA as the accessibility target (REQ-046), and the
dark theme and phone layout shown with the concept, by asking for all three Phase 3 tasks
to be built. The light theme's focus ring uses the link blue instead of the
concept's pink, which measures 2.34:1 on white ([WEB_SPEC §3](../WEB_SPEC.md#contrast)).

<a id="prd-001-after-launch"></a>

### Amendment — after the first deployment, 2026-12-14

**Source:** Maintainer, looking at the live site and choosing among the Planner's options.

- **Header wordmark.** The navigation's Home item shows the wordmark alone: the full
  lockup's cat and picture are too intricate at about 37 px high. The wordmark is cut
  from the maintainer's logo with its white sticker outline redrawn around the letters.
- **Featured frame.** The featured artwork keeps its own shape, with no box behind it,
  instead of sitting in a 4:3 box that showed bars around images of other shapes.
  Options declined: a blurred copy of the image behind it, and cropping to fill the box.
- **Featured link.** Clicking the featured image opens its post.

<a id="ops-003"></a>

## OPS-003 — First deployment: migrated inside the window, on PostgreSQL 19.0, from public packages

**Status:** Accepted · **Date:** 2026-12-13 · **Source:** Maintainer, choosing among the
Planner's recommendations, to get the fork's work into production now

### Context

Phase 5's preparation is reviewed and pushed. Three points stood between it and the
first deployment.
- The plan called for a migration rehearsal on a restored copy of the production
  database before the window. Copying production data off its host needs a recorded
  maintainer decision (AGENTS §7).
- T-012 set production on PostgreSQL 19.1 or later, due 11 February 2027. The new images
  cannot run on production's PostgreSQL 11 meanwhile: ARC-003 needs 13 or later.
- GitHub creates the release's two packages private, so the production host needs
  either a read token or public packages.

### Decision

- **The migration is tested inside the window.** DEPLOYMENT's steps 2 to 8 restore the
  production dump into a new PostgreSQL 19 database with no network, let the release's
  server migrate it, and check the result before anything is reachable. That is the test
  on a restored copy that REQ-003 and T-010 require. No production data leaves its host.
  If the migration or a check fails, the window is rolled back and the old instance
  returns unchanged. No separate rehearsal on the development instance precedes it.
- **Production starts on PostgreSQL 19.0**, the version every suite run and all eight
  rehearsals used, by digest. The reason for going before 19.1, which T-012 asks to be
  recorded: the maintainer wants the fork in production now. The problems reported
  against 19.0 need features szurubooru does not use. Moving to 19.1 or a later 19.x
  only changes the pinned image, with no dump or restore.
- **The packages are public.** The source is public, and the images hold no secret or
  setting; the production host pulls without a token. The maintainer makes each package
  public in its settings after the first release.

### Consequences

- The window takes longer if the migration fails, and that window's downtime is lost.
  Nothing else is lost: the old stores are not touched before acceptance.
- PostgreSQL 19.1 becomes a later update of the pinned image (T-012).
- Anyone can pull the images. They are built from the public source and carry no
  instance configuration.

<a id="ops-004"></a>

## OPS-004 — Container names and an Unraid icon; the update may change names and labels

**Status:** Accepted · **Date:** 2026-12-14 · **Source:** Maintainer, choosing among the
Planner's options after the first update

### Context

Unraid's Docker tab lists the production containers under Compose's default names,
`nekomaru-client-1`, `nekomaru-server-1` and `nekomaru-sql-1`, each with a blank icon:
Unraid shows an icon only for a container from one of its templates or one with the
label `net.unraid.docker.icon`. Both come from the compose file, which DEPLOYMENT's update
requires to stay the same from release to release.

### Decision

- **The containers are named** `nekomaru` (the client, which serves the site),
  `nekomaru-api` (the server) and `nekomaru-db` (the database), by `container_name` in
  the compose file. The closed window's two services keep Compose's default names.
- **Each of the three carries the label `net.unraid.docker.icon`**, the address of
  Nekomaru's icon (the logo's cat with its picture) on the repository's `main` branch.
  The address does not name a release, so the compose file need not change when the icon
  does. Other hosts ignore the label.
- **The update may apply a compose file that changes only these:** each service's
  `container_name` and its `net.unraid.docker.*` labels. Such an update also recreates
  the database container; its data directory stays. Any other change to the compose
  file still needs a window.

### Consequences

- Release 1.2.0 carries the change; the update to it recreates all three containers, a
  short interruption more than an image-only update.
- The update's recovery point identifies the database by its data directory instead of
  its container, which an update may now replace.
- Unraid fetches the icon from GitHub; until the file is on `main`, the tab keeps the
  blank icon.

<a id="ops-004-exclusive-database"></a>

### Amendment — 2026-12-14: the host keeps the database's files to its own server

**Source:** Maintainer, after T-050's third review round found further ways another
PostgreSQL server could reach the cluster while the update restarts the database.

That only the instance's own database container runs a server on its files is a rule
the host keeps. Nothing in a release can enforce it, and the host already depends on
it at every reboot, when Docker restarts the database with no check at all. The
update's checks for another server (`mounting`, `servers`, `onlyours`) are a best
effort that refuses what it sees. They are not hardened further against what they
cannot see: a process they cannot read, or a server started while the update runs.
What the update must still prevent is a lasting change it did not intend, such as a
setting that changes with the images.

<a id="prd-002"></a>

## PRD-002 — First deployment keeps today's privacy behavior

**Status:** Accepted · **Date:** 2026-12-13 · **Source:** Maintainer, choosing the
Planner's recommendation

### Context

[REQUIREMENTS §3](REQUIREMENTS.md#req-privacy-decisions) lists five privacy decisions to
make before the first deployment of a Nekomaru image: Gravatar as the default avatar
source, retention of logs and backups, an expiry for web logins without "remember me",
what deleting an account removes, and a privacy notice for invited users.

### Decision

The first deployment keeps the baseline behavior for all five. Each stays a candidate
improvement for a later release. None changes for the instance's users at this
deployment.

### Consequences

- Gravatar still receives a viewer's address and a hash for avatars it serves.
- Logs and backups are kept as the host keeps them today.
- Web logins without "remember me" still do not expire.
- Account deletion removes what it removes today.
- There is no written notice.
