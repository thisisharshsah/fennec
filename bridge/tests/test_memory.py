"""Unit tests for Crawl's long-term and episodic memory."""
import datetime as dt
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import memory as MEM  # noqa: E402


class Clock:
    def __init__(self, start_ts=1700000000.0):
        self.t = start_ts

    def __call__(self):
        return self.t

    def advance(self, s):
        self.t += s


def test_remember_and_recall_facts(tmp_path):
    clock = Clock()
    mem = MEM.Memory(path=tmp_path / "mem.json", clock=clock)
    assert mem.remember("owner", "working on physics presentation", source="chat")
    assert mem.remember("owner", "loves green tea", source="chat")
    clock.advance(100)
    assert mem.remember("desk", "drafty on rainy days", source="sensor")

    all_facts = mem.recall()
    assert len(all_facts) == 3
    # search by keyword
    tea_facts = mem.recall(query="tea")
    assert len(tea_facts) == 1
    assert tea_facts[0]["fact"] == "loves green tea"

    # prompt context formatting
    ctx = mem.prompt_context()
    assert "loves green tea" in ctx
    assert "drafty on rainy days" in ctx


def test_deduplication_and_forgetting(tmp_path):
    clock = Clock()
    mem = MEM.Memory(path=tmp_path / "mem.json", clock=clock)
    assert mem.remember("owner", "likes classical music")
    clock.advance(50)
    # same fact updates timestamp, does not add duplicate
    assert mem.remember("owner", "likes classical music")
    assert len(mem.recall()) == 1

    removed = mem.forget("owner", "classical")
    assert removed == 1
    assert len(mem.recall()) == 0


def test_daily_recaps_and_yesterday_context(tmp_path):
    base_date = dt.datetime(2026, 10, 29, 12, 0)
    clock = Clock(base_date.timestamp())
    mem = MEM.Memory(path=tmp_path / "mem.json", clock=clock)

    yesterday_str = "2026-10-28"
    mem.record_day(yesterday_str, desk_hours=4.5, activities=["writing", "reading"],
                   temp_range=[21.2, 24.8], notes="long evening study")

    y_date, y_data = mem.yesterday_summary()
    assert y_date == yesterday_str
    assert y_data["desk_hours"] == 4.5
    assert "writing" in y_data["activities"]

    ctx = mem.prompt_context()
    assert "yesterday (2026-10-28): owner at desk for 4.5h" in ctx
    assert "study" in ctx

