"""Derive a Market PDA from a market_id and decode pools, shares, and resolution state.

Inspect any single market end to end — its mint, pools, the roles behind it,
and how it resolved. The primary lens on individual market state.
Usage: uv run tools/decode_market.py <market_id>
"""

import base64
import sys

from solders.pubkey import Pubkey

from _accounts import decode_market
from _rpc import PROGRAM_ID, devnet_url, get_account


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    market_id = int(argv[1])
    seeds = [b"market", market_id.to_bytes(8, "little")]
    market_pda, bump = Pubkey.find_program_address(seeds, PROGRAM_ID)
    print(f"market_id:        {market_id}")
    print(f"market PDA:       {market_pda} (bump={bump})")

    acc = get_account(devnet_url(), market_pda)
    if acc is None:
        print("market not found on devnet")
        return 1

    m = decode_market(base64.b64decode(acc["data"][0]))
    print(f"on-chain id:      {m['market_id']}")
    print(f"authority:        {m['authority']}")
    print(f"creator:          {m['creator']}")
    print(f"streamer:         {m['streamer']}")
    print(f"token_mint:       {m['token_mint']}")
    print(f"token_vault:      {m['token_vault']}")
    print(f"description:      {m['description']!r}")
    print(f"creation_time:    {m['creation_time']}")
    print(f"end_time:         {m['end_time']}")
    print(f"yes_pool:         {m['yes_pool']}")
    print(f"no_pool:          {m['no_pool']}")
    print(f"yes_shares_total: {m['yes_shares_total']}")
    print(f"no_shares_total:  {m['no_shares_total']}")
    print(f"total_pool:       {m['total_pool']}")
    print(f"total_claimed:    {m['total_claimed']}")
    print(f"resolved:         {m['resolved']}")
    print(f"winning_side:     {m['winning_side']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
