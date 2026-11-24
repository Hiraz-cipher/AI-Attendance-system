import unittest
from unittest.mock import patch
from analysis_status import AnalysisStatus

class StatusTests(unittest.TestCase):
    def test_recognition_result_survives_next_processing_message(self):
        state=AnalysisStatus()
        state.update('Check complete',result='A: attendance saved')
        state.update('Recognising face - please wait')
        self.assertEqual(state.snapshot()['last_result'],'A: attendance saved')
    def test_departure_clears_result(self):
        state=AnalysisStatus();state.update('done',result='A')
        state.update('No face',result='')
        self.assertEqual(state.snapshot()['last_result'],'')
    def test_results_expire(self):
        with patch('analysis_status.time.monotonic',return_value=100):
            state=AnalysisStatus();state.update('done',result='A')
        with patch('analysis_status.time.monotonic',return_value=116):
            self.assertEqual(state.snapshot()['last_result'],'')

if __name__=='__main__':unittest.main()
