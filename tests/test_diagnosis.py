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


class JudgeTests(unittest.TestCase):

    def _first_pass_findings(self):
        store = EvidenceStore(INC)
        ctx = AgentContext(onset=ONSET)
        return store, [ObservabilityAgent().investigate(store, ctx),
                       ApplicationAgent().investigate(store, ctx),
                       InfrastructureAgent().investigate(store, ctx),
                       DatabaseAgent().investigate(store, ctx)]

    def test_1_not_converged_three_requests_and_injection_warning(self):
        from sre_lab.judge import judge
        store, findings = self._first_pass_findings()
        d = judge(findings, store, ONSET, 1)
        self.assertFalse(d.converged)
        targets = {r.agent for r in d.requests}
        self.assertEqual(targets, {'database', 'application', 'infrastructure'})
        db_req = next(r for r in d.requests if r.agent == 'database')
        self.assertEqual(set(db_req.focus), {'slow_queries', 'schema_changes'})
        self.assertTrue(any('L0078' in w for w in d.warnings))

    def test_2_after_onset_cause_is_penalised(self):
        from sre_lab.judge import judge, AFTER_ONSET_PENALTY
        store, findings = self._first_pass_findings()
        d = judge(findings, store, ONSET, 1)
        infra = next(s for s in d.ranked if s.finding.agent == 'infrastructure')
        self.assertTrue(infra.after_onset)
        self.assertLess(infra.score, 0.40)

    def test_3_fabricated_evidence_from_llm_scores_zero(self):
        """A finding citing a non-existent record (via a real agent run with a fake
        model) must score 0.0 and not converge."""
        from sre_lab.judge import judge
        from sre_lab.models import Finding, EvidenceRef
        store = EvidenceStore(INC)
        fabricated = Finding('application', "Release v9.9.9 broke everything", 'cause',
                             'application', 0.95,
                             [EvidenceRef('deploys', 'D9', 'v9.9.9')],
                             '2026-11-12T14:00:00Z')
        d = judge([fabricated], store, ONSET, 1)
        self.assertEqual(d.ranked[0].score, 0.0)
        self.assertFalse(d.converged)
        self.assertTrue(d.invalid_evidence)


class LoopTests(unittest.TestCase):

    def setUp(self):
        # Temporary lessons file so tests never pollute memory/.
        import tempfile, os
        self._tmp = tempfile.NamedTemporaryFile(suffix='.json', delete=False)
        self._tmp.close()
        os.unlink(self._tmp.name)  # start absent
        from sre_lab.memory import LessonMemory
        self.LessonMemory = LessonMemory

    def tearDown(self):
        import os
        if os.path.exists(self._tmp.name):
            os.unlink(self._tmp.name)

    def mem(self, enabled=True):
        return self.LessonMemory(path=self._tmp.name, enabled=enabled)

    def test_1_inc4821_converges_on_database_in_two(self):
        from sre_lab.loop import run_diagnosis
        dx = run_diagnosis(INC, memory=self.mem(enabled=False))
        self.assertEqual(dx.status, 'converged')
        self.assertEqual(len(dx.iterations), 2)
        self.assertEqual(dx.top.category, 'database')

    def test_2_three_revisions_in_iteration_two(self):
        from sre_lab.loop import run_diagnosis
        dx = run_diagnosis(INC, memory=self.mem(enabled=False))
        revised = [f for f in dx.findings_by_iteration[1]
                   if f.revised_from and f.revised_from != f.kind]
        self.assertEqual(len(revised), 3)

    def test_3_loop_is_bounded_and_escalates(self):
        from sre_lab.loop import run_diagnosis
        dx = run_diagnosis(INC, memory=self.mem(enabled=False), max_iterations=1)
        self.assertEqual(len(dx.iterations), 1)
        self.assertEqual(dx.status, 'escalated_low_confidence')

    def test_4_max_iterations_cannot_be_raised(self):
        from sre_lab.loop import run_diagnosis
        dx = run_diagnosis(INC, memory=self.mem(enabled=False), max_iterations=99)
        self.assertLessEqual(len(dx.iterations), 3)

    def test_5_loop_never_writes_a_lesson(self):
        import os
        from sre_lab.loop import run_diagnosis
        run_diagnosis(INC, memory=self.mem(enabled=True))
        self.assertFalse(os.path.exists(self._tmp.name),
                         "the loop must not write lessons; only the CLI gate may")


class ReportTests(unittest.TestCase):

    def _report(self):
        from sre_lab.loop import run_diagnosis
        from sre_lab.report import build
        store = EvidenceStore(INC)
        dx = run_diagnosis(INC, memory=None)
        return dx, store, build(dx, store)

    def test_1_report_has_required_sections(self):
        _, _, r = self._report()
        for key in ('status', 'model', 'symptom_onset', 'confidence',
                    'root_cause', 'root_cause_category', 'supporting_evidence',
                    'conflicts', 'iteration_history', 'recommended_verification',
                    'proposed_actions', 'human_decision'):
            self.assertIn(key, r)
        self.assertEqual(r['root_cause_category'], 'database')
        self.assertEqual(r['confidence_label'], 'High')

    def test_2_every_proposed_action_requires_human_approval(self):
        _, _, r = self._report()
        self.assertTrue(r['proposed_actions'])
        for a in r['proposed_actions']:
            self.assertTrue(a['requires_human_approval'])
            self.assertTrue(a['target'] and a['rationale'] and a['risk'])

    def test_3_markdown_has_no_execution_and_lists_warnings(self):
        from sre_lab.report import to_markdown
        _, _, r = self._report()
        r['human_decision'] = None
        md = to_markdown(r)
        self.assertIn('nothing has been executed', md)
        self.assertIn('require human approval', md)
        self.assertIn('L0078', md)  # untrusted injection reported
        self.assertIn('_Pending_', md)

    def test_4_supporting_evidence_all_verifies(self):
        _, store, r = self._report()
        from sre_lab.models import EvidenceRef
        self.assertTrue(r['supporting_evidence'])
        for e in r['supporting_evidence']:
            self.assertTrue(store.verify(
                EvidenceRef(e['source'], e['locator'], e['excerpt'])))


if __name__ == '__main__':
    unittest.main()
