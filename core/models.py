from dataclasses import dataclass, field


@dataclass(frozen=True)
class Atom:
    """Represents a logical proposition/fact in the knowledge base"""

    atom_id: int
    name: str
    kind: str
    label_text: str
    ask_text: str | None = None
    exclusive_group: str | None = None
    crops: str = "all"

    def supports_crop(self, crop: str | None) -> bool:
        if not crop or self.crops.strip().lower() == "all":
            return True
        allowed = {c.strip().lower() for c in self.crops.split(",") if c.strip()}
        return crop.strip().lower() in allowed

@dataclass(frozen=True)
class Rule:
    """Represents a Horn-style implication rule: (c_1 AND c_2 AND ... AND c_k) -> head_atom"""

    rule_id: int
    rule_code: str
    module: str
    head_atom_id: int
    condition_atom_ids: tuple[int, ...]
    priority: int = 100
    status: str = "active"
    explanation_template: str | None = None
    source_codes: tuple[str, ...] = field(default_factory=tuple)

    @property
    def is_active(self) -> bool:
        return self.status.strip().lower() == "active"

@dataclass(frozen=True)
class ProofStep:
    """Records a single inference firing during forward or backward reasoning"""

    step_number: int
    inference_type: str
    rule_id: int | None
    rule_code: str | None
    module: str | None
    matched_atom_ids: tuple[int, ...]
    inferred_atom_id: int
    inferred_truth: bool = True
    priority: int = 0
    explanation: str | None = None
    source_codes: tuple[str, ...] = field(default_factory=tuple)

@dataclass
class InferenceResult:
    """Captures the full reasoning outcome for a set of initial facts"""

    initial_fact_ids: set[int]
    derived_fact_ids: set[int] = field(default_factory=set)
    false_fact_ids: set[int] = field(default_factory=set)
    fired_rule_ids: list[int] = field(default_factory=list)
    proof_steps: list[ProofStep] = field(default_factory=list)
    iterations: int = 0

    @property
    def all_true_fact_ids(self) -> set[int]:
        return self.initial_fact_ids | self.derived_fact_ids

    @property
    def inferred_in_order(self) -> list[int]:
        return [
            step.inferred_atom_id
            for step in self.proof_steps
            if step.inferred_truth
        ]