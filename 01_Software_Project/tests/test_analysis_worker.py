import threading
import time
import unittest
from analysis_worker import AnalysisWorker

class WorkerTests(unittest.TestCase):
    def test_slow_inference_does_not_block_preview_and_is_shared(self):
        entered=threading.Event(); proceed=threading.Event(); produced=threading.Event()
        starts=[]
        def frames():
            starts.append(1); entered.set(); proceed.wait(2)
            while True:
                produced.set(); yield b'annotated'
        worker=AnalysisWorker(frames)
        try:
            worker.acquire(); worker.acquire()
            self.assertTrue(entered.wait(1))
            before=time.monotonic()
            self.assertIsNone(worker.latest())
            self.assertLess(time.monotonic()-before,.1)
            self.assertEqual(len(starts),1)
            proceed.set(); self.assertTrue(produced.wait(1))
            deadline=time.monotonic()+1
            while worker.latest() is None and time.monotonic()<deadline: time.sleep(.005)
            self.assertEqual(worker.latest(max_age=1),b'annotated')
            worker.release(); self.assertEqual(worker._viewers,1)
            worker.release(); self.assertIsNone(worker.latest())
        finally:
            proceed.set();worker.close();worker._thread.join(1)
    def test_idle_closes_analysis_and_reopen_starts_fresh_state(self):
        closed=threading.Event(); starts=[]
        def frames():
            starts.append(1)
            try:
                while True: yield b'frame'
            finally: closed.set()
        worker=AnalysisWorker(frames)
        try:
            worker.acquire()
            deadline=time.monotonic()+1
            while not starts and time.monotonic()<deadline:time.sleep(.005)
            worker.release(); self.assertTrue(closed.wait(1))
            worker.acquire()
            deadline=time.monotonic()+1
            while len(starts)<2 and time.monotonic()<deadline:time.sleep(.005)
            self.assertEqual(len(starts),2)
        finally:
            worker.close();worker._thread.join(1)

if __name__=='__main__':unittest.main()
