# Currency balances (detailed)

How Gold, R$ (Race Dollars) and M$ (Motorsport Dollars) are stored and
exactly what `tools/rr3_wallet.py` changes. Summary: [wallet.md](../wallet.md).
Save format basics: [save-file-details.md](save-file-details.md).

Based on the latest `develified.apk` from the
[Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997)
(one APK for every GPU).

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

## Fields

Each currency (`m_Gold`, `m_RDollars`, `m_MDollars`) has several values
under `m_CurrencyWallet.<currency>.<field>[EHV].nValue`. Known fields:
`m_Balance`, `m_TotalPurchased`, `m_TotalAntiCheat`, `m_TotalEarnedToday`.
Earned/Spent/Gifted totals exist too; their keys are not known.

## Record layout (decrypted)

```
<field id u16 BE> 00 01   05   00 00 00 08   <8 bytes>
 \___ id with bit 15 set: 4-byte key ___/  type 5 (blob), length 8, value
```

Wallet field ids are above 0x8000 (Gold balance = 42469 = `0xA5E5` in the
reference save), so the id takes 4 bytes. The value is a byte blob of
length 8.

## Value encoding

value = u64 little-endian, XORed byte by byte with a key that depends only
on the field kind. The same key is used for Gold, R$ and M$, and in every
save seen.

| Field | Key (hex) |
|---|---|
| `m_Balance` | `d46bca1c965efcc5` |
| `m_TotalPurchased` | `d5b509a691596229` |
| `m_TotalAntiCheat` | `334635a6e8d8309f` |
| `m_TotalEarnedToday` | `006536282f591af3` |

Verified: the `m_Balance` key decodes the reference save to exactly the
balances shown in game (M$ 23,651, R$ 2,073,113, Gold 1,511).

## What `set` does, step by step

1. Load and decrypt the save.
2. Look up the field id of
   `m_CurrencyWallet.<currency>.m_Balance[EHV].nValue` in the name table.
3. Search for the record pattern above with that id. It must occur exactly
   once, otherwise the tool stops ("could not uniquely locate").
4. Write the new value XOR the Balance key into the 8 value bytes.
5. If the balance went **up**, add the same difference to
   `m_TotalPurchased` (same way, with its key). The earlier third-party
   editor did this too, so the totals stay consistent with the balance.
   Lowering a balance leaves `m_TotalPurchased` alone.
6. Recompute the checksum (last byte), re-encrypt, write the output.
7. Print the balances read back from the result.

Values are fixed size, so nothing else moves: setting all three currencies
changes 16 bytes plus the checksum.

## Commands

```sh
python3 tools/rr3_wallet.py show FILE
python3 tools/rr3_wallet.py set IN OUT [--gold N] [--rd N] [--md N]
```

```
gold  balance=       1,511 purchased=           0
rd    balance=   2,073,113 purchased=           0
md    balance=      23,651 purchased=           0
```

## How it was found

1. Compared a save edited by a third-party tool (`saves/outdated/`, it
   decodes to Gold 21,065, R$ 5,675,004, M$ 3,007,269) with the untouched
   original. The edit had raised the balances and `m_TotalPurchased`
   (R$ +5,000,000, M$ +15,000,000, Gold +26,774).
2. Decoded the 8-byte values with one XOR key per field kind and confirmed
   the Balance key against an in-game screenshot of the reference save.
3. First edited save had no effect in game: the checksum was missing
   (PR #1). Added the checksum fix (PR #2); confirmed working in game on
   2026-10-07.
