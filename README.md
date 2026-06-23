# PayMe Home Assignment — Analysis Pipeline

This is the analysis pipeline I used to identify the opportunity for the PayMe product home assignment. I parsed 16,059 WhatsApp messages, grouped them into 1,712 conversation threads using a time-gap heuristic, then ran a two-stage Gemini 2.5 Flash tagging pass — open-coded topic tags with a PayMe-adjacency score, then synthesized into a 20-theme taxonomy. The 374 adjacency-2 threads pointed clearly at "payment decline intelligence" as the highest-commercial-value opportunity.

## What's here

```
PayMe/
│
│  ── raw input ──
├── WhatsApp Chat with *.txt   # Raw WhatsApp export
│
│  ── data-prep scripts (run once to build the input data) ──
├── parse.py                   # WhatsApp txt → messages.jsonl
├── group_threads.py           # messages.jsonl → threads.jsonl
│
│  ── generated data files ──
├── messages.jsonl             # 16,059 parsed messages (M/D/YY + sender + body)
├── threads.jsonl              # 1,712 conversation threads (30-min gap heuristic)
├── threads_sample.jsonl       # 50 threads (small/medium/large) for prompt testing
│
│  ── stage scripts (run after data-prep) ──
├── run_stage_a.py             # Tag every thread with Gemini (async, resumable)
├── run_stage_b.py             # Synthesize taxonomy from raw tags
│
│  ── stage script prompts ──
├── stage_a_system.txt         # Per-thread tagging prompt
├── stage_b_system.txt         # Taxonomy synthesis prompt
├── stage_a_expected_examples.jsonc  # Hand-traced expected outputs for 3 threads
│
│  ── stage script outputs (generated) ──
├── tags.jsonl                 # Stage A output — one tagged record per thread
├── tags_sample.jsonl          # Stage A output for the 50-thread sample
└── taxonomy.json              # Stage B output — final clean taxonomy
```

## Corpus stats

- **Date range:** Oct 9, 2024 → Sep 25, 2025 (~12 months)
- **Messages:** 16,059 (substantive: 9,125 after dropping vcf/media/deleted)
- **Threads:** 1,712 (30-min gap heuristic)
- **Unique senders:** 727 (long tail; top 15 cover ~25% of volume)
- **Total corpus:** ~1.1M chars, ~370K Hebrew tokens — fits in one Gemini context

## How to run

All commands run from inside the `PayMe/` folder.

```bash
# ── one-time setup ──────────────────────────────────────────────────────────

pip install -r requirements.txt
gcloud auth application-default login

# ── step 1: build the input data (skip if threads.jsonl already exists) ─────

python parse.py          # WhatsApp txt → messages.jsonl
python group_threads.py  # messages.jsonl → threads.jsonl + threads_sample.jsonl

# ── step 2: tag every thread (Stage A) ──────────────────────────────────────

# Sanity-check on 50 threads first
python run_stage_a.py --project YOUR_GCP_PROJECT_ID --sample

# Open tags_sample.jsonl and compare a few records against stage_a_expected_examples.jsonc.
# If payme_adjacency scores look sensible, proceed. Otherwise tune stage_a_system.txt and re-run.

# Full pass (1,712 threads, ~5-10 min at concurrency=10)
python run_stage_a.py --project YOUR_GCP_PROJECT_ID

# ── step 3: synthesize the taxonomy (Stage B) ────────────────────────────────

python run_stage_b.py --project YOUR_GCP_PROJECT_ID
# Output: taxonomy.json with 15-25 clean themes ranked by PayMe relevance.
```

Both stage scripts accept `--model pro` to use `gemini-2.5-pro` instead of the default `gemini-2.5-flash`.
No environment variables needed — project and region are passed as CLI flags.
Re-runs are safe: Stage A skips threads already successfully tagged and retries any errors.

## Cost estimate

Per thread: ~800 input tokens + ~300 output tokens.
- Gemini 2.5 Flash: very low cost — suitable for the full pass
- Gemini 2.5 Pro: higher quality, higher cost — use `--model pro` if Flash output needs improvement

Recommend: Flash for the full pass. Switch to Pro only if the sample run shows tagging quality issues.

## Sample threads already worth your attention

From a quick scan, these threads scream "PayMe opportunity":
- **t00006** — Meshulam Hebrew-only checkout + ID requirement blocks foreign buyers; merchant opened a second US entity to work around it.
- **t00303** — PayPlus + Google Pay + Shopify, weeks-long debugging of foreign-card decline failures; merchant has zero visibility into root cause.
- **t00311** — Same merchant, card-level decline mystery; no way to know if site is flagged as fraudulent.
- **t00488** — Merchant churning from iCount due to invoicing failures; PayPlus has the same issue (2-month invoicing gap).
- **t00412** — Oren from PayPlus actively selling in the group, talking about wallet/Multipass/loyalty stacking — competitor intelligence.

The shape of the answer is already visible: **merchants have no visibility into payment failures and reconciliation issues, and the workarounds they build (second entity, manual invoicing, switching processors quarterly) are expensive.** The full tagging pass will quantify how often these themes appear vs. shipping/marketing/etc.
