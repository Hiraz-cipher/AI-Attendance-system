"""Random, ordered interaction checks. This is not a certified PAD detector.

Only samples after a prompt count. Every action starts from a stable neutral
pose; gaps, missing faces and timeouts discard the entire attempt.
"""
import math
import secrets
import time


class ActiveChallenge:
    STEP_SECONDS = 15.0
    MAX_GAP_SECONDS = 2.0
    PROOF_SECONDS = 6.0
    TURN_DEGREES = 15.0
    NEUTRAL_DEGREES = 10.0
    NEUTRAL_HOLD_SECONDS = 0.12

    def __init__(self, clock=time.monotonic, chooser=None):
        self.clock = clock
        self.chooser = chooser or secrets.SystemRandom()
        self.reset()

    def reset(self):
        turns = ['left', 'right']
        self.chooser.shuffle(turns)
        self.steps = ['blink_once', turns[0]]
        self.chooser.shuffle(self.steps)
        self.index = 0
        self.phase = 'neutral'
        self.baseline = None
        self.neutral_samples = []
        self.hold_since = None
        self.hold_frames = 0
        self.blinks = 0
        self.open_seen = False
        self.last_sample = None
        self.deadline = self.clock() + self.STEP_SECONDS
        self.completed_at = None
        self.action_started = None
        self.action_armed = False
        self.wait_reason = ''
        self.turn_feedback = ''
        self.reset_feedback = ''

    @staticmethod
    def angle_delta(angle, baseline):
        return (angle - baseline + 180.0) % 360.0 - 180.0

    def valid(self):
        return (self.completed_at is not None and
                0 <= self.clock() - self.completed_at <= self.PROOF_SECONDS)

    def _hold(self, condition, now, minimum_seconds=0.35):
        if not condition:
            self.hold_since = None
            self.hold_frames = 0
            return False
        if self.hold_since is None:
            self.hold_since = now
        self.hold_frames += 1
        return self.hold_frames >= 3 and now - self.hold_since >= minimum_seconds

    def prompt(self):
        if self.valid():
            return 'Challenge complete - confirming identity'
        if self.phase == 'finish':
            return 'Challenge 2/2 done: ' + (self.wait_reason or 'face the camera for the identity check')
        if self.phase == 'neutral':
            instruction = f'Challenge {self.index + 1}/2: look straight at the camera, eyes open'
            reason = self.reset_feedback or self.wait_reason
            return instruction + (f' - {reason}' if reason else '')
        action = {'blink_once': 'blink once',
                  'left': 'turn your head to your left and hold',
                  'right': 'turn your head to your right and hold'}[self.steps[self.index]]
        detail = f' - {self.turn_feedback}' if self.turn_feedback and self.action_armed else ''
        return f'Challenge {self.index + 1}/2: {action}{detail}'

    def update(self, status):
        now = self.clock()
        yaw, ear = status.get('yaw'), status.get('ear')
        good = (status.get('face_found') and isinstance(yaw, (int, float)) and
                isinstance(ear, (int, float)) and math.isfinite(yaw) and math.isfinite(ear))
        if not good:
            self.reset()
            self.reset_feedback = 'eye or head landmarks lost; face the camera again'
            return False
        if ((self.last_sample is not None and now - self.last_sample > self.MAX_GAP_SECONDS)
                or now > self.deadline or (self.completed_at is not None and not self.valid())):
            self.reset()
        self.last_sample = now
        if self.valid():
            return True
        eyes_open = ear >= 0.21
        if self.phase == 'finish':
            neutral = abs(self.angle_delta(yaw, self.baseline)) <= self.NEUTRAL_DEGREES
            self.wait_reason = ('face the camera again' if not neutral else
                                'open your eyes' if not eyes_open else
                                'hold still for identity confirmation')
            if self._hold(neutral and eyes_open, now, self.NEUTRAL_HOLD_SECONDS):
                self.completed_at = now
                self.deadline = now + self.PROOF_SECONDS
                return True
            return False
        if self.phase == 'neutral':
            # A generic solvePnP model is not calibrated to this camera/person.
            # Calibrate the instructed starting pose rather than assuming its
            # estimated absolute yaw is within 20 degrees of mathematical zero.
            # Later steps still return to this fixed personal baseline.
            neutral = (True if self.baseline is None else
                       abs(self.angle_delta(yaw, self.baseline)) <= self.NEUTRAL_DEGREES)
            if not neutral or not eyes_open:
                self.neutral_samples = []
            else:
                self.neutral_samples.append(yaw)
                # A single old outlier must not block up to 20 slow frames.
                self.neutral_samples = self.neutral_samples[-5:]
            stable = (len(self.neutral_samples) >= 3 and
                      max(self.neutral_samples) - min(self.neutral_samples) <= 4)
            self.wait_reason = ('open your eyes fully' if not eyes_open else
                                'return to your starting pose' if not neutral else
                                'hold still briefly')
            if self._hold(stable and neutral and eyes_open, now, self.NEUTRAL_HOLD_SECONDS):
                if self.baseline is None:
                    self.baseline = sum(self.neutral_samples) / len(self.neutral_samples)
                self.phase = 'action'
                self.turn_feedback = ''
                self.reset_feedback = ''
                self.action_started = now
                self.deadline = now + self.STEP_SECONDS
                self.hold_since, self.hold_frames = None, 0
                self.blinks, self.open_seen = 0, False
                self.action_armed = False
            return False
        # The UI polls every 250 ms. Arming still requires a new neutral sample.
        if now - self.action_started < 0.40:
            self.open_seen = False
            return False
        delta = self.angle_delta(yaw, self.baseline)
        if not self.action_armed:
            self.action_armed = eyes_open and abs(delta) <= self.NEUTRAL_DEGREES
            self.open_seen = self.action_armed
            return False
        step = self.steps[self.index]
        done = False
        if step.startswith('blink'):
            if abs(delta) > self.TURN_DEGREES:
                self.reset()
                return False
            if abs(delta) > self.NEUTRAL_DEGREES:
                self.blinks, self.open_seen = 0, False
            elif eyes_open:
                if self.open_seen and status.get('blinked_now'):
                    self.blinks += 1
                self.open_seen = True
            done = self.blinks >= 1
        else:
            # solvePnP uses the existing unmirrored camera/model convention.
            wrong_direction = delta >= self.TURN_DEGREES if step == 'left' else delta <= -self.TURN_DEGREES
            if wrong_direction:
                self.reset()
                self.reset_feedback = 'opposite direction detected; face forward and try the next prompt'
                return False
            target = delta <= -self.TURN_DEGREES if step == 'left' else delta >= self.TURN_DEGREES
            self.turn_feedback = ('turn a little farther' if not target else
                                  'keep your eyes open' if not eyes_open else
                                  'hold there until the prompt changes')
            done = self._hold(target and eyes_open, now)
        if done:
            self.index += 1
            if self.index == len(self.steps):
                # Do not run final identity matching on a head-turn profile.
                self.phase = 'finish'
                self.hold_since, self.hold_frames = None, 0
                self.deadline = now + self.STEP_SECONDS
                return False
            self.phase = 'neutral'
            self.neutral_samples = []
            self.hold_since, self.hold_frames = None, 0
            self.deadline = now + self.STEP_SECONDS
        return False
