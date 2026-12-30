"""Take a restorable database backup — the rollback point docs/phase5 asks for.

    python scripts/backup_db.py [output-dir]

The site runs on SQLite (since 2026-11-29); the PostgreSQL path was removed
with the cleanup that followed the move.

Deliberately does not call `django.setup()`. A backup tool is most wanted when
the application will not boot, so it depends on nothing but the database file.
"""

import sqlite3
import sys
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

# docs/phase5 says to check the backup is not empty before relying on it. A real
# snapshot of this database is a few hundred KB; anything this small means the
# copy wrote a header and then failed.
MIN_PLAUSIBLE_BYTES = 4096


def _timestamp():
    return datetime.now().strftime("%Y-%m-%d_%H%M")


def backup_sqlite(out_dir):
    """SQLite path: a consistent snapshot through the backup API, then checked.

    Not a file copy: production runs in WAL mode, where the main file alone can
    be stale or torn while the site writes.
    """
    source = PROJECT_ROOT / "data" / "db.sqlite3"
    if not source.exists():
        sys.exit(f"No {source} — nothing to back up.")

    target = out_dir / f"backup_sqlite_{_timestamp()}.sqlite3"
    src = sqlite3.connect(f"file:{source}?mode=ro", uri=True)
    dst = sqlite3.connect(target)
    try:
        src.backup(dst)
        check = dst.execute("PRAGMA integrity_check").fetchone()[0]
    finally:
        dst.close()
        src.close()
    if check != "ok":
        sys.exit(f"integrity_check on the snapshot failed: {check}")

    restore = (
        "stop django-website, move db.sqlite3 aside, remove db.sqlite3-wal and "
        f"db.sqlite3-shm, then cp {target} {source}"
    )
    return target, restore


def main():
    out_dir = Path(sys.argv[1]).expanduser() if len(sys.argv) > 1 else Path.home()
    if len(sys.argv) > 2:
        sys.exit(__doc__)
    out_dir.mkdir(parents=True, exist_ok=True)

    target, restore = backup_sqlite(out_dir)

    size = target.stat().st_size
    print(f"{target}  ({size:,} bytes)")
    if size < MIN_PLAUSIBLE_BYTES:
        sys.exit(
            f"That is under {MIN_PLAUSIBLE_BYTES:,} bytes, which is too small to "
            "be a real dump of this database. Do not rely on it."
        )
    print(f"restore with:  {restore}")


if __name__ == "__main__":
    main()
