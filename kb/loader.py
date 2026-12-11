import csv
import sqlite3
from pathlib import Path
from typing import Any

from db.database import (
    DEFAULT_DB_PATH,
    get_atom_name_to_id_map,
    get_connection,
    insert_rule,
    upsert_atom,
)

BASE_DIR = Path(__file__).resolve().parent.parent
SEED_DIR = BASE_DIR / "data" / "seed"

class SeedValidationError(Exception):
    """Raised when seed CSV data violates schema or reference rules"""

def load_sources_csv(sources_path: Path) -> set[str]:
    path = Path(sources_path)
    if not path.exists():
        raise FileNotFoundError(f"Missing sources CSV: {path}")

    valid_codes: set[str] = set()
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames or "source_code" not in reader.fieldnames:
            raise SeedValidationError(f"'source_code' column missing in {path}")

        for row_num, row in enumerate(reader, start=2):
            code = (row.get("source_code") or "").strip()
            if not code:
                raise SeedValidationError(f"{path}:{row_num}: blank source_code")
            if code in valid_codes:
                raise SeedValidationError(f"{path}:{row_num}: duplicate source_code '{code}'")
            valid_codes.add(code)

    return valid_codes

def load_atoms_csv(conn: sqlite3.Connection, atoms_path: Path) -> dict[str, int]:
    path = Path(atoms_path)
    if not path.exists():
        raise FileNotFoundError(f"Missing atoms CSV: {path}")

    seen_names: set[str] = set()
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        required_cols = {"atom", "kind", "label_text"}
        if not reader.fieldnames or not required_cols.issubset(set(reader.fieldnames)):
            raise SeedValidationError(f"{path}: missing required atom columns")

        for row_num, row in enumerate(reader, start=2):
            name = (row.get("atom") or "").strip()
            kind = (row.get("kind") or "").strip()
            label_text = (row.get("label_text") or "").strip()
            ask_text = (row.get("ask_text") or "").strip() or None
            exclusive_group = (row.get("exclusive_group") or "").strip() or None
            crops = (row.get("crops") or "").strip() or "all"

            if not name or not kind or not label_text:
                raise SeedValidationError(f"{path}:{row_num}: atom, kind, and label_text are required")
            if name in seen_names:
                raise SeedValidationError(f"{path}:{row_num}: duplicate atom '{name}'")
            seen_names.add(name)

            upsert_atom(
                conn,
                name=name,
                kind=kind,
                label_text=label_text,
                ask_text=ask_text,
                exclusive_group=exclusive_group,
                crops=crops,
            )

    return get_atom_name_to_id_map(conn)

def parse_rule_rows(rule_csv_paths: list[Path]) -> list[tuple[Path, int, dict[str, str]]]:
    parsed: list[tuple[Path, int, dict[str, str]]] = []
    seen_rule_codes: set[str] = set()

    for csv_path in rule_csv_paths:
        path = Path(csv_path)
        if not path.exists():
            raise FileNotFoundError(f"Missing rule CSV: {path}")

        with path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            required_cols = {"rule_code", "module", "head_atom", "conditions"}
            if not reader.fieldnames or not required_cols.issubset(set(reader.fieldnames)):
                raise SeedValidationError(f"{path}: missing required rule columns")

            for row_num, row in enumerate(reader, start=2):
                rule_code = (row.get("rule_code") or "").strip()
                if not rule_code:
                    raise SeedValidationError(f"{path}:{row_num}: blank rule_code")
                if rule_code in seen_rule_codes:
                    raise SeedValidationError(f"{path}:{row_num}: duplicate rule_code '{rule_code}'")
                seen_rule_codes.add(rule_code)

                clean_row = {k: (v or "").strip() for k, v in row.items() if k is not None}
                parsed.append((path, row_num, clean_row))

    return parsed

def validate_and_seed_rules(
    conn: sqlite3.Connection,
    rule_csv_paths: list[Path],
    sources_path: Path,
    atom_name_to_id: dict[str, int],
    created_by: int,
) -> dict[str, int]:
    valid_sources = load_sources_csv(sources_path)
    parsed_rules = parse_rule_rows(rule_csv_paths)

    prepared: list[dict[str, Any]] = []
    for path, row_num, row in parsed_rules:
        rule_code = row["rule_code"]
        module = row["module"]
        head_atom = row["head_atom"]
        raw_conditions = row["conditions"]
        raw_priority = row.get("priority", "")
        status = row.get("status", "") or "active"
        explanation = row.get("explanation_template", "") or None
        raw_sources = row.get("source_codes", "")

        if not module or not head_atom or not raw_conditions:
            raise SeedValidationError(
                f"{path}:{row_num} ({rule_code}): module, head_atom, and conditions are required"
            )
        if head_atom not in atom_name_to_id:
            raise SeedValidationError(
                f"{path}:{row_num} ({rule_code}): unknown head_atom '{head_atom}'"
            )

        cond_names = [c.strip() for c in raw_conditions.split("|") if c.strip()]
        if not cond_names:
            raise SeedValidationError(
                f"{path}:{row_num} ({rule_code}): no valid conditions found in '{raw_conditions}'"
            )

        cond_atom_ids: list[int] = []
        for cond_name in cond_names:
            if cond_name not in atom_name_to_id:
                raise SeedValidationError(
                    f"{path}:{row_num} ({rule_code}): unknown condition atom '{cond_name}'"
                )
            cond_atom_ids.append(atom_name_to_id[cond_name])

        rule_source_codes: list[str] = []
        if raw_sources:
            for src in raw_sources.split(","):
                code = src.strip()
                if not code:
                    continue
                if code not in valid_sources:
                    raise SeedValidationError(
                        f"{path}:{row_num} ({rule_code}): unknown source_code '{code}'"
                    )
                rule_source_codes.append(code)

        try:
            priority = int(raw_priority) if raw_priority else 100
        except ValueError as exc:
            raise SeedValidationError(
                f"{path}:{row_num} ({rule_code}): invalid priority '{raw_priority}'"
            ) from exc

        prepared.append(
            {
                "rule_code": rule_code,
                "module": module,
                "head_atom_id": atom_name_to_id[head_atom],
                "condition_atom_ids": cond_atom_ids,
                "priority": priority,
                "status": status,
                "explanation_template": explanation,
                "source_codes": ", ".join(rule_source_codes) if rule_source_codes else None,
            }
        )

    for item in prepared:
        insert_rule(
            conn,
            rule_code=item["rule_code"],
            module=item["module"],
            head_atom_id=item["head_atom_id"],
            condition_atom_ids=item["condition_atom_ids"],
            created_by=created_by,
            priority=item["priority"],
            status=item["status"],
            explanation_template=item["explanation_template"],
            source_codes=item["source_codes"],
        )

    return {
        "rules_inserted": len(prepared),
        "sources_loaded": len(valid_sources),
    }

def seed_knowledge_base(
    conn: sqlite3.Connection,
    created_by: int,
    seed_dir: Path = SEED_DIR,
    rule_filenames: tuple[str, ...] = (
        "rules_tomato_potato_pepper.csv",
        "rules_mango_orange_grape.csv",
    ),
) -> dict[str, int]:
    seed_path = Path(seed_dir)
    atoms_path = seed_path / "atoms.csv"
    sources_path = seed_path / "sources.csv"
    rule_csv_paths = [seed_path / fname for fname in rule_filenames]

    with conn:
        atom_map = load_atoms_csv(conn, atoms_path)
        rule_stats = validate_and_seed_rules(
            conn=conn,
            rule_csv_paths=rule_csv_paths,
            sources_path=sources_path,
            atom_name_to_id=atom_map,
            created_by=created_by,
        )

    return {
        "atoms_loaded": len(atom_map),
        **rule_stats,
    }

if __name__ == "__main__":
    conn = get_connection(DEFAULT_DB_PATH)
    try:
        user_row = conn.execute("SELECT user_id FROM users ORDER BY user_id ASC LIMIT 1").fetchone()
        if user_row is None:
            raise RuntimeError("No user found in users table. Run build_db.py first to seed a user.")
        summary = seed_knowledge_base(conn, created_by=int(user_row["user_id"]))
        print("Seed summary:", summary)
    finally:
        conn.close()