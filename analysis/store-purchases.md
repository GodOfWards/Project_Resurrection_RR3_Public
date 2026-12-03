# Real-money store purchases (libRealRacing3.so v14.0.1)

Based on the latest develified.apk from the Project Resurrection Discord. Part
of Project Resurrection's work; not affiliated with Electronic Arts. Addresses apply to that
build only (one APK for every GPU). Tool: `tools/rr3_mtx.py`.

## Develified flow

- Opening the store: `StoreMenu` asks MTXManager to refresh the store catalog
  and then the player's purchases (`bug_20274::RefreshStoreCatalog subsync
  finished. bSuccess = %d`, callback at 0x14f8ec0). Each refresh goes through
  Nimble to Google Play. If either fails, the store shows
  `GAMETEXT_FIRST_PARTY_ACCOUNT_ERROR_*_ANDROID` ("sign into a valid Google
  Play Store account", popup 0xcd6694). That's what happens on the
  re-signed APK.
- MTXManager (`ndSingleton`, pointer via GOT 0x1f6ddf0) holds its
  implementation at +0x8: always `NimbleMTX` (0x130 bytes, vtable 0x1e50b30).
- NimbleMTX keeps static products from game data (vector +0x38, map +0x80)
  and "validated" products (vector +0x50, map +0xa8). A static product
  becomes validated, with `+0x91 = 1` and a price, only when its SKU appears
  in the Google Play catalog (`BuildValidatedProductList`, 0xb90390). The
  store lists validated products only.
- Buy: `MTXManager::PurchaseStoreProduct` (0xb84344) ->
  `NimbleMTX::PurchaseStoreProduct(id, sku, x)` (0xb8d6e4) checks `+0x91`,
  then queues a `TransactionRequest` for Google Play. After Play and EA's
  receipt check (`ValidateWithCloudcell`), `NimbleMTX::AwardProduct`
  (0xb8f7b8) builds an `RR3Product` (ctor 0xcee2e0, dtor 0xa36fec) and calls
  `MTXManager::AwardProduct(mgr, product, storeProduct, gift=0, txId, sku,
  state)` (0xb86174). That grants the pack (0xb873c0, VIP via
  `Store::giveVipServiceToCharacter`) and notifies listeners (0xb84b74).

## NimbleMTX vtable (0x1e50b30, slot: address)

4 PurchaseStoreProduct 0xb8d6e4, 5 validated count 0xb90308, 6 static count
0xb9034c, 9 GetProductByID 0xb8fdbc, 10 validated[i] 0xb9002c, 11 static[i]
0xb90088, 12 IsTransactionInProgress 0xb9029c, 14 RefreshStoreCatalog
0xb90d8c, 16 RefreshStorePurchases 0xb9105c.

## Patch (rr3_mtx.py)

| part  | site | change |
|-------|------|--------|
| open  | 0xb90d8c, 0xb9105c | call the `std::function<void(bool)>` callback with true, return |
| buy   | 0xb8d7a8..0xb8d804 | build RR3Product from the store product, call MTXManager::AwardProduct directly, continue at develified tail 0xb8d8dc |
| valid | 0xb8436c, 0xb843a4 | `ldrb w8, [xN, #0x91]` -> `mov w8, #1` |
| list  | .rela.dyn addends at file 0x9c720, 0x9c798 | vtable slots 5/10 -> 6/11 (static list) |

Buy code (at 0xb8d7a8; x19 = this, x20 = sku, x23 = store product):

```
cbz  x23, 0xb8d830            ; unknown product -> develified error path
sub  sp, sp, #0x140
add  x0, sp, #0x20            ; RR3Product
add  x1, x23, #0x98
add  x2, x23, #0x10
ldr  w3, [x23, #0x8]
bl   0xcee2e0
stp  xzr, xzr, [sp]           ; empty std::string at sp
str  xzr, [sp, #0x10]
adrp x8, 0x1f6d000
ldr  x8, [x8, #0xdf0]
ldr  x0, [x8]                 ; MTXManager
add  x1, sp, #0x20
mov  x2, x23
mov  w3, wzr
mov  x4, sp
mov  x5, x20
mov  x6, sp
bl   0xb86174
add  x0, sp, #0x20
bl   0xa36fec
add  sp, sp, #0x140
b    0xb8d8dc
```

Status 2026-10-07: CONFIRMED in game by Tom (store opens, a purchase is
granted). Test build: tt-until-best-v2 + all four parts
(`patched/libRealRacing3-v0.2.0-b05.so.gz` in the project files).

## Offline: EA's connection check before Buy (2026-11-10, issue #634)

Report: the store skip didn't work without a connection to our servers.
Static research on the develified lib:

- Buy sites call the connection check `0xcd80c0(showPopup, callback)` before
  `MTXManager::PurchaseStoreProduct`: store Buy `0xee4e9c` (purchase
  `0xee4f24`), Purchase/Restore screen `0xa08ff0` (`BTN_PURCHASE`, check
  `0xa09098`, purchase `0xa0911c`; `BTN_RESTORE` check `0xa09170`), store
  item Pack Card `0xaf0618` (`frontend2/StoreItem`). The store opening
  `0xee62dc` calls `0xee6540` (which calls `0xcd80c0`) only when both product
  counts are 0.
- `0xcd80c0`: game-mode feature 24 → community gate `0x1416554` (1 in
  develified) → reachability state (`[[GOT 0x1f6d5d0]]` +0x98 → +0x18). State 1
  (no network) → connection error popup, callback, return 0. Otherwise return
  1 at `0xcd81b4` without calling the callback. State 1 = phone offline, or
  Offline mode (`rr3_offline.py` H3). With the server down or no member while
  the phone has a network, the check passes.
- No server on the rest of the path: the static pack list is
  `data/mtsk.bin.nct` (tag `mtxs`, loader `0x13dd928` → `[0x1f95c70]+0x68`;
  `NimbleMTX::Initialise` waits for it via `0x13dfa54` when not loaded yet);
  `MTXManager::AwardProduct` grants locally. Restore paths (`0xa04f2c` Early
  Access, `0xe5b050` PackScreen, `0xa09170`) also check, and are left alone.
- Purchase callers without a check: `0xa36ec8`, `0xa684d0`, `0x13ef9b8`,
  `0x14f97cc` (the last after a "CLOUDCELL" MTX-implementation compare that
  refreshes the catalog first; `open` makes that succeed).

Fix: `rr3_mtx.py` v2 part `online`, `mov w0, #1` at `0xee4e9c`, `0xa09098`,
`0xaf0618` and `0xee63b4` (docs/details/store-purchases-details.md).
