import json
import threading

import pytest
from django.core.management import call_command
from django.db import DatabaseError, close_old_connections, connection, transaction

from apps.audit.models import AuditCheckpoint, AuditLog, AuditLogImmutableError, Category, Result
from apps.audit.redaction import REDACTED
from apps.audit.services import (
    compute_entry_hash,
    export_checkpoint,
    load_checkpoints,
    record_event,
    verify_chain,
    verify_with_checkpoints,
)
from apps.core.hashing import ZERO_HASH
from apps.core.request_meta import RequestMeta

from .helpers import audit_triggers_disabled

pytestmark = pytest.mark.django_db


def _make(n, **kwargs):
    return [
        record_event(
            category=Category.POLICY,
            action=f"TEST_EVENT_{i}",
            resource_type="policy",
            resource_id=i,
            **kwargs,
        )
        for i in range(1, n + 1)
    ]


@pytest.mark.tc("TC-AL-08")
def test_chain_links_and_verifies():
    entries = _make(5, request_meta=RequestMeta(ip_address="10.0.0.7", user_agent="pytest", request_id=None))
    assert [e.sequence for e in entries] == [1, 2, 3, 4, 5]
    assert entries[0].prev_hash == ZERO_HASH
    for prev, cur in zip(entries, entries[1:], strict=False):
        assert cur.prev_hash == prev.entry_hash
    result = verify_chain()
    assert result.ok and result.checked == 5 and result.last_sequence == 5


def test_hash_is_stable_after_db_round_trip():
    entry = record_event(
        category=Category.ADMIN,
        action="USER_UPDATED",
        changes={"full_name": {"before": "Nguyễn A", "after": "Nguyễn Văn A"}, "n": 3},
        request_meta=RequestMeta(ip_address="::ffff:10.0.0.1", user_agent="ua", request_id=None),
    )
    reloaded = AuditLog.objects.get(pk=entry.pk)
    assert compute_entry_hash(reloaded.prev_hash, reloaded) == entry.entry_hash


@pytest.mark.tc("TC-AL-11")
def test_sensitive_values_are_redacted():
    entry = record_event(
        category=Category.AUTH,
        action="PASSWORD_CHANGED",
        changes={
            "password": "S3cret!",
            "new_password1": "x",
            "csrfmiddlewaretoken": "t",
            "nested": {"session_key": "abc", "ok": "visible"},
        },
    )
    stored = AuditLog.objects.get(pk=entry.pk).changes
    dumped = json.dumps(stored)
    assert "S3cret!" not in dumped and "abc" not in dumped
    assert stored["password"] == REDACTED and stored["nested"]["session_key"] == REDACTED
    assert stored["nested"]["ok"] == "visible"


@pytest.mark.tc("TC-AL-06")
def test_application_cannot_update_or_delete():
    entry = _make(1)[0]
    entry.action = "CHANGED"
    with pytest.raises(AuditLogImmutableError):
        entry.save()
    with pytest.raises(AuditLogImmutableError):
        entry.delete()
    with pytest.raises(AuditLogImmutableError):
        AuditLog.objects.filter(pk=entry.pk).update(action="X")
    with pytest.raises(AuditLogImmutableError):
        AuditLog.objects.all().delete()
    assert AuditLog.objects.get(pk=entry.pk).action == "TEST_EVENT_1"


@pytest.mark.tc("TC-AL-07")
@pytest.mark.parametrize("sql", ["UPDATE audit_auditlog SET action = 'X'", "DELETE FROM audit_auditlog"])
def test_database_trigger_blocks_raw_sql(sql):
    _make(2)
    with pytest.raises(DatabaseError), transaction.atomic(), connection.cursor() as cursor:
        cursor.execute(sql)
    assert AuditLog.objects.count() == 2
    assert verify_chain().ok


@pytest.mark.tc("TC-AL-09")
def test_detects_modified_entry_at_exact_position():
    _make(6)
    with audit_triggers_disabled() as cursor:
        cursor.execute("UPDATE audit_auditlog SET action = 'FORGED' WHERE sequence = 3")
    result = verify_chain()
    assert not result.ok
    assert result.first_problem.sequence == 3
    assert result.first_problem.kind == "ENTRY_HASH_MISMATCH"


def test_detects_rewritten_chain_without_hmac_key():
    """Attacker edits #2 and recomputes every SHA-256 link but does not know AUDIT_HMAC_KEY."""
    _make(4)
    with audit_triggers_disabled() as cursor:
        cursor.execute("UPDATE audit_auditlog SET action = 'FORGED' WHERE sequence = 2")
        prev = AuditLog.objects.get(sequence=1).entry_hash
        for seq in (2, 3, 4):
            e = AuditLog.objects.get(sequence=seq)
            new_hash = compute_entry_hash(prev, e)
            cursor.execute(
                "UPDATE audit_auditlog SET prev_hash = %s, entry_hash = %s WHERE sequence = %s",
                [prev, new_hash, seq],
            )
            prev = new_hash
    result = verify_chain()
    kinds = {(p.sequence, p.kind) for p in result.problems}
    assert (2, "HMAC_MISMATCH") in kinds
    assert all(k != "ENTRY_HASH_MISMATCH" for _, k in kinds)


def test_detects_deleted_middle_entry():
    _make(5)
    with audit_triggers_disabled() as cursor:
        cursor.execute("DELETE FROM audit_auditlog WHERE sequence = 3")
    kinds = {(p.sequence, p.kind) for p in verify_chain().problems}
    assert (4, "SEQUENCE_GAP") in kinds and (4, "PREV_HASH_MISMATCH") in kinds


@pytest.mark.tc("TC-AL-10")
def test_tail_deletion_needs_external_checkpoint(tmp_path):
    _make(5)
    export_checkpoint(tmp_path)
    with audit_triggers_disabled() as cursor:
        cursor.execute("DELETE FROM audit_auditlog WHERE sequence >= 4")
        cursor.execute("DELETE FROM audit_auditcheckpoint")  # attacker also wipes DB copy
    # Documented limit (BR-07.07): without a checkpoint the shortened chain is consistent.
    assert verify_chain().ok
    result = verify_with_checkpoints(tmp_path)
    assert any(p.kind == "CHECKPOINT_MISSING" and p.sequence == 5 for p in result.problems)


def test_forged_checkpoint_file_is_rejected(tmp_path):
    _make(2)
    export_checkpoint(tmp_path)
    path = next(tmp_path.glob("checkpoint-*.json"))
    data = json.loads(path.read_text(encoding="utf-8"))
    data["entry_hash"] = "f" * 64
    path.write_text(json.dumps(data), encoding="utf-8")
    checkpoints, problems = load_checkpoints(tmp_path)
    assert checkpoints == [] and problems[0].kind == "CHECKPOINT_SIGNATURE_INVALID"


def test_entry_rolls_back_with_business_transaction():
    with pytest.raises(RuntimeError), transaction.atomic():
        record_event(category=Category.WORKFLOW, action="VERSION_APPROVED")
        raise RuntimeError("business failure after audit write")
    assert AuditLog.objects.count() == 0


def test_rejects_unknown_category_and_result():
    with pytest.raises(ValueError):
        record_event(category="NOPE", action="X")
    with pytest.raises(ValueError):
        record_event(category=Category.SYSTEM, action="X", result="MAYBE")


def test_commands_verify_and_export(tmp_path, settings, capsys):
    settings.AUDIT_CHECKPOINT_DIR = tmp_path
    _make(3)
    call_command("export_audit_checkpoint")
    assert AuditCheckpoint.objects.count() == 1
    call_command("verify_audit_chain")
    assert "OK: 3 entries verified" in capsys.readouterr().out
    last = AuditLog.objects.order_by("-sequence").first()
    assert last.action == "AUDIT_CHAIN_VERIFIED" and last.result == Result.SUCCESS


def test_verify_command_fails_on_tampering(tmp_path, settings):
    settings.AUDIT_CHECKPOINT_DIR = tmp_path
    _make(3)
    with audit_triggers_disabled() as cursor:
        cursor.execute("UPDATE audit_auditlog SET result = 'FAILURE' WHERE sequence = 2")
    with pytest.raises(SystemExit) as exc:
        call_command("verify_audit_chain")
    assert exc.value.code == 2


@pytest.mark.postgres_only
@pytest.mark.django_db(transaction=True)
def test_concurrent_writers_keep_chain_linear():
    errors = []

    def worker(i):
        try:
            record_event(category=Category.SYSTEM, action=f"CONCURRENT_{i}")
        except Exception as exc:  # noqa: BLE001 - collected and asserted below
            errors.append(exc)
        finally:
            close_old_connections()

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(20)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors
    assert list(AuditLog.objects.order_by("sequence").values_list("sequence", flat=True)) == list(
        range(1, 21)
    )
    assert verify_chain().ok
