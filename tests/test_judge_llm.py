import unittest
try:
    from sre_lab.judge_llm import review_report
except ImportError:
    review_report = None
class Fake:
    def __init__(self,data):self.data=data
    def with_structured_output(self,schema):return self
    def invoke(self,messages):return self.data
@unittest.skipIf(review_report is None, "Install requirements.txt to test reviewer")
class ReviewerTests(unittest.TestCase):
    def test_requires_convergence(self):
        self.assertEqual(review_report({'status':'escalated_low_confidence'})['status'],'unavailable')
    def test_requires_verified_evidence(self):
        self.assertEqual(review_report({'status':'converged','supporting_evidence':[{'source':'db_stats','locator':'S1'}]})['status'],'unavailable')
    def test_rejects_fabricated_citation(self):
        r={'status':'converged','supporting_evidence':[{'source':'db_stats','locator':'S1','verified':True}]}
        self.assertEqual(review_report(r,Fake({'assessment':'x','cited_ids':['db_stats/D9']}))['status'],'unavailable')
    def test_accepts_advisory(self):
        r={'status':'converged','supporting_evidence':[{'source':'db_stats','locator':'S1','verified':True}]}
        self.assertEqual(review_report(r,Fake({'assessment':'review','cited_ids':['db_stats/S1']}))['status'],'advisory')
