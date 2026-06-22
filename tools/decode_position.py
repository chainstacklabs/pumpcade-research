"""Derive a UserPosition PDA for (market_id, user) and decode shares, amounts, claimed.

See exactly what one wallet bet on a market and whether it has claimed —
the input to checking a payout against the formula.
Usage: uv run tools/decode_position.py <market_id> <user_pubkey>
"""

import base64
import sys

from solders.pubkey import Pubkey

from _accounts import decode_position
from _rpc import PROGRAM_ID, devnet_url, get_account


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__)
        return 2
    market_id = int(argv[1])
    user = Pubkey.from_string(argv[2])

    market_pda, _ = Pubkey.find_program_address(
        [b"market", market_id.to_bytes(8, "little")], PROGRAM_ID
    )
    position_pda, bump = Pubkey.find_program_address(
        [b"position", bytes(market_pda), bytes(user)], PROGRAM_ID
    )
    print(f"market PDA:       {market_pda}")
    print(f"position PDA:     {position_pda} (bump={bump})")

    acc = get_account(devnet_url(), position_pda)
    if acc is None:
        print("position not found (user has not bet on this market)")
        return 1

    p = decode_position(base64.b64decode(acc["data"][0]))
    print(f"user:             {p['user']}")
    print(f"market:           {p['market']}")
    print(f"yes_shares:       {p['yes_shares']}")
    print(f"no_shares:        {p['no_shares']}")
    print(f"yes_amount:       {p['yes_amount']}")
    print(f"no_amount:        {p['no_amount']}")
    print(f"claimed:          {p['claimed']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
