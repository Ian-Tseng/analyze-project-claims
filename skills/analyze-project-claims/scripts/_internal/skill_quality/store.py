"""Private, replay-safe receipt and proposal store."""

from __future__ import annotations

import errno
import hashlib
import json
import os
import tempfile
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator, Mapping

from . import contract


STATE_KEYS_V1 = {"schema_version", "receipts", "proposals", "hook_turns", "outbound_contributions"}
STATE_KEYS = STATE_KEYS_V1 | {"no_action_receipts"}
MAX_RECEIPTS = 64
MAX_PROPOSALS = 128
MAX_NO_ACTION_RECEIPTS = 256
MAX_ANALYSIS_REVISIONS = 128
MAX_HOOK_TURNS = 256
RECOMMENDATIONS = {
    "claim_evidence_gap": "review_claim_evidence_binding",
    "lifecycle_inconsistency": "review_lifecycle_contract",
    "documentation_mismatch": "review_documentation_contract",
    "internal_failure": "prepare_bounded_regression",
    "no_issue": "no_change_recommended",
}


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _utc_text(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _parse_utc(value: str) -> datetime:
    return datetime.fromisoformat(value[:-1] + "+00:00")


# msvcrt reports a held byte-range lock as EACCES (non-blocking) or EDEADLOCK.
_WINDOWS_LOCK_CONTENTION = frozenset(
    code for code in (errno.EACCES, getattr(errno, "EDEADLOCK", None), getattr(errno, "EDEADLK", None)) if code
)


class QualityStore:
    lock_timeout_seconds = 60.0

    def __init__(self, directory: Path) -> None:
        self.directory = Path(directory)
        self.path = self.directory / "quality-loop-state.json"
        self.lock_path = self.directory / "quality-loop.lock"

    def _ensure_directory(self) -> None:
        if self.directory.exists() and self.directory.is_symlink():
            raise contract.QualityError("QUALITY_STATE_UNSAFE", "Quality-loop state directory cannot be a symlink.")
        self.directory.mkdir(parents=True, exist_ok=True)
        if not self.directory.is_dir() or self.directory.is_symlink():
            raise contract.QualityError("QUALITY_STATE_UNSAFE", "Quality-loop state directory is unsafe.")

    @contextmanager
    def _lock(self) -> Iterator[None]:
        self._ensure_directory()
        handle = self.lock_path.open("a+b")
        try:
            # Never write to the lock file: on Windows a second process that
            # writes a placeholder byte while the first holds the byte-range
            # lock fails with EACCES. Locking past end-of-file is valid.
            handle.seek(0)
            if os.name == "nt":
                self._acquire_windows_lock(handle)
            else:
                self._acquire_posix_lock(handle)
            try:
                yield
            finally:
                handle.seek(0)
                if os.name == "nt":
                    import msvcrt

                    msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        finally:
            handle.close()

    def _acquire_windows_lock(self, handle: Any) -> None:
        # msvcrt.LK_LOCK gives up after ten one-second retries and raises
        # OSError, so queued commands failed under ordinary contention. Poll a
        # non-blocking lock until an explicit deadline instead.
        import msvcrt

        deadline = time.monotonic() + self.lock_timeout_seconds
        delay = 0.02
        while True:
            try:
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                return
            except OSError as exc:
                if exc.errno not in _WINDOWS_LOCK_CONTENTION:
                    raise
                if time.monotonic() >= deadline:
                    raise contract.QualityError(
                        "QUALITY_STATE_BUSY",
                        "Another quality-loop command held the local state lock past the wait limit.",
                    ) from None
                time.sleep(delay)
                delay = min(delay * 2, 0.25)

    def _acquire_posix_lock(self, handle: Any) -> None:
        # Same explicit deadline as Windows, so a short-budget caller such as
        # the Stop hook is never blocked past its host timeout.
        import fcntl

        deadline = time.monotonic() + self.lock_timeout_seconds
        delay = 0.02
        while True:
            try:
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                return
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    raise contract.QualityError(
                        "QUALITY_STATE_BUSY",
                        "Another quality-loop command held the local state lock past the wait limit.",
                    ) from None
                time.sleep(delay)
                delay = min(delay * 2, 0.25)

    @staticmethod
    def _empty() -> dict[str, Any]:
        return {
            "schema_version": 2,
            "receipts": {},
            "proposals": {},
            "no_action_receipts": {},
            "hook_turns": {},
            "outbound_contributions": {},
        }

    @staticmethod
    def _revision_id(receipt_digest: str, analyzer_version: str) -> str:
        payload = f"skill-quality-analysis-revision-v1:{receipt_digest}:{analyzer_version}"
        return "analysis-revision-" + hashlib.sha256(payload.encode("utf-8")).hexdigest()[:24]

    @classmethod
    def _append_revision(
        cls,
        record: dict[str, Any],
        receipt_digest: str,
        analyzer_version: str,
        created_at: datetime,
    ) -> bool:
        revision_id = cls._revision_id(receipt_digest, analyzer_version)
        revisions = record.setdefault("analysis_revisions", [])
        if any(item.get("analysis_revision_id") == revision_id for item in revisions):
            record["analyzer_version"] = analyzer_version
            return False
        if len(revisions) >= MAX_ANALYSIS_REVISIONS:
            raise contract.QualityError(
                "QUALITY_REVISION_LIMIT",
                "The bounded analysis revision history is full.",
            )
        revisions.append(
            {
                "analysis_revision_id": revision_id,
                "analyzer_version": analyzer_version,
                "created_at_utc": _utc_text(created_at),
            }
        )
        record["analyzer_version"] = analyzer_version
        return True

    @staticmethod
    def _legacy_problem_signature(receipt_digest: str) -> str:
        payload = {
            "domain": "skill-quality-problem-signature-v1-legacy-singleton",
            "receipt_digest_sha256": receipt_digest,
        }
        return hashlib.sha256(contract.canonical_bytes(payload)).hexdigest()

    @classmethod
    def _migrate_v1_state(cls, value: dict[str, Any]) -> dict[str, Any]:
        if not all(
            isinstance(value.get(key), dict)
            for key in ("receipts", "proposals", "hook_turns", "outbound_contributions")
        ):
            raise contract.QualityError("QUALITY_STATE_INVALID", "Legacy quality-loop registries are invalid.")
        migrated = {
            "schema_version": 2,
            "receipts": dict(value["receipts"]),
            "proposals": {},
            "no_action_receipts": {},
            "hook_turns": dict(value["hook_turns"]),
            "outbound_contributions": dict(value["outbound_contributions"]),
        }
        legacy_proposals: list[tuple[str, datetime, str, str, dict[str, Any]]] = []
        for old_key, old in value["proposals"].items():
            if not isinstance(old, dict):
                raise contract.QualityError("QUALITY_STATE_INVALID", "Stored proposal is invalid.")
            receipt_digest = old.get("receipt_digest_sha256")
            analyzer_version = old.get("analyzer_version")
            created_at = old.get("created_at_utc")
            if not all(isinstance(item, str) for item in (receipt_digest, analyzer_version, created_at)):
                raise contract.QualityError("QUALITY_STATE_INVALID", "Stored proposal provenance is invalid.")
            if old.get("status") not in {"active", "dismissed"}:
                raise contract.QualityError("QUALITY_STATE_INVALID", "Stored proposal lifecycle is invalid.")
            legacy_proposals.append(
                (receipt_digest, _parse_utc(created_at), analyzer_version, str(old_key), old)
            )
        for receipt_digest, created_at, analyzer_version, _old_key, old in sorted(
            legacy_proposals
        ):
            proposal_id = cls._proposal_id(receipt_digest)
            existing = migrated["proposals"].get(proposal_id)
            if existing is None:
                existing = dict(old)
                existing.update(
                    {
                        "schema_version": 2,
                        "proposal_id": proposal_id,
                        "problem_signature_sha256": cls._legacy_problem_signature(receipt_digest),
                        "problem_signature_authority": "advisory_untrusted_intake",
                        "analysis_revisions": [],
                    }
                )
                migrated["proposals"][proposal_id] = existing
            else:
                for field in (
                    "producer",
                    "outcome",
                    "quality_signal",
                    "recommended_action",
                    "outbound",
                ):
                    if existing.get(field) != old.get(field):
                        raise contract.QualityError(
                            "QUALITY_STATE_INVALID",
                            "Colliding legacy proposals disagree on immutable fields.",
                        )
                if old["status"] == "active":
                    existing["status"] = "active"
            if existing["status"] == "active":
                existing.pop("dismissed_at_utc", None)
            cls._append_revision(existing, receipt_digest, analyzer_version, created_at)
        return migrated

    def _read(self) -> dict[str, Any]:
        if not self.path.exists():
            return self._empty()
        if self.path.is_symlink() or not self.path.is_file():
            raise contract.QualityError("QUALITY_STATE_UNSAFE", "Quality-loop state file is unsafe.")
        try:
            value = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise contract.QualityError("QUALITY_STATE_INVALID", "Quality-loop state is not strict JSON.") from exc
        if not isinstance(value, dict):
            raise contract.QualityError("QUALITY_STATE_INVALID", "Quality-loop state has an invalid shape.")
        if value.get("schema_version") == 1 and set(value) == STATE_KEYS_V1:
            value = self._migrate_v1_state(value)
        if set(value) != STATE_KEYS or value.get("schema_version") != 2:
            raise contract.QualityError("QUALITY_STATE_INVALID", "Quality-loop state has an invalid shape.")
        if not all(isinstance(value[key], dict) for key in ("receipts", "proposals", "hook_turns")):
            raise contract.QualityError("QUALITY_STATE_INVALID", "Quality-loop registries are invalid.")
        if not isinstance(value["outbound_contributions"], dict):
            raise contract.QualityError("QUALITY_STATE_INVALID", "Quality-loop outbound registry is invalid.")
        if not isinstance(value["no_action_receipts"], dict):
            raise contract.QualityError("QUALITY_STATE_INVALID", "Quality-loop no-action registry is invalid.")
        return value

    def _write(self, state: Mapping[str, Any]) -> None:
        self._ensure_directory()
        payload = json.dumps(state, ensure_ascii=True, indent=2, sort_keys=True) + "\n"
        descriptor, temporary_name = tempfile.mkstemp(prefix=".quality-loop-", suffix=".tmp", dir=self.directory)
        temporary = Path(temporary_name)
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, self.path)
        finally:
            if temporary.exists():
                temporary.unlink()

    @staticmethod
    def _turn_key(session_id: str, turn_id: str) -> str:
        return hashlib.sha256(f"{session_id}:{turn_id}".encode("utf-8")).hexdigest()

    @staticmethod
    def _proposal_id(receipt_digest: str) -> str:
        digest = hashlib.sha256(f"skill-quality-proposal-v2:{receipt_digest}".encode("utf-8")).hexdigest()
        return "quality-proposal-" + digest[:24]

    @staticmethod
    def _prune_receipts(state: dict[str, Any], current: datetime) -> bool:
        changed = False
        for digest, record in list(state["receipts"].items()):
            if record.get("state") in {"CONSUMED", "PROPOSAL_COMMITTED"}:
                state["receipts"].pop(digest)
                changed = True
                continue
            receipt = record.get("receipt")
            if not isinstance(receipt, dict):
                raise contract.QualityError("QUALITY_STATE_INVALID", "Stored receipt is invalid.")
            expires = _parse_utc(receipt.get("expires_at_utc"))
            if expires <= current:
                state["receipts"].pop(digest)
                changed = True
                continue
            if record.get("state") == "CLAIMED":
                lease_text = record.get("lease_expires_at_utc")
                if not isinstance(lease_text, str):
                    raise contract.QualityError("QUALITY_STATE_INVALID", "Stored lease is invalid.")
                if _parse_utc(lease_text) <= current:
                    record["state"] = "READY"
                    record["lease_id"] = None
                    record["lease_expires_at_utc"] = None
                    changed = True
        return changed

    @staticmethod
    def _prune_no_actions(state: dict[str, Any], current: datetime) -> bool:
        changed = False
        for digest, record in list(state["no_action_receipts"].items()):
            expires = record.get("expires_at_utc")
            if not isinstance(expires, str):
                raise contract.QualityError("QUALITY_STATE_INVALID", "Stored no-action expiry is invalid.")
            if _parse_utc(expires) <= current:
                state["no_action_receipts"].pop(digest)
                changed = True
        return changed

    @staticmethod
    def _free_no_action_capacity(state: dict[str, Any]) -> bool:
        changed = False
        while len(state["no_action_receipts"]) >= MAX_NO_ACTION_RECEIPTS:
            oldest = min(
                state["no_action_receipts"].values(),
                key=lambda item: (item.get("created_at_utc", ""), item.get("receipt_digest_sha256", "")),
            )
            state["no_action_receipts"].pop(oldest["receipt_digest_sha256"], None)
            changed = True
        return changed

    @staticmethod
    def _free_proposal_capacity(state: dict[str, Any]) -> bool:
        changed = False
        dismissed = sorted(
            (
                proposal
                for proposal in state["proposals"].values()
                if proposal.get("status") == "dismissed"
            ),
            key=lambda proposal: (
                proposal.get("dismissed_at_utc", ""),
                proposal.get("proposal_id", ""),
            ),
        )
        while len(state["proposals"]) >= MAX_PROPOSALS and dismissed:
            proposal = dismissed.pop(0)
            state["proposals"].pop(proposal["proposal_id"], None)
            changed = True
        return changed

    def receive(self, receipt: Mapping[str, Any], *, envelope: Mapping[str, str] | None = None) -> dict[str, Any]:
        validated = contract.validate_receipt(dict(receipt))
        digest = validated["receipt_digest_sha256"]
        with self._lock():
            state = self._read()
            current = _utc_now()
            changed = self._prune_receipts(state, current)
            changed = self._prune_no_actions(state, current) or changed
            existing = state["receipts"].get(digest)
            if existing is not None:
                if changed:
                    self._write(state)
                return dict(existing)
            if len(state["receipts"]) >= MAX_RECEIPTS:
                raise contract.QualityError("QUALITY_QUEUE_FULL", "The bounded receipt queue is full.")
            record = {
                "receipt": validated,
                "state": "READY",
                "received_at_utc": _utc_text(_utc_now()),
                "lease_id": None,
                "lease_expires_at_utc": None,
                "proposal_id": None,
                "host_envelope": dict(envelope or {}),
            }
            state["receipts"][digest] = record
            self._write(state)
            return dict(record)

    def claim(
        self,
        receipt_digest: str,
        *,
        lease_seconds: int = 30,
        now: datetime | None = None,
    ) -> dict[str, Any]:
        current = (now or _utc_now()).astimezone(timezone.utc)
        with self._lock():
            state = self._read()
            self._prune_receipts(state, current)
            self._prune_no_actions(state, current)
            record = state["receipts"].get(receipt_digest)
            if record is None:
                raise contract.QualityError("NO_COMPATIBLE_RECEIPT", "The receipt is not in local state.")
            if record["state"] in {"CONSUMED", "PROPOSAL_COMMITTED"}:
                return dict(record)
            if record["state"] == "CLAIMED":
                expires = _parse_utc(record["lease_expires_at_utc"])
                if expires > current:
                    raise contract.QualityError("RECEIPT_BUSY", "The receipt has an active analyzer lease.")
            record["state"] = "CLAIMED"
            record["lease_id"] = str(uuid.uuid4())
            record["lease_expires_at_utc"] = _utc_text(current + timedelta(seconds=lease_seconds))
            self._write(state)
            return dict(record)

    def consume(
        self,
        receipt: Mapping[str, Any],
        *,
        analyzer_version: str,
        lease_id: str | None = None,
    ) -> dict[str, Any]:
        validated = contract.validate_receipt(dict(receipt))
        digest = validated["receipt_digest_sha256"]
        proposal_id = self._proposal_id(digest)
        current = _utc_now()
        with self._lock():
            state = self._read()
            self._prune_receipts(state, current)
            self._prune_no_actions(state, current)
            if validated["requested_action"] == "none":
                existing_no_action = state["no_action_receipts"].get(digest)
                if existing_no_action is None:
                    self._free_no_action_capacity(state)
                    existing_no_action = {
                        "schema_version": 2,
                        "receipt_digest_sha256": digest,
                        "problem_signature_sha256": contract.problem_signature(validated),
                        "problem_signature_authority": "advisory_untrusted_intake",
                        "analyzer_version": analyzer_version,
                        "analysis_revisions": [],
                        "quality_signal": validated["quality_signal"],
                        "requested_action": "none",
                        "created_at_utc": _utc_text(current),
                        "expires_at_utc": validated["expires_at_utc"],
                        "status": "no_action",
                        "outbound": "NONE",
                    }
                    state["no_action_receipts"][digest] = existing_no_action
                    deduplicated = False
                else:
                    deduplicated = True
                revision_created = self._append_revision(
                    existing_no_action,
                    digest,
                    analyzer_version,
                    current,
                )
                state["receipts"].pop(digest, None)
                self._write(state)
                result = dict(existing_no_action)
                result["recommended_action"] = RECOMMENDATIONS[validated["quality_signal"]]
                result["deduplicated"] = deduplicated
                result["analysis_revision_created"] = revision_created
                return result
            existing = state["proposals"].get(proposal_id)
            if existing is not None:
                revision_created = self._append_revision(
                    existing,
                    digest,
                    analyzer_version,
                    current,
                )
                had_receipt = digest in state["receipts"]
                if had_receipt:
                    state["receipts"].pop(digest)
                if revision_created or had_receipt:
                    self._write(state)
                result = dict(existing)
                result["deduplicated"] = True
                result["analysis_revision_created"] = revision_created
                return result
            self._free_proposal_capacity(state)
            if len(state["proposals"]) >= MAX_PROPOSALS:
                raise contract.QualityError("QUALITY_PROPOSAL_LIMIT", "The bounded proposal store is full.")
            record = state["receipts"].get(digest)
            if record is None:
                if len(state["receipts"]) >= MAX_RECEIPTS:
                    raise contract.QualityError("QUALITY_QUEUE_FULL", "The bounded receipt queue is full.")
                record = {
                    "receipt": validated,
                    "state": "READY",
                    "received_at_utc": _utc_text(_utc_now()),
                    "lease_id": None,
                    "lease_expires_at_utc": None,
                    "proposal_id": None,
                    "host_envelope": {},
                }
                state["receipts"][digest] = record
            if record["state"] == "CLAIMED" and record["lease_expires_at_utc"] is not None:
                if _parse_utc(record["lease_expires_at_utc"]) > current and lease_id != record["lease_id"]:
                    raise contract.QualityError("RECEIPT_BUSY", "The receipt has an active analyzer lease.")
            proposal = {
                "schema_version": 2,
                "proposal_id": proposal_id,
                "receipt_digest_sha256": digest,
                "analyzer_version": analyzer_version,
                "problem_signature_sha256": contract.problem_signature(validated),
                "problem_signature_authority": "advisory_untrusted_intake",
                "analysis_revisions": [],
                "producer": validated["producer"],
                "outcome": validated["outcome"],
                "quality_signal": validated["quality_signal"],
                "recommended_action": RECOMMENDATIONS[validated["quality_signal"]],
                "status": "active",
                "created_at_utc": _utc_text(_utc_now()),
                "outbound": "NONE",
            }
            self._append_revision(proposal, digest, analyzer_version, current)
            state["proposals"][proposal_id] = proposal
            state["receipts"].pop(digest, None)
            self._write(state)
            result = dict(proposal)
            result["deduplicated"] = False
            result["analysis_revision_created"] = True
            return result

    def consume_next(self, *, analyzer_version: str) -> dict[str, Any]:
        with self._lock():
            state = self._read()
            current = _utc_now()
            changed = self._prune_receipts(state, current)
            changed = self._prune_no_actions(state, current) or changed
            ready = [
                record["receipt"]
                for record in state["receipts"].values()
                if record.get("state") == "READY"
            ]
            busy = any(record.get("state") == "CLAIMED" for record in state["receipts"].values())
            if changed:
                self._write(state)
        if not ready:
            if busy:
                raise contract.QualityError("RECEIPT_BUSY", "Pending receipts have active analyzer leases.")
            raise contract.QualityError("NO_COMPATIBLE_RECEIPT", "No pending compatible receipt is available.")
        ready.sort(key=lambda item: (item["created_at_utc"], item["receipt_digest_sha256"]))
        return self.consume(ready[0], analyzer_version=analyzer_version)

    def handle_stop_event(self, event: object) -> dict[str, Any]:
        if not isinstance(event, dict) or event.get("hook_event_name") != "Stop":
            return {}
        if event.get("stop_hook_active") is not False:
            return {}
        session_id = event.get("session_id")
        turn_id = event.get("turn_id")
        message = event.get("last_assistant_message")
        if not all(isinstance(value, str) and 1 <= len(value) <= 200 for value in (session_id, turn_id)):
            return {}
        try:
            receipt = contract.extract_trailing_marker(message)
        except contract.QualityError:
            return {}
        if (
            receipt["requested_action"] != "analyze_quality"
            or receipt["quality_signal"] == "no_issue"
            or receipt["causal_depth"] > 0
            or receipt["producer"]["skill"] == "analyze-project-claims"
        ):
            return {}
        digest = receipt["receipt_digest_sha256"]
        turn_key = self._turn_key(session_id, turn_id)
        with self._lock():
            state = self._read()
            self._prune_receipts(state, _utc_now())
            self._prune_no_actions(state, _utc_now())
            if turn_key in state["hook_turns"]:
                return {}
            if len(state["hook_turns"]) >= MAX_HOOK_TURNS:
                oldest = sorted(state["hook_turns"], key=lambda key: state["hook_turns"][key]["created_at_utc"])[0]
                state["hook_turns"].pop(oldest)
            if digest not in state["receipts"]:
                if len(state["receipts"]) >= MAX_RECEIPTS:
                    return {}
                state["receipts"][digest] = {
                    "receipt": receipt,
                    "state": "READY",
                    "received_at_utc": _utc_text(_utc_now()),
                    "lease_id": None,
                    "lease_expires_at_utc": None,
                    "proposal_id": None,
                    "host_envelope": {"session_id": session_id, "turn_id": turn_id},
                }
            state["hook_turns"][turn_key] = {
                "receipt_digest_sha256": digest,
                "created_at_utc": _utc_text(_utc_now()),
            }
            self._write(state)
        return {
            "decision": "block",
            "reason": (
                "Use $analyze-project-claims to consume the pending SkillOutcomeReceipt "
                f"{digest} and create one local-only quality proposal. Do not submit, edit, release, or update anything."
            ),
        }

    def status(self) -> dict[str, Any]:
        with self._lock():
            state = self._read()
            current = _utc_now()
            changed = self._prune_receipts(state, current)
            changed = self._prune_no_actions(state, current) or changed
            if changed:
                self._write(state)
        pending = sum(1 for item in state["receipts"].values() if item.get("state") in {"READY", "CLAIMED"})
        return {
            "status": "READY",
            "receipt_count": len(state["receipts"]),
            "pending_receipts": pending,
            "proposal_count": len(state["proposals"]),
            "no_action_receipts": len(state["no_action_receipts"]),
            "outbound_actions": len(state["outbound_contributions"]),
        }

    def proposal(self, proposal_id: str) -> dict[str, Any]:
        with self._lock():
            proposal = self._read()["proposals"].get(proposal_id)
        if proposal is None:
            raise contract.QualityError("PROPOSAL_NOT_FOUND", "The local proposal does not exist.")
        return dict(proposal)

    def dismiss(self, proposal_id: str) -> dict[str, Any]:
        with self._lock():
            state = self._read()
            proposal = state["proposals"].get(proposal_id)
            if proposal is None:
                raise contract.QualityError("PROPOSAL_NOT_FOUND", "The local proposal does not exist.")
            proposal["status"] = "dismissed"
            proposal["dismissed_at_utc"] = _utc_text(_utc_now())
            self._write(state)
            return dict(proposal)

    def record_outbound(self, contribution_id: str, issue_url: str) -> None:
        with self._lock():
            state = self._read()
            state["outbound_contributions"][contribution_id] = issue_url
            self._write(state)
