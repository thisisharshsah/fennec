"""Unit tests for Crawl's dynamic emotional state and circadian rhythm."""
import datetime as dt
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import emotion as EM  # noqa: E402


class Clock:
    def __init__(self, start_dt):
        self.t = start_dt.timestamp()

    def __call__(self):
        return self.t

    def advance(self, seconds):
        self.t += seconds


def test_circadian_baselines():
    # morning
    morning_clock = Clock(dt.datetime(2026, 10, 29, 9, 0))
    em = EM.Emotion(clock=morning_clock)
    assert em.current_mood() in ("curious", "pleased")

    # night
    night_clock = Clock(dt.datetime(2026, 10, 29, 23, 30))
    em_night = EM.Emotion(clock=night_clock)
    em_night.arousal = 0.1
    assert em_night.current_mood() == "sleepy"


def test_reaction_to_clap_and_decay():
    clock = Clock(dt.datetime(2026, 10, 29, 14, 0))
    em = EM.Emotion(clock=clock)
    initial_arousal = em.arousal

    em.observe("clap")
    assert em.arousal > initial_arousal
    assert em.current_mood() == "alert"

    # after several minutes, decays back toward calm
    clock.advance(600)
    assert em.current_mood() in ("curious", "pleased")
    assert em.arousal < 0.65


def test_gentle_tap_increases_valence():
    clock = Clock(dt.datetime(2026, 10, 29, 15, 0))
    em = EM.Emotion(clock=clock)
    em.observe("tap")
    assert em.valence > 0.35
    assert em.current_mood() == "pleased"
    summary = em.summary()
    assert "pleased" in summary
