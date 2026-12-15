"""Step 5.2: bounded multi-agent diagnosis loop.

Observe -> diagnose -> judge -> route questions back -> stop at the bound.
The loop never writes a lesson (that is the CLI human gate's job). Hints unlock
deeper tools but never raise confidence. max_iterations can be lowered by a caller
but never raised above MAX_ITERATIONS.
"""
from dataclasses import dataclass,field
from typing import Optional
from .models import Finding
from .evidence import EvidenceStore
from .agents.base import AgentContext
from .agents import (ObservabilityAgent, ApplicationAgent,
                     InfrastructureAgent, DatabaseAgent)
from .judge import judge
MAX_ITERATIONS=3
AGENT_CLASSES={'observability':ObservabilityAgent,'application':ApplicationAgent,
               'infrastructure':InfrastructureAgent,'database':DatabaseAgent}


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
    conflicts:list=field(default_factory=list)
    requests:list=field(default_factory=list)
    warnings:list=field(default_factory=list)
    top:Optional[Finding]=None
    @property
    def final(self):return self.iterations[-1]


def run_diagnosis(incident_id, memory=None, max_iterations=MAX_ITERATIONS,
                  guard=None, model=None):
    # 1. Bound: a caller may lower the limit but never raise it.
    max_iterations = max(1, min(max_iterations, MAX_ITERATIONS))

    store = EvidenceStore(incident_id, guard) if guard else EvidenceStore(incident_id)
    onset = store.get_alert('loop').get('fired_at')
    # onset is the first threshold breach, from the observability tool
    from .agents.tools import build_tools
    import json
    breaches = json.loads(build_tools(store, 'loop')['get_threshold_breaches'].invoke({}))
    onset = breaches.get('onset') or onset

    from .memory import derive_tags
    tags = derive_tags(store, onset)
    hints = memory.hints_for(tags) if memory else []

    findings: dict[str, Finding] = {}
    decisions = []
    findings_by_iteration = []
    requested: dict[str, object] = {}
    status = 'escalated_low_confidence'
    checks_that_resolved: list[str] = []
    last = None

    for iteration in range(1, max_iterations + 1):
        if iteration == 1:
            to_run = list(AGENT_CLASSES)        # all agents first pass
        else:
            to_run = list(requested)            # only agents the judge questioned

        for name in to_run:
            ctx = AgentContext(
                iteration=iteration, onset=onset,
                request=requested.get(name),
                peers=[f for n, f in findings.items() if n != name],
                previous=findings.get(name),
                hints=hints,
            )
            findings[name] = AGENT_CLASSES[name]().investigate(store, ctx, model)

        ordered = [findings[n] for n in AGENT_CLASSES if n in findings]
        findings_by_iteration.append(ordered)
        decision = judge(ordered, store, onset, iteration)
        decisions.append(decision)
        last = decision

        if decision.converged:
            status = 'converged'
            # checks that resolved it: the focus of all requests raised so far
            resolved = set()
            for d in decisions:
                for r in d.requests:
                    resolved.update(r.focus)
            checks_that_resolved = sorted(resolved)
            break

        # route requests back, merged by agent, for the next pass
        requested = {r.agent: r for r in decision.requests}

    top = last.top.finding if (last and last.top) else None
    return Diagnosis(
        incident_id=incident_id, status=status, onset=onset, tags=tags, hints=hints,
        iterations=decisions, findings_by_iteration=findings_by_iteration,
        checks_that_resolved=checks_that_resolved,
        conflicts=(last.conflicts if last else []),
        requests=(last.requests if last else []),
        warnings=(last.warnings if last else []), top=top,
    )
