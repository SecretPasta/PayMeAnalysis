"""
Stage B: take all raw tags from Stage A and synthesize a clean taxonomy.

Run AFTER run_stage_a.py finished.
    python run_stage_b.py --project my-gcp-project
    python run_stage_b.py --project my-gcp-project --model pro
"""
import argparse
import json
import time
from collections import Counter
from pathlib import Path
from pydantic import BaseModel

import google.auth
import google.auth.exceptions
from google import genai
from google.genai import types
from google.api_core import exceptions as gapi_exceptions

ROOT = Path(__file__).parent
SYSTEM = (ROOT / "stage_b_system.txt").read_text(encoding="utf-8")
IN_PATH = ROOT / "tags.jsonl"
OUT_PATH = ROOT / "taxonomy.json"

MODELS = {
    "flash": "gemini-2.5-flash",
    "pro":   "gemini-2.5-pro",
}


class Theme(BaseModel):
    theme_id: str
    theme_name_en: str
    theme_name_he: str
    description: str
    absorbs_tags: list[str]
    payme_relevance: int


class StageBOutput(BaseModel):
    themes: list[Theme]
    notes: str


def check_adc() -> None:
    try:
        google.auth.default()
    except google.auth.exceptions.DefaultCredentialsError as e:
        raise SystemExit(
            f"ADC not configured: {e}\n\n"
            "Run once in your terminal:\n"
            "  gcloud auth application-default login"
        )


def main() -> None:
    check_adc()

    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True, help="GCP project ID")
    ap.add_argument("--location", default="us-central1", help="Vertex AI region")
    ap.add_argument("--model", default="flash", choices=list(MODELS))
    args = ap.parse_args()
    model = MODELS[args.model]

    counts: Counter[str] = Counter()
    total_threads = 0
    for line in IN_PATH.open(encoding="utf-8"):
        rec = json.loads(line)
        if "_error" in rec:
            continue
        total_threads += 1
        for t in rec.get("topics", []):
            counts[t] += 1

    tag_list = "\n".join(f"  {c:>4}  {t}" for t, c in counts.most_common())
    user_msg = (
        f"Total threads analyzed: {total_threads}\n"
        f"Total unique raw tags: {len(counts)}\n"
        f"\nRAW TAGS (count  tag):\n{tag_list}\n"
        f"\nNow produce the taxonomy JSON."
    )

    client = genai.Client(vertexai=True, project=args.project, location=args.location)
    resp = None

    for attempt in range(3):
        try:
            resp = client.models.generate_content(
                model=model,
                contents=user_msg,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM,
                    response_mime_type="application/json",
                    response_schema=StageBOutput,
                ),
            )
            break
        except (
            gapi_exceptions.ResourceExhausted,
            gapi_exceptions.ServiceUnavailable,
            gapi_exceptions.InternalServerError,
        ) as e:
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)

    data = json.loads(resp.text)
    OUT_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {OUT_PATH} with {len(data['themes'])} themes")

    usage = resp.usage_metadata
    if usage:
        prompt_tok = usage.prompt_token_count or 0
        output_tok = usage.candidates_token_count or 0
        print(f"Tokens — prompt: {prompt_tok:,}  output: {output_tok:,}  total: {prompt_tok + output_tok:,}")

    print()
    for theme in data["themes"]:
        n_tags = len(theme.get("absorbs_tags", []))
        print(f"  [{theme['payme_relevance']}] {theme['theme_name_en']:35} ({n_tags} raw tags)")


if __name__ == "__main__":
    main()
