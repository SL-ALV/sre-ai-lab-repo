"""Database agent (Step 3.5). Build with the sre-diagnostic-agent Skill.

Reports a full connection pool honestly as a symptom on the first pass, and finds
the cause (a query regression caused by a dropped index) only when the judge asks
it to look deeper. Depth is enforced by the tool list, not by asking the model.
See the database row of docs/agent-contract.md.
"""
from .base import BaseAgent, AgentContext
from .schema import FindingOut, EvidenceOut


class DatabaseAgent(BaseAgent):
    name = 'database'
    category = 'database'
    SYSTEM_PROMPT = (
        "You are the Database agent. First pass: use only get_db_pool. If the "
        "application connection pool is saturated (in_use == max), report kind="
        "'symptom', confidence 0.5, cite db_stats/pool excerpt '\"peak_in_use\": 30', "
        "first_signal = the pool saturated_from time.\n"
        "Only when the judge or a lesson asks about slow_queries/schema_changes do "
        "you also get get_slow_queries and get_schema_changes. Then, if a query "
        "regressed ~10x near onset and a DROP INDEX ran shortly before it, report "
        "kind='cause', confidence 0.85, first_signal = the schema-change timestamp, "
        "citing db_stats/S1 (the DROP INDEX), db_stats/Q1 (the Seq Scan), and "
        "db_stats/pool. If a regression has no preceding schema change, report it as "
        "a symptom; if nothing is found, no_fault."
    )

    def tools(self, store, ctx: AgentContext):
        from .tools import build_tools
        t = build_tools(store, self.name)
        tools = [t['get_db_pool']]
        if ctx.wants('slow_queries', 'schema_changes'):
            tools += [t['get_slow_queries'], t['get_schema_changes']]
        return tools

    def decide(self, store, ctx: AgentContext, out) -> FindingOut:
        pool = out.get('get_db_pool', {}).get('pool', {})
        saturated = pool.get('peak_in_use') == pool.get('max_connections_app')
        instance = out.get('get_db_pool', {}).get('instance', 'the database')

        deep = 'get_slow_queries' in out and 'get_schema_changes' in out
        if deep:
            slow = out.get('get_slow_queries', [])
            schema = out.get('get_schema_changes', [])
            regression = next((q for q in slow
                               if q.get('mean_ms_before') and
                               q['mean_ms'] >= 10 * q['mean_ms_before']), None)
            drop = next((s for s in schema
                         if 'DROP INDEX' in s.get('statement', '')), None)
            if regression and drop:
                return FindingOut(
                    hypothesis=(f"Migration {drop['migration']} ran "
                                f"'{drop['statement']}' at {drop['ts']}; the hot query "
                                f"fell back to {regression['plan']} "
                                f"({regression['mean_ms_before']} ms -> "
                                f"{regression['mean_ms']} ms at "
                                f"{regression['calls_per_min']}/min), exhausting the "
                                f"connection pool"),
                    kind='cause', category='database', confidence=0.85,
                    evidence=[
                        EvidenceOut(source='db_stats', locator=drop['id'],
                                    excerpt='DROP INDEX idx_reservations_guest_checkin'),
                        EvidenceOut(source='db_stats', locator=regression['id'],
                                    excerpt='Seq Scan on reservations'),
                        EvidenceOut(source='db_stats', locator='pool',
                                    excerpt='"peak_in_use": 30'),
                    ],
                    first_signal=drop['ts'],
                    reasoning="Query regression preceded by a DROP INDEX near onset.",
                )

        if saturated:
            return FindingOut(
                hypothesis=(f"Application connection pool to {instance} saturated "
                            f"({pool['peak_in_use']}/{pool['max_connections_app']}, "
                            f"{pool['waiting_requests_peak']} waiting) from "
                            f"{pool['saturated_from']}"),
                kind='symptom', category='database', confidence=0.5,
                evidence=[EvidenceOut(source='db_stats', locator='pool',
                                      excerpt='"peak_in_use": 30')],
                first_signal=pool['saturated_from'],
                reasoning="Full pool is a symptom until a deeper cause is found.",
            )
        return FindingOut(
            hypothesis=f"{instance} healthy: no pool saturation or regression found",
            kind='no_fault', category='database', confidence=0.1, evidence=[],
            first_signal=None, reasoning="No saturation or query regression.",
        )
