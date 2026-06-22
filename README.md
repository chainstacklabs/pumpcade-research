# pumpcade

Technical research on the Pumpcade prediction-market protocol on Solana.

> **Devnet only.** Pumpcade is not deployed on Solana mainnet at the time of last verification.
> Not affiliated with Pumpcade or cade.market. All claims reproducible from public RPC, the live cade.market JS bundle/backend API, or the on-chain Anchor IDL. Where useful, claims are cross-checked against Pumpcade's own docs at `docs.cade.market` (treated as a claim to verify, not ground truth).
> Last verified: 2026-06-18. No warranty — see `LICENSE`.

## TL;DR

Pumpcade is an Anchor program (`pumpcade_protocol` v0.1.0) live on Solana devnet at [`8AEL…dfxB`](ADDRESSES.md). It runs **pool-bet prediction markets**: a singleton Factory PDA holds protocol config, each market lives in a Market PDA + token vault, and bettors hold per-market UserPosition PDAs. Resolution and payout are decoupled — an admin writes the winning side, then each winner pulls their share.

**One key controls everything.** `E9mj…aC3Gz` holds program upgrade authority, IDL authority, factory authority, treasury, and the `resolve_market` signer. The on-chain handlers actually enforce the admin-signer constraint — empirically verified by submitting non-admin signers and observing Anchor error 6013 (`Unauthorized`).

**Frontend runs on devnet.** cade.market resolves its Solana RPC and `cluster` from env config (`NEXT_PUBLIC_SOLANA_CLUSTER`, default `devnet`). The Go backend is a self-hosted service at `api-dev.cade.market` (migrated off Railway). The bundle no longer ships the Anchor IDL inline. See [`docs/frontend.md`](docs/frontend.md).

## What you can do

Two surfaces: the **on-chain program** (the source of truth — bets, payouts, market state) and the **Go backend** (indexing, oracles, faucet, auth on top of the chain). The backend's bet/claim/create endpoints just relay on-chain instructions, so most user actions exist on both — but each surface can do things the other cannot.

### On-chain (program `8AEL…dfxB`, devnet)

The seven protocol instructions (discriminators, accounts, error enum in [`docs/protocol.md`](docs/protocol.md)). "Exclusive" = no backend equivalent.

| Action | Instruction | Who can call | On-chain-exclusive? |
|---|---|---|---|
| Place a YES/NO bet | `place_bet` | any wallet | also via backend `/predict` |
| Claim winnings | `claim_winnings` | any winner | also via backend `/solana/claim` |
| Read raw Factory/Market/UserPosition state | `getAccountInfo` | anyone | chain is source of truth; backend indexes a subset |
| Create a market | `create_market` | **admin only** (handler rejects others, error 6013) | backend `/solana/create-market` materializes a *backend-defined* market via the admin |
| Resolve a market (write winning side) | `resolve_market` | **admin only** | **yes** — no backend endpoint |
| Configure fee bps | `configure_fees` | **admin only** | **yes** — governance |
| Redirect treasury | `update_treasury` | **admin only** | **yes** — governance |
| Initialize factory | `initialize_factory` | **admin only**, one-shot | **yes** — already done at deploy |

**Only possible on-chain (no backend path):** the four admin/governance instructions above; betting/claiming **directly**, bypassing the backend and its JWT; creating a market with an **arbitrary `end_time`** and **any SPL mint** (the backend pins durations and currency); running **multiple simultaneous markets on one mint** (verified — any one-per-token rule is backend-only); and reading the **full ~52k Market-PDA set** vs the backend's indexed ~7.5k.

### Backend (`api-dev.cade.market`)

Full endpoint catalog in [`docs/frontend.md`](docs/frontend.md). "Exclusive" = no on-chain equivalent.

| Action | Endpoint(s) | Backend-exclusive? |
|---|---|---|
| Place a bet / claim / create market | `/api/markets/{id}/predict`, `/api/solana/claim`, `/api/solana/create-market` | no — relays the on-chain instruction |
| Faucet 10k test USDC (24h/wallet) | `/api/faucet` | **yes** — no on-chain faucet |
| Query markets by type/status, paginate, totals, predictions feed, bot/actor labels, series | `/api/markets*`, `/api/market-series/{id}` | **yes** — chain has no query-by-type/description |
| Market duration & `market_type` taxonomy (15 live types, series windows) | `/api/extension/market-configs` | **yes** — chain accepts any `end_time` |
| Oracle prices (pyth, coingecko, pumpfun, hyperliquid, tomtom, espn, kalshi, checkprice) | `/api/{oracle}/…` | **yes** |
| Jupiter swap quote/route | `/api/jupiter/quote`, `/api/jupiter/swap` | **yes** |
| Sign-In-With-Solana → JWT; profiles, positions, winnings, balances | `/api/auth/*`, `/api/users/*`, `/api/user/*` | **yes** |
| Livestream embeds, practice mode, browser-extension configs | (client + backend) | **yes** |

Scripts that exercise both surfaces live in [`trading/`](trading/) (act) and [`tools/`](tools/) (read/verify).

## Deeper

For receipts and reproduction:

- [`ADDRESSES.md`](ADDRESSES.md) — five core protocol addresses, each verified
- [`docs/protocol.md`](docs/protocol.md) — IDL-derived: instructions, PDAs, accounts, error enum
- [`docs/on-chain-state.md`](docs/on-chain-state.md) — RPC-decoded: program metadata, Factory, IDL account, activity
- [`docs/trust-model.md`](docs/trust-model.md) — authority overlap + empirical signer test
- [`docs/frontend.md`](docs/frontend.md) — JS bundle: cluster pinning, backend host, endpoint catalog
- [`tools/`](tools/) — Python scripts that reproduce every on-chain claim
- [`trading/`](trading/) — scripts that *act*: place/claim bets, snipe new markets, listen to activity, drive the backend (simulate by default, `--send` to broadcast)
- [`playground/`](playground/) — surfpool local-fork scenarios for counterfactuals the live chain can't answer (admin instructions, stranded-vault edge cases, IDL/binary drift regression); findings carry `[local-fork]` provenance and don't promote into `docs/` without re-verification on live devnet

## Reproduce

```
cp .env.example .env        # optional: Solana devnet RPC URL
uv sync
uv run tools/verify_program.py
uv run tools/read_factory.py
```

Apache-2.0.
