"""Fetch live IDL account, decompress, verify instructions/accounts/errors/events/seeds.

The on-chain IDL is admin-rewritable; this fetches it live and checks it
still matches the repo copy — the drift tripwire behind every fact in protocol.md.
Usage: uv run tools/verify_idl.py
"""

import base64
import hashlib
import json
import pathlib
import struct
import zlib

from solders.pubkey import Pubkey

from _rpc import devnet_url, get_account

IDL_ACCT = Pubkey.from_string("BBmdk3qX3dnSTczwAsCFraUEX9WoL6BhZCi9eNP943CX")

acc = get_account(devnet_url(), IDL_ACCT)
raw = base64.b64decode(acc["data"][0])
print(f"owner: {acc['owner']}")
print(f"account size: {len(raw)} bytes")
disc = raw[:8]
authority = Pubkey(raw[8:40])
data_len = struct.unpack_from("<I", raw, 40)[0]
print(f"disc: {disc.hex()}")
print(f"authority: {authority}")
print(f"data_len(u32): {data_len}")
comp = raw[44:44+data_len]
idl = json.loads(zlib.decompress(comp))

print(f"\nname={idl.get('name')} version={idl.get('version')} spec={idl.get('metadata',{}).get('spec') or idl.get('spec')}")
print(f"description={idl.get('metadata',{}).get('description') or idl.get('description')}")

# Anchor discriminator helper
def anchor_disc(name):
    return hashlib.sha256(f"global:{name}".encode()).digest()[:8].hex()

print("\n=== INSTRUCTIONS ===")
for ix in idl["instructions"]:
    d = ix.get("discriminator")
    dh = bytes(d).hex() if d else anchor_disc(ix["name"])
    args = [(a["name"], a["type"]) for a in ix.get("args", [])]
    print(f"{ix['name']:20} disc={dh} args={args}")

print("\n=== ACCOUNTS (types) ===")
types = {t["name"]: t for t in idl.get("types", [])}
for ac in idl.get("accounts", []):
    print(f"\n-- {ac['name']} --")
    # accounts may inline fields or reference types
    t = ac.get("type") or types.get(ac["name"], {}).get("type")
    if t and "fields" in t:
        for f in t["fields"]:
            print(f"  {f['name']}: {f['type']}")
    else:
        print("  (fields in types[]):")
        tt = types.get(ac["name"], {}).get("type", {})
        for f in tt.get("fields", []):
            print(f"  {f['name']}: {f['type']}")

print("\n=== ERRORS ===")
for e in idl.get("errors", []):
    print(f"  {e['code']} {e['name']}: {e.get('msg','')!r}")

print(f"\n=== EVENTS === count={len(idl.get('events',[]))}: {[e.get('name') for e in idl.get('events',[])]}")

# compare to repo json
repo = json.loads(pathlib.Path(__file__).resolve().parent.parent.joinpath("pumpcade_idl.json").read_text())
print(f"\nrepo IDL == live IDL JSON: {repo == idl}")
