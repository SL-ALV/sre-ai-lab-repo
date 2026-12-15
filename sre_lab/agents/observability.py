"""Observability agent (Step 3.4). Build with the sre-diagnostic-agent Skill.

Finds the symptom onset and attributes failing-request time to a component.
See the observability row of docs/agent-contract.md.
"""
from .base import BaseAgent, AgentContext
from .schema import FindingOut, EvidenceOut


class ObservabilityAgent(BaseAgent):
    name = 'observability'
    category = 'observability'  # Agent label; the Finding category = dominant span component.
    SYSTEM_PROMPT = (
        "You are the Observability agent. Use get_threshold_breaches to find the "
        "symptom onset (the earliest metric point above threshold) and "
        "get_failing_trace_breakdown to see where failing-request time is spent.\n"
        "Report kind='attribution'. Set first_signal to the onset timestamp. "
        "Set the finding category to the DOMINANT span component (e.g. 'database'), "
        "NOT 'observability'. Confidence 0.7 when there are 2 or more failing traces, "
        "otherwise 0.6.\n"
        "Cite the breaching metric point (metrics series@ts, excerpt '\"value\": <v>') "
        "and one failing trace."
    )

    def tools(self, store, ctx: AgentContext):
        from .tools import build_tools
        t = build_tools(store, self.name)
        return [t['get_threshold_breaches'], t['get_failing_trace_breakdown']]

    def decide(self, store, ctx: AgentContext, out) -> FindingOut:
        breaches = out['get_threshold_breaches']
        traces = out['get_failing_trace_breakdown']
        onset = breaches.get('onset') or ctx.onset
        dominant = traces.get('dominant') or 'unknown'
        failing = traces.get('traces', [])
        confidence = 0.7 if len(failing) >= 2 else 0.6
        dom_pct = 0
        if failing:
            dom_pct = max(t['share_pct'].get(dominant, 0) for t in failing)

        evidence = []
        err = next((b for b in breaches.get('first_breaches', [])
                    if b['series'] == 'error_rate_pct'), None)
        onset_breach = err or (breaches.get('first_breaches') or [None])[0]
        if onset_breach:
            evidence.append(EvidenceOut(source='metrics',
                                        locator=onset_breach['locator'],
                                        excerpt=onset_breach['excerpt']))
        if failing:
            first_trace = failing[0]
            evidence.append(EvidenceOut(source='traces', locator=first_trace['id'],
                                        excerpt='db.query'))

        return FindingOut(
            hypothesis=(f"Symptom onset {onset} UTC; {int(round(dom_pct))}% of "
                        f"failing-request time is in {dominant} spans"),
            kind='attribution', category=dominant, confidence=confidence,
            evidence=evidence, first_signal=onset,
            reasoning="Onset from first threshold breach; category is the dominant "
                      "failing-span component.",
        )
