"""Pumpcade Go-backend client (devnet) — the "backend path" counterpart to the
on-chain trading scripts.

Talks to https://api-dev.cade.market: Sign-In-With-Solana auth, faucet claim,
and the indexed market read endpoints. The backend's view (an indexed subset,
~7.5k markets) is intentionally narrower than the on-chain Factory's market
count — see docs/frontend.md.

Reuses the verified SIWS flow from playground/_faucet_test.py and the shared
on-chain primitives in _chain.py (keypair loading, ATA derivation, RPC). No
private key or JWT is ever embedded, written, or printed.

Usage:
  uv run trading/backend_client.py totals
  uv run trading/backend_client.py markets [--status active] [--type market_cap] [--limit 20]
  uv run trading/backend_client.py market <id>
  uv run trading/backend_client.py auth [--keypair PATH]
  uv run trading/backend_client.py faucet [--keypair PATH]
"""

from __future__ import annotations

import argparse
import base64
import sys

import base58
import httpx
from solders.keypair import Keypair
from solders.pubkey import Pubkey

import _chain as c

BASE_URL = "https://api-dev.cade.market"
USDC_DEVNET_MINT = "GuQqYzfKHzU6kiCAqooYwbJdba9Ni77yqzP12vLYmnyc"

# Keys the login payload may expose the JWT under (login data is a wrapped dict).
_TOKEN_KEYS = ("token", "accessToken", "access_token", "jwt", "sessionToken")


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


# --- auth (Sign-In-With-Solana) ----------------------------------------------


def challenge(client: httpx.Client, pubkey: str) -> tuple[str, str | None]:
    """POST /api/auth/challenge -> (SIWS message, nonce)."""
    r = client.post(f"{BASE_URL}/api/auth/challenge", json={"publicKey": pubkey})
    d = _unwrap(r)
    return d["message"], d.get("nonce")


def login(client: httpx.Client, kp: Keypair) -> str:
    """Run the full SIWS handshake and return a JWT bearer token.

    challenge -> ed25519-sign the message bytes -> login. Mirrors the working
    payload/signature variants from playground/_faucet_test.py.
    """
    pubkey = str(kp.pubkey())
    message, nonce = challenge(client, pubkey)

    sig = kp.sign_message(message.encode("utf-8"))
    sig_b58 = base58.b58encode(bytes(sig)).decode()
    sig_b64 = base64.b64encode(bytes(sig)).decode()

    variants = [
        {"publicKey": pubkey, "signature": sig_b58, "message": message, "nonce": nonce},
        {"publicKey": pubkey, "signature": sig_b64, "message": message, "nonce": nonce},
        {"publicKey": pubkey, "signature": sig_b58, "message": message},
    ]
    for body in variants:
        r = client.post(f"{BASE_URL}/api/auth/login", json=body)
        if r.status_code in (200, 201):
            data = r.json()
            data = data.get("data", data) if isinstance(data, dict) else data
            if isinstance(data, dict):
                for k in _TOKEN_KEYS:
                    if data.get(k):
                        return data[k]
            raise RuntimeError(f"login ok but no token in payload: {list(data) if isinstance(data, dict) else type(data)}")
    raise RuntimeError("login failed: no signature/payload variant accepted")


# --- faucet ------------------------------------------------------------------


def faucet(client: httpx.Client, token: str, mint: str) -> dict:
    """POST /api/faucet (real devnet write). Returns the response payload.

    On success: {"amount":10000,"success":true,"signature":…}. A 429
    FAUCET_COOLDOWN is returned as a dict rather than raised, so callers can show
    the "available again in 24h" message.
    """
    r = client.post(
        f"{BASE_URL}/api/faucet",
        headers={"Authorization": f"Bearer {token}"},
        json={"mint": mint},
    )
    if r.status_code == 429:
        try:
            return {"success": False, "cooldown": True, **r.json()}
        except ValueError:
            return {"success": False, "cooldown": True, "message": r.text}
    return _unwrap(r)


# --- market reads ------------------------------------------------------------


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


def _cmd_auth(client: httpx.Client, keypair: str | None) -> int:
    kp = c.load_keypair(keypair)
    token = login(client, kp)
    print(f"auth ok, token acquired (len={len(token)})")
    return 0


def _cmd_faucet(client: httpx.Client, keypair: str | None) -> int:
    kp = c.load_keypair(keypair)
    token = login(client, kp)
    print(f"auth ok, token acquired (len={len(token)})")
    resp = faucet(client, token, USDC_DEVNET_MINT)
    if resp.get("cooldown"):
        msg = resp.get("message") or resp.get("error") or "faucet on cooldown (24h/wallet)"
        print(f"cooldown: {msg}")
        return 0
    print(f"amount: {resp.get('amount')}")
    print(f"success: {resp.get('success')}")
    print(f"signature: {resp.get('signature')}")
    # Show the resulting on-chain USDC balance for confirmation.
    try:
        addr = c.ata(kp.pubkey(), Pubkey.from_string(USDC_DEVNET_MINT))
        res = c.rpc(c.rpc_url(), "getTokenAccountBalance", [str(addr)])
        val = (res or {}).get("value") or {}
        print(f"ata balance: {val.get('uiAmount')} (raw {val.get('amount')})")
    except Exception as e:  # noqa: BLE001 — best-effort confirmation only
        print(f"ata balance: unavailable ({e})")
    return 0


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
