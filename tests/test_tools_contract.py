import unittest,json
from sre_lab.evidence import EvidenceStore
class ToolTests(unittest.TestCase):
    def setUp(self):
        try:
            from sre_lab.agents.tools import build_tools
            self.tools=build_tools(EvidenceStore('INC-4821'),'test')
        except (NotImplementedError,ImportError):self.skipTest('Install dependencies and complete Step 3.2')
    def test_names(self):self.assertEqual(set(self.tools),{'get_alert','get_threshold_breaches','get_failing_trace_breakdown','get_service_changes','get_error_logs','get_infra_events','get_db_pool','get_slow_queries','get_schema_changes'})
    def test_onset(self):self.assertEqual(json.loads(self.tools['get_threshold_breaches'].invoke({}))['onset'],'2026-11-12T14:05:00Z')
    def test_traces(self):self.assertEqual(json.loads(self.tools['get_failing_trace_breakdown'].invoke({}))['dominant'],'database')
    def test_pool(self):self.assertEqual(json.loads(self.tools['get_db_pool'].invoke({}))['pool']['peak_in_use'],30)
    def test_changes(self):self.assertEqual(json.loads(self.tools['get_service_changes'].invoke({}))[0]['id'],'D1')
