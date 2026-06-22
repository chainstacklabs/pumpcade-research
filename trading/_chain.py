"""Shared on-chain trading primitives for Pumpcade (devnet).

This is the single contract every script in trading/ builds on: PDA/ATA
derivation, the two user-callable instruction builders (place_bet,
claim_winnings), and a simulate/send path over JSON-RPC.

Account layouts and instruction discriminators are NOT redefined here — they
are imported from the verified decoders in tools/ (the single source of truth,
see tools/_accounts.py and docs/protocol.md). This module only adds the write
path on top of those reads.

Safety: no private key is ever embedded or written. load_keypair reads a path
the user supplies (PUMPCADE_KEYPAIR env or --keypair). send_ixs simulates by
default; it only broadcasts when send=True, which every CLI gates behind an
explicit --send flag.
"""

from __future__ import annotations

import base64
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

import httpx
from dotenv import load_dotenv
from solders.hash import Hash
from solders.instruction import AccountMeta, Instruction
from solders.keypair import Keypair
from solders.message import Message
from solders.pubkey import Pubkey
from solders.transaction import Transaction

_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(_ROOT / ".env")

# Reuse the verified account decoders from tools/ rather than redefining layouts.
sys.path.insert(0, str(_ROOT / "tools"))
from _accounts import decode_factory, decode_market, decode_position  # noqa: E402

# --- program constants -------------------------------------------------------

PROGRAM_ID = Pubkey.from_string("8AELRdw1Y6fnj5GobEYFztifSNESN1RgAbPdx9DJdfxB")
SYSTEM_PROGRAM_ID = Pubkey.from_string("11111111111111111111111111111111")
TOKEN_PROGRAM_ID = Pubkey.from_string("TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA")
ATA_PROGRAM_ID = Pubkey.from_string("ATokenGPvbdGVxr1b2hvZbsiqW5xWH25efTNsLJA8knL")

# Anchor 8-byte instruction discriminators (from pumpcade_idl.json).
DISC = {
    "place_bet": bytes.fromhex("de3e43dc3fa67e21"),
    "claim_winnings": bytes.fromhex("a1d7183b0eecf2dd"),
    "create_market": bytes.fromhex("67e261ebc8bcfbfe"),
    "resolve_market": bytes.fromhex("9b1750ad2e4a17ef"),
    "configure_fees": bytes.fromhex("b460e069aeedc143"),
    "update_treasury": bytes.fromhex("3c10f342603bfe83"),
    "initialize_factory": bytes.fromhex("b3404bfa27fef0b2"),
}

DEVNET_RPC = "https://api.devnet.solana.com"
DEVNET_WS = "wss://api.devnet.solana.com"


def rpc_url() -> str:
    return os.environ.get("SOLANA_RPC_URL") or DEVNET_RPC


def ws_url() -> str:
    return os.environ.get("SOLANA_WSS_URL") or DEVNET_WS


# --- JSON-RPC ----------------------------------------------------------------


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


def latest_blockhash(url: str) -> Hash:
    res = rpc(url, "getLatestBlockhash", [{"commitment": "confirmed"}])
    return Hash.from_string(res["value"]["blockhash"])


# --- keypair (user-supplied only) --------------------------------------------


def load_keypair(path: str | None = None) -> Keypair:
    """Load a signer from a Solana CLI keypair file (JSON byte array).

    Path resolution: explicit `path` arg, else PUMPCADE_KEYPAIR env var. The key
    is never hardcoded, never written, and never logged.
    """
    p = path or os.environ.get("PUMPCADE_KEYPAIR")
    if not p:
        raise SystemExit(
            "no keypair: pass --keypair <file> or set PUMPCADE_KEYPAIR to a "
            "Solana CLI keypair JSON (a 64-byte array). Refusing to proceed."
        )
    data = json.loads(Path(p).expanduser().read_text())
    return Keypair.from_bytes(bytes(data))


# --- PDA / ATA derivation ----------------------------------------------------

FACTORY_PDA, _ = Pubkey.find_program_address([b"factory"], PROGRAM_ID)


def market_pda(market_id: int) -> Pubkey:
    pda, _ = Pubkey.find_program_address(
        [b"market", market_id.to_bytes(8, "little")], PROGRAM_ID
    )
    return pda


def vault_pda(market: Pubkey) -> Pubkey:
    pda, _ = Pubkey.find_program_address([b"vault", bytes(market)], PROGRAM_ID)
    return pda


def position_pda(market: Pubkey, user: Pubkey) -> Pubkey:
    pda, _ = Pubkey.find_program_address(
        [b"position", bytes(market), bytes(user)], PROGRAM_ID
    )
    return pda


def ata(owner: Pubkey, mint: Pubkey) -> Pubkey:
    pda, _ = Pubkey.find_program_address(
        [bytes(owner), bytes(TOKEN_PROGRAM_ID), bytes(mint)], ATA_PROGRAM_ID
    )
    return pda


# --- reads (decoded + PDA attached) ------------------------------------------


def fetch_factory(url: str) -> dict:
    acc = get_account(url, FACTORY_PDA)
    if acc is None:
        raise RuntimeError("factory account not found")
    f = decode_factory(base64.b64decode(acc["data"][0]))
    f["pda"] = FACTORY_PDA
    return f


def fetch_market(url: str, market_id: int) -> dict | None:
    pda = market_pda(market_id)
    acc = get_account(url, pda)
    if acc is None:
        return None
    m = decode_market(base64.b64decode(acc["data"][0]))
    m["pda"] = pda
    return m


def fetch_position(url: str, market: Pubkey, user: Pubkey) -> dict | None:
    pda = position_pda(market, user)
    acc = get_account(url, pda)
    if acc is None:
        return None
    p = decode_position(base64.b64decode(acc["data"][0]))
    p["pda"] = pda
    return p


# --- instruction builders ----------------------------------------------------


def ix_place_bet(
    market: dict, factory: dict, user: Pubkey, amount: int, bet_yes: bool
) -> Instruction:
    """Build a place_bet instruction.

    `market` and `factory` are decoded dicts from fetch_market/fetch_factory
    (they carry the mint, vault, creator, streamer, and treasury needed to
    derive the fee-receiver token accounts). Account order matches the IDL.
    """
    mint = market["token_mint"]
    market_acc = market["pda"]
    metas = [
        AccountMeta(market_acc, False, True),  # market (w)
        AccountMeta(factory["pda"], False, False),  # factory (ro)
        AccountMeta(position_pda(market_acc, user), False, True),  # user_position (w, init)
        AccountMeta(ata(user, mint), False, True),  # user_token_account (w)
        AccountMeta(market["token_vault"], False, True),  # token_vault (w)
        AccountMeta(ata(factory["treasury"], mint), False, True),  # treasury_token_account
        AccountMeta(ata(market["creator"], mint), False, True),  # creator_token_account
        AccountMeta(ata(market["streamer"], mint), False, True),  # streamer_token_account
        AccountMeta(user, True, True),  # user (signer, w)
        AccountMeta(TOKEN_PROGRAM_ID, False, False),  # token_program
        AccountMeta(SYSTEM_PROGRAM_ID, False, False),  # system_program
    ]
    data = DISC["place_bet"] + int(amount).to_bytes(8, "little") + (b"\x01" if bet_yes else b"\x00")
    return Instruction(PROGRAM_ID, data, metas)


def ix_claim_winnings(market: dict, user: Pubkey) -> Instruction:
    """Build a claim_winnings instruction. Account order matches the IDL."""
    mint = market["token_mint"]
    market_acc = market["pda"]
    metas = [
        AccountMeta(market_acc, False, True),  # market (w)
        AccountMeta(position_pda(market_acc, user), False, True),  # user_position (w)
        AccountMeta(ata(user, mint), False, True),  # user_token_account (w)
        AccountMeta(market["token_vault"], False, True),  # token_vault (w)
        AccountMeta(user, True, False),  # user (signer)
        AccountMeta(TOKEN_PROGRAM_ID, False, False),  # token_program
    ]
    return Instruction(PROGRAM_ID, DISC["claim_winnings"], metas)


# --- simulate / send ---------------------------------------------------------


def build_tx(url: str, payer: Keypair, ixs: list[Instruction]) -> Transaction:
    bh = latest_blockhash(url)
    msg = Message.new_with_blockhash(ixs, payer.pubkey(), bh)
    return Transaction([payer], msg, bh)


def simulate(url: str, tx: Transaction) -> dict:
    b64 = base64.b64encode(bytes(tx)).decode()
    res = rpc(
        url,
        "simulateTransaction",
        [b64, {"encoding": "base64", "commitment": "confirmed", "sigVerify": False}],
    )
    return res["value"]


def send(url: str, tx: Transaction) -> str:
    b64 = base64.b64encode(bytes(tx)).decode()
    return rpc(
        url,
        "sendTransaction",
        [b64, {"encoding": "base64", "skipPreflight": False, "preflightCommitment": "confirmed"}],
    )


def confirm(url: str, sig: str, timeout_s: int = 45) -> dict | None:
    """Poll getSignatureStatuses until confirmed/finalized or timeout."""
    deadline_polls = max(1, timeout_s // 2)
    for _ in range(deadline_polls):
        res = rpc(url, "getSignatureStatuses", [[sig], {"searchTransactionHistory": False}])
        st = res["value"][0]
        if st and st.get("confirmationStatus") in ("confirmed", "finalized"):
            return st
        time.sleep(2)
    return None


def submit(url: str, payer: Keypair, ixs: list[Instruction], do_send: bool = False) -> dict:
    """Build, then either simulate (default) or send+confirm.

    Returns a uniform dict: {"mode", "tx_b64", and either "simulation" or
    "signature"/"status"}. Callers gate do_send behind an explicit --send flag.
    """
    tx = build_tx(url, payer, ixs)
    out: dict[str, Any] = {"tx_b64": base64.b64encode(bytes(tx)).decode()}
    if not do_send:
        out["mode"] = "simulate"
        out["simulation"] = simulate(url, tx)
        return out
    out["mode"] = "send"
    sig = send(url, tx)
    out["signature"] = sig
    out["status"] = confirm(url, sig)
    return out
