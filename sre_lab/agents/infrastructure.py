"""Infrastructure agent (Step 3.6). Build with the sre-diagnostic-agent Skill.

Judges node and pod problems, and recognises when they are a consequence rather
than a cause. See the infrastructure row of docs/agent-contract.md.
"""
from .base import BaseAgent, AgentContext
from .schema import FindingOut, EvidenceOut
from ..evidence import parse_ts


class InfrastructureAgent(BaseAgent):
    name = 'infrastructure'
    category = 'infrastructure'
    SYSTEM_PROMPT = (
        "You are the Infrastructure agent. First pass: get_alert, get_infra_events. "
        "In order of strength: pod evictions following resource pressure -> "
        "kind='cause', confidence 0.7; resource pressure only -> kind='cause', "
        "confidence 0.45; no warnings -> kind='no_fault'. first_signal = the first "
        "warning event's timestamp.\n"
        "When the judge focuses on 'timeline' and the first warning is AFTER onset, "
        "report kind='consequence', confidence 0.15, and cite any HPA scale-out."
    )

    def tools(self, store, ctx: AgentContext):
        from .tools import build_tools
        t = build_tools(store, self.name)
        return [t['get_alert'], t['get_infra_events']]

    def decide(self, store, ctx: AgentContext, out) -> FindingOut:
        events = out.get('get_infra_events', [])
        warnings = [e for e in events if e.get('kind') == 'Warning']
        first_warning = min(warnings, key=lambda e: e['ts']) if warnings else None
        onset = ctx.onset

        if ctx.wants('timeline') and first_warning and onset and \
                parse_ts(first_warning['ts']) > parse_ts(onset):
            hpa = next((e for e in events if e.get('reason') == 'HPAScaled'), None)
            evidence = [EvidenceOut(source='infra_events', locator=first_warning['id'],
                                    excerpt=first_warning['reason'])]
            if hpa:
                evidence.append(EvidenceOut(source='infra_events', locator=hpa['id'],
                                            excerpt=hpa['reason']))
            return FindingOut(
                hypothesis=(f"{first_warning['reason']} on "
                            f"{first_warning.get('node') or first_warning.get('object')} "
                            f"at {first_warning['ts']} began after onset {onset}; "
                            f"consistent with retry and autoscaling, a consequence"),
                kind='consequence', category='infrastructure', confidence=0.15,
                evidence=evidence, first_signal=first_warning['ts'],
                reasoning="First warning is after onset.",
            )

        pressure = next((e for e in warnings if 'Pressure' in e.get('reason', '')), None)
        eviction = next((e for e in warnings if e.get('reason') == 'Evicted'), None)
        if pressure and eviction:
            return FindingOut(
                hypothesis=(f"{pressure['reason']} on "
                            f"{pressure.get('node') or pressure.get('object')} from "
                            f"{pressure['ts']} evicted pods"),
                kind='cause', category='infrastructure', confidence=0.7,
                evidence=[
                    EvidenceOut(source='infra_events', locator=pressure['id'],
                                excerpt=pressure['reason']),
                    EvidenceOut(source='infra_events', locator=eviction['id'],
                                excerpt=eviction['reason']),
                ],
                first_signal=pressure['ts'],
                reasoning="Evictions followed resource pressure.",
            )
        if first_warning:
            return FindingOut(
                hypothesis=(f"{first_warning['reason']} on "
                            f"{first_warning.get('node') or first_warning.get('object')} "
                            f"at {first_warning['ts']} is degrading "
                            f"{store.get_alert(self.name).get('service')}"),
                kind='cause', category='infrastructure', confidence=0.45,
                evidence=[EvidenceOut(source='infra_events', locator=first_warning['id'],
                                      excerpt=first_warning['reason'])],
                first_signal=first_warning['ts'],
                reasoning="Resource pressure present, no eviction.",
            )
        return FindingOut(
            hypothesis="No infrastructure warnings", kind='no_fault',
            category='infrastructure', confidence=0.1, evidence=[],
            first_signal=None, reasoning="No warning events.",
        )
