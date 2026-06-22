"""Fetch the N most recent program transactions and print parsed Pumpcade log lines.

The program emits human-readable logs, not structured events, so following
activity means parsing these strings — this tails them live.
Usage: uv run tools/tail_logs.py [count]   # default 20
"""

import sys

from _rpc import PROGRAM_ID, devnet_url, rpc

KEEP_PREFIXES = ("Bet placed", "Market ", "Winnings claimed", "Fees configured", "Factory initialized")


def main(argv: list[str]) -> int:
    count = int(argv[1]) if len(argv) > 1 else 20
    url = devnet_url()
    sigs = rpc(url, "getSignaturesForAddress", [str(PROGRAM_ID), {"limit": count}])
    if not sigs:
        print("no signatures returned")
        return 1
    for s in sigs:
        sig = s["signature"]
        slot = s["slot"]
        err = s.get("err")
        tx = rpc(
            url,
            "getTransaction",
            [sig, {"maxSupportedTransactionVersion": 0, "encoding": "json"}],
        )
        if tx is None:
            print(f"{slot} {sig[:16]}… (pruned)")
            continue
        logs = tx.get("meta", {}).get("logMessages", []) or []
        notable = [
            ln.removeprefix("Program log: ")
            for ln in logs
            if ln.startswith("Program log: ") and any(ln[len("Program log: "):].startswith(p) for p in KEEP_PREFIXES)
        ]
        status = "ok" if err is None else f"ERR {err}"
        print(f"slot={slot} sig={sig[:16]}… {status}")
        for ln in notable:
            print(f"  · {ln}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
