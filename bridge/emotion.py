"""
Crawl's dynamic emotional state and circadian rhythm.

Tracks continuous valence and arousal (Russell's circumplex model of affect)
plus time-of-day energy, reacting to sensory events and drifting toward
natural resting baselines.
"""
import math
import time

# baseline resting points
RESTING_VALENCE = 0.25   # gently warm and content
HALF_LIFE_S = 180.0      # time for emotion to drift halfway back to baseline


def circadian_baseline(hour):
    """Calculates resting arousal and energy based on the 24-hour clock."""
    if 23 <= hour or hour < 6:
        # night: quiet, sleepy
        return 0.10, 0.15, "sleepy"
    elif 6 <= hour < 11:
        # morning: fresh, rising energy
        return 0.45, 0.70, "fresh"
    elif 11 <= hour < 18:
        # midday / afternoon: steady focus
        return 0.40, 0.60, "steady"
    else:
        # evening: cozy wind-down
        return 0.25, 0.35, "winding_down"


class Emotion:
    def __init__(self, clock=time.time):
        self.clock = clock
        self.last_ts = self.clock()
        self.valence = RESTING_VALENCE
        self.arousal = 0.30

    def _drift(self):
        """Applies homeostatic decay toward time-of-day resting baselines."""
        now = self.clock()
        dt_s = max(0.0, now - self.last_ts)
        self.last_ts = now
        if dt_s <= 0.0:
            return

        lt = time.localtime(now)
        base_arousal, _, _ = circadian_baseline(lt.tm_hour)

        # exponential decay toward baseline
        decay = math.exp(-dt_s / HALF_LIFE_S)
        self.valence = RESTING_VALENCE + (self.valence - RESTING_VALENCE) * decay
        self.arousal = base_arousal + (self.arousal - base_arousal) * decay

        # clamp
        self.valence = max(-1.0, min(1.0, self.valence))
        self.arousal = max(0.0, min(1.0, self.arousal))

    def observe(self, event_name, **kwargs):
        """Reacts dynamically to physical, acoustic, and environmental events."""
        self._drift()
        name = str(event_name or "").lower()

        if name == "clap":
            self.arousal = min(1.0, self.arousal + 0.45)
            self.valence = max(-0.5, self.valence - 0.10)
        elif name == "knock":
            self.arousal = min(0.9, self.arousal + 0.35)
            self.valence = min(0.7, self.valence + 0.05)
        elif name in ("picked_up", "moved"):
            self.arousal = min(0.85, self.arousal + 0.30)
        elif name == "set_down":
            self.arousal = max(0.2, self.arousal - 0.15)
            self.valence = min(1.0, self.valence + 0.25)
        elif name == "shaken":
            self.arousal = min(1.0, self.arousal + 0.50)
            self.valence = max(-1.0, self.valence - 0.40)
        elif name == "tap":
            # gentle interaction
            self.valence = min(1.0, self.valence + 0.30)
            self.arousal = max(0.2, self.arousal - 0.10)
        elif name == "someone_in_front":
            self.valence = min(0.9, self.valence + 0.15)
            self.arousal = min(0.7, self.arousal + 0.10)
        elif name == "someone_left":
            self.valence = max(0.0, self.valence - 0.10)
        elif name == "heat_rise":
            self.valence = max(-0.6, self.valence - 0.25)
            self.arousal = min(0.9, self.arousal + 0.20)

    def current_mood(self):
        """Maps continuous valence and arousal to the creature's discrete mood."""
        self._drift()
        now = self.clock()
        hour = time.localtime(now).tm_hour

        # night sleepiness or very low arousal during quiet hours
        if (hour >= 23 or hour < 6) and self.arousal < 0.35:
            return "sleepy"
        if self.arousal < 0.15 and self.valence <= 0.1:
            return "sleepy"

        if self.arousal > 0.70:
            if self.valence < -0.2:
                return "surprised"
            return "alert"
        else:
            if self.valence > 0.35:
                return "pleased"
            elif self.valence > 0.0:
                return "curious"
            else:
                return "neutral"

    def summary(self):
        """Returns a short descriptive phrase for the brain prompt."""
        self._drift()
        mood = self.current_mood()
        now = self.clock()
        hour = time.localtime(now).tm_hour
        _, _, time_phase = circadian_baseline(hour)

        descriptors = {
            "pleased": "cozy and content",
            "curious": "curious and observant",
            "alert": "alert and perked up",
            "surprised": "startled by something",
            "sleepy": "drowsy and quiet",
            "neutral": "calm",
        }
        desc = descriptors.get(mood, "calm")
        return f"{desc} (mood: {mood}, {time_phase})"
