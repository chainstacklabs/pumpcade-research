"""Pumpcade Go-backend client (devnet) — the "backend path" counterpart to the
on-chain trading scripts.

Talks to https://cade.market (the backend moved there from api-dev.cade.market,
which no longer resolves; verified 2026-12-14). The market read endpoints work.
Since that move the backend indexes a different program than this repo
documents (see docs/frontend.md), and two commands no longer work: login needs
a Privy access token, so `auth` can't sign in with a keypair alone, and the
faucet endpoint is gone. Both commands say so and exit.

Usage:
  uv run trading/backend_client.py totals
  uv run trading/backend_client.py markets [--status active] [--type market_cap] [--limit 20]
  uv run trading/backend_client.py market <id>
  uv run trading/backend_client.py auth [--keypair PATH]
  uv run trading/backend_client.py faucet [--keypair PATH]
"""

from __future__ import annotations

import argparse
import sys

import httpx


BASE_URL = "https://cade.market"


# --- response envelope -------------------------------------------------------


def _unwrap(resp: httpx.Response):
    """Return the `data` payload from the standard envelope, or the body as-is.

    Backend responses are wrapped `{"data": …, "request_id": …}`; oracle proxies
    are not. Raises for non-2xx first so callers see the HTTP error.
    """
    resp.raise_for_status()
    body = resp.json()
    if isinstance(body, dict) and "data" in body:
        return body["data"]
    return body


def list_markets(client: httpx.Client, params: dict | None = None) -> list:
    """GET /api/markets -> list of market objects.

    The unwrapped payload may be a bare list or {"markets":[...]} (with possible
    pagination siblings). Both shapes are handled.
    """
    r = client.get(f"{BASE_URL}/api/markets", params=params or {})
    data = _unwrap(r)
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in ("markets", "items", "results", "data"):
            if isinstance(data.get(key), list):
                return data[key]
    return []


def get_market(client: httpx.Client, market_id: str) -> dict:
    """GET /api/markets/{id} -> market object."""
    r = client.get(f"{BASE_URL}/api/markets/{market_id}")
    return _unwrap(r)


def get_totals(client: httpx.Client) -> dict:
    """GET /api/markets/totals -> counts by status."""
    r = client.get(f"{BASE_URL}/api/markets/totals")
    return _unwrap(r)


# --- CLI ---------------------------------------------------------------------


def _print_markets_table(markets: list) -> None:
    cols = ("onchain_market_id", "market_type", "status", "deadline", "betting_mint")
    widths = (12, 18, 10, 22, 10)
    header = "  ".join(h[:w].ljust(w) for h, w in zip(cols, widths))
    print(header)
    print("-" * len(header))
    for m in markets:
        mint = (m.get("betting_mint") or "")[:8]
        row = [
            str(m.get("onchain_market_id", "")),
            str(m.get("market_type", "")),
            str(m.get("status", "")),
            str(m.get("deadline", "")),
            mint,
        ]
        print("  ".join(v[:w].ljust(w) for v, w in zip(row, widths)))


def _cmd_totals(client: httpx.Client) -> int:
    totals = get_totals(client)
    for k, v in totals.items():
        print(f"{k}: {v}")
    return 0


def _cmd_markets(client: httpx.Client, status: str | None, mtype: str | None, limit: int) -> int:
    params: dict = {"limit": limit}
    markets = list_markets(client, params)
    # Client-side filter in case the API ignores the query params.
    if status:
        markets = [m for m in markets if m.get("status") == status]
    if mtype:
        markets = [m for m in markets if m.get("market_type") == mtype]
    markets = markets[:limit]
    if not markets:
        print("no markets matched")
        return 0
    _print_markets_table(markets)
    print(f"\n{len(markets)} market(s)")
    return 0


def _cmd_market(client: httpx.Client, market_id: str) -> int:
    m = get_market(client, market_id)
    fields = (
        "id", "onchain_market_id", "market_pda", "vault_pda", "betting_mint",
        "market_type", "status", "deadline", "creator_address", "tradable",
    )
    for f in fields:
        if f in m:
            print(f"{f}: {m[f]}")
    return 0


# Verified 2026-12-14: POST /api/auth/challenge answers 401 "privy_proof_required",
# and POST /api/faucet answers 404.
GONE = {
    "auth": "login now needs a Privy access token (privy_proof_required); keypair sign-in no longer works",
    "faucet": "the faucet was removed from cade.market (POST /api/faucet -> 404)",
}


def _cmd_auth(client: httpx.Client, keypair: str | None) -> int:
    print(f"auth: {GONE['auth']}", file=sys.stderr)
    return 1


def _cmd_faucet(client: httpx.Client, keypair: str | None) -> int:
    print(f"faucet: {GONE['faucet']}", file=sys.stderr)
    return 1


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="backend_client", description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("totals", help="market counts by status")

    p_markets = sub.add_parser("markets", help="list indexed markets (compact table)")
    p_markets.add_argument("--status")
    p_markets.add_argument("--type", dest="mtype")
    p_markets.add_argument("--limit", type=int, default=20)

    p_market = sub.add_parser("market", help="look up one market by id")
    p_market.add_argument("id")

    p_auth = sub.add_parser("auth", help="run SIWS, confirm a token was obtained")
    p_auth.add_argument("--keypair")

    p_faucet = sub.add_parser("faucet", help="auth then claim the USDC faucet (real devnet write)")
    p_faucet.add_argument("--keypair")

    args = parser.parse_args(argv[1:])

    try:
        with httpx.Client(timeout=30) as client:
            if args.cmd == "totals":
                return _cmd_totals(client)
            if args.cmd == "markets":
                return _cmd_markets(client, args.status, args.mtype, args.limit)
            if args.cmd == "market":
                return _cmd_market(client, args.id)
            if args.cmd == "auth":
                return _cmd_auth(client, args.keypair)
            if args.cmd == "faucet":
                return _cmd_faucet(client, args.keypair)
    except httpx.HTTPStatusError as e:
        print(f"HTTP {e.response.status_code}: {e.response.text[:200]}", file=sys.stderr)
        return 1
    except (RuntimeError, SystemExit) as e:
        print(str(e), file=sys.stderr)
        return 1
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
