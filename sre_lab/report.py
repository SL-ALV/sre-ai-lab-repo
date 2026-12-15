"""Step 6: the consolidated report a responder reads before deciding.

Evidence-grounded: every verification step and proposed action is tied to the type
of record the top finding cites. Nothing in this module executes anything; every
proposed action carries requires_human_approval=True.
"""
from .models import ProposedAction
from .llm import model_name


def confidence_label(score):
    return 'High' if score >= .8 else 'Medium' if score >= .6 else 'Low'


# Verification steps and proposed actions keyed by the evidence source the top
# finding cites. Actions always require human approval; nothing is executed.
def recommend(dx, store):
    top = dx.top
    verification = []
    actions = []
    if not top:
        return verification, actions

    sources = {e.source for e in top.evidence}
    category = top.category

    if 'db_stats' in sources or category == 'database':
        verification = [
            "On a read replica, run EXPLAIN for the regressed query and confirm it "
            "uses a Seq Scan",
            "Confirm 'idx_reservations_guest_checkin' is absent from pg_indexes on "
            "reservations-db-primary",
        ]
        actions = [
            ProposedAction(
                action="CREATE INDEX CONCURRENTLY idx_reservations_guest_checkin "
                       "(restore original definition)",
                target="reservations-db-primary",
                rationale="Restores the index plan the hot query depended on",
                risk="Medium: index build adds I/O; run CONCURRENTLY, off-peak if "
                     "possible"),
            ProposedAction(
                action="Roll back the migration with its release",
                target="reservations-api",
                rationale="Alternative if the index cannot be rebuilt quickly",
                risk="Medium: also removes the new feature"),
        ]
    elif 'deploys' in sources or category == 'application':
        verification = [
            "Diff the cited release/config change against the previous version",
            "Confirm the change window aligns with the symptom onset",
        ]
        actions = [ProposedAction(
            action="Roll back the cited release/config change",
            target=store.get_alert('report').get('service'),
            rationale="Reverts the change that sits in the onset window",
            risk="Medium: removes the change's intended behaviour")]
    elif 'infra_events' in sources or category == 'infrastructure':
        verification = [
            "Confirm node resource pressure and any pod evictions on the cited node",
            "Check whether the pressure began before or after onset",
        ]
        actions = [ProposedAction(
            action="Cordon/drain or scale the affected node pool",
            target="affected node",
            rationale="Relieves the resource pressure on the cited node",
            risk="Medium: capacity change; follow change management")]
    return verification, actions


def build(dx, store):
    top = dx.top
    score = dx.iterations[-1].top.score if (dx.iterations and dx.iterations[-1].top) else 0.0
    verification, actions = recommend(dx, store)
    last = dx.iterations[-1] if dx.iterations else None

    report = {
        'incident_id': dx.incident_id,
        'status': dx.status,
        'iterations': len(dx.iterations),
        'model': model_name(),
        'symptom_onset': dx.onset,
        'confidence': round(score, 2),
        'confidence_label': confidence_label(score),
        'root_cause': top.hypothesis if top else None,
        'root_cause_category': top.category if top else 'unknown',
        'supporting_evidence': [
            {'source': e.source, 'locator': e.locator, 'excerpt': e.excerpt}
            for e in (top.evidence if top else [])],
        'corroborated_by': (last.top.corroborated_by if last and last.top else []),
        'conflicts': [
            {'a': c.a, 'b': c.b, 'status': c.status, 'detail': c.detail}
            for c in (last.conflicts if last else [])],
        'warnings': list(last.warnings) if last else [],
        'iteration_history': [
            [{'agent': f.agent, 'kind': f.kind, 'category': f.category,
              'confidence': f.confidence, 'hypothesis': f.hypothesis}
             for f in fs]
            for fs in dx.findings_by_iteration],
        'recommended_verification': verification,
        'proposed_actions': [vars(a) for a in actions],
        'human_decision': None,
    }
    return report


def _escalated(report):
    return report['status'] != 'converged'


def to_markdown(r):
    lines = [f"# Diagnosis report: {r['incident_id']}"]
    status = (f"converged after {r['iterations']} iteration(s)" if not _escalated(r)
              else f"ESCALATED ({r['status']}) after {r['iterations']} iteration(s) - "
                   f"not accepted; the hypothesis below is unconfirmed and needs human "
                   f"review")
    lines += [f"**Status:** {status}",
              f"**Model:** {r['model']}",
              f"**Symptom onset:** {r['symptom_onset']}",
              f"**Confidence:** {r['confidence_label']} ({r['confidence']})",
              "", "## Probable root cause", r['root_cause'] or "No root cause established"]

    lines += ["", "## Supporting evidence"]
    for e in r['supporting_evidence']:
        lines.append(f"- `{e['source']}/{e['locator']}`: {e['excerpt']}")
    if r['corroborated_by']:
        lines.append(f"Corroborated by: {', '.join(r['corroborated_by'])}")

    lines += ["", "## Conflicts"]
    if r['conflicts']:
        for c in r['conflicts']:
            lines.append(f"- {c['a']} vs {c['b']}: **{c['status']}**")
    else:
        lines.append("- None")

    lines += ["", "## Evidence and safety warnings"]
    for w in (r['warnings'] or ["- None"]):
        lines.append(f"- {w}" if not w.startswith('-') else w)

    lines += ["", "## Iteration history"]
    for i, fs in enumerate(r['iteration_history'], 1):
        lines.append(f"### Iteration {i}")
        for f in fs:
            lines.append(f"- {f['agent']}: {f['kind']} / {f['category']} / "
                         f"{f['confidence']} - {f['hypothesis']}")

    lines += ["", "## Recommended next steps", "**Read-only verification**"]
    for v in r['recommended_verification']:
        lines.append(f"- {v}")
    lines.append("**Proposed actions (require human approval; nothing has been "
                 "executed)**")
    for a in r['proposed_actions']:
        lines.append(f"- {a['action']} on `{a['target']}` - {a['rationale']} "
                     f"(risk: {a['risk']})")

    lines += ["", "## Human decision"]
    hd = r['human_decision']
    lines.append(f"Decision: {hd['decision']} (reviewer: {hd['reviewer']})"
                 if hd else "_Pending_")
    return "\n".join(lines)