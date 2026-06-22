"""Snipe newly-created Pumpcade markets with an early bet (devnet).

Watches the program's `Market <id> created` log stream, and for each new market
that passes your filters, fires a bet. Early entry is the point: shares are
time-weighted (~1.0x at open decaying toward ~0.2x near the deadline — see
docs/protocol.md), so the first bettors get the most shares per token.

Simulates every snipe by default; only broadcasts with --send. The keypair is
never embedded or written — it comes from --keypair or PUMPCADE_KEYPAIR.

Detection uses the same reliable poll loop as watch_markets (--poll style);
logsSubscribe delivery is provider-dependent, so polling is the default here.

Usage:
  uv run trading/snipe_market.py --side yes --amount 1 [--mint <MINT>] \\
      [--min-secs 20] [--max-snipes 3] [--interval 2] [--keypair PATH] [--send]
"""

from __future__ import annotations

import argparse
import sys
import time

import _chain as c
import watch_markets as w


def _decimals(url: str, mint) -> int:
    return c.rpc(url, "getTokenSupply", [str(mint)])["value"]["decimals"]


def _new_market_ids(url: str, limit: int, seen: set[str]) -> list[int]:
    """Poll once; return market_ids from any newly-seen 'Market <id> created' logs."""
    ids: list[int] = []
    sigs = c.rpc(url, "getSignaturesForAddress", [str(c.PROGRAM_ID), {"limit": limit}])
    for s in reversed(sigs or []):  # oldest-first within the batch
        sig = s["signature"]
        if sig in seen:
            continue
        seen.add(sig)
        if s.get("err") is not None:
            continue
        tx = c.rpc(url, "getTransaction", [sig, {"maxSupportedTransactionVersion": 0, "encoding": "json"}])
        if tx is None:
            continue
        logs = (tx.get("meta") or {}).get("logMessages") or []
        for kind, line in w._matched_lines(logs, {"created"}):
            mid = w._market_id(line)
            if mid is not None and mid.isdigit():
                ids.append(int(mid))
    return ids


def _snipe_one(url: str, payer, factory: dict, market_id: int, args) -> bool:
    """Evaluate one new market against filters and (simulate/)place a bet.

    Returns True if a snipe was attempted (sim or send), False if skipped.
    """
    market = c.fetch_market(url, market_id)
    if market is None:
        print(f"  market {market_id}: PDA not found yet, skip")
        return False
    if market["resolved"]:
        print(f"  market {market_id}: already resolved, skip")
        return False
    secs_left = market["end_time"] - int(time.time())
    if secs_left < args.min_secs:
        print(f"  market {market_id}: only {secs_left}s left (< --min-secs {args.min_secs}), skip")
        return False
    if args.mint and str(market["token_mint"]) != args.mint:
        print(f"  market {market_id}: mint {str(market['token_mint'])[:8]}… != filter, skip")
        return False

    if args.amount_raw is not None:
        amount_raw = args.amount_raw
    else:
        amount_raw = int(round(args.amount * (10 ** _decimals(url, market["token_mint"]))))

    print(f"  >> SNIPE market {market_id} ({market['description']!r}) "
          f"{args.side.upper()} {amount_raw} raw, {secs_left}s left")
    ix = c.ix_place_bet(market, factory, payer.pubkey(), amount_raw, args.side == "yes")
    result = c.submit(url, payer, [ix], do_send=args.send)

    if result["mode"] == "simulate":
        sim = result["simulation"]
        verdict = "OK" if sim["err"] is None else f"ERR {sim['err']}"
        print(f"     [simulate] {verdict} (units={sim.get('unitsConsumed')}) — re-run with --send to fire")
    else:
        sig = result["signature"]
        st = result["status"]
        print(f"     [sent] {sig}")
        print(f"     https://solscan.io/tx/{sig}?cluster=devnet  status={st.get('confirmationStatus') if st else 'unconfirmed'}")
    return True


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description="Snipe newly-created Pumpcade markets (devnet).")
    p.add_argument("--side", choices=["yes", "no"], default="yes", help="side to bet (default yes)")
    amt = p.add_mutually_exclusive_group(required=True)
    amt.add_argument("--amount", type=float, help="bet size per snipe in UI tokens")
    amt.add_argument("--amount-raw", type=int, help="bet size per snipe in raw base units")
    p.add_argument("--mint", help="only snipe markets on this betting mint")
    p.add_argument("--min-secs", type=int, default=15, help="skip markets with less time left (default 15)")
    p.add_argument("--max-snipes", type=int, default=1, help="stop after N snipes (default 1; 0 = unlimited)")
    p.add_argument("--interval", type=float, default=2.0, help="poll interval seconds (default 2)")
    p.add_argument("--limit", type=int, default=30, help="signatures fetched per poll (default 30)")
    p.add_argument("--keypair", help="Solana CLI keypair JSON (else PUMPCADE_KEYPAIR)")
    p.add_argument("--send", action="store_true", help="broadcast snipes (default: simulate only)")
    args = p.parse_args(argv[1:])

    url = c.rpc_url()
    payer = c.load_keypair(args.keypair)
    factory = c.fetch_factory(url)

    mode = "SEND" if args.send else "simulate"
    print(f"# sniping new markets [{mode}] {url}")
    print(f"# side={args.side} mint={args.mint or 'any'} min-secs={args.min_secs} "
          f"max-snipes={args.max_snipes or '∞'} better={payer.pubkey()}")
    print("# Ctrl-C to stop")
    sys.stdout.flush()

    seen: set[str] = set()
    _new_market_ids(url, args.limit, seen)  # backfill: ignore markets created before we started
    snipes = 0
    try:
        while True:
            for market_id in _new_market_ids(url, args.limit, seen):
                print(f"new market detected: {market_id}")
                if _snipe_one(url, payer, factory, market_id, args):
                    snipes += 1
                    if args.max_snipes and snipes >= args.max_snipes:
                        print(f"# reached --max-snipes {args.max_snipes}, stopping")
                        return 0
                sys.stdout.flush()
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print(f"\n# stopped after {snipes} snipe(s)", file=sys.stderr)
        return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
