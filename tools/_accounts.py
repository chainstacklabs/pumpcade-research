"""Pure Anchor-account decoders for the Pumpcade program (no I/O).

Each function takes the raw account bytes (after base64 decode) and returns a
dict of decoded fields. These layouts are the single source of truth shared by
the tools/ scripts: if a layout changes on-chain, fix it here only. Layouts are
documented in docs/protocol.md.
"""

import struct

from solders.pubkey import Pubkey


def decode_factory(raw: bytes) -> dict:
    """Factory singleton: authority, treasury, market_count, fee bps, bump."""
    o = 8  # skip Anchor discriminator
    authority = Pubkey(raw[o : o + 32])
    o += 32
    treasury = Pubkey(raw[o : o + 32])
    o += 32
    (market_count,) = struct.unpack_from("<Q", raw, o)
    o += 8
    protocol_bps, creator_bps, streamer_bps = struct.unpack_from("<HHH", raw, o)
    o += 6
    return {
        "authority": authority,
        "treasury": treasury,
        "market_count": market_count,
        "protocol_fee_bps": protocol_bps,
        "creator_fee_bps": creator_bps,
        "streamer_fee_bps": streamer_bps,
        "bump": raw[o],
    }


def decode_market(raw: bytes) -> dict:
    """Market: ids, role pubkeys, mint/vault, description, pools, resolution."""
    o = 8
    (market_id,) = struct.unpack_from("<Q", raw, o)
    o += 8
    authority = Pubkey(raw[o : o + 32])
    o += 32
    creator = Pubkey(raw[o : o + 32])
    o += 32
    streamer = Pubkey(raw[o : o + 32])
    o += 32
    token_mint = Pubkey(raw[o : o + 32])
    o += 32
    token_vault = Pubkey(raw[o : o + 32])
    o += 32
    (desc_len,) = struct.unpack_from("<I", raw, o)
    o += 4
    description = raw[o : o + desc_len].decode("utf-8", errors="replace")
    o += desc_len
    creation_time, end_time = struct.unpack_from("<qq", raw, o)
    o += 16
    yes_pool, no_pool, yes_shares_total, no_shares_total, total_pool, total_claimed = (
        struct.unpack_from("<QQQQQQ", raw, o)
    )
    o += 48
    resolved = bool(raw[o])
    o += 1
    winning_side = bool(raw[o + 1]) if raw[o] == 1 else None
    return {
        "market_id": market_id,
        "authority": authority,
        "creator": creator,
        "streamer": streamer,
        "token_mint": token_mint,
        "token_vault": token_vault,
        "description": description,
        "creation_time": creation_time,
        "end_time": end_time,
        "yes_pool": yes_pool,
        "no_pool": no_pool,
        "yes_shares_total": yes_shares_total,
        "no_shares_total": no_shares_total,
        "total_pool": total_pool,
        "total_claimed": total_claimed,
        "resolved": resolved,
        "winning_side": winning_side,
    }


def decode_position(raw: bytes) -> dict:
    """UserPosition: user, market, yes/no shares + amounts, claimed flag."""
    o = 8
    user = Pubkey(raw[o : o + 32])
    o += 32
    market = Pubkey(raw[o : o + 32])
    o += 32
    yes_shares, no_shares, yes_amount, no_amount = struct.unpack_from("<QQQQ", raw, o)
    o += 32
    return {
        "user": user,
        "market": market,
        "yes_shares": yes_shares,
        "no_shares": no_shares,
        "yes_amount": yes_amount,
        "no_amount": no_amount,
        "claimed": bool(raw[o]),
    }
