"""Print payme_adjacency distribution and basic counts for the full tag set."""
import json
from collections import Counter
from pathlib import Path

PATH = Path("../tags.jsonl")

adjacency = Counter()
intent = Counter()
pain = 0
unmet = 0
money = 0
errors = 0
total = 0

for line in PATH.open(encoding="utf-8"):
    rec = json.loads(line)
    if "_error" in rec:
        errors += 1
        continue
    total += 1
    adjacency[rec.get("payme_adjacency")] += 1
    intent[rec.get("intent")] += 1
    if rec.get("is_pain_point"):
        pain += 1
    if rec.get("is_unmet_need"):
        unmet += 1
    if rec.get("money_flow_touched"):
        money += 1

print(f"Total tagged threads: {total} ({errors} errors)")
print()
print("payme_adjacency:")
for k in sorted(adjacency):
    pct = 100 * adjacency[k] / total
    print(f"  {k}: {adjacency[k]:>5}  ({pct:.1f}%)")
print()
print("intent:")
for k, v in intent.most_common():
    pct = 100 * v / total
    print(f"  {k:<25} {v:>5}  ({pct:.1f}%)")
print()
print(f"is_pain_point:      {pain:>5}  ({100*pain/total:.1f}%)")
print(f"is_unmet_need:      {unmet:>5}  ({100*unmet/total:.1f}%)")
print(f"money_flow_touched: {money:>5}  ({100*money/total:.1f}%)")
