# COMPLETED_TASKS.md — Nekomaru

**Purpose:** Completed and cancelled tasks, with their outcome and evidence.
**Owner:** Planner; Implementer and Researcher for their own tasks
**Last updated:** 2026-12-09
**Update when:** A task closes or reopens, or a closed record needs a dated correction.

Historical record. Unfinished work is in [TASKS](TASKS.md). Each entry keeps its task ID and
heading; dated closure and correction sections follow the original entry.

---

<a id="t-001"></a>

## T-001 — Adopt the documentation convention and record the fork baseline

**Status:** Complete
**Completed:** 2026-12-09
**Owner:** Planner
**Phase:** 0
**Relevant context:** DOC-001, DEC-001 to DEC-004
**Review base:** `main@2c4686b8`
**Review record:** [reviews/T-001.md](reviews/T-001.md) — round 1 (head `91e9afbb`):
Changes requested; round 2 (head `309e776f`): Blocked on F002 pending a maintainer
decision. On 2026-12-09 the maintainer authorized a third focused pass after F002 is
corrected.
**Risk:** Low — documentation only; no code, build or behavior change
**Required checks:** relative links and anchors resolve; no production details or secrets
in the diff

### Scope

Create AGENTS, README, SECURITY, `docs/UPSTREAM.md` and the `docs/project/` set; record
the adoption, fork and baseline decisions; ignore handoff files.

### Acceptance criteria

- A fresh session can find the purpose, current phase, next task, canonical sources,
  role boundaries, required checks and Git rules from the repository alone.
- No upstream-owned file other than `README.md` and `.gitignore` changes.
- The diff contains no hostname, domain, address, path, email or credential belonging to
  the production deployment.
- An independent review of the project definition records no open blocking finding.

### Out of scope

Code, build or CI changes; running anything against production.

### Closure — 2026-12-09

**Outcome:** The documentation set, adoption record (DOC-001) and fork decisions (DEC-001
to DEC-004) are in place, with baseline privacy boundaries added during review.

**Reviewed range:** `2c4686b8..094c929f`. Independent review by Codex in fresh sessions,
three rounds, recorded in [reviews/T-001.md](reviews/T-001.md):

| Round | Head | Verdict |
|---|---|---|
| 1 | `91e9afbb` | Changes requested (F001, F002 blocking; F003, F004 Low) |
| 2 | `309e776f` | Blocked on F002 pending a maintainer decision; F001, F003, F004 resolved |
| 3 | `094c929f` | Approved; F002 resolved; F005 (Low) opened |

The maintainer authorized round 3 on 2026-12-09. Human acceptance of the approved head
has not been recorded.

**F005 disposition:** a non-blocking wording correction (token expiry "issued without an
expiration"; Gravatar transfer conditioned on the browser loading the avatar), applied in
this closure commit as completion synchronization in SECURITY.md, ARCHITECTURE §5a and
REQUIREMENTS §3. The commit after the approved head contains only that wording, this
record and coordination updates; reviewer verification of F005 is pending and may ride the
next review that covers these files.

**Checks:** relative links and anchors resolved at every round; whitespace and private-data
checks passed. No runtime checks apply to this documentation-only task.

**Limits carried forward:** account deletion on a database built by the migrations is
unverified (ARCHITECTURE §5a); the privacy decisions in REQUIREMENTS §3 remain the
maintainer's, due before the first Nekomaru deployment.
