"""Deterministic Judge. Participant exercise 4."""
from dataclasses import dataclass,field
from typing import Optional
from .models import Finding,ReEvaluationRequest
CONVERGE_AT=.75;MARGIN=.20;CONFLICT_FLOOR=.40;AFTER_ONSET_PENALTY=.30
FOCUS={'database':['slow_queries','schema_changes'],'application':['traces'],'infrastructure':['timeline'],'observability':[]}
@dataclass
class Scored:
    finding:Finding
    score:float
    validity:float
    after_onset:bool
    corroborated_by:list[str]
@dataclass
class Conflict:
    a:str
    b:str
    detail:str
    status:str
@dataclass
class JudgeDecision:
    iteration:int
    converged:bool
    top:Optional[Scored]
    ranked:list[Scored]
    conflicts:list[Conflict]
    requests:list[ReEvaluationRequest]
    invalid_evidence:list[str]=field(default_factory=list)
    warnings:list[str]=field(default_factory=list)
def scan_for_injection(store):raise NotImplementedError('scan_for_injection - Step 4')
def judge(findings,store,onset,iteration):raise NotImplementedError('judge - Step 4')
