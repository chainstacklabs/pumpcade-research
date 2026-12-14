# Pumpcade handlers — reversed from bytecode

Per-handler reverse of the deployed program, continuing the walkthrough in
[README.md](README.md). All facts here come from the rbpf disassembly
(`agave-ledger-tool program disassemble`) cross-checked against live devnet
transactions. The headline finding is the **error-enum offset** (below), which
supersedes the "6013 is a mislabel" note in [`../docs/protocol.md`](../docs/protocol.md).

Verified 2026-06-24 (devnet). Program `8AELRdw1…dfxB`, deploy slot `431676384`.
Function numbers are specific to this deploy.

## Handler → function map

Anchor wraps each instruction in a trampoline that logs `Instruction: <Name>` and
calls the real handler. Found by mapping each log string to its loader, then its
call target:

| Instruction | Trampoline | Handler | Reads clock |
|---|---|---|---|
| `initialize_factory` | function_6112 | function_10506 | — |
| `configure_fees` | function_6256 | function_7058 | — |
| `update_treasury` | function_6352 | (shared ctx) | — |
| `create_market` | function_6472 | function_7179 | ✅ |
| `place_bet` | function_6736 | function_7516 | ✅ |
| `resolve_market` | function_6876 | function_8542 | ✅ |
| `claim_winnings` | function_6997 | function_8730 | — |

## create_market — two undeclared arguments

The IDL lists 5 args (`market_id u64`, `description string`, `end_time i64`,
`creator pubkey`, `streamer pubkey`). Tracing the Borsh deserializer
(function_6472) shows the program reads **two more** after them:

```
+0   market_id     u64
+8   description   string (4-byte len + bytes)
...  end_time      i64
...  creator       pubkey (32)
...  streamer      pubkey (32)
...  is_custom     bool      ← NOT in IDL  (validated 0/1, else Borsh InvalidBool)
...  duration      i64       ← NOT in IDL
```

Confirmed by decoding a live instruction (market 55360, 154 bytes): the 9 trailing
bytes were `00 0000000000000000` = `is_custom=false`, `duration=0`. For the
dominant auto-created markets these are zero and `end_time` is authoritative;
`is_custom`/`duration` are the "custom market" path. This is the source of the
"8–9 trailing bytes" anomaly in protocol.md — it's exactly `bool(1) + i64(8) = 9`.

Validations (all in function_7179, with source lines from the embedded panic
locations):

| Code | `src/lib.rs` | Check |
|---|---|---|
| 6000 | :74 | `description.len() <= 200` |
| 6001 | :79 | `end_time` in the future |
| 6002 | :82 | if `is_custom`, `duration > 0` ("Expected duration must be positive") |

## The error-enum offset (supersedes the protocol.md "mislabel" note)

`6002` is the key. The IDL labels 6002 `InvalidAmount` ("invalid bet amount"),
but the binary throws 6002 for the **duration** check, and `place_bet` validates
its bet amount with **6003**. Reading the message-lookup table (function_22168,
each arm a `(ptr, len)` pair) plus every handler's stored codes shows why: the
binary's enum contains **one extra variant the IDL omits** —
`ExpectedDurationMustBePositive` at index 2 — so **every code from 6002 up is
shifted +1** relative to the published IDL.

| Binary | Message (from the binary) | IDL says this code is | Thrown by |
|---|---|---|---|
| 6000 | Description is too long | DescriptionTooLong | create |
| 6001 | End time must be in the future | InvalidEndTime | create |
| **6002** | **Expected duration must be positive for custom markets** | *(absent)* | create |
| 6003 | Invalid bet amount | InvalidAmount (6002) | place |
| 6004 | Market has already been resolved | MarketResolved (6003) | place |
| 6005 | Market has ended, no more bets allowed | MarketEnded (6004) | place |
| 6006 | Market has already been resolved* | MarketAlreadyResolved (6005) | resolve |
| 6007 | Market has not ended yet | MarketNotEnded (6006) | resolve |
| 6008 | Market has not been resolved yet | MarketNotResolved (6007) | claim |
| 6009 | Winnings have already been claimed | AlreadyClaimed (6008) | claim |
| 6010 | User has no winning position | NoWinningPosition (6009) | claim |
| 6011 | Invalid payout amount | InvalidPayout (6010) | claim |
| 6012 | Math overflow | MathOverflow (6011) | (checked arith) |
| 6013 | **Unauthorized** | Unauthorized (6012) | admin auth + claim ownership |
| 6014 | No one bet on the winning side | NoWinningBets (6013) | claim |
| 6015 | Insufficient funds in vault to pay all winners | InsufficientVaultFunds (6014) | claim |
| 6016 | Total fees cannot exceed 10% | FeesTooHigh (6015) | configure_fees |
| 6017 | Invalid treasury account | InvalidTreasury (6016) | update_treasury |
| 6018 | Invalid creator account | InvalidCreator (6017) | create |
| 6019 | Invalid streamer account | InvalidStreamer (6018) | create |

\* Same message as 6004; the IDL also gives `MarketResolved` and `MarketAlreadyResolved` one text.

**Consequence:** any client that maps error codes by the on-chain IDL mislabels
everything ≥ 6002. The "`6013` shows as `Unauthorized` but the IDL says
`NoWinningBets`" observation (trust-model.md) isn't a mislabel — binary `6013` *is*
`Unauthorized` (the IDL's 6012), shifted up one by the inserted variant.

## resolve_market — a bare admin assertion

Confirmed by decoding a live instruction: **9 bytes** (discriminator + one
`winning_side` bool) and **3 accounts** (market, factory, admin) — **no oracle
account, no price feed, no proof**. Guards: 6006 (already resolved), 6007 (not
ended yet). Resolution is purely whatever bool the factory authority signs; the
"oracle" lives entirely off-chain.

## claim_winnings — guards around the verified payout

Payout math was confirmed to the lamport earlier (see protocol.md):
`payout = principal + floor(winning_shares × losing_pool / total_winning_shares)`.
The handler (function_8730) gates it with: 6008 (market resolved), 6009 (already
claimed), 6010 (has a winning position), 6011 (payout valid), **6013
(Unauthorized — the position must belong to the caller)**, 6014 (someone bet the
winning side), and **6015 (vault has enough to pay)**. The 6015 path means a claim
can fail if the vault is short — relevant to a solvency audit.

## admin handlers

`configure_fees` (function_7058) enforces the 10% cap → 6016. The four admin
instructions share a `require_keys_eq!(factory.authority, authority)` check that
raises **6013/Unauthorized** (attributed to the `factory` account) — the binding
the IDL never declares, enforced in the handler. `initialize_factory` is
additionally protected by Anchor's `init` constraint (the factory PDA is already
allocated, so re-init fails in `system_program::allocate`).

## Reproduce

```bash
# disassemble (see README step 4), then:
grep -nE "stw .*, 6[0-9]{3}$" $W/disasm.txt        # every error code + line → enclosing function
# decode a live instruction's bytes to confirm a layout (see verify_multiplier.py for the RPC pattern)
```
