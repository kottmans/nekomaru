# RELEASE.md — Nekomaru

**Purpose:** How a Nekomaru release is cut, published and recorded.
**Owner:** Planner
**Last updated:** 2026-12-13
**Update when:** The version scheme, the release workflow or the registry changes.

A release is a version of the server and the client together, published as two images
([OPS-002](project/DECISIONS.md#ops-002)). Publishing is outward-facing: only the
maintainer pushes a release tag. Deploying a release is [DEPLOYMENT](DEPLOYMENT.md).

<a id="version"></a>

## Version

Semantic versions, `MAJOR.MINOR.PATCH`; the first release deployed to production is
`1.0.0`.
- **PATCH:** fixes only, no schema migration and no new configuration.
- **MINOR:** anything else that an existing instance takes on by starting the new images,
  schema migrations included.
- **MAJOR:** a change an operator must act on beyond the deployment procedure, such as a
  configuration value that must be set, or a migration that cannot be undone without
  restoring the backup.

<a id="first"></a>

## Once, before the first release

1. **Protect the release tags.** In the repository's settings (Rules, Rulesets, New
   ruleset, New tag ruleset): name `Release tags`, enforcement `Active`, no bypass list,
   target tags by the pattern `v*`, and the rules *Restrict updates* and *Restrict
   deletions*. The workflow refuses to publish unless an active tag ruleset covers every
   `v*` tag, excludes none, and has both rules.
2. **Keep the workflow the packages' only writer.** Hold no personal access token that
   may write packages (`write:packages`), and never push to the two packages by hand.
   After the first publication, check in each package's settings that *Manage Actions
   access* lists this repository and no other. GitHub's registry has no immutable tags:
   the workflow detects a version written by anyone else during its run, and production
   uses the digests a run recorded, which no later push can change.

<a id="steps"></a>

## Steps

1. **Ready.** `main` is pushed, its CI passed, and every task in the release is closed
   after its review (TASKS, COMPLETED_TASKS). Pinned versions are updated deliberately,
   before this step, with the suites run again ([DEVELOPMENT](DEVELOPMENT.md)).
2. **Notes.** Write the release notes: what changed for users and operators since the
   previous release, each schema migration (and whether going back needs the backup),
   new or changed configuration, and the steps of DEPLOYMENT that apply.
3. **Tag**, as the maintainer, on the commit of `main` to release; the tag must be
   annotated, or the workflow refuses it. First check, with your own credentials as the
   repository's administrator, that the release-tag ruleset lets no one bypass it:
   GitHub shows a ruleset's bypass list only to administrators, so the workflow cannot
   see it, and this check is the evidence it relies on.

   ```sh
   tagrules() (
     set -o pipefail
     ids=$(gh api --paginate repos/kottmans/nekomaru/rulesets --jq '.[] | select(.target == "tag") | .id') \
       || { echo "tagrules: the rulesets could not be read" >&2; exit 1; }
     found=
     for id in $ids; do
       line=$(gh api "repos/kottmans/nekomaru/rulesets/$id" --jq '
         select(.enforcement == "active")
         | select((.conditions.ref_name.include // []) | any(. == "~ALL" or . == "refs/tags/v*"))
         | select((.conditions.ref_name.exclude // []) | length == 0)
         | select((.rules // []) | map(.type) | any(. == "update") and any(. == "deletion"))
         | select((.bypass_actors | type) == "array" and (.bypass_actors | length) == 0)
         | "ruleset \(.id), \(.name): active, covers v* tags, restricts updates and deletions, bypass list empty"') \
         || { echo "tagrules: ruleset $id could not be read" >&2; exit 1; }
       [ -n "$line" ] && { echo "$line"; found=yes; }
     done
     [ -n "$found" ] || { echo "tagrules: no ruleset protects release tags with an empty, visible bypass list" >&2; exit 1; }
   )
   tagrules && git tag -a v1.0.0 -m "Nekomaru 1.0.0" <commit> && git push origin v1.0.0
   ```

   Check: `tagrules` names the ruleset by its ID and ends `bypass list empty`; only then
   are the tag made and pushed. It refuses, and nothing is tagged, if the rulesets cannot
   be read, if no active ruleset covers `v*` tags with both restrictions, or if the
   bypass list is not shown as a list, empty: GitHub shows it only to administrators, so run it with your
   own credentials.

4. **Publish.** The tag starts `.github/workflows/release.yml`. It refuses a tag that is
   not `vMAJOR.MINOR.PATCH` (numbers without leading zeros), not annotated or not on
   `main`, or that has moved since the run started, and refuses to run unless the
   ruleset of [Once, before the first release](#first) protects release tags. It runs
   the server suite and builds both images with the version, the commit and the commit's
   date. Then, for each image, just before its push, it checks that the tag still names
   the same commit and that the registry, asked with the run's own token, answers that
   the version does not exist. A package that does not exist at all is accepted only while
   the repository has no GitHub release, that is, for its first publication; any other
   answer, an outage included, stops the run. It pushes
   `ghcr.io/kottmans/nekomaru-server:<version>` and
   `ghcr.io/kottmans/nekomaru-client:<version>`, checks after both pushes that each
   version names exactly what it pushed, and only then lists the two digests in its
   summary. It never pushes `latest`.
   - If it fails before pushing anything, re-run it once the cause lies outside the
     commit, such as an outage or a missing setting. A fault in the commit needs a new
     commit and the next patch version: the tag cannot be moved.
   - If it fails after pushing one image, publish the next patch version instead: a
     version is never published twice.
   - If it reports that a version does not name what it pushed, something else wrote to
     the package during the run. Do not deploy that version; find and remove the other
     writer, then publish the next patch version.
5. **Visibility,** at the first release only: GitHub creates the two packages private.
   Leave them private, and give the production host a token that may only read
   packages (`docker login ghcr.io`), or make them public in each package's settings.
   Decided: public ([OPS-003](project/DECISIONS.md#ops-003)).
6. **Check** what was published, by digest:

   ```sh
   docker pull ghcr.io/kottmans/nekomaru-server@<server digest>
   docker pull ghcr.io/kottmans/nekomaru-client@<client digest>
   docker inspect --format \
     '{{index .Config.Labels "org.opencontainers.image.version"}} {{index .Config.Labels "org.opencontainers.image.revision"}}' \
     ghcr.io/kottmans/nekomaru-server@<server digest> ghcr.io/kottmans/nekomaru-client@<client digest>
   ```

   Both lines name the version and the tagged commit.
7. **Record.** First check that the tag still names the commit the images carry, which
   step 6 printed; then create the GitHub release for the tag with the notes and the two
   digests, and note the release in STATUS. Production deploys those digests, never a
   tag ([DEPLOYMENT](DEPLOYMENT.md)).

   ```sh
   git ls-remote origin 'refs/tags/v1.0.0^{}'
   ```

<a id="limits"></a>

## Known limits

- Images are built for `linux/amd64` only.
- The workflow has been checked with actionlint, and its tag, ruleset and publication
  steps run locally: against a scratch registry and repositories, with stand-ins for
  GitHub's API and for Docker (T-040). On GitHub they first run with the first release
  tag. What GitHub's registry answers this run's token for a package not yet created is
  learnt then: a 404 lets the first publication go on; any other answer stops the run
  before it pushes anything.
- The ruleset check reads GitHub's documented answer for a ruleset; it has been run on
  examples of that answer, not on this repository's settings. The answer hides the
  bypass list from the workflow's token, so that the list is empty rests on the
  maintainer's check at step 3. The workflow refuses a bypass list it can see that is
  not empty, and a ruleset its own token may bypass. The tag is fetched again before
  each push; a change between that fetch and the push, possible only to someone who can
  change the ruleset, is caught by step 7's check.
- To build a release image locally with podman, pass `--no-cache`. On 2026-12-11 podman
  reused a cached label layer, so an image built from one commit carried an earlier
  commit's revision. The workflow does not need it: each run starts without a cache,
  and Docker treats a changed build argument as a cache miss.
