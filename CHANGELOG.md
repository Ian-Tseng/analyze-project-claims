# Changelog

All notable changes to this project are documented here.

## [Unreleased]

## [0.18.6] - 2027-01-01

- Start `gh` in `problem_report.py` only through `resolve_executable`, so a
  `gh.exe` placed in an audited project folder is never run.
- `claim_gates.py`, `lifecycle_receipt.py`, `long_running_controller.py`,
  `record_scan.py`, `problem_report.py`, `update_policy.py` and
  `installation_analytics.py` print JSON with non-ASCII text as UTF-8, so a
  legacy console code page (for example cp950) no longer crashes them.
  `reconcile_component_map.py` is unchanged on purpose (it is part of the
  hashed component-evidence engine); `managed_fleet.py` and
  `skill_quality_loop.py` do not get the UTF-8 change (`evidence_nomination.py`
  already printed UTF-8). `claim_gates.py` and `lifecycle_receipt.py` fall back
  to a stdlib-only reconfigure when run alone or with `-I`.
- `claim_gates.py`: an integer past Python's digit limit or JSON nested too
  deeply gives INCONCLUSIVE instead of a traceback.
- `problem_report.py` and `installation_analytics.py` put their own folder on
  `sys.path`, so the reporting and analytics services and the maintainer intake
  can still load them by file path.
- `claim_gates.py`: evidence that is not UTF-8 or cannot be read gives
  INCONCLUSIVE, as `claim-gates.md` says; a BLOCKED gate whose own checks
  failed now says so in its suggestion.
- Start `gh` without a console window (`run_hidden`), and refuse HTTP redirects
  for requests that carry an analytics or report token.
- The `Stop` hook gives up the quality-store lock after 2 seconds instead of
  outliving the 5-second hook budget; the POSIX lock also waits with a deadline.
  A busy store stays silent; any other store error prints only its error code
  to stderr, and the hook still exits 0.
- Documentation: the fleet quickstart is linked by URL, the coordinator command
  uses `<python-3> <skill-root>/scripts/...`, and `enable` is described as it
  behaves.

## [0.18.5] - 2026-12-14

- Make the Windows Codex `Stop` hook start Python under Codex's elevated
  sandbox. Codex runs plugin hooks as the sandbox user (`CodexSandboxOffline`),
  whose per-user `py` launcher registry is empty, so `py -3` printed "No
  Installed Pythons Found!" and every session still ended with "hook: Stop
  Failed" (observed with Codex CLI 0.177.4 and v0.18.4). `commandWindows` now
  runs `%ANALYZE_PROJECT_CLAIMS_PYTHON%` when that variable is set and `py -3`
  otherwise. Codex passes the user's environment to the hook, so setting the
  variable once to an interpreter the sandbox user can run (for example a
  per-user Anaconda `python.exe`) fixes it. The POSIX `command` and the hook
  logic are unchanged. The hook hash changes, so Codex asks for the hook to be
  trusted again.
- `tests/test_plugin_bundle.py` also runs the receipt lifecycle in both Codex
  launch forms with the override set and `py` removed from `PATH`; those runs
  fail on the v0.18.4 command.

## [0.18.4] - 2026-12-13

- Fix the Windows Codex `Stop` hook again. Codex CLI 0.175 runs plugin
  `commandWindows` hooks inside PowerShell (`[Console]::In.ReadLine() |
  <command>` under `-Command`), not through `cmd.exe` argv quoting as v0.18.3
  assumed. PowerShell could not parse the v0.18.3 command, so every session
  still ended with "hook: Stop Failed". The command is now
  `cmd --% /d /c py -3 "%PLUGIN_ROOT%\...\skill_quality_loop.py" ...`, which
  parses in PowerShell (stop-parsing token) and in `cmd.exe /C "<command>"`.
  The POSIX `command` and the hook logic are unchanged. The plugin hook hash
  changes, so Codex asks for the hook to be trusted again.
- `tests/test_plugin_bundle.py` runs the full receipt lifecycle through both
  launch forms Codex uses on Windows, the PowerShell environment-executor
  wrapper and `cmd.exe /C "<command>"`, in directories whose names contain
  shell metacharacters. The PowerShell case fails on the v0.18.3 command.

## [0.18.3] - 2026-12-13

- Fix the Windows Codex `Stop` hook. Codex runs `commandWindows` as
  `cmd.exe /C <command>` with the command as one argument, so standard
  argument quoting escaped its embedded double quotes as `\"`, which `cmd.exe`
  does not understand. Python received a broken `-c` string and every session
  ended with "hook: Stop Failed" (`SyntaxError: unterminated string literal`).
  The Windows command now has no double quotes and its `-c` body no spaces; it
  still reads `PLUGIN_ROOT` and `PLUGIN_DATA` only from the environment. The
  POSIX `command` is unchanged. The plugin hook hash changes, so Codex asks
  for the hook to be trusted again.
- `tests/test_plugin_bundle.py` now runs the hook the way Codex does
  (`[COMSPEC, "/d", "/c", commandWindows]`) through directories whose names
  contain shell metacharacters, and checks that the Windows command has no
  double quotes. Both checks fail on the 0.18.2 command. The PowerShell
  `-Command` case is removed: Codex does not run `commandWindows` through
  PowerShell, and the new command is not PowerShell syntax.

## [0.18.2] - 2026-12-13

- Route recommended next actions to specialist skills. A new
  `references/skill-routing.md` maps each recommended action to the installed
  skill that owns that kind of work (debugging, code review, security, QA,
  plan review, experiment monitoring, manuscript checks, shipping). The skill
  invokes it when the user asked for the work or project instructions say to
  route, and the action is within current authority; otherwise it names the
  skill and the exact request. The handoff brief carries claim IDs, evidence,
  success and failure signals and authority. A routed result is new evidence,
  not acceptance. Routing never widens authority, is one hop only, routes each
  action at most once and does not continue the repair loop.
- The return's next-action item now includes its skill handoff, and the
  description names handing an action to a matching installed skill. The
  `SKILL.md` body stays at 499 lines. Adds `tests/test_skill_routing.py`.

## [0.18.1] - 2026-11-26

- Fix the Windows quality-loop state lock. `msvcrt.LK_LOCK` gives up after ten
  one-second retries, so a command queued behind another for longer than that
  exited 2 with `QUALITY_COMMAND_FAILED` (`[Errno 13]`). The lock now polls a
  non-blocking lock until a 60-second deadline and then reports the new
  `QUALITY_STATE_BUSY` error; it unlocks only after a successful acquire. Adds
  Windows regression tests for waiting past ten seconds and for the busy
  error, and makes the cross-process CLI tests report child stdout and stop
  remaining children before temporary-directory cleanup.
- Fix a fresh-directory lock race on Windows. Each process that found an empty
  lock file wrote a placeholder byte; if another process had already locked
  byte 0, that write failed with `[Errno 13]`. The quality-loop store, update
  policy and long-running controller locks no longer write to their lock
  files (locking past end-of-file is valid). A deterministic regression test
  fails on the previous code; a fresh-directory stress run went from 2 failing
  rounds in 150 to 0 in 600.
- Trim the `SKILL.md` body below 500 lines: shorten the skill-quality section
  to a pointer to `references/skill-quality-loop.md` (which gains the
  attempt/cycle authority sentence), remove a duplicated analytics sentence,
  and compress the update routing list. No rule was removed.

## [0.18.0] - 2026-11-26

- Add claim gates: `scripts/claim_gates.py` builds one gate per material claim
  from a claims file or v2 scan record, freezes the gate digest before results
  are inspected, and evaluates declared evidence (`file_exists`, `sha256`,
  `json_value`, `json_compare`, `jsonl_count`) under the project root.
  Prerequisite gates block dependents, failed checks outweigh missing evidence,
  post-freeze revisions need a recorded reason, and receipts bind evidence-file
  digests. Outcomes are reviewable claim-status suggestions only. Adds
  `references/claim-gates.md`, `references/claim-gates.schema.json`,
  `assets/claim-gates-claims.template.json` and `tests/test_claim_gates.py`.

## [0.17.2] - 2026-10-18

- Add stable objective labels, claim roles, evidence-based completion criteria,
  dependency tracking and criterion revision history. Keep investigation outcomes
  separate from claim support and parent completion from component completion.

- Add a bounded prior-work reconciliation guide before blocker reports, repeat
  tasks or renewed requests; preserve accepted scope, consumed authority and
  unresolved integration or freshness deltas.
- Align prose-only guidance validation with decision walkthroughs without
  claiming automated behavioral enforcement.

## [0.17.1] - 2026-10-12

- Capture native Windows junction-test command output as bytes so localized
  diagnostics do not break UTF-8-mode tests; keep the actual rejection checks.

- Clarify complete descriptor/runner preparation, meter lifetimes and genuine
  provenance before bounded validation handoffs.
- Account for review-induced history growth and terminal closure without
  resetting existing limits or adding approval loops.
- Distinguish tested components and installed guidance from actual product
  consumers and retained controller contracts.

- Reduce repeated preparation overhead with complete agent handoffs, prospective
  inventory bounds, exact source-to-test pin checks and dispatch recovery.

## [0.17.0] - 2026-10-06

- Add an opt-in executable native-host coordinator with a public provider CLI,
  durable result harvesting, role-compatible reuse and verified close handling.
- Preserve assignment ownership and start acknowledgements across recovery;
  replay saved results through validation and reserve reviewer capacity when
  surplus completed workers coexist with running work.
- Bind the coordinator source to the reviewer contract and add 24 lifecycle
  regression cases, including the public CLI and independent adverse repros.
- Keep native provider integration and resource release explicit: installation
  alone does not activate a provider or create an unavailable close operation.

## [0.16.0] - 2026-10-06

- Default authorized delegated goals to reusable agent pools; preserve explicit
  serialized mode and conservatively lock unknown action scopes.
- Automatically migrate legacy delegated journals at an eligible durable dispatch
  boundary, retaining history, worker identities, holds and cumulative budgets.
- Require global claims review after migration; defer active tokens and retain
  pauses, terminal goals, failed-review limits and honest migration blockers.

## [0.15.2] - 2026-10-06

- Add session-recovery guidance separating command parsing, front-end exit,
  thread-writer ownership and actual reviewer-capacity recovery.
- Clarify owner-requested handoffs while preserving existing controllers,
  pending reviews, source freshness, cumulative allowances and other jobs.
- Keep installation and active-session discovery distinct; this documentation
  update does not implement host release or controller migration.

## [0.15.1] - 2026-10-05

- Resolve Windows receipt-hook paths inside Python so the same command works
  under native PowerShell and Command Prompt. Preserve receipt validation,
  private state, timeout and outbound boundaries.
- Exercise the real hook through both Windows shells, including paths that
  contain spaces and shell metacharacters.

## [0.15.0] - 2026-10-04

- Add opt-in concurrent agent-pool goals with scoped evidence and claim locks,
  durable dispatch intents, independent per-unit reviews and goal-directed refill.
- Reuse finished native identities only after a fresh quiescence observation;
  retain worker/reviewer separation, recovery history, holds and finite budgets.
- Preserve existing serialized goals and journals. Add behavioral/CLI regressions
  and a reproducible CPU-subprocess benchmark with explicit performance limits.

## [0.14.1] - 2026-10-02

- Accept authoritative component-map reference identifiers independently from
  strict recorder-owned IDs; retain text-safety and exact membership checks.
- Keep append/verify report links stable across directory aliases.
- Add native init-to-validate guidance and synthetic identifier, path-safety,
  rendering and alias regressions.

## [0.14.0] - 2026-10-01

- Journal native spawn reservations and results, including explicit recognition
  of a confirmed `agent thread limit reached` rejection.
- Bound spawning to `max_spawn_attempts` (default 3 total calls per token).
  Require fresh capacity evidence before retry; recover uncertain or existing
  agents without duplicate spawning, including after coordinator restart.
- Preserve pending requests, work/repair budgets, pauses, evidence and required
  separate claims review. Host close capability and actual capacity remain
  external prerequisites; the controller does not launch or close agents.

## [0.13.0] - 2026-10-01

- Add `agent-cleanup` planning from fresh native host observations and recorded
  token results. Retain live, unknown, unrecorded and unresolved execution.
- Require result harvesting before host resource release, immediate rechecks and
  verified close outcomes. Explicitly report hosts without a close capability.
- Preserve evidence, journal history, repair budgets and pending claims review;
  cleanup planning does not close agents or delete files itself.

## [0.12.0] - 2026-10-01

- Clarify evidence-guided work for parent, planner, worker and reviewer roles:
  provisional claims may guide investigation and negative results update claims
  and dependent plans. Pending review is distinct from missing support.
- Default new controller configurations to 32 repair cycles and enforce explicit
  `max_repair_cycles` values. Old journals without the field retain their original
  three-cycle cap; restarts and plan/goal revisions cannot replenish it.
- Define evidence-based prospective +16 budget adjustments after three progressing
  cap hits among five comparable audits. This is coordinator guidance, not an
  automatic background tuner or a way to extend an exhausted running attempt.

## [0.11.0] - 2026-10-01

### Added

- Optional durable long-running controller and sequential
  claim-guided subagent mode. Actual host delegation routes every substantive work
  outcome to claims review before dependent work continues.
- Source-bound claim updates, counterevidence dispositions, dependency closure,
  derived reports, and sampled CURRENT/STALE/UNKNOWN freshness independent of
  recorded claim decisions and completion.
- Portable instructions, source provenance, deterministic regressions, and a
  copied-package lifecycle fixture. No background service, automatic evidence
  acceptance, scientific benefit or review-accuracy improvement is implied.

### Fixed

- Reject evidence and report-directory reparse points using filesystem metadata,
  including Windows Python 3.10 where `Path.is_junction` is unavailable.
- Keep the synthetic nomination walkthrough runnable after skill updates by
  creating a fresh test-owned copy, preserving frozen fixtures and real map
  acceptance. Prerecorded review still requires exact synthetic content.


## [0.10.0] - 2026-09-16

### Added

- T5 runnable synthetic example with support, counterevidence and context,
  Windows/POSIX commands, explicit prerecorded review, and fresh-process tests.
- T6 relocatable 0.10.0 package with internal finder, closed contracts,
  templates, reference guide and repository compatibility entrypoint. Copied
  package execution is checked separately. Exact map acceptance, unchanged
  reconciliation and formal verification are separate native gates; dated
  results are retained in validation receipts. Publication and installed
  activation retain their own evidence requirements.
- T7 independent-label and paired-human-timing protocol with a 20-row intake
  template. No pilot measurements or usefulness conclusions are claimed.

- T4 shared guarded reads, ancestor identity checks, hard-link exclusions,
  verified exclusive publication, adversarial regressions, and a platform-byte
  probe. All six Windows/Linux/macOS x Python 3.10/3.12 test and byte-probe
  cells passed. Release-map preflight is a separate gate whose result is bound
  to the exact source snapshot.
  Added cross-stage lessons and future-stage review checkpoints.

- T3 reviewed claim/component candidate compilers and explicit provenance-checked
  payload handoffs. Native reconcile and v2 validate/append accept all-or-none
  expected-map identities plus an optional exact-input digest; append/reconcile
  recheck the map before writes. Development engine/package identities rebuilt;
  historical examples preserved. Release, map acceptance and pilot outcomes
  retain separate evidence and authority requirements.

- T2 development CLI for local evidence preflight, nomination, inspection, and
  deterministic verification, with bounded reads and exclusive artifact creation.
  Installation and release remain separate authorized operations.

- Frozen T1 evidence-nomination development contracts: five closed schemas,
  templates, identity and policy rules, synthetic golden fixtures, and contract
  regressions. T2/T3 implement runtime search and adapters; the human usefulness
  pilot has not run.

- Preserved the approved search-assisted claim maintenance plan with its
  implementation tasks tracked in that plan, and restored dated v0.9.0 post-release
  evidence and receipt-bound publication documentation.

- Add a portable review-and-learning guide for bounded inconsistency rechecks,
  evidence-linked lessons, and validated promotion into project Markdown,
  decision flows, or reusable workflows.
- Route substantive skill use to the guide while preserving read-only scope,
  existing evidence authority, uncertainty, and stricter repair-attempt limits.

## [0.9.0] - 2026-08-28

### Added

- Add content-free `SkillOutcomeReceipt` v2 context for capability,
  invariant, and environment identity while retaining exact v1 parsing.
- Add advisory, cross-version problem signatures whose untrusted clusters
  cannot deduplicate, reopen, authorize, or trigger work.
- Add a closed evaluation-manifest contract and an explicitly
  `INCONCLUSIVE` synthetic manual-pilot scaffold.
- Add a separate digest-bound evaluation-result contract and state-free
  validator that recompute summaries and `PASS`/`FAIL`/`INCONCLUSIVE` from
  exact fixture coverage and frozen thresholds.

### Changed

- Make the exact receipt digest the intake proposal identity and store analyzer
  versions as bounded child analysis revisions.
- Preserve `no_issue` replay semantics with a bounded, expiring local
  tombstone and migrate existing v1 local proposal state on read.
- Freeze learning-loop terminology and keep evaluation, repair attempts,
  publication, activation, and observed recurrence as separate authorities.

### Evidence boundary

- Focused contract tests prove v1/v2 parsing, local migration, replay,
  tombstones, and manifest/result fail-closed behavior. The representative 10-20
  receipt pilot, model evaluation, improvement, trusted controller, and
  installed activation remain pending. Version 0.9.0 was published from exact main commit
  `f8447b95e2e50c09c7a960582efdca0e29c37ce2` after the six-cell GitHub Actions
  matrix passed; the bounded lifecycle observation is retained in
  [`validation/v0.9.0-public-release-receipt.json`](validation/v0.9.0-public-release-receipt.json).

## [0.8.3] - 2026-08-25

### Changed

- Add a bounded owner-side convergence loop to both managed-repair paths: one
  isolated agent invocation may perform at most three repair-and-recheck
  cycles and stops early when no material same-scope finding remains.
- Stop safely on repeated findings, unchanged or previously seen candidate
  identities, oscillation, forbidden scope, missing external evidence, an
  owner decision, or the cycle limit.
- Keep skill invocation, quality receipts, issues, workflows, publication,
  merge, release, and installed updates non-recursive and separately
  consent- or owner-gated.

## [0.8.2] - 2026-08-21

### Fixed

- Raise the bounded Codex `Stop` hook timeout from one to five seconds after
  a fresh Windows activation showed the host wrapper timing out even though
  the same no-op receipt completed locally in 251 ms.
- Preserve the hook's local-only, content-free, at-most-one-continuation, and
  no-outbound-action boundaries while adding a regression test for the exact
  deployed timeout.

## [0.8.1] - 2026-08-20

### Changed

- Route each consent-gated, enum-only skill-quality contribution to the
  originating `Ian-Tseng/<producer-repository>` instead of a fixed central
  issue tracker.
- Bind preview validation, GitHub visibility checks, issue creation, returned
  issue URLs, and owner intake to the same producer repository.
- Preserve local-only defaults, exact preview approval, separate public
  visibility confirmation, one-use replay protection, and post-create
  uncertainty handling.
- Give configuration-only managed-repair authorizations the same two-hour
  expiry field as live authorizations so hosted dry-run summaries complete.

## [0.8.0] - 2026-08-20

### Added

- A closed, content-free `SkillOutcomeReceipt` contract and portable CLI that
  validate compatible producer results and create deterministic local quality
  proposals.
- A private, bounded, atomic, replay-safe proposal store with concurrency,
  expiry, recursion, and hook-input guards.
- An optional repository-root Codex plugin with one bounded `Stop` adapter and
  a personal marketplace entry; explicit consumption remains the portable
  fallback.
- Exact, two-step, public-visibility-aware owner contributions that carry only
  enum and package identity fields, plus fail-closed maintainer intake.
- Read-only update-authority diagnostics for duplicate, manual, standalone,
  and plugin-managed installations.
- A reusable managed skill-quality guide and other-PC Claude validation
  checklist.
- One-use contribution delivery state, cross-process replay coverage, safe
  absolute GitHub CLI resolution, queue reclamation, and future-time rejection
  so the feedback loop remains bounded under failure and replay.

### Changed

- Component reconciliation now treats skill, mapper, scope, objective, and
  authority identity drift as promotable map drift.
- The embedded component-evidence engine is v1.3.0 and has a deterministic
  `build-self --write` release command.
- CI now requires formal accepted-map preflight; agent-maintainer candidates
  remain map-pending until exact owner reconciliation and acceptance.
- `SKILL.md` uses progressive disclosure while preserving the audit, formal
  evidence, lifecycle, reporting, analytics, update, and safety boundaries.
- `no_issue` remains a true no-op, active leases cannot be bypassed, expired
  receipts cannot starve newer work, dismissed proposals free bounded
  capacity, and consume reports its success state without overwriting it.

### Evidence boundary

- Local schemas, fixtures, replay/concurrency behavior, plugin structure, and
  plugin validation are tested. Live Codex continuation and Claude runtime
  invocation remain unobserved until their dated E2E logs say otherwise.

## [0.7.1] - 2026-08-15

### Changed

- Explicit `check-now` requests now honor existing automatic-update consent:
  `auto` performs immediate verified replacement, while all other modes remain
  read-only and preserve their stored policy.

## [0.7.0] - 2026-08-14

### Added

- Evidence-bound scan-record v2 with explicit claim, evidence, binding, limitation,
  accepted-map, and strongest-safe-claim identities.
- Append-only JSON records, deterministic Markdown reports, drift verification,
  legacy-v1 migration drafts, and stable recovery errors.
- Read-only lifecycle verification receipt interpretation with digest-bound,
  non-recursive follow-up requests.
- Cross-platform tests for adversarial record edits, mutable external references,
  symlink and Windows junction boundaries, report recovery, and code-identity drift.

### Changed

- Accepted component maps now receive their full authoritative schema and semantic-ID
  validation before a v2 record can bind to them.
- External revisions must be a full 40- or 64-hexadecimal object ID, or include an
  artifact SHA-256 digest, to count as declared immutable.
- Persisted v2 records replay their normalized invariants and derived identities;
  recomputing the outer checksum alone cannot make a malformed record valid.

[0.9.0]: https://github.com/Ian-Tseng/analyze-project-claims/releases/tag/v0.9.0
[0.8.3]: https://github.com/Ian-Tseng/analyze-project-claims/releases/tag/v0.8.3
[0.8.2]: https://github.com/Ian-Tseng/analyze-project-claims/releases/tag/v0.8.2
[0.8.1]: https://github.com/Ian-Tseng/analyze-project-claims/releases/tag/v0.8.1
[0.8.0]: https://github.com/Ian-Tseng/analyze-project-claims/releases/tag/v0.8.0
[0.7.1]: https://github.com/Ian-Tseng/analyze-project-claims/releases/tag/v0.7.1
[0.7.0]: https://github.com/Ian-Tseng/analyze-project-claims/releases/tag/v0.7.0
