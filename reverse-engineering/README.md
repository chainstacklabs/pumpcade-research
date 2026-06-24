# Reversing the Pumpcade program

Pumpcade's source isn't published. This is a hands-on tutorial for recovering
what it does from the **deployed bytecode** — ending with the exact `place_bet`
share-multiplier curve, a formula the IDL never declares.

## TL;DR — what we learned (and what to do about it)

**Provenance tags:** `[RE]` = established *only* by this bytecode reverse (new).
`[prior]` = already documented before this work (see [`../docs`](../docs)).
`[prior+RE]` = was already known; the reverse independently re-confirmed it.

**The betting edge:**

- `[RE]` **You get full shares for the first ~10% of a market's life, then they
  fall off a cliff.** Bet early and your tokens convert to shares 1-for-1; bet late
  and you get as little as a fifth of that. For a 1-minute market the "full value"
  window is the **first ~6 seconds** (~30s for a 5-minute one). *(Pumpcade's own
  docs already describe this shape — a full-value early window decaying to a ~0.2×
  floor; see the note below. What's new here is the **exact** multiplier function,
  recovered from the binary and confirmed against live on-chain bets.)*
- `[RE]` **Inside that early window, timing doesn't matter — information does.**
  Every bet in the head window mints the same shares, so there's no penalty for
  waiting a few seconds to read the opening odds and the price feed before
  committing. Sniping is about being *informed*, not *first*.
- `[RE]` **After the window, share value drops quadratically — fast.** By the
  halfway point you already get under half the shares of an early bet, and a late
  bet is penalized twice (fewer shares *and* you're diluting a crowded side). Only
  bet late if you're nearly certain of the outcome.
- `[RE]` **The chain already tells you the true odds.** Every bet logs its exact
  multiplier and shares, so you can read a market's real state from logs — no
  guessing. (Our `quote_market.py` estimates this; it should use the real formula
  below instead, which it now can.)

**The risks to size around:**

- `[prior+RE]` **Whoever holds the admin key decides who wins — by hand, with no
  oracle, no proof, and no refunds.** Resolution is one bool the admin signs
  (re-confirmed here by decoding a live `resolve_market`: 3 accounts, no oracle).
  Treat counterparty risk as the main risk: cap how much you put in any single
  market.
- `[prior+RE]` **The program can be rewritten at any time by one key, with no
  warning** (re-confirmed from the ProgramData account: mutable, one upgrade
  authority). The curve, the fee, even the payout logic could change in an upgrade.
  Watch for upgrades and re-check before trading; `verify_multiplier.py` flags it
  if the curve ever stops matching.
- `[prior]` **Claim your winnings promptly.** It's pull-payment — unclaimed funds
  sit at risk, and an upgrade could change how claiming works.

**The gotchas if you're building on it:**

- `[RE]` **The published interface (IDL) is wrong about error codes** from 6002 up
  — off by one, because the live program has an extra error the IDL omits. Use the
  corrected table in [handlers.md](handlers.md), or your bot will mislabel every
  failure. (E.g. a "market already resolved" error is really "market ended.")
  *(Prior work flagged the single `6013` case as an unexplained mislabel; the
  reverse showed it's a systematic +1 shift and produced the full corrected map.)*
- `[RE]` **A vault-shortfall error on a claim should never happen** — the vault
  math is exact by design. If you ever see it, that market's accounting is broken;
  stay away from it.
- `[prior+RE]` **There's a flat 1% fee on every bet**, taken before your stake
  enters the pool (re-confirmed from the `÷10000` bps math). No spread, but 1% per
  bet — frequency is what costs you.

**The formula** — the **exact** multiplier function is `[RE]`; the time-decay
*shape*, the 1% fee, and the floor-payout shape were `[prior]` (and Pumpcade's own
docs describe the shape — see the note below):

```
ratio = (end_time - now) / (end_time - creation_time)   # how much of the window is left
multiplier = 1.0                          if ratio >= 0.9   # the flat "full value" head
           = 0.8 * (ratio / 0.9)**2 + 0.2 otherwise         # quadratic decay to a 0.2 floor
shares = floor( bet_amount * 0.99 * multiplier )            # 0.99 = after the 1% fee
```

> **Note — Pumpcade documents the shape, not the formula.** Pumpcade's own docs
> ([docs.cade.market → Parimutuel Markets](https://docs.cade.market/mechanics/parimutuel-markets))
> describe the time-weighting — a full-value early window decaying to a ~0.2× floor —
> and the payout formula. What this walkthrough adds is the **exact** multiplier
> function above (the precise functional form isn't published), recovered from
> bytecode and verified against live bets in Step 6.

The rest of this doc is *how* we recovered all of that from raw bytes.

---

**Who this is for.** You've used Solana over RPC — you call `getAccountInfo`,
`getTransaction`, you know an account has an owner and a `data` blob. This picks
up exactly there and goes one layer down each step: *bytes you already fetch →
an executable file → CPU instructions → the one function that prices a bet*.

**The one idea to carry the whole way:** on Solana a "program" is just an
account whose `data` is a compiled program instead of state. Everything here is
reading that `data` more and more closely.

Verified 2026-06-23 on devnet. Program `8AELRdw1Y6fnj5GobEYFztifSNESN1RgAbPdx9DJdfxB`,
deploy slot `431676384`. The concrete addresses/function numbers below belong to
*this* deploy; an upgrade changes the numbers but not a single technique.

**Tools:** `solana` CLI and `agave-ledger-tool` (both ship with the Solana
install), plus `readelf`/`strings`/`grep`. Scratch dir for artifacts (nothing is
committed — it all regenerates):

```bash
W=$(mktemp -d)
```

---

## Step 1 — A program is an account (two of them, actually)

**Question:** when you `getAccountInfo` a program ID, what's in there — and where
does the code live?

**Background.** Upgradeable programs are stored as *two* accounts. The address
you call (the **program account**) is a tiny stub; it only holds a pointer to a
second **ProgramData account** that carries the actual bytecode plus the upgrade
authority. That indirection is what lets a program be upgraded while its ID stays
fixed.

**Run** — read the program account the same way you already do, just decoded:

```bash
solana account 8AELRdw1Y6fnj5GobEYFztifSNESN1RgAbPdx9DJdfxB --url devnet --output json
```

**See** (abridged):

```json
"owner": "BPFLoaderUpgradeab1e11111111111111111111111",
"data": ["AgAAAF8aTVdwDIPhHUah...", "base64"]
```

**Read it.** The `owner` is the upgradeable loader, not the team — on Solana the
*owner program* is who's allowed to change an account's bytes, so only the loader
can rewrite code. Base64-decode `data` and the first 4 bytes are `02 00 00 00` =
tag **2 = "Program"**; the next 32 bytes are the ProgramData pubkey. That's the
pointer. Follow it:

```bash
solana account 7QEzbVUFt6kefGSVRzSr2La7B1RpkuUQFoLy2yrm6eXR --url devnet --output json
# tag 3 = "ProgramData", then: deploy slot 431676384, upgrade authority E9mj…aC3Gz, then the ELF
```

Now dump the executable (the loader strips the 45-byte ProgramData header for you):

```bash
solana program dump 8AELRdw1Y6fnj5GobEYFztifSNESN1RgAbPdx9DJdfxB $W/pumpcade.so --url devnet
# Wrote program to …/pumpcade.so   (~423 KB)
```

**You learned:** the program ID → ProgramData → ELF chain, and that this deploy
is **mutable** (a non-null upgrade authority = one key can swap all 423 KB).
*Next question: what kind of file is that 423 KB blob?*

---

## Step 2 — The blob is an ELF, and its symbol table is a capability list

**Question:** before reading any code, what can this program even do?

**Background.** The dump is an **ELF** — the same container format as a Linux
`.so`, split into *sections* (`.text` = code, `.rodata` = constant data). A
program can't do I/O on its own; it asks the runtime via **syscalls**. The ELF's
dynamic symbol table lists exactly which syscalls it imports — so it's a
ready-made inventory of the program's powers.

**Run:**

```bash
readelf -h $W/pumpcade.so          # ELF header
readelf --dyn-syms -W $W/pumpcade.so
```

**See** (abridged):

```
Machine:  <unknown>: 0x107          Entry point: 0x12430        [stripped]
...
FUNC  entrypoint            ← the single function the runtime calls
UND   sol_get_clock_sysvar  ← reads the on-chain time
UND   sol_invoke_signed_rust← calls another program (CPI), e.g. SPL token transfer
UND   sol_memcmp_           ← byte compare (dispatch + authority checks)
UND   sol_sha256 / sol_*_program_address  ← hashing / PDA derivation
```

**Read it.** Three facts jump out:
- **`Machine 0x107` (=263) is sBPF**, Solana's eBPF dialect. Generic tools say
  "unknown" because normal Linux eBPF is 247 — remember this in Step 4.
- **`[stripped]`** means function *names* are gone. The hard part of everything
  below is "which anonymous function is `place_bet`?"
- **`entrypoint`** is the only export: every instruction enters here and is
  dispatched internally.
- The **`UND` syscalls are a behavior profile** read for free. `sol_get_clock_sysvar`
  alone tells us the program reads time — which is the seed of the whole
  time-weighted-shares mechanic we're hunting.

**You learned:** it's sBPF, it's stripped, and it reads the clock. *Next: the
human-readable hints hiding in `.rodata`.*

---

## Step 3 — Strings: free intel from a stripped binary

**Question:** names are gone — what readable clues survive?

**Background.** Even stripped binaries keep their string *literals* (log
messages, error text) in `.rodata`. In Rust/Anchor programs these are unusually
chatty.

**Run:**

```bash
strings -n 6 $W/pumpcade.so | grep -iE 'bet placed|multiplier|duration|future'
```

**See:**

```
Bet placed:  tokens ( net after  fees) on  (multiplier: , shares: )
Expected duration must be positive for custom markets
End time must be in the future
```

**Read it.** Two genuinely useful discoveries:
- The first line is `place_bet`'s **log template, and it prints the multiplier
  and shares** — i.e. the value we want to reverse is emitted on every bet. Hold
  that thought; it's how we'll *prove* our answer in Step 6.
- `Expected duration must be positive for custom markets` is an error the **IDL
  doesn't list** — proof the program takes a `custom_duration` argument the
  published interface hides.

For Step 5 we'll need where a string *lives*. In `.rodata` the file offset is the
load address, so:

```bash
grep -abo "Instruction: PlaceBet" $W/pumpcade.so   # → 0x598dc  (a breadcrumb)
```

**You learned:** the multiplier is *logged* (empirical ground truth exists), and
the binary admits a hidden argument. *Next: turn the `.text` bytes into
instructions.*

---

## Step 4 — From bytes to instructions (and why the tool matters)

**Question:** how do we read `.text` as code, and why isn't one disassembler
enough?

**Background.** A **disassembler** maps raw bytes back to CPU instructions. sBPF
is tiny: 11 registers (`r0` return, `r1`–`r5` args, `r10` stack frame), mostly
fixed 8-byte instructions. Two opcodes matter for us: `lddw` (load a 64-bit
constant — how addresses/numbers get into a register) and `call` (invoke a
function or syscall).

**Run — the obvious tool first:**

```bash
llvm-objdump -d --triple=bpfel $W/pumpcade.so | head
```

**See:**

```
r3 = *(u64 *)(r2 + 0x8)
call 0x93ba              ← looks like an address, but 0x93ba isn't 8-aligned…
```

**Read it.** `llvm-objdump` decodes instructions but **mis-shows `call`
targets**. In sBPF a `call`'s operand is a *key into the loader's function
registry*, not a raw address — so you can't follow calls, which is fatal for
tracing logic. (We had to pass `--triple=bpfel` at all because of the `0x107`
machine type from Step 2.)

**Run — the right tool** (`agave-ledger-tool` wraps the real rbpf disassembler,
which knows the registry):

```bash
agave-ledger-tool program disassemble $W/pumpcade.so > $W/disasm.txt
```

**See:**

```
function_6736:
    ...
    call function_7516          ← calls now resolve to real functions
    syscall sol_get_clock_sysvar← syscalls are named
    lddw  r1, 0x10005921f       ← a .rodata address (VM base 0x1_0000_0000 + offset)
```

**Read it.** Now `call function_<N>` resolves (where `N` is the instruction index
the function starts at), syscalls are named, and `lddw` of a `.rodata` address
shows as `0x100000000 + offset` (the `0x1…` prefix is just rbpf's memory map for
program data). This is a graph we can actually walk.

**You learned:** disassembly basics, and that resolving `call`/`syscall` targets
is the capability that makes the rest possible. *Next: walk the graph to
`place_bet`.*

---

## Step 5 — Find `place_bet`, then the formula inside it

**Question:** which anonymous function prices a bet, and what's the math?

**Background.** Anchor wraps each instruction in a small **trampoline** that logs
`Instruction: <Name>` and then calls the real handler. So we don't grep for a
name (there are none) — we **pivot off behavior**. Only time-dependent code
reads the clock, and from Step 2 there's exactly one clock syscall.

**Run — locate the single clock read and trace outward:**

```bash
grep -n "sol_get_clock_sysvar" $W/disasm.txt          # → inside function_31457 (a Clock::get wrapper)
grep -nE "call function_31457$" $W/disasm.txt          # → who reads time (handlers)
# the trampoline that loads the "Instruction: PlaceBet" string (VM 0x100000000+0x598dc)
# calls exactly one of those — that handler is place_bet (function_7516 here).
```

**Read it.** Three handlers read the clock (create/place/resolve all care about
time); the one reached from the `PlaceBet` trampoline is our target. You've now
gone from 43,000 instructions to one ~1,000-instruction function — by *reasoning
about behavior*, not by reading linearly.

**Run — find the curve's constants.** A multiplier between 0.2 and 1.0 means
*fractions*, and sBPF has **no hardware floats** — so the program uses IEEE-754
`f64` constants fed to software-float helpers. Search for their bit patterns:

```bash
grep -nE "0x3fc999999999999a|0x3fe999999999999a|0x3feccccccccccccd|0x3ff0000000000000" $W/disasm.txt
```

**See / decode** (each hex is a `f64`):

| bits | value | role |
|---|---|---|
| `0x3fc999999999999a` | 0.2 | floor |
| `0x3fe999999999999a` | 0.8 | range |
| `0x3feccccccccccccd` | 0.9 | threshold |
| `0x3ff0000000000000` | 1.0 | ceiling |

**Read it.** Reading the block — convert two integers to `f64`, divide, compare
to `0.9`, then multiply/multiply/add with `0.8` and `0.2` — reconstructs:

```
ratio = (end_time - now) / (end_time - creation_time)   # fraction of the window left
multiplier = 1.0                          if ratio >= 0.9
           = 0.8 * (ratio / 0.9)**2 + 0.2 otherwise
shares = floor(net_after_fee * multiplier)
```

A flat `1.0x` for the first ~10% of the window, then a **quadratic** decay to the
`0.2x` floor at the deadline. (The fee path is separate, integer math: `0x2710` =
10000-bps scale, total fee 100 bps = 1%, taken before the pool credit.)

**You learned:** Anchor's dispatch shape, behavior-based function ID, and that a
float-free VM still does float math via helpers. *But a hand-read of soft-float
helpers is a hypothesis — so prove it.*

---

## Step 6 — Verify against the chain (don't trust the read — test it)

**Question:** is that formula actually right?

**Background.** Step 3 found that every bet **logs** its multiplier and shares.
So we have ground truth: pull real bets, reconstruct `ratio` from the Market they
touched, and check our quadratic against `shares / net`. We also score a *linear*
model as a control — if the quadratic is right, linear should visibly fail.

**Run:**

```bash
uv run reverse-engineering/verify_multiplier.py -n 12
```

**See:**

```
  ratio  logged    quad  linear  exact=sh/net  match
  0.071    0.21   0.205   0.257       0.20504  OK
  0.143    0.22   0.220   0.314       0.22016  OK
  0.238    0.26   0.256   0.390       0.25599  OK
  1.000    1.00   1.000   1.000       1.00000  OK
```

**Read it.** `quad` matches the exact `shares/net` to three decimals across the
whole range; `linear` is off by 25–50% in the middle. The hypothesis from Step 5
is confirmed, and the obvious-but-wrong linear guess is *rejected* by data — not
by argument.

**You learned:** the scientific half of reversing. A disassembly read is a claim;
an on-chain prediction that holds is evidence.

---

## What you walked away with

Starting from `getAccountInfo`, you recovered — from public bytecode, no source —
the program's **capabilities** (Step 2 syscalls), a **hidden argument** the IDL
omits (Step 3), the **exact bet-pricing curve** (Steps 5–6), the **fee** (1%,
upfront), and the **trust posture** (mutable; one upgrade key). And a practical
trading takeaway: the true per-bet multiplier is right there in the `Bet placed:`
logs — `quote_market.py`'s pool-ratio estimate isn't needed and overstates shares
late in a round.

**Going further.** The same techniques applied to the other six handlers —
including the two arguments `create_market` hides and an error-enum that's
shifted +1 from the published IDL — are written up in [handlers.md](handlers.md).

**Honest limits.** `agave-ledger-tool` names functions by address, not purpose —
identification stays manual. The soft-float helper identities were *inferred* and
then confirmed in Step 6, not proven from the helper bodies. Everything is pinned
to deploy slot `431676384`; re-dump after any upgrade.
