# REQUIREMENTS.md — Nekomaru

**Purpose:** What the product must do, for whom, and within which constraints.
**Owner:** Planner · **Maintainer:** Sean Kottman
**Last updated:** 2026-12-13
**Update when:** Scope, a requirement, an acceptance criterion or a constraint changes.

How the system meets these requirements is in [ARCHITECTURE](ARCHITECTURE.md); why a
direction was chosen is in [DECISIONS](DECISIONS.md).

<a id="req-provenance"></a>

**Provenance.** Each requirement names its source. **Brief** means the maintainer's
project brief of 2026-12-09. **Planner** means an elaboration proposed while writing this
file that the maintainer has not yet accepted one by one; it is the working definition
until then.

<a id="req-product"></a>

## 1. Product

Nekomaru is a self-hosted image board, based on szurubooru, for one small private
collection (about 15,000 posts at the baseline) shared between the maintainer and a few
invited users. It should feel like a polished application with its own identity rather
than an unmodified szurubooru installation, while keeping everything szurubooru already
does.

**Users.**

| User | Description |
|---|---|
| Maintainer | Administrator. Uploads, curates, manages users and deploys. |
| Invited user | A known person with an account of `regular` rank. Browses, searches, uploads and comments. |
| Anonymous visitor | Not a supported audience. Sees nothing beyond what the deployment's privilege configuration allows. |

<a id="req-baseline"></a>

## 2. Preserved behavior

| ID | Requirement | Source |
|---|---|---|
| REQ-001 | Existing szurubooru functionality keeps working: search, tag management, pools, post browsing, uploads, user accounts, content preferences, administration, permissions and the REST API. | Brief |
| REQ-002 | The REST API stays compatible with upstream clients, including the companion extension. New behavior is additive. | Brief |
| REQ-003 | An existing production database at the baseline migration upgrades without data loss. Any schema change ships as an Alembic migration that has been tested against a copy of a production-sized database before deployment. | Brief |
| REQ-004 | Customizations survive container recreation and image updates; they are built into images, not edited into running containers. | Brief |

<a id="req-access"></a>

## 3. Access and privacy

| ID | Requirement | Source |
|---|---|---|
| REQ-010 | Features work with self-registration disabled and anonymous access to posts, tags, pools, comments and users restricted by privilege configuration. | Brief |
| REQ-011 | No feature requires an anonymous API bypass, a public media endpoint, a privilege downgrade or an exclusion from an authenticating access proxy in front of the instance. | Brief |
| REQ-012 | Content shown by any new view respects the viewer's privileges and their content-safety preferences, enforced by the server. | Brief |
| REQ-013 | Nothing private is exposed to a visitor who is not signed in, beyond what upstream szurubooru already exposes with the same configuration. | Brief |
| REQ-014 | No change adds a new recipient of users' personal data, a new tracking mechanism, or new browser storage of credentials without a recorded maintainer decision. The data the baseline already handles is described in [ARCHITECTURE §5a](ARCHITECTURE.md#arch-personal-data). | Planner |

<a id="req-privacy-decisions"></a>

**Privacy decisions pending.** Owner: Maintainer. Milestone: decided before the first
deployment of a Nekomaru image (Phase 5) or before inviting further users, whichever comes
first. Until then the baseline behavior continues unchanged. Source: Planner.
**Decided 2026-12-13 ([PRD-002](DECISIONS.md#prd-002)):** the first deployment keeps the
baseline behavior for all five; each remains a candidate for a later release.

- Whether to keep Gravatar as the default avatar source: whenever a viewer's browser
  loads such an avatar, Gravatar receives the viewer's address and a hash of the user's
  e-mail or name.
- Retention of server and nginx logs, which record user names, requested paths, search
  terms and client addresses, and of backups; these are deployment settings not recorded
  in this repository.
- Whether web-login tokens created without "remember me" should be issued with an
  expiration; today they are issued without one (ARCHITECTURE §5a).
- What deleting an account should remove, compared with what it removes today.
- Whether invited users receive a written privacy notice, and where it lives.

<a id="req-url-import"></a>

## 4. URL import — workstream NEKO-002

Submitting a Danbooru post page (for example `https://danbooru.donmai.us/posts/<id>?q=…`)
on the upload page currently fails with "Could not extract content location from URL."
The maintainer requires the same for yande.re (REQ-029). Gelbooru and Zerochan, whose APIs
need a site account, are deferred to Phase 4. There they are taken up together with other
sites, by the maintainer's decision of 2026-12-10.

| ID | Requirement | Source |
|---|---|---|
| REQ-020 | A supported Danbooru post URL resolves to the post's original media through Danbooru's official JSON API, and that media is imported through the existing upload pipeline. | Brief |
| REQ-021 | Only exact Danbooru host names are recognized. The numeric post ID is extracted and validated; query parameters such as search terms are ignored. | Brief |
| REQ-022 | Direct media URLs and sources supported by yt-dlp keep their current behavior. | Brief |
| REQ-023 | Duplicate detection behaves exactly as for any other upload. | Brief |
| REQ-024 | API failures, deleted or restricted posts and posts without an accessible original file produce a specific, meaningful error. The feature is not reported as working until a full end-to-end import has been verified. | Brief |
| REQ-025 | Danbooru's rate limits, authentication requirements and access restrictions are respected; anti-bot protections are never circumvented. | Brief |
| REQ-026 | URL import cannot be used to reach internal resources. The scheme is restricted to HTTP(S); loopback, private, link-local, multicast and cloud-metadata destinations are refused for IPv4 and IPv6, including after DNS resolution and on every redirect; credentials embedded in URLs are refused; subprocess arguments cannot be interpreted as options; requests have time and size limits. | Brief |
| REQ-027 | A URL or media location returned by a remote service is validated with the same rules as one typed by a user. | Brief |
| REQ-028 | Logs and error messages never contain credentials or tokens. | Brief |
| REQ-029 | Post page URLs from yande.re resolve to the post's original media through its official API, as REQ-020 requires for Danbooru; REQ-021 and REQ-023 to REQ-028 apply to it in the same way. | Maintainer (2026-12-10; Gelbooru and Zerochan moved to Phase 4 the same day) |
| REQ-030 | Every tag of an imported post transfers with it, and each tag's type at the source selects its category: the category the instance's configuration maps that type to, or, without a mapping for it, the category of that name. A type that selects no category the instance has leaves the tag in the default category. A tag that already has a non-default category is never changed. This holds for links submitted on the upload page and for the companion extension. | Maintainer (2026-12-10) |
| REQ-031 | Tag names follow Danbooru's naming. A name from another site is brought to that style and attached to the existing tag when it matches any of that tag's names, so the instance's aliases resolve differences between sites. An import shows which tags it created and which it left in the default category. | Maintainer (2026-12-10) |
| REQ-032 | The transfer of tags and tag types on import can be enabled or disabled by a setting. One setting governs links submitted on the upload page and imports from the companion extension, which follows the same rules (REQ-030, REQ-031). | Maintainer (2026-12-10) |
| REQ-033 | A Safebooru post URL (`safebooru.donmai.us`, or `donmai.moe`, its other address) imports as the same post through Danbooru's API, because Safebooru is Danbooru's safe mode and shows Danbooru's posts under the same numbers. A post Safebooru does not show, one not rated general, is refused with a message that says so. REQ-021 and REQ-023 to REQ-028 apply to it. | Maintainer (2026-12-10, Phase 4); `donmai.moe` and the rating rule from Danbooru's `help:safe_mode`, read 2026-12-10 |
| REQ-034 | Post page URLs from Konachan resolve to the post's original media through its official API, as REQ-029 requires for yande.re, whose engine it shares. | Maintainer (2026-12-10, Phase 4) |
| REQ-035 | Post page URLs from Zerochan resolve through its API, with the User-Agent its rules require, naming the Zerochan username the instance is configured with. Until one is configured, Zerochan links are refused with a clear message. | Maintainer (2026-12-10, Phase 4) |
| REQ-036 | The server has no resolver for Gelbooru, Pixiv or Twitter/X: Gelbooru's and Pixiv's terms forbid automated retrieval, and Twitter/X offers only a restricted, paid API. A Gelbooru or Pixiv post page link is refused with a message that points to the companion extension, which imports from all three while the user browses. Direct media URLs and yt-dlp sources keep their behavior (REQ-022). | Maintainer (2026-12-10, Phase 4) |
| REQ-037 | Tags added to a post through any path (the web client, the companion extension, URL import or the API) get the tags they imply, added by the server. | Maintainer (2026-12-10, Phase 4) |

**Phase 4 scope (maintainer, 2026-12-10):** REQ-033 to REQ-037
([DEC-006](DECISIONS.md#dec-006)). A gallery-dl fallback was considered the same day
and declined: the maintainer imports only from covered sites
([amendment](DECISIONS.md#dec-006-gallery-dl)).

**Not committed:** importing metadata beyond tags (pools, relations, notes, rating or
source attribution). Source: Brief; left out of Phase 4 by the maintainer on 2026-12-10.

<a id="req-homepage"></a>

## 5. Homepage and visual identity — workstream NEKO-001

| ID | Requirement | Source |
|---|---|---|
| REQ-040 | The homepage has a distinct, cohesive Nekomaru identity, including a custom logo and favicon. | Brief |
| REQ-041 | Design concepts are presented to and approved by the maintainer before a final visual identity is implemented. | Brief |
| REQ-042 | The homepage offers prominent search, featured artwork, recently uploaded images, collection statistics obtained from the server, and quick navigation to the main areas. | Brief |
| REQ-043 | The homepage works on desktop and mobile widths, and both light and dark themes remain usable. | Brief |
| REQ-044 | Existing search and navigation keep working. | Brief |
| REQ-045 | The redesign uses the existing client architecture; no new frontend framework is introduced for it. | Brief |
| REQ-046 | New and changed views meet WCAG 2.2 level AA, including keyboard operation, visible focus, sufficient contrast in both themes, and text alternatives for meaningful images ([WEB_SPEC §1](../WEB_SPEC.md#accessibility)). | Planner; target selected by the maintainer (2026-12-10) |

Detailed browser-visible behavior will be specified in `docs/WEB_SPEC.md` once concepts
are approved. **Potential additions (not committed):** random image shortcut, popular
tags, featured pools, favorites, recently updated collections, personalized discovery,
configurable sections. Source: Brief.

<a id="req-nfr"></a>

## 6. Non-functional requirements

| ID | Requirement | Source |
|---|---|---|
| NFR-001 | Changes are minimal and maintainable and follow upstream conventions, so that upstream fixes can still be merged. | Brief |
| NFR-002 | No new dependency without a stated reason. | Brief |
| NFR-003 | Behavior changes carry automated tests covering success, failure, malformed input and, where relevant, security cases. | Brief |
| NFR-004 | Released images are versioned and reproducible; production does not depend only on a mutable `latest` tag. | Brief |
| NFR-005 | Every release has a tested upgrade and rollback procedure, including database backup. | Brief |

<a id="req-environments"></a>

## 7. Supported environments

- **Server and client:** Linux containers built from this repository's Dockerfiles, with
  PostgreSQL. Production currently runs PostgreSQL 11; compatibility with it is required
  until a database upgrade is decided. Source: Brief.
- **Browsers:** current Firefox is the primary browser. Other current desktop and mobile
  browsers that upstream szurubooru supports should keep working. Source: Planner.

<a id="req-exclusions"></a>

## 8. Out of scope

- Changes to the production host, its containers, database, network or access proxy
  during development. Source: Brief.
- Weakening any access control (REQ-011). Source: Brief.
- A new frontend framework (REQ-045). Source: Brief.
- Extension behavior, which belongs to nekomaru-importer. Source: Planner.

<a id="req-open"></a>

## 9. Open questions

- Whether to pursue the upstream weakness in media file naming (`SECURITY.md`, upstream
  PR #580) and when.
- Image registry and version scheme for released images (Phase 5).
