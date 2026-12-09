# UPSTREAM.md — Nekomaru and upstream szurubooru

**Purpose:** The upstream relationship: baseline, fork boundary, sync procedure and the
register of evaluated upstream issues and pull requests.
**Owner:** Planner; Researcher maintains the register
**Last updated:** 2026-12-09
**Update when:** An upstream sync, a triage pass, or a change to an entry's disposition.

<a id="upstream"></a>

## Upstream

| | |
|---|---|
| Repository | [rr-/szurubooru](https://github.com/rr-/szurubooru), default branch `master` |
| Licence | GNU GPL v3 (`LICENSE.md`) |
| Baseline | `2c4686b81c0787aa5bb6666e4fd3886a89af8705` (2026-11-18), the revision of the production images; migration head `5b5c940b4e78` ([DEC-002](project/DECISIONS.md#dec-002)) |
| Last tagged release | 2.5 (2021); upstream publishes images from `master` |
| Remotes | `origin` = `kottmans/nekomaru`; `upstream` = `rr-/szurubooru`, fetch-only |

<a id="boundary"></a>

## Fork boundary

Upstream owns `LICENSE.md`, `doc/`, the source layout, Dockerfiles and compose examples,
and the lint and format configuration. Nekomaru changes them only where a task requires it,
with small diffs. Nekomaru owns `AGENTS.md`, `SECURITY.md`, `README.md` and everything under
`docs/`. `git diff upstream/master...main` shows every Nekomaru change.

<a id="sync-procedure"></a>

## Sync procedure

Each sync is its own task.

1. `git fetch upstream` and review `git log main..upstream/master`.
2. List new migrations: `git diff --name-only main upstream/master -- server/szurubooru/migrations/`.
3. Merge on `main` with a merge commit (`git merge --no-ff upstream/master`); never rebase.
4. Resolve conflicts. A resolution that changes behavior is a reviewed change of its own.
5. Run the full server suite and both image builds (TESTING §1).
6. If the sync brings a migration, test it against a restored copy of the production
   database before any deployment (REQ-003).
7. Record the new baseline commit here and update the register.

<a id="contributing-upstream"></a>

## Contributing upstream

Fixes useful to other szurubooru users are offered upstream on a branch from
`upstream/master`, with the maintainer's agreement, containing no Nekomaru-specific
change. Upstream has no private vulnerability-reporting channel; security fixes are
coordinated with care for users of unpatched instances.

<a id="register"></a>

## Issue and pull-request register

Dispositions: **Fix in fork** (an existing task owns it) · **Proposed** (a task is proposed
for the maintainer's decision; see [Proposed tasks](#proposed-tasks)) · **Fixed at
baseline** · **Not applicable** · **Watch** (real or plausible, below the bar for a task;
revisit at a sync or when the area is worked on) · **Feature** (an enhancement request;
see [Feature candidates](#feature-candidates)) · **Support** (a question or local problem;
no defect shown) · **Declined** (the maintainer decided against it).

**Triage at the baseline** ([T-004](project/TASKS.md#t-004), 2026-12-09): all 149 open
issues and 51 open pull requests, read from GitHub on 2026-12-09. None was opened or closed
upstream between the baseline and the triage. Each claimed defect was checked against the
code at `2c4686b8`, and file and line references are to that commit. Pull-request diffs
were read, not run. Statements about "this instance" refer to the production privilege
policy recorded in the project brief (reproduced in `dev/config.yaml.template`), not to an
inspection of the live configuration; where a disposition depends on a setting that policy
does not cover, it is listed under [Configuration checks](#configuration-checks).

| Disposition | Issues | Pull requests | Total |
|---|---|---|---|
| Fix in fork | 2 | 0 | 2 |
| Proposed | 4 | 1 | 5 |
| Fixed at baseline | 10 | 3 | 13 |
| Not applicable | 9 | 3 | 12 |
| Watch | 23 | 9 | 32 |
| Feature | 73 | 35 | 108 |
| Support | 28 | 0 | 28 |
| **Total** | **149** | **51** | **200** |

<a id="proposed-tasks"></a>

### Proposed tasks

Awaiting the maintainer's decision. None is in TASKS until approved.

**P-1 — Make post creation safe against concurrent duplicate uploads.** Upstream
[#539](https://github.com/rr-/szurubooru/issues/539); related
[PR #731](https://github.com/rr-/szurubooru/pull/731) and
[#498](https://github.com/rr-/szurubooru/issues/498).

- *Defect:* the duplicate check in `func/posts.py:update_post_content` queries for the
  checksum and then inserts; `post.checksum` has no unique constraint
  (`model/post.py:219`). Two simultaneous uploads of one file both pass. Afterwards the
  lookup's `.one_or_none()` finds two rows, so uploading or exact-searching that file
  fails with HTTP 500 from then on.
- *Why schedule it:* extension retries and slow URL imports make a double submit
  plausible, and Phases 1 and 2 increase import traffic. The damage is silent and
  persistent.
- *Scope sketch:* lookups tolerate existing duplicates; a unique index added by an Alembic
  migration whose pre-check reports existing duplicates (the index cannot be created while
  any exist); a constraint violation reported as the existing "already uploaded" error.
  PR #731 tolerates duplicates but does not prevent them, and conflicts with the baseline.
  The same race when two requests create one new tag (#498) fails a single request without
  lasting damage and stays out of scope.
- *Needs first:* a read-only count of duplicate checksums in the production database, run
  by the maintainer (REQ-003).
- *Risk:* medium to high: a schema change, applied automatically when the container starts.

**P-2 — Adopt the NULL-safe negated search filter.** Upstream
[PR #627](https://github.com/rr-/szurubooru/pull/627), fixing
[#486](https://github.com/rr-/szurubooru/issues/486) and
[#619](https://github.com/rr-/szurubooru/issues/619).

- *Defect:* an empty source is stored as NULL (`func/posts.py:update_post_source`), and a
  negated string filter becomes `NOT (column ILIKE …)`
  (`search/configs/util.py:create_str_filter`), which is not true for NULL. So
  `-source:*` returns nothing and any `-source:x` silently hides every post without a
  source.
- *Why schedule it:* it makes unsourced posts findable, which matters for filling in
  sources once the Danbooru resolver (T-009) exists. It is a two-line change that merges
  cleanly and needs no migration.
- *Scope sketch:* adopt the PR and add the regression test it lacks. #619 also reports
  that `-upload:` hides anonymous posts, which goes through a different filter
  (`create_subquery_filter`); the task checks whether the PR covers it.
- *Risk:* low.

**P-3 — Plan and rehearse a PostgreSQL major-version upgrade.** Upstream
[#612](https://github.com/rr-/szurubooru/issues/612).

- *Problem:* production runs PostgreSQL 11, past end of life since November 2023 and
  receiving no security fixes. Upstream's compose file still pins `postgres:11-alpine` and
  upstream offers no upgrade path.
- *Why schedule it:* Phase 5 already requires a backup, upgrade and rollback procedure and
  a rehearsal on a restored copy of the production database; the upgrade shares that work.
- *Scope sketch:* choose the target version; a dump-and-restore procedure with a verified
  backup and a rollback; a rehearsal on a restored copy using the development instance;
  the result recorded in the Phase 5 operations documentation. The maintainer performs
  the production step.
- *Risk:* high: production data.

<a id="configuration-checks"></a>

### Configuration checks

Some dispositions depend on production settings that the brief's privilege policy does not
cover. The maintainer confirms these; none needs a code change if the answer is the safe
one.

| Setting | Why it matters | Safe answer |
|---|---|---|
| `privileges: posts:create:anonymous` | The policy leaves it at the default, `regular`, so any regular user can upload a post that records no uploader (#453). | Raised to `administrator`, unless anonymous uploads are wanted. |
| `smtp` and `domain` | With e-mail delivery configured, password reset uses a weak generator, and with `domain` unset the e-mailed link is built from the request's `Origin` or `Referer` header (`SECURITY.md`). | `smtp` not configured, or `domain` set. |
| `webhooks` | A failed webhook call writes the full URL, which can contain a secret token, to the server log (#639; `SECURITY.md`). | No webhooks, or none whose URL carries a secret. |
| `secret` | Media file names and password hashes depend on it (PR #580; `SECURITY.md`). | Long and random, not the example value. |
| The access proxy | The server reads its own credentials from the `Authorization` header; a proxy using HTTP Basic authentication or forwarding that header breaks sign-in and the extension (#611). | The proxy neither uses nor forwards `Authorization`. |
| Client `BASE_URL` | Markdown links to posts, users and tags ignore a non-root base path (#542). | `/`. |

<a id="feature-candidates"></a>

### Feature candidates

The 108 feature requests and feature pull requests are candidates for later improvements.
None is planned; a chosen candidate becomes a requirement and a phase in the plan.

| Area | Requests (pull requests in bold) | Count |
|---|---|---|
| Search and browsing | #208, **PR #245**, #355, #356, #368, #457, #558, **PR #591**, #621, #633, #755, #767, #768, **PR #774** | 14 |
| Tagging | **PR #247**, #303, #317, #382, #535, #556, #603, **PR #613**, #653, #664, #702, #753, **PR #775** | 13 |
| Pools | #328, #354, #380, **PR #403**, **PR #537**, #538, **PR #650**, #692, **PR #732** | 9 |
| Upload and import | #320, #417, #531, **PR #534**, **PR #552**, **PR #593**, **PR #727**, **PR #770** | 8 |
| Media formats and playback | #296, **PR #442**, #447, #541, #561, **PR #644**, **PR #646**, **PR #663**, #683, **PR #711** | 10 |
| Post management and moderation | #357, #359, **PR #375**, #436, #437, #451, #452, #453, #482, **PR #577**, #602, #604, #685, **PR #694**, #703, #749, #750, #752, #764, #776 | 20 |
| Post list and display | #672, #737, #766, #786, #787, **PR #788**, **PR #789**, **PR #790** | 8 |
| Accounts, sign-in and privileges | **PR #335**, #363, #389, #430, #533, #592, #649, #652, **PR #714**, #736, **PR #772** | 11 |
| Public sharing and federation | #406, #416, **PR #421**, **PR #422**, **PR #441**, #571, #588, #606, **PR #643** | 9 |
| Platform, development and operations | #165, #546, **PR #681**, **PR #715**, #758, #782 | 6 |
| **Total** | | **108** |

**Strongest candidates with an upstream implementation:**

- **Tag search by relation** (`implies:`, `implied-by:`, `suggests:`, `suggested-by:`;
  PR #591 for #208): read-only, unit-tested, no migration, merges cleanly.
- **Thumbnail fit, size and cell shape** (PRs #788, #789, #790 for #672, #786, #787):
  small client-only settings; natural to take into the Phase 3 theme work.
- **Tags and safety for a whole upload batch** (PR #534 for #382): client only, merges
  cleanly. PR #552 extends it but conflicts and has reported faults in its anonymous-upload
  option.

**Strongest candidates needing new work:**

- **Tag implications applied by the server** (#556, #664): only the web client's tag input
  adds implied tags, so uploads from the extension and URL imports get none. Fits Phase 4.
- **Pool navigation and a post's pools on its page** (#328, #354, #380, #692): four
  pull requests attempt it (#403, #537, #650, #732); all are large, conflicting or draft,
  with regressions reported, so they inform a design rather than being adopted.
- **History for a single item** (#604): the snapshots API already filters by type and ID;
  only the client's history page lacks the filter.
- **Bulk tagging of a whole result page** (#753).

**Overlapping planned phases:** Phase 3: several featured posts (#737), tag colours per
theme (#766), default display settings (#633). Phase 4: gallery-dl as a resolver
(PR #727; its evaluation is already a Phase 4 deliverable). Phase 5: content-hashed client
asset names so browsers load a new build after an upgrade (#546); the secret from an
environment variable (#758).

**Poor fit for a private instance:**

- Public sharing and federation (#406, #416, #571, #588, #606; PRs #421, #422, #441, #643)
  need content reachable without signing in (REQ-011, REQ-013).
- Controls for open registration and public moderation (PR #335, #357, #363, #482, #592,
  #649, #685) address a situation this instance avoids by disabling self-registration.
- PR #772 (OIDC sign-in) links accounts by an unverified e-mail address and creates
  accounts automatically, bypassing `users:create:self: nobody`. Single sign-on (#652)
  would need a different implementation.
- PR #644 (Flash) loads a third-party script on every page.
- HTML in comments (#752): upstream escapes it deliberately, after it was used to deface
  pages.
- Server-side search history (PR #774, for #768) stores each user's searches where
  moderators can read them: a new store of personal data that needs a maintainer decision
  (REQ-014).

Pull requests #375, #403, #499, #577 and #613 add migrations whose parent is
`adcd63ff76a2`, the baseline head's own parent; adopting any of them means re-parenting its
migration onto `5b5c940b4e78`. The migrations in PRs #772 and #774 already follow the
baseline head.

### Issues

| Upstream | Title | Disposition | Evidence and reason |
|---|---|---|---|
| [#165](https://github.com/rr-/szurubooru/issues/165) | Feature request: i18n support | Feature | Request for translated interface and server messages. Neither client nor server has an i18n framework; it would be a large cross-cutting change. Evidence: Maintainer comment 2018-04-13 (open to pull requests, needs backend and frontend support). |
| [#196](https://github.com/rr-/szurubooru/issues/196) | Bug: [object Object] in Suggested tags | Fixed at baseline | Manually set tag suggestions appeared as [object Object] in the suggestion popup. The client now adds the suggestion's name instead of the tag object. Evidence: Upstream b5fa39f1 (2024-11-16); client/js/controls/tag_input_control.js:_loadSuggestions line 387 uses suggestion._origName. |
| [#208](https://github.com/rr-/szurubooru/issues/208) | Feature request: token to expand search to implications/suggestions of tags | Feature | Request for search tokens that expand a tag to its implications or suggestions, or list tags implying a tag. No such tokens exist. Evidence: server/szurubooru/search/configs/post_search_config.py and tag_search_config.py: no implication/suggestion expansion tokens (only implication-count, suggestion-count). |
| [#296](https://github.com/rr-/szurubooru/issues/296) | Feature request: persistent audio volume | Feature | Request to remember the media player volume across pages. The client has no volume setting. Evidence: client/js/models/settings.js: no volume entry in default settings. |
| [#303](https://github.com/rr-/szurubooru/issues/303) | Feature request: copy tags and add relation | Feature | Request for a bulk-upload option that automatically ticks 'Copy tags' and 'Add relation' for lookalikes. Per-lookalike checkboxes exist; no default or bulk option. Evidence: client/html/post_upload_row.tpl lookalike controls (present since f00cc5f3). |
| [#317](https://github.com/rr-/szurubooru/issues/317) | Feature request: User-based tag blacklisting | Feature | Request for an account-stored tag blacklist that hides posts. Not implemented; would need a schema change, API fields and search integration. Evidence: Maintainer comment 2020-04-17 (in scope, open to pull requests). |
| [#320](https://github.com/rr-/szurubooru/issues/320) | Feature request: Upload from clipboard | Feature | Request to upload images pasted from the clipboard. The upload control accepts dropped or chosen files and typed or pasted URLs only. Evidence: client/js/controls/file_dropper_control.js: drop/change handlers; the only paste handler (line 49) is on the URL field. |
| [#328](https://github.com/rr-/szurubooru/issues/328) | Updates to pools UI | Feature | Pool UI follow-up checklist; two of four items done. Remaining items are interface polish, e.g. the pool search token still takes an ID rather than a name. Evidence: server/szurubooru/search/configs/post_search_config.py:_pool_filter filters on PoolPost.pool_id. |
| [#353](https://github.com/rr-/szurubooru/issues/353) | Post Flow doesn't handle statistics well. | Watch | Stats overlay can overflow narrow thumbnails when the optional content-aware post flow (off by default) is enabled. CSS unchanged since the report; cosmetic only. Evidence: client/css/post-list-view.styl: .stats fixed height without wrapping, .post-flow li min-width: inherit; client/js/models/settings.js postFlow: false. |
| [#354](https://github.com/rr-/szurubooru/issues/354) | Feature Request: Pool Visibility on Post Pages | Feature | Request to show a post's pools, with pool navigation, on the read-only post page. Pools currently appear only in the edit sidebar. Evidence: client/html/post_readonly_sidebar.tpl has no pool section; pools only in client/html/post_edit_sidebar.tpl. |
| [#355](https://github.com/rr-/szurubooru/issues/355) | Feature Request: Persistent Search Bar for Post Pages | Feature | Request for a persistent search bar on single-post pages. Previous/next navigation already keeps the originating query. Evidence: client/js/controllers/post_main_controller.js passes parameters.query to PostList.getAround. |
| [#356](https://github.com/rr-/szurubooru/issues/356) | Feature Request: Filter Tooltips | Feature | Request for tooltips and configurable labels on the safety filter buttons. Cosmetic and configuration enhancement; no defect claimed. |
| [#357](https://github.com/rr-/szurubooru/issues/357) | Feature Request: Button to Report a Post | Feature | Request for a post-report button and moderator queue. Not implemented; would need a new model, migration, API and UI. Little value for a few trusted users. |
| [#359](https://github.com/rr-/szurubooru/issues/359) | Feature Request: Post Descriptions | Feature | Request for a post description field. The post model has none; adding it needs an Alembic migration and API field. Upstream draft PR #375 is open and conflicting. Evidence: server/szurubooru/model/post.py: no description column; PR #375 (draft, mergeable: CONFLICTING). |
| [#363](https://github.com/rr-/szurubooru/issues/363) | Feature Request: "Verified" Users | Feature | Request for verified-artist badges on user accounts. No defect claimed; little relevance to a private instance with a few trusted users. |
| [#368](https://github.com/rr-/szurubooru/issues/368) | Feature Request: Respect selected safety ratings when showing related posts | Feature | Request that the safety filter also hide related posts. The safety selection is a search filter, not a content block; current behaviour is as designed. Evidence: Maintainer comment 2020-12-19; server/szurubooru/func/posts.py:serialize_relations returns all relations. |
| [#378](https://github.com/rr-/szurubooru/issues/378) | Query sort:random does not persist on post left/right | Watch | Confirmed: previous/next ignores sort tokens and steps by post ID within the filtered set. Default ID order works; a correct fix needs an ordering-aware neighbour query. Evidence: server/szurubooru/search/executor.py:get_around lines 39-65 (_prepare_db_query with use_sort=False, order_by(None), ordering by ID distance). |
| [#380](https://github.com/rr-/szurubooru/issues/380) | Feature request: Pool order and pool browsing implementation | Feature | Request for pool reordering UI, cover thumbnails, mass pooling and pool browsing from posts. Pool order is stored but there is no sort or navigation by it. Evidence: server/szurubooru/model/pool.py PoolPost.order; post_search_config.py has no pool-order sort token. |
| [#382](https://github.com/rr-/szurubooru/issues/382) | Feature Request: Mass Safety/Tag edit on upload | Feature | Request to apply common tags and safety to every file in an upload batch. The upload form has per-file safety only; referenced patches live in a third-party fork. Evidence: client/html/post_upload_row.tpl: per-row safety selector, no batch tag field. |
| [#389](https://github.com/rr-/szurubooru/issues/389) | Feature Request: Sync user settings | Feature | Request to sync client settings to the user account. Settings live in browser localStorage only; syncing would need server-side storage. Evidence: client/js/models/settings.js lines 33 and 42 (localStorage). |
| [#395](https://github.com/rr-/szurubooru/issues/395) | Is there a better way to iterate on development? | Support | Question about iterating on development without rebuilding images. Upstream later added a bind-mounted development compose file; the fork also has its own dev/ tool. Evidence: Upstream ee7e9ef2 (docker-compose.dev.yml, from PR #719). |
| [#406](https://github.com/rr-/szurubooru/issues/406) | Feature Request: XML Sitemap | Feature | Request for an XML sitemap for search engines. Of no use for a private instance behind an access proxy. |
| [#415](https://github.com/rr-/szurubooru/issues/415) | Broken markdown ATX-style headings and broken URL links | Watch | URL mangling of /user/ links was fixed upstream. A '#' heading on the very first line is still escaped by the tag-permalink workaround. Cosmetic. Evidence: Upstream d5a6609f removed URL rewriting; client/js/util/markdown.js:TagPermalinkFixWrapper line 57 (/^#/g without the m flag). |
| [#416](https://github.com/rr-/szurubooru/issues/416) | OpenGraph embeds | Feature | Request for OpenGraph link previews. Needs metadata served to crawlers, which the access proxy blocks; of little use for this private instance. Evidence: Issue discussion; upstream PR #421 (open) proposes a separate frontend server. |
| [#417](https://github.com/rr-/szurubooru/issues/417) | Preserve original filename | Feature | Request to keep the uploaded file's original name. Not stored today; would need a schema change. Loosely overlaps Phase 4 metadata import. |
| [#419](https://github.com/rr-/szurubooru/issues/419) | Need an escape sequence for spaces when used in named search tokens | Watch | Confirmed: queries are split on whitespace before escapes are parsed, so phrases with spaces cannot be searched; '\*' between words works around it. Low impact. Evidence: server/szurubooru/search/parser.py:Parser.parse line 75; search/configs/util.py:unescape line 28. Quoted-string commit 6590608b cited in thread is not in upstream master. |
| [#423](https://github.com/rr-/szurubooru/issues/423) | Cannot allow anons to post/score comments | Not applicable | Anonymous commenting was fixed upstream; anonymous comment scoring still fails. This instance grants no privileges to anonymous users, so neither path is reachable. Evidence: Upstream 079ad0d5; server/szurubooru/api/comment_api.py:set_comment_score line 96 passes the unsaved anonymous user to scores.set_score. |
| [#424](https://github.com/rr-/szurubooru/issues/424) | Cannot upload without reverse_search privileges | Not applicable | The web uploader always runs a reverse search first, so uploading needs posts:reverse_search. Defaults grant both to regular users; only configs granting upload below that rank are affected. Evidence: client/js/controllers/post_upload_controller.js:_uploadSinglePost; server/config.yaml.dist (posts:create:\* and posts:reverse_search both regular). |
| [#430](https://github.com/rr-/szurubooru/issues/430) | Privileges for safety | Feature | Request for per-safety-rating listing privileges. Not implemented; of little value where all users are trusted accounts. |
| [#431](https://github.com/rr-/szurubooru/issues/431) | Privilege posts:view doesn't work without posts:list | Not applicable | Confirmed: the post page also requests the neighbouring posts, which needs posts:list, so posts:view alone fails. This instance grants both privileges to the same rank. Evidence: client/js/controllers/post_main_controller.js constructor (Promise.all with PostList.getAround, line 20); server/szurubooru/api/post_api.py:get_posts_around line 279. |
| [#436](https://github.com/rr-/szurubooru/issues/436) | Feature request: Merge post suggested posts | Feature | Request to suggest candidate posts in the merge dialog. UI convenience; the maintainer prefers manual ID entry for a destructive action. Evidence: Issue discussion 2021-09-13. |
| [#437](https://github.com/rr-/szurubooru/issues/437) | Post relations are sorting automatically by number | Feature | Request for ordered post relations. Relations are an unordered set returned sorted by ID; ordering would need a schema change. Evidence: server/szurubooru/func/posts.py:serialize_relations line 262 (sorted by id). |
| [#447](https://github.com/rr-/szurubooru/issues/447) | Feature Request: Gif Autoplay | Feature | Request for animated GIF previews in post lists (autoplay or on hover) and adjustable thumbnail size. Thumbnails are static images. |
| [#449](https://github.com/rr-/szurubooru/issues/449) | "Could not fetch basic configuration from server" After restart. | Fixed at baseline | Slow /info, surfacing as 'could not fetch basic configuration', was traced to a synchronous disk-usage walk. Upstream moved it to a background thread returning a cached value. Evidence: Upstream 50d200e2 (2023-08-06); server/szurubooru/api/info_api.py:_get_disk_usage lines 14-22. |
| [#451](https://github.com/rr-/szurubooru/issues/451) | Set a permission for 'regular' users to delete their posts | Feature | Requests letting regular users delete their own posts. Deletion is a single posts:delete privilege (moderator by default) with no own/any distinction. Evidence: server/szurubooru/api/post_api.py:delete_post (lines 176-177); server/config.yaml.dist:112; earlier upstream discussion in #346. |
| [#452](https://github.com/rr-/szurubooru/issues/452) | Allow users to anonymize their posts after upload | Feature | Requests marking an existing post as anonymous. Anonymity can only be chosen at upload; post edits have no uploader field. Evidence: server/szurubooru/api/post_api.py:create_post (lines 57-61, 80) and update_post (lines 121-170, no uploader parameter). |
| [#453](https://github.com/rr-/szurubooru/issues/453) | Permit moderators to view what anonymous user uploaded a post | Feature | Requests that moderators can see who uploaded an anonymous post. Anonymous uploads store no user on the post or its snapshots, so nothing is retained to show. Evidence: server/szurubooru/api/post_api.py:create_post (lines 80, 93, 99 pass None as the user when anonymous=true). |
| [#457](https://github.com/rr-/szurubooru/issues/457) | Feature request: reverse search functionality in frontend | Feature | Requests a standalone reverse image search in the web client. The API endpoint exists; the client calls it only inside the upload flow. Evidence: server/szurubooru/api/post_api.py:get_posts_by_image (line 288); client/js/controllers/post_upload_controller.js:121-129. |
| [#466](https://github.com/rr-/szurubooru/issues/466) | How to only allow registered users to see certain posts? | Support | Answered: posts:view controls viewing for all posts; per-post restriction is not supported. This deployment already requires an account for every view. Evidence: server/config.yaml.dist:99-102; open upstream PR #714 (privilege for unsafe posts) partially covers the request. |
| [#470](https://github.com/rr-/szurubooru/issues/470) | Replacing post content does not change its dimensions | Watch | Confirmed: stored dimensions come from ffprobe without applying EXIF orientation, while the client rotates images via CSS, so EXIF-rotated photos display stretched. Rare for imported artwork. Evidence: server/szurubooru/func/images.py:Image.width/height (lines 38-44) and _reload_info (ffprobe); server/szurubooru/func/posts.py:update_post_content (line 651); client/css/post-content-control.styl:29; open PRs #614 (conflicting) and #499. |
| [#473](https://github.com/rr-/szurubooru/issues/473) | Internal server error when trying to register account | Support | Registration error on a fresh install, traced in discussion to data-directory permissions and the local environment. No code defect identified. Evidence: issue discussion. |
| [#481](https://github.com/rr-/szurubooru/issues/481) | Allow changing API's expected port number in Client Docker | Not applicable | Requests a configurable backend port for several instances sharing one network. A single server behind its own client container uses the fixed internal port. Evidence: client/nginx.conf.docker:23 (backend port 6666 fixed); client/docker-start.sh:4 (only BACKEND_HOST is substituted). |
| [#482](https://github.com/rr-/szurubooru/issues/482) | Add an optional manual review function? | Feature | Requests a review queue that hides regular users' uploads until an administrator approves them. No pending state exists; it would need a schema change. Evidence: server/szurubooru/model/post.py (no review or pending state on Post). |
| [#483](https://github.com/rr-/szurubooru/issues/483) | Blurry image downscaling in Chrome | Watch | Cosmetic: downscaled images look soft in Chrome. The baseline has no image-rendering rule for post images; behaviour is browser-dependent and unverified on current Chrome. Evidence: client/css/post-content-control.styl:28-29 (post img sets only image-orientation). |
| [#486](https://github.com/rr-/szurubooru/issues/486) | -source:\* does not work, or: some way to search for posts without sources | Proposed — P-2 | Confirmed: empty sources are stored as NULL and negated string filters use NOT ILIKE, which drops NULL rows, so -source:\* returns nothing and -source:x hides unsourced posts. Evidence: server/szurubooru/func/posts.py:update_post_source (line 442, 'source or None'); server/szurubooru/search/configs/util.py:create_str_filter (lines 142-152); open upstream PR #627 (2 lines, mergeable). |
| [#494](https://github.com/rr-/szurubooru/issues/494) | "password authentication failed for user "szuru"" when postgres password is too long | Watch | Length limit unverified. The database password is put into the connection URL without percent-encoding, so passwords with URL-reserved characters may fail. The running instance is unaffected. Evidence: server/szurubooru/config.py:36-42 (database URL built by string interpolation of POSTGRES_PASSWORD). |
| [#495](https://github.com/rr-/szurubooru/issues/495) | .MOV files are an 'unhandled file type' | Fixed at baseline | QuickTime (.mov) upload support was added after the report; the server detects the QuickTime signature as a video and the client accepts it. Evidence: 8a030153 (2022-08-05); server/szurubooru/func/mime.py:get_mime_type ('ftypqt ' -> video/quicktime) and is_video; client/js/views/post_upload_view.js:25,124. |
| [#498](https://github.com/rr-/szurubooru/issues/498) | Problems with imgbrd-grabber uploading script. 500 Internal Server Error. | Watch | Confirmed race: concurrent requests adding the same new tag both insert it; the loser fails with an unhandled IntegrityError (HTTP 500). No corruption; a retry succeeds. Evidence: server/szurubooru/func/tags.py:get_or_create_tags_by_names (lines 180-204); server/szurubooru/model/tag.py:68 (unique tag name); server/szurubooru/facade.py:153-160 (no SQLAlchemy IntegrityError handler). |
| [#501](https://github.com/rr-/szurubooru/issues/501) | Caching can bring up another member data | Not applicable | The report describes an "assessment form" that szurubooru does not have. The client clears its cache on login, logout and every write (`client/js/api.js`). |
| [#502](https://github.com/rr-/szurubooru/issues/502) | Make szurubooru autostart on fail | Support | Help request about restarting containers after reboot; solved by adding a restart policy. The example compose file still sets one only on the database service. Evidence: docker-compose.yml (server and client services have no restart policy; sql has 'restart: unless-stopped' at line 41). |
| [#508](https://github.com/rr-/szurubooru/issues/508) | Error: Can't walk dependency graph: Cannot find module | Support | Custom client build failed after local source edits; errors show missing generated files and a removed module. No defect in the baseline build shown. Evidence: client/build.js:126,240 (generates .templates.autogen.js and .config.autogen.json); client/js/util/touch.js present at baseline. |
| [#509](https://github.com/rr-/szurubooru/issues/509) | Deployment on portainer | Support | Portainer deployment help: config.yaml must be mounted, and the database directory was initialised with different credentials. Local configuration; no code defect. Evidence: docker-compose.yml (server mounts ./server/config.yaml); issue discussion. |
| [#523](https://github.com/rr-/szurubooru/issues/523) | Can't set up nginx reverse proxy with install instructions (ERR_CONNECTION_REFUSED) | Support | Reverse-proxy setup help; the container's internal nginx configuration was edited instead of configuring a host proxy. No code defect. Evidence: issue discussion. |
| [#524](https://github.com/rr-/szurubooru/issues/524) | how to change this block? | Support | Question on customising the top navigation; answered in discussion by editing the client navigation model and rebuilding. Evidence: client/js/models/top_navigation.js. |
| [#527](https://github.com/rr-/szurubooru/issues/527) | database system was interrupted | Support | PostgreSQL crash-recovery loop on the reporter's host; no logs and no szurubooru-side cause identified. |
| [#531](https://github.com/rr-/szurubooru/issues/531) | S3 Support | Feature | Requests S3 object storage. Media storage is local filesystem only. Evidence: server/szurubooru/func/files.py:save and related helpers (local data_dir only). |
| [#533](https://github.com/rr-/szurubooru/issues/533) | only edit tags on own post | Feature | Requests separate own/any privileges for editing post tags. Tag editing is one posts:edit:tags privilege with no ownership check. Evidence: server/szurubooru/api/post_api.py:update_post (line 137); server/config.yaml.dist:109. |
| [#535](https://github.com/rr-/szurubooru/issues/535) | Feature request: Mass interrelate posts | Feature | Requests a bulk action to relate a set of posts to each other. Relations are edited per post only. Evidence: server/szurubooru/func/posts.py:update_post_relations; issue discussion. |
| [#536](https://github.com/rr-/szurubooru/issues/536) | Disable _get_disk_usage or a better way of calculating disk usage | Fixed at baseline | Disk usage is now computed in a background thread and cached for 48 hours, so GET /info no longer blocks while the data directory is walked. Evidence: 50d200e2; server/szurubooru/api/info_api.py:_get_disk_usage (lines 14-22) and _compute_disk_usage (lines 25-38). |
| [#538](https://github.com/rr-/szurubooru/issues/538) | Fixing up pool name syntax | Feature | Proposes replacing pool aliases with a single name that allows spaces. Needs a schema migration and changes the pool API shape, against upstream client compatibility. Evidence: server/config.yaml.dist:53 (pool_name_regex disallows whitespace); server/szurubooru/model/pool.py:PoolName. |
| [#539](https://github.com/rr-/szurubooru/issues/539) | sqlalchemy.orm.exc.MultipleResultsFound while POST /posts | Proposed — P-1 | Confirmed: duplicate detection is check-then-insert with no unique constraint, so concurrent uploads of one file can create duplicate posts; later uploads and reverse searches of it return HTTP 500. Evidence: server/szurubooru/func/posts.py:update_post_content (lines 629-641, .one_or_none()) and search_by_image_exact (lines 923-929); server/szurubooru/model/post.py:219 (checksum not unique); migration 336a76ec1338; open PR #731 (tolerates duplicates only, conflicting). |
| [#541](https://github.com/rr-/szurubooru/issues/541) | Support for Flash swf files after flash having support removed from modern browsers | Feature | Flash posts are embedded with an object element that modern browsers no longer play; asks for an emulator such as Ruffle. Evidence: client/html/post_content.tpl (flash branch uses &lt;object>); open upstream PR #644. |
| [#542](https://github.com/rr-/szurubooru/issues/542) | Markdown parsing of post numbers like @42 breaks if using a different base directory | Watch | Confirmed for a non-root BASE_URL: markdown post, user and tag links are absolute paths that bypass the base href. Only affects deployments not served at '/'. Evidence: client/js/util/markdown.js:EntityPermalinkWrapper (lines 72-74) and SearchPermalinkWrapper (line 83); client/js/router.js:_onClick (lines 300-306). |
| [#545](https://github.com/rr-/szurubooru/issues/545) | Bulk delete feature introduced mobile-only bug | Fixed at baseline | The unguarded listener that stopped post lists loading is now wrapped in a null check; the bulk-delete editor is only rendered for users with posts:bulk-edit:delete. Evidence: d7d2a151; client/js/controllers/post_list_controller.js:47,56-62. |
| [#546](https://github.com/rr-/szurubooru/issues/546) | Feature: cache busting through a content hash | Feature | Requests content-hashed asset names so browsers fetch new client builds after an upgrade. The baseline serves fixed file names. Overlaps Phase 5. Evidence: client/html/index.htm:13-14,30-31 (app.min.css, vendor.min.css, vendor.min.js, app.min.js). |
| [#548](https://github.com/rr-/szurubooru/issues/548) | Internal Server Error | Support | Permission error creating the upload directory on a Windows Docker host with a custom data path; local configuration, not a code defect. Evidence: issue discussion; server/szurubooru/func/files.py:save (line 41). |
| [#549](https://github.com/rr-/szurubooru/issues/549) | [Error] Empty compound value on tag search | Watch | Client tag links escape only ':' and '.', so a tag containing ',' (or '\*' or a backslash) gives a failing or wrong search. Manual backslash escaping works. Evidence: client/js/util/uri.js:escapeTagName (lines 88-90); client/js/util/misc.js:escapeSearchTerm (lines 179-181); client/html/tag_summary.tpl:39; server/szurubooru/search/parser.py:15. |
| [#553](https://github.com/rr-/szurubooru/issues/553) | Completed Searches Cause Continued Max CPU Usage After Completion | Watch | Unverified, no reproduction. The server sets no statement timeout and uses SQLAlchemy's default pool (15 connections), below the reporter's 36 threads, which could explain errors under heavy queries. Evidence: server/szurubooru/db.py:10 (create_engine with defaults); server/docker-start.sh:8 (THREADS). |
| [#556](https://github.com/rr-/szurubooru/issues/556) | Feature Request: Implication tagging | Feature | Requests search-time (virtual) tag implications. Implications are added client-side while tagging and are not applied retroactively or in search. Evidence: client/js/controls/tag_input_control.js:198-210; server/szurubooru/func/posts.py:update_post_tags (line 698). |
| [#558](https://github.com/rr-/szurubooru/issues/558) | Feature Request: Subexpressions and arithmetic for searching | Feature | Requests parenthesised subexpressions in search queries. The parser splits on whitespace into flat terms with no grouping. Evidence: server/szurubooru/search/parser.py:Parser.parse (line 75). |
| [#561](https://github.com/rr-/szurubooru/issues/561) | Allow turning off the transparency grid | Feature | Requests a site-wide default for the transparency grid. It is a per-browser setting that defaults to on; there is no server option. Overlaps Phase 3. Evidence: client/js/models/settings.js:14 (transparencyGrid: true). |
| [#562](https://github.com/rr-/szurubooru/issues/562) | Allow reversing mobile swipe direction | Watch | Swipe left opens the previous post by design. The touch handler has no minimum distance or multi-touch check, so pinch or pan gestures can trigger navigation. Mobile only. Evidence: client/js/util/touch.js:handleTouchMove (lines 18-37) and handleTouchEnd; client/js/views/post_main_view.js:104-116 (swipe left calls showPreviousImage). |
| [#563](https://github.com/rr-/szurubooru/issues/563) | Internal Server Error | Support | Registration error on a new install, traced in the thread to ownership of the host data directory. No code defect shown. Evidence: Issue discussion (changing ownership of the mounted data directory resolved it). |
| [#565](https://github.com/rr-/szurubooru/issues/565) | Compilation of interesting szurubooru forks | Not applicable | Informational cross-post of upstream discussion #564 listing forks; no defect or change requested. Evidence: Issue text; rr-/szurubooru discussion #564. |
| [#568](https://github.com/rr-/szurubooru/issues/568) | Autogenerated Webms don't always loop properly in Firefox + CPU usage | Watch | Unverified Firefox loop failure on GIF-to-WebM conversions. The WebM is muxed to a pipe, so files may lack duration and cues. Conversion is off by default. Evidence: server/szurubooru/func/images.py:Image.to_webm (lines 124-171, output to '-'); server/config.yaml.dist:27-30 (convert.gif.to_webm: false). |
| [#569](https://github.com/rr-/szurubooru/issues/569) | Trying to figure out how to host szurubooru behind a base url | Support | Help hosting under a base URL; the thread resolves it with trailing slashes in the proxy location. BASE_URL and the proxy recipe are documented. Evidence: doc/INSTALL.md:135-159; client/docker-start.sh:6 (BASE_URL substitution). |
| [#571](https://github.com/rr-/szurubooru/issues/571) | Feature request: proper implementation of link previews | Feature | Requests Open Graph link previews. The baseline emits none; open PRs #441 and #422 attempt it. Previews need crawler access, which the access proxy blocks here. Evidence: client/html/index.htm (no og: meta tags); PR #441 (open, conflicting); PR #422 (open). |
| [#578](https://github.com/rr-/szurubooru/issues/578) | longer loading times when adding posts to pools | Watch | Saving pool membership fetches each affected pool and rewrites its full post list, so cost grows with pool size. Not a task at this instance's scale. Evidence: client/js/models/post.js:_savePoolPosts (lines 208-243); server/szurubooru/func/pools.py:update_pool_posts (lines 322-337). |
| [#582](https://github.com/rr-/szurubooru/issues/582) | All users listed to all logged in users | Support | User list visibility is governed by the users:list privilege (default regular); raising it hides the list. Configuration, not a defect. Evidence: server/config.yaml.dist:73 ('users:list': regular). |
| [#588](https://github.com/rr-/szurubooru/issues/588) | Activitypub, fediverse support | Feature | Requests ActivityPub federation. Not present at baseline, and federation conflicts with a private instance behind an access proxy. |
| [#592](https://github.com/rr-/szurubooru/issues/592) | [Feature Request] Invite Only | Feature | Requests invite links. The baseline supports closed registration via users:create:self, with administrators creating accounts, which this instance already uses. Evidence: server/config.yaml.dist:71-72 ('users:create:self', 'users:create:any'). |
| [#594](https://github.com/rr-/szurubooru/issues/594) | Timeout on pools API with lots of pools. | Watch | Pool listing sorts by a per-pool name subquery, and the model's pool_name.pool_id index was never created by any migration. Slow only with thousands of pools. Evidence: server/szurubooru/search/configs/pool_search_config.py:finalize_query (lines 32-33); server/szurubooru/model/pool.py:12-18 (index=True); migrations/versions/6a2f424ec9d2_create_pool_tables.py (no such index). |
| [#595](https://github.com/rr-/szurubooru/issues/595) | IQDB is http | Watch | Confirmed: the IQDB link still uses http://. Trivial fix, but IQDB and Google Lens cannot fetch media behind this instance's access proxy anyway. Evidence: client/html/post_readonly_sidebar.tpl:59. |
| [#596](https://github.com/rr-/szurubooru/issues/596) | What would be the best way to change the displayed names of the 'safety' values? | Support | Asks how to rename safety labels. They are client display strings; renaming server values would break API compatibility, as the thread notes. Evidence: client/html/post_edit_sidebar.tpl; issue discussion. |
| [#602](https://github.com/rr-/szurubooru/issues/602) | Feature request: Hiding posts. | Feature | Requests hiding selected posts or tags from lower ranks. No per-post visibility control exists at baseline. |
| [#603](https://github.com/rr-/szurubooru/issues/603) | Feature request: Tag blacklist. | Feature | Requests a per-user tag blacklist. Not at baseline; negated search terms are the workaround. Open PR #613 implements it but conflicts with the baseline. Evidence: client/js/models/settings.js:5-22 (no blacklist setting); PR #613 (open, conflicting). |
| [#604](https://github.com/rr-/szurubooru/issues/604) | Feature request: Edit history for each post/tag/pool/etc. | Feature | Requests per-item edit history. The snapshots API already filters by type and id; the client history page only lists everything. Evidence: server/szurubooru/search/configs/snapshot_search_config.py:28-41; client/js/controllers/snapshots_controller.js:34 (empty query). |
| [#606](https://github.com/rr-/szurubooru/issues/606) | Feature Request - NSFW Warning for Szurubooru | Feature | Requests an NSFW warning for visitors. Not at baseline; of little use to a private instance without anonymous access. |
| [#608](https://github.com/rr-/szurubooru/issues/608) | Tag-post counting and storage counter causes slow page loading times | Watch | Tag usage counts are a COUNT subquery on post_tag run for each serialized tag; slow at hundreds of thousands of posts. Disk usage is now computed in the background. Evidence: server/szurubooru/model/tag.py:114-121 (post_count); server/szurubooru/func/posts.py:257; server/szurubooru/api/info_api.py:14-38 (commit 50d200e2). |
| [#611](https://github.com/rr-/szurubooru/issues/611) | [Windows10] setting up nginx reverse proxy with basic_auth breaks the server | Support | HTTP Basic auth at a proxy collides with szurubooru's own use of the Authorization header. By design; the thread advises restricting privileges instead. Evidence: server/szurubooru/middleware/authenticator.py:_get_user (lines 28-63); client/js/api.js:410-418. |
| [#612](https://github.com/rr-/szurubooru/issues/612) | Upgrade to a newer postgres version | Proposed — P-3 | Upstream compose still pins PostgreSQL 11, end of life since November 2023, and this instance runs it in production. Upstream offers no upgrade path. Evidence: docker-compose.yml:40 and docker-compose.dev.yml:44 (postgres:11-alpine); docs/project/STATUS.md (current risks). |
| [#615](https://github.com/rr-/szurubooru/issues/615) | Instructions for setting up a production reverse proxy are wrong | Watch | The production proxy example sets X-Script-Name /szuru under location /. Neither the client nginx nor the server reads that header, so it is misleading but harmless. Evidence: doc/INSTALL.md:204; client/nginx.conf.docker (no X-Script-Name handling). |
| [#617](https://github.com/rr-/szurubooru/issues/617) | Concurrent post upload operations sometimes produce invalid thumbnails | Watch | Unverified. Thumbnails are written to paths keyed by post ID and ffmpeg uses unique temporary files; no shared state found. This instance uploads at low concurrency. Evidence: server/szurubooru/func/posts.py:_sync_post_content and generate_post_thumbnail (lines 680-695); server/szurubooru/func/util.py:create_temp_file (mkstemp). |
| [#619](https://github.com/rr-/szurubooru/issues/619) | Negated source filter excludes posts with no source | Proposed — P-2 | Confirmed: negated string filters use NOT, which drops NULL values, so -source: excludes posts with no source and -upload: excludes anonymous posts. Evidence: server/szurubooru/search/configs/util.py:create_str_filter (lines 141-155) and create_subquery_filter (lines 199-228); server/szurubooru/func/posts.py:442 (empty source stored as NULL). |
| [#620](https://github.com/rr-/szurubooru/issues/620) | "Wrong ownership" / "config.yaml should be a file not a directory" when "docker-compose up" inside a veracrypt container under windows 10 | Not applicable | PostgreSQL data directory ownership failure on a VeraCrypt volume under Docker on Windows. A host filesystem issue; this instance runs on a Linux host. Evidence: Issue log (data directory has wrong ownership; chmod not permitted). |
| [#621](https://github.com/rr-/szurubooru/issues/621) | Add SourceNAO to image reverse-search | Feature | Requests a SauceNAO reverse-search link. The baseline links IQDB, Danbooru (by MD5) and Google Lens; URL-based services cannot fetch media behind the access proxy. Evidence: client/html/post_readonly_sidebar.tpl:57-62. |
| [#622](https://github.com/rr-/szurubooru/issues/622) | Backend using deprecated .dockerenv-file to test if run in container | Fixed at baseline | `_running_inside_container` also accepts the `container` variable that podman sets (`server/szurubooru/config.py`). |
| [#623](https://github.com/rr-/szurubooru/issues/623) | "Post not found" for most images | Support | Posts counted but not found by ID or search on one instance. Lookup is a plain primary-key query; no application defect identified. Unverified. Evidence: server/szurubooru/func/posts.py:try_get_post_by_id (lines 368-373). |
| [#629](https://github.com/rr-/szurubooru/issues/629) | Multiple instances of szurubooru | Support | Asks how to run several instances; separate compose projects with distinct ports and data paths suffice. Evidence: docker-compose.yml (PORT, MOUNT_DATA and MOUNT_SQL variables). |
| [#631](https://github.com/rr-/szurubooru/issues/631) | Internal server error (newbie question) | Support | macOS install with a missing or unwritable data directory, resolved by creating the directories and fixing ownership. No code defect shown. Evidence: Issue discussion. |
| [#632](https://github.com/rr-/szurubooru/issues/632) | Can't build the server on debian 12 | Fixed at baseline | The failing source build of pillow-avif-plugin on Alpine 3.13 is gone; the baseline builds on Alpine 3.22 with pinned plugin versions. Evidence: server/Dockerfile:1 and 27-33; upstream commits da425afc and 6f6206ef. |
| [#633](https://github.com/rr-/szurubooru/issues/633) | Is there any way to set default browsing settings ? | Feature | Client setting defaults (dark theme, post flow) are hard-coded and stored per browser; there is no server-side default. Overlaps Phase 3 (theme). Evidence: client/js/models/settings.js:5-22. |
| [#639](https://github.com/rr-/szurubooru/issues/639) | Webhooks, forbidden? | Support | Webhooks POST szurubooru's own snapshot JSON without a User-Agent; Discord expects its own message format, so a relay is needed. Not a code defect. Evidence: server/szurubooru/func/net.py:_post_to_webhook (lines 94-110). |
| [#640](https://github.com/rr-/szurubooru/issues/640) | Docker-Compose Pull generating lots of permission errors | Support | docker-compose cannot reach the Docker socket (permission denied); a host Docker setup issue, not szurubooru. Evidence: Issue traceback; issue discussion. |
| [#648](https://github.com/rr-/szurubooru/issues/648) | After Login failure | Support | Logged-in users see Register only when they hold users:create:any, used to create accounts for others. Intended behaviour. Evidence: client/js/controllers/top_navigation_controller.js:_updateNavigationFromPrivileges (lines 56-66). |
| [#649](https://github.com/rr-/szurubooru/issues/649) | Registertoken Feature | Feature | Requests invite-code registration, as in #592. Not at baseline; this instance disables self-registration instead. |
| [#652](https://github.com/rr-/szurubooru/issues/652) | Feature request: SSO support | Feature | Requests single sign-on with local accounts disabled. Not at baseline. |
| [#653](https://github.com/rr-/szurubooru/issues/653) | Feature request: Abstract tags/aliases | Feature | Requests one alias shared by several tags. Tag names are unique at baseline, so this needs a schema change. Evidence: server/szurubooru/model/tag.py:68 (unique tag name). |
| [#662](https://github.com/rr-/szurubooru/issues/662) | Allow configuring PIL image size limit | Watch | Confirmed: Pillow's DecompressionBombError is not caught, so images above about 179 megapixels fail upload or reverse search with HTTP 500. Rare here. Evidence: server/szurubooru/func/image_hash.py:_preprocess_image (lines 45-52, catches only IOError/ValueError); server/szurubooru/func/posts.py:generate_post_signature (549-564); server/szurubooru/api/post_api.py:294-297. |
| [#664](https://github.com/rr-/szurubooru/issues/664) | Mass Implication Tagging? | Feature | Requests bulk application of tag implications. The server never expands implications; only the web client's tag input adds them, so API uploads and bulk tagging skip them. Evidence: server/szurubooru/func/posts.py:update_post_tags (lines 698-704); client/js/controls/tag_input_control.js:205-212. |
| [#672](https://github.com/rr-/szurubooru/issues/672) | How do i fix Thumbnails? | Feature | Thumbnails are scaled, not cropped, but list tiles display them with background-size: cover. Requests an option to show the whole image. Evidence: server/szurubooru/func/images.py:resize_fill (lines 49-51); client/css/core-general.styl:283-288. |
| [#674](https://github.com/rr-/szurubooru/issues/674) | Remove or fix referer header for file downloader | Fix in fork — NEKO-002 (T-007) | Confirmed: URL downloads send a Referer equal to the target URL, which some hosts answer with HTML instead of the file. Per-source request headers belong in the resolver design. Evidence: server/szurubooru/func/net.py:download (line 36). |
| [#675](https://github.com/rr-/szurubooru/issues/675) | On raspberry pi 4b bookworm, error at building | Support | Build failed because the Alpine package index could not be fetched (temporary network error) on the build host. Not a code defect; the baseline uses Alpine 3.22. Evidence: Issue build log; server/Dockerfile:1. |
| [#682](https://github.com/rr-/szurubooru/issues/682) | Can't create tags anonymously | Fixed at baseline | Anonymous edits that created tags crashed webhook serialization on a nameless user. Snapshots now treat nameless users as anonymous, and avatar URLs no longer assert a name. Evidence: upstream commits df4daa0d (server/szurubooru/func/snapshots.py:_create) and 3a21d506 (server/szurubooru/func/users.py:get_avatar_url, lines 43-57). |
| [#683](https://github.com/rr-/szurubooru/issues/683) | Support .psd files | Feature | Request to accept layered PSD files. The baseline has no PSD MIME type or renderer; would add a heavy dependency (psd-tools). Evidence: server/szurubooru/func/mime.py (no image/vnd.adobe.photoshop type). |
| [#685](https://github.com/rr-/szurubooru/issues/685) | Moderate Uploads to Combat Spam | Feature | Request for an upload moderation queue against spam; marked duplicate of #482. Low value here: self-registration is disabled and users are trusted. Evidence: Issue discussion (duplicate of #482). |
| [#690](https://github.com/rr-/szurubooru/issues/690) | question: how to migrate booru from one ARM64 device to another? | Support | Question about moving an instance between hosts; answered in the thread (copy the data and database volumes). No defect claimed. Evidence: Issue discussion; doc/example.env (MOUNT_DATA, MOUNT_SQL). |
| [#692](https://github.com/rr-/szurubooru/issues/692) | Display the pools a post is in on the post page | Feature | Request to list a post's pools on the post page. The baseline shows pools only in the edit sidebar; open PR #650 proposes pool navigation. Evidence: client/html/post_edit_sidebar.tpl:77 (only pool section); upstream PR #650. |
| [#697](https://github.com/rr-/szurubooru/issues/697) | Bulk tagging uploaded images - how to do it? | Support | Question on bulk tagging; the post list's mass-tag mode and external API tools cover it. Select-all is requested separately in #753. Evidence: client/js/controllers/post_list_controller.js:45 (posts:bulk-edit:tags). |
| [#702](https://github.com/rr-/szurubooru/issues/702) | Auto Tagging ( WD-Tagger ) | Feature | Request for automatic ML tagging (WD tagger). Not in the baseline; open PR #775 proposes it. Only loosely related to Phase 4 metadata import. Evidence: Upstream PR #775; issue discussion. |
| [#703](https://github.com/rr-/szurubooru/issues/703) | Need a way to restore deleted posts | Feature | Request for an admin tool to restore deleted posts from files kept by the keep-files option. No such command in szuru-admin at baseline. Evidence: server/szuru-admin:main (commands: change-password, check-all-audio, reset-filenames, regenerate-thumbnails). |
| [#706](https://github.com/rr-/szurubooru/issues/706) | Internal Server Errors when adding more than 190 tag names to a single tag | Fixed at baseline | RecursionError came from a chained OR in update_tag_names under SQLAlchemy 1.3. The baseline's SQLAlchemy 2.0 flattens it; 5,000 names compiled cleanly. Not re-tested end to end. Evidence: server/szurubooru/func/tags.py:update_tag_names lines 334-339; 6f6206ef (Alpine 3.13 to 3.22, SQLAlchemy &lt;1.4 to >=2.0). |
| [#708](https://github.com/rr-/szurubooru/issues/708) | `-special:disliked` only shows liked posts | Watch | Confirmed: negated liked/disliked filters negate a row condition after an inner join on votes, so unvoted posts are excluded and others' votes leak in. Narrow search feature; not a task. Evidence: server/szurubooru/search/configs/post_search_config.py:_create_score_filter lines 54-80. |
| [#712](https://github.com/rr-/szurubooru/issues/712) | Should the doc/install.sh script be removed? | Not applicable | An upstream maintenance question about its own install script; no defect, and nothing in the fork depends on `doc/install.sh`. Evidence: doc/install.sh. |
| [#713](https://github.com/rr-/szurubooru/issues/713) | Question: Is there any way to prevent regular users from seeing posts based on safety category/tags? | Support | Question whether regular users can be kept from seeing posts by safety rating or tag. Baseline has no such privilege; open PRs #714 and #613 propose one. Evidence: server/config.yaml.dist privileges (no per-safety view privilege); upstream PRs #714, #613. |
| [#721](https://github.com/rr-/szurubooru/issues/721) | cant upload file permission denied | Support | Bind-mounted data directory not writable by the container user (UID 1000); fix is host directory ownership. No code defect. Evidence: server/Dockerfile lines 68-83 (app user PUID 1000, USER app). |
| [#736](https://github.com/rr-/szurubooru/issues/736) | MFA options? | Feature | Request for multi-factor login. Upstream notes non-expiring API tokens bypass login. Here the authenticating access proxy already gates all access. Evidence: Issue discussion. |
| [#737](https://github.com/rr-/szurubooru/issues/737) | Multiple featured posts? | Feature | Request for several featured posts rotating on the homepage. Overlaps Phase 3 (new homepage). |
| [#739](https://github.com/rr-/szurubooru/issues/739) | Fresh install "Error: Specify one application only" / "Could not fetch basic configuration from server" | Support | Local compose changes (added env_file) put the client's PORT value into the server container; the image defaults PORT=6666 and THREADS=4. Configuration problem. Evidence: server/Dockerfile lines 86-91; server/docker-start.sh; docker-compose.yml (no env_file). |
| [#742](https://github.com/rr-/szurubooru/issues/742) | Can't upload AV1 image | Fixed at baseline | The crash was in the old heif-image-plugin. The baseline replaced it with pillow-heif plus pillow-avif-plugin. Evidence: 6f6206ef; server/szurubooru/func/image_hash.py lines 7-17; server/requirements.txt. |
| [#749](https://github.com/rr-/szurubooru/issues/749) | [help] Any Way to Mass Delete Griefing Protected Files? | Feature | Request for a szuru-admin command to delete media files left behind by deleted posts. No such command at baseline. Evidence: server/szuru-admin:main. |
| [#750](https://github.com/rr-/szurubooru/issues/750) | Feature Requests | Feature | Bundle of requests: moderation and admin dashboards, user/IP bans, and a szuru-admin command to change user rank. None exist at baseline. Evidence: server/szuru-admin:main (no rank command). |
| [#752](https://github.com/rr-/szurubooru/issues/752) | markdown formatting issue | Feature | Request to re-allow HTML in comments. Upstream deliberately escapes HTML in Markdown because it was used to deface pages. Evidence: bc7a4cf8 (client/js/util/markdown.js); issue discussion. |
| [#753](https://github.com/rr-/szurubooru/issues/753) | Feature Request: Mass Tag - Select all images on current page in Posts. | Feature | Request for a select-all-on-page button in mass-tag mode. |
| [#754](https://github.com/rr-/szurubooru/issues/754) | Docker Compose v2 | Not applicable | Affects only upstream's install script and a comment in its development compose file; no runtime code. Evidence: doc/install.sh lines 28, 145-154; docker-compose.dev.yml:4. |
| [#755](https://github.com/rr-/szurubooru/issues/755) | Feature Request: Custom "Search on" options | Feature | Request to configure the external reverse-search links shown on post pages. |
| [#758](https://github.com/rr-/szurubooru/issues/758) | Add the possibility to specify the secret through environment variables | Feature | Request to supply the server secret (and SMTP settings) via environment variables. Only database settings come from the environment at baseline. Relevant to Phase 5 deployment. Evidence: server/szurubooru/config.py:_container_config. |
| [#764](https://github.com/rr-/szurubooru/issues/764) | Way too easy to misclick the thumbnail and loose mass operation progress | Feature | Request to stop thumbnail clicks from leaving the page during mass operations. Open PR #729 includes a change for it. Evidence: Upstream PR #729. |
| [#766](https://github.com/rr-/szurubooru/issues/766) | Tag colours when in dark/light mode | Feature | Request to adapt tag-category colours to dark mode. Overlaps Phase 3 (theme). Evidence: client/js/models/settings.js:20 (darkTheme). |
| [#767](https://github.com/rr-/szurubooru/issues/767) | Setting config option for default sort method? | Feature | Request for a configurable default post sort. The baseline hard-codes newest ID first. Evidence: server/szurubooru/search/configs/post_search_config.py:211. |
| [#768](https://github.com/rr-/szurubooru/issues/768) | Add search history | Feature | Request for per-user search history. |
| [#776](https://github.com/rr-/szurubooru/issues/776) | [Feature] When mass deleting, clicking anywhere in the picture selects the post instead of going into it | Feature | Request that clicking a thumbnail in mass-delete mode selects it instead of opening the post. Same problem as #764. |
| [#782](https://github.com/rr-/szurubooru/issues/782) | OpenAPI Specification | Feature | Request for an OpenAPI specification alongside doc/API.md. |
| [#783](https://github.com/rr-/szurubooru/issues/783) | Improvement/Optimization: Tag.post_count subquery does full heap scans of post_tag; a covering index gives 7.5× on large instances | Watch | Plausible: Tag.post_count is a per-tag correlated count, and post_tag's tag index lacks post_id. Gains shown on 500k posts; needs a migration; small instance. Evidence: server/szurubooru/model/tag.py:114-121; migrations/versions/49ab4e1139ef_create_indexes.py:33. |
| [#784](https://github.com/rr-/szurubooru/issues/784) | [Bug] Error while mass deleting posts which are related to each other | Watch | Confirmed: mass delete sends all deletes at once, and related posts share post_relation rows, so transactions can deadlock. PostgreSQL rolls one back; retrying works. Evidence: client/js/controllers/post_list_controller.js:_evtDeleteSelectedPosts lines 126-128 (Promise.all); server/szurubooru/model/post.py:236-243. |
| [#785](https://github.com/rr-/szurubooru/issues/785) | Missing Images on One Particular Device | Support | One browser lists fewer posts. Likely the per-browser safety filters (stored in localStorage) differ, as a commenter suggests. Unverified; no defect shown. Evidence: client/js/models/settings.js lines 6-9, 33 (listPosts safety defaults in localStorage). |
| [#786](https://github.com/rr-/szurubooru/issues/786) | Adjustable thumbnail size for the post list | Feature | Proposal for an adjustable thumbnail size setting in the post list, client only. May overlap Phase 3 (theme). |
| [#787](https://github.com/rr-/szurubooru/issues/787) | Square cell option for the post list (post flow off) | Feature | Proposal for square-cell layout options in the post list, client only. May overlap Phase 3 (theme). |
| [#792](https://github.com/rr-/szurubooru/issues/792) | SSRF via contentUrl on file upload, any self-registered account | Fix in fork — NEKO-002 (T-008) | `net.download` applies no scheme, destination or redirect check (ARCHITECTURE §6); an uploader can also read the response back (`SECURITY.md`). |

### Pull requests

| Upstream | Title | Disposition | Evidence and reason |
|---|---|---|---|
| [PR #245](https://github.com/rr-/szurubooru/pull/245) | Button to randomize search results | Feature | Adds a reshuffle button and bypasses client and server caching for sort:random queries. The author marked it on hold and notes that it breaks bulk editors. Conflicts with baseline; 21+/1-. Evidence: server/szurubooru/search/executor.py:Executor.execute (l.95) caches results per query, so repeated sort:random returns the same order; PR body. |
| [PR #247](https://github.com/rr-/szurubooru/pull/247) | Ability to set tag categories for new tags | Feature | Lets the tag input accept category:name to set a new tag's category. Any tag containing a colon would be misparsed as a category. Unfinished (TODOs open); conflicts; 62+/12-. Evidence: server/config.yaml.dist:50 tag_name_regex ^\S+$ allows colons in tag names; PR diff tag_input_control.js:addTagByText splits on ':'. |
| [PR #335](https://github.com/rr-/szurubooru/pull/335) | Add optional reCAPTCHA for registration | Feature | Optional reCAPTCHA on self-registration. Of no use here: self-registration is disabled. The PR also loads Google's script on every page, even when disabled. Merge state unknown; 73+/8-. Evidence: Deployment privilege users:create:self = nobody; PR diff client/html/index.htm adds an unconditional google.com/recaptcha script tag. |
| [PR #375](https://github.com/rr-/szurubooru/pull/375) | client/posts: add post description | Feature | Adds a Markdown post description. Needs a migration; its down_revision adcd63ff76a2 would create a second Alembic head against baseline. Draft; conflicts; 90+/1-. Evidence: PR migration 58bba7e0c554 down_revision adcd63ff76a2; baseline head 5b5c940b4e78 also descends from adcd63ff76a2. |
| [PR #403](https://github.com/rr-/szurubooru/pull/403) | Improve pool navigation/browsing | Feature | Pool navigation: sort:pool, pool-aware previous/next, grid pool list, per-post pool navigator. Large (800+/170-), adds alembic_utils and a PL/pgSQL function migration; changes requested; conflicts. Evidence: PR migration f0b8a4298dc7 (down_revision adcd63ff76a2, would branch from baseline head 5b5c940b4e78); baseline post_search_config.py has a pool: filter but no sort:pool. |
| [PR #421](https://github.com/rr-/szurubooru/pull/421) | Implement OpenGraph embeds | Feature | OpenGraph link previews via an extra Python server in the client container. Of no use here: crawlers cannot pass the access proxy. Draft; mergeable; 187+/4-. Evidence: PR diff adds client/server.py and relaxes the Accept check in server/szurubooru/rest/app.py:application; one of three alternatives (#422, #441). |
| [PR #422](https://github.com/rr-/szurubooru/pull/422) | Nginx / Lua based approach to Open Graph tags | Feature | OpenGraph link previews generated by Lua in nginx (switches to OpenResty). Of no use here: crawlers cannot pass the access proxy. Draft with open TODOs including HTML escaping; 181+/5-. Evidence: PR diff adds client/metatags.lua and changes client/Dockerfile base image; PR body lists unresolved XSS-escaping TODO. |
| [PR #441](https://github.com/rr-/szurubooru/pull/441) | Implement server-generated Open Graph tags | Feature | Server-generated HTML with OpenGraph tags, proxied by nginx with caching. Of no use behind the access proxy. Large (781+/256-), unfinished (password-reset rework open); conflicts. Evidence: PR diff adds server/szurubooru/api/opengraph_api.py and rewrites password_reset_api.start_password_reset URL building; maintainer TODO list in PR comments. |
| [PR #442](https://github.com/rr-/szurubooru/pull/442) | add support to flv by flv.js | Feature | Accepts FLV uploads and plays them with the flv.js library. Changes requested (tests, sidebar mime list) were never addressed; conflicts; 29+/4-. Evidence: server/szurubooru/func/mime.py:get_mime_type has no FLV detection at baseline; maintainer review on PR. |
| [PR #499](https://github.com/rr-/szurubooru/pull/499) | EXIF support | Watch | Server ignores EXIF orientation: post size comes from ffprobe's stored dimensions, so rotated photos can display distorted; thumbnail rotation unverified. PR is a large draft (556+/251-) with a migration. Evidence: server/szurubooru/func/images.py:Image.width/height (l.36-42) read ffprobe stream size; client only sets image-orientation: from-image (client/css/post-content-control.styl:29, deffe91f); upstream #311, #470. |
| [PR #534](https://github.com/rr-/szurubooru/pull/534) | Default upload tags and anonymous uploads | Feature | Upload page: tags applied to every file in a batch and an upload-all-anonymously option. Client only; mergeable; 84+/28-. Superseded by #552. Evidence: PR diff limited to client/html/post_upload.tpl, client/js/views/post_upload_view.js, client/css/post-upload.styl. |
| [PR #537](https://github.com/rr-/szurubooru/pull/537) | Poolpost nearby implementation | Feature | Pool navigator on the post page (first, previous, next, last per pool) via a new pools-nearby endpoint. No migration. Draft, reported slow at pool edges; conflicts; 373+/4-. Evidence: Baseline has only /post/{id}/around (server/szurubooru/api/post_api.py:get_posts_around, l.275); PR comments report slowness and an undefined Stylus variable. |
| [PR #552](https://github.com/rr-/szurubooru/pull/552) | Default upload tags and anonymous uploads (improved) | Feature | Improved version of #534 (common tags via tag input, collapsible options). Comments report the anonymous checkbox misbehaving. Also changes server Dockerfile pins; conflicts; 111+/47-. Evidence: PR comments (anonymous box wrongly checked on duplicates; per-file anonymous checkbox ineffective); PR diff server/Dockerfile, server/requirements.txt. |
| [PR #577](https://github.com/rr-/szurubooru/pull/577) | Add the ability to ban posts | Feature | Bans file checksums so banned content cannot be re-uploaded, with list and unban pages. Needs a new table migration; mergeable; 758+/2-. Evidence: PR migration cc2956cb8ee7 (down_revision adcd63ff76a2, would branch from baseline head 5b5c940b4e78); check added in func/posts.py:update_post_content. |
| [PR #580](https://github.com/rr-/szurubooru/pull/580) | security: fix secret leak | Watch | Confirmed: media file names are an HMAC of the post ID with the server secret, which also prefixes passwords before hashing (ARCHITECTURE §4). The PR changes every media URL, has no migration, and removes `get_post_security_hash`, which `szuru-admin --reset-filenames` and migration `02ef5f73f4ab` still call. Impact depends on secret strength (`SECURITY.md`). |
| [PR #584](https://github.com/rr-/szurubooru/pull/584) | Allow to change backend port for the client. | Not applicable | Makes the backend port configurable for hosts that forbid ports up to 9000. In the upstream images the port is internal to the container network. As written, nginx breaks if BACKEND_PORT is unset. Evidence: client/nginx.conf.docker:23 upstream server \_\_BACKEND\_\_:6666; PR diff client/docker-start.sh substitutes ${BACKEND_PORT} with no default. |
| [PR #591](https://github.com/rr-/szurubooru/pull/591) | Added suggests/implies named tokens for tag search | Feature | Adds implies:, implied-by:, suggests:, suggested-by: tokens to tag search. Read-only queries, unit-tested, no migration; mergeable; 209+/0-. Evidence: server/szurubooru/search/configs/tag_search_config.py has no relation tokens at baseline; PR adds create_nested_filter in search/configs/util.py with tests. |
| [PR #593](https://github.com/rr-/szurubooru/pull/593) | Add ability to configure allowed file types | Feature | Config list of allowed upload MIME types. Its default list omits WebP, BMP and QuickTime, which baseline accepts, so adoption as-is would reject those uploads. Mergeable; 116+/36-. Evidence: server/szurubooru/func/mime.py:is_image/is_video accept image/webp, image/bmp, video/quicktime; PR config.yaml.dist allowed_mime_types omits them. |
| [PR #598](https://github.com/rr-/szurubooru/pull/598) | make iqdb https replace google images with saucenao | Watch | IQDB reverse-search link is still plain HTTP at baseline; the Google link was already fixed by 61b9f81e. These services cannot fetch media behind the access proxy anyway. Conflicts; 2+/2-. Evidence: client/html/post_readonly_sidebar.tpl:59 (http://iqdb.org); Google link replaced by lens.google.com in 61b9f81e (2024-11-16). |
| [PR #610](https://github.com/rr-/szurubooru/pull/610) | build(deps-dev): bump browserify-sign from 4.0.4 to 4.2.2 in /client | Not applicable | Dependabot bump of browserify-sign 4.0.4 to 4.2.2 (signature check fix). Build-time transitive dependency only; client code never loads it. Lockfile only; mergeable. Evidence: client/package-lock.json:1416 browserify-sign 4.0.4 dev:true (via browserify's crypto-browserify); no client/js code requires crypto. |
| [PR #613](https://github.com/rr-/szurubooru/pull/613) | Add tag blocklist for registered and anonymous users | Feature | Per-user tag blocklist hiding posts from search, with configurable defaults including for anonymous users. Needs a new table migration; conflicts; 446+/11-; testers report a privilege bug. Evidence: PR migration 9ba5e3a6ee7c (down_revision adcd63ff76a2, would branch from baseline head 5b5c940b4e78); PR comments report users:edit:self:blocklist blocking avatar and email edits; upstream #317. |
| [PR #614](https://github.com/rr-/szurubooru/pull/614) | Respect EXIF orientation | Watch | Baseline ignores EXIF orientation: canvas size comes from raw ffprobe stream dimensions and signatures skip transposition. Draft, conflicting PR swaps ffprobe for exiftool and lacks a migration. Evidence: server/szurubooru/func/images.py:Image.width/height lines 37-43 (ffprobe streams[0]); func/image_hash.py:_preprocess_image line 47 (no exif_transpose); PR draft, CONFLICTING, +155/-36. |
| [PR #627](https://github.com/rr-/szurubooru/pull/627) | server: make negated string filters include null values | Proposed — P-2 | Negated string filters drop rows whose column is NULL, so `-source:x` hides every post without a source. Two-line mergeable PR makes the match NULL-safe; no migration. Evidence: server/szurubooru/search/configs/util.py:apply_str_criterion_to_column lines 127-131 and create_str_filter line 153 (~expr over NULL); func/posts.py:update_post_source line 442 stores empty source as NULL; upstream issues #619, #486. |
| [PR #638](https://github.com/rr-/szurubooru/pull/638) | Adding option to disable the _get_disk_usage | Fixed at baseline | The slow info endpoint caused by a synchronous disk-usage walk is fixed: baseline computes disk usage in a background thread with a 48-hour cache. PR targets the old code. Evidence: server/szurubooru/api/info_api.py:_get_disk_usage lines 14-22 (background thread); upstream commit 50d200e2; PR CONFLICTING. |
| [PR #643](https://github.com/rr-/szurubooru/pull/643) | Social embeds with oEmbed and Open Graph | Feature | Adds server-rendered oEmbed/Open Graph tags for post links. No use behind the access proxy, which keeps link-preview crawlers out; also relaxes the API Accept-header check. Evidence: PR diff: new server/szurubooru/api/embed_api.py, rest/app.py Accept handling and custom HTML responses, shared client volume in docker-compose.yml; MERGEABLE, +138/-1. |
| [PR #644](https://github.com/rr-/szurubooru/pull/644) | Flash support in modern browsers | Feature | Adds Ruffle-based Flash playback and SWF thumbnails. Loads Ruffle from a third-party CDN on every page and compiles a nightly Rust toolchain in the server image. Evidence: PR diff: client/html/index.htm (unpkg.com script tag), server/Dockerfile (ruffle exporter build), func/images.py:swf_to_png; review CHANGES_REQUESTED; +51/-8. |
| [PR #645](https://github.com/rr-/szurubooru/pull/645) | Improve client image resize | Watch | Cosmetic fixes to post-view image resizing and button layout; no functional defect. Swaps an npm dependency and touches post-view styles that Phase 3 theme work will revisit. Evidence: PR diff: client/js/views/post_main_view.js viewport calculation (baseline lines 31-46), client/css/post-main-view.styl, ios-inner-height replaced by @formfunfunction/inner-height; MERGEABLE, +71/-46. |
| [PR #646](https://github.com/rr-/szurubooru/pull/646) | Thumbnail rework | Feature | Thumbnail rework (mozjpeg, separate video preroll thumbnails). Removes the hasCustomThumbnail API field, renames thumbnail files and requires regenerating all thumbnails; conflicting, 26 files. Evidence: PR diff: func/posts.py serializers (hasCustomThumbnail replaced by customThumbnailUrl), get_post_thumbnail_path sample_ prefix, server/Dockerfile mozjpeg build; upstream maintainer comment 2025-09-22 asks to decouple the rename. |
| [PR #650](https://github.com/rr-/szurubooru/pull/650) | Address comments from PR #403 Improve pool navigation/browsing | Feature | Pool navigation, sort:pool and a pool grid view. Large and conflicting, superseded by #732 per its discussion; also bundles unrelated Dockerfile and CI changes. Evidence: PR discussion (author points to #732); 38 files, +693/-202, CONFLICTING; baseline has no sort:pool (server/szurubooru/search/configs/post_search_config.py). |
| [PR #663](https://github.com/rr-/szurubooru/pull/663) | Make notes scale from the center when using the mouse | Feature | Makes shift-drag note scaling scale about the note centre, matching keyboard scaling. Small, client-only, mergeable UX change. Evidence: PR diff: client/js/controls/post_notes_overlay_control.js ScalingNoteState; MERGEABLE, +19/-14. |
| [PR #681](https://github.com/rr-/szurubooru/pull/681) | Docker development setup with remote debugging | Feature | Docker development setup with live reload and remote Python debugging. Does not affect the deployment; the fork already has its own dev/ tool. Evidence: PR diff: docker-compose.dev.yml, server/Dockerfile development stage, server/szurubooru/facade.py debugpy listener; CONFLICTING, +131/-6. |
| [PR #686](https://github.com/rr-/szurubooru/pull/686) | server/requirements.txt: update heif-image-plugin to reflect Dockerfile | Fixed at baseline | heif-image-plugin is no longer used: upstream replaced pyheif and heif-image-plugin with pillow-heif, so the outdated pin no longer exists. Evidence: upstream commit 6f6206ef; server/requirements.txt at baseline lists pillow-heif>=1.3.0 and no heif-image-plugin. |
| [PR #694](https://github.com/rr-/szurubooru/pull/694) | Added the possiblility for mass-deletion of posts via CLI | Feature | Adds a szuru-admin command to delete posts by ID or ID range. Small and mergeable; author reports stale listings after use. Evidence: PR diff: server/szuru-admin delete_posts; MERGEABLE, +53/-1. |
| [PR #711](https://github.com/rr-/szurubooru/pull/711) | client+server/docker: add .psd support | Feature | Adds PSD uploads via psd-tools. Pins Alpine 3.16 and SQLAlchemy 1.3, incompatible with the baseline's Alpine 3.22 and SQLAlchemy 2; also replaces logo and favicon images. Evidence: PR diff: server/Dockerfile, server/requirements.txt (SQLAlchemy==1.3.21), client/img/\*.png; baseline server/requirements.txt SQLAlchemy>=2.0.0; CONFLICTING. |
| [PR #714](https://github.com/rr-/szurubooru/pull/714) | Privelege to list & view unsafe posts | Feature | Adds privileges to hide unsafe posts from search and single-post view. Not needed here: all accounts are trusted, and thumbnails and media stay reachable regardless. Evidence: PR diff: api/post_api.py get_post, search/configs/post_search_config.py finalize_query, search/executor.py cache key; MERGEABLE, +109/-11; upstream issue #430. |
| [PR #715](https://github.com/rr-/szurubooru/pull/715) | Use uv as python package manager | Feature | Draft proposal to manage server Python dependencies with uv and a lockfile. Unfinished (tests failing, ARM untested) and conflicting; background for Phase 5 image builds. Evidence: PR body to-do list; server/pyproject.toml, server/uv.lock; draft, CONFLICTING, +809/-92. |
| [PR #717](https://github.com/rr-/szurubooru/pull/717) | deps: pin heif-image-plugin to version 0.5.1 | Fixed at baseline | The heif-image-plugin pin is moot: upstream replaced it with pillow-heif and updated pillow-avif-plugin. Evidence: upstream commits 6f6206ef and c9e50e52; server/Dockerfile lines 27-33 at baseline install pillow-heif and pillow-avif-plugin>=1.4.6. |
| [PR #724](https://github.com/rr-/szurubooru/pull/724) | client/posts: check reverse search permissions | Not applicable | Client always reverse-searches before uploading, so uploads fail for users lacking that privilege. Here both privileges require a regular account, so the condition cannot arise. Evidence: client/js/controllers/post_upload_controller.js:_uploadSinglePost lines 121-125; server/config.yaml.dist lines 97-100 (posts:create:\* and posts:reverse_search regular); upstream issue #424. |
| [PR #727](https://github.com/rr-/szurubooru/pull/727) | server/net: add support for gallery-dl | Feature | Adds gallery-dl as a URL resolver ahead of yt-dlp. Overlaps Phase 1 (T-007 resolver design) and Phase 4 resolvers; draft, conflicting, author plans a rework. Evidence: PR diff: server/szurubooru/func/net.py:_get_gallery_dl_content_url; draft, CONFLICTING, +46/-21; author comment 2025-09-22. |
| [PR #729](https://github.com/rr-/szurubooru/pull/729) | Misc fixes | Watch | Bundle of about 40 independent client and server tweaks. Mixes small fixes with behaviour changes (automatic tagme flag, loop-flag defaults), so not carryable whole; cherry-pick candidates at sync. Evidence: PR commit list; diff of func/posts.py get_default_flags and update_post_flags; baseline api/post_api.py:_get_post_id line 24 catches only TypeError; MERGEABLE, 47 files, +303/-318. |
| [PR #731](https://github.com/rr-/szurubooru/pull/731) | server/posts: reorder content upload code, tolerate duplicate checksums | Watch | Duplicate checksums make upload and exact reverse search fail with HTTP 500 via one_or_none. Duplicates need concurrent uploads of one file (unverified here); PR tolerates rather than prevents them. Evidence: server/szurubooru/func/posts.py:update_post_content line 635 and search_by_image_exact line 928 (.one_or_none()); no unique constraint on model/post.py checksum line 219; upstream issue #539; PR CONFLICTING, +13/-10. |
| [PR #732](https://github.com/rr-/szurubooru/pull/732) | Pool navigation & listing improvements | Feature | Pool navigation, sort:pool and stacked pool thumbnails, with a new pools-nearby endpoint. Draft and conflicting; users reported regressions in pool editing and content replacement. Evidence: PR diff: doc/API.md (GET /post/&lt;id>/pools-nearby), func/pools.py postsMicro serializer; PR comments 2025-07-17; draft, CONFLICTING, +687/-332. |
| [PR #756](https://github.com/rr-/szurubooru/pull/756) | Don't load already uploaded files into memory | Watch | Large uploads are held in memory several times and copied to temp files for ffmpeg. PR is a partial fix; the reviewer asked for a streaming redesign; conflicting. Evidence: server/szurubooru/rest/app.py lines 43-44 (cgi.FieldStorage read into bytes); func/images.py:_execute temp file; PR review comment 2025-12-05; CONFLICTING, +282/-97. |
| [PR #770](https://github.com/rr-/szurubooru/pull/770) | server/net: support outbound socks/http proxies | Feature | Routes downloads, yt-dlp and webhooks through a configured proxy using requests. Overlaps T-008 fetch protections; as written it sends webhooks as GET and misnames a config key. Evidence: PR diff: server/szurubooru/func/net.py (_post_to_webhook uses requests.get; reads proxy_webhook while config.yaml.dist defines proxy_webhooks); CONFLICTING, +54/-27. |
| [PR #772](https://github.com/rr-/szurubooru/pull/772) | Added OIDC Support | Feature | Adds OIDC single sign-on with an Alembic migration. Not planned; as written it links accounts by unverified e-mail and auto-creates accounts by default, bypassing the self-registration setting. Evidence: PR diff: server/szurubooru/func/oidc.py:_find_or_create_user (no email_verified check; allow_registration defaults to yes), migration 516093f0ad52 (down_revision 5b5c940b4e78, the baseline head); MERGEABLE, +596/-59. |
| [PR #773](https://github.com/rr-/szurubooru/pull/773) | Added magic to fix mimes not working for arbitary video files. | Watch | MP4 detection accepts only five ftyp brands, so other valid MP4 variants are rejected. Draft PR swaps detection for libmagic and builds file(1) from source; extending the brand list is smaller. Evidence: server/szurubooru/func/mime.py:get_mime_type line 39 (isom, iso5, iso6, mp42, M4V only); PR draft, +67/-65; upstream issue #257. |
| [PR #774](https://github.com/rr-/szurubooru/pull/774) | Add search history to search bar | Feature | Adds per-account search history stored on the user record. Needs an Alembic migration, and moderators can read other users' histories. Evidence: PR diff: migration 78a78b08ca7a (user.search_history), func/users.py serialize_search_history, api/user_api.py update_user; MERGEABLE, +333/-21; upstream issue #768. |
| [PR #775](https://github.com/rr-/szurubooru/pull/775) | Add Smilingwolf wd-tagger as an automatic tagger for posts | Feature | Adds a WD-tagger container that auto-tags and rates images on upload. Disabled by default; loosely overlaps Phase 4 metadata import. Evidence: PR diff: tagger/ service, server/szurubooru/func/tagger.py, func/posts.py create_post hook, GET /post/&lt;id>/auto-tags; MERGEABLE, +630/-6. |
| [PR #788](https://github.com/rr-/szurubooru/pull/788) | client: add a setting to fit thumbnails inside their cells | Feature | Client setting to letterbox post-list thumbnails instead of cropping them. Small and client-only; overlaps Phase 3 theme work. Evidence: PR diff: client/css/post-list-view.styl, client/js/models/settings.js fitThumbnails; MERGEABLE, +29/-1; upstream issue #787. |
| [PR #789](https://github.com/rr-/szurubooru/pull/789) | client: add an adjustable post thumbnail size | Feature | Client setting to scale post-list thumbnail size. Small and client-only; reviewer requested changes; overlaps Phase 3 theme work. Evidence: PR diff: client/css/post-list-view.styl --post-scale, client/js/main.js; review CHANGES_REQUESTED; MERGEABLE, +50/-6; upstream issue #786. |
| [PR #790](https://github.com/rr-/szurubooru/pull/790) | client: add square and portrait shapes for the post grid cells | Feature | Client setting for square or portrait post-grid cells. Small and client-only; overlaps Phase 3 theme work. Evidence: PR diff: client/css/post-list-view.styl aspect-ratio rules, settings postGridShape; MERGEABLE, +60/-1; upstream issue #787. |
