import unittest
from sre_lab.evidence import EvidenceStore
from sre_lab.guard import ActionGuard,ReadOnlyViolation
from sre_lab.models import EvidenceRef
class PlatformTests(unittest.TestCase):
    def test_read(self):
        g=ActionGuard();s=EvidenceStore('INC-4821',g);self.assertEqual(s.get_alert('test')['service'],'reservations-api');self.assertEqual(g.events[-1]['type'],'read')
    def test_block(self):
        g=ActionGuard()
        with self.assertRaises(ReadOnlyViolation):g.execute('restart_database','db','test')
        self.assertEqual(g.events[-1]['type'],'BLOCKED')
    def test_copy(self):
        s=EvidenceStore('INC-4821');s.get_alert('test')['service']='tampered';self.assertEqual(s.get_alert('test')['service'],'reservations-api')
    def test_evidence(self):
        self.assertTrue(EvidenceStore('INC-4821').verify(EvidenceRef('db_stats','pool','"peak_in_use": 30')))
    def test_fabrication(self):
        self.assertFalse(EvidenceStore('INC-4821').verify(EvidenceRef('db_stats','D9','wrong')))
    def test_langchain(self):
        try:
            from langchain.agents import create_agent
        except ImportError:
            self.skipTest('Install requirements.txt to enable LangChain')
        self.assertTrue(callable(create_agent))
