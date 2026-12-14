# Pumpcade trust model

Derived from `pumpcade_idl.json`, JSON-RPC against devnet, and empirical instruction-submission tests. Only consequences observable from program state, IDL, or runtime behavior — no off-chain narrative. The signer-test transactions below are devnet txs that still resolve.

Verified: 2026-12-14 (devnet) for the authority overlap: upgrade authority via `verify_program.py`, IDL authority via `verify_idl.py`, and Factory authority/treasury via `read_factory.py`. The signer tests below were run 2026-06-18 and not re-run, because this refresh was read-only.

## Authority overlap

A single key — `E9mjFeCuvszKPmZqV8nNXBN6YX14rsqDSqFE7adaC3Gz` — holds five distinct authorities at once:

| Authority | Where it's stored | Verified by |
|---|---|---|
| Program upgrade | `ProgramData.upgrade_authority` | `getAccountInfo` on `7QEzb…6eXR` |
| IDL rewrite | IDL account authority field | `getAccountInfo` on `BBmdk…943CX` |
| Factory configuration | `Factory.authority` | `getAccountInfo` on `CJBhp…xNLL` |
| Fee receiver | `Factory.treasury` | same account, same field |
| Handler-enforced signer for `create_market` | program handler code | empirical submission test (see below) |

The same key has also been observed as `creator`, `streamer`, and `authority` on a sampled Market (see [on-chain-state.md](on-chain-state.md)).

## Instructions whose `authority` slot is filled by the admin key

Across a recent 1.75 h sample of program transactions on devnet, every observed call to `create_market` (n = 23) had `E9mj…aC3Gz` in the `authority` slot. `resolve_market` is observed only with the same key in the same role; `configure_fees`, `update_treasury`, and `initialize_factory` have no recent observed calls. `place_bet` and `claim_winnings` use a different signer slot (`user`) and are populated by external wallets.

## Handler-enforced authorization on admin instructions

The IDL declares each admin instruction's `authority` account as `signer: true` but specifies no `relations`, `has_one`, or `address` constraint binding it to `factory.authority`. The program enforces the binding inside the instruction handler. Empirically verified for four of the five admin instructions, all using the same non-admin test signer `5PjYxCerxUxz5viVCNFy63v1FKJX8rwEYjgLRBAoxWvp` on devnet:

| Instruction | Custom code | Program log | Tx |
|---|---|---|---|
| `create_market` | 6013 | `AnchorError caused by account: factory. Error Code: Unauthorized. Error Number: 6013.` | [`32FL1TMw…fA7h`](https://explorer.solana.com/tx/32FL1TMw7sFLumEme5Bi2wjA3SXt6EkTgTbkGiZv5z91E53heVcYQdouRiMfGJ9TcphhyAewYcZ9MRqBfvw6fA7h?cluster=devnet) |
| `resolve_market` | 6013 | `AnchorError caused by account: factory. Error Code: Unauthorized. Error Number: 6013.` | [`58cXpknJ…WoDU`](https://explorer.solana.com/tx/58cXpknJH3uLLReih5PgDj8C19sbHmpZbYBRShaZ4wrQcAScfGwV2Tn7nJpdwh2zmtkRuoq4soxWUoBJBkGrWoDU?cluster=devnet) |
| `configure_fees` | 6013 | `AnchorError caused by account: factory. Error Code: Unauthorized. Error Number: 6013.` | [`2GJCYA1v…byaf`](https://explorer.solana.com/tx/2GJCYA1vYh8EBdU4Djjbxkqnu8do5kf3LDtnLHNkT9p3mzxfrYg9wCdq939B3kWVgHQhfoamPSoxLqh8yFoYbyaf?cluster=devnet) |
| `update_treasury` | 6013 | `AnchorError caused by account: factory. Error Code: Unauthorized. Error Number: 6013.` | [`5WvD4tnJ…X8oF`](https://explorer.solana.com/tx/5WvD4tnJQ5Y3yEtcnpdBLXhjHcQ5roKQhwLqt8LX6xMqV1qYGSYRrhHCDomfbNeZA5Wj9ofXTYyYfKdcgkbfX8oF?cluster=devnet) |

All four log lines have identical wording — same custom error code (6013), same Anchor error label (`Unauthorized`), same account attribution (`factory`). The IDL lists 6013 as `NoWinningBets` because it omits one error variant at 6002, so every binary code ≥ 6002 is the IDL code + 1: binary 6013 is the IDL's 6012 `Unauthorized`. Full table in [`../reverse-engineering/handlers.md`](../reverse-engineering/handlers.md).

Three facts follow from this set of transactions:

1. The constraint is enforced inside each instruction handler, not by Anchor's account-validation layer. If it were declared in the IDL, the runtime error would be raised by the Anchor constraint check, not by a program-custom code at handler depth.
2. The same custom code (6013) and the same Anchor error label (`Unauthorized`) is shared across all four handlers — suggesting a single shared check (e.g., a `require_eq!(factory.authority, ctx.accounts.authority.key())` invoked in each instruction body), not four independent checks.
3. The Anchor account attribution is `factory` rather than `authority` — consistent with the check being formulated as "the `authority` argument matches the value stored on the `factory` account".

### `initialize_factory` — different failure mode

`initialize_factory` could not be tested against a non-admin signer because the factory PDA is already allocated. Submitting the instruction (with any signer) triggers the Anchor `init` constraint on the `factory` account, which invokes `system_program::allocate` on the already-occupied PDA:

```
Program log: Instruction: InitializeFactory
Program 11111111111111111111111111111111 invoke [2]
Allocate: account Address { address: CJBhpUKdfQnK7WEL9RRkbcd1DJMocWvJFMJ2meiMxNLL, base: None } already in use
Program 11111111111111111111111111111111 failed: custom program error: 0x0
Program 8AELRdw1Y6fnj5GobEYFztifSNESN1RgAbPdx9DJdfxB failed: custom program error: 0x0
```

Tx: [`2qDVaH5m…A6wP`](https://explorer.solana.com/tx/2qDVaH5mJBaDH8tdstbncNkejZ7xVz6DY5LyHJwo5qJX4M5LJcCdoYQQvk14ykP69L6NVRY6cm4SfbgfgSmfA6wP?cluster=devnet)

The instruction is therefore protected against re-initialization by Anchor's account-init mechanism rather than by a handler signer check. A second `initialize_factory` is structurally impossible for any signer as long as the Factory PDA remains allocated.

## Properties determined by the program code

Independent of the admin key, these properties hold as long as the program is not upgraded:

- **No on-chain oracle proof.** `resolve_market`'s only IDL argument is `yes_wins: bool`. The IDL defines no oracle account, no signed commitment, and no challenge window.
- **No refund instruction.** No IDL instruction refunds bettors. Error 6014 (`NoWinningBets`, IDL 6013: no one bet on the winning side) is terminal.
- **No protocol-wide token.** `Market.token_mint` is per-market; the program does not require a privileged mint.
- **No structured events.** The IDL `events` array is empty; consumers must parse `Program log:` strings (see [protocol.md](protocol.md)).

## Pull-payment

Resolution and payout are separate instructions. `resolve_market` writes `winning_side` and `resolved = true` onto the Market and moves zero funds. Each winner subsequently calls `claim_winnings` to transfer their share from the vault, gated by `UserPosition.claimed`. The vault is not auto-distributed.
