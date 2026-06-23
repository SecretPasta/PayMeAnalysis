"""Parse the WhatsApp export and emit structured records + basic stats."""
import re
import json
from pathlib import Path
from collections import Counter
from datetime import datetime

SRC = Path("/mnt/user-data/uploads/WhatsApp_Chat_with_מנהלי_ות_איקומרס.txt")
OUT = Path("/home/claude/payme/messages.jsonl")

# Format: M/D/YY, HH:MM - sender: message
# (sender can be a phone like "+972 54-..." or a display name)
LINE_RE = re.compile(
    r"^(\d{1,2}/\d{1,2}/\d{2}),\s+(\d{1,2}:\d{2})\s+-\s+(.*?):\s(.*)$"
)
# System lines: "10/9/24, 15:08 - You joined using this group's invite link"
# (no colon-space inside the message part)
SYSTEM_RE = re.compile(
    r"^(\d{1,2}/\d{1,2}/\d{2}),\s+(\d{1,2}:\d{2})\s+-\s+(.*)$"
)

text = SRC.read_text(encoding="utf-8")
raw_lines = text.split("\n")

messages = []
current = None
system_count = 0

for line in raw_lines:
    m = LINE_RE.match(line)
    if m:
        # flush previous
        if current:
            messages.append(current)
        date_s, time_s, sender, body = m.groups()
        try:
            ts = datetime.strptime(f"{date_s} {time_s}", "%m/%d/%y %H:%M")
        except ValueError:
            ts = None
        current = {
            "ts": ts.isoformat() if ts else None,
            "date": date_s,
            "time": time_s,
            "sender": sender.strip(),
            "body": body,
        }
    else:
        s = SYSTEM_RE.match(line)
        if s and current is None:
            # system event before any messages
            system_count += 1
            continue
        if s and ":" not in s.group(3)[:40]:
            # system event (joined, left, created group, etc.)
            if current:
                messages.append(current)
                current = None
            system_count += 1
            continue
        # continuation of previous message
        if current is not None:
            current["body"] += "\n" + line

if current:
    messages.append(current)

# write jsonl
with OUT.open("w", encoding="utf-8") as f:
    for m in messages:
        f.write(json.dumps(m, ensure_ascii=False) + "\n")

# stats
total = len(messages)
senders = Counter(m["sender"] for m in messages)
dates = [m["ts"][:10] for m in messages if m["ts"]]
date_min = min(dates) if dates else None
date_max = max(dates) if dates else None

# message types
attachments = sum(1 for m in messages if "(file attached)" in m["body"])
urls = sum(1 for m in messages if "http://" in m["body"] or "https://" in m["body"])
edited = sum(1 for m in messages if "<This message was edited>" in m["body"])
deleted = sum(1 for m in messages if m["body"].strip() in ("This message was deleted", "null"))
omitted = sum(1 for m in messages if "<Media omitted>" in m["body"])

# length distribution
lengths = [len(m["body"]) for m in messages]
lengths.sort()
def pct(p):
    return lengths[int(len(lengths) * p)] if lengths else 0

print(f"Total messages parsed: {total:,}")
print(f"System events skipped: {system_count}")
print(f"Date range: {date_min} → {date_max}")
print(f"Unique senders: {len(senders):,}")
print()
print(f"Top 15 senders by message count:")
for s, c in senders.most_common(15):
    print(f"  {c:>5}  {s}")
print()
print(f"Message types:")
print(f"  with attachment marker: {attachments:,}")
print(f"  with URL:               {urls:,}")
print(f"  edited:                 {edited:,}")
print(f"  deleted/null:           {deleted:,}")
print(f"  <Media omitted>:        {omitted:,}")
print()
print(f"Body length percentiles (chars):")
print(f"  p10: {pct(0.10)}")
print(f"  p50: {pct(0.50)}")
print(f"  p90: {pct(0.90)}")
print(f"  p99: {pct(0.99)}")
print(f"  max: {lengths[-1] if lengths else 0}")
