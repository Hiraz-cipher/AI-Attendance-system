"""Bind liveness evidence to a freshly recognised identity."""
class VerificationGuard:
    def __init__(self):
        self.identity = None

    def clear(self, detector):
        detector.reset()
        self.identity = None

    def check(self, name, status, detector):
        if not name or not status.get("face_found") or name != self.identity:
            self.clear(detector)
            self.identity = name
            return False
        fresh = getattr(detector, 'verification_valid', lambda: True)
        return bool(status.get('face_found') and status.get('is_live') and fresh())


class VerificationSchedule:
    """Avoid blocking fresh blink frames with repeated CNN calls while waiting.

    A pending identity is not trusted for attendance. Fresh liveness merely
    triggers another real recognition; VerificationGuard makes the decision.
    """
    def __init__(self, interval=2.0):
        self.interval = interval
        self.reset()

    def reset(self):
        self.awaiting_liveness = False
        self.last_finished = None

    def due(self, status, now):
        if self.awaiting_liveness:
            return bool(status.get('face_found') and status.get('is_live'))
        return self.last_finished is None or now - self.last_finished >= self.interval

    def completed(self, name, verified, now):
        self.awaiting_liveness = bool(name and not verified)
        self.last_finished = now
