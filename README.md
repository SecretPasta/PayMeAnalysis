# PayMe Home Assignment — Data Analysis

The analysis pipeline I built to identify the highest-commercial-value
opportunity in a 12-month WhatsApp export from 727 Israeli e-commerce
merchants.

## Approach

1. **Parse** — converted the WhatsApp text export to structured JSONL
   (16,059 messages, 727 senders, Oct 2024 → Sep 2025)
2. **Thread** — grouped messages into 1,712 conversation threads using a
   30-minute gap heuristic
3. **Tag** — two-stage LLM pass with Gemini 2.5 Flash:
   - Stage A: per-thread open-coded topic tagging with a PayMe-adjacency
     score (0=not-related, 1=adjacent, 2=core opportunity)
   - Stage B: synthesized raw tags into a clean 20-theme taxonomy
4. **Rank** — produced a sorted list of 374 PayMe-shaped opportunity threads
   ranked by thread volume and pattern coherence

## Findings

The largest coherent theme by volume was **payment decline intelligence** —
~50+ threads where merchants were stuck debugging failed transactions with
no diagnostic tools from their processor. The strongest signal was that
merchants debug these failures in the WhatsApp group itself, asking each
other "is anyone else having this issue?" — because no processor exposes
the *why* behind every transaction.

This is universal across processors (PayPlus, Tranzila, CardCom, Hyp, Grow,
Meshulam, and PayMe itself), making it a market-wide visibility gap rather
than a competitor-specific feature gap.

## Note on data

The merchant WhatsApp dataset is owned by PayMe and not included in this
repo. To reproduce, run `parse.py` against the original export, then
`group_threads.py`, then `run_stage_a.py` (requires a Google Cloud project
with Vertex AI enabled), then `run_stage_b.py`.

## Stack

Python · Google Cloud Vertex AI · Gemini 2.5 Flash · Pydantic

---

## Repo layout

```
PayMe/
│
│  ── data-prep scripts ──
├── parse.py                   # WhatsApp txt → messages.jsonl
├── group_threads.py           # messages.jsonl → threads.jsonl
│
│  ── stage scripts ──
├── run_stage_a.py             # Tag every thread with Gemini (async, resumable)
├── run_stage_b.py             # Synthesize taxonomy from raw tags
│
│  ── prompts/ ──
├── stage_a_system.txt         # Per-thread tagging prompt
├── stage_b_system.txt         # Taxonomy synthesis prompt
├── stage_a_expected_examples.jsonc  # Hand-traced expected outputs for 3 threads
│
│  ── generated outputs (not in repo) ──
├── messages.jsonl             # 16,059 parsed messages
├── threads.jsonl              # 1,712 conversation threads
├── tags.jsonl                 # Stage A output — one tagged record per thread
└── taxonomy.json              # Stage B output — final clean taxonomy
```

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

## Sample threads worth reviewing

From a quick scan, these threads illustrate the core opportunity:
- **t00006** — Meshulam Hebrew-only checkout + ID requirement blocks foreign buyers; merchant opened a second US entity to work around it.
- **t00303** — PayPlus + Google Pay + Shopify, weeks-long debugging of foreign-card decline failures; merchant has zero visibility into root cause.
- **t00311** — Same merchant, card-level decline mystery; no way to know if site is flagged as fraudulent.
- **t00488** — Merchant churning from iCount due to invoicing failures; PayPlus has the same issue (2-month invoicing gap).
- **t00412** — Oren from PayPlus actively selling in the group, talking about wallet/Multipass/loyalty stacking — competitor intelligence.

The shape of the answer is already visible: **merchants have no visibility into payment failures and reconciliation issues, and the workarounds they build (second entity, manual invoicing, switching processors quarterly) are expensive.**
