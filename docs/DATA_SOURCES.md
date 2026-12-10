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
| Danbooru, Safebooru | Implemented (T-009) | `/posts/<id>` | `/posts/<id>.json` at the submitted origin | `file_url` | `md5`, checked |
| yande.re | Implemented (T-014) | `/post/show/<id>` | `/post.json?tags=id:<id>&api_version=2&include_tags=1&filter=1`; `filter=1` applies Moebooru's visibility check (T-019) | `file_url` | `md5`, checked |
| Gelbooru | Implemented, not yet verified live (T-015) | `/index.php?page=post&s=view&id=<id>` | `/index.php?page=dapi&s=post&q=index&json=1&id=<id>`, then tag requests of up to 100 names, with the configured key | `file_url`, per the documentation | `md5`, checked |
| Zerochan | Implemented, not yet verified end to end (T-016) | `/<id>` | `/<id>?json` at `www.zerochan.net`, with the User-Agent its rules require | `full` | `hash`, the file's MD5 (confirmed), checked |

## Tag types

Each site's types are brought to one vocabulary. A type then selects the category that
`url_import.type_categories` maps it to, or, without an entry, the instance's category
of the same name, compared without case; a type that selects no existing category leaves
a new tag in the default category.

| Site | Types as the site gives them | Type used |
|---|---|---|
| Danbooru | `tag_string_general`, `_artist`, `_copyright`, `_character`, `_meta` | general, artist, copyright, character, meta |
| yande.re | general, artist, copyright, character, circle, faults (by name in `tags`) | the same |
| Gelbooru | tag, artist, copyright, character, metadata (codes 0, 1, 3, 4, 5, from its documentation) | general, artist, copyright, character, meta |
| Zerochan | none through its API | `null`, which selects no category |

Names are lowercased, have each run of whitespace replaced by one underscore, and lose
leading and trailing underscores, which is Danbooru's form; Danbooru, yande.re and
Gelbooru names already have it.

Example for an instance whose categories are general (default), artist, copyright,
character and faults: Danbooru's artist, copyright and character tags go to their
categories; its general tags stay in general; its meta tags (such as `highres`) stay in
general unless `url_import.type_categories` maps `meta` to a category.
