"""Preview live AI-scored headlines, SHA-256 PIT Merkle root, and x402 quote, or pay once on Base."""
import asyncio
import json
import os
import sys
from urllib.error import HTTPError
from urllib.request import Request, urlopen

BASE = "https://goat-lighthouse.site"
URL = f"{BASE}/v1/crypto-news?limit=1"
HEADERS = {"User-Agent": "market-news-x402-example/1.1"}


def _get_json(path: str) -> dict:
    with urlopen(Request(f"{BASE}{path}", headers=HEADERS), timeout=15) as response:
        return json.load(response)


def inspect_quote():
    """Read free AI-scored headlines, live Merkle root, coins catalogue, and unpaid x402 quote."""
    free = _get_json("/v1/free/latest")
    print(f"Live AI-scored preview (as_of={free.get('as_of')}, showing 3/{free.get('count', 0)}):")
    for item in (free.get("items") or [])[:3]:
        print(
            f"  [{item.get('score')} {item.get('sentiment')}] {item.get('title')} "
            f"({item.get('publisher')}) -- {item.get('reason')}"
        )

    merkle = _get_json("/v1/merkle/latest")
    print(
        f"PIT Merkle proof: leaves={merkle.get('leaf_count')} "
        f"root={str(merkle.get('merkle_root', ''))[:24]}... (verify: verify_pit_merkle.py)"
    )

    coins = _get_json("/v1/coins")
    print("Coins:", json.dumps(coins))

    try:
        with urlopen(Request(URL, headers=HEADERS), timeout=15) as response:
            raise RuntimeError(f"Expected 402, received {response.status}")
    except HTTPError as error:
        if error.code != 402:
            raise
        print("Quote status:", error.code)
        print("Quote:", error.read().decode())
        print("Next: EVM_PRIVATE_KEY=0x... python3 example.py --pay  |  python3 example.py --stream  |  rapidapi_quickstart.py")


def preview_stream():
    """Read the first 3 Server-Sent Events from the free SSE preview stream."""
    req = Request(f"{BASE}/v1/stream?tier=free", headers={**HEADERS, "Accept": "text/event-stream"})
    events = 0
    with urlopen(req, timeout=20) as response:
        for raw in response:
            line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
            if line:
                print(line)
            if line.startswith("data:"):
                events += 1
                if events >= 3:
                    break


async def pay():
    """Pay once with the explicitly supplied Base wallet."""
    from eth_account import Account
    from x402 import x402Client
    from x402.http.clients import x402HttpxClient
    from x402.mechanisms.evm import EthAccountSigner
    from x402.mechanisms.evm.exact.register import register_exact_evm_client

    client = x402Client()
    register_exact_evm_client(client, EthAccountSigner(Account.from_key(os.environ["EVM_PRIVATE_KEY"])), networks="eip155:8453")
    async with x402HttpxClient(client, timeout=30.0) as http:
        response = await http.get(URL, headers=HEADERS)
        response.raise_for_status()
        print(json.dumps(response.json(), indent=2))


if __name__ == "__main__":
    args = sys.argv[1:]
    if args == ["--stream"]:
        preview_stream()
    elif args == ["--pay"]:
        inspect_quote()
        asyncio.run(pay())
    elif not args:
        inspect_quote()
    else:
        raise SystemExit("Usage: python3 example.py [--pay | --stream]")
