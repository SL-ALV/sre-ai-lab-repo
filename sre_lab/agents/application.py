"""Application agent (Step 3.6). Build with the sre-diagnostic-agent Skill.

Raises a recent release or config change as a suspect, then backs off when traces
or the timeline say otherwise. See the application row of docs/agent-contract.md.
"""
from datetime import timedelta
from .base import BaseAgent, AgentContext
from .schema import FindingOut, EvidenceOut
from ..evidence import parse_ts


class ApplicationAgent(BaseAgent):
    name = 'application'
    category = 'application'
    SYSTEM_PROMPT = (
        "You are the Application agent. First pass: get_alert, get_service_changes, "
        "get_error_logs. Consider a change in the window from 30 minutes BEFORE to "
        "15 minutes AFTER onset. If such a change exists, report kind='cause', "
        "confidence 0.55, first_signal = the change's timestamp (NOT the first error "
        "log line), citing the deploy/config record and one error log line. If no "
        "change is in the window, report kind='symptom', confidence 0.3.\n"
        "When the judge focuses on 'traces' or 'timeline', also use "
        "get_failing_trace_breakdown. If the change landed AFTER onset, report "
        "kind='no_fault', confidence 0.1. If the application handler is NOT the "
        "dominant failing span, step back to kind='supporting' in the dominant "
        "category, confidence 0.3."
    )

    def tools(self, store, ctx: AgentContext):
        from .tools import build_tools
        t = build_tools(store, self.name)
        tools = [t['get_alert'], t['get_service_changes'], t['get_error_logs']]
        if ctx.wants('traces', 'timeline'):
            tools.append(t['get_failing_trace_breakdown'])
        return tools

    def decide(self, store, ctx: AgentContext, out) -> FindingOut:
        onset = ctx.onset
        changes = out.get('get_service_changes', [])
        logs = out.get('get_error_logs', {}).get('lines', [])
        first_log = logs[0] if logs else None

        in_window = None
        if onset and changes:
            o = parse_ts(onset)
            lo, hi = o - timedelta(minutes=30), o + timedelta(minutes=15)
            in_window = next((c for c in changes if lo <= parse_ts(c['ts']) <= hi), None)

        deep = 'get_failing_trace_breakdown' in out
        if deep and in_window:
            # change after onset -> no_fault
            if onset and parse_ts(in_window['ts']) > parse_ts(onset):
                return FindingOut(
                    hypothesis=(f"Change {in_window.get('version', in_window['id'])} "
                                f"landed at {in_window['ts']}, after onset {onset}; "
                                f"not the cause"),
                    kind='no_fault', category='application', confidence=0.1,
                    evidence=[EvidenceOut(source='deploys', locator=in_window['id'],
                                          excerpt=in_window.get('version', in_window['id']))],
                    first_signal=in_window['ts'],
                    reasoning="Change timestamp is after the symptom onset.",
                )
            dominant = out['get_failing_trace_breakdown'].get('dominant')
            if dominant and dominant != 'application':
                return FindingOut(
                    hypothesis=(f"Application code not implicated; failing-request "
                                f"time is dominated by {dominant} spans, not the "
                                f"handler"),
                    kind='supporting', category=dominant, confidence=0.3,
                    evidence=[EvidenceOut(source='deploys', locator=in_window['id'],
                                          excerpt=in_window.get('version', in_window['id']))],
                    first_signal=in_window['ts'],
                    reasoning="Handler is not the dominant failing span.",
                )

        if in_window:
            version = in_window.get('version', in_window['id'])
            change = in_window.get('change', 'a change')
            evidence = [EvidenceOut(source='deploys', locator=in_window['id'],
                                    excerpt=version)]
            if first_log:
                evidence.append(EvidenceOut(source='app_logs', locator=first_log['id'],
                                            excerpt=first_log['msg']))
            return FindingOut(
                hypothesis=(f"{in_window.get('type', 'release').capitalize()} {version} "
                            f"at {in_window['ts']} ('{change}') introduced a regression"),
                kind='cause', category='application', confidence=0.55,
                evidence=evidence, first_signal=in_window['ts'],
                reasoning="A service change sits in the onset window.",
            )
        return FindingOut(
            hypothesis="No application change in the onset window; errors are a symptom",
            kind='symptom', category='application', confidence=0.3, evidence=[],
            first_signal=None, reasoning="No change found in window.",
        )
