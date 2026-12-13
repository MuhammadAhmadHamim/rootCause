import json
from pathlib import Path

from core.engine import InferenceEngine, load_atoms, load_rules
from db.database import DEFAULT_DB_PATH, get_connection


def run_suite(cases_path: Path = Path("tests/cases.json"), db_path: Path = DEFAULT_DB_PATH) -> None:
    suite = json.loads(cases_path.read_text(encoding="utf-8"))
    conn = get_connection(db_path)
    try:
        atoms = load_atoms(conn)
        rules = load_rules(conn, active_only=True)
    finally:
        conn.close()

    engine = InferenceEngine(atoms=atoms, rules=rules)
    id_to_name = {aid: atom.name for aid, atom in atoms.items()}
    rule_id_to_code = {rule.rule_id: rule.rule_code for rule in rules}

    passed = 0
    failures: list[str] = []

    for case in suite["tests"]:
        test_id = case["test_id"]
        unknown_inputs = [name for name in case["input_facts"] if name not in engine.name_to_id]
        if unknown_inputs:
            failures.append(f"{test_id}: unknown input atoms {unknown_inputs}")
            continue

        init_ids = [engine.name_to_id[name] for name in case["input_facts"]]
        false_ids = [engine.name_to_id[name] for name in case.get("false_facts", []) if name in engine.name_to_id]

        output = engine.run(initial_fact_ids=init_ids, initial_false_fact_ids=false_ids)
        all_true_names = {id_to_name[aid] for aid in output.result.all_true_fact_ids if aid in id_to_name}
        fired_codes = {rule_id_to_code[rid] for rid in output.result.fired_rule_ids if rid in rule_id_to_code}

        expected = case["expected"]
        case_errors: list[str] = []

        for req_atom in expected["must_contain_atoms"]:
            if req_atom not in all_true_names:
                case_errors.append(f"missing expected atom '{req_atom}'")

        for bad_atom in expected["must_not_contain_atoms"]:
            if bad_atom in all_true_names:
                case_errors.append(f"derived forbidden atom '{bad_atom}'")

        for prefix in expected["must_not_contain_prefixes"]:
            matched = [name for name in all_true_names if name.startswith(prefix)]
            if matched:
                case_errors.append(f"derived forbidden prefix '{prefix}*' -> {sorted(matched)}")

        for req_rule in expected["must_fire_rule_codes"]:
            if req_rule not in fired_codes:
                case_errors.append(f"target rule '{req_rule}' did not fire")

        for bad_rule in expected["must_not_fire_rule_codes"]:
            if bad_rule in fired_codes:
                case_errors.append(f"forbidden rule '{bad_rule}' fired")

        if case_errors:
            failures.append(f"{test_id}: " + "; ".join(case_errors))
        else:
            passed += 1

    total = len(suite["tests"])
    print(f"Passed {passed}/{total} cases.")
    for err in failures:
        print(f"  FAIL -> {err}")


if __name__ == "__main__":
    run_suite()