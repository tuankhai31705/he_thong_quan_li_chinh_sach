"""DB-level protection of policy versions (DATABASE_DESIGN §3.6, BR-02.02, FR-05.06).

* BEFORE UPDATE on policies_policyversion: content columns are frozen once the version
  leaves DRAFT/REVISION_REQUIRED; approval columns change only on PENDING_APPROVAL ->
  APPROVED; reviewed_hash is set only on PENDING_REVIEW -> REVIEWED and cleared only
  when returning to DRAFT.
* BEFORE DELETE on policies_policyversion, policies_policy, policies_storedfile: blocked.
* policies_policyattachment INSERT/DELETE blocked unless the parent version is editable.
PostgreSQL uses PL/pgSQL; SQLite uses equivalent RAISE(ABORT) triggers.
"""

from django.db import migrations

FROZEN = ("title", "purpose", "scope_text", "content", "classification", "major", "minor", "policy_id",
          "content_hash")
APPROVAL = ("approved_hash", "approved_by_id", "approved_at")
NOT_EDITABLE = "('DRAFT','REVISION_REQUIRED')"


def _sqlite_changed(cols):
    return " OR ".join(f"NEW.{c} IS NOT OLD.{c}" for c in cols)


PG = """
CREATE OR REPLACE FUNCTION isplm_policyversion_guard() RETURNS trigger AS $$
BEGIN
    IF OLD.status NOT IN ('DRAFT','REVISION_REQUIRED') AND (
           NEW.title IS DISTINCT FROM OLD.title
        OR NEW.purpose IS DISTINCT FROM OLD.purpose
        OR NEW.scope_text IS DISTINCT FROM OLD.scope_text
        OR NEW.content IS DISTINCT FROM OLD.content
        OR NEW.classification IS DISTINCT FROM OLD.classification
        OR NEW.major IS DISTINCT FROM OLD.major
        OR NEW.minor IS DISTINCT FROM OLD.minor
        OR NEW.policy_id IS DISTINCT FROM OLD.policy_id
        OR NEW.content_hash IS DISTINCT FROM OLD.content_hash) THEN
        RAISE EXCEPTION 'policy version content is immutable after submission'
            USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    IF (NEW.approved_hash IS DISTINCT FROM OLD.approved_hash
        OR NEW.approved_by_id IS DISTINCT FROM OLD.approved_by_id
        OR NEW.approved_at IS DISTINCT FROM OLD.approved_at)
       AND NOT (OLD.status = 'PENDING_APPROVAL' AND NEW.status = 'APPROVED') THEN
        RAISE EXCEPTION 'approval columns may change only on approval'
            USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    IF NEW.reviewed_hash IS DISTINCT FROM OLD.reviewed_hash THEN
        IF NEW.reviewed_hash IS NOT NULL AND NOT (OLD.status = 'PENDING_REVIEW' AND NEW.status = 'REVIEWED') THEN
            RAISE EXCEPTION 'reviewed_hash may be set only when review completes'
                USING ERRCODE = 'integrity_constraint_violation';
        END IF;
        IF NEW.reviewed_hash IS NULL AND NEW.status <> 'DRAFT' THEN
            RAISE EXCEPTION 'reviewed_hash may be cleared only when returning to DRAFT'
                USING ERRCODE = 'integrity_constraint_violation';
        END IF;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION isplm_block_delete() RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'rows of %% are never deleted', TG_TABLE_NAME USING ERRCODE = 'insufficient_privilege';
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION isplm_attachment_guard() RETURNS trigger AS $$
DECLARE parent_status text;
BEGIN
    IF TG_OP = 'DELETE' THEN
        SELECT status INTO parent_status FROM policies_policyversion WHERE id = OLD.version_id;
    ELSE
        SELECT status INTO parent_status FROM policies_policyversion WHERE id = NEW.version_id;
    END IF;
    IF parent_status NOT IN ('DRAFT','REVISION_REQUIRED') THEN
        RAISE EXCEPTION 'attachments of a submitted version are immutable'
            USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
"""

PG_TRIGGERS = [
    "CREATE TRIGGER trg_policyversion_guard BEFORE UPDATE ON policies_policyversion "
    "FOR EACH ROW EXECUTE FUNCTION isplm_policyversion_guard();",
    "CREATE TRIGGER trg_policyversion_nodelete BEFORE DELETE ON policies_policyversion "
    "FOR EACH ROW EXECUTE FUNCTION isplm_block_delete();",
    "CREATE TRIGGER trg_policy_nodelete BEFORE DELETE ON policies_policy "
    "FOR EACH ROW EXECUTE FUNCTION isplm_block_delete();",
    "CREATE TRIGGER trg_storedfile_nodelete BEFORE DELETE ON policies_storedfile "
    "FOR EACH ROW EXECUTE FUNCTION isplm_block_delete();",
    "CREATE TRIGGER trg_attachment_guard BEFORE INSERT OR DELETE ON policies_policyattachment "
    "FOR EACH ROW EXECUTE FUNCTION isplm_attachment_guard();",
]


def _sqlite_triggers():
    abort = lambda msg: f"SELECT RAISE(ABORT, '{msg}');"  # noqa: E731
    t = []
    t.append(
        "CREATE TRIGGER trg_policyversion_frozen BEFORE UPDATE ON policies_policyversion "
        f"WHEN OLD.status NOT IN {NOT_EDITABLE} AND ({_sqlite_changed(FROZEN)}) "
        f"BEGIN {abort('policy version content is immutable after submission')} END;"
    )
    t.append(
        "CREATE TRIGGER trg_policyversion_approval BEFORE UPDATE ON policies_policyversion "
        f"WHEN ({_sqlite_changed(APPROVAL)}) AND NOT (OLD.status = 'PENDING_APPROVAL' AND NEW.status = 'APPROVED') "
        f"BEGIN {abort('approval columns may change only on approval')} END;"
    )
    t.append(
        "CREATE TRIGGER trg_policyversion_reviewed_set BEFORE UPDATE ON policies_policyversion "
        "WHEN NEW.reviewed_hash IS NOT OLD.reviewed_hash AND NEW.reviewed_hash IS NOT NULL "
        "AND NOT (OLD.status = 'PENDING_REVIEW' AND NEW.status = 'REVIEWED') "
        f"BEGIN {abort('reviewed_hash may be set only when review completes')} END;"
    )
    t.append(
        "CREATE TRIGGER trg_policyversion_reviewed_clear BEFORE UPDATE ON policies_policyversion "
        "WHEN NEW.reviewed_hash IS NOT OLD.reviewed_hash AND NEW.reviewed_hash IS NULL AND NEW.status <> 'DRAFT' "
        f"BEGIN {abort('reviewed_hash may be cleared only when returning to DRAFT')} END;"
    )
    for table in ("policies_policyversion", "policies_policy", "policies_storedfile"):
        t.append(
            f"CREATE TRIGGER trg_{table}_nodelete BEFORE DELETE ON {table} "
            f"BEGIN {abort(f'rows of {table} are never deleted')} END;"
        )
    t.append(
        "CREATE TRIGGER trg_attachment_insert_guard BEFORE INSERT ON policies_policyattachment "
        f"WHEN (SELECT status FROM policies_policyversion WHERE id = NEW.version_id) NOT IN {NOT_EDITABLE} "  # nosec B608
        f"BEGIN {abort('attachments of a submitted version are immutable')} END;"
    )
    t.append(
        "CREATE TRIGGER trg_attachment_delete_guard BEFORE DELETE ON policies_policyattachment "
        f"WHEN (SELECT status FROM policies_policyversion WHERE id = OLD.version_id) NOT IN {NOT_EDITABLE} "  # nosec B608
        f"BEGIN {abort('attachments of a submitted version are immutable')} END;"
    )
    return t


SQLITE_TRIGGER_NAMES = [
    "trg_policyversion_frozen", "trg_policyversion_approval", "trg_policyversion_reviewed_set",
    "trg_policyversion_reviewed_clear", "trg_policies_policyversion_nodelete", "trg_policies_policy_nodelete",
    "trg_policies_storedfile_nodelete", "trg_attachment_insert_guard", "trg_attachment_delete_guard",
]


def forwards(apps, schema_editor):
    vendor = schema_editor.connection.vendor
    if vendor == "postgresql":
        schema_editor.execute(PG)
        for statement in PG_TRIGGERS:
            schema_editor.execute(statement)
    elif vendor == "sqlite":
        for statement in _sqlite_triggers():
            schema_editor.execute(statement)
    else:
        raise RuntimeError(f"Unsupported database vendor for policy triggers: {vendor}")


def backwards(apps, schema_editor):
    vendor = schema_editor.connection.vendor
    if vendor == "postgresql":
        for name, table in (
            ("trg_policyversion_guard", "policies_policyversion"),
            ("trg_policyversion_nodelete", "policies_policyversion"),
            ("trg_policy_nodelete", "policies_policy"),
            ("trg_storedfile_nodelete", "policies_storedfile"),
            ("trg_attachment_guard", "policies_policyattachment"),
        ):
            schema_editor.execute(f"DROP TRIGGER IF EXISTS {name} ON {table};")
    elif vendor == "sqlite":
        for name in SQLITE_TRIGGER_NAMES:
            schema_editor.execute(f"DROP TRIGGER IF EXISTS {name};")


class Migration(migrations.Migration):
    dependencies = [("policies", "0001_initial")]
    operations = [migrations.RunPython(forwards, backwards)]
