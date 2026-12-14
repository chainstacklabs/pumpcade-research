"""Compare on-chain Factory.market_count against the public cade.market API total_count.

Shows the on-chain market counter and the backend's indexed count measure
different things and never match — so the gap is not a "hidden markets" signal.
Since late 2026 the backend indexes a different program (see docs/frontend.md),
so its count no longer describes this program at all.
Usage: uv run tools/api_probe.py
"""

import base64
import struct
import sys

import httpx
from solders.pubkey import Pubkey

from _rpc import PROGRAM_ID, devnet_url, get_account

# Backend host: api-dev.cade.market until mid-2026 (responses wrapped in {"data": …}),
# cade.market since (bare objects; api-dev no longer resolves). Verified 2026-12-14.
API_URL = "https://cade.market/api/markets/totals"


def main() -> int:
    factory_pda, _ = Pubkey.find_program_address([b"factory"], PROGRAM_ID)
    acc = get_account(devnet_url(), factory_pda)
    if acc is None:
        print("factory not found")
        return 1
    raw = base64.b64decode(acc["data"][0])
    (onchain_count,) = struct.unpack_from("<Q", raw, 8 + 32 + 32)

    r = httpx.get(API_URL, timeout=30)
    r.raise_for_status()
    body = r.json()
    data = body.get("data", body) if isinstance(body, dict) else {}
    api_total = data.get("total_count")

    print(f"on-chain Factory.market_count: {onchain_count}")
    print(f"backend total_count:           {api_total}")
    # The two count different things: market_count is the on-chain Market-PDA counter,
    # while total_count is the backend's own indexed market set. They are not expected
    # to match — the delta is reported for context, not as a "hidden markets" claim.
    if isinstance(api_total, int) and onchain_count:
        print(f"delta (on-chain − backend):    {onchain_count - api_total}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
