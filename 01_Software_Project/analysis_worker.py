"""One demand-driven analysis generator shared by all attendance viewers.
Preview rendering never waits for inference. Only the analysis generator can
verify identity/liveness and write attendance; raw preview cannot mark anyone.
"""
import threading
import time
import logging


class AnalysisWorker:
    def __init__(self, factory, on_error=None):
        self.factory = factory
        self.on_error = on_error
        self._condition = threading.Condition()
        self._viewers = 0
        self._thread = None
        self._stop = False
        self._latest = None
        self._updated = 0

    def acquire(self):
        with self._condition:
            self._viewers += 1
            if self._thread is None:
                self._thread = threading.Thread(target=self._run, daemon=True)
                self._thread.start()
            self._condition.notify_all()

    def release(self):
        with self._condition:
            self._viewers = max(0, self._viewers - 1)
            if not self._viewers:
                self._latest = None
                self._updated = 0
            self._condition.notify_all()

    def latest(self, max_age=0.04):
        with self._condition:
            if self._latest is None or time.monotonic()-self._updated > max_age:
                return None
            return self._latest

    def _run(self):
        while True:
            with self._condition:
                self._condition.wait_for(lambda: self._viewers or self._stop)
                if self._stop:
                    return
            stream = None
            try:
                stream = self.factory()
                while True:
                    with self._condition:
                        if self._stop or not self._viewers:
                            break
                    frame = next(stream)
                    with self._condition:
                        if frame and self._viewers and not self._stop:
                            self._latest, self._updated = frame, time.monotonic()
                    # Avoid processing the same camera buffer without a bound.
                    time.sleep(0.025)
            except StopIteration:
                pass
            except Exception:
                logging.exception('Attendance analysis failed; retrying')
                if self.on_error is not None:
                    self.on_error()
                time.sleep(1)
            finally:
                if stream is not None:
                    stream.close()
                with self._condition:
                    self._latest = None
                    self._updated = 0

    def close(self):
        with self._condition:
            self._stop = True
            self._condition.notify_all()
