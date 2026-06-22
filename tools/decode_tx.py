"""Dump a tx's program instruction (discriminator, accounts, signers) and SPL
token balance deltas.

The general-purpose receipt reader — confirms what an instruction actually
did and where tokens moved (e.g. the 1% fee on a bet, or an unauthorized-signer reject).
Usage: uv run tools/decode_tx.py <sig>
"""

import sys

import base58

from _rpc import PROGRAM_ID, devnet_url, rpc


def main(argv: list[str]) -> int:
    sig = argv[1]
    url = devnet_url()
    tx = rpc(url, "getTransaction", [sig, {"maxSupportedTransactionVersion": 0, "encoding": "jsonParsed"}])
    if tx is None:
        print("pruned/none")
        return 1
    msg = tx["transaction"]["message"]
    acct_keys = [a["pubkey"] if isinstance(a, dict) else a for a in msg["accountKeys"]]
    signers = [a["pubkey"] for a in msg["accountKeys"] if isinstance(a, dict) and a.get("signer")]
    print(f"slot={tx['slot']} err={tx['meta'].get('err')}")
    print(f"signers: {signers}")

    # program instruction data (first 8 bytes = discriminator)
    for ins in msg["instructions"]:
        pid = ins.get("programId")
        if pid == str(PROGRAM_ID):
            raw = base58.b58decode(ins.get("data", ""))
            print(f"  prog ix disc={raw[:8].hex()} datalen={len(raw)} accounts={ins.get('accounts')}")

    # token balance deltas
    pre = {b["accountIndex"]: b for b in tx["meta"].get("preTokenBalances", [])}
    post = {b["accountIndex"]: b for b in tx["meta"].get("postTokenBalances", [])}
    idxs = sorted(set(pre) | set(post))
    print("token deltas (accountIndex | owner | mint | pre -> post | delta):")
    for i in idxs:
        p = pre.get(i)
        q = post.get(i)
        owner = (q or p).get("owner")
        mint = (q or p).get("mint")
        pa = int(p["uiTokenAmount"]["amount"]) if p else 0
        qa = int(q["uiTokenAmount"]["amount"]) if q else 0
        acct = acct_keys[i] if i < len(acct_keys) else "?"
        print(f"  [{i}] {acct} owner={owner} mint={mint[:8]} {pa} -> {qa} (Δ{qa-pa:+d})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
