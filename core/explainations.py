from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field

from core.engine import EngineRunOutput
from core.models import Atom, ProofStep, Rule

@dataclass(frozen=True)
class SourceCitation:
    """Reference metadata loaded from the SQLite sources table."""

    source_code: str
    title: str
    author_or_org: str | None = None
    year: int | None = None
    url_or_notes: str | None = None

    def format_short(self) -> str:
        parts = [self.source_code, self.title]
        meta = ", ".join(p for p in (self.author_or_org, str(self.year) if self.year else None) if p)
        if meta:
            parts.append(f"({meta})")
        return " — ".join(parts) if len(parts) == 2 else f"{parts[0]}: {parts[1]} {parts[2]}"

@dataclass
class DiagnosisSummary:
    """Structured explanation bundle for a derived diagnosis, risk, or action."""

    atom_id: int
    atom_name: str
    label_text: str
    category: str  # "diagnosis", "risk", "action", or "derived"
    why_text: str
    supporting_rule_codes: list[str] = field(default_factory=list)
    supporting_steps: list[ProofStep] = field(default_factory=list)
    citations: list[SourceCitation] = field(default_factory=list)

@dataclass
class ExplanationReport:
    """Complete human-readable report built from an EngineRunOutput."""

    crop_label: str | None
    active_input_labels: list[str]
    diagnoses: list[DiagnosisSummary] = field(default_factory=list)
    risks: list[DiagnosisSummary] = field(default_factory=list)
    recommended_actions: list[DiagnosisSummary] = field(default_factory=list)
    other_derived: list[DiagnosisSummary] = field(default_factory=list)
    proof_text: str = ""
    all_citations: list[SourceCitation] = field(default_factory=list)

    def to_plain_text(self) -> str:
        sections: list[str] = []
        header = "=== CROP DISEASE DIAGNOSTIC REPORT ==="
        if self.crop_label:
            header += f"\nCrop: {self.crop_label}"
        if self.active_input_labels:
            header += f"\nObserved Facts: {', '.join(self.active_input_labels)}"
        sections.append(header)

        def _fmt_group(title: str, items: list[DiagnosisSummary]) -> str:
            if not items:
                return f"[{title}]\n  None derived."
            lines = [f"[{title}]"]
            for item in items:
                rules_str = ", ".join(item.supporting_rule_codes) if item.supporting_rule_codes else "N/A"
                lines.append(f"  - {item.label_text} ({item.atom_name}) [Rules: {rules_str}]")
                lines.append(f"    Why: {item.why_text}")
                if item.citations:
                    cites = "; ".join(c.format_short() for c in item.citations)
                    lines.append(f"    Sources: {cites}")
            return "\n".join(lines)

        sections.append(_fmt_group("SUSPECTED DISEASES", self.diagnoses))
        sections.append(_fmt_group("SPREAD / SEVERITY RISKS", self.risks))
        sections.append(_fmt_group("RECOMMENDED FIELD ACTIONS", self.recommended_actions))

        if self.other_derived:
            sections.append(_fmt_group("OTHER DERIVED FACTS", self.other_derived))

        if self.proof_text:
            sections.append(f"[STEP-BY-STEP LOGIC PROOF]\n{self.proof_text}")

        return "\n\n".join(sections)

def load_sources(conn: sqlite3.Connection) -> dict[str, SourceCitation]:
    """Load source citations from SQLite if a sources table exists."""
    table_check = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='sources'"
    ).fetchone()
    if not table_check:
        return {}

    rows = conn.execute("SELECT * FROM sources").fetchall()
    sources: dict[str, SourceCitation] = {}
    for row in rows:
        keys = set(row.keys())
        code_col = "source_code" if "source_code" in keys else "code"
        if code_col not in keys or not row[code_col]:
            continue
        code = str(row[code_col]).strip()
        title = str(row["title"]) if "title" in keys and row["title"] else code
        author = str(row["author"]) if "author" in keys and row["author"] else (
            str(row["organization"]) if "organization" in keys and row["organization"] else None
        )
        year_val = None
        if "year" in keys and row["year"] is not None:
            try:
                year_val = int(row["year"])
            except (TypeError, ValueError):
                year_val = None
        notes = str(row["url"]) if "url" in keys and row["url"] else (
            str(row["notes"]) if "notes" in keys and row["notes"] else None
        )
        sources[code] = SourceCitation(
            source_code=code,
            title=title,
            author_or_org=author,
            year=year_val,
            url_or_notes=notes,
        )
    return sources

class ExplanationBuilder:
    """Builds human-readable diagnostic explanations, remedies, and citations."""

    def __init__(
        self,
        atoms: dict[int, Atom],
        rules: list[Rule],
        sources: dict[str, SourceCitation] | None = None,
    ) -> None:
        self.atoms = atoms
        self.rules_by_id: dict[int, Rule] = {r.rule_id: r for r in rules}
        self.sources = sources or {}

    @staticmethod
    def classify_atom(atom: Atom) -> str:
        if atom.name.startswith("Sus_"):
            return "diagnosis"
        if atom.name.startswith("Risk_"):
            return "risk"
        if atom.name.startswith("Act_"):
            return "action"
        return "derived"

    def _render_rule_reason(self, rule: Rule | None, step: ProofStep) -> str:
        matched_labels = [
            self.atoms[aid].label_text if aid in self.atoms else f"Atom#{aid}"
            for aid in step.matched_atom_ids
        ]
        head_label = (
            self.atoms[step.inferred_atom_id].label_text
            if step.inferred_atom_id in self.atoms
            else f"Atom#{step.inferred_atom_id}"
        )

        if rule and rule.explanation_template:
            try:
                return rule.explanation_template.format(
                    conditions=", ".join(matched_labels),
                    conclusion=head_label,
                    rule_code=rule.rule_code,
                )
            except KeyError:
                pass

        cond_summary = " AND ".join(matched_labels) if matched_labels else "prior facts"
        code_tag = f" [{rule.rule_code}]" if rule else ""
        return f"Derived '{head_label}' from {cond_summary}{code_tag}."

    def build_report(
        self,
        engine_output: EngineRunOutput,
        include_proof: bool = True,
    ) -> ExplanationReport:
        result = engine_output.result

        crop_label: str | None = None
        active_input_labels: list[str] = []
        for aid in sorted(result.initial_fact_ids):
            atom = self.atoms.get(aid)
            if not atom:
                continue
            active_input_labels.append(atom.label_text or atom.name)
            if atom.name.startswith("Crop_") and crop_label is None:
                crop_label = atom.label_text or atom.name

        # Group true proof steps by inferred_atom_id
        steps_by_atom: dict[int, list[ProofStep]] = {}
        for step in result.proof_steps:
            if step.inferred_truth and step.inference_type != "conjunction_introduction":
                steps_by_atom.setdefault(step.inferred_atom_id, []).append(step)

        diagnoses: list[DiagnosisSummary] = []
        risks: list[DiagnosisSummary] = []
        recommended_actions: list[DiagnosisSummary] = []
        other_derived: list[DiagnosisSummary] = []
        seen_source_codes: list[str] = []

        # Preserve derivation order using inferred_in_order
        seen_derived_ids: list[int] = []
        for aid in result.inferred_in_order:
            if aid not in seen_derived_ids:
                seen_derived_ids.append(aid)
        for aid in sorted(result.derived_fact_ids):
            if aid not in seen_derived_ids:
                seen_derived_ids.append(aid)

        for aid in seen_derived_ids:
            atom = self.atoms.get(aid)
            if not atom:
                continue

            category = self.classify_atom(atom)
            atom_steps = steps_by_atom.get(aid, [])
            rule_codes: list[str] = []
            reasons: list[str] = []
            item_citations: list[SourceCitation] = []
            seen_item_codes: set[str] = set()

            for st in atom_steps:
                rule = self.rules_by_id.get(st.rule_id) if st.rule_id is not None else None
                if rule and rule.rule_code not in rule_codes:
                    rule_codes.append(rule.rule_code)
                reasons.append(self._render_rule_reason(rule, st))

                codes = st.source_codes or (rule.source_codes if rule else ())
                for sc in codes:
                    if sc not in seen_item_codes:
                        seen_item_codes.add(sc)
                        if sc not in seen_source_codes:
                            seen_source_codes.append(sc)
                        if sc in self.sources:
                            item_citations.append(self.sources[sc])
                        else:
                            item_citations.append(SourceCitation(source_code=sc, title=sc))

            summary = DiagnosisSummary(
                atom_id=atom.atom_id,
                atom_name=atom.name,
                label_text=atom.label_text or atom.name,
                category=category,
                why_text=" ".join(reasons) if reasons else f"Derived {atom.label_text or atom.name}.",
                supporting_rule_codes=rule_codes,
                supporting_steps=atom_steps,
                citations=item_citations,
            )

            if category == "diagnosis":
                diagnoses.append(summary)
            elif category == "risk":
                risks.append(summary)
            elif category == "action":
                recommended_actions.append(summary)
            else:
                other_derived.append(summary)

        all_citations = [
            self.sources[sc] if sc in self.sources else SourceCitation(source_code=sc, title=sc)
            for sc in seen_source_codes
        ]

        return ExplanationReport(
            crop_label=crop_label,
            active_input_labels=active_input_labels,
            diagnoses=diagnoses,
            risks=risks,
            recommended_actions=recommended_actions,
            other_derived=other_derived,
            proof_text=engine_output.format_proof() if include_proof else "",
            all_citations=all_citations,
        )