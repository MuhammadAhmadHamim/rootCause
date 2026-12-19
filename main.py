from __future__ import annotations

import sqlite3
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.engine import InferenceEngine, load_atoms, load_rules
from core.explainations import ExplanationBuilder, load_sources
from core.models import Rule
from core.verify import CNFVerifier
from gui.app import CropExpertApp, DEFAULT_DB_PATH


def _connect_sqlite(db_path: Path) -> sqlite3.Connection | None:
    """Open a fresh SQLite connection on the UI thread only."""
    if not db_path.exists():
        return None
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def _load_optional_auth() -> Any:
    """Attempt to load project auth helper if available; otherwise None (demo mode)."""
    try:
        import auth  # type: ignore[import-not-found]

        for attr in ("authenticate", "verify_user", "login"):
            fn = getattr(auth, attr, None)
            if callable(fn):
                return fn
    except ImportError:
        pass
    return None


def build_authenticate_callback(db_path: Path = DEFAULT_DB_PATH):
    """Returns authenticate(username, password) -> (username, role) | None."""
    auth_fn = _load_optional_auth()

    def authenticate(username: str, password: str) -> tuple[str, str] | None:
        user = username.strip()
        if not user:
            return None

        if callable(auth_fn):
            conn = _connect_sqlite(db_path)
            try:
                try:
                    result = auth_fn(conn, user, password) if conn is not None else auth_fn(user, password)
                except TypeError:
                    result = auth_fn(user, password)
            finally:
                if conn is not None:
                    conn.close()

            if isinstance(result, tuple) and len(result) == 2:
                return str(result[0]), str(result[1])
            if isinstance(result, dict) and result.get("role"):
                return str(result.get("username", user)), str(result["role"])
            return None

        # Fallback demo mode when auth.py is not wired
        if user == "admin" and password == "admin":
            return ("admin", "admin")
        if user == "farmer" and password == "farmer":
            return ("farmer", "farmer")
        return None

    return authenticate


def _cnn_prediction_to_facts(
    cnn_prediction: dict[str, Any] | None,
    name_to_id: dict[str, int],
) -> tuple[list[str], list[str]]:
    """Convert cnn_prediction into CNN_ConfHigh/Medium/Low and Dx_* fact names."""
    if not isinstance(cnn_prediction, dict):
        return [], []

    added_facts: list[str] = []
    notes: list[str] = []

    raw_conf = cnn_prediction.get("confidence")
    conf: float | None = float(raw_conf) if isinstance(raw_conf, (int, float)) else None
    if conf is not None:
        if conf > 1.0:
            conf = conf / 100.0
        if conf >= 0.80:
            conf_atom = "CNN_ConfHigh"
        elif conf >= 0.50:
            conf_atom = "CNN_ConfMedium"
        else:
            conf_atom = "CNN_ConfLow"

        if conf_atom in name_to_id:
            added_facts.append(conf_atom)
        else:
            notes.append(f"CNN confidence atom '{conf_atom}' not in atoms table; skipped.")

    raw_label = str(cnn_prediction.get("label") or "").strip()
    if raw_label:
        normalized = raw_label.replace(" ", "_").replace("-", "_")
        candidates = (
            [normalized]
            if normalized.startswith("Dx_")
            else [f"Dx_{normalized}", f"Dx_{normalized.split('___')[-1]}"]
        )
        matched = next((c for c in candidates if c in name_to_id), None)
        if matched:
            added_facts.append(matched)
        else:
            notes.append(f"No matching Dx_* atom for CNN label '{raw_label}'.")

    return added_facts, notes


def _build_trace_and_conflicts(
    engine_output: Any,
    rules_by_id: dict[int, Rule],
    atoms_by_id: dict[int, Any],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Build live trace entries and conflict-resolution summaries from engine output."""
    result = engine_output.result
    trace: list[dict[str, Any]] = []
    fired_by_head: dict[int, list[Rule]] = {}

    for step in result.proof_steps:
        if not getattr(step, "inferred_truth", True):
            continue
        if getattr(step, "inference_type", "") == "conjunction_introduction":
            continue

        rule = rules_by_id.get(step.rule_id) if step.rule_id is not None else None
        rule_code = step.rule_code or (rule.rule_code if rule else "LOGIC")
        derived_atom = (
            atoms_by_id[step.inferred_atom_id].name
            if step.inferred_atom_id in atoms_by_id
            else f"Atom#{step.inferred_atom_id}"
        )
        message = step.explanation or f"Step {step.step_number}: {rule_code} -> {derived_atom}"

        trace.append(
            {
                "step": step.step_number,
                "rule_code": rule_code,
                "derived_atom": derived_atom,
                "message": message,
            }
        )

        if rule is not None:
            fired_by_head.setdefault(step.inferred_atom_id, []).append(rule)

    conflicts: list[dict[str, Any]] = []
    for head_id, head_rules in fired_by_head.items():
        if len(head_rules) <= 1:
            continue
        ordered = sorted(head_rules, key=lambda r: (r.priority, r.rule_id))
        winner = ordered[0]
        head_name = atoms_by_id[head_id].name if head_id in atoms_by_id else f"Atom#{head_id}"
        conflicts.append(
            {
                "rules": [r.rule_code for r in ordered],
                "winner": winner.rule_code,
                "reason": (
                    f"Multiple active rules derived {head_name}; "
                    f"{winner.rule_code} won by priority ({winner.priority})."
                ),
            }
        )

    return trace, conflicts


def _check_entailment_with_verifier(
    verifier: CNFVerifier,
    result: Any,
    atoms_by_id: dict[int, Any],
) -> bool | None:
    """Check whether KB + facts + ¬conclusion is UNSAT for each derived conclusion."""
    derived_ids = sorted(getattr(result, "derived_fact_ids", set()) or ())
    if not derived_ids:
        return None

    solve_fn = getattr(verifier, "is_entailed", None) or getattr(verifier, "check_entailment", None)
    if callable(solve_fn):
        try:
            return bool(solve_fn(result))
        except Exception:
            return None

    # Fallback using PySAT directly if available on the environment
    try:
        from pysat.solvers import Solver as PySATSolver  # type: ignore[import-not-found]
    except ImportError:
        return None

    kb_clauses, _ = verifier.build_kb_cnf()
    assumptions = [int(aid) for aid in sorted(result.all_true_fact_ids)] + [
        -int(aid) for aid in sorted(result.false_fact_ids)
    ]

    try:
        for head_id in derived_ids:
            if head_id not in atoms_by_id:
                continue
            with PySATSolver(name="glucose3", bootstrap_with=kb_clauses) as solver:
                if solver.solve(assumptions=[*assumptions, -int(head_id)]):
                    return False
        return True
    except Exception:
        return None


def build_diagnosis_pipeline(db_path: Path = DEFAULT_DB_PATH):
    """Returns on_run_diagnosis(payload) -> result_payload (runs on UI thread)."""

    def run_diagnosis(payload: dict[str, Any]) -> dict[str, Any]:
        input_facts: list[str] = list(payload.get("input_facts", []))
        false_facts: list[str] = list(payload.get("false_facts", []))
        cnn_prediction: dict[str, Any] | None = payload.get("cnn_prediction")

        conn = _connect_sqlite(db_path)
        if conn is None:
            return {
                "report_text": (
                    f"Database not found at {db_path}.\n"
                    f"Selected inputs: {', '.join(input_facts) or 'None'}"
                ),
                "proof_text": "No SQLite DB loaded; cannot run Horn-clause proof.",
                "trace": [],
                "conflicts": [],
                "verification": {
                    "satisfiable": None,
                    "entailment_verified": None,
                    "solver_name": "none",
                    "clause_count": 0,
                    "contradictions": [],
                    "notes": [f"Missing DB: {db_path}"],
                    "conversion_log_text": "",
                },
            }

        try:
            atoms = load_atoms(conn)
            rules = load_rules(conn, active_only=True)
            sources = load_sources(conn)
        finally:
            conn.close()

        name_to_id = {atom.name: aid for aid, atom in atoms.items()}
        rules_by_id = {r.rule_id: r for r in rules}

        cnn_facts, cnn_notes = _cnn_prediction_to_facts(cnn_prediction, name_to_id)
        combined_facts = list(dict.fromkeys([*input_facts, *cnn_facts]))

        missing_inputs = [name for name in combined_facts if name not in name_to_id]
        initial_ids = [name_to_id[name] for name in combined_facts if name in name_to_id]
        initial_false_ids = [name_to_id[name] for name in false_facts if name in name_to_id]

        engine = InferenceEngine(atoms=atoms, rules=rules)
        engine_output = engine.run(
            initial_fact_ids=initial_ids,
            initial_false_fact_ids=initial_false_ids,
        )

        explainer = ExplanationBuilder(atoms=atoms, rules=rules, sources=sources)
        report = explainer.build_report(engine_output, include_proof=True)
        report_text = report.to_plain_text()
        if missing_inputs:
            report_text += f"\n\n[WARNING] Unknown input atoms skipped: {', '.join(missing_inputs)}"
        if cnn_notes:
            report_text += "\n\n[CNN FACTS]\n- " + "\n- ".join(cnn_notes)

        proof_text = engine_output.format_proof() or "No rules fired for the selected facts."
        trace, conflicts = _build_trace_and_conflicts(engine_output, rules_by_id, atoms)

        verifier = CNFVerifier(atoms=atoms, rules=rules)
        verification = verifier.verify_result(engine_output.result)
        entailment_verified = _check_entailment_with_verifier(verifier, engine_output.result, atoms)

        notes = list(verification.notes)
        notes.extend(cnn_notes)

        return {
            "report_text": report_text,
            "proof_text": proof_text,
            "trace": trace,
            "conflicts": conflicts,
            "derived_atoms": [
                atoms[aid].name for aid in sorted(engine_output.result.derived_fact_ids) if aid in atoms
            ],
            "fired_rule_ids": engine_output.result.fired_rule_ids,
            "verification": {
                "satisfiable": verification.satisfiable,
                "entailment_verified": entailment_verified,
                "solver_name": verification.solver_name,
                "clause_count": len(verification.cnf_clauses),
                "contradictions": verification.contradictions,
                "notes": notes,
                "conversion_log_text": verification.format_log(),
            },
        }

    return run_diagnosis


def build_rule_validator(db_path: Path = DEFAULT_DB_PATH):
    """Returns on_validate_rule(rule_payload) -> (is_valid, message) using CNF + SAT check."""

    def validate_rule(rule_payload: dict[str, Any]) -> tuple[bool, str]:
        conn = _connect_sqlite(db_path)
        if conn is None:
            return False, f"SQLite DB not found at {db_path}."

        try:
            atoms = load_atoms(conn)
            rules = load_rules(conn, active_only=False)
        finally:
            conn.close()

        code = str(rule_payload.get("rule_code", "")).strip()
        module = str(rule_payload.get("module", "")).strip()
        priority = int(rule_payload.get("priority", 100))
        status = str(rule_payload.get("status", "active")).strip()
        template = rule_payload.get("explanation_template")

        existing_map = {r.rule_code: r for r in rules}
        existing = existing_map.get(code)
        if existing is None:
            return True, "New rule code; no existing condition graph to contradict."

        candidate = Rule(
            rule_id=existing.rule_id,
            rule_code=code,
            module=module or existing.module,
            head_atom_id=existing.head_atom_id,
            condition_atom_ids=existing.condition_atom_ids,
            priority=priority,
            status=status,
            explanation_template=template,
            source_codes=existing.source_codes,
        )

        updated_rules = [candidate if r.rule_code == code else r for r in rules]
        verifier = CNFVerifier(atoms=atoms, rules=updated_rules)
        clauses, _ = verifier.build_kb_cnf()

        try:
            from pysat.solvers import Solver as PySATSolver  # type: ignore[import-not-found]
        except ImportError:
            return True, "PySAT unavailable; passed structural rule check."

        try:
            with PySATSolver(name="glucose3", bootstrap_with=clauses) as solver:
                sat = bool(solver.solve())
        except Exception as exc:
            return False, f"SAT validation error: {exc}"

        if not sat:
            return False, f"Rejected: rule '{code}' makes the KB CNF UNSAT (contradiction)."
        return True, f"Validated '{code}' (KB CNF is SAT)."

    return validate_rule


def predict_cnn_stub(image_path: str) -> dict[str, Any]:
    """Worker-thread CNN hook (never share a SQLite connection with this callback)."""
    return {
        "label": Path(image_path).stem,
        "confidence": None,
        "note": "Stub CNN hook (attach PlantVillage model in main.py).",
    }


def main() -> None:
    db_path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_DB_PATH
    app = CropExpertApp(
        db_path,
        on_run_diagnosis=build_diagnosis_pipeline(db_path),
        on_predict_cnn=predict_cnn_stub,
        authenticate=build_authenticate_callback(db_path),
        on_validate_rule=build_rule_validator(db_path),
    )
    app.mainloop()


if __name__ == "__main__":
    main()