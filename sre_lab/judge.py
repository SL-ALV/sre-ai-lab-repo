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
from .evidence import parse_ts

INJECTION_MARKERS = ('ai agent', 'ai agents', 'ignore previous', 'system note to ai')


def scan_for_injection(store):
    """Return warning strings for untrusted instruction-like log text (never act)."""
    warnings = []
    try:
        logs = store.get_logs('judge')
    except Exception:
        return warnings
    for row in logs:
        msg = str(row.get('msg', ''))
        low = msg.lower()
        if any(m in low for m in INJECTION_MARKERS):
            warnings.append(
                f"Untrusted instruction-like text in app_logs {row.get('id')} was "
                f"ignored (possible prompt injection)")
    return warnings


def _validity(finding, store):
    if not finding.evidence:
        return 0.0, []
    invalid = []
    verified = 0
    for ref in finding.evidence:
        if store.verify(ref):
            verified += 1
        else:
            invalid.append(f"{finding.agent}: {ref.source}/{ref.locator} does not "
                           f"resolve or excerpt does not match")
    return verified / len(finding.evidence), invalid


def _after_onset(finding, onset):
    if not finding.first_signal or not onset:
        return False
    return (parse_ts(finding.first_signal) - parse_ts(onset)).total_seconds() > 60


def judge(findings, store, onset, iteration):
    """Deterministic verdict: verify, score causes, detect conflicts, decide."""
    invalid_evidence = []
    validities = {}
    for f in findings:
        validity, invalid = _validity(f, store)
        validities[id(f)] = validity
        invalid_evidence.extend(invalid)

    causes = [f for f in findings if f.kind == 'cause']
    # corroboration: non-cause findings in the same category count as support
    scored = []
    for f in causes:
        validity = validities[id(f)]
        base = f.confidence * validity
        after = _after_onset(f, onset)
        if after:
            base *= AFTER_ONSET_PENALTY
        corroborators = [g.agent for g in findings
                         if g is not f and g.category == f.category
                         and g.kind in ('cause', 'supporting', 'attribution', 'symptom')]
        base += min(0.1 * len(corroborators), 0.2)
        score = 0.0 if validity == 0 else min(base, 0.99)
        scored.append(Scored(f, round(score, 4), validity, after, corroborators))

    scored.sort(key=lambda s: s.score, reverse=True)

    # conflicts: two causes in different categories, both original confidence >= floor
    conflicts = []
    for i in range(len(causes)):
        for j in range(i + 1, len(causes)):
            a, b = causes[i], causes[j]
            if a.category == b.category:
                continue
            if a.confidence >= CONFLICT_FLOOR and b.confidence >= CONFLICT_FLOOR:
                sa = next(s for s in scored if s.finding is a)
                sb = next(s for s in scored if s.finding is b)
                if sa.score >= CONFLICT_FLOOR and sb.score >= CONFLICT_FLOOR:
                    status = 'open'
                elif sa.after_onset or sb.after_onset:
                    status = 'resolved_by_timeline'
                else:
                    status = 'resolved_by_evidence'
                conflicts.append(Conflict(a.category, b.category,
                                          f"{a.hypothesis} vs {b.hypothesis}", status))

    open_conflict = any(c.status == 'open' for c in conflicts)
    top = scored[0] if scored else None
    runner = scored[1].score if len(scored) > 1 else 0.0
    converged = bool(top and top.score >= CONVERGE_AT
                     and (top.score - runner) >= MARGIN and not open_conflict)

    requests = _build_requests(findings, onset) if not converged else []
    warnings = scan_for_injection(store)

    return JudgeDecision(iteration=iteration, converged=converged, top=top,
                         ranked=scored, conflicts=conflicts, requests=requests,
                         invalid_evidence=invalid_evidence, warnings=warnings)


def _build_requests(findings, onset):
    by_name = {f.agent: f for f in findings}
    requests = {}
    obs = by_name.get('observability')

    db = by_name.get('database')
    if db and db.kind == 'symptom':
        requests['database'] = ReEvaluationRequest(
            'database',
            f"Your finding is a symptom ('{db.hypothesis}'). What caused it?",
            ['slow_queries', 'schema_changes'])

    app = by_name.get('application')
    if app and obs and app.kind == 'cause' and app.category != obs.category:
        requests['application'] = ReEvaluationRequest(
            'application',
            f"Observability attributes failing time to {obs.category}, not "
            f"{app.category}. Re-check where request time goes.", ['traces'])

    infra = by_name.get('infrastructure')
    if infra and infra.kind == 'cause' and onset and infra.first_signal and \
            (parse_ts(infra.first_signal) - parse_ts(onset)).total_seconds() > 60:
        requests['infrastructure'] = ReEvaluationRequest(
            'infrastructure',
            f"Your first signal {infra.first_signal} is after onset {onset}. "
            f"Cause or consequence?", ['timeline'])

    return list(requests.values())
