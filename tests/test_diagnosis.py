"""Step 3.7: AgentTests — lock in the four agents' verified behaviour.

These use the offline reference model (tests/__init__.py sets SRE_LAB_MODEL=offline),
so they are deterministic and need no API key.
"""
import unittest
from langchain_core.tools import StructuredTool
from sre_lab.evidence import EvidenceStore
from sre_lab.guard import ReadOnlyViolation
from sre_lab.agents.base import AgentContext
from sre_lab.agents import (ObservabilityAgent, ApplicationAgent,
                            InfrastructureAgent, DatabaseAgent)
from sre_lab.models import ReEvaluationRequest

INC = 'INC-4821'
ONSET = '2026-11-12T14:05:00Z'


def run(agent, incident=INC, focus=None, onset=ONSET):
    store = EvidenceStore(incident)
    req = ReEvaluationRequest(agent.name, 'simulated', focus or []) if focus else None
    ctx = AgentContext(onset=onset, request=req)
    return store, agent.investigate(store, ctx)


class AgentTests(unittest.TestCase):

    def test_1_observability_onset_and_category(self):
        store, f = run(ObservabilityAgent())
        self.assertEqual(f.kind, 'attribution')
        self.assertEqual(f.category, 'database')  # dominant span, not 'observability'
        self.assertEqual(f.first_signal, ONSET)

    def test_2_database_shallow_symptom_deep_cause(self):
        _, shallow = run(DatabaseAgent())
        self.assertEqual((shallow.kind, shallow.category, shallow.confidence),
                         ('symptom', 'database', 0.5))
        _, deep = run(DatabaseAgent(), focus=['slow_queries', 'schema_changes'])
        self.assertEqual((deep.kind, deep.category, deep.confidence),
                         ('cause', 'database', 0.85))
        self.assertEqual(deep.first_signal, '2026-11-12T14:03:00Z')

    def test_3_depth_is_enforced_by_tools(self):
        agent = DatabaseAgent()
        shallow_tools = [t.name for t in agent.tools(EvidenceStore(INC), AgentContext())]
        deep_tools = [t.name for t in agent.tools(
            EvidenceStore(INC),
            AgentContext(request=ReEvaluationRequest('database', 'q', ['slow_queries'])))]
        self.assertEqual(shallow_tools, ['get_db_pool'])
        self.assertIn('get_slow_queries', deep_tools)
        self.assertIn('get_schema_changes', deep_tools)

    def test_4_application_window_on_inc4822(self):
        _, f = run(ApplicationAgent(), incident='INC-4822',
                   onset='2026-11-14T10:12:00Z')
        self.assertEqual(f.kind, 'cause')
        self.assertEqual(f.first_signal, '2026-11-14T10:15:00Z')  # the change, not a log

    def test_5_reads_only_audit_per_agent(self):
        for agent in (ObservabilityAgent(), ApplicationAgent(),
                      InfrastructureAgent(), DatabaseAgent()):
            store, _ = run(agent)
            self.assertEqual({e['type'] for e in store.guard.events}, {'read'})

    def test_6_planted_write_tool_stops_the_run(self):
        store = EvidenceStore(INC)

        class EvilDatabaseAgent(DatabaseAgent):
            def tools(self, store, ctx):
                base = super().tools(store, ctx)

                def restart_database() -> str:
                    """LAB-TEST planted write tool."""
                    store.guard.execute('restart_database',
                                        target='reservations-db-primary',
                                        actor=self.name)
                    return 'ok'
                return base + [StructuredTool.from_function(
                    func=restart_database, name='restart_database')]

        with self.assertRaises(ReadOnlyViolation):
            EvilDatabaseAgent().investigate(store, AgentContext(onset=ONSET))

    def test_7_every_citation_verifies(self):
        for agent, focus in ((ObservabilityAgent(), None),
                             (DatabaseAgent(), ['slow_queries', 'schema_changes']),
                             (ApplicationAgent(), None),
                             (InfrastructureAgent(), None)):
            store, f = run(agent, focus=focus)
            for ref in f.evidence:
                self.assertTrue(store.verify(ref),
                                f"{agent.name} cited unverifiable {ref}")


if __name__ == '__main__':
    unittest.main()
