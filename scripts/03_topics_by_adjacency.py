"""Rank raw topic tags by frequency, separately for each adjacency tier.
This is the heatmap of where the conversation actually spends its time."""
import json
from collections import Counter
from pathlib import Path

PATH = Path("../tags.jsonl")

by_adj = {0: Counter(), 1: Counter(), 2: Counter()}

for line in PATH.open(encoding="utf-8"):
    rec = json.loads(line)
    if "_error" in rec:
        continue
    adj = rec.get("payme_adjacency", 0)
    for topic in rec.get("topics", []) or []:
        by_adj[adj][topic] += 1

for adj in [2, 1, 0]:
    label = {2: "CORE (PayMe-shaped opportunities)",
             1: "ADJACENT (money flow / merchant ops)",
             0: "NOT RELATED"}[adj]
    print(f"\n=== Adjacency {adj} — {label} ===")
    print(f"Total tag instances: {sum(by_adj[adj].values())}")
    print(f"  {'count':>5}  topic")
    for topic, count in by_adj[adj].most_common(30):
        print(f"  {count:>5}  {topic}")
