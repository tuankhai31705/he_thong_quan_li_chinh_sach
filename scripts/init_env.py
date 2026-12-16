"""Create a local .env from .env.example with freshly generated secrets.

Usage: py scripts/init_env.py [--force]
Refuses to overwrite an existing .env unless --force is given.
"""

import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SECRET_KEYS = ("DJANGO_SECRET_KEY", "AUDIT_HMAC_KEY", "APPROVAL_HMAC_KEY")


def main() -> int:
    target = ROOT / ".env"
    if target.exists() and "--force" not in sys.argv:
        print(".env already exists; use --force to overwrite.")
        return 1
    lines = []
    for line in (ROOT / ".env.example").read_text(encoding="utf-8").splitlines():
        key = line.split("=", 1)[0]
        if key in SECRET_KEYS:
            line = f"{key}={secrets.token_urlsafe(64)}"
        lines.append(line)
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    (ROOT / "var").mkdir(exist_ok=True)
    print(f"Wrote {target} with new random secrets.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
