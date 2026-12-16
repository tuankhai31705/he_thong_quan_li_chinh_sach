"""Canonical content hash of a policy version (SECURITY_DESIGN §6, FR-05.07).

Equivalent inputs (NFC/NFD, CRLF/LF, trailing whitespace at the end of a text field,
attachment order) give the same hash; any visible change gives a different one.
`schema` lets future rules change while old versions stay verifiable.
"""

from apps.core.hashing import canonical_json, normalize_text, sha256_hex

SCHEMA = 1


def canonical_payload(version, attachments=None) -> dict:
    if attachments is None:
        attachments = [(a.original_name, a.file.sha256) for a in version.attachments.select_related("file")]
    items = sorted(
        ({"name": normalize_text(name), "sha256": sha} for name, sha in attachments),
        key=lambda a: (a["sha256"], a["name"]),
    )
    return {
        "schema": SCHEMA,
        "policy_code": version.policy.code,
        "version": f"{version.major}.{version.minor}",
        "title": normalize_text(version.title),
        "purpose": normalize_text(version.purpose),
        "scope_text": normalize_text(version.scope_text),
        "content": normalize_text(version.content),
        "classification": version.classification,
        "attachments": items,
    }


def compute_content_hash(version, attachments=None) -> str:
    return sha256_hex(canonical_json(canonical_payload(version, attachments)))
