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

**Status:** Ready
**Owner:** Implementer
**Phase:** 1 (carried in from the upstream triage; not a Phase 1 deliverable)
**Depends on:** a read-only count of duplicate checksums in the production database,
written by the agent and run by the maintainer (AGENTS §7). Run on 2026-12-10, see below.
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

### Production count — 2026-12-10

The maintainer ran the read-only count, then a read-only listing. Production has three
pairs of posts that share a checksum.
- Each pair has consecutive IDs and was created within one second. That is the race this
  task prevents.
- In each pair the two posts have the same type, safety, tag count and source flag. None
  has comments, favourites, notes, pools, relations or a feature.
- The maintainer deleted the extra copy of each pair on 2026-12-10, through the
  application. A read-only recount the same day found no duplicates, and the post total
  had dropped by exactly three.
- The test against a production copy is planned with the Phase 5 rehearsal, which needs
  the same copy.

### Deployment plan — 2026-12-10

Agreed with the maintainer. The unique index is added by migration, as scoped above; an
advisory lock was considered and set aside, because it protects only the paths that take
it. T-010 ships in the Phase 5 maintenance window together with the PostgreSQL upgrade
(T-012) and the secret rotation (T-013), as separate steps in this order:
1. back up the PostgreSQL 11 database;
2. restore it into the new version, and check that the counts match (T-012);
3. start the new Nekomaru images, which add this task's index automatically;
4. rotate the server secret;
5. run the final checks.

The rehearsal on a copy of the production database covers the same sequence. The
maintainer is adding no posts until the development work is done.

---

## Phase 3 — Visual identity and homepage (NEKO-001)

<a id="t-023"></a>
<a id="t-024"></a>
<a id="t-025"></a>

T-023 to T-025 are complete; their records are in [COMPLETED_TASKS](COMPLETED_TASKS.md#t-023).
Their follow-ups are T-026 to T-028 below.

<a id="t-026"></a>

## T-026 — Make the post list's safety filter buttons accessible

**Status:** In Review, with T-027 and T-028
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


<a id="t-027"></a>

## T-027 — Keep translucent category labels readable

**Status:** In Review, with T-026 and T-028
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


<a id="t-028"></a>

## T-028 — Check current descriptive tags before featuring artwork

**Status:** In Review, with T-026 and T-027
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

**Status:** Ready for its preparation; the rehearsal and upgrade wait for Phase 5
**Owner:** Implementer; the maintainer performs every production step
**Phase:** 5, with its preparation brought forward (maintainer, 2026-12-10)
**Depends on:** for the rehearsal, the Phase 5 backup and rollback procedure and a
recorded maintainer decision before production data is copied (AGENTS §7)
**Relevant context:** upstream #612; NFR-005; triage proposal P-3 in
[UPSTREAM](../UPSTREAM.md#proposed-tasks)
**Risk:** High — production data

### Scope

Choose the target PostgreSQL version; write a dump-and-restore upgrade with a verified
backup and a rollback; rehearse it on a restored copy using the development instance; and
record the result in the Phase 5 operations documentation.

**Order (maintainer, 2026-12-10):**
- **Preparation, early, after T-010:** the target version, the server suite against it,
  and the development instance moved to it.
- **Later, in Phase 5:** the rehearsal and the production upgrade, in the same
  maintenance window as T-010's migration and the secret rotation.
- The steps and their order are in [T-010](#t-010).

### Acceptance criteria

- The upgrade and rollback procedure is documented and has been rehearsed end to end on a
  restored copy, with the rehearsal's results recorded.
- The server test suite passes against the target version.
- The production upgrade happens only as a maintainer action.
