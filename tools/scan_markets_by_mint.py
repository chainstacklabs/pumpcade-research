"""Scan a range of market_ids, decode mint + resolved + end_time, and group by
mint to find multiple active markets sharing a mint.

Proves the program allows many simultaneous markets on one token — any
"one active market per token" limit lives in the backend/frontend, not on-chain.
Usage: uv run tools/scan_markets_by_mint.py <start_id> <count>
"""

import base64
import sys
import time
from collections import defaultdict

from solders.pubkey import Pubkey

from _accounts import decode_market
from _rpc import PROGRAM_ID, devnet_url, rpc


def main(argv: list[str]) -> int:
    start = int(argv[1])
    count = int(argv[2])
    url = devnet_url()
    now = int(time.time())
    pdas = []
    for mid in range(start, start + count):
        pda, _ = Pubkey.find_program_address([b"market", mid.to_bytes(8, "little")], PROGRAM_ID)
        pdas.append((mid, str(pda)))
    # batch getMultipleAccounts in chunks of 100
    by_mint = defaultdict(list)
    for i in range(0, len(pdas), 100):
        chunk = pdas[i : i + 100]
        res = rpc(url, "getMultipleAccounts", [[p for _, p in chunk], {"encoding": "base64"}])["value"]
        for (mid, _pda), acc in zip(chunk, res):
            if acc is None:
                continue
            m = decode_market(base64.b64decode(acc["data"][0]))
            active = (not m["resolved"]) and (m["end_time"] > now)
            by_mint[str(m["token_mint"])].append((mid, m["end_time"], m["resolved"], active))
    # report mints with >=2 active
    multi_active = {m: v for m, v in by_mint.items() if sum(1 for x in v if x[3]) >= 2}
    print(f"scanned {start}..{start + count - 1}, now={now}")
    print(f"distinct mints: {len(by_mint)}; mints with >=2 ACTIVE markets: {len(multi_active)}")
    for m, v in list(multi_active.items())[:10]:
        act = [x for x in v if x[3]]
        print(f"  mint {m[:12]}.. active_ids={[x[0] for x in act]} (end_times={[x[1] for x in act]})")
    # also report mints shared by >=2 markets total (any state)
    multi_total = {m: v for m, v in by_mint.items() if len(v) >= 2}
    print(f"mints shared by >=2 markets (any state): {len(multi_total)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
