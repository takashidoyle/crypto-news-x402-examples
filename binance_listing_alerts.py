import os
import time
import requests

RAPIDAPI_HOST = "market-news-ai-sentiment-api1.p.rapidapi.com"
RAPIDAPI_KEY = os.environ["RAPIDAPI_KEY"]
ENDPOINT = os.environ.get("MARKET_NEWS_ENDPOINT", "/v1/free/latest")  # /v1/news/latest for real-time Pro/Ultra
POLL_SECONDS = int(os.environ.get("POLL_SECONDS", "60"))
SEEN = set()

def is_listing_alert(item: dict) -> bool:
    publisher = (item.get("publisher") or "").strip().lower()
    tags = [str(t).lower() for t in (item.get("tags") or [])]
    title = (item.get("title") or "").lower()
    has_tag = any("listing" in t or "delist" in t for t in tags)
    return publisher == "binance" or has_tag or "listing" in title or "delist" in title

while True:
    resp = requests.get(
        f"https://{RAPIDAPI_HOST}{ENDPOINT}",
        headers={"x-rapidapi-host": RAPIDAPI_HOST, "x-rapidapi-key": RAPIDAPI_KEY},
        params={"limit": 50},
        timeout=15,
    )
    resp.raise_for_status()
    for item in resp.json().get("items", []):
        key = item.get("row_hash") or item.get("url") or (item.get("first_seen_at"), item.get("title"))
        if key in SEEN or not is_listing_alert(item):
            continue
        SEEN.add(key)
        print(
            f"[{item.get('first_seen_at')}] {item.get('publisher')} | "
            f"score={item.get('ai_score')} ({item.get('sentiment_label')}) | {item.get('title')}"
        )
    time.sleep(POLL_SECONDS)
