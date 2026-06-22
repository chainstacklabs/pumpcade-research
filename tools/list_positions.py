"""Enumerate UserPosition accounts for a market PDA and report shares/amount ratios.

Reproduces time-weighted shares (early bets get ≈1.0 shares per token, late
bets ≈0.2) — handler behavior you can't see in the IDL, only across real positions.
Usage: uv run tools/list_positions.py <market_pda>
"""

import base64
import sys

from _accounts import decode_position
from _rpc import PROGRAM_ID, devnet_url, rpc

# UserPosition is disc(8) + user(32) + market(32) + 4×u64 + claimed(1) + bump(1)
# = 106 bytes; filter by that size and memcmp the market pubkey at offset 40.
POSITION_SIZE = 106


def main(argv: list[str]) -> int:
    market_pda = argv[1]
    url = devnet_url()
    res = rpc(
        url,
        "getProgramAccounts",
        [
            str(PROGRAM_ID),
            {
                "encoding": "base64",
                "filters": [
                    {"dataSize": POSITION_SIZE},
                    {"memcmp": {"offset": 40, "bytes": market_pda}},
                ],
            },
        ],
    )
    print(f"market {market_pda}: {len(res)} positions")
    ratios = []
    for a in res:
        p = decode_position(base64.b64decode(a["account"]["data"][0]))
        for side, sh, am in (
            ("YES", p["yes_shares"], p["yes_amount"]),
            ("NO", p["no_shares"], p["no_amount"]),
        ):
            if am > 0:
                ratios.append((sh / am, side, sh, am))
    ratios.sort()
    if not ratios:
        print("no positions with amount>0")
        return 0
    print(f"ratio samples (shares/amount): n={len(ratios)}")
    print(f"  min={ratios[0][0]:.4f}  max={ratios[-1][0]:.4f}")
    above1 = [r for r in ratios if r[0] > 1.0001]
    print(f"  count ratio>1.0: {len(above1)}")
    for q in (0, len(ratios) // 4, len(ratios) // 2, 3 * len(ratios) // 4, len(ratios) - 1):
        r = ratios[q]
        pct = int(q / max(1, len(ratios) - 1) * 100)
        print(f"    p{pct:>3}: {r[0]:.4f} ({r[1]} {r[2]}/{r[3]})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
