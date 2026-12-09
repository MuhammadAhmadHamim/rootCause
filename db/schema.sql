-- ============================================================================
-- File: db/schema.sql
-- Purpose: SQLite relational schema for the crop disease expert system.
-- Tables:
--   1. users           - Authenticated accounts and role access (admin / user)
--   2. atoms           - Domain vocabulary (input, derived, output)
--   3. rules           - Horn-clause rules, priority, status, and metadata
--   4. rule_conditions - Rule body join mapping rules to condition atoms
-- Notes:
--   Connections must execute `PRAGMA foreign_keys = ON;` before writes.
-- ============================================================================

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('admin', 'user')),
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS atoms (
    atom_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    kind TEXT NOT NULL CHECK (kind IN ('input', 'derived', 'output')),
    label_text TEXT NOT NULL,
    ask_text TEXT,
    exclusive_group TEXT,
    crops TEXT NOT NULL DEFAULT 'all'
);

CREATE TABLE IF NOT EXISTS rules (
    rule_id INTEGER PRIMARY KEY AUTOINCREMENT,
    rule_code TEXT NOT NULL UNIQUE,
    module TEXT NOT NULL,
    head_atom_id INTEGER NOT NULL REFERENCES atoms(atom_id) ON DELETE RESTRICT,
    priority INTEGER NOT NULL DEFAULT 100,
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'disabled')),
    explanation_template TEXT,
    source_codes TEXT,
    created_by INTEGER NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS rule_conditions (
    condition_id INTEGER PRIMARY KEY AUTOINCREMENT,
    rule_id INTEGER NOT NULL REFERENCES rules(rule_id) ON DELETE CASCADE,
    atom_id INTEGER NOT NULL REFERENCES atoms(atom_id) ON DELETE RESTRICT,
    cond_order INTEGER NOT NULL DEFAULT 0,
    UNIQUE (rule_id, atom_id)
);

CREATE INDEX IF NOT EXISTS idx_atoms_kind ON atoms(kind);
CREATE INDEX IF NOT EXISTS idx_atoms_crops ON atoms(crops);
CREATE INDEX IF NOT EXISTS idx_rules_status_priority ON rules(status, priority);
CREATE INDEX IF NOT EXISTS idx_rules_head_atom ON rules(head_atom_id);
CREATE INDEX IF NOT EXISTS idx_rule_conditions_atom ON rule_conditions(atom_id);