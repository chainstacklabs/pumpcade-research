"""Derive the Factory PDA and decode authority, treasury, market_count, and fee bps.

The Factory is the protocol's global config in one account — who controls
it, where fees go, and the fee rates. One read shows the trust setup and money split.
Usage: uv run tools/read_factory.py
"""

import base64
import sys

from solders.pubkey import Pubkey

from _accounts import decode_factory
from _rpc import PROGRAM_ID, devnet_url, get_account


def main() -> int:
    factory_pda, bump = Pubkey.find_program_address([b"factory"], PROGRAM_ID)
    print(f"factory PDA:      {factory_pda} (bump={bump})")

    acc = get_account(devnet_url(), factory_pda)
    if acc is None:
        print("factory account not found")
        return 1

    f = decode_factory(base64.b64decode(acc["data"][0]))
    total_bps = f["protocol_fee_bps"] + f["creator_fee_bps"] + f["streamer_fee_bps"]

    print(f"authority:        {f['authority']}")
    print(f"treasury:         {f['treasury']}")
    print(f"market_count:     {f['market_count']}")
    print(f"protocol_fee_bps: {f['protocol_fee_bps']}")
    print(f"creator_fee_bps:  {f['creator_fee_bps']}")
    print(f"streamer_fee_bps: {f['streamer_fee_bps']}")
    print(f"total fees (bps): {total_bps}")
    print(f"stored bump:      {f['bump']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
