"""Minimal Solana JSON-RPC helpers and shared constants."""

import os
from pathlib import Path
from typing import Any

import httpx
from dotenv import load_dotenv
from solders.pubkey import Pubkey

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

PROGRAM_ID = Pubkey.from_string("8AELRdw1Y6fnj5GobEYFztifSNESN1RgAbPdx9DJdfxB")

DEVNET_FALLBACK = "https://api.devnet.solana.com"


def devnet_url() -> str:
    return os.environ.get("SOLANA_RPC_URL") or DEVNET_FALLBACK


def rpc(url: str, method: str, params: list[Any]) -> Any:
    body = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
    r = httpx.post(url, json=body, timeout=30)
    r.raise_for_status()
    out = r.json()
    if "error" in out:
        raise RuntimeError(f"{method}: {out['error']}")
    return out["result"]


def get_account(url: str, pubkey: Pubkey) -> dict | None:
    res = rpc(url, "getAccountInfo", [str(pubkey), {"encoding": "base64"}])
    return res["value"] if res else None
