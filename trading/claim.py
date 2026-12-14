"""Claim winnings from a resolved Pumpcade market (devnet).

Projects the payout against the verified principal-protected parimutuel
formula, then simulates a claim_winnings instruction. Broadcasts only with
--send. The keypair is never embedded or written — it comes from --keypair or
PUMPCADE_KEYPAIR.

  payout = principal + floor(winning_shares * losing_pool / total_winning_shares)

Usage: uv run trading/claim.py <market_id> [--keypair PATH] [--send]
"""

from __future__ import annotations

import argparse
import sys

import _chain as c


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Claim winnings from a resolved Pumpcade market.")
    ap.add_argument("market_id", type=int, help="market id (u64)")
    ap.add_argument("--keypair", help="Solana CLI keypair JSON (else PUMPCADE_KEYPAIR)")
    ap.add_argument("--send", action="store_true", help="broadcast (default: simulate only)")
    args = ap.parse_args(argv[1:])

    url = c.rpc_url()

    market = c.fetch_market(url, args.market_id)
    if market is None:
        print(f"market {args.market_id} not found")
        return 1

    if not market["resolved"]:
        print("market not resolved yet (program error 6008 MarketNotResolved)")
        return 1

    winning_side = market["winning_side"]  # True=YES, False=NO

    payer = c.load_keypair(args.keypair)
    user = payer.pubkey()

    pos = c.fetch_position(url, market["pda"], user)
    if pos is None:
        print("no position for this wallet on this market")
        return 1

    if pos["claimed"]:
        print("already claimed (error 6009 AlreadyClaimed)")
        return 1

    # Pick the winning-side inputs to the payout formula.
    if winning_side:
        winning_shares = pos["yes_shares"]
        principal = pos["yes_amount"]
        losing_pool = market["no_pool"]
        total_winning_shares = market["yes_shares_total"]
        side = "YES"
    else:
        winning_shares = pos["no_shares"]
        principal = pos["no_amount"]
        losing_pool = market["yes_pool"]
        total_winning_shares = market["no_shares_total"]
        side = "NO"

    if winning_shares == 0:
        print("no winning position on this market (error 6010 NoWinningPosition)")
        return 1

    profit = (winning_shares * losing_pool) // total_winning_shares if total_winning_shares else 0
    payout = principal + profit

    decimals = c.rpc(url, "getTokenSupply", [str(market["token_mint"])])["value"]["decimals"]
    scale = 10**decimals

    def ui(x: int) -> str:
        return f"{x / scale:.{decimals}f}"

    print(f"market {args.market_id}: resolved, winner = {side}")
    print(f"wallet:           {user}")
    print(f"winning shares:   {winning_shares}")
    print(f"principal:        {principal} ({ui(principal)})")
    print(f"profit:           {profit} ({ui(profit)})")
    print(f"projected payout: {payout} ({ui(payout)})  [raw units, mint decimals={decimals}]")

    ix = c.ix_claim_winnings(market, user)
    result = c.submit(url, payer, [ix], do_send=args.send)

    if result["mode"] == "simulate":
        sim = result["simulation"]
        logs = sim.get("logs") or []
        print(f"\nsimulation err:   {sim.get('err')}")
        print(f"units consumed:   {sim.get('unitsConsumed')}")
        print("last logs:")
        for line in logs[-12:]:
            print(f"  {line}")
        print("\nlooks right? re-run with --send to broadcast.")
        return 0

    sig = result["signature"]
    print(f"\nsignature:        {sig}")
    print(f"explorer:         https://solscan.io/tx/{sig}?cluster=devnet")
    print(f"status:           {result['status']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
