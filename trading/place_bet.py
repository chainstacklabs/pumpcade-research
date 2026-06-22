"""Place a YES/NO bet on a Pumpcade market (devnet).

Simulates by default (dry-run) so you can see the program's verdict and logs
before risking anything; only broadcasts when you pass --send. Amount is in UI
token units and converted to base units via the mint's decimals, or pass
--amount-raw to skip the conversion.

Usage: uv run trading/place_bet.py <market_id> <yes|no> --amount <ui_float> [--keypair PATH] [--send]
"""

import argparse
import sys
import time

import _chain as c


def _implied_yes_prob(yes_pool: int, no_pool: int) -> float | None:
    total = yes_pool + no_pool
    return yes_pool / total if total > 0 else None


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(
        prog="place_bet.py",
        description="Place a YES/NO bet on a Pumpcade market (devnet).",
    )
    p.add_argument("market_id", type=int, help="on-chain market id")
    p.add_argument("side", choices=["yes", "no"], help="which side to back")
    amt = p.add_mutually_exclusive_group(required=True)
    amt.add_argument("--amount", type=float, help="bet size in UI token units (e.g. 1.5)")
    amt.add_argument("--amount-raw", type=int, help="bet size in raw base units (skips decimals lookup)")
    p.add_argument("--keypair", help="Solana CLI keypair JSON (else PUMPCADE_KEYPAIR env)")
    p.add_argument("--send", action="store_true", help="broadcast for real (default: simulate)")
    args = p.parse_args(argv[1:])

    url = c.rpc_url()
    bet_yes = args.side == "yes"

    market = c.fetch_market(url, args.market_id)
    if market is None:
        print(f"market {args.market_id} not found on devnet")
        return 1

    if market["resolved"]:
        print(f"market {args.market_id} is already resolved (winning_side={market['winning_side']}); refusing to bet")
        return 1

    now = int(time.time())
    secs_left = market["end_time"] - now
    if secs_left <= 0:
        print(f"warning: round looks ended ({-secs_left}s ago); program will likely reject (6004 MarketEnded)")

    # Resolve amount: raw passthrough or convert from UI units via mint decimals.
    if args.amount_raw is not None:
        amount_raw = args.amount_raw
        amount_ui: float | None = None
    else:
        decimals = c.rpc(url, "getTokenSupply", [str(market["token_mint"])])["value"]["decimals"]
        amount_ui = args.amount
        amount_raw = int(round(args.amount * (10 ** decimals)))
    if amount_raw <= 0:
        print(f"amount must be positive (got {amount_raw} raw)")
        return 1

    yes_pool, no_pool = market["yes_pool"], market["no_pool"]
    prob = _implied_yes_prob(yes_pool, no_pool)
    ui_str = f"{amount_ui} ui / " if amount_ui is not None else ""

    print(f"market_id:    {market['market_id']}")
    print(f"description:  {market['description']!r}")
    print(f"side:         {args.side.upper()}")
    print(f"amount:       {ui_str}{amount_raw} raw")
    print(f"pools:        yes={yes_pool} no={no_pool}")
    print(f"implied P(YES): {prob:.4f}" if prob is not None else "implied P(YES): n/a (empty pools)")
    print(f"time left:    {secs_left}s")

    factory = c.fetch_factory(url)
    payer = c.load_keypair(args.keypair)
    user = payer.pubkey()
    print(f"better:       {user}")

    ix = c.ix_place_bet(market, factory, user, amount_raw, bet_yes)
    result = c.submit(url, payer, [ix], do_send=args.send)

    if result["mode"] == "simulate":
        sim = result["simulation"]
        print("\n--- SIMULATE (dry-run) ---")
        print(f"err:           {sim['err']}")
        print(f"unitsConsumed: {sim.get('unitsConsumed')}")
        logs = sim.get("logs") or []
        print("logs (last 12):")
        for line in logs[-12:]:
            print(f"  {line}")
        if sim["err"] is None:
            print("\nlooks good. re-run with --send to broadcast.")
        else:
            print("\nsimulation failed (see err/logs above); not broadcasting.")
        return 0

    sig = result["signature"]
    print("\n--- SENT ---")
    print(f"signature: {sig}")
    print(f"solscan:   https://solscan.io/tx/{sig}?cluster=devnet")
    status = result["status"]
    if status is None:
        print("status:    unconfirmed within timeout (check solscan)")
    else:
        print(f"status:    {status.get('confirmationStatus')} (err={status.get('err')})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
