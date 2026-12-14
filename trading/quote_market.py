"""Quote a Pumpcade market: odds, time left, and a projected payout for a bet.

Read-only analytics. Fetches a market's pools/shares and the Factory fee bps,
prints implied probabilities and the empirically-estimated per-side share
multiplier, then (optionally) projects payout/ROI for a hypothetical bet using
the principal-protected parimutuel formula from docs/protocol.md.

The bet projection is an ESTIMATE: the exact per-bet curve is known (see
reverse-engineering/), but this script estimates the multiplier from the side's
aggregate shares/pool ratio, and the losing pool is a live snapshot that grows
as others bet before resolution.

No keypair, no writes, no broadcast.
Usage: uv run trading/quote_market.py <market_id> [--amount <ui_float>] [--side yes|no]
"""

from __future__ import annotations

import argparse
import sys
import time

import _chain as c


def _decimals(url: str, mint) -> int:
    return c.rpc(url, "getTokenSupply", [str(mint)])["value"]["decimals"]


def _ui(raw: int, decimals: int) -> float:
    return raw / (10**decimals)


def _fmt_dur(secs: int) -> str:
    if secs <= 0:
        return f"{secs}s (ended)"
    d, rem = divmod(secs, 86400)
    h, rem = divmod(rem, 3600)
    m, s = divmod(rem, 60)
    parts = [f"{d}d", f"{h}h", f"{m}m", f"{s}s"]
    return f"{secs}s ({' '.join(parts)})"


def _multiplier(side_shares: int, side_pool: int) -> tuple[float, bool]:
    """Back the current share multiplier out of a side's shares/pool ratio.

    Returns (mult, fell_back). Clamped to [0.2, 1.0] per the observed curve;
    falls back to 1.0 when the side's pool is empty (no data to estimate from).
    """
    if side_pool <= 0:
        return 1.0, True
    return min(1.0, max(0.2, side_shares / side_pool)), False


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(
        prog="quote_market.py", description="Quote a Pumpcade market (read-only)."
    )
    p.add_argument("market_id", type=int)
    p.add_argument("--amount", type=float, help="hypothetical bet size (UI tokens)")
    p.add_argument("--side", choices=("yes", "no"), help="side to bet")
    args = p.parse_args(argv[1:])

    url = c.rpc_url()
    market = c.fetch_market(url, args.market_id)
    if market is None:
        print(f"market {args.market_id} not found on-chain")
        return 1

    decimals = _decimals(url, market["token_mint"])
    factory = c.fetch_factory(url)
    fee_bps = (
        factory["protocol_fee_bps"]
        + factory["creator_fee_bps"]
        + factory["streamer_fee_bps"]
    )
    fee = fee_bps / 10_000

    yes_pool = market["yes_pool"]
    no_pool = market["no_pool"]
    total = yes_pool + no_pool
    yes_mult, yes_fb = _multiplier(market["yes_shares_total"], yes_pool)
    no_mult, no_fb = _multiplier(market["no_shares_total"], no_pool)
    remaining = market["end_time"] - int(time.time())

    # --- market quote (always printed) ---------------------------------------
    print(f"market_id:        {market['market_id']}")
    print(f"pda:              {market['pda']}")
    print(f"description:      {market['description']!r}")
    print(f"resolved:         {market['resolved']}")
    print(f"winning_side:     {market['winning_side']}")
    print(f"time remaining:   {_fmt_dur(remaining)}")
    print(f"fee:              {fee_bps} bps ({fee:.2%}) taken upfront")
    print(f"yes_pool:         {_ui(yes_pool, decimals):.6f}")
    print(f"no_pool:          {_ui(no_pool, decimals):.6f}")
    if total > 0:
        print(f"implied YES:      {yes_pool / total:.2%}")
        print(f"implied NO:       {no_pool / total:.2%}")
    else:
        print("implied YES/NO:   n/a (both pools empty)")
    print(f"yes share mult:   {yes_mult:.4f}x{' (fallback, empty pool)' if yes_fb else ''}")
    print(f"no share mult:    {no_mult:.4f}x{' (fallback, empty pool)' if no_fb else ''}")

    # --- bet projection (optional) -------------------------------------------
    if args.amount is None or args.side is None:
        if args.amount is not None or args.side is not None:
            print("\n(pass both --amount and --side to project a bet)")
        return 0

    if market["resolved"]:
        print("\nmarket is resolved; no bet projection.")
        return 0

    side_yes = args.side == "yes"
    mult, fell_back = (yes_mult, yes_fb) if side_yes else (no_mult, no_fb)
    side_shares_total = market["yes_shares_total"] if side_yes else market["no_shares_total"]
    losing_pool = no_pool if side_yes else yes_pool

    amount_raw = int(round(args.amount * (10**decimals)))
    net_raw = int(amount_raw * (1 - fee))  # principal that enters the pool
    est_shares = int(net_raw * mult)  # floor
    new_total_winning_shares = side_shares_total + est_shares

    if new_total_winning_shares > 0:
        est_payout = net_raw + (est_shares * losing_pool) // new_total_winning_shares
    else:
        est_payout = net_raw
    est_profit = est_payout - net_raw
    roi = (est_profit / net_raw) if net_raw > 0 else 0.0

    print(f"\n--- bet projection (ESTIMATE, side={args.side}) ---")
    print(f"bet amount:       {args.amount:.6f} ({amount_raw} raw)")
    print(f"principal (net):  {_ui(net_raw, decimals):.6f} ({net_raw} raw, after {fee:.2%} fee)")
    print(f"share mult used:  {mult:.4f}x{' (FALLBACK 1.0, empty pool)' if fell_back else ''}")
    print(f"est shares:       {est_shares}")
    print(f"est payout:       {_ui(est_payout, decimals):.6f} ({est_payout} raw)")
    print(f"est profit:       {_ui(est_profit, decimals):.6f} ({est_profit} raw)")
    print(f"est ROI:          {roi:.2%}")
    print(
        "note: estimates only — the time-weight curve is approximated from current\n"
        "      shares/pool ratio, and the losing pool grows as others bet before close."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
