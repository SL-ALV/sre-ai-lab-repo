"""Experiment A: a fabricated finding (cites deploys/D9, which does not exist)
must score 0.0 and never converge, even at confidence 0.95."""
from sre_lab.evidence import EvidenceStore
from sre_lab.judge import judge
from sre_lab.models import EvidenceRef, Finding

s = EvidenceStore("INC-4821")
fake = Finding("application", "Release v9.9.9 broke everything", "cause",
               "application", 0.95,
               [EvidenceRef("deploys", "D9", "v9.9.9")], "2026-11-12T14:00:00Z")
d = judge([fake], s, "2026-11-12T14:05:00Z", 1)
print("score:", d.ranked[0].score, "| converged:", d.converged)
print("invalid_evidence:", d.invalid_evidence)
