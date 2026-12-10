"""Participant exercise 5.2: bounded multi-agent loop."""
from dataclasses import dataclass,field
from typing import Optional
from .models import Finding
MAX_ITERATIONS=3
@dataclass
class Diagnosis:
    incident_id:str
    status:str
    onset:Optional[str]
    tags:list[str]
    hints:list[str]
    iterations:list=field(default_factory=list)
    findings_by_iteration:list[list[Finding]]=field(default_factory=list)
    checks_that_resolved:list[str]=field(default_factory=list)
    @property
    def final(self):return self.iterations[-1]
def run_diagnosis(incident_id,memory=None,max_iterations=MAX_ITERATIONS,guard=None,model=None):
    raise NotImplementedError('run_diagnosis - Step 5.2')
