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

Dispositions: **Fix in fork** (a task owns it) · **Adopt PR** (a task merges or adapts an
upstream pull request) · **Fixed at baseline** · **Not applicable** · **Watch** ·
**Declined** (feature not wanted).

A full triage of the 149 open issues and 51 open pull requests at the baseline is
[T-004](project/TASKS.md#t-004). Entries already verified against the baseline:

| Upstream | Title | Disposition | Evidence and reason |
|---|---|---|---|
| [#792](https://github.com/rr-/szurubooru/issues/792) | SSRF via contentUrl on file upload | Fix in fork — NEKO-002 (T-008) | `net.download` applies no scheme, destination or redirect check (ARCHITECTURE §6). |
| [PR #580](https://github.com/rr-/szurubooru/pull/580) | security: fix secret leak | Watch | Confirmed: media file names are an HMAC of the post ID with the server secret, which also prefixes passwords before hashing (ARCHITECTURE §4). The PR changes every media URL and has no migration; impact depends on secret strength (`SECURITY.md`). |
| [#622](https://github.com/rr-/szurubooru/issues/622) | Backend using deprecated .dockerenv to detect containers | Fixed at baseline | `_running_inside_container` also accepts the `container` variable that podman sets (`server/szurubooru/config.py`). |
| [#501](https://github.com/rr-/szurubooru/issues/501) | Caching can bring up another member data | Not applicable | The report describes an "assessment form" that szurubooru does not have; the only comment asks what it refers to. |
