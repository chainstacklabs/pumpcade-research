# Pumpcade — protocol addresses

Network: **Solana devnet**. Mainnet protocol not deployed at the time of last verification.

Last verified: 2026-06-18 — Factory (#3, authority/treasury/fees) and the admin key (#5, signing `ResolveMarket`) re-confirmed this pass; the full five-address `getAccountInfo` sweep (deploy slot, IDL account) was last run 2026-06-01. All roles unchanged.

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
- **#3** owner = #1; decoded — `authority = #5`, `treasury = #5`, `market_count = 52,529` (moving), fees `45 / 10 / 45` bps.
- **#4** owner = #1; account exists at the Anchor-standard IDL PDA.
- **#5** system-owned wallet; observed signing `CreateMarket` and `ResolveMarket`.

Reproduce with:

```
uv sync
uv run tools/verify_program.py
uv run tools/read_factory.py
```

## Intentionally not listed here

- **Tokens** (the protocol's beta betting SPL token, any "$PUMPCADE" ticker token on mainnet) — independent team-ownership of any mainnet token is not verifiable from the team's official surfaces or on-chain authority overlap. Excluded to keep this list to claims that can be reproduced from the chain alone.
- **Per-market accounts** (Market PDAs, vault token accounts, user-position PDAs) — derived per market from seeds in [`docs/protocol.md`](docs/protocol.md). Tens of thousands exist; share by derivation, not by address.
- **Mainnet protocol** — not deployed. `getAccountInfo` returns null on `api.mainnet-beta.solana.com` for #1–#5.
