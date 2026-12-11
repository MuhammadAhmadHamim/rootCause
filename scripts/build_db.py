import argparse
import os
import sqlite3
from pathlib import Path

from db.auth import ensure_default_user
from db.database import DEFAULT_DB_PATH, get_connection, get_table_counts, init_schema
from kb.loader import SEED_DIR, SeedValidationError, seed_knowledge_base

def build_database(
    db_path: Path = DEFAULT_DB_PATH,
    seed_dir: Path = SEED_DIR,
    reset: bool = False,
    admin_username: str = "admin",
    admin_password: str = "admin123",
) -> dict[str, int]:
    target_db = Path(db_path)

    if reset and target_db.exists():
        target_db.unlink()
        for suffix in ("-wal", "-shm"):
            sidecar = Path(f"{target_db}{suffix}")
            if sidecar.exists():
                sidecar.unlink()

    conn: sqlite3.Connection = get_connection(target_db)
    try:
        init_schema(conn)
        with conn:
            admin_id = ensure_default_user(
                conn,
                username=admin_username,
                password=admin_password,
                role="admin",
            )
        seed_knowledge_base(conn, created_by=admin_id, seed_dir=seed_dir)
        return get_table_counts(conn)
    finally:
        conn.close()

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build and seed the crop disease SQLite database.")
    parser.add_argument(
        "--db-path",
        type=Path,
        default=DEFAULT_DB_PATH,
        help="Path to target SQLite database file.",
    )
    parser.add_argument(
        "--seed-dir",
        type=Path,
        default=SEED_DIR,
        help="Directory containing atoms.csv, sources.csv, and rule CSVs.",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Delete existing database file before rebuilding.",
    )
    parser.add_argument(
        "--admin-user",
        default=os.getenv("EXPERT_ADMIN_USER", "admin"),
        help="Default admin username (or set EXPERT_ADMIN_USER).",
    )
    parser.add_argument(
        "--admin-password",
        default=os.getenv("EXPERT_ADMIN_PASSWORD", "admin123"),
        help="Default admin password (or set EXPERT_ADMIN_PASSWORD).",
    )
    return parser.parse_args()

def main() -> None:
    args = parse_args()
    try:
        counts = build_database(
            db_path=args.db_path,
            seed_dir=args.seed_dir,
            reset=args.reset,
            admin_username=args.admin_user,
            admin_password=args.admin_password,
        )
    except SeedValidationError as exc:
        raise SystemExit(f"Seed validation failed: {exc}") from exc

    print("Database built successfully.")
    for table_name, total in counts.items():
        print(f"  {table_name}: {total}")

if __name__ == "__main__":
    main()