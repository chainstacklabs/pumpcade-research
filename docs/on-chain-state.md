# Pumpcade on-chain state

Every value in this file is reproducible via JSON-RPC against the public Solana endpoints. Counts and balances are point-in-time reads; addresses and roles are stable. Frontend/backend state is in [frontend.md](frontend.md).

Verified: 2026-12-14 (devnet; testnet and mainnet-beta for the network-presence table). The Activity and Instruction-mix sections were measured 2026-06-18 and are kept as a record from that date. There has been no program activity to re-sample since 2026-07-02 (see [Activity](#activity-devnet)).

## Network presence

`getAccountInfo` for each protocol address on each cluster:

| Address | devnet | testnet | mainnet-beta |
|---|---|---|---|
| Program `8AELRdw1Y6fnj5GobEYFztifSNESN1RgAbPdx9DJdfxB` | present | null | null |
| ProgramData `7QEzbVUFt6kefGSVRzSr2La7B1RpkuUQFoLy2yrm6eXR` | present | null | null |
| Factory PDA `CJBhpUKdfQnK7WEL9RRkbcd1DJMocWvJFMJ2meiMxNLL` | present | null | null |
| IDL account `BBmdk3qX3dnSTczwAsCFraUEX9WoL6BhZCi9eNP943CX` | present | null | null |
| Admin wallet `E9mjFeCuvszKPmZqV8nNXBN6YX14rsqDSqFE7adaC3Gz` | present | null | null |

`getSignaturesForAddress` for the admin key on testnet and mainnet-beta returns `[]`. Devnet is the only network with deployment or activity. Re-run 2026-12-14 against `api.{devnet,testnet,mainnet-beta}.solana.com`; same result.

## Program account (devnet)

Reproduce: `uv run tools/verify_program.py`.

| Field | Value |
|---|---|
| Program ID | `8AELRdw1Y6fnj5GobEYFztifSNESN1RgAbPdx9DJdfxB` |
| Loader (owner) | `BPFLoaderUpgradeab1e11111111111111111111111` |
| Executable | true |
| ProgramData PDA | `7QEzbVUFt6kefGSVRzSr2La7B1RpkuUQFoLy2yrm6eXR` |
| Last deploy slot | 431,676,384 |
| Upgrade authority | `E9mjFeCuvszKPmZqV8nNXBN6YX14rsqDSqFE7adaC3Gz` |

The deploy slot is unchanged across observations (2026-06-01 through 2026-12-14), so the deployed BPF binary has not been replaced. The program remains upgradeable by the admin key (see [trust-model.md](trust-model.md)).

## IDL account (devnet)

| Field | Value |
|---|---|
| Address | `BBmdk3qX3dnSTczwAsCFraUEX9WoL6BhZCi9eNP943CX` |
| Owner | `8AELRdw1Y6fnj5GobEYFztifSNESN1RgAbPdx9DJdfxB` (the program) |
| Authority | `E9mjFeCuvszKPmZqV8nNXBN6YX14rsqDSqFE7adaC3Gz` (admin) |
| Account size | 3,544 bytes |

The IDL account is byte-equivalent to `pumpcade_idl.json` in this repo (`uv run tools/verify_idl.py` → `repo IDL == live IDL JSON: True`). Known discrepancies between the IDL and the program binary are documented in [protocol.md](protocol.md).

## Factory state (devnet)

Reproduce: `uv run tools/read_factory.py`. PDA seeds `["factory"]`.

| Field | Value |
|---|---|
| authority | `E9mjFeCuvszKPmZqV8nNXBN6YX14rsqDSqFE7adaC3Gz` |
| treasury | `E9mjFeCuvszKPmZqV8nNXBN6YX14rsqDSqFE7adaC3Gz` (same as authority) |
| market_count | 55,478 |
| protocol_fee_bps | 45 (0.45%) |
| creator_fee_bps | 10 (0.10%) |
| streamer_fee_bps | 45 (0.45%) |
| total fees | 100 bps (1.0%) |

`market_count` was 52,529 on 2026-06-18. The program has had no transactions since 2026-07-02, so the value above is no longer changing. The on-chain `market_id` for a given Market is the `u64` supplied as an instruction argument and is not required by the program to equal `market_count`.

## Activity (devnet)

Reproduce: `getSignaturesForAddress` with `limit=1000` on the program, then `getTransaction` for log parsing via `uv run tools/tail_logs.py`.

On 2026-12-14 the newest program signature is `5T15meLBj1…`: an admin-signed `resolve_market` at 2026-07-02 19:10 UTC. The one before it, at 19:02 UTC, is a `create_market` + `place_bet`. The newest 1,000 signatures span 2026-06-25 04:36 → 2026-07-02 19:10 UTC, with 1 failure. The table below was measured 2026-06-18, while the program was active:

| Metric | Value |
|---|---|
| Sampled signatures | 1,000 |
| Time span | ~54.5 minutes |
| Rate | ~1,100 tx/h |
| Failure rate (`err != null`) | 0.2% (2 / 1000) |

## Instruction mix (devnet)

Reproduce: scan recent signatures, decode each transaction's instructions by Anchor discriminator (see `pumpcade_idl.json` `instructions[].discriminator`).

Measured 2026-06-18, in a 1.75 h window of 2,000 sampled program transactions:

| Instruction | Discriminator (hex) | Count observed |
|---|---|---|
| `place_bet` | `de3e43dc3fa67e21` | (the majority — user-callable) |
| `claim_winnings` | `a1d7183b0eecf2dd` | observed — user-callable |
| `resolve_market` | `9b1750ad2e4a17ef` | observed — admin-signed |
| `create_market` | `67e261ebc8bcfbfe` | 23 — admin-signed (`authority` slot = `E9mj…aC3Gz` in all 23) |
| `initialize_factory` | `b3404bfa27fef0b2` | 0 (one-shot, occurred at original deploy) |
| `configure_fees` | `b460e069aeedc143` | 0 |
| `update_treasury` | `3c10f342603bfe83` | 0 |

`configure_fees`, `update_treasury`, and `initialize_factory` have not been observed in the recent window. The empirical `create_market` signer test (see [trust-model.md](trust-model.md)) confirms that non-admin signers are rejected by the program handler.

## Sampled Market (devnet)

Re-decoded 2026-12-14; every field below is unchanged.

`market_id = 48800` — derive PDA from `["market", u64_le(48800)]`, then `uv run tools/decode_market.py 48800`.

| Field | Value |
|---|---|
| Market PDA | `78PjFrPieQCai1P7itsSoDNsohx6mJVyJwqtJgLA4scD` |
| authority / creator / streamer | `E9mjFeCuvszKPmZqV8nNXBN6YX14rsqDSqFE7adaC3Gz` (all three) |
| token_mint | `GuQqYzfKHzU6kiCAqooYwbJdba9Ni77yqzP12vLYmnyc` |
| token_vault | `8Q32KStJaHL7jRnJaPPrvETCAvCzNF6XNqX9F1owctPy` |
| description | `Will BTC be higher at the end of this 1 minute round?` |
| round length | 46 s (creation_time → end_time) |
| yes_pool / no_pool | 127,710,000 / 26,730,000 |
| yes_shares / no_shares | 110,022,733 / 12,070,762 |
| total_pool | 154,440,000 |
| total_claimed | 154,439,994 |
| resolved | true |
| winning_side | YES |

This sample confirms the Market schema in [protocol.md](protocol.md): admin populates all three role fields, each Market sets its own `token_mint`, and `total_claimed` approaches `total_pool` after a fully-resolved round. It also shows **time-weighted shares** in action — `yes_shares / yes_pool` ≈ 110.02M / 127.71M ≈ 0.86, `no_shares / no_pool` ≈ 12.07M / 26.73M ≈ 0.45 — both below 1.0, as expected from the early-bet multiplier decaying toward ~0.2× (see [protocol.md → Observed economic behavior](protocol.md)).

### Payout verified (devnet)

`market_id = 55114` (resolved, NO won; market fields re-decoded 2026-12-14 and unchanged, position not re-decoded) — `uv run tools/decode_market.py 55114`, then `decode_position.py 55114 <winner>`. With `no_shares_total = 1,264,291,840` and losing `yes_pool = 3,096,720,000`, a winner holding `no_shares = 793,574` on `no_amount = 3,960,000` principal received exactly `3,960,000 + floor(793,574 × 3,096,720,000 / 1,264,291,840) = 5,903,757` (claim tx `BW6Pna…nw4g`). This is the lamport-exact check behind the payout formula in [protocol.md](protocol.md).

## Multiple markets per token (devnet)

The program enforces **no** one-market-per-token constraint. Scanned 2026-06-18 and not re-scanned. The betting mint `GuQqYzfKHzU6kiCAqooYwbJdba9Ni77yqzP12vLYmnyc` is reused across **203 markets** in the `market_id` range 54,900–55,119, with **405 pairs of time-overlapping `[creation_time, end_time]` windows** — e.g. markets 55111 and 55112 were both live and bettable for ~274 s simultaneously on that mint. Any "one active market per token" rule lives in the backend/frontend, not on-chain.
