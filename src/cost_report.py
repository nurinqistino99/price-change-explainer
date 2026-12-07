"""Cost per question from logs/run_log.jsonl.
Usage: python src\\cost_report.py [questions_per_month]   (default 200)"""
import json
import os
import sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG = os.path.join(ROOT, "logs", "run_log.jsonl")

# USD per 1M tokens (input, output). Output includes reasoning tokens.
PRICES = {
    "gpt-6-luna": (0.10, 0.50),             # https://developers.openai.com/api/docs/pricing
    "gemini-3.5-flash-lite": (0.30, 2.50),  # https://ai.google.dev/pricing
}

per_month = int(sys.argv[1]) if len(sys.argv) > 1 else 200
calls = defaultdict(list)
for line in open(LOG, encoding="utf-8"):
    e = json.loads(line)
    t = e.get("tokens") or {}
    if e.get("model") in PRICES and t.get("prompt_tokens"):
        calls[e["model"]].append((t["prompt_tokens"], t.get("completion_tokens", 0), e.get("seconds", 0)))

print(f"| Model | Calls | Avg tokens in | Avg tokens out | Avg s | USD/question | USD/month ({per_month}) |")
print("|---|---:|---:|---:|---:|---:|---:|")
for model, rows in calls.items():
    n = len(rows)
    tin = sum(r[0] for r in rows) / n
    tout = sum(r[1] for r in rows) / n
    secs = sum(r[2] for r in rows) / n
    pin, pout = PRICES[model]
    q = tin * pin / 1e6 + tout * pout / 1e6
    print(f"| {model} | {n} | {tin:,.0f} | {tout:,.0f} | {secs:.1f} | {q:.5f} | {q * per_month:.3f} |")