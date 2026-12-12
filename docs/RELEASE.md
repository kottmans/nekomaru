# RELEASE.md — Nekomaru

**Purpose:** How a Nekomaru release is cut, published and recorded.
**Owner:** Planner
**Last updated:** 2026-12-11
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

<a id="steps"></a>

## Steps

1. **Ready.** `main` is pushed, its CI passed, and every task in the release is closed
   after its review (TASKS, COMPLETED_TASKS). Pinned versions are updated deliberately,
   before this step, with the suites run again ([DEVELOPMENT](DEVELOPMENT.md)).
2. **Notes.** Write the release notes: what changed for users and operators since the
   previous release, each schema migration (and whether going back needs the backup),
   new or changed configuration, and the steps of DEPLOYMENT that apply.
3. **Tag**, as the maintainer, on the commit of `main` to release; the tag must be
   annotated, or the workflow refuses it.

   ```sh
   git tag -a v1.0.0 -m "Nekomaru 1.0.0" <commit>
   git push origin v1.0.0
   ```

4. **Publish.** The tag starts `.github/workflows/release.yml`. It refuses a tag that is
   not `vMAJOR.MINOR.PATCH`, not annotated, not on `main`, or moved since the run
   started; runs the server suite; builds both images with the version, the commit and
   the commit's date; refuses, just before pushing, a version already in the registry;
   and pushes `ghcr.io/kottmans/nekomaru-server:<version>` and
   `ghcr.io/kottmans/nekomaru-client:<version>`. It never pushes `latest`. Its summary
   lists the two digests.
   - If it fails before pushing, fix the cause and re-run it; nothing was published.
   - If it fails after pushing one image, publish the next patch version instead: a
     version is never published twice.
5. **Visibility,** at the first release only: GitHub creates the two packages private.
   Leave them private, and give the production host a token that may only read
   packages (`docker login ghcr.io`), or make them public in each package's settings.
6. **Check** what was published, by digest:

   ```sh
   docker pull ghcr.io/kottmans/nekomaru-server@<server digest>
   docker pull ghcr.io/kottmans/nekomaru-client@<client digest>
   docker inspect --format \
     '{{index .Config.Labels "org.opencontainers.image.version"}} {{index .Config.Labels "org.opencontainers.image.revision"}}' \
     ghcr.io/kottmans/nekomaru-server@<server digest> ghcr.io/kottmans/nekomaru-client@<client digest>
   ```

   Both lines name the version and the tagged commit.
7. **Record.** Create the GitHub release for the tag with the notes and the two digests,
   and note the release in STATUS. Production deploys those digests, never a tag
   ([DEPLOYMENT](DEPLOYMENT.md)).

<a id="limits"></a>

## Known limits

- Images are built for `linux/amd64` only.
- The workflow has been checked with actionlint and its tag check and build steps run
  locally with podman; its registry steps first run with the first release tag (T-040).
- To build a release image locally with podman, pass `--no-cache`. On 2026-12-11 podman
  reused a cached label layer, so an image built from one commit carried an earlier
  commit's revision. The workflow does not need it: each run starts without a cache,
  and Docker treats a changed build argument as a cache miss.
