# Codex Plugin Quality-Loop E2E Log

Status: v0.8.1 LIVE STOP INVOCATION FAILED; v0.8.2 CANDIDATE LOCALLY VALIDATED; SUCCESSFUL CONTINUATION NOT YET OBSERVED
Parent baseline: v0.7.1 / commit `2fdb33afe5db23827dabe9addf718bb6020176f1`

## Local evidence

- Repository-root plugin manifest and marketplace shape: tested.
- One `Stop` handler, no ignored matcher, five-second timeout: tested.
- `PLUGIN_ROOT` code location and `PLUGIN_DATA` private state: tested.
- Exact final-line marker extraction: tested.
- `stop_hook_active`, analyzer-origin, and depth guards: tested.
- Same session/turn produces at most one continuation response: tested.
- Receipt replay creates one proposal: tested.
- Sixteen concurrent replays create one proposal: tested.
- Oversized hook input is a no-op: tested.
- Offline fixture sends nothing: tested.
- Official local plugin validator: passed.

These checks do not prove that a released Codex host trusted the hook, invoked
it, accepted its continuation request, routed the continuation to the named
skill, or activated a plugin update.

## Required live record before automatic-Codex claims

Record:

1. Codex version, OS, plugin source and version;
2. marketplace installation and plugin enablement;
3. `/hooks` review and trust of the exact handler hash;
4. a disposable producer result ending in one valid receipt marker;
5. one continuation request and resulting local proposal;
6. replay, `stop_hook_active`, second matching hook, and veto recovery;
7. measured hook p50/p95 and maximum runtime;
8. plugin N to N+1 replacement and new-thread activation.

If routing or another hook prevents continuation, record
`CONTINUATION_NOT_OBSERVED`, preserve the receipt, and run explicit `consume`.
Do not describe that outcome as automatic analysis.

## 2026-08-21 v0.8.1 Windows live observation

- Host: Codex CLI 0.148.0 on Windows.
- Installed plugin: `analyze-project-claims` v0.8.1 from marketplace
  `ian-tseng-analyze-project-claims`, repository commit
  `f15311473e33d15f0ab9eee5a4bfca385ff4c5db`.
- A fresh interactive session discovered and invoked
  `audit-venue-submission` v0.1.1, whose final response ended in one valid
  content-free `no_issue` / `requested_action: none` receipt.
- Codex visibly started the plugin Stop hook, then reported
  `hook exited with code 1` under the one-second handler timeout.
- The exact installed hook script processed a fresh equivalent receipt in a
  controlled local run in 251 ms, returned `{}`, and exited 0.
- The live failure is bounded to the host wrapper path; it did not inspect a
  transcript or project file, create a proposal, or perform an outbound action.
- The v0.8.2 candidate raises only the synchronous local handler timeout to
  five seconds. Fresh installed-plugin activation must be observed before
  describing the regression as resolved.

## 2026-11-26 v0.18.0 Windows plugin installation

- Host: Codex CLI 0.172.0 on Windows NT 10.0.26300.0.
- Replacement: the marketplace was removed and re-added at `--ref v0.18.0`
  (previously commit-pinned at `cae3cca`, and before that at `8162e08` as
  0.17.2), then `codex plugin add` installed
  `analyze-project-claims@ian-tseng-analyze-project-claims`.
- `codex plugin list --marketplace ian-tseng-analyze-project-claims --json`
  showed version 0.18.0, installed and enabled. The old 0.17.2 cache directory
  was no longer present.
- The installed `skills/` tree is byte-identical to `git archive v0.18.0
  skills` (ignoring `__pycache__`), and `verify-package` returned
  `PACKAGE_VERIFIED` with digest
  `1ea9c07c89a6a405def9522a013c7876d57d9918619968778dcc59ace31d75b8`.
- `scripts/claim_gates.py --help` ran from the installed copy and listed
  `build`, `validate`, `freeze`, and `evaluate`.
- Not observed: `/hooks` trust of the v0.18.0 handler hash, a live Stop-hook
  receipt or continuation, and new-thread activation of the replaced plugin.

## 2026-11-26 v0.18.1 Windows plugin installation

- Host: Codex CLI 0.172.0 on Windows NT 10.0.26300.0.
- Replacement: the marketplace was removed and re-added at `--ref v0.18.1`
  (previously `v0.18.0`), then `codex plugin add` installed
  `analyze-project-claims@ian-tseng-analyze-project-claims`.
- `codex plugin list --marketplace ian-tseng-analyze-project-claims --json`
  showed version 0.18.1, installed and enabled; only the `0.18.1` cache
  directory remained.
- The installed `skills/` tree is byte-identical to `git archive v0.18.1
  skills` (ignoring `__pycache__`), and `verify-package` returned
  `PACKAGE_VERIFIED` with digest
  `8d40d743827122900d5b93eff2058dbaca328ac7158e5e980d3c7caa5c800533`.
- Not observed: `/hooks` trust of the v0.18.1 handler hash, a live Stop-hook
  receipt or continuation, and new-thread activation of the replaced plugin.

## 2026-12-13 v0.18.2 release

- Release: `v0.18.2` at `a702322733a1a5f99868234adc52e459b9b865ca`,
  published 2026-12-13T04:25:57Z, GitHub immutable, `gh release verify`
  passed. The README plugin instructions now point to `--ref v0.18.2`.
- Not observed: Codex plugin installation or replacement at `--ref v0.18.2`,
  `codex plugin list` showing 0.18.2, installed-tree comparison, `/hooks`
  trust of the handler hash, a live Stop-hook receipt or continuation, and
  new-thread activation. The installed Codex plugin, if any, remains at its
  previously recorded version until a separate install is observed.
- The v0.18.2 Claude Code live-host result is in
  [the Claude Code log](CLAUDE_CODE_E2E_LOG.md#v0182-live-host-result).

## 2026-12-13 v0.18.2 Windows plugin installation

- Host: Codex CLI 0.175.0 on Windows NT 10.0.26300.
- Replacement: the marketplace was removed and re-added at `--ref v0.18.2`
  (previously `v0.18.1`), then `codex plugin add` installed
  `analyze-project-claims@ian-tseng-analyze-project-claims`.
- `codex plugin list --marketplace ian-tseng-analyze-project-claims --json`
  showed version 0.18.2, installed and enabled; only the `0.18.2` cache
  directory remained.
- The installed `skills/` tree is byte-identical to `git archive v0.18.2
  skills` (ignoring `__pycache__`), and `verify-package` returned
  `PACKAGE_VERIFIED` with digest
  `bbab4238d9f50590e77e36a0ec129b8f9e7c360e69ef57c19ed30150ebeea47d`, the
  same digest as the Claude Code install.
- This supersedes the "Codex plugin installation ... not observed" line in the
  release entry above for installation only.
- Not observed: `/hooks` trust of the v0.18.2 handler hash, a live Stop-hook
  receipt or continuation, and new-thread activation or invocation in Codex.

## 2026-12-13 v0.18.2 Windows Stop-hook failure

- Host: Codex CLI 0.175.0 on Windows with the v0.18.2 plugin installed.
- Observed: every session ended with "hook: Stop" followed by
  "hook: Stop Failed".
- Cause: Codex runs `commandWindows` as `cmd.exe /C <command>` with the
  command as one argument. Standard argument quoting escaped the command's
  embedded double quotes as `\"`, which `cmd.exe` does not understand, so
  Python received a broken `-c` string and exited 1 with
  `SyntaxError: unterminated string literal`. Running the same list from
  Python reproduced it; PowerShell `-Command` and the raw command line that
  the 0.18.2 test used did not.
- Fix: v0.18.3 replaces `commandWindows` with a command that has no double
  quotes and whose `-c` body has no spaces. The hook logic is unchanged.
- Not observed here: a live Codex Stop event on the v0.18.3 hook.

## 2026-12-13 v0.18.3 Windows Stop-hook failure

- Host: Codex CLI 0.175.0 on Windows with the v0.18.3 plugin installed, the
  hook trusted in `/hooks` and enabled.
- Observed: every session still ended with "hook: Stop" followed by
  "hook: Stop Failed" about 0.3 s later. A logging `py.cmd` placed first on
  `PATH` was never called.
- Cause: Codex 0.175 runs plugin command hooks through its environment
  executor, which on Windows wraps the command as
  `[Console]::In.ReadLine() | <command>` in PowerShell `-Command`
  (`codex-rs/core/src/hook_environment_executor.rs` at `rust-v0.175.0`; a
  `cmd` shell is refused there). PowerShell cannot parse the v0.18.3 command
  (`Missing argument in parameter list`), so `py` never starts. The v0.18.3
  diagnosis that Codex used `cmd.exe /C` with argv quoting was wrong.
- Fix: v0.18.4 uses `cmd --% /d /c py -3 "%PLUGIN_ROOT%\...\skill_quality_loop.py"
  ... "%PLUGIN_DATA%\skill-quality" hook-stop`, which parses in PowerShell and
  in `cmd.exe /C "<command>"`. The hook logic is unchanged.
