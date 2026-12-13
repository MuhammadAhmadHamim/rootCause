from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field

from core.models import Atom, InferenceResult, ProofStep, Rule

def _to_roman_numeral(num: int) -> str:
    """Convert a positive integer (1..3999) to lowercase Roman numeral for (i), (ii)..."""
    numerals = [
        (1000, "m"),
        (900, "cm"),
        (500, "d"),
        (400, "cd"),
        (100, "c"),
        (90, "xc"),
        (50, "l"),
        (40, "xl"),
        (10, "x"),
        (9, "ix"),
        (5, "v"),
        (4, "iv"),
        (1, "i"),
    ]
    n = max(1, num)
    parts: list[str] = []
    for value, symbol in numerals:
        while n >= value:
            parts.append(symbol)
            n -= value
    return "".join(parts)

@dataclass
class FormattedProofLine:
    """Human-readable proof entry matching my (i), (ii) step-by-step style"""

    step_label: str
    premises_used: list[str]
    lines: list[str]
    conclusion: str
    inference_rule: str
    inferred_atom_id: int | None = None
    inferred_truth: bool = True

    def render_block(self) -> str:
        header = f"({self.step_label}) Using {' & '.join(self.premises_used)}," if self.premises_used else f"({self.step_label})"
        body = "\n".join(self.lines)
        footer = f"Conclusion: {self.conclusion}   ({self.inference_rule})"
        return f"{header}\n{body}\n{footer}" if body else f"{header}\n{footer}"

@dataclass
class EngineRunOutput:
    """Full result of running the reasoning engine, including formatted proof lines"""

    result: InferenceResult
    proof_lines: list[FormattedProofLine] = field(default_factory=list)
    transitive_implications: list[tuple[int, int, tuple[str, ...]]] = field(default_factory=list)

    def format_proof(self) -> str:
        return "\n\n".join(item.render_block() for item in self.proof_lines)

def load_atoms(conn: sqlite3.Connection) -> dict[int, Atom]:
    """Load all atoms from SQLite keyed by atom_id"""
    rows = conn.execute(
        """
        SELECT atom_id, name, kind, label_text, ask_text, exclusive_group, crops
        FROM atoms
        ORDER BY atom_id ASC
        """
    ).fetchall()

    atoms: dict[int, Atom] = {}
    for row in rows:
        atom = Atom(
            atom_id=int(row["atom_id"]),
            name=str(row["name"]),
            kind=str(row["kind"]),
            label_text=str(row["label_text"]),
            ask_text=row["ask_text"],
            exclusive_group=row["exclusive_group"],
            crops=str(row["crops"] or "all"),
        )
        atoms[atom.atom_id] = atom
    return atoms

def load_rules(conn: sqlite3.Connection, active_only: bool = True) -> list[Rule]:
    """Load rules and their ordered condition atom IDs from SQLite"""
    sql = """
        SELECT rule_id, rule_code, module, head_atom_id, priority, status,
               explanation_template, source_codes
        FROM rules
    """
    params: list[object] = []
    if active_only:
        sql += " WHERE LOWER(status) = 'active'"
    sql += " ORDER BY priority ASC, rule_id ASC"

    rule_rows = conn.execute(sql, params).fetchall()
    cond_rows = conn.execute(
        """
        SELECT rule_id, atom_id
        FROM rule_conditions
        ORDER BY rule_id ASC, cond_order ASC
        """
    ).fetchall()

    conditions_by_rule: dict[int, list[int]] = {}
    for crow in cond_rows:
        rid = int(crow["rule_id"])
        conditions_by_rule.setdefault(rid, []).append(int(crow["atom_id"]))

    rules: list[Rule] = []
    for rrow in rule_rows:
        rid = int(rrow["rule_id"])
        raw_sources = str(rrow["source_codes"] or "")
        sources = tuple(s.strip() for s in raw_sources.split(",") if s.strip())
        rules.append(
            Rule(
                rule_id=rid,
                rule_code=str(rrow["rule_code"]),
                module=str(rrow["module"]),
                head_atom_id=int(rrow["head_atom_id"]),
                condition_atom_ids=tuple(conditions_by_rule.get(rid, ())),
                priority=int(rrow["priority"] if rrow["priority"] is not None else 100),
                status=str(rrow["status"] or "active"),
                explanation_template=rrow["explanation_template"],
                source_codes=sources,
            )
        )
    return rules

class InferenceEngine:
    """Forward-chaining Horn-clause engine supporting classic deductive forms"""

    def __init__(
        self,
        atoms: dict[int, Atom],
        rules: list[Rule],
        use_label_names: bool = True,
    ) -> None:
        self.atoms = atoms
        self.rules = [r for r in rules if r.is_active and r.condition_atom_ids]
        self.use_label_names = use_label_names
        self.name_to_id: dict[str, int] = {atom.name: atom.atom_id for atom in atoms.values()}

    def atom_label(self, atom_id: int) -> str:
        atom = self.atoms.get(atom_id)
        if atom is None:
            return f"Atom#{atom_id}"
        return atom.label_text if self.use_label_names and atom.label_text else atom.name

    def format_conjunction(self, atom_ids: list[int] | tuple[int, ...]) -> str:
        return "∧".join(self.atom_label(aid) for aid in atom_ids)

    def format_implication(self, cond_ids: tuple[int, ...], head_id: int) -> str:
        return f"{self.format_conjunction(cond_ids)}→{self.atom_label(head_id)}"

    def simplify_conjunction(self, atom_ids: tuple[int, ...]) -> list[int]:
        """Conjunctive Simplification: from (A ∧ B ...), extract individual conjuncts"""
        return list(atom_ids)

    def introduce_disjunction(self, known_atom_id: int, other_atom_ids: list[int]) -> str:
        """Disjunctive Addition/Simplification: from P, form (P ∨ Q ...)"""
        parts = [self.atom_label(known_atom_id)] + [self.atom_label(aid) for aid in other_atom_ids]
        return "∨".join(parts)

    def disjunctive_syllogism(
        self,
        disjunct_ids: list[int],
        false_atom_ids: set[int],
    ) -> list[int]:
        """Disjunctive Syllogism: if (P1 ∨ P2 ∨ ...) holds and some disjuncts are false,
        return remaining candidate disjuncts (and if only one remains, it is forced true)"""
        return [aid for aid in disjunct_ids if aid not in false_atom_ids]

    def hypothetical_syllogism(self) -> list[tuple[int, int, tuple[str, ...]]]:
        """Hypothetical Syllogism: derive transitive chains (A -> B and B -> C => A -> C)
        for single-condition rules"""
        single_hop: dict[int, list[tuple[int, str]]] = {}
        for rule in self.rules:
            if len(rule.condition_atom_ids) == 1:
                src = rule.condition_atom_ids[0]
                single_hop.setdefault(src, []).append((rule.head_atom_id, rule.rule_code))

        derived_chains: list[tuple[int, int, tuple[str, ...]]] = []
        for start, first_hops in single_hop.items():
            for mid, code1 in first_hops:
                for end, code2 in single_hop.get(mid, []):
                    if end != start:
                        derived_chains.append((start, end, (code1, code2)))
        return derived_chains

    def _modus_tollens_pass(
        self,
        true_facts: set[int],
        false_facts: set[int],
        fact_ref: dict[int, str],
        proof_steps: list[ProofStep],
        proof_lines: list[FormattedProofLine],
        step_counter: int,
    ) -> tuple[int, bool]:
        """Modus Tollens: if (C1 ∧ ... ∧ Ck) -> H, H is false, and all conditions except one
        are true, then the remaining condition must be false."""
        changed = False
        for rule in self.rules:
            if rule.head_atom_id not in false_facts:
                continue
            missing = [cid for cid in rule.condition_atom_ids if cid not in true_facts]
            if len(missing) == 1:
                target_false = missing[0]
                if target_false in false_facts or target_false in true_facts:
                    continue

                false_facts.add(target_false)
                changed = True
                step_counter += 1
                label = _to_roman_numeral(step_counter)

                cond_refs = [fact_ref[cid] for cid in rule.condition_atom_ids if cid in fact_ref]
                head_ref = fact_ref.get(rule.head_atom_id, f"!{self.atom_label(rule.head_atom_id)}")
                premises_used = [rule.rule_code, *cond_refs, head_ref]

                lines = [
                    self.format_implication(rule.condition_atom_ids, rule.head_atom_id),
                    f"¬{self.atom_label(rule.head_atom_id)}",
                ]
                for cid in rule.condition_atom_ids:
                    if cid != target_false:
                        lines.append(self.atom_label(cid))

                conclusion_str = f"¬{self.atom_label(target_false)}"
                proof_lines.append(
                    FormattedProofLine(
                        step_label=label,
                        premises_used=premises_used,
                        lines=lines,
                        conclusion=conclusion_str,
                        inference_rule="Modus Tollens",
                        inferred_atom_id=target_false,
                        inferred_truth=False,
                    )
                )
                proof_steps.append(
                    ProofStep(
                        step_number=step_counter,
                        inference_type="modus_tollens",
                        rule_id=rule.rule_id,
                        rule_code=rule.rule_code,
                        module=rule.module,
                        matched_atom_ids=tuple(cid for cid in rule.condition_atom_ids if cid in true_facts),
                        inferred_atom_id=target_false,
                        inferred_truth=False,
                        priority=rule.priority,
                        explanation=f"({label}) {conclusion_str} via Modus Tollens on {rule.rule_code}",
                        source_codes=rule.source_codes,
                    )
                )
                fact_ref[target_false] = label
                break
        return step_counter, changed

    def run(
        self,
        initial_fact_ids: set[int] | list[int],
        initial_false_fact_ids: set[int] | list[int] | None = None,
        enable_modus_tollens: bool = True,
        max_iterations: int = 1000,
    ) -> EngineRunOutput:
        """Run forward chaining with Modus Ponens & Conjunction Introduction."""
        init_true = set(initial_fact_ids)
        init_false = set(initial_false_fact_ids or ())
        true_facts = set(init_true)
        false_facts = set(init_false)
        derived_facts: set[int] = set()
        fired_rule_ids: list[int] = []
        proof_steps: list[ProofStep] = []
        proof_lines: list[FormattedProofLine] = []

        # Track step labels like "(i)", "(ii)" for initial facts or rules if needed
        fact_ref: dict[int, str] = {}
        for idx, fid in enumerate(sorted(init_true), start=1):
            fact_ref[fid] = f"init_{idx}"

        step_counter = 0
        iterations = 0

        while iterations < max_iterations:
            iterations += 1
            eligible_rules = [
                r
                for r in self.rules
                if r.head_atom_id not in true_facts
                and all(cid in true_facts for cid in r.condition_atom_ids)
            ]

            if eligible_rules:
                # Rules are already sorted by (priority ASC, rule_id ASC)
                chosen = eligible_rules[0]

                # If a rule has multiple conditions (e.g. D ∧ E -> F), record Conjunction Introduction first
                conjunction_label: str | None = None
                if len(chosen.condition_atom_ids) > 1:
                    step_counter += 1
                    conj_label = _to_roman_numeral(step_counter)
                    conjunction_label = conj_label
                    conj_premises = [fact_ref.get(cid, self.atom_label(cid)) for cid in chosen.condition_atom_ids]
                    conj_lines = [self.atom_label(cid) for cid in chosen.condition_atom_ids]
                    conj_conclusion = self.format_conjunction(chosen.condition_atom_ids)

                    proof_lines.append(
                        FormattedProofLine(
                            step_label=conj_label,
                            premises_used=conj_premises,
                            lines=conj_lines,
                            conclusion=conj_conclusion,
                            inference_rule="Conjunction Introduction",
                            inferred_atom_id=None,
                            inferred_truth=True,
                        )
                    )
                    proof_steps.append(
                        ProofStep(
                            step_number=step_counter,
                            inference_type="conjunction_introduction",
                            rule_id=chosen.rule_id,
                            rule_code=chosen.rule_code,
                            module=chosen.module,
                            matched_atom_ids=chosen.condition_atom_ids,
                            inferred_atom_id=chosen.condition_atom_ids[-1],
                            inferred_truth=True,
                            priority=chosen.priority,
                            explanation=f"({conj_label}) Formed {conj_conclusion} via Conjunction Introduction",
                            source_codes=chosen.source_codes,
                        )
                    )

                # Now apply Modus Ponens to derive head_atom_id
                step_counter += 1
                mp_label = _to_roman_numeral(step_counter)
                derived_facts.add(chosen.head_atom_id)
                true_facts.add(chosen.head_atom_id)
                fired_rule_ids.append(chosen.rule_id)
                fact_ref[chosen.head_atom_id] = mp_label

                if len(chosen.condition_atom_ids) == 1:
                    cond_id = chosen.condition_atom_ids[0]
                    cond_ref = fact_ref.get(cond_id, self.atom_label(cond_id))
                    premises_used = [chosen.rule_code, cond_ref]
                    mp_lines = [
                        self.format_implication(chosen.condition_atom_ids, chosen.head_atom_id),
                        self.atom_label(cond_id),
                    ]
                else:
                    conj_ref = conjunction_label or "conj"
                    premises_used = [chosen.rule_code, conj_ref]
                    mp_lines = [
                        self.format_implication(chosen.condition_atom_ids, chosen.head_atom_id),
                        self.format_conjunction(chosen.condition_atom_ids),
                    ]

                head_label_text = self.atom_label(chosen.head_atom_id)
                proof_lines.append(
                    FormattedProofLine(
                        step_label=mp_label,
                        premises_used=premises_used,
                        lines=mp_lines,
                        conclusion=head_label_text,
                        inference_rule="Modus Ponens",
                        inferred_atom_id=chosen.head_atom_id,
                        inferred_truth=True,
                    )
                )
                proof_steps.append(
                    ProofStep(
                        step_number=step_counter,
                        inference_type="modus_ponens",
                        rule_id=chosen.rule_id,
                        rule_code=chosen.rule_code,
                        module=chosen.module,
                        matched_atom_ids=chosen.condition_atom_ids,
                        inferred_atom_id=chosen.head_atom_id,
                        inferred_truth=True,
                        priority=chosen.priority,
                        explanation=f"({mp_label}) {head_label_text} via Modus Ponens ({chosen.rule_code})",
                        source_codes=chosen.source_codes,
                    )
                )
                continue

            if enable_modus_tollens and false_facts:
                step_counter, mt_changed = self._modus_tollens_pass(
                    true_facts=true_facts,
                    false_facts=false_facts,
                    fact_ref=fact_ref,
                    proof_steps=proof_steps,
                    proof_lines=proof_lines,
                    step_counter=step_counter,
                )
                if mt_changed:
                    continue

            break

        result = InferenceResult(
            initial_fact_ids=init_true,
            derived_fact_ids=derived_facts,
            false_fact_ids=false_facts,
            fired_rule_ids=fired_rule_ids,
            proof_steps=proof_steps,
            iterations=iterations,
        )
        return EngineRunOutput(
            result=result,
            proof_lines=proof_lines,
            transitive_implications=self.hypothetical_syllogism(),
        )