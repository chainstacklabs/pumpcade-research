# Pumpcade trading tools

Scripts that *act* on Pumpcade (devnet) — place bets, claim, snipe new markets,
listen to activity — as opposed to `tools/`, which only *reads/verifies*.

Every instruction these scripts build is byte- and account-exact against real
on-chain transactions (the `place_bet` and `claim_winnings` account orders are
checked positionally against live txs). The economics they use — 1% upfront fee,
time-weighted shares, principal-protected parimutuel payout — are the verified
ones from [`../docs/protocol.md`](../docs/protocol.md). `quote_market.py`'s share
multiplier is an estimate, not the verified curve (see Notes).

> **Devnet only. Your keys, your risk.** No private key is ever embedded, written,
> or logged. Every write **simulates by default** and only broadcasts with an
> explicit `--send`. This is research tooling.

## Setup

```bash
uv sync
export PUMPCADE_KEYPAIR=~/.config/solana/devnet.json   # a Solana CLI keypair (64-byte JSON array)
# optional: SOLANA_RPC_URL / SOLANA_WSS_URL in .env (else public devnet)
```

Fund it with devnet SOL for fees (`solana airdrop 1 <pubkey> --url devnet`). The site's
test-USDC faucet was removed in late 2026, so you need the betting token from elsewhere.

## Scripts

| Script | What it does | Writes? |
|---|---|---|
| `quote_market.py <id> [--amount --side]` | Odds, time left, estimated share multiplier, projected payout/ROI for a hypothetical bet | read-only |
| `watch_markets.py [--poll] [--kind …]` | Live stream of created/bet/resolved/claimed events, parsed from program logs | read-only |
| `place_bet.py <id> <yes\|no> --amount N` | Build + simulate (or `--send`) a `place_bet` | simulate → `--send` |
| `claim.py <id>` | Project payout, then simulate (or `--send`) a `claim_winnings` | simulate → `--send` |
| `snipe_market.py --side --amount N` | Watch for new markets, filter, fire an early bet (time-weight favors early) | simulate → `--send` |
| `backend_client.py {totals,markets,market}` | Indexed market reads from the backend at `cade.market`. Since late 2026 it indexes a different program, so it shows none of this one's markets; `auth` and `faucet` no longer work and say why | read-only |
| `_chain.py` | Shared foundation: PDA/ATA derivation, instruction builders, simulate/send. Not a CLI. | — |

`_chain.py` reuses the verified account decoders in `../tools/_accounts.py` as the
single source of truth for layouts — it only adds the write path on top.

## Typical flows

**Read before you bet**

```bash
uv run trading/quote_market.py 55249 --amount 5 --side yes
```

**Place a bet (dry-run, then real)**

```bash
uv run trading/place_bet.py 55249 yes --amount 5            # simulates, shows program verdict
uv run trading/place_bet.py 55249 yes --amount 5 --send     # broadcasts
```

**Snipe new markets** — bet early on every new market on a given mint:

```bash
uv run trading/snipe_market.py --side yes --amount 1 \
    --mint GuQqYzfKHzU6kiCAqooYwbJdba9Ni77yqzP12vLYmnyc --min-secs 20 --max-snipes 5
# add --send to fire for real
```

**Claim a win**

```bash
uv run trading/claim.py 55114            # projects payout + simulates
uv run trading/claim.py 55114 --send
```

## Notes

- **Listener delivery.** `watch_markets` defaults to WebSocket `logsSubscribe`
  (lowest latency, but delivery is provider-dependent — if it shows nothing, use
  `--poll`). `snipe_market` always polls `getSignaturesForAddress`, which is
  reliable on every endpoint.
- **Quoted multiplier is an estimate.** `quote_market` backs the multiplier out of
  the side's aggregate shares/pool ratio, not the exact per-bet curve in
  [`../reverse-engineering/`](../reverse-engineering/), so it overstates shares
  late in a round.
- **Activity is intermittent.** Devnet market creation comes in bursts; a quiet
  listener usually means the chain is idle, not a bug.
- **Amounts** are UI token units by default (`--amount 1.5`); pass `--amount-raw`
  for exact base units. Decimals are read live from the market's mint.
- **Fee-receiver accounts.** On devnet the treasury/creator/streamer token
  accounts collapse to the admin's ATA; `place_bet` derives all three correctly
  either way.
