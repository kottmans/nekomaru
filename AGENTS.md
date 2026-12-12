# AGENTS.md — Nekomaru

**Purpose:** Repository instructions, roles and write boundaries.
**Owner:** Planner · **Maintainer:** Sean Kottman
**Last updated:** 2026-12-11
**Update when:** Permissions, ownership or repository-wide workflow changes.

This file is self-contained with the canonical documents it links. The
[adoption record](docs/project/DECISIONS.md#doc-001) pins the shared standard this layout
follows; routine work needs only this repository.

<a id="nk-project"></a>

## 1. What this project is

Nekomaru is a fork of [szurubooru](https://github.com/rr-/szurubooru), a self-hosted image
board, maintained for one small private collection shared with invited users. The
repository holds both deliverables of upstream szurubooru: the Python API server
(`server/`) and the browser client served by nginx (`client/`). Planned work repairs URL
importing (workstream NEKO-002) and gives the instance its own homepage and visual
identity (NEKO-001). The companion browser extension lives in a separate repository,
[nekomaru-importer](https://github.com/kottmans/nekomaru-importer).

Maturity is recorded in [STATUS](docs/project/STATUS.md). The code is currently upstream's
at the recorded baseline. Never describe planned behavior as implemented.

<a id="nk-context"></a>

## 2. Read before working

Read this file, the exact task in `docs/project/TASKS.md`, the current
`docs/project/STATUS.md`, and the sections that task links. Retrieve long records by ID or
heading instead of reading every document. Expand when the task or the evidence requires it.

| Subject | Canonical source |
|---|---|
| What the product must do | `docs/project/REQUIREMENTS.md` |
| Technical design, boundaries, data flow | `docs/project/ARCHITECTURE.md` |
| Why a direction was chosen | `docs/project/DECISIONS.md` |
| Phases and exit criteria | `docs/project/IMPLEMENTATION_PLAN.md` |
| Unfinished work | `docs/project/TASKS.md` |
| Closed work | `docs/project/COMPLETED_TASKS.md` |
| Current state, blockers, unverified items | `docs/project/STATUS.md` |
| Required checks and review policy | `docs/project/TESTING.md` |
| Review records | `docs/project/REVIEWS.md` and `docs/project/reviews/` (created with the first formal review) |
| Upstream baseline, sync procedure, upstream issue register | `docs/UPSTREAM.md` |
| Security policy and known weaknesses | `SECURITY.md` |
| Setup and commands | `docs/DEVELOPMENT.md` |
| Procedures for operating an instance | `docs/OPERATIONS.md`; the tools they use in `ops/` |
| Releasing and deploying | `docs/RELEASE.md`, `docs/DEPLOYMENT.md` and `deploy/` |
| Browser-visible behavior of new pages | `docs/WEB_SPEC.md` |
| HTTP API contract | `doc/API.md` (upstream-owned) and the server routes themselves |
| Database schema | The Alembic migrations in `server/szurubooru/migrations/` |
| Build and container configuration | `server/Dockerfile`, `client/Dockerfile`, compose files; the development instance in `dev/` |

<a id="nk-roles"></a>

## 3. Roles

Capability roles are authoritative; the tool assignment below is the current convention
and may change without changing the roles.

| Holder | Capability roles |
|---|---|
| Sean Kottman | **Maintainer:** product direction, durable decisions, risk acceptance, approval of merges and pushes, and every action on the production instance |
| Claude Code | Planner, Researcher, Implementer, Documentation Maintainer |
| Codex | Reviewer |

Review is a **distinct pass by a different agent or by the maintainer**. Whoever
implemented a change never records its approval. Release Manager and Coordinator /
Integrator are not defined until there is a release process or parallel work.

<a id="nk-ownership"></a>

## 4. File ownership

| Role | May update | Must not update without explicit instruction |
|---|---|---|
| Planner | `AGENTS.md`, `SECURITY.md`, `docs/UPSTREAM.md`, `docs/OPERATIONS.md`, `docs/DEPLOYMENT.md`, `docs/RELEASE.md`, `docs/WEB_SPEC.md`, and in `docs/project/`: REQUIREMENTS, ARCHITECTURE, DECISIONS, IMPLEMENTATION_PLAN, TASKS, COMPLETED_TASKS, STATUS | Source, tests, dependency manifests, build and CI configuration |
| Researcher | `docs/UPSTREAM.md` (the issue register); its own task's entry in TASKS, COMPLETED_TASKS and STATUS | Source; REQUIREMENTS, ARCHITECTURE, DECISIONS |
| Implementer | Source, tests, scripts, migrations, dependency manifests, build, compose and CI configuration, TASKS, COMPLETED_TASKS, STATUS; TESTING and DEVELOPMENT for the checks, commands and prerequisites the change introduces | REQUIREMENTS, ARCHITECTURE, DECISIONS, IMPLEMENTATION_PLAN |
| Reviewer | The assigned review record and its index link, `docs/project/TESTING.md`, test files, TASKS (approved follow-ups only) | Reviewed source, unless asked to fix findings |
| Documentation Maintainer | `README.md`, `docs/DEVELOPMENT.md`, navigation, metadata, cross-links | Product or architecture meaning; dated findings |

**A task's acceptance criteria are explicit instruction.** When they name a specific edit
outside the owner's column, the owner makes exactly that edit and nothing wider. Recording
the maintainer's acceptance of a decision and maintaining the effective-decision index stay
with the Planner. Otherwise, an Implementer or Researcher who finds that a requirement or
the architecture must change stops that part of the work and reports it.

<a id="nk-authority"></a>

## 5. Authority order

Resolve conflicts about the product in this order: direct current maintainer instruction;
requirements; accepted decisions including their amendments; architecture; implementation
plan; tasks; status; existing code; generated documents. Code records actual behavior, not
approval of that behavior. Report a conflict instead of resolving it silently.

This file governs how work is done. `TESTING.md` governs checks and review. They do not
compete with the product order above.

**Safety exception.** An instruction does not silently override §7. If a request would
expose private data or secrets, weaken an access control, touch the production instance,
or destroy stored data, report the conflict and ask before acting.

<a id="nk-history"></a>

## 6. Current truth and history

- Update current documents in place. Preserve dated decisions, review findings, quoted
  commands and captured output as written; amend them with a dated entry.
- Handoffs, review requests, session notes and tool experiments are not committed. They
  live outside the repository. A durable record states the fact it needs and cites a
  commit, never a handoff.
- A task moves to `COMPLETED_TASKS.md` in the same update that closes it. Whoever closes
  the first task creates that file, with a header in the form of `TASKS.md`'s. `TASKS.md`
  holds unfinished work only. Task IDs are never reused.
- Upstream history before the baseline commit keeps its own format and is not rewritten.

<a id="nk-rules"></a>

## 7. Rules

**Scope.** Work only the assigned task. Report adjacent findings; do not fix them in
passing. A finding becomes a task only under the threshold in
[TESTING §7](docs/project/TESTING.md#review-policy).

**Upstream boundary.** This is a fork; keeping upstream merges cheap is a requirement.

- Leave upstream-owned files in place: `LICENSE.md`, `doc/`, the source layout, and the
  upstream lint and format configuration. Nekomaru documentation lives in `docs/`.
- Follow upstream conventions in code: black (79 columns), isort and flake8 for
  `server/`; prettier and eslint for `client/js/`. Prefer small, local diffs to upstream
  files over rewrites.
- Merging upstream is its own task, by merge commit, following
  [UPSTREAM](docs/UPSTREAM.md#sync-procedure). Never rebase `main`.
- The `upstream` remote is fetch-only. Nothing is offered upstream; the fork is maintained
  for its own use ([DEC-005](docs/project/DECISIONS.md#dec-005)).

**Production instance.** The production instance (its host, containers, database,
storage, network and access proxy) is outside the repository's authority. An agent never
connects to it or runs a command against it. When a production fact is needed, the agent
writes the read-only command and the maintainer runs it. Development and testing use the
isolated development instance only; production data is never copied to it without a
recorded maintainer decision.

**Access controls are invariants.** Never add an anonymous API bypass, a public media or
data endpoint, a privilege downgrade, or an exclusion from the deployment's access proxy
to make a feature work. New features respect szurubooru's privilege checks and each user's
content-safety preferences on the server, not only in the client.

**Private data and secrets.** The repository is public. Never commit, log or quote
production hostnames, domain names, IP addresses, host paths, user names or emails,
tokens, passwords, the server `secret`, `config.yaml`, `.env` files, database dumps or
media. Documentation uses placeholders. Test fixtures are synthetic.

**Outbound requests.** Code that fetches a URL supplied by a user or returned by a remote
service validates the scheme, resolved destination address, redirects, size and time
limits before connecting, and passes URLs to subprocesses only after a `--` separator.

**Dependencies.** Adding or upgrading a dependency needs a stated reason in the task
report. Prefer the platform, the standard library and existing dependencies. Pin versions
in anything that builds a released image.

**Git.**

- Work serially on `main`. Create no branch without a concrete need and the maintainer's
  agreement.
- Make commits cohesive, independently understandable and safe to revert. Never mix one
  task's work with another's.
- Use an imperative subject and a body that explains the behavior, defect or constraint.
  End with `Task: T-###` when the commit belongs to a task.
- Commit under the repository's configured identity, which is the maintainer's. No AI
  authors, co-author trailers or generated-with footers. A tool's default trailer is a
  misconfiguration to switch off, not a deviation to record.
- Commit only after the required checks have passed and coordination documents are
  updated. Do not push without the maintainer's instruction. Never force-push or rewrite
  published history.

**Uncertainty.** Label unverified claims. Never invent results, versions, dates or
measurements.

<a id="nk-validation"></a>

## 8. Validation and review

Required checks by change type and the review policy live in
[TESTING](docs/project/TESTING.md). Report what actually ran, with its result and limits.
Every task that changes behavior, build, CI or dependencies receives an independent
review of its exact base and head before it closes; nothing is pushed until that review
and the maintainer's approval.

<a id="nk-mode"></a>

## 9. Work mode

Serial. The integration branch is `main`. Parallel work is not open; opening it requires a
maintainer decision recorded in `DECISIONS.md` that covers branches, write sets and runtime
resource isolation.

<a id="nk-report"></a>

## 10. End-of-task report

State the task ID, what changed and why, the files touched, the checks run with their
actual results, what remains unverified, which documents were updated, and any follow-up,
assumption or risk the maintainer should know. A task handed to review also names its
exact base and head commits, the root cause when one was established, security and
compatibility implications, deployment impact, and the areas the reviewer should examine
most closely.
