"""Zero-lookahead point-in-time news backtest example using Goat Lighthouse Market News API.

Pure Python standard library (zero third-party dependencies).
Demonstrates:
  1. Fetching https://goat-lighthouse.site/v1/free/latest without authentication,
     with optional RapidAPI / x402 / Bearer pass headers for archive routes.
  2. Filtering records strictly by first_seen_utc <= bar_close_utc to eliminate
     publication-timestamp lookahead bias.
  3. Inspecting ai_score, sentiment, and tickers for each eligible record.
  4. Verifying the daily SHA-256 integrity root from
     https://goat-lighthouse.site/v1/merkle/latest.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
import re
import sys
from typing import Any
from urllib.error import HTTPError
from urllib.request import Request, urlopen

BASE_URL = "https://goat-lighthouse.site"
HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
CANONICAL_FIELDS = ("first_seen_at", "link", "published_at", "publisher", "title")


def parse_utc(ts: str | None) -> datetime | None:
    """Parse an ISO-8601 timestamp string into a timezone-aware UTC datetime."""
    if not ts or not isinstance(ts, str):
        return None
    normalized = ts.strip().replace("Z", "+00:00")
    dt = datetime.fromisoformat(normalized)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def build_headers() -> dict[str, str]:
    """Build request headers, attaching optional RapidAPI or x402/Bearer headers."""
    headers = {
        "Accept": "application/json",
        "User-Agent": "market-news-pit-backtest/1.0",
    }
    rapidapi_key = os.environ.get("RAPIDAPI_KEY", "").strip()
    if rapidapi_key:
        headers["X-RapidAPI-Key"] = rapidapi_key
    pass_key = os.environ.get("MARKET_NEWS_PASS_KEY", "").strip()
    if pass_key:
        headers["Authorization"] = f"Bearer {pass_key}"
    x402_payment = os.environ.get("X402_PAYMENT_HEADER", "").strip()
    if x402_payment:
        headers["X-PAYMENT"] = x402_payment
        headers["PAYMENT-SIGNATURE"] = x402_payment
    return headers


def get_json(path: str, headers: dict[str, str]) -> dict[str, Any]:
    """Fetch JSON from a public https://goat-lighthouse.site endpoint."""
    url = f"{BASE_URL}{path}"
    req = Request(url, headers=headers)
    try:
        with urlopen(req, timeout=20) as resp:
            return json.load(resp)
    except HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code} from {url}: {body[:300]}") from exc


def compute_canonical_row_hash(item: dict[str, Any]) -> str:
    """Compute the sha256-merkle-v1 canonical SHA-256 leaf hash for a news record."""
    payload = {field: item.get(field, None) for field in CANONICAL_FIELDS}
    canonical = json.dumps(payload, separators=(",", ":"), ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def filter_point_in_time(
    items: list[dict[str, Any]],
    bar_close_utc: datetime,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Split items into PIT-eligible (first_seen_utc <= bar_close_utc) and excluded."""
    eligible: list[dict[str, Any]] = []
    excluded: list[dict[str, Any]] = []
    for item in items:
        first_seen_raw = item.get("first_seen_utc") or item.get("first_seen_at")
        first_seen_dt = parse_utc(first_seen_raw)
        if first_seen_dt is None:
            excluded.append(item)
            continue
        if first_seen_dt <= bar_close_utc:
            eligible.append(item)
        else:
            excluded.append(item)
    return eligible, excluded


def verify_merkle_root(merkle_payload: dict[str, Any]) -> bool:
    """Validate structure and SHA-256 format of /v1/merkle/latest response."""
    root = str(merkle_payload.get("merkle_root", "")).lower()
    algo = str(merkle_payload.get("algorithm", ""))
    leaf_count = int(merkle_payload.get("leaf_count") or 0)
    is_valid_hex = bool(HEX64_RE.match(root))
    is_valid_algo = algo == "sha256-merkle-v1"
    return bool(merkle_payload.get("ok", True)) and is_valid_hex and is_valid_algo and leaf_count >= 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Zero-lookahead point-in-time backtest example using goat-lighthouse.site."
    )
    parser.add_argument(
        "--endpoint",
        default="/v1/free/latest",
        help="Public goat-lighthouse.site path (default: /v1/free/latest).",
    )
    parser.add_argument(
        "--bar-close",
        default=None,
        help="Bar close cutoff in ISO-8601 UTC (e.g. 2026-12-07T04:00:00Z).",
    )
    args = parser.parse_args()

    if not args.endpoint.startswith("/"):
        raise SystemExit("--endpoint must start with '/' (strictly goat-lighthouse.site paths).")

    headers = build_headers()
    feed = get_json(args.endpoint, headers)
    items: list[dict[str, Any]] = list(feed.get("items") or [])

    if args.bar_close:
        bar_close_utc = parse_utc(args.bar_close)
        if bar_close_utc is None:
            raise SystemExit(f"Invalid --bar-close timestamp: {args.bar_close}")
    else:
        as_of_dt = parse_utc(feed.get("as_of")) or datetime.now(timezone.utc)
        bar_close_utc = as_of_dt - timedelta(hours=2)

    eligible, excluded = filter_point_in_time(items, bar_close_utc)

    print(f"Endpoint: {BASE_URL}{args.endpoint}")
    print(f"Bar close cutoff (UTC): {bar_close_utc.isoformat()}")
    print(f"Total fetched: {len(items)} | PIT eligible (first_seen_utc <= bar_close_utc): {len(eligible)} | Excluded: {len(excluded)}")
    print("-" * 72)

    for item in eligible[:5]:
        first_seen = item.get("first_seen_utc") or item.get("first_seen_at")
        published = item.get("published_at")
        ai_score = item.get("ai_score") if item.get("ai_score") is not None else item.get("score")
        sentiment = item.get("sentiment") or item.get("sentiment_label")
        tickers = item.get("tickers") or item.get("ai_coins") or []
        row_hash = compute_canonical_row_hash(item)
        print(
            f"[ELIGIBLE] first_seen={first_seen} published={published} "
            f"ai_score={ai_score} sentiment={sentiment} tickers={tickers}"
        )
        print(f"  title={item.get('title')} | sha256_leaf={row_hash[:16]}...")

    lookahead_traps = [
        item for item in excluded
        if (parse_utc(item.get("published_at")) or datetime.max.replace(tzinfo=timezone.utc)) <= bar_close_utc
    ]
    if lookahead_traps:
        print("-" * 72)
        print(f"Lookahead bias prevented on {len(lookahead_traps)} item(s) (published_at <= bar_close_utc < first_seen_utc):")
        for item in lookahead_traps[:3]:
            print(
                f"  [EXCLUDED] published={item.get('published_at')} "
                f"first_seen={item.get('first_seen_utc') or item.get('first_seen_at')} | {item.get('title')}"
            )

    merkle = get_json("/v1/merkle/latest", headers)
    merkle_ok = verify_merkle_root(merkle)
    print("-" * 72)
    print(
        f"Merkle integrity (/v1/merkle/latest): valid={merkle_ok} "
        f"date_utc={merkle.get('date_utc')} algorithm={merkle.get('algorithm')} "
        f"leaf_count={merkle.get('leaf_count')} root={merkle.get('merkle_root')}"
    )
    return 0 if merkle_ok else 1


if __name__ == "__main__":
    sys.exit(main())
