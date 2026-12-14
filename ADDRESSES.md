# Pumpcade — protocol addresses

Network: **Solana devnet**. Mainnet protocol not deployed at the time of last verification.

Last verified: 2026-12-14 — full five-address `getAccountInfo` sweep on devnet, testnet and mainnet-beta (public Solana endpoints), plus `verify_program.py`, `verify_idl.py` and `read_factory.py`. Deploy slot, roles, fees and IDL unchanged.

> **No activity since 2026-07-02.** The newest devnet transaction touching #1 is an admin `resolve_market` at 2026-07-02 19:10 UTC. The live cade.market frontend no longer references these addresses. It now points at a different devnet program, listed under [Program referenced by the current frontend](#program-referenced-by-the-current-frontend).

| # | Address | Type | Purpose |
|---|---|---|---|
| 1 | `8AELRdw1Y6fnj5GobEYFztifSNESN1RgAbPdx9DJdfxB` | Program (BPFLoaderUpgradeable) | The Pumpcade Anchor protocol — markets, bets, resolutions, claims |
| 2 | `7QEzbVUFt6kefGSVRzSr2La7B1RpkuUQFoLy2yrm6eXR` | ProgramData PDA | Program bytecode + upgrade-authority record |
| 3 | `CJBhpUKdfQnK7WEL9RRkbcd1DJMocWvJFMJ2meiMxNLL` | Factory PDA (singleton, seeds `["factory"]`) | Global state: authority, treasury, `market_count`, fee bps |
| 4 | `BBmdk3qX3dnSTczwAsCFraUEX9WoL6BhZCi9eNP943CX` | Anchor IDL account | On-chain IDL for `pumpcade_protocol` (admin-rewritable) |
| 5 | `E9mjFeCuvszKPmZqV8nNXBN6YX14rsqDSqFE7adaC3Gz` | Admin wallet | Single master key: program upgrade + IDL + factory authority + treasury + resolver |

## How each was verified

- **#1** executable, owner = `BPFLoaderUpgradeab1e11111111111111111111111`.
- **#2** owner = `BPFLoaderUpgradeab1e11111111111111111111111`; decoded — last deploy slot `431676384`, upgrade authority = #5.
- **#3** owner = #1; decoded — `authority = #5`, `treasury = #5`, `market_count = 55,478`, fees `45 / 10 / 45` bps.
- **#4** owner = #1; account exists at the Anchor-standard IDL PDA; authority = #5; decompressed IDL equals `pumpcade_idl.json` (`verify_idl.py`: `repo IDL == live IDL JSON: True`).
- **#5** system-owned wallet; observed signing `CreateMarket` and `ResolveMarket`. Its newest transactions (2026-07-07/08) call only the SPL Token and Associated Token programs, not #1.

Reproduce with:

```
uv sync
uv run tools/verify_program.py
uv run tools/verify_idl.py
uv run tools/read_factory.py
```

## Intentionally not listed here

- **Tokens** (the protocol's beta betting SPL token, any "$PUMPCADE" ticker token on mainnet) — no on-chain authority overlap links a mainnet token to #1–#5. Excluded to keep this list to claims that can be reproduced from the chain alone. Since the 2026-12 frontend, the cade.market FAQ names a token address, `Eg2ymQ2aQqjMcibnmTt8erC6Tvk9PVpJZCxvVPJz2agu`. On 2026-12-14 that address was a mainnet-beta SPL Token mint (6 decimals, mint and freeze authority both null) and null on devnet. That is the team's own claim, not a chain link (see [`docs/frontend.md`](docs/frontend.md)).
- **Per-market accounts** (Market PDAs, vault token accounts, user-position PDAs) — derived per market from seeds in [`docs/protocol.md`](docs/protocol.md). Tens of thousands exist; share by derivation, not by address.
- **Mainnet protocol** — not deployed. `getAccountInfo` returns null on `api.mainnet-beta.solana.com` for #1–#5, and for the program and settlement mint below (2026-12-14).

## Program referenced by the current frontend

The cade.market build live on 2026-12-14 sets `NEXT_PUBLIC_PUMPCADE_PROGRAM_ID` to a different program (see [`docs/frontend.md`](docs/frontend.md)). It is listed here for reference only. This repo's IDL, reverse-engineering and tools cover #1, not this program. Verified 2026-12-14 on devnet with `getAccountInfo` (`jsonParsed`) and `getSignaturesForAddress`:

| Address | Type | Observed |
|---|---|---|
| `Fdk13dh6CJQ29dgJqPQDdpn2Htrp9EJbfR8wYvn4pHp2` | Program (BPFLoaderUpgradeable) | executable; ProgramData `2VBWGfbqLm9C9WvY5dhC3rdSsszGvbYC1Es3tJReESvr`; last deploy slot 498,623,168 (block time 2026-09-15 05:56 UTC); upgrade authority `2b925n6Xb9kAG7SLjSFmRjjoZJgnX2hwpEoEFkQejiSR` (not #5); no account at its Anchor IDL address; newest transaction 2026-09-22 05:34 UTC; at least 300,000 transactions between 2026-09-19 and 2026-09-22 (public devnet RPC, paginated `getSignaturesForAddress`), almost all paid by one fee payer |
| `2mx9rR43WGb8uXeUbQBDTY99uXtNQ3rnoejczWU5FqDr` | Token-2022 mint (`NEXT_PUBLIC_SETTLEMENT_MINT`) | 6 decimals; mint authority, freeze authority, permanent delegate and transfer-hook authority all `FZfXKoVSzTfh7nGGc8uohbBxktUgfaPk8AgcWvxjtF9E`; transfer-hook program `CA8VVostjfUsKDhwXrjqNwVSM4i4woLRYvpjpPtzuNtj` |

Both are null on testnet and mainnet-beta.
