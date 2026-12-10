import sqlite3
from pathlib import Path
from typing import Any, Iterable

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = BASE_DIR / "data" / "expert_system.sqlite"
SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"

def get_connection(db_path: Path = DEFAULT_DB_PATH) -> sqlite3.Connection:
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn

def init_schema(conn: sqlite3.Connection, schema_path: Path = SCHEMA_PATH) -> None:
    sql = Path(schema_path).read_text(encoding="utf-8")
    conn.executescript(sql)
    conn.execute("PRAGMA foreign_keys = ON;")

# ____________________________________________________________________________
# USERS                                                                       |
# ____________________________________________________________________________

def create_user(
    conn: sqlite3.Connection,
    username: str,
    password_hash: str,
    role: str = "user",
) -> int:
    cursor = conn.execute(
        """
        INSERT INTO users (username, password_hash, role)
        VALUES (?, ?, ?)
        """,
        (username.strip(), password_hash, role),
    )
    return int(cursor.lastrowid)

def get_user_by_username(conn: sqlite3.Connection, username: str) -> sqlite3.Row | None:
    row = conn.execute(
        """
        SELECT user_id, username, password_hash, role, created_at
        FROM users
        WHERE username = ?
        """,
        (username.strip(),),
    ).fetchone()
    return row

def get_user_by_id(conn: sqlite3.Connection, user_id: int) -> sqlite3.Row | None:
    row = conn.execute(
        """
        SELECT user_id, username, password_hash, role, created_at
        FROM users
        WHERE user_id = ?
        """,
        (user_id,),
    ).fetchone()
    return row

def list_users(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    rows = conn.execute(
        """
        SELECT user_id, username, role, created_at
        FROM users
        ORDER BY user_id ASC
        """
    ).fetchall()
    return list(rows)

# ____________________________________________________________________________
# ATOMS                                                                       |
# ____________________________________________________________________________

def upsert_atom(
    conn: sqlite3.Connection,
    name: str,
    kind: str,
    label_text: str,
    ask_text: str | None = None,
    exclusive_group: str | None = None,
    crops: str = "all",
) -> int:
    conn.execute(
        """
        INSERT INTO atoms (name, kind, label_text, ask_text, exclusive_group, crops)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(name) DO UPDATE SET
            kind = excluded.kind,
            label_text = excluded.label_text,
            ask_text = excluded.ask_text,
            exclusive_group = excluded.exclusive_group,
            crops = excluded.crops
        """,
        (name.strip(), kind, label_text, ask_text, exclusive_group, crops),
    )
    row = get_atom_by_name(conn, name)
    if row is None:
        raise RuntimeError(f"Failed to retrieve atom after upsert: {name}")
    return int(row["atom_id"])

def get_atom_by_name(conn: sqlite3.Connection, name: str) -> sqlite3.Row | None:
    return conn.execute(
        """
        SELECT atom_id, name, kind, label_text, ask_text, exclusive_group, crops
        FROM atoms
        WHERE name = ?
        """,
        (name.strip(),),
    ).fetchone()

def get_atom_by_id(conn: sqlite3.Connection, atom_id: int) -> sqlite3.Row | None:
    return conn.execute(
        """
        SELECT atom_id, name, kind, label_text, ask_text, exclusive_group, crops
        FROM atoms
        WHERE atom_id = ?
        """,
        (atom_id,),
    ).fetchone()

def get_all_atoms(conn: sqlite3.Connection, kind: str | None = None) -> list[sqlite3.Row]:
    if kind:
        rows = conn.execute(
            """
            SELECT atom_id, name, kind, label_text, ask_text, exclusive_group, crops
            FROM atoms
            WHERE kind = ?
            ORDER BY atom_id ASC
            """,
            (kind,),
        ).fetchall()
    else:
        rows = conn.execute(
            """
            SELECT atom_id, name, kind, label_text, ask_text, exclusive_group, crops
            FROM atoms
            ORDER BY atom_id ASC
            """
        ).fetchall()
    return list(rows)

def get_atom_name_to_id_map(conn: sqlite3.Connection) -> dict[str, int]:
    rows = conn.execute("SELECT atom_id, name FROM atoms").fetchall()
    return {row["name"]: int(row["atom_id"]) for row in rows}

def count_atoms(conn: sqlite3.Connection) -> int:
    row = conn.execute("SELECT COUNT(*) AS cnt FROM atoms").fetchone()
    return int(row["cnt"]) if row else 0

# ____________________________________________________________________________
# RULES & RULE CONDITIONS                                                     |
# ____________________________________________________________________________

def insert_rule(
    conn: sqlite3.Connection,
    rule_code: str,
    module: str,
    head_atom_id: int,
    condition_atom_ids: Iterable[int],
    created_by: int,
    priority: int = 100,
    status: str = "active",
    explanation_template: str | None = None,
    source_codes: str | None = None,
) -> int:
    cursor = conn.execute(
        """
        INSERT INTO rules (
            rule_code, module, head_atom_id, priority, status,
            explanation_template, source_codes, created_by
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            rule_code.strip(),
            module.strip(),
            head_atom_id,
            priority,
            status,
            explanation_template,
            source_codes,
            created_by,
        ),
    )
    rule_id = int(cursor.lastrowid)
    set_rule_conditions(conn, rule_id, condition_atom_ids)
    return rule_id

def set_rule_conditions(
    conn: sqlite3.Connection,
    rule_id: int,
    condition_atom_ids: Iterable[int],
) -> None:
    conn.execute("DELETE FROM rule_conditions WHERE rule_id = ?", (rule_id,))
    rows = [
        (rule_id, int(atom_id), idx)
        for idx, atom_id in enumerate(condition_atom_ids)
    ]
    if rows:
        conn.executemany(
            """
            INSERT INTO rule_conditions (rule_id, atom_id, cond_order)
            VALUES (?, ?, ?)
            """,
            rows,
        )

def get_rule_by_code(conn: sqlite3.Connection, rule_code: str) -> sqlite3.Row | None:
    return conn.execute(
        """
        SELECT r.*, a.name AS head_atom_name
        FROM rules r
        JOIN atoms a ON a.atom_id = r.head_atom_id
        WHERE r.rule_code = ?
        """,
        (rule_code.strip(),),
    ).fetchone()

def get_rules(
    conn: sqlite3.Connection,
    active_only: bool = False,
    module: str | None = None,
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []

    if active_only:
        clauses.append("r.status = 'active'")
    if module:
        clauses.append("r.module = ?")
        params.append(module)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    rule_rows = conn.execute(
        f"""
        SELECT
            r.rule_id,
            r.rule_code,
            r.module,
            r.head_atom_id,
            ha.name AS head_atom_name,
            r.priority,
            r.status,
            r.explanation_template,
            r.source_codes,
            r.created_by,
            r.created_at,
            r.updated_at
        FROM rules r
        JOIN atoms ha ON ha.atom_id = r.head_atom_id
        {where_sql}
        ORDER BY r.priority ASC, r.rule_id ASC
        """,
        params,
    ).fetchall()

    cond_rows = conn.execute(
        """
        SELECT
            rc.rule_id,
            rc.atom_id,
            ca.name AS atom_name,
            rc.cond_order
        FROM rule_conditions rc
        JOIN atoms ca ON ca.atom_id = rc.atom_id
        ORDER BY rc.rule_id ASC, rc.cond_order ASC, rc.condition_id ASC
        """
    ).fetchall()

    conds_by_rule: dict[int, list[dict[str, Any]]] = {}
    for c in cond_rows:
        conds_by_rule.setdefault(int(c["rule_id"]), []).append(
            {
                "atom_id": int(c["atom_id"]),
                "atom_name": c["atom_name"],
                "cond_order": int(c["cond_order"]),
            }
        )

    result: list[dict[str, Any]] = []
    for r in rule_rows:
        rid = int(r["rule_id"])
        item = dict(r)
        item["conditions"] = conds_by_rule.get(rid, [])
        result.append(item)
    return result

def update_rule(
    conn: sqlite3.Connection,
    rule_id: int,
    *,
    priority: int | None = None,
    status: str | None = None,
    explanation_template: str | None = None,
    source_codes: str | None = None,
    condition_atom_ids: Iterable[int] | None = None,
) -> None:
    updates: list[str] = []
    params: list[Any] = []

    if priority is not None:
        updates.append("priority = ?")
        params.append(priority)
    if status is not None:
        updates.append("status = ?")
        params.append(status)
    if explanation_template is not None:
        updates.append("explanation_template = ?")
        params.append(explanation_template)
    if source_codes is not None:
        updates.append("source_codes = ?")
        params.append(source_codes)

    if updates:
        updates.append("updated_at = datetime('now')")
        params.append(rule_id)
        conn.execute(
            f"UPDATE rules SET {', '.join(updates)} WHERE rule_id = ?",
            params,
        )

    if condition_atom_ids is not None:
        set_rule_conditions(conn, rule_id, condition_atom_ids)
        conn.execute(
            "UPDATE rules SET updated_at = datetime('now') WHERE rule_id = ?",
            (rule_id,),
        )

def delete_rule(conn: sqlite3.Connection, rule_id: int) -> None:
    conn.execute("DELETE FROM rules WHERE rule_id = ?", (rule_id,))

def get_table_counts(conn: sqlite3.Connection) -> dict[str, int]:
    tables = ("users", "atoms", "rules", "rule_conditions")
    counts: dict[str, int] = {}
    for tbl in tables:
        row = conn.execute(f"SELECT COUNT(*) AS cnt FROM {tbl}").fetchone()
        counts[tbl] = int(row["cnt"]) if row else 0
    return counts