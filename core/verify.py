from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable

from core.models import Atom, InferenceResult, Rule

try:
    from pysat.solvers import Solver as PySATSolver  # type: ignore[import-not-found]

    PYSAT_AVAILABLE = True
except ImportError:
    PySATSolver = None
    PYSAT_AVAILABLE = False


@dataclass(frozen=True)
class CNFConversionStep:
    """Logs one step in converting a Horn rule into Conjunctive Normal Form."""

    rule_code: str
    stage: str  # "implication", "demorgan_negate_body", "disjunction_head", "cnf_clause"
    formula: str
    clause_literals: tuple[int, ...] = ()

@dataclass
class VerificationReport:
    """Result of CNF conversion and SAT/consistency verification."""

    pysat_available: bool
    solver_name: str
    satisfiable: bool | None
    contradictions: list[str] = field(default_factory=list)
    entailed_check_passed: bool | None = None
    cnf_clauses: list[list[int]] = field(default_factory=list)
    conversion_log: list[CNFConversionStep] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def format_log(self) -> str:
        lines: list[str] = []
        for step in self.conversion_log:
            clause_tag = f"  literals={list(step.clause_literals)}" if step.clause_literals else ""
            lines.append(f"[{step.rule_code}] ({step.stage}) {step.formula}{clause_tag}")
        return "\n".join(lines)

class CNFVerifier:
    """Converts Horn rules to CNF with step logs and runs PySAT consistency checks."""

    def __init__(self, atoms: dict[int, Atom], rules: Iterable[Rule]) -> None:
        self.atoms = atoms
        self.rules = [r for r in rules if r.is_active and r.condition_atom_ids]

    def _label(self, atom_id: int) -> str:
        atom = self.atoms.get(atom_id)
        return atom.name if atom else f"Atom_{atom_id}"

    def rule_to_cnf(self, rule: Rule) -> tuple[list[int], list[CNFConversionStep]]:
        """Convert (c1 ∧ ... ∧ ck) -> h into a single CNF clause [-c1, ..., -ck, h]."""
        cond_names = " ∧ ".join(self._label(cid) for cid in rule.condition_atom_ids)
        head_name = self._label(rule.head_atom_id)

        steps = [
            CNFConversionStep(
                rule_code=rule.rule_code,
                stage="implication",
                formula=f"({cond_names}) → {head_name}",
            ),
            CNFConversionStep(
                rule_code=rule.rule_code,
                stage="demorgan_negate_body",
                formula=f"¬({cond_names}) ∨ {head_name}",
            ),
        ]

        clause: list[int] = [-int(cid) for cid in rule.condition_atom_ids] + [int(rule.head_atom_id)]
        disj_parts = [f"¬{self._label(cid)}" for cid in rule.condition_atom_ids] + [head_name]

        steps.append(
            CNFConversionStep(
                rule_code=rule.rule_code,
                stage="cnf_clause",
                formula=" ∨ ".join(disj_parts),
                clause_literals=tuple(clause),
            )
        )
        return clause, steps

    def build_kb_cnf(self) -> tuple[list[list[int]], list[CNFConversionStep]]:
        clauses: list[list[int]] = []
        full_log: list[CNFConversionStep] = []
        for rule in self.rules:
            clause, steps = self.rule_to_cnf(rule)
            clauses.append(clause)
            full_log.extend(steps)
        return clauses, full_log

    def verify_result(
        self,
        result: InferenceResult,
        solver_name: str = "glucose3",
    ) -> VerificationReport:
        kb_clauses, conversion_log = self.build_kb_cnf()
        contradictions: list[str] = []
        notes: list[str] = []

        true_ids = set(result.all_true_fact_ids)
        false_ids = set(result.false_fact_ids)

        # Direct polarity conflict check
        overlap = sorted(true_ids & false_ids)
        for aid in overlap:
            contradictions.append(f"Atom '{self._label(aid)}' (id={aid}) is both TRUE and FALSE.")

        # Exclusive-group conflict check
        by_group: dict[str, list[Atom]] = {}
        for aid in true_ids:
            atom = self.atoms.get(aid)
            if atom and atom.exclusive_group:
                by_group.setdefault(atom.exclusive_group, []).append(atom)
        for group, group_atoms in sorted(by_group.items()):
            if len(group_atoms) > 1:
                names = ", ".join(a.name for a in group_atoms)
                contradictions.append(f"Exclusive group '{group}' has multiple TRUE atoms: {names}.")

        # Build unit clauses for assertions
        assumptions: list[int] = [int(aid) for aid in sorted(true_ids)] + [
            -int(aid) for aid in sorted(false_ids)
        ]

        if overlap:
            return VerificationReport(
                pysat_available=PYSAT_AVAILABLE,
                solver_name=solver_name,
                satisfiable=False,
                contradictions=contradictions,
                entailed_check_passed=False,
                cnf_clauses=kb_clauses,
                conversion_log=conversion_log,
                notes=["Skipped PySAT solve because direct TRUE/FALSE atom overlap was detected."],
            )

        if not PYSAT_AVAILABLE or PySATSolver is None:
            notes.append(
                "PySAT (python-sat) is not installed; ran structural & exclusive-group checks only."
            )
            return VerificationReport(
                pysat_available=False,
                solver_name="none (fallback)",
                satisfiable=None if not contradictions else False,
                contradictions=contradictions,
                entailed_check_passed=None,
                cnf_clauses=kb_clauses,
                conversion_log=conversion_log,
                notes=notes,
            )

        sat = False
        try:
            with PySATSolver(name=solver_name, bootstrap_with=kb_clauses) as solver:
                sat = bool(solver.solve(assumptions=assumptions))
        except Exception as exc:
            notes.append(f"PySAT solver '{solver_name}' error ({exc}); retrying with minisat22.")
            try:
                solver_name = "minisat22"
                with PySATSolver(name=solver_name, bootstrap_with=kb_clauses) as solver:
                    sat = bool(solver.solve(assumptions=assumptions))
            except Exception as exc2:
                notes.append(f"Fallback solver failed: {exc2}")
                return VerificationReport(
                    pysat_available=True,
                    solver_name=solver_name,
                    satisfiable=None,
                    contradictions=contradictions,
                    entailed_check_passed=None,
                    cnf_clauses=kb_clauses,
                    conversion_log=conversion_log,
                    notes=notes,
                )

        if not sat and not contradictions:
            contradictions.append(
                "CNF + asserted/derived fact assumptions are UNSAT (rule violation or contradiction)."
            )

        return VerificationReport(
            pysat_available=True,
            solver_name=solver_name,
            satisfiable=sat and not contradictions,
            contradictions=contradictions,
            entailed_check_passed=sat and not contradictions,
            cnf_clauses=kb_clauses,
            conversion_log=conversion_log,
            notes=notes,
        )