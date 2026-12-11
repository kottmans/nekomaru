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
    toggles. They are now [T-026](#t-026), listed as the one known exception.

<a id="t-024"></a>

## T-024 — Bring the Sticker theme and brand assets into the client

**Status:** In Review, with T-023 and T-025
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

<a id="t-025"></a>

## T-025 — Implement the homepage

**Status:** In Review, with T-023 and T-024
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

<a id="t-026"></a>

## T-026 — Make the post list's safety filter buttons accessible

**Status:** Ready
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


<a id="t-027"></a>

## T-027 — Keep translucent category labels readable

**Status:** Ready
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


<a id="t-028"></a>

## T-028 — Check current descriptive tags before featuring artwork

**Status:** Ready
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
