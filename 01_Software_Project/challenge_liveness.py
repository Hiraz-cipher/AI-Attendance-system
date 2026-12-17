"""Attendance-only challenge adapter; historical research keeps its OR rule."""
from active_challenge import ActiveChallenge
from liveness import LivenessDetector


class ChallengeLivenessDetector(LivenessDetector):
    def __init__(self):
        super().__init__()
        self.challenge = ActiveChallenge()

    def reset(self):
        super().reset()
        if hasattr(self, 'challenge'):
            self.challenge.reset()

    def process(self, frame_bgr):
        status = super().process(frame_bgr)
        status['is_live'] = self.challenge.update(status)
        status['challenge_prompt'] = self.challenge.prompt()
        return status

    def verification_valid(self):
        return self.challenge.valid()
