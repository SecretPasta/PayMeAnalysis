"""Group messages into threads using a time-gap heuristic, drop noise."""
import json
from pathlib import Path
from datetime import datetime, timedelta
from collections import Counter

IN = Path("/home/claude/payme/messages.jsonl")
OUT_THREADS = Path("/home/claude/payme/threads.jsonl")
OUT_SAMPLE = Path("/home/claude/payme/threads_sample.jsonl")

GAP_MINUTES = 30  # gap larger than this starts a new thread
MIN_THREAD_MSGS = 1  # keep singletons too — sometimes one merchant asks one substantive question

def is_noise(body: str) -> bool:
    b = body.strip()
    if not b:
        return True
    if b in ("null", "This message was deleted"):
        return True
    if b == "<Media omitted>":
        return True
    if "(file attached)" in b and len(b) < 80:  # bare vcf/sticker shares
        return True
    # URL-only messages with no commentary
    if b.startswith("http") and len(b.split()) <= 2:
        return True
    return False

msgs = []
for line in IN.open(encoding="utf-8"):
    m = json.loads(line)
    if m["ts"] is None:
        continue
    m["ts_dt"] = datetime.fromisoformat(m["ts"])
    msgs.append(m)

msgs.sort(key=lambda m: m["ts_dt"])

# Group into threads
threads = []
current = []
last_ts = None
for m in msgs:
    if last_ts is None or (m["ts_dt"] - last_ts) <= timedelta(minutes=GAP_MINUTES):
        current.append(m)
    else:
        if current:
            threads.append(current)
        current = [m]
    last_ts = m["ts_dt"]
if current:
    threads.append(current)

# Filter: a thread is "interesting" if it has at least one substantive (non-noise) message
def thread_has_substance(thread):
    return any(not is_noise(m["body"]) and len(m["body"].strip()) >= 20 for m in thread)

interesting = [t for t in threads if thread_has_substance(t)]

# Build clean records
def clean(thread, idx):
    msgs_clean = []
    for m in thread:
        if is_noise(m["body"]):
            continue
        msgs_clean.append({
            "sender": m["sender"],
            "ts": m["ts"],
            "body": m["body"].strip(),
        })
    if not msgs_clean:
        return None
    return {
        "thread_id": f"t{idx:05d}",
        "start_ts": msgs_clean[0]["ts"],
        "end_ts": msgs_clean[-1]["ts"],
        "n_messages": len(msgs_clean),
        "n_senders": len(set(m["sender"] for m in msgs_clean)),
        "messages": msgs_clean,
    }

records = []
for i, t in enumerate(interesting):
    r = clean(t, i)
    if r:
        records.append(r)

# write
with OUT_THREADS.open("w", encoding="utf-8") as f:
    for r in records:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")

# sample for prompt testing (50 threads spanning small/medium/large)
small = [r for r in records if r["n_messages"] <= 3][:15]
medium = [r for r in records if 4 <= r["n_messages"] <= 10][:20]
large = [r for r in records if r["n_messages"] >= 11][:15]
sample = small + medium + large
with OUT_SAMPLE.open("w", encoding="utf-8") as f:
    for r in sample:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")

# stats
size_buckets = Counter()
for r in records:
    n = r["n_messages"]
    if n == 1:
        size_buckets["1"] += 1
    elif n <= 3:
        size_buckets["2-3"] += 1
    elif n <= 10:
        size_buckets["4-10"] += 1
    elif n <= 30:
        size_buckets["11-30"] += 1
    else:
        size_buckets["31+"] += 1

total_msgs = sum(r["n_messages"] for r in records)
total_chars = sum(len(m["body"]) for r in records for m in r["messages"])

print(f"Total threads: {len(records):,}")
print(f"Total substantive messages: {total_msgs:,}")
print(f"Total chars in corpus: {total_chars:,} (~{total_chars // 3:,} tokens for Hebrew)")
print()
print("Thread size distribution:")
for k in ["1", "2-3", "4-10", "11-30", "31+"]:
    print(f"  {k:>5} messages: {size_buckets[k]:>5}")
print()
print(f"Sample file written: {OUT_SAMPLE} ({len(sample)} threads)")
