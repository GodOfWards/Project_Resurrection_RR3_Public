# Store purchases without Google Play (detailed)

Every change `tools/rr3_mtx.py` makes, and the develified code it replaces.
Summary: [store-purchases.md](../store-purchases.md). Research notes:
[`analysis/store-purchases.md`](../../analysis/store-purchases.md).

> **One APK for every GPU.** Target: `lib/arm64-v8a/libRealRacing3.so` from
> RR3 v14.0.1, the latest `develified.apk` in the
> [Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997)
> (BuildID `2de55b89018a3c996c8ef863db591296`, develified md5
> `0e8cc145c5a8b5d9e8ee9a4cb9483793`). In `.text`, address = file offset.

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

## Develified flow

1. **Open store.** `StoreMenu` asks `MTXManager` to refresh the store
   catalog, then the player's purchases (callback 0x14f8ec0). Both go through
   EA's Nimble library to Google Play. If either fails, the store shows
   `GAMETEXT_FIRST_PARTY_ACCOUNT_ERROR_*_ANDROID` (popup 0xcd6694). This is
   what happens on a re-signed APK.
2. `MTXManager` is a singleton (pointer via GOT `0x1f6ddf0`); its
   implementation at `+0x8` is always `NimbleMTX` (0x130 bytes, vtable
   `0x1e50b30`).
3. **Product lists.** `NimbleMTX` keeps static products from game data
   (vector `+0x38`, map `+0x80`) and "validated" products (vector `+0x50`,
   map `+0xa8`). A product becomes validated, with `+0x91 = 1` and a price,
   only when its SKU is in the Google Play catalog
   (`BuildValidatedProductList` 0xb90390). The store lists validated
   products only.
4. **Buy.** `MTXManager::PurchaseStoreProduct` (0xb84344) →
   `NimbleMTX::PurchaseStoreProduct` (0xb8d6e4) queues a Google Play
   `TransactionRequest`. After Play and EA's receipt check,
   `NimbleMTX::AwardProduct` (0xb8f7b8) builds an `RR3Product` (ctor
   0xcee2e0, dtor 0xa36fec) and calls `MTXManager::AwardProduct(mgr,
   product, storeProduct, gift=0, txId, sku, state)` (0xb86174). That grants
   the pack (0xb873c0; VIP packs via `Store::giveVipServiceToCharacter`) and
   notifies the store screens (0xb84b74).

NimbleMTX vtable slots used: 4 PurchaseStoreProduct 0xb8d6e4, 5 validated
count 0xb90308, 6 static count 0xb9034c, 9 GetProductByID 0xb8fdbc,
10 validated[i] 0xb9002c, 11 static[i] 0xb90088, 12
IsTransactionInProgress 0xb9029c, 14 RefreshStoreCatalog 0xb90d8c,
16 RefreshStorePurchases 0xb9105c.

## The five parts, in the order the game reaches them

The tool applies all five by default (v2; `--parts open,buy,valid,list,online`
picks some, `--version 1` writes v1's four). The parts don't overlap, so the order they are written in doesn't
matter. `check` reports each part as patched, develified or UNRECOGNISED, and
`patch` refuses a part whose bytes are neither. Instruction bytes are shown
as stored in the file (little-endian); in `.text`, address = file offset.

What happens in game, step by step:

1. You open the store. The game calls `RefreshStoreCatalog`, then
   `RefreshStorePurchases`, and waits for each to report success.
   **Part `open`** makes both report success at once.
2. The store asks how many packs there are and for each pack in turn.
   **Part `list`** makes it read the built-in list instead of the
   Google Play-confirmed one.
3. Tapping a pack asks "is this pack buyable?". **Part `valid`** makes the
   answer yes for every known pack.
4. Tapping Buy first runs EA's connection check. **Part `online`** (v2)
   makes the Buy buttons skip it (and the store's opening, when no pack
   is listed).
5. Buy then calls `NimbleMTX::PurchaseStoreProduct`. **Part `buy`**
   replaces its Google Play code with a direct call to the award routine.

### Step 1, part `open`: catalog and purchase refresh succeed

Develified: both functions store the callback they were given, then ask Nimble
(and through it Google Play) for data. The callback only runs when the
answer comes back. On a re-signed APK the answer is a failure, so the
store shows the Google Play error.

New: the first 48 bytes (12 instructions) of each function are replaced by
a short routine that calls the callback with `true` and returns. The rest
of the develified function stays in the file but is never reached. The callback
is a `std::function<void(bool)>` passed in `x1`; its callable object
sits at `+0x20`, and calling it means calling slot `+0x30` of that
object's vtable with a pointer to the bool.

`RefreshStoreCatalog`, 0xb90d8c..0xb90dbb:

| Address | Develified bytes | Develified instruction | New bytes | New instruction | What the new line does |
|---|---|---|---|---|---|
| `b90d8c` | `ff 83 02 d1` | `sub sp, sp, #0xa0` | `fd 7b be a9` | `stp x29, x30, [sp, #-0x20]!` | new 32-byte stack frame, save frame pointer and return address |
| `b90d90` | `fd 7b 04 a9` | `stp x29, x30, [sp, #0x40]` | `fd 03 00 91` | `mov x29, sp` | frame pointer = sp |
| `b90d94` | `fc 6f 05 a9` | `stp x28, x27, [sp, #0x50]` | `20 10 40 f9` | `ldr x0, [x1, #0x20]` | x0 = the callback's callable object (std::function stores it at +0x20) |
| `b90d98` | `fa 67 06 a9` | `stp x26, x25, [sp, #0x60]` | `e0 00 00 b4` | `cbz x0, #0xb90db4` | no callback given: skip to the end |
| `b90d9c` | `f8 5f 07 a9` | `stp x24, x23, [sp, #0x70]` | `28 00 80 52` | `mov w8, #1` | w8 = 1 (true) |
| `b90da0` | `f6 57 08 a9` | `stp x22, x21, [sp, #0x80]` | `e8 43 00 39` | `strb w8, [sp, #0x10]` | store `true` in a stack byte |
| `b90da4` | `f4 4f 09 a9` | `stp x20, x19, [sp, #0x90]` | `e1 43 00 91` | `add x1, sp, #0x10` | x1 = address of that byte (the bool argument) |
| `b90da8` | `fd 03 01 91` | `add x29, sp, #0x40` | `08 00 40 f9` | `ldr x8, [x0]` | x8 = the callable's vtable |
| `b90dac` | `59 d0 3b d5` | `mrs x25, tpidr_el0` | `08 19 40 f9` | `ldr x8, [x8, #0x30]` | x8 = its `operator()(bool&&)` (vtable +0x30) |
| `b90db0` | `28 17 40 f9` | `ldr x8, [x25, #0x28]` | `00 01 3f d6` | `blr x8` | call the callback with `true` |
| `b90db4` | `f3 03 00 aa` | `mov x19, x0` | `fd 7b c2 a8` | `ldp x29, x30, [sp], #0x20` | restore the frame |
| `b90db8` | `20 a0 00 f0` | `adrp x0, #0x1f97000` | `c0 03 5f d6` | `ret` | return to the caller |

`RefreshStorePurchases`, 0xb9105c..0xb9108b (same new code; only the
`cbz` target differs because the code sits at another address):

| Address | Develified bytes | Develified instruction | New bytes | New instruction | What the new line does |
|---|---|---|---|---|---|
| `b9105c` | `ff c3 01 d1` | `sub sp, sp, #0x70` | `fd 7b be a9` | `stp x29, x30, [sp, #-0x20]!` | new 32-byte stack frame, save frame pointer and return address |
| `b91060` | `fd 7b 04 a9` | `stp x29, x30, [sp, #0x40]` | `fd 03 00 91` | `mov x29, sp` | frame pointer = sp |
| `b91064` | `f6 57 05 a9` | `stp x22, x21, [sp, #0x50]` | `20 10 40 f9` | `ldr x0, [x1, #0x20]` | x0 = the callback's callable object (std::function stores it at +0x20) |
| `b91068` | `f4 4f 06 a9` | `stp x20, x19, [sp, #0x60]` | `e0 00 00 b4` | `cbz x0, #0xb91084` | no callback given: skip to the end |
| `b9106c` | `fd 03 01 91` | `add x29, sp, #0x40` | `28 00 80 52` | `mov w8, #1` | w8 = 1 (true) |
| `b91070` | `56 d0 3b d5` | `mrs x22, tpidr_el0` | `e8 43 00 39` | `strb w8, [sp, #0x10]` | store `true` in a stack byte |
| `b91074` | `c8 16 40 f9` | `ldr x8, [x22, #0x28]` | `e1 43 00 91` | `add x1, sp, #0x10` | x1 = address of that byte (the bool argument) |
| `b91078` | `f3 03 00 aa` | `mov x19, x0` | `08 00 40 f9` | `ldr x8, [x0]` | x8 = the callable's vtable |
| `b9107c` | `20 a0 00 d0` | `adrp x0, #0x1f97000` | `08 19 40 f9` | `ldr x8, [x8, #0x30]` | x8 = its `operator()(bool&&)` (vtable +0x30) |
| `b91080` | `00 40 37 91` | `add x0, x0, #0xdd0` | `00 01 3f d6` | `blr x8` | call the callback with `true` |
| `b91084` | `f4 03 01 aa` | `mov x20, x1` | `fd 7b c2 a8` | `ldp x29, x30, [sp], #0x20` | restore the frame |
| `b91088` | `a8 83 1f f8` | `stur x8, [x29, #-8]` | `c0 03 5f d6` | `ret` | return to the caller |

New bytes, both sites:
`fd7bbea9fd030091201040f9e00000b428008052e8430039e1430091080040f9081940f900013fd6fd7bc2a8c0035fd6`.
The tool recognises develified by the first 24 bytes of each function.

Side effects: the callback now runs inside the call instead of later. The
Google Play catalog is never fetched, so `BuildValidatedProductList` never
runs and no pack gets a price (hence blank prices, and why `list` and
`valid` are needed). Restore purchases (`HandleRestorePurchases`, not
patched) is untested.

### Step 2, part `list`: show the built-in pack list

Develified: the store calls `MTXManager`, which asks `NimbleMTX` through its
vtable for the number of validated packs (slot 5) and for validated pack
number i (slot 10). Offline that list is empty, so the store would show
nothing.

New: slots 5 and 10 point at slots 6 and 11, which return the same things
for the built-in (static) list. The vtable is in `.data.rel.ro`, whose
bytes in the file are zero: the loader fills each slot from an
`R_AARCH64_RELATIVE` entry in `.rela.dyn`. Each entry is 24 bytes:
`r_offset` (where to write, 8 bytes), `r_info` (type 0x403 = 1027 =
`R_AARCH64_RELATIVE`, 8 bytes), `r_addend` (the value to write, 8
bytes). Only the `r_addend` changes:

| Entry at file offset | r_offset (slot) | Changed bytes (file offset) | Develified r_addend | New r_addend |
|---|---|---|---|---|
| `0x9c710` | `0x1e50b68` (slot 5, count) | `0x9c720`..`0x9c727` | `08 03 b9 00 00 00 00 00` = 0xb90308, validated count | `4c 03 b9 00 00 00 00 00` = 0xb9034c, static count |
| `0x9c788` | `0x1e50b90` (slot 10, pack i) | `0x9c798`..`0x9c79f` | `2c 00 b9 00 00 00 00 00` = 0xb9002c, validated[i] | `88 00 b9 00 00 00 00 00` = 0xb90088, static[i] |

So in the file only one byte changes per entry: `08`→`4c` at `0x9c720`
and `2c`→`88` at `0x9c798`.

### Step 3, part `valid`: every known pack is buyable

Develified: `MTXManager`'s two "is this pack buyable?" functions (0xb84368 and
0xb84384) first check that the pack exists (`cbz`, unknown packs return
false), then read the byte at `StoreProduct+0x91`. That byte is set to 1
only when Google Play returns a price for the pack, so offline it is 0 and
the answer is no.

New: the byte read is replaced by "w8 = 1". The next two develified
instructions (`cmp w8, #0` / `cset w0, ne`) turn that into a true
result.

| Address | Develified bytes | Develified instruction | New bytes | New instruction | What the new line does |
|---|---|---|---|---|---|
| `b8436c` | `28 44 42 39` | `ldrb w8, [x1, #0x91]` | `28 00 80 52` | `mov w8, #1` | treat the pack as priced by Google Play |
| `b843a4` | `08 44 42 39` | `ldrb w8, [x0, #0x91]` | `28 00 80 52` | `mov w8, #1` | same, in the second check |

### Step 4, part `online` (v2, issue #634): no connection check

Develified: before it calls `MTXManager::PurchaseStoreProduct`, each Buy
button calls EA's connection check `0xcd80c0(showPopup = 1, callback)`.
The check reads game-mode feature 24 (on in normal play), the community
gate `0x1416554` (always 1 in develified) and the Cloudcell reachability
state (`[[GOT 0x1f6d5d0]]` vfunc +0x98, then +0x18). When the state is
**1 (no network)** it shows `GAMETEXT_PROMPT_CONNECTION_ERROR` /
`GAMETEXT_ERROR_INTERWEB_CONNECTION_FAIL`, calls the callback and returns
0, and the caller skips the purchase. Otherwise it returns 1 at
`0xcd81b4` (`mov w0, #1`, then the shared return) without calling the
callback. The state is 1 on a phone with no network and always with
Offline mode on (`rr3_offline.py` H3 makes the getter return 1), so in
both cases Buy did nothing.

The same check runs when the store opens with no pack listed
(`0xee62dc`: when both product counts are 0 it calls `0xee6540`, which
calls `0xcd80c0`). With part `list` the count is the built-in list's, so
this only matters if that list is empty.

New: each call becomes `mov w0, #1`, the check's own "online" result. The
callback object built on the stack before the call is still destroyed by
the caller's develified code after it, as when the develified check
succeeds.

| Address | Develified bytes | Develified instruction | New bytes | New instruction | Where |
|---|---|---|---|---|---|
| `ee4e9c` | `89 cc f7 97` | `bl 0xcd80c0` | `20 00 80 52` | `mov w0, #1` | store Buy; result in `w22` (`ee4ea8`), purchase at `ee4f24` |
| `a09098` | `0a 3c 0b 94` | `bl 0xcd80c0` | `20 00 80 52` | `mov w0, #1` | Purchase/Restore screen (`0xa08ff0`), button `BTN_PURCHASE`; result in `w21`, purchase at `a0911c` |
| `af0618` | `aa 9e 07 94` | `bl 0xcd80c0` | `20 00 80 52` | `mov w0, #1` | store item purchase (Pack Card, `frontend2/StoreItem`); result in `w21`, purchase from `af06a8` |
| `ee63b4` | `63 00 00 94` | `bl 0xee6540` | `20 00 80 52` | `mov w0, #1` | store opening with no pack listed: open anyway |

Not changed: Restore Purchases (`0xa09170`, `0xa04f2c` Early Access,
`0xe5b050` PackScreen) keeps the check. It has nothing to restore offline.
Every other caller of `0xcd80c0` (about 40: Community, Support, web pages,
race teams, cloud saves, OMP) keeps it too.

What was checked and has no server dependency (static, 2026-11-10): the
built-in pack list is the local file `data/mtsk.bin.nct` (tag `mtxs`,
static data loader `0x13dd928` → `[0x1f95c70]+0x68`); `open`'s two
refreshes, `valid` and `buy` make no request; `MTXManager::AwardProduct`
(`0xb86174`) grants the pack locally (`0xb873c0`), sends a game event
(`0xd2827c`) and notifies the store screens. The other callers of
`PurchaseStoreProduct` (`0xa36ec8`, `0xa684d0`, `0x13ef9b8`, `0x14f97cc`)
have no connection check.

### Step 5, part `buy`: award the pack directly

Develified: `NimbleMTX::PurchaseStoreProduct` (0xb8d6e4) logs the request,
looks up the store product (`GetProductByID`, slot 9, static map) into
`x23`, and calls the buyable check. From 0xb8d7a8 it then: branches to the
error popup if the pack isn't buyable; asks whether another transaction is
in progress (slot 12) and logs a refusal if so; otherwise builds a
`TransactionRequest` for Google Play and queues it. The pack is only
awarded much later, after Google Play and EA's receipt check, by
`NimbleMTX::AwardProduct` (0xb8f7b8), which builds an `RR3Product` and
calls `MTXManager::AwardProduct`.

New: the 92 bytes (23 instructions) at 0xb8d7a8..0xb8d803 do what
`NimbleMTX::AwardProduct` does, right away: build the `RR3Product`, call
`MTXManager::AwardProduct`, destroy the product, then jump to the develified end
of the function at 0xb8d8dc. The develified code after 0xb8d803 up to 0xb8d8dc
(the rest of the transaction queueing) is no longer reached. Registers on
entry: `x19` = this (`NimbleMTX`), `x20` = SKU string, `x23` = store
product or null.

| Address | Develified bytes | Develified instruction | New bytes | New instruction | What the new line does |
|---|---|---|---|---|---|
| `b8d7a8` | `40 04 00 36` | `tbz w0, #0, #0xb8d830` | `57 04 00 b4` | `cbz x23, #0xb8d830` | no store product found: take the develified error path |
| `b8d7ac` | `68 02 40 f9` | `ldr x8, [x19]` | `ff 03 05 d1` | `sub sp, sp, #0x140` | reserve 0x140 bytes of stack |
| `b8d7b0` | `e0 03 13 aa` | `mov x0, x19` | `e0 83 00 91` | `add x0, sp, #0x20` | x0 = where to build the RR3Product (sp+0x20) |
| `b8d7b4` | `08 31 40 f9` | `ldr x8, [x8, #0x60]` | `e1 62 02 91` | `add x1, x23, #0x98` | x1 = store product +0x98 (string) |
| `b8d7b8` | `00 01 3f d6` | `blr x8` | `e2 42 00 91` | `add x2, x23, #0x10` | x2 = store product +0x10 (string) |
| `b8d7bc` | `00 04 00 36` | `tbz w0, #0, #0xb8d83c` | `e3 0a 40 b9` | `ldr w3, [x23, #8]` | w3 = store product id (+0x8) |
| `b8d7c0` | `63 32 40 b9` | `ldr w3, [x19, #0x30]` | `c8 82 05 94` | `bl #0xcee2e0` | build the RR3Product (same call NimbleMTX::AwardProduct makes) |
| `b8d7c4` | `a1 c7 ff d0` | `adrp x1, #0x483000` | `ff 7f 00 a9` | `stp xzr, xzr, [sp]` | sp+0x00..0x0f = 0: an empty std::string at sp ... |
| `b8d7c8` | `02 c0 ff 90` | `adrp x2, #0x38d000` | `ff 0b 00 f9` | `str xzr, [sp, #0x10]` | ... sp+0x10..0x17 = 0 (24 bytes in total) |
| `b8d7cc` | `21 70 0d 91` | `add x1, x1, #0x35c` | `08 9f 00 90` | `adrp x8, #0x1f6d000` | x8 = page of the GOT entry for the MTXManager singleton |
| `b8d7d0` | `42 88 1f 91` | `add x2, x2, #0x7e2` | `08 f9 46 f9` | `ldr x8, [x8, #0xdf0]` | x8 = address of the singleton pointer |
| `b8d7d4` | `40 00 80 52` | `mov w0, #2` | `00 01 40 f9` | `ldr x0, [x8]` | x0 = MTXManager (arg 0: this) |
| `b8d7d8` | `97 06 00 91` | `add x23, x20, #1` | `e1 83 00 91` | `add x1, sp, #0x20` | arg 1: the RR3Product |
| `b8d7dc` | `d5 47 14 94` | `bl #0x109f730` | `e2 03 17 aa` | `mov x2, x23` | arg 2: the store product |
| `b8d7e0` | `89 02 40 39` | `ldrb w9, [x20]` | `e3 03 1f 2a` | `mov w3, wzr` | arg 3: gift = 0 |
| `b8d7e4` | `28 0b 40 39` | `ldrb w8, [x25, #2]` | `e4 03 00 91` | `mov x4, sp` | arg 4: txId = empty string |
| `b8d7e8` | `20 03 40 79` | `ldrh w0, [x25]` | `e5 03 14 aa` | `mov x5, x20` | arg 5: SKU string, as passed to PurchaseStoreProduct |
| `b8d7ec` | `8a 0a 40 f9` | `ldr x10, [x20, #0x10]` | `e6 03 00 91` | `mov x6, sp` | arg 6: state = empty string |
| `b8d7f0` | `b6 c2 ff f0` | `adrp x22, #0x3e4000` | `61 e2 ff 97` | `bl #0xb86174` | MTXManager::AwardProduct: grants the pack, notifies the store screens |
| `b8d7f4` | `3f 01 00 72` | `tst w9, #1` | `e0 83 00 91` | `add x0, sp, #0x20` | x0 = the RR3Product |
| `b8d7f8` | `d6 f6 28 91` | `add x22, x22, #0xa3d` | `fd a5 fa 97` | `bl #0xa36fec` | destroy it (RR3Product destructor) |
| `b8d7fc` | `00 1d 70 b3` | `bfi x0, x8, #0x10, #8` | `ff 03 05 91` | `add sp, sp, #0x140` | free the 0x140 bytes |
| `b8d800` | `e3 02 8a 9a` | `csel x3, x23, x10, eq` | `37 00 00 14` | `b #0xb8d8dc` | jump to the develified end of PurchaseStoreProduct (unlock, return) |

New bytes:
`570400b4ff0305d1e0830091e1620291e2420091e30a40b9c8820594ff7f00a9ff0b00f9089f009008f946f9000140f9e1830091e20317aae3031f2ae4030091e50314aae603009161e2ff97e0830091fda5fa97ff03059137000014`.

The stack layout used: `sp+0x00`..`0x17` the empty string, `sp+0x20`..
the `RR3Product` (its destructor touches fields up to `+0xf8`, so 0x120
bytes are reserved for it). The stack stays 16-byte aligned and is restored
before the jump.

Notes:
- The award now runs inside the Buy call. In develified it ran later, from a
  Nimble callback. Tested in game: the store screen returns to normal.
- `NimbleMTX::AwardProduct` also checked "already owned" (0xb93a14) and
  special-cased product type 0x21 before calling `MTXManager::AwardProduct`.
  Both are skipped, so a non-consumable pack can be bought again. The
  effect on an already owned car is untested.
- The names `gift`, `txId` and `state` for arguments 3, 4 and 6 are
  inferred from the develified caller: `gift` != 0 takes a "Community
  Management" path in `MTXManager::AwardProduct`, and 4 and 6 are strings
  the develified caller filled from the transaction. Passing 0 and empty strings
  worked in game.
- How the bytes were made: the code was written in assembly and assembled
  with `llvm-mc -triple=aarch64`. The `adrp` was encoded by hand
  (`08 9f 00 90`, page delta 0x13e0 from 0xb8d000 to 0x1f6d000), the same
  value the develified `adrp x23` at 0xb8d77c uses with another register.

## All bytes changed

| Range | Size | Part |
|---|---|---|
| `0x9c720`..`0x9c727` | 8 | list |
| `0x9c798`..`0x9c79f` | 8 | list |
| `0xb8436c`..`0xb8436f` | 4 | valid |
| `0xb843a4`..`0xb843a7` | 4 | valid |
| `0xb8d7a8`..`0xb8d803` | 92 | buy |
| `0xb90d8c`..`0xb90dbb` | 48 | open |
| `0xb9105c`..`0xb9108b` | 48 | open |
| `0xa09098`..`0xa0909b` | 4 | online |
| `0xaf0618`..`0xaf061b` | 4 | online |
| `0xee4e9c`..`0xee4e9f` | 4 | online |
| `0xee63b4`..`0xee63b7` | 4 | online |

None of these overlap the Time Trial or drive point patches.

## Commands

```sh
python3 tools/rr3_mtx.py check LIB
python3 tools/rr3_mtx.py patch IN OUT [--parts open,buy,valid,list,online] [--version 1|2]
python3 tools/tests/rr3_mtx_test.py
```

`check` reads v1 and v2. `contents()` (for `rr3_build.py patches`): all five
parts `store@v2`, v1's four `store`, anything else `store=part+part`.

`IN` may be gzipped.

## Status

v2 (`online`, issue #634): untested in game. Expected: Buy gives the pack
with Offline mode on, with no network, with the server down and with no
member id.

v1:

CONFIRMED in game 2026-10-07: the store opens and a bought pack is granted.
Build tested: Time Trial `best` + all four parts, md5
`f93bd117d02aacf59fc02b65be704423` (project files
`patched/libRealRacing3-v0.2.0-b05.so.gz`). PR #19.
