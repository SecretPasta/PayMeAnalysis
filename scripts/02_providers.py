"""Rank providers/vendors by mention frequency — and within PayMe-adjacent threads."""
import json
from collections import Counter
from pathlib import Path

PATH = Path("../tags.jsonl")

def normalize(name):
    """Collapse common spelling variations of the same vendor."""
    n = name.strip().lower()
    aliases = {
        "payplus": ["pay plus", "פייפלוס", "פיי פלוס"],
        "cardcom": ["card com", "קארדקום", "קארד קום"],
        "meshulam": ["mushlam", "משולם"],
        "payme": ["pay me", "פיימי", "פיי מי"],
        "tranzila": ["טרנזילה"],
        "shopify": ["שופיפיי", "שופייפי", "shopfiy"],
        "woocommerce": ["וו קומרס", "woo commerce", "ווקומרס"],
        "wordpress": ["וורדפרס"],
        "bit": ["ביט"],
        "paypal": ["pay pal", "פייפאל"],
        "isracard": ["israacard", "ישראכרט", "ישראקארד"],
        "google pay": ["googlepay", "גוגל פיי"],
        "apple pay": ["applepay", "אפל פיי"],
        "shoppingil": ["shopping il", "שופינג איי אל", "שופינג il", "שופינגil"],
    }
    for canonical, variants in aliases.items():
        if n == canonical or n in variants:
            return canonical
    return n

all_mentions = Counter()
adj2_mentions = Counter()

for line in PATH.open(encoding="utf-8"):
    rec = json.loads(line)
    if "_error" in rec:
        continue
    providers = rec.get("providers_mentioned", []) or []
    adj = rec.get("payme_adjacency", 0)
    for p in providers:
        norm = normalize(p)
        all_mentions[norm] += 1
        if adj == 2:
            adj2_mentions[norm] += 1

print("Top 25 providers — ALL threads:")
print(f"  {'count':>5}  provider")
for name, count in all_mentions.most_common(25):
    print(f"  {count:>5}  {name}")

print()
print("Top 20 providers — PayMe-adjacency=2 threads only (the competitive frontier):")
print(f"  {'count':>5}  provider")
for name, count in adj2_mentions.most_common(20):
    print(f"  {count:>5}  {name}")
