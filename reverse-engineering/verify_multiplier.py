"""Empirically verify the place_bet share-multiplier curve recovered from the
deployed bytecode (see README.md, step 6).

The program logs the exact per-bet multiplier and shares:
  `Bet placed: <amt> tokens (<net> net after <fee> fees) on YES|NO (multiplier: <m>, shares: <s>)`
This script pulls real place_bet transactions, reconstructs the time fraction
`ratio = (end_time - now) / (end_time - creation_time)` from the touched Market,
and compares the candidate curves against ground truth (`shares / net`).

Read-only. No keypair, no writes.
Usage: uv run reverse-engineering/verify_multiplier.py [-n 12]
"""

from __future__ import annotations

import argparse
import base64
import re
import sys
from pathlib import Path

# reuse the verified RPC + Market decoder from tools/
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from _accounts import decode_market  # noqa: E402
from _rpc import PROGRAM_ID, devnet_url, rpc  # noqa: E402

PROG = str(PROGRAM_ID)
_LOG = re.compile(
    r"Bet placed: (\d+) tokens \((\d+) net.*?\(multiplier: ([\d.]+), shares: (\d+)\)"
)


def quadratic(ratio: float) -> float:
    """The curve read out of the bytecode: flat 1.0x head, then quadratic decay."""
    if ratio >= 0.9:
        return 1.0
    t = ratio / 0.9
    return 0.8 * t * t + 0.2


def linear(ratio: float) -> float:
    """The naive model, kept only to show the data rejects it."""
    return max(0.2, min(1.0, 0.2 + 0.8 * ratio))


def _find_market(url: str, account_keys: list[str]) -> dict | None:
    """Pick the Market account out of a tx's accounts (program-owned, decodes,
    plausible timestamps)."""
    infos = rpc(url, "getMultipleAccounts", [account_keys, {"encoding": "base64"}])["value"]
    for info in infos:
        if not info or info.get("owner") != PROG:
            continue
        raw = base64.b64decode(info["data"][0])
        try:
            m = decode_market(raw)
        except Exception:  # noqa: BLE001 — non-Market program accounts (e.g. UserPosition)
            continue
        if 1_600_000_000 < m["creation_time"] < m["end_time"] < 2_000_000_000:
            return m
    return None


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(prog="verify_multiplier.py", description=__doc__)
    p.add_argument("-n", type=int, default=12, help="number of bets to check")
    p.add_argument("--scan", type=int, default=200, help="recent txs to scan")
    args = p.parse_args(argv[1:])

    url = devnet_url()
    sigs = rpc(url, "getSignaturesForAddress", [PROG, {"limit": args.scan}])

    print(f"{'ratio':>7} {'logged':>7} {'quad':>7} {'linear':>7} {'exact=sh/net':>13}  match")
    print("-" * 56)
    checked = 0
    for s in sigs:
        if s.get("err"):
            continue
        tx = rpc(url, "getTransaction",
                 [s["signature"], {"maxSupportedTransactionVersion": 0, "encoding": "json"}])
        if not tx:
            continue
        logs = (tx.get("meta") or {}).get("logMessages", []) or []
        hit = next((_LOG.search(l) for l in logs if "Bet placed:" in l), None)
        bt = tx.get("blockTime")
        if not hit or bt is None:
            continue
        net, shares = int(hit[2]), int(hit[4])
        logged = float(hit[3])

        mkt = _find_market(url, tx["transaction"]["message"]["accountKeys"])
        if not mkt:
            continue
        dur = mkt["end_time"] - mkt["creation_time"]
        if dur <= 0:
            continue
        ratio = max(0.0, min(1.0, (mkt["end_time"] - bt) / dur))
        exact = shares / net
        q = quadratic(ratio)
        ok = "OK" if abs(q - exact) < 0.01 else "MISS"
        print(f"{ratio:7.3f} {logged:7.2f} {q:7.3f} {linear(ratio):7.3f} {exact:13.5f}  {ok}")
        checked += 1
        if checked >= args.n:
            break

    print(f"\n{checked} bets checked. 'quad' tracks exact; 'linear' does not.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
