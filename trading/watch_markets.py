"""Live listener for Pumpcade program activity on Solana devnet.

The program emits no Anchor events — only human-readable `Program log:` strings
(see docs/protocol.md). This streams those logs as transactions land and parses
the ones a market sniper cares about: new markets, bets, resolutions, claims.

Two modes: a WebSocket `logsSubscribe` (default, lowest latency) and a polling
fallback (--poll) that walks getSignaturesForAddress like tools/tail_logs.py.
Read-only; no keypair, no writes.

Usage: uv run trading/watch_markets.py [--poll] [--interval 3] [--kind created,bet,resolved,claimed] [--limit 25]
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys

import _chain as c

try:
    import websockets
except ImportError:  # pragma: no cover - dependency is declared installed
    websockets = None

# Log-string prefixes worth surfacing, keyed by the --kind name the user filters on.
KIND_PREFIX = {
    "created": "Market ",  # "Market <id> created: ..." (also matches "<id> resolved", filtered below)
    "bet": "Bet placed",
    "resolved": "resolved",
    "claimed": "Winnings claimed",
}
ALL_KINDS = tuple(KIND_PREFIX)
LOG_PREFIX = "Program log: "


def _kind_of(line: str) -> str | None:
    """Classify a stripped log line into a --kind bucket, or None if uninteresting."""
    if line.startswith("Bet placed"):
        return "bet"
    if line.startswith("Winnings claimed"):
        return "claimed"
    if line.startswith("Market "):
        # "Market <id> created: ..." vs "Market <id> resolved. Winner: ..."
        if "resolved" in line:
            return "resolved"
        if "created" in line:
            return "created"
    return None


def _market_id(line: str) -> str | None:
    """Pull the market id out of a 'Market <id> created/resolved ...' line."""
    parts = line.split()
    if len(parts) >= 2 and parts[0] == "Market":
        return parts[1]
    return None


def _matched_lines(logs: list[str], kinds: set[str]) -> list[tuple[str, str]]:
    """Return (kind, stripped_line) for each log line in the wanted kinds."""
    out: list[tuple[str, str]] = []
    for ln in logs:
        if not ln.startswith(LOG_PREFIX):
            continue
        stripped = ln[len(LOG_PREFIX) :]
        kind = _kind_of(stripped)
        if kind is not None and kind in kinds:
            out.append((kind, stripped))
    return out


def _emit(sig: str, err: object, logs: list[str], kinds: set[str]) -> None:
    """Print one notification's matched lines, surfacing new market ids."""
    matched = _matched_lines(logs, kinds)
    if not matched:
        return
    status = "ok" if err is None else "ERR"
    print(f"sig={sig[:12]}… {status}")
    for kind, line in matched:
        if kind == "created":
            mid = _market_id(line)
            tag = f">> NEW MARKET {mid}" if mid else ">> NEW MARKET"
            print(f"  {tag}: {line}")
        else:
            print(f"  · {line}")
    sys.stdout.flush()


# --- WS mode -----------------------------------------------------------------


async def _watch_ws(kinds: set[str]) -> None:
    url = c.ws_url()
    sub = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "logsSubscribe",
        "params": [{"mentions": [str(c.PROGRAM_ID)]}, {"commitment": "confirmed"}],
    }
    backoff = 1.0
    while True:
        try:
            async with websockets.connect(url, ping_interval=20, ping_timeout=20) as ws:
                await ws.send(json.dumps(sub))
                backoff = 1.0  # connected cleanly; reset
                async for raw in ws:
                    msg = json.loads(raw)
                    if msg.get("method") != "logsNotification":
                        continue
                    val = msg["params"]["result"]["value"]
                    _emit(val["signature"], val.get("err"), val.get("logs") or [], kinds)
        except (websockets.ConnectionClosed, OSError) as exc:
            print(f"# connection dropped ({exc.__class__.__name__}); reconnecting in {backoff:.0f}s", file=sys.stderr)
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 30.0)


# --- poll mode ---------------------------------------------------------------


def _watch_poll(kinds: set[str], interval: float, limit: int) -> None:
    url = c.rpc_url()
    seen: set[str] = set()
    first = True
    import time

    while True:
        sigs = c.rpc(url, "getSignaturesForAddress", [str(c.PROGRAM_ID), {"limit": limit}])
        # Process oldest-first so output reads chronologically within a poll.
        for s in reversed(sigs or []):
            sig = s["signature"]
            if sig in seen:
                continue
            seen.add(sig)
            if first:
                # Backfill pass: record what's already on chain without spamming it.
                continue
            tx = c.rpc(
                url,
                "getTransaction",
                [sig, {"maxSupportedTransactionVersion": 0, "encoding": "json"}],
            )
            if tx is None:
                continue
            logs = (tx.get("meta") or {}).get("logMessages") or []
            _emit(sig, s.get("err"), logs, kinds)
        first = False
        time.sleep(interval)


# --- CLI ---------------------------------------------------------------------


def _parse_kinds(raw: str) -> set[str]:
    wanted = {k.strip() for k in raw.split(",") if k.strip()}
    bad = wanted - set(ALL_KINDS)
    if bad:
        raise SystemExit(f"unknown --kind {sorted(bad)}; choose from {list(ALL_KINDS)}")
    return wanted or set(ALL_KINDS)


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description="Stream Pumpcade program activity on devnet.")
    p.add_argument("--poll", action="store_true", help="poll getSignaturesForAddress instead of WebSocket")
    p.add_argument("--interval", type=float, default=3.0, help="poll interval seconds (default 3)")
    p.add_argument("--kind", default=",".join(ALL_KINDS), help="comma list: created,bet,resolved,claimed")
    p.add_argument("--limit", type=int, default=25, help="signatures fetched per poll (default 25)")
    args = p.parse_args(argv[1:])

    kinds = _parse_kinds(args.kind)
    mode = "poll" if args.poll else "ws"
    endpoint = c.rpc_url() if args.poll else c.ws_url()
    print(f"# watching Pumpcade [{mode}] {endpoint} program={c.PROGRAM_ID} kinds={sorted(kinds)}")
    print("# Ctrl-C to stop")
    sys.stdout.flush()

    try:
        if args.poll:
            _watch_poll(kinds, args.interval, args.limit)
        else:
            if websockets is None:
                raise SystemExit("websockets not installed; use --poll")
            asyncio.run(_watch_ws(kinds))
    except KeyboardInterrupt:
        print("\n# stopped", file=sys.stderr)
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
