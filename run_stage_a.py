"""
Stage A runner: tag every thread with Gemini via Vertex AI.

Setup (one-time):
    gcloud auth application-default login

Usage:
    python run_stage_a.py --project my-gcp-project
    python run_stage_a.py --project my-gcp-project --sample
    python run_stage_a.py --project my-gcp-project --limit 200
    python run_stage_a.py --project my-gcp-project --model pro

Resumable: skips threads already in tags.jsonl.
Concurrent: 10 parallel requests by default.
"""
import json
import asyncio
import argparse
from pathlib import Path
from typing import Literal
from pydantic import BaseModel

import google.auth
import google.auth.exceptions
from google import genai
from google.genai import types
from google.api_core import exceptions as gapi_exceptions

ROOT = Path(__file__).parent
SYSTEM = (ROOT / "stage_a_system.txt").read_text(encoding="utf-8")

MODELS = {
    "flash": "gemini-2.5-flash",
    "pro":   "gemini-2.5-pro",
}


class StageAOutput(BaseModel):
    thread_id: str
    summary_he: str
    summary_en: str
    topics: list[str]
    intent: Literal[
        "question", "recommendation_request", "complaint",
        "sharing_experience", "offering_service", "discussion",
        "social_chitchat", "off_topic"
    ]
    is_pain_point: bool
    is_unmet_need: bool
    providers_mentioned: list[str]
    money_flow_touched: bool
    payme_adjacency: int
    payme_adjacency_reason: str
    opportunity_snippet: str


def check_adc() -> None:
    try:
        google.auth.default()
    except google.auth.exceptions.DefaultCredentialsError as e:
        raise SystemExit(
            f"ADC not configured: {e}\n\n"
            "Run once in your terminal:\n"
            "  gcloud auth application-default login"
        )


def thread_to_user_message(thread: dict) -> str:
    lines = [
        f"thread_id: {thread['thread_id']}",
        f"n_messages: {thread['n_messages']}",
        f"start: {thread['start_ts']}",
        "",
        "MESSAGES:",
    ]
    for m in thread["messages"]:
        body = m["body"][:1500]
        lines.append(f"[{m['sender'][:25]}] {body}")
    lines.append("")
    lines.append("Return the JSON object now.")
    return "\n".join(lines)


async def tag_thread(client: genai.Client, model: str, thread: dict, sem: asyncio.Semaphore) -> dict:
    async with sem:
        user_msg = thread_to_user_message(thread)
        for attempt in range(3):
            try:
                resp = await client.aio.models.generate_content(
                    model=model,
                    contents=user_msg,
                    config=types.GenerateContentConfig(
                        system_instruction=SYSTEM,
                        response_mime_type="application/json",
                        response_schema=StageAOutput,
                    ),
                )
                data = json.loads(resp.text)
                data["_thread_id"] = thread["thread_id"]
                usage = resp.usage_metadata
                data["_usage"] = {
                    "prompt_tokens": (usage.prompt_token_count or 0) if usage else 0,
                    "output_tokens": (usage.candidates_token_count or 0) if usage else 0,
                }
                return data
            except (
                gapi_exceptions.ResourceExhausted,
                gapi_exceptions.ServiceUnavailable,
                gapi_exceptions.InternalServerError,
            ) as e:
                if attempt == 2:
                    return {"_thread_id": thread["thread_id"], "_error": str(e)}
                await asyncio.sleep(2 ** attempt)
            except Exception as e:
                return {"_thread_id": thread["thread_id"], "_error": str(e)}


async def main() -> None:
    check_adc()

    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True, help="GCP project ID")
    ap.add_argument("--location", default="us-central1", help="Vertex AI region")
    ap.add_argument("--sample", action="store_true")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--model", default="flash", choices=list(MODELS))
    ap.add_argument("--concurrency", type=int, default=10)
    args = ap.parse_args()

    in_path  = ROOT / ("threads_sample.jsonl" if args.sample else "threads.jsonl")
    out_path = ROOT / ("tags_sample.jsonl"    if args.sample else "tags.jsonl")

    threads = [json.loads(l) for l in in_path.open(encoding="utf-8")]
    if args.limit:
        threads = threads[:args.limit]

    done: set[str] = set()
    if out_path.exists():
        for line in out_path.open(encoding="utf-8"):
            try:
                d = json.loads(line)
                if "_error" not in d:
                    done.add(d.get("_thread_id"))
            except json.JSONDecodeError:
                pass
    todo = [t for t in threads if t["thread_id"] not in done]
    print(f"Total: {len(threads)} | Done: {len(done)} | Todo: {len(todo)}", flush=True)

    if not todo:
        print("Nothing to do.")
        return

    client = genai.Client(vertexai=True, project=args.project, location=args.location)
    model = MODELS[args.model]
    sem = asyncio.Semaphore(args.concurrency)
    tasks = [tag_thread(client, model, t, sem) for t in todo]

    n_done = 0
    n_err = 0
    total_prompt_tokens = 0
    total_output_tokens = 0

    with out_path.open("a", encoding="utf-8") as out:
        for fut in asyncio.as_completed(tasks):
            res = await fut
            usage = res.pop("_usage", {})
            out.write(json.dumps(res, ensure_ascii=False) + "\n")
            out.flush()
            n_done += 1
            if "_error" in res:
                n_err += 1
            else:
                total_prompt_tokens += usage.get("prompt_tokens", 0)
                total_output_tokens += usage.get("output_tokens", 0)
            if n_done % 50 == 0:
                print(f"  ... {n_done}/{len(todo)} ({n_err} errors)", flush=True)

    print(f"Done. Wrote {n_done} records ({n_err} errors) to {out_path}")
    print(
        f"Tokens — prompt: {total_prompt_tokens:,}  "
        f"output: {total_output_tokens:,}  "
        f"total: {total_prompt_tokens + total_output_tokens:,}"
    )


if __name__ == "__main__":
    asyncio.run(main())
