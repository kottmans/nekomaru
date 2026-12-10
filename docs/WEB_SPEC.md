# WEB_SPEC.md — Nekomaru

**Purpose:** Browser-visible behavior of the Nekomaru theme and homepage: tokens, components,
page structure, responsive behavior, accessibility target and browser checks.
**Owner:** Planner
**Last updated:** 2026-12-10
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
| Disabled button fill / text | `#D3DCE8` / `#4A5670` | `#2A3B5C` / `#A9B7CF` |

<a id="contrast"></a>

## 3. Measured contrast

The ratios use the WCAG 2.x relative-luminance formula, computed on 2026-12-10. A pair
not listed is not used for text or control boundaries.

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

The light theme's focus ring is the link blue, not the accent pink: pink on white measures
2.34:1.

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
  - The Home item shows the small logo, with "Home" kept as its accessible name.
  - Links are rounded pills; the current page has the active fill.
  - Account, Register and Log in are outlined pills on the pink chip fill.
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
- **Focus:** a 3 px solid ring with a 2 px offset in the focus-ring colour, on every
  focusable element, shown on keyboard focus (`:focus-visible`).
- **Messages:** info, error and success keep their meaning colours, with rounded corners and
  a 2 px border.
- **Post thumbnails:** framed in the link blue, as upstream frames them in its main colour.

<a id="homepage"></a>

## 6. Homepage

The homepage is the route `/` (`client/html/home.tpl`, `client/js/views/home_view.js`,
`client/js/controllers/home_controller.js`). Sections, in order:

| Section | Shown when | Data |
|---|---|---|
| Logo as the page's `h1` | always | `client/img/logo.png`; alternative text is the instance's name |
| Search: a visible label, a search field with tag completion, a Search button, then links to all posts and to the search syntax help | the viewer may list posts | the existing search syntax; submitting opens the post list |
| Featured post: a card with the post, then who featured it and when | the instance has a featured post | `GET /api/info` (`featuredPost`, `featuringUser`, `featuringTime`), through upstream's post content control |
| Statistics: post count, and disk usage when reported | always, once `/api/info` answers | `GET /api/info` (`postCount`, `diskUsage`) |
| Quick links: upload, tags, pools, comments | each only with its privilege (`posts:create`, `tags:list`, `pools:list`, `comments:list`) | none |
| Recent uploads: the 12 newest posts as square thumbnails that link to their posts | the viewer may list posts | the existing post search, with the viewer's safety settings applied as on the post list |
| Footer: version, build date, history link | as upstream | as upstream |

- No new API endpoint or response field is used. What a signed-out visitor sees follows
  the anonymous rank's privileges exactly as before, so nothing new reaches them.
- Each thumbnail's alternative text is "Post #<id>". The featured post keeps upstream's
  content and notes behaviour, including video.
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
| `client/img/logo-small.png` (256 × 96) | Navigation Home item |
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
- **Keyboard pass:** the navigation and the homepage, with a visible focus ring at every
  stop.

Automated screenshots in headless browsers against the development instance are
acceptable. A task records each combination it checked and the result.
