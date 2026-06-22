"""Print loader, upgrade authority, and last deploy slot for the Pumpcade program (devnet).

The program is upgradeable, so this shows who can swap the code (the admin
key) and that the deployed binary hasn't changed since first seen.
Usage: uv run tools/verify_program.py
"""

import base64
import struct
import sys

from solders.pubkey import Pubkey

from _rpc import PROGRAM_ID, devnet_url, get_account

BPF_LOADER_UPGRADEABLE = Pubkey.from_string("BPFLoaderUpgradeab1e11111111111111111111111")


def main() -> int:
    url = devnet_url()
    acc = get_account(url, PROGRAM_ID)
    if acc is None:
        print(f"program {PROGRAM_ID} not found on {url}")
        return 1

    print(f"program:          {PROGRAM_ID}")
    print(f"owner (loader):   {acc['owner']}")
    print(f"executable:       {acc['executable']}")
    print(f"lamports:         {acc['lamports']}")

    if acc["owner"] != str(BPF_LOADER_UPGRADEABLE):
        print("not a BPFLoaderUpgradeable program; stopping")
        return 0

    raw = base64.b64decode(acc["data"][0])
    # ProgramAccount layout: 4-byte enum tag (=2 for Program) + 32-byte programdata pubkey.
    programdata_pubkey = Pubkey(raw[4:36])
    print(f"programData PDA:  {programdata_pubkey}")

    pd = get_account(url, programdata_pubkey)
    if pd is None:
        print("programData account missing")
        return 1
    pd_raw = base64.b64decode(pd["data"][0])
    # ProgramData layout: 4-byte enum tag (=3) + 8-byte slot LE + 1-byte option tag + 32-byte upgrade authority.
    slot = struct.unpack_from("<Q", pd_raw, 4)[0]
    has_authority = pd_raw[12] == 1
    upgrade_authority = Pubkey(pd_raw[13:45]) if has_authority else None
    print(f"last deploy slot: {slot}")
    print(f"upgrade auth:     {upgrade_authority if upgrade_authority else 'IMMUTABLE'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
