# Store purchases without Google Play (summary)

The in-game real-money store opens and gives you the pack when you tap Buy,
with no Google Play, EA or Project Resurrection server, and with no
network at all (v2). Library patch. v1 confirmed in game; v2's `online`
part is untested in game.
Detailed version: [details/store-purchases-details.md](details/store-purchases-details.md) (every detailed doc is in [`details/`](details/)).

> **One APK for every GPU.** Made on the `libRealRacing3.so` of the latest
> `develified.apk` in the
> [Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997).
> The tool checks the bytes it changes and refuses a library where they
> don't match (it doesn't check the md5).

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Without it, a re-signed APK shows "sign into a valid Google Play Store
account" in the store.

## How it works

This is not purchase emulation: nothing pretends to be Google Play or EA's
server, and no fake payment or receipt is made. The patch skips the online
steps and goes straight to the game's own reward code.

A purchase in the unpatched game goes through four steps:

1. **Store opens:** the game asks Google Play for the pack list and prices.
2. **Buy:** Google Play takes the payment and returns a receipt.
3. **Check:** EA's server confirms the receipt is genuine.
4. **Award:** the game adds the Gold, cash, car or VIP to your save.

Steps 1 to 3 need servers that no longer answer. Step 4 is ordinary game
code that is still in the library. It was just never reached. Before step 2
the Buy button also runs EA's connection check, which shows a connection
error when the phone has no network (or with our Offline mode on). The
patch changes five things:

| Part | Develified behaviour | Patched |
|---|---|---|
| `open` | Opening the store fetches the pack list and your past purchases from Google Play. Offline both fail, so the store shows the Google Play error. | Both report success immediately. Google Play is never contacted. |
| `list` | The store only shows packs that Google Play confirmed and priced. Offline that list is empty. | The store shows the game's own built-in pack list. |
| `valid` | A pack can only be bought once Google Play has given it a price. | Every pack the game knows about counts as buyable. |
| `buy` | Buy starts a Google Play payment, then sends the receipt to EA's server. | Buy calls the game's award routine directly, the same one that used to run once EA approved a receipt. |
| `online` (v2) | Buy (store, Pack Card store items, the Purchase/Restore screen) first checks for a network. With none, including Offline mode, it shows a connection error and buys nothing. The store's opening does the same check when no pack is listed. | These checks are skipped: Buy and the store work with no network and no server. Restore Purchases and every other screen keep EA's check. |

EA's receipt check is not removed from the library. It is simply never
reached, because no payment is made.

## What to expect

- **Every pack is listed**, probably including old and one-time offers: the
  built-in list is no longer filtered against what EA had on sale.
- **Prices are probably blank** (not checked yet), because prices came from
  Google Play.
- **Packs arrive instantly.** The "already owned" check (which lived in the
  skipped Google Play path) no longer runs, so a pack can be bought again.
  What that does for a car you already own is untested.
- **Restore purchases** is untested. It has nothing to restore from.
- **No connection needed** (v2): Buy works in Offline mode, with no
  network, with the server down and before you have a member id. Untested
  in game.
- What you buy goes into your save on the phone. Our server keeps no
  purchase record and sends no balance, so the next sync should not undo
  it (not tested in game).
- Only the store changes. Your save changes only when you buy something.

## Steps

1. Easiest: use the ready-made combined build, see
   [patched-library.md](patched-library.md).
2. Or patch a library yourself (develified or already patched):
   ```sh
   python3 tools/rr3_mtx.py patch IN libRealRacing3.so
   python3 tools/rr3_mtx.py check libRealRacing3.so
   ```
   v2 is the default (build part `store@v2`); `--version 1` writes v1
   (`store`, without `online`). A library that already has v1 can be
   patched again to get v2.
   ```sh
   python3 tools/rr3_mtx.py patch IN OUT --version 1
   ```
3. Put it in the APK and install: [installing.md](installing.md).
4. In game: open the store, pick a pack, Buy. It arrives right away.

---

Detailed version: [details/store-purchases-details.md](details/store-purchases-details.md). Every detailed doc is in
[`details/`](details/).
