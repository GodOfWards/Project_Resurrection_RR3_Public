# Currency balances (summary)

Set your Gold, R$ and M$ balances in the save. No APK change. Confirmed in
game. Detailed version: [details/wallet-details.md](details/wallet-details.md) (every detailed doc is in [`details/`](details/)).

Based on the latest `develified.apk` from the
[Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997)
(one APK for every GPU).

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

## Steps

1. Copy `files/doc/character.2.dat` off the phone (game closed); keep the
   original. See [save-file.md](save-file.md).
2. Show the balances:
   `python3 tools/rr3_wallet.py show character.2.dat --lib LIB`
   The tools read the save key from your own lib: `--lib LIB` (your
   `libRealRacing3.so`, `.gz` fine) or `export RR3_LIB=LIB` once; a key file
   works too (`--key-file FILE` / `RR3_KEY_FILE`). Without either they use
   `game/develified-libRealRacing3.so.gz` if it is there, else stop with one
   line saying what to supply.
3. Write a copy with new balances (any of the three):
   ```sh
   python3 tools/rr3_wallet.py set character.2.dat edited.dat --gold 50000 --rd 10000000 --md 10000000
   ```
4. Rename `edited.dat` to `character.2.dat`, put it back in `files/doc/`,
   start the game.

Ready-made example: `saves/edited/character.2.dat` (Gold 50,000, R$ and M$
10,000,000).

---

Detailed version: [details/wallet-details.md](details/wallet-details.md). Every detailed doc is in
[`details/`](details/).
