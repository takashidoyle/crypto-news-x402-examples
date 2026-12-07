#!/usr/bin/env python3
"""Zero-dependency Python 3 recipe for Goat Lighthouse / news402:
1. Free delayed AI-scored sample & latest Point-in-Time (PIT) Merkle root
2. Cryptographic PIT (`first_seen_utc`) Merkle inclusion verification (`GET /v1/verify`)
3. Real-time Exchange Listing Catalysts (`GET /v1/catalysts/listings`) via x402 USDC or RapidAPI
4. Low-latency Server-Sent Events push streaming (`GET /v1/stream`)
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request

BASE_URL = "https://goat-lighthouse.site"
RAPIDAPI_HOST = "market-news-ai-sentiment-api1.p.rapidapi.com"


def http_get_json(url: str, headers: dict[str, str] | None = None, timeout: float = 10.0) -> tuple[int, dict]:
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "news402-examples/1.0", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        try:
            return exc.code, json.loads(body)
        except json.JSONDecodeError:
            return exc.code, {"raw": body}


def demo_free_sample_and_pit_merkle() -> None:
    status, sample = http_get_json(f"{BASE_URL}/v1/sample")
    rows = sample.get("items") or sample.get("articles") or sample.get("data") or []
    print(f"[/v1/sample] HTTP {status} | rows={len(rows)}")

    m_status, merkle = http_get_json(f"{BASE_URL}/v1/merkle/latest")
    print(f"[/v1/merkle/latest] HTTP {m_status} | merkle_root={merkle.get('merkle_root') or merkle.get('root')}")

    if rows and isinstance(rows[0], dict):
        item_id = rows[0].get("id") or rows[0].get("article_id")
        if item_id:
            q = urllib.parse.urlencode({"id": str(item_id)})
            v_status, proof = http_get_json(f"{BASE_URL}/v1/verify?{q}")
            print(f"[/v1/verify?{q}] HTTP {v_status} | verified={proof.get('verified', proof.get('ok'))}")


def demo_exchange_listing_catalysts() -> None:
    rapid_key = os.environ.get("RAPIDAPI_KEY", "").strip()
    if rapid_key:
        url = f"https://{RAPIDAPI_HOST}/v1/catalysts/listings?limit=5"
        headers = {"X-RapidAPI-Key": rapid_key, "X-RapidAPI-Host": RAPIDAPI_HOST}
        status, payload = http_get_json(url, headers=headers)
        print(f"[RapidAPI /v1/catalysts/listings] HTTP {status} | keys={list(payload.keys())[:6]}")
        return

    # Direct x402 Base / Solana USDC endpoint (returns HTTP 402 payment spec when called unsigned)
    status, payload = http_get_json(f"{BASE_URL}/v1/catalysts/listings?limit=5")
    print(f"[x402 /v1/catalysts/listings] HTTP {status} (402 returns exact Base/Solana USDC EIP-3009 spec)")
    accepts = payload.get("accepts") or []
    if accepts and isinstance(accepts[0], dict):
        first = accepts[0]
        print(f"  network={first.get('network')} maxAmountRequired={first.get('maxAmountRequired')} payTo={first.get('payTo')}")


def stream_breaking_sse(max_events: int = 3) -> None:
    """Consume `GET /v1/stream` push SSE when authorized with an X-PAYMENT header or RapidAPI key."""
    rapid_key = os.environ.get("RAPIDAPI_KEY", "").strip()
    headers = {"Accept": "text/event-stream", "User-Agent": "news402-sse-client/1.0"}
    url = f"{BASE_URL}/v1/stream"
    if rapid_key:
        url = f"https://{RAPIDAPI_HOST}/v1/stream"
        headers.update({"X-RapidAPI-Key": rapid_key, "X-RapidAPI-Host": RAPIDAPI_HOST})

    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=15.0) as resp:
            seen = 0
            for raw_line in resp:
                line = raw_line.decode("utf-8", errors="replace").rstrip("\r\n")
                if line.startswith("data:"):
                    print("[SSE]", line[5:].strip()[:160])
                    seen += 1
                    if seen >= max_events:
                        break
    except urllib.error.HTTPError as exc:
        print(f"[/v1/stream] HTTP {exc.code} (attach x402 X-PAYMENT or set RAPIDAPI_KEY to open live SSE stream)")


if __name__ == "__main__":
    demo_free_sample_and_pit_merkle()
    demo_exchange_listing_catalysts()
    stream_breaking_sse()
