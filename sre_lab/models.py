from dataclasses import dataclass, field
from typing import Optional
@dataclass(frozen=True)
class EvidenceRef:
    source: str
    locator: str
    excerpt: str
@dataclass
class Finding:
    agent: str
    hypothesis: str
    kind: str
    category: str
    confidence: float
    evidence: list[EvidenceRef]
    first_signal: Optional[str] = None
    reasoning: str = ''
    iteration: int = 1
    revised_from: Optional[str] = None
@dataclass
class ReEvaluationRequest:
    agent: str
    question: str
    focus: list[str] = field(default_factory=list)
    reason: str = ''
@dataclass
class Lesson:
    lesson_id: str
    pattern: list[str]
    check: list[str]
    root_cause_category: str
    source_incident: str
    confirmed_by: str
@dataclass
class ProposedAction:
    action: str
    target: str
    rationale: str
    risk: str
    requires_human_approval: bool = True
