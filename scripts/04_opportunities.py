"""Print every opportunity_snippet from adjacency=2 threads, sorted by thread size.
This is the raw material for picking the deck's opportunity."""
import json
from pathlib import Path

TAGS = Path("../tags.jsonl")
THREADS = Path("../threads.jsonl")

# build thread size lookup
thread_sizes = {}
for line in THREADS.open(encoding="utf-8"):
    t = json.loads(line)
    thread_sizes[t["thread_id"]] = t["n_messages"]

snippets = []
for line in TAGS.open(encoding="utf-8"):
    rec = json.loads(line)
    if "_error" in rec:
        continue
    if rec.get("payme_adjacency") != 2:
        continue
    snippets.append({
        "thread_id": rec["thread_id"],
        "size": thread_sizes.get(rec["thread_id"], 0),
        "summary": rec.get("summary_en", ""),
        "snippet": rec.get("opportunity_snippet", ""),
        "topics": rec.get("topics", []),
        "providers": rec.get("providers_mentioned", []),
    })

# sort by thread size desc — bigger threads = more discussion = bigger pain
snippets.sort(key=lambda s: -s["size"])

print(f"Total adjacency=2 opportunities: {len(snippets)}\n")
for i, s in enumerate(snippets, 1):
    print(f"--- #{i} [{s['thread_id']} | {s['size']} msgs] ---")
    print(f"SUMMARY: {s['summary']}")
    print(f"TOPICS:  {', '.join(s['topics'])}")
    if s['providers']:
        print(f"VENDORS: {', '.join(s['providers'])}")
    print(f"OPP:     {s['snippet']}")
    print()
