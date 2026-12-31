#!/usr/bin/env python3
"""CLI for bounded cross-skill receipts and local-only quality proposals."""

from __future__ import annotations

import argparse
import json
import os
import stat
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Sequence

from _internal.skill_quality import contract
from _internal.skill_quality import contribution
from _internal.skill_quality import attempt_contract
from _internal.skill_quality.store import QualityStore


ANALYZER_VERSION = "1.0.0"
MAX_HOOK_EVENT_BYTES = contract.MAX_ASSISTANT_MESSAGE_BYTES + 8192
# hooks/hooks.json gives the Stop hook 5 seconds; leave room for Python startup.
HOOK_LOCK_TIMEOUT_SECONDS = 2.0


def _read_bounded_json(path: Path, *, maximum_bytes: int, label: str) -> object:
    try:
        entry = path.lstat()
    except OSError as exc:
        raise contract.QualityError("EVALUATION_INPUT_INVALID", f"Cannot inspect {label}.") from exc
    reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    if stat.S_ISLNK(entry.st_mode) or bool(getattr(entry, "st_file_attributes", 0) & reparse_flag):
        raise contract.QualityError("EVALUATION_INPUT_INVALID", f"{label} must not be a link or reparse point.")
    if not stat.S_ISREG(entry.st_mode):
        raise contract.QualityError("EVALUATION_INPUT_INVALID", f"{label} must be a regular file.")
    if entry.st_size > maximum_bytes:
        raise contract.QualityError("EVALUATION_INPUT_TOO_LARGE", f"{label} exceeds its byte limit.")
    try:
        with path.open("rb") as handle:
            raw = handle.read(maximum_bytes + 1)
    except OSError as exc:
        raise contract.QualityError("EVALUATION_INPUT_INVALID", f"Cannot read {label}.") from exc
    if len(raw) > maximum_bytes:
        raise contract.QualityError("EVALUATION_INPUT_TOO_LARGE", f"{label} exceeds its byte limit.")
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise contract.QualityError("EVALUATION_INPUT_INVALID", f"{label} is not UTF-8 JSON.") from exc


def default_state_directory() -> Path:
    plugin_data = os.environ.get("PLUGIN_DATA")
    if plugin_data:
        return Path(plugin_data) / "skill-quality"
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA")
        if base:
            return Path(base) / "analyze-project-claims" / "skill-quality"
    base = os.environ.get("XDG_STATE_HOME")
    if base:
        return Path(base) / "analyze-project-claims" / "skill-quality"
    return Path.home() / ".local" / "state" / "analyze-project-claims" / "skill-quality"


def _read_marker(args: argparse.Namespace) -> dict[str, Any]:
    if getattr(args, "marker", None):
        return contract.parse_marker(args.marker)
    if getattr(args, "receipt", None):
        value = json.loads(args.receipt.read_text(encoding="utf-8"))
        return contract.validate_receipt(value)
    raise contract.QualityError("NO_COMPATIBLE_RECEIPT", "Provide --marker or --receipt.")


def _error(exc: contract.QualityError) -> dict[str, Any]:
    fixes = {
        "NO_COMPATIBLE_RECEIPT": "Run a compatible producer, then retry with its exact trailing marker.",
        "RECEIPT_SCHEMA_VIOLATION": "Update the producer and run receipt validate locally.",
        "RECEIPT_EXPIRED": "Generate a new receipt; expired receipts are never replayed.",
        "RECEIPT_FUTURE_DATED": "Correct the producer clock and generate a new receipt.",
        "RECEIPT_BUSY": "Retry after the local lease expires.",
        "QUALITY_STATE_BUSY": "Retry after the other quality-loop command finishes; no state was changed.",
        "CONTRIBUTION_OUTCOME_UNKNOWN": "Search GitHub for the exact contribution ID before any retry.",
        "UPDATE_AUTHORITY_CONFLICT": "Keep exactly one update authority for this installation.",
        "EVALUATION_INPUT_INVALID": "Provide ordinary UTF-8 JSON manifest and result files.",
        "EVALUATION_INPUT_TOO_LARGE": "Reduce the closed manifest or result to its documented byte limit.",
    }
    uncertain_outbound = exc.code == "CONTRIBUTION_OUTCOME_UNKNOWN"
    contribution_network_possible = exc.code.startswith("CONTRIBUTION_") or exc.code == "PUBLIC_ISSUE_APPROVAL_REQUIRED"
    evaluation_input_inspected = exc.code.startswith("EVALUATION_")
    return {
        "status": "ERROR",
        "code": exc.code,
        "problem": exc.message,
        "cause": exc.code,
        "effect": (
            "A GitHub issue may have been created; do not retry until the contribution ID is reconciled."
            if uncertain_outbound
            else "No quality proposal or outbound action was completed."
        ),
        "fix": fixes.get(exc.code, "Inspect quality-loop doctor output and retry after correcting local state."),
        "retry": not uncertain_outbound,
        "safety": (
            "No transcript or project file was inspected; GitHub may have been queried by the contribution command."
            if contribution_network_possible
            else "Only the supplied evaluation manifest or result file was inspected; no network endpoint or local quality state was used."
            if evaluation_input_inspected
            else "No transcript, project file, or network endpoint was inspected."
        ),
        "docs": "docs/SKILL_QUALITY_LOOP.md#error-contracts",
    }


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Manage bounded SkillOutcomeReceipts and local proposals.")
    parser.add_argument("--format", choices=("json", "text"), default="text")
    parser.add_argument("--state-dir", type=Path, default=default_state_directory())
    subparsers = parser.add_subparsers(dest="command", required=True)

    emit = subparsers.add_parser("emit", help="Create a content-free producer receipt marker.")
    emit.add_argument("--owner", default="Ian-Tseng")
    emit.add_argument("--repository", required=True)
    emit.add_argument("--skill", required=True)
    emit.add_argument("--version", required=True)
    emit.add_argument("--package-digest", required=True)
    emit.add_argument("--outcome", choices=sorted(contract.OUTCOMES), required=True)
    emit.add_argument("--quality-signal", choices=sorted(contract.QUALITY_SIGNALS), required=True)
    emit.add_argument("--requested-action", choices=sorted(contract.REQUESTED_ACTIONS))
    emit.add_argument("--schema-version", type=int, choices=(1, 2), default=contract.SCHEMA_VERSION)
    emit.add_argument("--capability-id", default="general")
    emit.add_argument("--invariant-id", default="general-quality")
    emit.add_argument(
        "--environment-class",
        choices=sorted(contract.ENVIRONMENT_CLASSES),
        default="unknown",
    )
    emit.add_argument("--ttl-seconds", type=int, default=3600)
    emit.add_argument("--causal-depth", type=int, choices=(0, 1), default=0)
    emit.add_argument("--prior-digest")

    validate = subparsers.add_parser("validate", help="Validate one receipt without storing it.")
    validate.add_argument("--marker")
    validate.add_argument("--receipt", type=Path)

    consume = subparsers.add_parser("consume", help="Commit one idempotent local proposal.")
    consume.add_argument("--marker")
    consume.add_argument("--receipt", type=Path)

    subparsers.add_parser("status", help="Show local quality-loop counts.")
    subparsers.add_parser("doctor", help="Diagnose adapter and update-authority topology.")
    subparsers.add_parser("conformance", help="Run the offline receipt-to-proposal fixture.")
    subparsers.add_parser("hook-stop", help=argparse.SUPPRESS)

    evaluation_validate = subparsers.add_parser(
        "evaluation-validate",
        help="Validate an exact evaluation manifest and result without local state or network.",
    )
    evaluation_validate.add_argument("--manifest", type=Path, required=True)
    evaluation_validate.add_argument("--result", type=Path, required=True)

    show = subparsers.add_parser("proposal-show", help="Show one local proposal.")
    show.add_argument("--proposal-id", required=True)
    dismiss = subparsers.add_parser("proposal-dismiss", help="Dismiss one local proposal.")
    dismiss.add_argument("--proposal-id", required=True)
    preview = subparsers.add_parser("contribution-preview", help="Prepare an enum-only owner contribution.")
    preview.add_argument("--proposal-id", required=True)
    submit = subparsers.add_parser("contribution-submit", help="Submit one exactly approved contribution.")
    submit.add_argument("--draft", type=Path, required=True)
    submit.add_argument("--approve", required=True)
    submit.add_argument("--approved", action="store_true")
    submit.add_argument("--allow-public-issue", action="store_true")
    return parser


def _run(args: argparse.Namespace) -> dict[str, Any]:
    if args.command == "evaluation-validate":
        manifest = _read_bounded_json(
            args.manifest,
            maximum_bytes=attempt_contract.MAX_MANIFEST_BYTES,
            label="evaluation manifest",
        )
        result = _read_bounded_json(
            args.result,
            maximum_bytes=attempt_contract.MAX_RESULT_BYTES,
            label="evaluation result",
        )
        validated = attempt_contract.validate_evaluation_result(manifest, result)
        return {
            "status": "EVALUATION_RESULT_VALID",
            "evaluation_id": validated["evaluation_id"],
            "classification": validated["classification"]["status"],
            "reason_codes": validated["classification"]["reason_codes"],
            "manifest_digest_sha256": validated["manifest_digest_sha256"],
            "result_digest_sha256": validated["result_digest_sha256"],
            "outbound": "NONE",
        }
    store = QualityStore(args.state_dir)
    if args.command == "emit":
        if not 1 <= args.ttl_seconds <= 86400:
            raise contract.QualityError("RECEIPT_SCHEMA_VIOLATION", "ttl-seconds must be between 1 and 86400.")
        now = datetime.now(timezone.utc).replace(microsecond=0)
        receipt = contract.create_receipt(
            owner=args.owner,
            repository=args.repository,
            skill=args.skill,
            version=args.version,
            package_digest_sha256=args.package_digest,
            outcome=args.outcome,
            quality_signal=args.quality_signal,
            requested_action=args.requested_action
            or ("none" if args.quality_signal == "no_issue" else "analyze_quality"),
            created_at=now,
            expires_at=now + timedelta(seconds=args.ttl_seconds),
            causal_depth=args.causal_depth,
            prior_receipt_digest_sha256=args.prior_digest,
            schema_version=args.schema_version,
            capability_id=args.capability_id,
            invariant_id=args.invariant_id,
            environment_class=args.environment_class,
        )
        return {"status": "RECEIPT_READY", "receipt": receipt, "marker": contract.format_marker(receipt)}
    if args.command == "validate":
        receipt = _read_marker(args)
        return {"status": "RECEIPT_VALID", "receipt_digest_sha256": receipt["receipt_digest_sha256"]}
    if args.command == "consume":
        proposal = store.consume(_read_marker(args), analyzer_version=ANALYZER_VERSION) if (args.marker or args.receipt) else store.consume_next(analyzer_version=ANALYZER_VERSION)
        proposal = dict(proposal)
        proposal_status = proposal.pop("status")
        if proposal_status == "no_action":
            return {"status": "NO_QUALITY_FOLLOWUP", **proposal}
        return {"status": "QUALITY_PROPOSAL_READY", "proposal_status": proposal_status, **proposal}
    if args.command == "status":
        return store.status()
    if args.command == "doctor":
        plugin_managed = bool(os.environ.get("PLUGIN_ROOT"))
        return {
            "status": "READY",
            "automatic_adapter": "codex-plugin-stop" if plugin_managed else "UNAVAILABLE",
            "portable_handoff": "AVAILABLE",
            "update_authority": "plugin-manager" if plugin_managed else "github-cli-or-manual",
            "automatic_claim": "at-most-one-continuation-request",
            "durable_claim": "one-idempotent-local-proposal-per-exact-receipt-with-analyzer-revisions",
            "outbound": "NONE",
        }
    if args.command == "proposal-show":
        return {"status": "READY", "proposal": store.proposal(args.proposal_id)}
    if args.command == "proposal-dismiss":
        return {"status": "DISMISSED", "proposal": store.dismiss(args.proposal_id)}
    if args.command == "contribution-preview":
        return contribution.prepare_contribution(store.proposal(args.proposal_id), args.state_dir)
    if args.command == "contribution-submit":
        result = contribution.submit_contribution(
            args.draft,
            approve=args.approve,
            approved=args.approved,
            allow_public_issue=args.allow_public_issue,
        )
        try:
            store.record_outbound(result["contribution_id"], result["issue_url"])
        except (contract.QualityError, OSError, TypeError, ValueError):
            result = {
                **result,
                "local_accounting": "WARNING",
                "warning": (
                    "The GitHub issue is confirmed and the one-use submission record is durable, "
                    "but secondary local outbound accounting failed. Do not resubmit."
                ),
            }
        return result
    if args.command == "hook-stop":
        raw_event = sys.stdin.buffer.read(MAX_HOOK_EVENT_BYTES + 1)
        if len(raw_event) > MAX_HOOK_EVENT_BYTES:
            return {}
        try:
            event = json.loads(raw_event.decode("utf-8"))
        except (UnicodeError, json.JSONDecodeError):
            return {}
        store.lock_timeout_seconds = HOOK_LOCK_TIMEOUT_SECONDS
        try:
            return store.handle_stop_event(event)
        except (contract.QualityError, OSError) as exc:
            # Fail soft: a busy or unwritable store must not block the stop.
            # The user can still pass the marker to an explicit `consume`.
            # Contention is expected and stays silent; anything else leaves
            # one content-free line (the error code only) on stderr.
            code = exc.code if isinstance(exc, contract.QualityError) else "QUALITY_STATE_IO_ERROR"
            if code != "QUALITY_STATE_BUSY":
                print(f"skill_quality_loop hook-stop: {code}", file=sys.stderr)
            return {}
    if args.command == "conformance":
        now = datetime.now(timezone.utc).replace(microsecond=0)
        receipt = contract.create_receipt(
            owner="Ian-Tseng",
            repository="quality-loop-fixture",
            skill="quality-loop-fixture",
            version="1.0.0",
            package_digest_sha256="0" * 64,
            outcome="completed_with_limitations",
            quality_signal="claim_evidence_gap",
            requested_action="analyze_quality",
            created_at=now,
            expires_at=now + timedelta(minutes=5),
        )
        marker = contract.format_marker(receipt)
        parsed = contract.extract_trailing_marker("fixture complete\n" + marker)
        first = store.consume(parsed, analyzer_version=ANALYZER_VERSION)
        second = store.consume(parsed, analyzer_version=ANALYZER_VERSION)
        return {
            "status": "QUALITY_PROPOSAL_READY",
            "receipt_digest_sha256": receipt["receipt_digest_sha256"],
            "proposal_id": first["proposal_id"],
            "replay_deduplicated": second["deduplicated"],
            "outbound": "NONE",
        }
    raise contract.QualityError("QUALITY_COMMAND_INVALID", "Unknown quality-loop command.")


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        output = _run(args)
        code = 0
    except (contract.QualityError, contribution.ContributionError, OSError, ValueError, json.JSONDecodeError) as exc:
        if isinstance(exc, contract.QualityError):
            error = exc
        elif isinstance(exc, contribution.ContributionError):
            error = contract.QualityError(exc.code, exc.message)
        else:
            error = contract.QualityError("QUALITY_COMMAND_FAILED", str(exc))
        output = _error(error)
        code = 2
    if args.command == "hook-stop":
        print(json.dumps(output, ensure_ascii=True, sort_keys=True))
    elif args.format == "json":
        print(json.dumps(output, ensure_ascii=True, sort_keys=True))
    else:
        print(output.get("status", "ERROR"))
        print(json.dumps(output, ensure_ascii=True, indent=2, sort_keys=True))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
