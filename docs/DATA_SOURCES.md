# DATA_SOURCES.md — Nekomaru

**Purpose:** The sites URL import resolves through, what each one's API gives, and how
each site's tag types map to Nekomaru's.
**Owner:** Implementer, for the resolver tasks · **Maintainer:** Sean Kottman
**Last updated:** 2026-12-10
**Update when:** A resolver is added or changed, or a site's API changes.

The design is [ARCHITECTURE §6a](project/ARCHITECTURE.md#arch-url-import-design), decided
in [ARC-001](project/DECISIONS.md#arc-001). Site credentials and identification live only
in the instance's `config.yaml` under `url_import.sites`, never in this repository.

## Sites

| Site | Status | Post route | API request | Original file | Checksum |
|---|---|---|---|---|---|
| Danbooru | Implemented (T-009) | `/posts/<id>` | `/posts/<id>.json` at `danbooru.donmai.us` | `file_url` | `md5`, checked |
| Safebooru (`safebooru.donmai.us`, `donmai.moe`) | Implemented (T-030) | `/posts/<id>` | the same Danbooru request; only posts rated general are imported, as Safebooru shows only those | `file_url` | `md5`, checked |
| yande.re | Implemented (T-014) | `/post/show/<id>` | `/post.json?tags=id:<id>&api_version=2&include_tags=1&filter=1`; `filter=1` applies Moebooru's visibility check (T-019) | `file_url` | `md5`, checked |
| Konachan (`konachan.com`, `konachan.net`) | Implemented (T-031) | `/post/show/<id>` | the same request as yande.re, at the host of the link: `konachan.net` is Konachan's safe mode, and its API leaves out posts not rated safe | `file_url` | `md5`, checked |
| Zerochan | Implemented (T-016) | `/<id>` | `/<id>?json` at `www.zerochan.net`, with the User-Agent its rules require | `full` | `hash`, the file's MD5 (confirmed), checked |

**Extension-only sites.** Links to `gelbooru.com` and `pixiv.net` pages are refused
before any request, with a message that points to the Nekomaru Importer browser
extension. Both sites' terms forbid automated retrieval. Twitter/X posts are imported
with yt-dlp where the instance allows it. A page link that no site above resolves gets a
message that suggests the image's own link, a file upload or the extension.

## Tag types

Each site's types are brought to one vocabulary. A type then selects the category that
`url_import.type_categories` maps it to, or, without an entry, the instance's category
of the same name, compared without case; a type that selects no existing category leaves
a new tag in the default category.

| Site | Types as the site gives them | Type used |
|---|---|---|
| Danbooru | `tag_string_general`, `_artist`, `_copyright`, `_character`, `_meta` | general, artist, copyright, character, meta |
| yande.re | general, artist, copyright, character, circle, faults (by name in `tags`) | the same |
| Konachan | general, artist, copyright, character, style, circle (by name in `tags`; seen in 100 recent posts on 2026-12-10) | the same |
| Zerochan | none through its API | `null`, which selects no category |

Names are lowercased, have each run of whitespace replaced by one underscore, and lose
leading and trailing underscores, which is Danbooru's form; Danbooru, yande.re and
Konachan names already have it.

Example for an instance whose categories are general (default), artist, copyright,
character and faults: Danbooru's artist, copyright and character tags go to their
categories; its general tags stay in general; its meta tags (such as `highres`) stay in
general unless `url_import.type_categories` maps `meta` to a category.
