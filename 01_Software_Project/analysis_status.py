"""Thread-safe processing feedback; never an authorization decision."""
import threading
import time

class AnalysisStatus:
    def __init__(self):
        self._lock = threading.Lock()
        self._message = 'Waiting for camera analysis'
        self._updated = time.monotonic()
        self._result = ''
        self._result_at = 0

    def update(self, message, result=None):
        with self._lock:
            self._message = message
            self._updated = time.monotonic()
            if result is not None:
                self._result = result
                self._result_at = self._updated

    def snapshot(self):
        with self._lock:
            now = time.monotonic()
            return {'message':self._message, 'age_seconds':round(now-self._updated,1),
                    'last_result':self._result if now-self._result_at < 15 else '',
                    'result_age_seconds':round(now-self._result_at,1) if self._result else None}
