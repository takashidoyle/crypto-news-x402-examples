import os
import requests

RAPIDAPI_HOST = "market-news-ai-sentiment-api1.p.rapidapi.com"
RAPIDAPI_KEY = os.environ["RAPIDAPI_KEY"]
ENDPOINT = os.environ.get("MARKET_NEWS_ENDPOINT", "/v1/free/latest")  # /v1/news/latest for Pro/Ultra

resp = requests.get(
    f"https://{RAPIDAPI_HOST}{ENDPOINT}",
    headers={
        "x-rapidapi-host": RAPIDAPI_HOST,
        "x-rapidapi-key": RAPIDAPI_KEY,
    },
    params={"limit": 10},
    timeout=15,
)
resp.raise_for_status()

for item in resp.json().get("items", []):
    print(
        f"[{item.get('first_seen_at')}] "
        f"score={item.get('ai_score')} "
        f"({item.get('sentiment_label')}) | "
        f"{item.get('title')}"
    )
