# WEB_SPEC.md — Nekomaru

**Purpose:** Browser-visible behavior of the Nekomaru theme and homepage: tokens, components,
page structure, responsive behavior, accessibility target and browser checks.
**Owner:** Planner
**Last updated:** 2026-12-14
**Update when:** A theme token, shared component, homepage section, accessibility rule or
browser check changes.

The direction is [PRD-001](project/DECISIONS.md#prd-001), the visual direction the
maintainer chose ("Sticker"). Requirements: REQ-040 to REQ-046 in
[REQUIREMENTS §5](project/REQUIREMENTS.md#req-homepage). Everything not named here keeps
upstream szurubooru's behavior.

<a id="accessibility"></a>

## 1. Accessibility target

New and changed views meet **WCAG 2.2 level AA** (REQ-046). The maintainer accepted the
target on 2026-12-10. In practice:

- **Contrast:** text at least 4.5:1, and large text (24 px, or 19 px bold) at least 3:1
  (1.4.3). Control boundaries, outlines that identify a control, and the focus indicator
  are at least 3:1 against what is next to them (1.4.11). Both themes are measured
  (§3).
- **Keyboard:** everything works by keyboard alone, in a logical order (2.1.1, 2.4.3). The
  focus indicator is always visible (2.4.7), and nothing sticky covers it (2.4.11).
- **Targets:** interactive targets are at least 24 × 24 CSS px, or spaced as 2.5.8 allows.
- **Text alternatives:** every meaningful image has alternative text; a decorative one has
  empty alternative text (1.1.1). The logo's alternative text is the instance's name.
- **Structure:** one `h1` per page, then headings in order. Form fields have visible labels
  (1.3.1, 2.4.6, 3.3.2). The document declares its language (3.1.1).
- **Reflow and spacing:** the homepage works at 320 CSS px without horizontal scrolling
  (1.4.10), and survives the text-spacing overrides of 1.4.12.

Existing upstream views are in scope where the theme changes them, which is through colour,
type and the shared components below. Their layouts are not redesigned.

<a id="tokens"></a>

## 2. Theme tokens

The light theme is the default. The dark theme applies when the user turns on szurubooru's
existing "dark theme" setting, which adds `darktheme` to `<body>`. The tokens live in
`client/css/colors.styl`.

| Role | Light | Dark |
|---|---|---|
| Page ground | `#EAF5FD` | `#0F1A2E` |
| Surface (panels, navigation, inputs) | `#FFFFFF` | `#172542` |
| Text | `#14213D` | `#EAF1FB` |
| Muted text | `#4A5670` | `#A9B7CF` |
| Link | `#0B6FC2` | `#7CC4FA` |
| Link on hover | `#14213D` | `#FFFFFF` |
| Button fill / button text | `#0B6FC2` / `#FFFFFF` | `#3BA4F5` / `#0F1A2E` |
| Sticker outline and offset shadow | `#14213D` | `#CFE3F7` outline, `#3BA4F5` shadow |
| Control border | `#6B83A6` | `#7F93B5` |
| Focus ring | `#0B6FC2` | `#F7A8B0` |
| Accent (decoration only, never body text) | `#1E90E8` blue, `#F28C96` pink | `#3BA4F5` blue, `#F7A8B0` pink |
| Active tab and chip fill | `#D6ECFB` | `#22355A` |
| Current-page chip fill / text (Account, Register, Log in) | `#14213D` / `#FFFFFF` | `#22355A` / `#EAF1FB`, pink `#F7A8B0` outline |
| Placeholder text | `#4A5670` (muted) | `#A9B7CF` (muted) |
| Invalid field border / fill | `#C42B2B` / `#FFF5F5` | `#FF8E8E` / `#2C1A2E` |
| Valid field border / fill | `#2B7A3D` / `#F5FFF5` | `#6FD08C` / `#10291F` |
| Disabled button fill / text | `#D3DCE8` / `#4A5670` | `#2A3B5C` / `#A9B7CF` |

<a id="contrast"></a>

## 3. Measured contrast

The ratios use the WCAG 2.x relative-luminance formula, computed on 2026-12-10. The table
below covers the theme's token pairs, including form states. [Appendix A](#rendered-pairs)
lists what the browsers actually drew in the §9 checks. That includes pairs a state or an
upstream rule produces without a token.

| Theme | Pair | Ratio | Needs |
|---|---|---|---|
| Light | Text on surface / on ground | 15.97 / 14.44 | 4.5 |
| Light | Muted text on surface / on ground | 7.35 / 6.64 | 4.5 |
| Light | Link on surface / on ground | 5.16 / 4.67 | 4.5 |
| Light | Button text on button fill | 5.16 | 4.5 |
| Light | Text on the pink chip `#FDE7EA` | 13.54 | 4.5 |
| Light | Text on active tab fill | 13.12 | 4.5 |
| Light | Disabled button text on its fill | 5.31 | 4.5 |
| Light | Control border on surface | 3.87 | 3 |
| Light | Focus ring on surface / on ground | 5.16 / 4.67 | 3 |
| Light | Accent blue as large display text on surface | 3.38 | 3 |
| Light | Placeholder on input surface | 7.35 | 4.5 |
| Light | Text on invalid fill / on valid fill | 14.93 / 15.60 | 4.5 |
| Light | Placeholder on invalid fill / on valid fill | 6.87 / 7.18 | 4.5 |
| Light | Invalid border on surface / on its fill | 5.63 / 5.27 | 3 |
| Light | Valid border on surface / on its fill | 5.31 / 5.19 | 3 |
| Light | Current-page chip text on its fill | 15.97 | 4.5 |
| Light | Current-page outline on navigation | 15.97 | 3 |
| Dark | Text on surface / on ground | 13.39 / 15.30 | 4.5 |
| Dark | Muted text on surface / on ground | 7.51 / 8.58 | 4.5 |
| Dark | Link on surface / on ground | 8.07 / 9.22 | 4.5 |
| Dark | Button text on button fill | 6.47 | 4.5 |
| Dark | Ground text on the pink chip | 9.26 | 4.5 |
| Dark | Text on active tab fill | 10.71 | 4.5 |
| Dark | Disabled button text on its fill | 5.52 | 4.5 |
| Dark | Outline on surface | 11.58 | 3 |
| Dark | Control border on surface | 4.89 | 3 |
| Dark | Focus ring on surface / on ground | 8.11 / 9.26 | 3 |
| Dark | Placeholder on input fill (`#0F1A2E`) | 8.58 | 4.5 |
| Dark | Text on invalid fill / on valid fill | 14.27 / 13.59 | 4.5 |
| Dark | Placeholder on invalid fill / on valid fill | 8.01 / 7.62 | 4.5 |
| Dark | Invalid border on surface / on its fill | 6.89 / 7.35 | 3 |
| Dark | Valid border on surface / on its fill | 8.03 / 8.15 | 3 |
| Dark | Current-page chip text on its fill | 10.71 | 4.5 |
| Dark | Current-page outline on navigation (pink on chips) | 11.58 (8.11) | 3 |

The light theme's focus ring is the link blue, not the accent pink: pink on white measures
2.34:1. The ring sits 2 px outside a field, so on a marked field it is measured against the
surface around it, as above. Compact tag and pool lists clip their overflow, so they mark
focus with a 2 px inset ring instead: upstream's link blue in light, and the focus pink in
dark (8.11:1 on the surface).

<a id="category-colours"></a>

### Tag and pool category colours

Administrators choose a colour for each tag and pool category. No single colour reaches
4.5:1 on both the light ground and the dark surface: it would need a relative luminance of
at most 0.16 for one and at least 0.26 for the other. So each theme shows the category's
hue and saturation at the nearest lightness that reaches 4.5:1 on that theme's binding
background (`client/js/util/category_colors.js`):

- light: the active fill `#D6ECFB`, the darkest light background behind category names;
- dark: the dark active fill `#22355A`, the lightest dark background behind them.

A colour that already reaches 4.5:1 is shown unchanged.

A value that is not an opaque colour gets no rule, so its names take the theme's link
colour, like the default category's. That covers upstream's `default`, `transparent`, and
any colour with transparency, such as `#0000` or `#ff000080`. The stored value, the
settings page's field and its preview stay as entered.

<a id="text-over-images"></a>

### Text over images

Text drawn over post images is not measured, because the image under it varies. The checks
list each such element they find; the 2026-12-10 checks found none in the checked views
([Appendix A](#rendered-pairs)).

<a id="type"></a>

## 4. Type

- **Text:** Nunito. **Headings `h1` to `h3`, buttons and homepage figures:** Fredoka.
  Fallbacks are `system-ui, sans-serif`.
- Both are variable fonts under the SIL Open Font License 1.1, served from `client/fonts/`
  with their licence files: Latin and Latin Extended subsets, plus Nunito italic for Latin.
  They load from the instance itself, never from a third-party font service.
- Sizes keep upstream's scale: body `1em`, shrinking to `0.95em` at 1200 px and `0.875em`
  at 800 px; `h1` `2em`, `h2` `1.5em`. Homepage sizes are in §6.

<a id="components"></a>

## 5. Shared components

- **Top navigation:** a surface-coloured bar with a 3 px outline along its bottom.
  - The Home item shows the wordmark ("Nekomaru" without the cat, which is too intricate at
    that size), with "Home" kept as its accessible name. The wordmark sits wholly inside
    its pill, clear of the current page's outline and of the rounded ends.
  - Links are rounded pills. The current page has the active fill and a 2 px inset outline,
    and its link carries `aria-current="page"`.
  - Account, Register and Log in are outlined pills on the pink chip fill. On its own page
    the chip inverts to the current-page chip colours (§2), so it stays distinct from the
    other chips.
  - Below 1000 px, upstream's menu button shows the instance name and a menu icon, and opens
    the stacked list as before.
- **Content panels** (`.content-wrapper` that is not `.transparent`): a surface with a 3 px
  outline, 24 px corner radius and an 8 px offset shadow. On phones the radius is 18 px and
  the shadow 5 px.
- **Buttons:**
  - fully rounded, with a 2 px outline and a 3 px offset shadow, in the button colours;
  - when pressed, the shadow closes and the button shifts by the same amount;
  - when disabled, the disabled colours and no shadow.
- **Inputs, selects and text areas:** a 2 px control border, 12 px radius, on the surface.
  Placeholder text is the muted colour at full opacity.
- **Validation states:** after a submit attempt, upstream's validator marks each field of
  the form.
  - An invalid field has the invalid border and fill (§2), and a valid field the valid ones.
  - Text keeps the theme's text colour on both fills.
  - The browser's own validation message names the first invalid field, so colour is not
    the only cue.
- **Focus:** a 3 px solid ring with a 2 px offset in the focus-ring colour, on every
  focusable element, shown on keyboard focus (`:focus-visible`). Fields marked by
  validation keep the ring.
- **Messages:** info, error and success keep their meaning colours, with rounded corners and
  a 2 px border.
- **Post list safety toggles:** three buttons named Safe, Sketchy and Unsafe.
  - Each shows its state with `aria-pressed` and has a 2 px outline in the sticker outline
    colour.
  - A rating that is shown has its safety colour and a check mark.
  - A rating that is hidden has no fill, muted text and no check mark, so the state never
    rests on colour alone.
  - Clicking, Space and Enter toggle them; upstream's `p` and `q` shortcuts are kept.
  - The post list header wraps between its controls at every width, where upstream kept
    it on one line. The labelled toggles are wider, and an administrator's bulk editors
    then need the room.
- **Post thumbnails:** framed in the link blue, as upstream frames them in its main colour.

<a id="homepage"></a>

## 6. Homepage

The homepage is the route `/` (`client/html/home.tpl`, `client/js/views/home_view.js`,
`client/js/controllers/home_controller.js`). Sections, in order:

| Section | Shown when | Data |
|---|---|---|
| Logo as the page's `h1` | always | `client/img/logo.png`; alternative text is the instance's name |
| Search: a visible label, a search field with tag completion, a Search button, then links to all posts and to the search syntax help | the viewer may list posts | the existing search syntax; submitting opens the post list |
| Featured post: a card with the post in its own shape, then who featured it and when | the instance has a featured post, and it has a descriptive tag | `GET /api/info` (`featuredPost`, `featuringUser`, `featuringTime`), through upstream's post content control |
| Statistics: post count, and disk usage when reported | always, once `/api/info` answers | `GET /api/info` (`postCount`, `diskUsage`) |
| Quick links: upload, tags, pools, comments | each only with its privilege (`posts:create`, `tags:list`, `pools:list`, `comments:list`) | none |
| Recent uploads: the 12 newest posts as square thumbnails that link to their posts | the viewer may list posts | the existing post search, with the viewer's safety settings applied as on the post list |
| Footer: version, build date, history link | as upstream | as upstream |

- No new API endpoint or response field is used. What a signed-out visitor sees is decided
  by the deployment's privilege policy for the anonymous rank, which the server enforces.
  The homepage shows them only data that policy already allows:
  - Under the policy of the development template (`dev/config.yaml.template`), listing and
    viewing posts need a regular account. A signed-out visitor sees the logo, the
    statistics and the footer, and the client sends no post search.
  - Under upstream's shipped defaults (`server/config.yaml.dist`), the anonymous rank may
    list and view posts and see the featured post. A signed-out visitor then also sees the
    featured post and recent uploads. These are the same posts the post list already shows
    them.
- Each thumbnail's alternative text is "Post #<id>".
- The featured artwork's alternative text is the post and its tags: "Post #<id>, tagged
  <tags>". Tags are listed with underscores read as spaces, up to 20, then "and <n> more".
  For a video, the same text is the video's accessible name.
- **Featured artwork must have a descriptive tag.** Tags are how the collection describes
  its artwork, and they are the text alternative.
  - A tag is descriptive if it leaves visible text once underscores are read as spaces.
  - Not visible: whitespace, control and format characters, combining marks,
    default-ignorable characters (such as the Hangul fillers), and the blank Braille
    pattern U+2800. So `___`, `⠀` or `ㅤ` alone is not descriptive.
  - A character that only some fonts draw blank cannot be detected this way.
  - The alternative text lists descriptive tags only.
  - The post view's "Feature this post" action reads the post as saved on the server now,
    and ignores unsaved edits.
  - That read bypasses the client's cached copy and the browser's HTTP cache: it uses a
    request URL not used before and asks caches to revalidate. Without a descriptive
    tag it refuses with: "Give this post a tag with a readable name and save it before
    featuring it: the homepage describes featured artwork by its tags."
  - If the featured post has no descriptive tag, the homepage does not show the featured
    card. That happens if its tags were changed later or it was featured through the API.
    The statistics and quick links then share the row.
- **The featured frame is the artwork's own shape** (maintainer, 2026-12-14). There is no
  box behind it, so an image that is not 4:3 shows no bars. It is at most as wide as the
  card and no taller than two thirds of the window, in any window; an image narrower than
  the card is centred on it. Nothing is cropped. With the "upscale small posts" setting
  off (the default), an image smaller than that keeps its own size. The artwork has the
  card's 18 px rounded corners.
- **A featured image opens its post** (maintainer, 2026-12-14), for a viewer who holds
  `posts:view` itself: the privilege the post page checks. Seeing the featured post
  (`posts:view:featured`) is not enough, so a deployment may show it to viewers it does
  not let open posts.
  - With `posts:view`, an image or animation is a link to its post, named by its
    alternative text, and the caption's post number links to the post too. The link's
    keyboard focus ring (3 px, offset 3 px, the theme's focus colour) is drawn around the
    artwork, not the whole row. A linked image does not show its notes on the homepage,
    because notes can hold links of their own; they show on the post.
  - Without it, the artwork is not a link and shows its notes, and the caption's post
    number is plain text.
  - Video and Flash are not linked: they keep upstream's playback controls. As before,
    the homepage shows no notes over them.
- Its resize handling ends when the homepage is left.
- If `/api/info` fails, the existing error message appears. If the recent-uploads search
  fails, that section says so in one line and the rest of the page stays.
- **Display sizes:** the logo is up to 560 px wide; statistics figures are Fredoka at
  2.75em, and section headings at 1.75em.

<a id="layout"></a>

## 7. Layout

- **Desktop (1000 px and wider):** content up to 1200 px wide, centred. The featured post
  takes the wider column, with statistics and quick links beside it. Recent uploads fill a
  grid of columns at least 170 px wide.
- **Narrower:** the columns stack: featured post, statistics, quick links, recent uploads.
  The grid falls to two columns at phone width, and the Search button may move under the
  field.
- **320 px:** no horizontal scrolling on the homepage.

<a id="assets"></a>

## 8. Assets

All are derived from the maintainer's logo file; the alpha of its near-opaque body pixels is
raised to fully opaque.

| File | Use |
|---|---|
| `client/img/logo.png` (1120 × 421) | Homepage `h1` |
| `client/img/logo-small.png` (365 × 96) | Navigation Home item: the wordmark alone, cut from `logo.png` with its white sticker outline redrawn around the letters |
| `client/img/favicon.png` (64 × 64) | Favicon: the cat's face and paws in a rounded square |
| `client/img/app.png` (512 × 512) | Source of the web-app icons the build generates |
| `client/img/splash.png` (1024 × 385) | Source of the web-app splash screens |

The web-app manifest and the `theme-color` meta tag use the name Nekomaru and the accent
blue `#1E90E8`.

<a id="browser-checks"></a>

## 9. Browser matrix

The NEKO-001 browser matrix, which [TESTING §5](project/TESTING.md#manual) refers to:

- **Browsers:** current Firefox and current Chrome.
- **Widths:** 375 px and 1280 px; the homepage also at 320 px.
- **Themes:** light and dark.
- **States:** signed in as a regular user, and signed out.
- **Views:** the homepage, post list, post, upload, tags, pools, comments, users, settings,
  login and help.
- **Combinations:** every view at both widths, in both themes and both states (88), plus
  the homepage at 320 px in each theme and state (4), so 92 in each browser.
  - A view the state cannot use is still visited.
  - The record gives each outcome: rendered, redirected, or showing a permission message.
- **Rendered contrast:** in each combination, every visible text run, input value and
  placeholder is compared with the background composited under it.
  - The required ratio comes from the rendered size and weight (§1).
  - Disabled controls are exempt (1.4.3).
  - Text drawn over an image is listed, not measured (§3).
  - Tag and pool category names are measured like any text, in the per-theme colours of
    §3, and recorded with the category colours as their source.
  - Every distinct pair goes into the [rendered pairs](#rendered-pairs) record, with its
    lowest ratio and where it was seen.
- **Control boundaries:** each enabled input, select, text area, button, checkbox and radio
  is compared with the background around it: its border, or its fill when the fill stands
  out more. Both need 3:1 (1.4.11). A button drawn as text alone has no boundary, and its
  label identifies it.
- **Focus pass**, both themes, signed in as an administrator so every control is present:
  - Tab through every stop of the homepage, post list, post, post editing, upload, tags,
    tag, tag editing (with an implication), pools, pool, pool editing, comments, users,
    user, account editing, settings and help at 1280 px, and the homepage at 375 px;
  - at each stop, the focus indicator must be at least 2 px and reach 3:1 against the
    colour next to it. An outline is measured against the background outside the
    element, and an inset ring against the element's own background.
  - An outline or shadow that the unfocused element also has does not count.
  - The indicators found are recorded in [Appendix B](#focus-indicators).
- **Form pass**, both themes:
  - forms: login and registration (signed out, with self-registration enabled for the
    latter), and account editing (signed in);
  - states: before submitting, after an invalid submit, Tab and Shift+Tab between an
    invalid field and its neighbour, and a field made valid while focused;
  - at each state, the focused field shows the ring, and the text and placeholder contrast
    is measured.
- **Featured eligibility:** in both themes, the homepage shows no featured card when the
  featured post is untagged or tagged only `___`. The feature action:
  - refuses a post without a descriptive tag, including one tagged only by unsaved edits,
    or only `⠀` (U+2800) or `ㅤ` (U+3164);
  - sees tags another session added or removed after the view loaded, including when a
    proxy marks post responses cacheable for ten minutes. A control request shows that
    the browser's cache then answers stale.
  - passes a described post to the server.
- **Category colours:** in both themes, the labels for an opaque, a non-opaque and the
  default category colour are measured on the tag list, the pool list and a post.
- **Safety toggles:** in both themes and at both widths, each toggle's name, pressed state,
  check mark and contrast are checked, and the toggles are operated by mouse, Space and
  Enter. Upstream's `p` and `q` shortcuts are checked too.
  - The post list header is measured for an administrator, who has the bulk editors, and
    for a regular user.
  - Widths: 320, 375, 800, 1000, 1001, 1024, 1050, 1100, 1150, 1200, 1280 and 1440 px, in
    both browsers.
  - No header control may end outside the viewport.
- **Featured frame and link:** in both themes and at 375 and 1280 px, with a tall and a
  wide image featured: the frame takes the image's shape with no background behind it,
  within the card's width and two thirds of the window's height; a viewer with
  `posts:view` gets a link to the post, whose name is the alternative text; activating it
  opens the post; reaching it with Tab shows the focus ring around the artwork. A viewer
  with `posts:view:featured` but not `posts:view` gets the artwork unlinked, with its
  notes, and a caption without a post link.
- **Accessible names:** the homepage logo, the Home and Settings links, the featured
  artwork, and `aria-current` on the current page's link.
- **Homepage lifecycle:** open Home with a featured post, leave through the navigation and
  resize, repeated over several visits. Expected: no script errors, and later resize
  handling still runs (the post view refits).

Automated checks in headless browsers against the development instance are acceptable. A
task records each combination it checked and its outcome.

<a id="rendered-pairs"></a>

## Appendix A. Rendered pairs, measured 2026-12-10

Every distinct pair the browsers drew in the §9 checks, with its lowest measured ratio. The
checks ran on the development instance in Chrome and Firefox, after T-026 to T-028 and
their review corrections:
- the 92 combinations in each browser;
- the form and featured-eligibility passes;
- the registration pass, from the build before those corrections, which did not touch the
  forms.

Every pair appeared in both browsers, and every pair meets its target.

- **Category colour** rows are tag and pool names in the per-theme colours of
  [§3](#category-colours).
  - The development data has artist `#E57373`, character `#81C784`, copyright `#BA68C8`
    and `focus_opaque` `#81C784`.
  - Names in a category without an opaque colour take the link colour, so they are
    counted as theme rows. Those are the default category and the `transparent`, `#0000`
    and `#ff000080` fixtures.
- **Text-only controls:** one, the phone menu button. It shows the instance's name and has
  no boundary to measure.
- **Text over images:** none found.

| Theme | Source | Kind | Foreground | Background | Lowest ratio | Needs | Seen in |
|---|---|---|---|---|---|---|---|
| Dark | theme | Text | `#EAF1FB` | `#C80000` | 5.35 | 4.5 | post, posts, tags, upload |
| Dark | theme | Text | `#EAF1FB` | `#22659D` | 5.41 | 4.5 | comments |
| Dark | theme | Text | `#0F1A2E` | `#3BA4F5` | 6.47 | 4.5 | upload |
| Dark | theme | Text | `#A9B7CF` | `#172542` | 7.51 | 4.5 | account edit, home, login, post and 3 more |
| Dark | theme | Text | `#7CC4FA` | `#172542` | 8.07 | 4.5 | home, login, pools, post and 2 more |
| Dark | theme | Text | `#A9B7CF` | `#0F1A2E` | 8.58 | 4.5 | home, pools, posts, tags |
| Dark | theme | Text | `#7CC4FA` | `#0F1A2E` | 9.22 | 4.5 | home, pools, post, tags |
| Dark | theme | Text | `#0F1A2E` | `#F7A8B0` | 9.26 | 4.5 | home, login, post, posts and 3 more |
| Dark | theme | Text | `#0F1A2E` | `#88D488` | 9.79 | 4.5 | posts |
| Dark | theme | Text | `#EAF1FB` | `#22355A` | 10.71 | 4.5 | account edit, login, post, posts and 3 more |
| Dark | theme | Text | `#0F1A2E` | `#F3D75F` | 12.17 | 4.5 | posts |
| Dark | theme | Text | `#EAF1FB` | `#172542` | 13.39 | 4.5 | account edit, home, login, registration and 2 more |
| Dark | theme | Text | `#EAF1FB` | `#172542` | 13.39 | 3 | account edit, home, login, registration |
| Dark | theme | Text | `#EAF1FB` | `#0F1A2E` | 15.30 | 4.5 | account edit, home, post, tags and 1 more |
| Dark | theme | Text | `#EAF1FB` | `#0F1A2E` | 15.30 | 3 | home, post, upload |
| Dark | theme | Field value | `#0F1A2E` | `#3BA4F5` | 6.47 | 4.5 | account edit, home, login, post and 3 more |
| Dark | theme | Field value | `#EAF1FB` | `#10291F` | 13.59 | 4.5 | account edit, login, registration |
| Dark | theme | Field value | `#EAF1FB` | `#2C1A2E` | 14.27 | 4.5 | account edit, login |
| Dark | theme | Field value | `#EAF1FB` | `#0F1A2E` | 15.30 | 4.5 | account edit, settings |
| Dark | theme | Placeholder | `#A9B7CF` | `#10291F` | 7.62 | 4.5 | registration |
| Dark | theme | Placeholder | `#A9B7CF` | `#2C1A2E` | 8.01 | 4.5 | registration |
| Dark | theme | Placeholder | `#A9B7CF` | `#0F1A2E` | 8.58 | 4.5 | home, registration, upload |
| Dark | theme | Control border | `#7F93B5` | `#172542` | 4.89 | 3 | account edit, login, registration, settings |
| Dark | theme | Control border | `#7F93B5` | `#0F1A2E` | 5.58 | 3 | post, posts, tags, upload |
| Dark | theme | Control border | `#FF8E8E` | `#172542` | 6.89 | 3 | account edit, login, registration |
| Dark | theme | Control border | `#6FD08C` | `#172542` | 8.03 | 3 | account edit, login, registration |
| Dark | theme | Control border | `#7CC4FA` | `#172542` | 8.07 | 3 | account edit, settings |
| Dark | theme | Control border | `#CFE3F7` | `#172542` | 11.58 | 3 | account edit, login, registration, settings |
| Dark | theme | Control border | `#CFE3F7` | `#0F1A2E` | 13.24 | 3 | home, post, posts, upload |
| Light | theme | Text | `#0B6FC2` | `#EAF5FD` | 4.67 | 4.5 | home, pools, post, tags |
| Light | theme | Text | `#0B6FC2` | `#FFFFFF` | 5.16 | 4.5 | home, login, pools, post and 3 more |
| Light | theme | Text | `#FFFFFF` | `#0B6FC2` | 5.16 | 4.5 | upload |
| Light | theme | Text | `#4A5670` | `#EAF5FD` | 6.64 | 4.5 | home, pools, posts, tags |
| Light | theme | Text | `#4A5670` | `#FFFFFF` | 7.35 | 4.5 | account edit, home, login, post and 3 more |
| Light | theme | Text | `#14213D` | `#88D488` | 8.99 | 4.5 | posts |
| Light | theme | Text | `#14213D` | `#F3D75F` | 11.18 | 4.5 | posts |
| Light | theme | Text | `#14213D` | `#D6ECFB` | 13.12 | 4.5 | account edit, post, posts, tags and 1 more |
| Light | theme | Text | `#14213D` | `#FDE7EA` | 13.54 | 4.5 | home, login, post, posts and 3 more |
| Light | theme | Text | `#14213D` | `#E3EFF9` | 13.68 | 4.5 | comments |
| Light | theme | Text | `#14213D` | `#EAF5FD` | 14.44 | 4.5 | account edit, home, post, tags and 1 more |
| Light | theme | Text | `#14213D` | `#EAF5FD` | 14.44 | 3 | home, post, upload |
| Light | theme | Text | `#14213D` | `#FFF5F5` | 14.93 | 4.5 | post, posts, tags, upload |
| Light | theme | Text | `#14213D` | `#FFFFFF` | 15.97 | 4.5 | account edit, home, login, registration and 2 more |
| Light | theme | Text | `#14213D` | `#FFFFFF` | 15.97 | 3 | account edit, home, login, registration |
| Light | theme | Text | `#FFFFFF` | `#14213D` | 15.97 | 4.5 | account edit, login, registration |
| Light | theme | Field value | `#FFFFFF` | `#0B6FC2` | 5.16 | 4.5 | account edit, home, login, post and 3 more |
| Light | theme | Field value | `#14213D` | `#FFF5F5` | 14.93 | 4.5 | account edit, login |
| Light | theme | Field value | `#14213D` | `#F5FFF5` | 15.60 | 4.5 | account edit, login, registration |
| Light | theme | Field value | `#14213D` | `#FFFFFF` | 15.97 | 4.5 | account edit, settings |
| Light | theme | Placeholder | `#4A5670` | `#FFF5F5` | 6.87 | 4.5 | registration |
| Light | theme | Placeholder | `#4A5670` | `#F5FFF5` | 7.18 | 4.5 | registration |
| Light | theme | Placeholder | `#4A5670` | `#FFFFFF` | 7.35 | 4.5 | home, registration, upload |
| Light | theme | Control border | `#6B83A6` | `#EAF5FD` | 3.50 | 3 | post, posts, tags, upload |
| Light | theme | Control border | `#6B83A6` | `#FFFFFF` | 3.87 | 3 | account edit, login, registration, settings |
| Light | theme | Control border | `#0B6FC2` | `#FFFFFF` | 5.16 | 3 | account edit, settings |
| Light | theme | Control border | `#2B7A3D` | `#FFFFFF` | 5.31 | 3 | account edit, login, registration |
| Light | theme | Control border | `#C42B2B` | `#FFFFFF` | 5.63 | 3 | account edit, login, registration |
| Light | theme | Control border | `#14213D` | `#EAF5FD` | 14.44 | 3 | home, post, posts, upload |
| Light | theme | Control border | `#14213D` | `#FFFFFF` | 15.97 | 3 | account edit, login, registration, settings |
| Dark | category colour | Text | `#C786D3` | `#0F1A2E` | 6.44 | 4.5 | tags |
| Dark | category colour | Text | `#E78080` | `#0F1A2E` | 6.46 | 4.5 | tags |
| Dark | category colour | Text | `#81C784` | `#0F1A2E` | 8.64 | 4.5 | pools, tags |
| Light | category colour | Text | `#9F40AF` | `#EAF5FD` | 4.96 | 4.5 | tags |
| Light | category colour | Text | `#CA2626` | `#EAF5FD` | 4.97 | 4.5 | tags |
| Light | category colour | Text | `#357637` | `#EAF5FD` | 5.00 | 4.5 | pools, tags |

<a id="focus-indicators"></a>

## Appendix B. Focus indicators, measured 2026-12-10

The indicators the §9 focus pass found: 962 stops in Chrome and 960 in Firefox, across 18
pages in both themes. Every stop had an indicator of at least 2 px reaching 3:1.

| Theme | Indicator | Colour | Against | Width | Lowest ratio | Stops | Seen in |
|---|---|---|---|---|---|---|---|
| Dark | inset shadow | `#F7A8B0` | `#0F1A2E` | 2 px | 9.26 | 24 | post, post edit |
| Dark | inset shadow | `#F7A8B0` | `#172542` | 2 px | 8.11 | 10 | tag edit |
| Dark | outline | `#F7A8B0` | `#172542` | 3 px | 8.11 | 582 | comments, help, home, home (phone) and 14 more |
| Dark | outline | `#F7A8B0` | `#0F1A2E` | 3 px | 9.26 | 332 | home, home (phone), pools, post and 5 more |
| Dark | outline | `#F7A8B0` | `#22355A` | 3 px | 6.48 | 12 | post edit |
| Light | inset shadow | `#0B6FC2` | `#EAF5FD` | 2 px | 4.67 | 24 | post, post edit |
| Light | inset shadow | `#0B6FC2` | `#FFFFFF` | 2 px | 5.16 | 10 | tag edit |
| Light | outline | `#0B6FC2` | `#FFFFFF` | 3 px | 5.16 | 584 | comments, help, home, home (phone) and 14 more |
| Light | outline | `#0B6FC2` | `#EAF5FD` | 3 px | 4.67 | 332 | home, home (phone), pools, post and 5 more |
| Light | outline | `#0B6FC2` | `#D6ECFB` | 3 px | 4.24 | 12 | post edit |
