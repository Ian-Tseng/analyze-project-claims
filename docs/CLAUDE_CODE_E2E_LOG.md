# Claude Code End-to-End Evidence Log

## v0.18.2 live-host result

**PASS FOR ONE LIVE SESSION - CLIENT DISCOVERY AND INVOCATION OBSERVED.** On
2026-12-13 (Asia/Taipei), the immutable public v0.18.2 release was installed
into the owner's real Claude Code user scope, not an isolated home. A running
Claude Code 2.1.321 session listed the skill with the v0.18.2 description and
invoked it from the installed path. This is the first recorded observation of
Claude client discovery and real invocation; earlier releases recorded both as
NOT OBSERVED. It covers one host and one session.

| Field | Observed value |
| --- | --- |
| Operating system | Microsoft Windows NT 10.0.26300, x64 |
| GitHub CLI | 2.97.0 (2026-07-31) |
| Claude Code | 2.1.321 |
| Release | `v0.18.2`, published 2026-12-13T04:25:57Z |
| Release commit | `a702322733a1a5f99868234adc52e459b9b865ca` ([PR #43](https://github.com/Ian-Tseng/analyze-project-claims/pull/43)) |
| Release state | GitHub immutable (`isImmutable: true`); `gh release verify v0.18.2` passed |
| Tag protection | Ruleset `Protect version release tags` active; update and deletion rules; no bypass actor; release immutability enabled before publication |
| PR CI | [Run 49065839652](https://github.com/Ian-Tseng/analyze-project-claims/actions/runs/49065839652): six passing jobs |
| Main CI | [Run 49066210417](https://github.com/Ian-Tseng/analyze-project-claims/actions/runs/49066210417): six passing jobs on the exact merge commit |
| Local tests | 588 run: 585 passed, 3 skipped; focused evidence-bound tests 45 passed |
| Install | `gh skill install Ian-Tseng/analyze-project-claims analyze-project-claims --agent claude-code --scope user`; unpinned |
| Installed path | `%USERPROFILE%\.claude\skills\analyze-project-claims` |
| Package digest | `bbab4238d9f50590e77e36a0ec129b8f9e7c360e69ef57c19ed30150ebeea47d` |

| Gate | Status | Direct observation |
| --- | --- | --- |
| Publish dry-run on released `main` | PASS | `Dry run complete.` with no warnings. |
| Claude-targeted install | PASS | One user-scope, unpinned copy; `package-version.json` reports 0.18.2. |
| Installed package integrity | PASS | `verify-package` returned `PACKAGE_VERIFIED` with the digest above. |
| Update rediscovery | PASS | `gh skill update analyze-project-claims --dry-run` returned `All skills are up to date.` |
| Claude client discovery | PASS (one session) | The running session's skill list showed `analyze-project-claims` with the v0.18.2 description ending "handing a recommended next action to the matching installed skill". |
| Real Claude invocation | PASS (one session) | The skill was invoked through the Skill tool and loaded from the installed path above. |
| Next-action routing | OBSERVED ONCE | A quick audit of the v0.18.2 release claims produced three next actions: one was invoked (`gstack-document-release`, which produced this entry), and two were recommended with no matching skill. One case does not establish routing reliability. |
| Consent-gated update maintenance | NOT AVAILABLE | `update_policy.py doctor` returned `NATIVE_GH_UNAVAILABLE`: `gh` is not on the script's trusted PATH, so automatic update checks do not run on this host. Manual `gh skill update` works. |
| Live replacement | NOT OBSERVED | No later version exists; an up-to-date dry-run does not install one. |
| Codex target | NOT OBSERVED | See [the Codex log](CODEX_PLUGIN_E2E_LOG.md). |

v0.18.2 adds `references/skill-routing.md`: after an audit, each recommended
next action is handed to the installed skill that owns that kind of work, or
named for the user when authority is missing. Routing never widens authority,
is one hop only and does not continue the repair loop.

## v0.18.1 public distribution result

**PARTIAL PASS - DISTRIBUTION E2E PASSED; RUNTIME NOT OBSERVED.** On
2026-11-26 (Asia/Taipei), the immutable public v0.18.1 release repeated the
v0.18.0 isolated distribution smoke below for both Claude Code and Codex
targets. Claude Code 2.1.321 was installed on the host but not run in the
isolated home.

| Field | Observed value |
| --- | --- |
| Operating system | Microsoft Windows NT 10.0.26300.0, x64 |
| GitHub CLI | 2.97.0 (2026-07-31) |
| Release | `v0.18.1`, published 2026-11-26T14:23:02Z |
| Release commit | `a684f87aeed58f4a9c5787df043ee82fdd537914` |
| Release state | GitHub immutable; `gh release verify v0.18.1` passed |
| Tag protection | Ruleset `Protect version release tags` active; update and deletion rules; no bypass actor |
| Main CI | [Run 45825338916](https://github.com/Ian-Tseng/analyze-project-claims/actions/runs/45825338916): six passing jobs on the exact merge commit |
| PR CI | [Run 45821806245](https://github.com/Ian-Tseng/analyze-project-claims/actions/runs/45821806245): three consecutive attempts, all six jobs passing each time |
| Scope and pin | user, unpinned, both targets |
| Package digest | `8d40d743827122900d5b93eff2058dbaca328ac7158e5e980d3c7caa5c800533` |

| Gate | Status | Direct observation |
| --- | --- | --- |
| Publish dry-run on released `main` | PASS | `Dry run complete.` with no warnings; the v0.18.0 skill-length warning is cleared. |
| Empty isolated registries | PASS | Both target-specific user lists returned `[]` before the smoke. |
| Claude-targeted install | PASS | One canonical v0.18.1 user-scope, unpinned entry under `.claude/skills`. |
| Codex-targeted control install | PASS | One canonical v0.18.1 user-scope, unpinned entry under `.codex/skills`. |
| Installed package integrity | PASS | Both installed copies returned `PACKAGE_VERIFIED` with the digest above. |
| Update rediscovery | PASS | `gh skill update analyze-project-claims --dry-run` returned `All skills are up to date.` |
| Claude client discovery | NOT OBSERVED | No Claude Code session was started in the isolated home. |
| Real Claude invocation | NOT OBSERVED | `/analyze-project-claims` was not run. |
| Live replacement | NOT OBSERVED | An up-to-date dry-run does not install a later version. |

v0.18.1 fixes the Windows quality-loop lock failures behind the intermittent
`test_cross_process_distinct_receipts_preserve_every_proposal` result recorded
under v0.18.0: the ten-second `msvcrt.LK_LOCK` retry limit and a
fresh-directory placeholder-byte write race. Both were reproduced locally
before the fix. Three consecutive green CI attempts and a 600-round local
stress run are evidence against recurrence, not proof of absence.

## v0.18.0 public distribution result

**PARTIAL PASS - DISTRIBUTION E2E PASSED; RUNTIME NOT OBSERVED.** On
2026-11-26 (Asia/Taipei), the immutable public v0.18.0 release completed an
isolated user-scope install, registry listing, package verification, and
neutral-directory update dry-run for both Claude Code and Codex targets.
Claude Code 2.1.321 was installed on this machine, but no session was started
in the isolated home, so client discovery and invocation were not observed.

### Environment and release identity

| Field | Observed value |
| --- | --- |
| Operating system | Microsoft Windows NT 10.0.26300.0, x64 |
| GitHub CLI | 2.97.0 (2026-07-31) |
| Claude Code on host | 2.1.321 (not run in the isolated home) |
| Public source | `https://github.com/Ian-Tseng/analyze-project-claims` |
| Release | `v0.18.0`, published 2026-11-26T04:26:14Z |
| Release commit | `d78be13204328f5c65a2eaa680745032a95bc67a` |
| Release state | GitHub immutable; `gh release verify v0.18.0` passed |
| Tag protection | Ruleset `Protect version release tags` active; update and deletion rules for `refs/tags/v*`; no bypass actor |
| Main CI | [Run 45753152577](https://github.com/Ian-Tseng/analyze-project-claims/actions/runs/45753152577): six passing jobs, Windows, macOS, and Ubuntu on Python 3.10 and 3.12 |
| Requested agents | `claude-code` and `codex` |
| Scope and pin | user, unpinned |
| Claude path | `<isolated-home>\.claude\skills\analyze-project-claims` |
| Codex path | `<isolated-home>\.codex\skills\analyze-project-claims` |
| Package digest | `1ea9c07c89a6a405def9522a013c7876d57d9918619968778dcc59ace31d75b8` |

The smoke root set `USERPROFILE`, `HOME`, `HOMEDRIVE`, and `HOMEPATH` to one
disposable directory and ran from a neutral consumer directory inside it.
Before installation, both target-specific user lists returned `[]`. After
installation, the unfiltered list contained exactly one canonical v0.18.0
entry per target path.

### Observed gates

| Gate | Status | Direct observation |
| --- | --- | --- |
| Publish dry-run on released `main` | PASS | `Dry run complete.` One warning: skill body is 525 lines (recommended max 500). |
| Empty isolated registries | PASS | Both target-specific user lists returned `[]` before the smoke. |
| Claude-targeted install | PASS | One canonical v0.18.0 user-scope, unpinned entry appeared under `.claude/skills`. |
| Codex-targeted control install | PASS | One canonical v0.18.0 user-scope, unpinned entry appeared under `.codex/skills`. |
| Installed package integrity | PASS | Both installed copies returned `PACKAGE_VERIFIED` with the digest above. |
| Update rediscovery | PASS | `gh skill update analyze-project-claims --dry-run` returned `All skills are up to date.` |
| Claude client discovery | NOT OBSERVED | No Claude Code session was started in the isolated home. |
| Real Claude invocation | NOT OBSERVED | `/analyze-project-claims` was not run. |
| Live replacement | NOT OBSERVED | An up-to-date dry-run does not install a later version. |

Pre-release CI on PR #39 failed once on Windows / Python 3.12 in
`test_cross_process_distinct_receipts_preserve_every_proposal` (child exit 2,
then `WinError 32` on `quality-loop.lock` during temp cleanup) and passed on
rerun. The same test failed on `main` in run 45627391960, so it is recorded as
an existing intermittent failure, not a v0.18.0 regression or a fix.

## v0.7.0 public distribution result

**PARTIAL PASS - DISTRIBUTION E2E PASSED; RUNTIME NOT OBSERVED.** On
2026-08-15 (Asia/Taipei), the immutable public v0.7.0 release completed an
isolated user-scope install, registry listing, package verification, and
neutral-directory update dry-run for both Claude Code and Codex targets.
Claude client discovery and invocation were not run because this machine had
no `claude` executable. The isolated Codex home was not authenticated, so it
also was not used as substitute runtime evidence.

### Environment and release identity

| Field | Observed value |
| --- | --- |
| Operating system | Microsoft Windows NT 10.0.26200.0, x64 |
| GitHub CLI | 2.97.0 (2026-07-31) |
| Public source | `https://github.com/Ian-Tseng/analyze-project-claims` |
| Release | `v0.7.0` |
| Release commit | `347b5a82b653771cce75e98b7803c23d6bec6fbb` |
| Release state | GitHub immutable; `gh release verify v0.7.0` passed |
| Tag protection | Active update-and-deletion rules for `refs/tags/v*`; no bypass actor |
| Main CI | Six passing jobs: Windows, macOS, and Ubuntu on Python 3.10 and 3.12 |
| Requested agents | `claude-code` and `codex` |
| Scope and pin | user, unpinned |
| Claude path | `<isolated-home>\.claude\skills\analyze-project-claims` |
| Codex path | `<isolated-home>\.codex\skills\analyze-project-claims` |
| Package digest | `9d486dacb7d740e71e17c45f0a7243e7ca3f0f161382d8131afc129bcde95186` |

The smoke root set `USERPROFILE`, `HOME`, `HOMEDRIVE`, and `HOMEPATH` to one
disposable directory. Before installation, both target-specific user lists
were empty. After installation, each list contained exactly one canonical
v0.7.0 entry at its target path.

### Observed gates

| Gate | Status | Direct observation |
| --- | --- | --- |
| Public package preview | PASS | GitHub CLI fetched and rendered the canonical public source. |
| Empty isolated registries | PASS | Both target-specific user lists returned no installations before the smoke. |
| Claude-targeted install | PASS | One canonical v0.7.0 user-scope, unpinned entry appeared under `.claude/skills`. |
| Codex-targeted control install | PASS | One canonical v0.7.0 user-scope, unpinned entry appeared under `.codex/skills`. |
| Installed package integrity | PASS | Both installed copies returned `PACKAGE_VERIFIED` with the digest above. |
| Update rediscovery | PASS | A neutral-directory `gh skill update analyze-project-claims --dry-run` returned `All skills are up to date.` |
| Claude client discovery | NOT OBSERVED | No `claude` executable was available on this machine. |
| Real Claude invocation | NOT OBSERVED | `/analyze-project-claims` was not run. |
| Isolated Codex invocation | NOT OBSERVED | The isolated `CODEX_HOME` reported `Not logged in`. |
| Live replacement | NOT OBSERVED | An up-to-date dry-run does not install a later version. |

The release identity is supported by [GitHub release
v0.7.0](https://github.com/Ian-Tseng/analyze-project-claims/releases/tag/v0.7.0),
the six-job [main CI
run](https://github.com/Ian-Tseng/analyze-project-claims/actions/runs/31817785877),
the version-bound [v0.7.0 package
manifest](https://github.com/Ian-Tseng/analyze-project-claims/blob/v0.7.0/skills/analyze-project-claims/references/package-manifest.json),
the formal validation
[record](../validation/history/20260814T155937638082Z-c36faabe.json), and its
derived human-readable
[report](../validation/reports/20260814T155937638082Z-c36faabe.md).

### Complete the runtime gate on another PC

Run these commands in a clean user environment on the machine that has an
authenticated Claude Code installation:

```powershell
gh skill install Ian-Tseng/analyze-project-claims `
  skills/analyze-project-claims/SKILL.md `
  --agent claude-code `
  --scope user

gh skill list --agent claude-code --scope user `
  --json skillName,sourceURL,scope,version,pinned,path

gh skill update analyze-project-claims --dry-run
claude --version
claude
```

In the fresh Claude Code session, run `/skills`, confirm the exact
`analyze-project-claims` name, then invoke `/analyze-project-claims` on a
disposable non-sensitive fixture. Append the Claude version, operating system,
command, bounded output, and exit result here. Do not rewrite this observation.
A live replacement still requires a later immutable release and a separate
before/after invocation test.

## Historical v0.6.2 result

## Result

**PARTIAL PASS - RUNTIME NOT OBSERVED.** On 2026-08-13, the public v0.6.2
package completed a Claude Code-targeted managed install, registry listing,
manifest verification, and update dry-run in an isolated Windows user home.
Claude client discovery, invocation, and live replacement were not run because
this machine had no Claude CLI or Claude authentication.

This is distribution and update-rediscovery evidence, not full Claude runtime
E2E evidence.

## Environment and identity

| Field | Observed value |
| --- | --- |
| Operating system | Windows |
| GitHub CLI | 2.97.0 (2026-07-31) |
| Public source | `Ian-Tseng/analyze-project-claims` |
| Installed release | `v0.6.2` |
| Release tree | `b660e74053a2b7a188319faa3ecce8e5aacc2be7` |
| Requested agent | `claude-code` |
| Scope and pin | user, unpinned |
| Installed path | isolated `%TEMP%` user home under `.claude/skills/analyze-project-claims` |
| Package digest | `7ceed9ccd383001ca687f3c2a47f0414244f2b3dcef72e371eccdca7aab63d6f` |

The isolated home was removed after the run. The real user `.claude` directory
was not modified.

## Observed sequence

From a neutral consumer directory with isolated `HOME` and `USERPROFILE`:

1. `gh skill install Ian-Tseng/analyze-project-claims skills/analyze-project-claims/SKILL.md --agent claude-code --scope user` succeeded.
2. `gh skill list --agent claude-code --scope user --json skillName,sourceURL,scope,version,pinned,path` returned exactly one canonical user installation at the Claude-specific path, version `v0.6.2`, unpinned.
3. The installed package's `update_policy.py verify-package` returned `PACKAGE_VERIFIED` with the digest above.
4. `gh skill update analyze-project-claims --dry-run` rediscovered the install and reported that all skills were up to date.

| Gate | Status | Evidence boundary |
| --- | --- | --- |
| Portable metadata | PASS | Static compatibility only. |
| Public Claude-targeted install | PASS | Proves GitHub CLI distribution to the Claude path. |
| Registry identity | PASS | Proves source, version, scope, pin, and path metadata. |
| Installed payload integrity | PASS | Proves manifest-declared bytes. |
| Update rediscovery | PASS | Dry-run only; no replacement occurred. |
| Claude client discovery | NOT OBSERVED | `/skills` was not run. |
| Real Claude invocation | NOT OBSERVED | `/analyze-project-claims` was not run. |
| Live replacement | NOT OBSERVED | Requires authenticated runtime and a later release candidate. |

## Publisher-directory diagnostic

An earlier dry-run launched inside the publisher checkout found the valid user
installation but also warned that the checkout's project copy lacked GitHub
metadata. Repeating the same test from a neutral consumer directory removed the
warning and returned a single clean result. This confirms that update tests
must isolate consumer state from a publisher checkout; the first warning was
not a defect in the installed package.

## Remaining runtime gate

At the time of the run, `claude` was absent from `PATH`, the Claude credentials
file was absent, and `ANTHROPIC_API_KEY` was not set. To close the gate on an
authorized machine:

1. record the Claude Code version and start a clean authenticated session;
2. run `/skills` and capture discovery of `analyze-project-claims`;
3. invoke `/analyze-project-claims` on a disposable fixture and record the
   bounded result;
4. when a later immutable release exists, test replacement and prove only the
   next invocation loads it;
5. append those observations here without rewriting this historical result.

Until then, the safe claim is: managed Claude-targeted distribution and update
rediscovery passed on the recorded environment; Claude runtime behavior remains
unverified.

See [How to Validate a GitHub Skill Across Codex and Claude Code](MULTI_AGENT_SKILL_COMPATIBILITY_GUIDE.md)
for the reusable procedure and evidence vocabulary.
