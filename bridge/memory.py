"""
Long-term and episodic memory for Crawl: persists facts about the owner and room,
records daily activity digests, and provides relevant context to the brain.

Stored in data/memory.json:
- facts: what Crawl has learned (topics, facts, source, timestamp)
- days: daily summaries (desk hours, temperature range, notable activities)
"""
import datetime as dt
import json
import pathlib
import time

DATA_DIR = pathlib.Path(__file__).resolve().parent.parent / "data"
DEFAULT_MEMORY_FILE = DATA_DIR / "memory.json"
MAX_FACTS = 60
MAX_DAYS = 30


class Memory:
    def __init__(self, path=None, clock=time.time):
        self.path = pathlib.Path(path) if path else DEFAULT_MEMORY_FILE
        self.clock = clock
        self._data = self._load()

    def _load(self):
        try:
            if self.path.exists():
                return json.loads(self.path.read_text())
        except (OSError, ValueError):
            pass
        return {"facts": [], "days": {}}

    def _save(self):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self._data, indent=1))
        except OSError:
            pass

    # facts about owner and room

    def remember(self, topic, fact, source="chat"):
        """Store or update a learned fact. Cleans text, dedupes, and updates timestamp."""
        topic = str(topic or "owner").strip().lower()
        fact = str(fact or "").strip().rstrip(". ")
        if not fact or len(fact) < 4:
            return False
        now = self.clock()
        facts = self._data.setdefault("facts", [])
        # update if existing fact is very similar
        fact_lower = fact.lower()
        for item in facts:
            if item.get("topic") == topic and item.get("fact", "").lower() == fact_lower:
                item["ts"] = now
                item["source"] = source
                self._save()
                return True
        facts.append({"topic": topic, "fact": fact, "ts": now, "source": source})
        if len(facts) > MAX_FACTS:
            facts.sort(key=lambda x: x.get("ts", 0))
            self._data["facts"] = facts[-MAX_FACTS:]
        self._save()
        return True

    def forget(self, topic, text_fragment):
        """Remove facts matching the given topic and text fragment."""
        topic = str(topic or "").strip().lower()
        frag = str(text_fragment or "").strip().lower()
        facts = self._data.get("facts", [])
        kept = [f for f in facts if not (f.get("topic") == topic and frag in f.get("fact", "").lower())]
        removed = len(facts) - len(kept)
        if removed:
            self._data["facts"] = kept
            self._save()
        return removed

    def recall(self, query=None, limit=3):
        """Find facts matching query keywords, or most recent if query is None."""
        facts = list(self._data.get("facts", []))
        if not facts:
            return []
        if not query:
            return sorted(facts, key=lambda x: x.get("ts", 0), reverse=True)[:limit]
        words = set(w.lower() for w in str(query).split() if len(w) >= 3)
        if not words:
            return sorted(facts, key=lambda x: x.get("ts", 0), reverse=True)[:limit]

        def score(item):
            t = (item.get("fact", "") + " " + item.get("topic", "")).lower()
            return sum(1 for w in words if w in t)

        matches = [f for s, _, f in sorted([(score(f), f.get("ts", 0), f) for f in facts],
                                           key=lambda x: (x[0], x[1]), reverse=True) if s > 0]
        if matches:
            return matches[:limit]
        return sorted(facts, key=lambda x: x.get("ts", 0), reverse=True)[:limit]

    # daily recaps

    def record_day(self, date_str, desk_hours=0.0, activities=None, temp_range=None, notes=None):
        """Store an episodic summary for a given day (YYYY-MM-DD)."""
        days = self._data.setdefault("days", {})
        entry = {
            "desk_hours": round(float(desk_hours), 1),
            "activities": list(activities or []),
            "notes": str(notes or "").strip(),
            "updated_at": self.clock(),
        }
        if temp_range and len(temp_range) == 2:
            entry["temp_range"] = [round(float(temp_range[0]), 1), round(float(temp_range[1]), 1)]
        days[date_str] = entry
        # prune old days
        if len(days) > MAX_DAYS:
            for old_date in sorted(days.keys())[:-MAX_DAYS]:
                del days[old_date]
        self._save()
        return entry

    def get_day(self, date_str):
        return self._data.get("days", {}).get(date_str)

    def yesterday_summary(self, now=None):
        """Returns the summary for yesterday relative to current clock."""
        now_ts = now if now is not None else self.clock()
        cur_date = dt.date.fromtimestamp(now_ts)
        yesterday_str = (cur_date - dt.timedelta(days=1)).isoformat()
        return yesterday_str, self.get_day(yesterday_str)

    # context for the brain prompt

    def prompt_context(self, now=None, query=None, limit=3):
        """A few concise lines of memory to include in the brain's context."""
        now_ts = now if now is not None else self.clock()
        lines = []
        # check yesterday's digest
        y_date, y_data = self.yesterday_summary(now_ts)
        if y_data:
            hrs = y_data.get("desk_hours", 0)
            acts = ", ".join(y_data.get("activities", [])[:3])
            desc = f"yesterday ({y_date}): owner at desk for {hrs:.1f}h"
            if acts:
                desc += f" ({acts})"
            if y_data.get("notes"):
                desc += f". Note: {y_data['notes']}"
            lines.append(desc)
        # facts
        facts = self.recall(query=query, limit=limit)
        for f in facts:
            lines.append(f"remembered ({f.get('topic', 'note')}): {f['fact']}")
        if not lines:
            return ""
        return "memories & notes:\n" + "\n".join(f"- {line}" for line in lines)
