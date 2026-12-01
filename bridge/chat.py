"""
Interactive Brain Playground CLI for Crawl: test personality, sensory grounding,
emotions, memories, and co-verbal expression tags directly in your terminal.

Run:
    python3 bridge/chat.py
"""
import asyncio
import datetime as dt
import logging
import pathlib
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bridge"))

from brain import Brain  # noqa: E402
from emotion import Emotion  # noqa: E402
from memory import Memory  # noqa: E402

# ANSI color codes for terminal display
C_DIM = "\033[2m"
C_BOLD = "\033[1m"
C_CYAN = "\033[36m"
C_GREEN = "\033[32m"
C_YELLOW = "\033[33m"
C_MAGENTA = "\033[35m"
C_RESET = "\033[0m"


class SimulatedRoom:
    def __init__(self):
        self.temp_c = 24.5
        self.temp_history = [(time.time() - 900, 24.0), (time.time(), 24.5)]
        self.hum_pct = 42
        self.sound_db = 32.0
        self.sound_dir = None
        self.presence = True
        self.presence_mins = 20
        self.activity = "working at the desk"
        self.activity_mins = 20
        self.scene_desc = "working at the desk for 20 min"
        self.recent_events = []

    def set_temp(self, val):
        old = self.temp_c
        self.temp_c = float(val)
        self.temp_history.append((time.time(), self.temp_c))
        return old, self.temp_c

    def add_event(self, name):
        self.recent_events.append({"name": name, "ts": time.time()})
        if len(self.recent_events) > 20:
            self.recent_events.pop(0)

    def describe(self, emotion, memory):
        now = time.time()
        lines = []

        # temperature with delta
        temp_str = f"temperature {self.temp_c:.1f} C"
        if len(self.temp_history) >= 2:
            older = self.temp_history[0][1]
            delta = self.temp_c - older
            if delta >= 0.8:
                temp_str += f" (warmed up +{delta:.1f} C recently)"
            elif delta <= -0.8:
                temp_str += f" (cooled down {delta:.1f} C recently)"
            else:
                temp_str += " (steady)"
        lines.append(f"{temp_str}, humidity {self.hum_pct:.0f} %")

        # sound
        s_str = f"sound level {self.sound_db:.0f} dB (quiet room is about 30)"
        lines.append(s_str)
        if self.sound_dir is not None and self.sound_db >= 38:
            dir_str = "to your left" if self.sound_dir < -0.3 else ("to your right" if self.sound_dir > 0.3 else "straight ahead")
            lines.append(f"sound direction: {dir_str} ({self.sound_dir:+.1f})")

        # emotion
        lines.append(f"internal feeling: {emotion.summary()}")

        # immediate events
        imm = [e for e in self.recent_events if now - e["ts"] <= 120]
        if imm:
            latest = imm[-1]
            sec = max(1, int(now - latest["ts"]))
            lines.append(f"recent event: {latest['name'].replace('_', ' ')} ({sec}s ago)")

        # presence and scene
        if self.presence:
            lines.append(f"someone is in front of you (since {self.presence_mins} min ago)")
            lines.append(f"right now, through the camera: {self.scene_desc}")
        else:
            lines.append(f"nobody in front of you (since {self.presence_mins} min ago)")

        # memory
        mem_ctx = memory.prompt_context(now=now)
        if mem_ctx:
            lines.append(mem_ctx)

        return "\n".join(lines)


async def main():
    log = logging.getLogger("chat")
    log.setLevel(logging.WARNING)

    brain = Brain(log)
    memory = Memory()
    emotion = Emotion()
    room = SimulatedRoom()

    history = []

    print(f"\n{C_BOLD}{C_CYAN}Fennec Brain Playground (Crawl REPL){C_RESET}")
    status = brain.status()
    prov = status.get("provider") or ("own copy" if status.get("local") else "none")
    model_name = status.get("model", "unknown")
    print(f"{C_DIM}Model: {model_name} (provider: {prov}) | Memory: {len(memory._data.get('facts', []))} facts{C_RESET}")
    print(f"{C_DIM}Type your message to chat, or /help for sensor commands. Type /quit to exit.{C_RESET}\n")

    while True:
        try:
            line = input(f"{C_BOLD}You > {C_RESET}").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nBye!")
            break

        if not line:
            continue

        # slash commands
        if line.startswith("/"):
            parts = line.split(maxsplit=2)
            cmd = parts[0].lower()

            if cmd in ("/quit", "/exit"):
                print("Bye!")
                break
            elif cmd == "/help":
                print(f"{C_YELLOW}Commands:{C_RESET}")
                print("  /status             Show simulated room readings, emotion, and memory")
                print("  /temp <deg>         Set room temperature (e.g. /temp 28.5)")
                print("  /sound <db> [dir]   Set sound dB and direction -1.0 to +1.0 (e.g. /sound 55 -0.7)")
                print("  /clap               Trigger a loud clap event")
                print("  /knock              Trigger a desk knock event")
                print("  /tap                Trigger a gentle nose tap")
                print("  /pick               Trigger picked up event")
                print("  /afk [mins]         Simulate leaving the desk")
                print("  /back               Simulate returning to the desk")
                print("  /work <mins>        Set continuous work minutes")
                print("  /think              Force an internal thought")
                print("  /memory             List remembered facts and yesterday recap")
                print("  /remember <fact>    Directly store a memory fact")
                print("  /forget <frag>      Forget memory matching text")
                continue
            elif cmd == "/status":
                desc = room.describe(emotion, memory)
                print(f"{C_YELLOW}=== Simulated Room Context ==={C_RESET}\n{desc}\n")
                continue
            elif cmd == "/temp" and len(parts) > 1:
                old, new = room.set_temp(parts[1])
                print(f"{C_DIM}Temperature changed: {old:.1f} C -> {new:.1f} C{C_RESET}")
                continue
            elif cmd == "/sound" and len(parts) > 1:
                room.sound_db = float(parts[1])
                if len(parts) > 2:
                    room.sound_dir = float(parts[2])
                print(f"{C_DIM}Sound set: {room.sound_db:.0f} dB, dir: {room.sound_dir}{C_RESET}")
                continue
            elif cmd == "/clap":
                room.add_event("clap")
                emotion.observe("clap")
                print(f"{C_MAGENTA}*CLAP* (Arousal spiked! Mood: {emotion.current_mood()}){C_RESET}")
                continue
            elif cmd == "/knock":
                room.add_event("knock")
                emotion.observe("knock")
                print(f"{C_MAGENTA}*KNOCK* (Mood: {emotion.current_mood()}){C_RESET}")
                continue
            elif cmd == "/tap":
                room.add_event("tap")
                emotion.observe("tap")
                print(f"{C_GREEN}*Gently tapped nose* (Valence rose! Mood: {emotion.current_mood()}){C_RESET}")
                continue
            elif cmd == "/pick":
                room.add_event("picked_up")
                emotion.observe("picked_up")
                print(f"{C_MAGENTA}*Picked up* (Mood: {emotion.current_mood()}){C_RESET}")
                continue
            elif cmd == "/afk":
                mins = int(parts[1]) if len(parts) > 1 else 30
                room.presence = False
                room.presence_mins = mins
                room.scene_desc = f"away from the desk for {mins} min"
                emotion.observe("someone_left")
                print(f"{C_DIM}Simulated being away for {mins} minutes.{C_RESET}")
                continue
            elif cmd == "/back":
                room.presence = True
                room.presence_mins = 1
                room.scene_desc = "working at the desk just now"
                emotion.observe("someone_in_front")
                print(f"{C_DIM}Welcome back! Sat down at desk.{C_RESET}")
                continue
            elif cmd == "/work" and len(parts) > 1:
                mins = int(parts[1])
                room.activity_mins = mins
                room.presence_mins = mins
                room.scene_desc = f"working at the desk for {mins} min"
                print(f"{C_DIM}Work session set to {mins} minutes.{C_RESET}")
                continue
            elif cmd == "/think":
                desc = room.describe(emotion, memory)
                thought = await brain.think("crawl", desc, [])
                if thought:
                    print(f"{C_MAGENTA}Thought: {thought}{C_RESET}")
                else:
                    print(f"{C_DIM}(Crawl had no immediate thought){C_RESET}")
                continue
            elif cmd == "/memory":
                facts = memory.recall(limit=20)
                print(f"{C_YELLOW}Stored Facts ({len(facts)}):{C_RESET}")
                for f in facts:
                    print(f"  - [{f.get('topic')}] {f.get('fact')} ({f.get('source')})")
                y_date, y_data = memory.yesterday_summary()
                if y_data:
                    print(f"{C_YELLOW}Yesterday ({y_date}):{C_RESET} {y_data}")
                continue
            elif cmd == "/remember" and len(parts) > 1:
                fact_text = parts[1] if len(parts) == 2 else parts[1] + " " + parts[2]
                memory.remember("owner", fact_text, source="user_cli")
                print(f"{C_GREEN}Saved to memory: {fact_text}{C_RESET}")
                continue
            elif cmd == "/forget" and len(parts) > 1:
                frag = parts[1]
                n = memory.forget("owner", frag)
                print(f"{C_DIM}Removed {n} memory item(s).{C_RESET}")
                continue
            else:
                print(f"{C_YELLOW}Unknown command. Type /help for options.{C_RESET}")
                continue

        # normal user message
        history.append({"from": "owner", "text": line})
        desc = room.describe(emotion, memory)

        started = time.time()
        clean_text, tags = await brain.answer_with_tags("crawl", history, desc)
        elapsed = time.time() - started

        if not clean_text:
            print(f"{C_DIM}(Crawl stayed quiet: {brain.ready()[1] or 'no answer'}){C_RESET}\n")
            continue

        history.append({"from": "creature", "text": clean_text})

        # print reply
        print(f"\n{C_BOLD}{C_GREEN}Crawl > {C_RESET}{clean_text}")

        # display tags
        tag_items = []
        if tags.get("mood"):
            tag_items.append(f"mood={tags['mood']}")
        if tags.get("gesture"):
            tag_items.append(f"gesture={tags['gesture']}")
        if tags.get("chirp"):
            tag_items.append(f"chirp={tags['chirp']}")
        if tag_items:
            print(f"{C_CYAN}[physical: {', '.join(tag_items)}]{C_RESET}", end=" ")

        if tags.get("remember"):
            for rf in tags["remember"]:
                memory.remember("owner", rf, source="chat_tag")
                print(f"{C_YELLOW}[learned: {rf}]{C_RESET}", end=" ")

        print(f"{C_DIM}({elapsed:.2f}s){C_RESET}\n")


if __name__ == "__main__":
    asyncio.run(main())
