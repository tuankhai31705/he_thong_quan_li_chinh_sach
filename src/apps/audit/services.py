"""Audit logging service: the only supported way to write audit entries.

record_event() appends one entry to a hash chain:
    entry_hash = SHA256(prev_hash || canonical_json(entry))
    hmac       = HMAC-SHA256(AUDIT_HMAC_KEY, "v1|" + entry_hash)
Writers are serialised (PostgreSQL advisory lock; SQLite BEGIN IMMEDIATE) so the
chain stays linear. See SECURITY_DESIGN §7 for limits of this protection.
"""

from __future__ import annotations

import ipaddress
import json
import uuid
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from django.conf import settings
from django.db import connection, transaction
from django.utils import timezone

from apps.core.hashing import ZERO_HASH, canonical_json, constant_time_equals, hmac_sha256_hex, sha256_hex
from apps.core.request_meta import RequestMeta

from .models import AuditCheckpoint, AuditLog, Category, Result
from .redaction import redact

CHAIN_LOCK_ID = 7_301_947_001  # arbitrary constant for pg_advisory_xact_lock
HMAC_KEY_ID = "v1"


def _acquire_chain_lock() -> None:
    if connection.vendor == "postgresql":
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(%s)", [CHAIN_LOCK_ID])
    # SQLite: transaction_mode=IMMEDIATE already holds the database write lock.


def _ts(value: datetime) -> str:
    return value.astimezone(UTC).isoformat(timespec="microseconds")


def _norm_ip(value: str | None) -> str | None:
    if not value:
        return None
    try:
        return str(ipaddress.ip_address(value))
    except ValueError:
        return None


def entry_payload(entry: AuditLog) -> dict[str, Any]:
    """Fields covered by the hash, in a representation that survives a DB round trip."""
    return {
        "event_id": str(entry.event_id),
        "sequence": entry.sequence,
        "timestamp": _ts(entry.timestamp),
        "actor_id": entry.actor_id,
        "actor_username": entry.actor_username,
        "category": entry.category,
        "action": entry.action,
        "resource_type": entry.resource_type,
        "resource_id": entry.resource_id,
        "policy_version_id": entry.policy_version_id,
        "result": entry.result,
        "ip_address": entry.ip_address,
        "user_agent": entry.user_agent,
        "request_id": str(entry.request_id) if entry.request_id else None,
        "before_state": entry.before_state,
        "after_state": entry.after_state,
        "changes": entry.changes,
        "failure_reason": entry.failure_reason,
    }


def compute_entry_hash(prev_hash: str, entry: AuditLog) -> str:
    return sha256_hex(prev_hash.encode("ascii") + canonical_json(entry_payload(entry)))


def compute_hmac(entry_hash: str, key_id: str = HMAC_KEY_ID) -> str:
    return hmac_sha256_hex(settings.AUDIT_HMAC_KEY, f"{key_id}|{entry_hash}")


def record_event(
    *,
    category: str,
    action: str,
    result: str = Result.SUCCESS,
    actor=None,
    resource_type: str | None = None,
    resource_id: Any = None,
    policy_version_id: int | None = None,
    changes: dict | None = None,
    before_state: str | None = None,
    after_state: str | None = None,
    failure_reason: str | None = None,
    request_meta: RequestMeta | None = None,
) -> AuditLog:
    """Append an audit entry. Runs inside the caller's transaction when there is one, so a
    rolled-back business action leaves no SUCCESS entry. Record DENIED/FAILURE events
    outside the failed transaction."""
    if category not in Category.values:
        raise ValueError(f"Unknown audit category: {category}")
    if result not in Result.values:
        raise ValueError(f"Unknown audit result: {result}")
    meta = request_meta or RequestMeta.system()
    # Normalise through JSON so stored and hashed values are identical.
    clean_changes = json.loads(json.dumps(redact(changes or {}), ensure_ascii=False))
    is_authenticated_actor = actor is not None and getattr(actor, "pk", None) is not None

    with transaction.atomic():
        _acquire_chain_lock()
        last = AuditLog.objects.order_by("-sequence").only("sequence", "entry_hash").first()
        entry = AuditLog(
            event_id=uuid.uuid4(),
            sequence=(last.sequence + 1) if last else 1,
            timestamp=timezone.now(),
            actor_id=actor.pk if is_authenticated_actor else None,
            actor_username=actor.get_username() if is_authenticated_actor else None,
            category=category,
            action=action[:50],
            resource_type=resource_type,
            resource_id=None if resource_id is None else str(resource_id)[:64],
            policy_version_id=policy_version_id,
            result=result,
            ip_address=_norm_ip(meta.ip_address),
            user_agent=(meta.user_agent or None) and meta.user_agent[:200],
            request_id=uuid.UUID(meta.request_id) if meta.request_id else None,
            before_state=before_state,
            after_state=after_state,
            changes=clean_changes,
            failure_reason=(failure_reason or None) and failure_reason[:500],
            prev_hash=last.entry_hash if last else ZERO_HASH,
            hmac_key_id=HMAC_KEY_ID,
        )
        entry.entry_hash = compute_entry_hash(entry.prev_hash, entry)
        entry.hmac = compute_hmac(entry.entry_hash, entry.hmac_key_id)
        entry.save()
    return entry


# --- Verification ---------------------------------------------------------------


@dataclass
class ChainProblem:
    sequence: int | None
    kind: str
    detail: str


@dataclass
class VerificationResult:
    checked: int = 0
    last_sequence: int = 0
    problems: list[ChainProblem] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.problems

    @property
    def first_problem(self) -> ChainProblem | None:
        return self.problems[0] if self.problems else None


@dataclass(frozen=True)
class Checkpoint:
    sequence: int
    entry_hash: str
    source: str


def verify_chain(
    checkpoints: Iterable[Checkpoint] | None = None, max_problems: int = 100
) -> VerificationResult:
    """Walk the chain in sequence order and report every inconsistency found."""
    result = VerificationResult()
    expected_seq = 1
    prev_hash = ZERO_HASH
    seen_hashes: dict[int, str] = {}
    checkpoints = list(checkpoints or [])
    wanted = {cp.sequence for cp in checkpoints}

    for entry in AuditLog.objects.order_by("sequence").iterator(chunk_size=2000):
        result.checked += 1
        if entry.sequence != expected_seq:
            result.problems.append(
                ChainProblem(
                    entry.sequence, "SEQUENCE_GAP", f"expected {expected_seq}, found {entry.sequence}"
                )
            )
        if entry.prev_hash != prev_hash:
            result.problems.append(ChainProblem(entry.sequence, "PREV_HASH_MISMATCH", "chain link broken"))
        recomputed = compute_entry_hash(entry.prev_hash, entry)
        if not constant_time_equals(recomputed, entry.entry_hash):
            result.problems.append(
                ChainProblem(entry.sequence, "ENTRY_HASH_MISMATCH", "entry content changed")
            )
        if not constant_time_equals(compute_hmac(entry.entry_hash, entry.hmac_key_id), entry.hmac):
            result.problems.append(ChainProblem(entry.sequence, "HMAC_MISMATCH", "HMAC does not match"))
        if entry.sequence in wanted:
            seen_hashes[entry.sequence] = entry.entry_hash
        prev_hash = entry.entry_hash
        expected_seq = entry.sequence + 1
        result.last_sequence = entry.sequence
        if len(result.problems) >= max_problems:
            break

    for cp in checkpoints:
        found = seen_hashes.get(cp.sequence)
        if found is None:
            result.problems.append(
                ChainProblem(cp.sequence, "CHECKPOINT_MISSING", f"entry referenced by {cp.source} is missing")
            )
        elif not constant_time_equals(found, cp.entry_hash):
            result.problems.append(
                ChainProblem(cp.sequence, "CHECKPOINT_MISMATCH", f"hash differs from {cp.source}")
            )
    return result


# --- Checkpoints ----------------------------------------------------------------


def _checkpoint_signature(sequence: int, entry_hash: str) -> str:
    return hmac_sha256_hex(settings.AUDIT_HMAC_KEY, f"checkpoint|{HMAC_KEY_ID}|{sequence}|{entry_hash}")


def export_checkpoint(directory: Path | None = None) -> AuditCheckpoint | None:
    """Write the current chain head to a signed JSON file outside the database."""
    head = AuditLog.objects.order_by("-sequence").only("sequence", "entry_hash").first()
    if head is None:
        return None
    directory = Path(directory or settings.AUDIT_CHECKPOINT_DIR)
    directory.mkdir(parents=True, exist_ok=True)
    stamp = timezone.now().strftime("%Y%m%dT%H%M%S%f")
    path = directory / f"checkpoint-{head.sequence:012d}-{stamp}.json"
    data = {
        "sequence": head.sequence,
        "entry_hash": head.entry_hash,
        "key_id": HMAC_KEY_ID,
        "created_at": _ts(timezone.now()),
        "signature": _checkpoint_signature(head.sequence, head.entry_hash),
    }
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return AuditCheckpoint.objects.create(
        sequence=head.sequence, entry_hash=head.entry_hash, export_path=str(path)
    )


def load_checkpoints(directory: Path | None = None) -> tuple[list[Checkpoint], list[ChainProblem]]:
    """Read exported checkpoint files; files with a bad signature are reported, not trusted."""
    directory = Path(directory or settings.AUDIT_CHECKPOINT_DIR)
    checkpoints: list[Checkpoint] = []
    problems: list[ChainProblem] = []
    if not directory.exists():
        return checkpoints, problems
    for path in sorted(directory.glob("checkpoint-*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            seq, entry_hash = int(data["sequence"]), str(data["entry_hash"])
            signature = str(data["signature"])
        except (ValueError, KeyError, TypeError):
            problems.append(ChainProblem(None, "CHECKPOINT_UNREADABLE", path.name))
            continue
        if not constant_time_equals(_checkpoint_signature(seq, entry_hash), signature):
            problems.append(ChainProblem(seq, "CHECKPOINT_SIGNATURE_INVALID", path.name))
            continue
        checkpoints.append(Checkpoint(seq, entry_hash, path.name))
    return checkpoints, problems


def verify_with_checkpoints(directory: Path | None = None) -> VerificationResult:
    checkpoints, problems = load_checkpoints(directory)
    db_points = [
        Checkpoint(c.sequence, c.entry_hash, f"db-checkpoint-{c.pk}") for c in AuditCheckpoint.objects.all()
    ]
    result = verify_chain(checkpoints + db_points)
    result.problems = problems + result.problems
    return result
