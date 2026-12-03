# Party Play (detailed)

How Party Play decides who can play, what the community `Party_Play.apk`
changes, and the debug menu entries that already exist. Research only: no
patch yet, and nothing here is tested in game (static reading of the lib).
Summary: [party-play.md](../party-play.md). This is also the research note
(no separate `analysis/` copy).
Issue: [#126](https://github.com/GodOfWards/Project-Real-Resurrection-RR3/issues/126).

Based on the latest `develified.apk` from the
[Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997)
(one APK for every GPU; `libRealRacing3.so` v14.0.1, the same lib as
`game/develified-libRealRacing3.so.gz`, md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`).
Addresses are virtual and for that build only.

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

## Scope (decided 2026-10-21)

Stay true to what Party Play does: **one device, one screen split 2–4 ways,
each player on their own game controller**, AI opponents optional. Two phones
racing each other on their own screens is not Party Play. That is online
multiplayer, tracked separately in
[#86](https://github.com/GodOfWards/Project-Real-Resurrection-RR3/issues/86).

## What the game text says

`game/text/decrypted/text_en.txt`: "Race using Bluetooth controllers in
4-player local split-screen multiplayer on Android!" (ANDROID PARTY PLAY).
The screen without enough controllers shows `GAMETEXT_MORE_CONTROLLERS_TITLE` /
`_TEXT` ("Connect another controller to begin Party Play", "2-4 game
controllers are required for Party Play."). There is also a Wi-Fi host/join
variant (`GAMETEXT_PARTY_PLAY_HOST`, `_JOIN`, `_LOBBY`, "PARTY PLAY (WIFI)",
"Connect with an Apple device or a game controller to join"), which looks like
the Apple TV version (`AppleTvPartyPlay`, `AppleTVBluetoothControllerScreen`).
There, iPhones/iPads joined over Wi-Fi/Bluetooth only as **controllers**
("This app uses Bluetooth to allow iOS devices to be used a game
controller"). The race still ran and was drawn on the Apple TV alone. The
Android lib still has some of that code's log strings
(`Nearby AppleTVBluetoothControllerScreen::ConnectedToHost`,
`::OnBluetoothDisconnected`, `::HandleRemoteMessage`); whether any of it
works on Android is unknown.

## The community `Party_Play.apk`

Tom's `Party_Play.apk` opens Party Play from the main menu's Community icon
(the group of people). Its arm64 `libRealRacing3.so` (md5
`efe4cf2d0297f6e1c72d65d1f003902e`) has the same BuildID and size as develified and
differs in **4 bytes** only:

| Address | Develified | Party_Play.apk |
|---|---|---|
| 0xf1d69c | `adrp x1, 0x417000` | `adrp x1, 0x404000` |
| 0xf1d6a0 | `add x1, x1, #0x5e4` | `add x1, x1, #0xc10` |

The case at 0xf1d698 passes a screen name to 0x14a7f90 (opens a screen by
name). Develified passes `CommunityScreen` (0x4175e4). The mod passes
`PartyPlayLocalScreen` (0x404c10). So the mod only repoints a button; it
doesn't touch the controller check. The APK also has a 32-bit lib (md5
`62b76ff615498f8665cc18e3158a1daa`), not compared with anything.

## Classes

| Class | RTTI | Vtable (first function) | Layout XML |
|---|---|---|---|
| `FrontEnd2::PartyPlayLocalScreen` | 0x1e815f0 | 0x1e81308 | `PartyPlayLocal.xml` (0xe618b0) |
| `FrontEnd2::PartyPlayLocalScreenNew` | 0x1e81a70 | 0x1e816c8 | `party_play/PartyPlayNew_Screen.xml` (0xe6a728) |
| `SplitScreenMode` (game mode) | 0x1ea8dc0 | 0x1ea8bd8 | - |

Both screens override slots 0, 1 (destructors), 21, 66 and 67. Slot 21
(0xe6198c / 0xe6a7dc) is the controller count handler below.
`SplitScreenMode`'s constructor (0x103a518) stores the lap count at `+0x24`
(see [analysis/libRealRacing3.so.md](../../analysis/libRealRacing3.so.md)).

## Player count: real controllers or forced

Every Party Play reader uses the same pattern (here 0xe6198c):

```
ldr  x8, [GOT 0x1f6d5d8] ; ldr x8,[x8] ; ldr x8,[x8,#0x1818]   ; controller manager
blr  [vtable +0x18]                                           ; w0 = controllers
ldr  x9, [GOT 0x1f6d670] ; +0x14e78                           ; tweakable 713 value
ldr  x10, [x9,#8] ; ldr w10,[x10] ; str w10,[x9]              ; refresh from backing var
cmp  w10, #0 ; csel w21, w10, w8, gt                          ; n = force > 0 ? force : controllers
cmp  w21, #2 ; b.lt ...                                       ; < 2: "connect another controller"
```

- Tweakable **713** = `TWEAKABLE_PARTYPLAY_FORCE_PLAYERS` (named in the
  tweakable table setup at 0x1445124..0x1445148). Tweakables are 0x78-byte
  entries at `[GOT 0x1f6d670]`. Value at `+0x40`, pointer to its backing
  variable at `+0x48`. Setter 0x1460c48(id, value) writes both.
- Controller manager: object at global `[GOT 0x1f6d5d8]+0x1818`. The Java
  `ControllerManager.ControllerConnectedJNI` (0x12aa450) reports into it.
  Vfunc +0x18 gives the count for the screens and `SplitScreenMode`. The
  main menu reader uses vfunc +0x10 (difference unknown).
- Readers of tweakable 713 (the `mov w?,#0x4e78; movk #1,lsl#16` sites):

| Site | Function | Use |
|---|---|---|
| 0xe619cc | `PartyPlayLocalScreen` slot 21 (0xe6198c) | `n >= 2` shows the race settings, else the controller message; per-slot widgets for `n > 0/1/2` |
| 0xe6a824 | `PartyPlayLocalScreenNew` slot 21 (0xe6a7dc) | stores `n` at `+0x28c`, refreshes layout (0xe672b4) when it changes |
| 0x103a264 | `SplitScreenMode` | `n` players for the race; next it reads byte global+0x16e82 (Enable AI Opponents) |
| 0x103a9f0 | `SplitScreenMode` | `n > 0` check |
| 0xa44468 | main menu, near the `BTN_PARTY_PLAY` refs (0xa4396c..0xa44404) | `n >= 2` shows an element (0x10bd3d8), else hides it (0x10bd5f0). Probably the Party Play button |
| 0xe1938c, 0xe573f0 | not read yet | - |

## Debug menu entries (already in the lib)

The EA debug menu ([debug-menu.md](../debug-menu.md)) has a **Party Play**
category. Labels from `_INIT_48` (array 0x1f9d6d8), handlers from the table at
0x1e78b70:

| Item | Label | Handler | Does |
|---|---|---|---|
| 256 | Force 1 Player | 0xa73c08 | tweakable 713 = 1 |
| 257 | Force 2 Players | 0xa73c14 | 713 = 2 |
| 258 | Force 3 Players | 0xa73c20 | 713 = 3 |
| 259 | Force 4 Players | 0xa73c2c | 713 = 4 |
| 260 | Force Zero Players | 0xa73bfc | 713 = 0 (back to real controllers) |
| 261 | Force Num Players | 0xe3c770 | 713 = number from a dialog (0x107edcc) |
| 262 | Force Max Players | 0xa73c38 | 713 = 22 |
| 263 | Force AI Drivers | 0xa74608 | byte global+0x16e81 = 1 |
| 264 | Enable AI Opponents: | 0xa74628 | toggles byte global+0x16e82 |
| 265 | AI Opponent Count: | 0xa7464c | dword global+0x16e84 = picked value (0..0x27) |

(global = `[GOT 0x1f6d5d8]`.) There's also a "Gamepads" category: Find
Controllers, Print inputs, Reload Joystick Config.

## Entry point: which button opens it

**Now (Tom, 2026-11-09): the Community screen's second Facebook button
(Invite Facebook Friends, case 0xd6d510), relabelled PARTY PLAY**, with
`rr3_community.py` v2 ([community-screen-details.md](community-screen-details.md)
§6.6; untested in game). The Instagram button, decided 2026-10-21 (#145)
and confirmed 2026-11-05 (#126), became Join our Discord instead; the
recipe below is the same call. The Community icon approach
below (`Party_Play.apk`; also written up by hand in
[RR3_PartyPlay_Patch_Documentation.md](../RR3_PartyPlay_Patch_Documentation.md),
PR #240) is superseded. Its click case (0xd6d73c) becomes the same `OpenScreen(+0x158,
"PartyPlayLocalScreen")` call, 20 bytes in place; bytes in
[community-screen-details.md](community-screen-details.md#4-instagram-button-to-party-play).
The options that were considered:

- **Community icon** (as `Party_Play.apk`): one case in the main-menu button
  switch (0xf1d698), 4 bytes. The Community screen probably needs EA's
  servers, so little is lost (not checked).
- **The game's own button**: the main menu shows an element when `n >= 2`
  (0xa44440, near the `BTN_PARTY_PLAY` refs). If that is a Party Play button,
  forcing 2 players or connecting 2 controllers may be enough, with no button
  repurposed.
- A Wi-Fi option would belong inside the Party Play screen (HOST/JOIN texts
  exist), not on the main menu.
- Avoid the screen corners: the debug menu's three-tap trigger works in
  any of them (Tom, 2026-10-28).

## PR #240 review (2026-11-08)

`docs/RR3_PartyPlay_Patch_Documentation.md` (PR #240) uses Ghidra
addresses (image base 0x100000). Its 0x0101d69c/0x0101d6a0 are file offsets
0xf1d69c/0xf1d6a0. The original bytes it lists (`c1 a7 ff d0 21 90 17 91`)
match develified (md5 `0e8cc145…`). Its strings 0x5175e4/0x504c10 are
`CommunityScreen` (0x4175e4) and `PartyPlayLocalScreen` (0x404c10). So it
is the `Party_Play.apk` change above, byte for byte. Against the repo rules
it has no tool (`tools/`), version, `contents()`, test,
`tables/lib-patch-sites.csv` row, docs pair or notice, and it is untested in
game. No build has it. It is superseded by the Instagram-button entry.
(PR #239, merged with it, is not about Party Play: it is the offline M$
gate, issue #309.)

## Next test (no new build needed)

On b51 (full debug menu) or b52 (limited menu, `trim` v5 keeps Party
Play). Not b50: it can no longer sync. open it, pick **Party Play ›
Force 2 Players**, close it. Then check: (1) does a Party Play button appear
on the main menu? (2) with one or two real controllers, does a split-screen
race start, and who controls which car? Report back on #126.

## How it was found

Tools: `llvm-objdump`, `readelf`, `strings`, `cmp`, Python 3. Run the
Python with `-I` when it reads files from an APK.

1. **Get the mod's lib** (Termux, APK in Downloads). The APK has both a
   64-bit and a 32-bit lib; extract them to separate files (a `lib/*/`
   wildcard into one `gzip -c` glues them together):
   ```sh
   termux-setup-storage; pkg install -y unzip
   cd ~/storage/downloads
   unzip -l Party_Play.apk | grep '\.so$'
   unzip -o Party_Play.apk 'lib/arm64-v8a/libRealRacing3.so' -d ~/pp
   md5sum ~/pp/lib/arm64-v8a/libRealRacing3.so
   ```
   If you already have the glued file: the arm64 lib is the first
   33,110,472 bytes (its section header table ends there), the 32-bit lib
   (`Machine: ARM`) is the rest:
   ```sh
   head -c 33110472 glued.so > pp64.so; tail -c +33110473 glued.so > pp32.so
   ```
2. **Diff against develified:**
   ```sh
   gunzip -c game/develified-libRealRacing3.so.gz > develified.so
   cmp -l develified.so pp64.so      # 4 bytes, file offsets 0xf1d69c..0xf1d6a3
   llvm-objdump -d --start-address=0xf1d680 --stop-address=0xf1d6b0 develified.so
   ```
   The first LOAD segment maps file offset = address, so the offsets are
   addresses. Read the strings at the two `adrp/add` targets
   (`dd if=develified.so bs=1 skip=$((0x4175e4)) count=40`).
3. **Find the strings:** `strings -t x -n 5 develified.so | grep -iE
   'party|splitscreen|gamepad'`. Debug menu labels are packed without NULs;
   list them with `grep -aoE 'Party Play\|[A-Za-z0-9 :]{3,30}' develified.so`.
4. **Find code that uses a string.** Strings are reached by `adrp` + `add`.
   This script prints every site that builds one of the given addresses:
   ```python
   # xref.py LIB START END HEXADDR...
   import sys, struct
   lib=open(sys.argv[1],'rb').read(); lo=int(sys.argv[2],16); hi=int(sys.argv[3],16)
   targets={int(a,16):a for a in sys.argv[4:]}; pages={t&~0xfff for t in targets}
   n=(hi-lo)//4; w=struct.unpack_from('<%dI'%n,lib,lo)
   for i,x in enumerate(w):
       if x&0x9f000000!=0x90000000: continue          # adrp
       pc=lo+i*4; rd=x&31
       imm=((x>>29)&3)|(((x>>5)&0x7ffff)<<2)
       if imm&(1<<20): imm-=1<<21
       page=(pc&~0xfff)+(imm<<12)
       if page not in pages: continue
       for j in range(1,8):
           y=w[i+j]
           if y&0xffc00000==0x91000000 and (y>>5)&31==rd:   # add xN, xN, #imm
               t=page+((y>>10)&0xfff)
               if t in targets: print(targets[t], hex(pc))
               break
   ```
   `python3 -I xref.py develified.so 0 0x1e19ae0 404c10 41192b` and so on.
5. **Debug menu items.** The label array starts at 0x1f9d6d8 (`x20` in
   `_INIT_48`), 0x18 bytes per label, so item = (offset from x20) / 0x18.
   The handler of item N is the `R_AARCH64_RELATIVE` addend at
   0x1e78b70 + N*16 (`readelf -rW develified.so`).
6. **Tweakable 713.** The handlers call 0x1460c48 with `w0 = 0x2c9`. That
   setter indexes 0x78-byte entries, so the value lives at entry offset
   713*0x78 + 0x40 = 0x14e78. Readers were found by scanning for
   `movz w?, #0x4e78` followed by `movk w?, #1, lsl #16`. The name is
   confirmed by the tweakable table setup next to the
   `TWEAKABLE_PARTYPLAY_FORCE_PLAYERS` string reference (0x1445124: `w8 =
   713`, 0x1445148: the name).
7. **Classes.** Typeinfo = relocation whose addend is the mangled name
   (e.g. `N9FrontEnd220PartyPlayLocalScreenE` at 0x4e65a3), minus 8. Vtables
   are the relocations pointing at the typeinfo; functions start 8 bytes
   later.

## Untested assumptions

- On a build with the full debug menu, "Party Play › Force 2 Players" gets
  past the controller screen (both screens and `SplitScreenMode` honour 713),
  and may show a Party Play button on the main menu (0xa44440).
- Forced players with no real controller behind them get no input. Touch
  probably drives player 1 only.
- Tweakable values are kept in memory only, so the force resets on restart.

## Open questions

- 0xe1938c and 0xe573f0: what they do with `n`.
- `TWEAKABLE_PARTY_PLAY` (string 0x47ec85): no adrp/add reference found; may
  be reached through a table.
- How controllers map to player slots (`SplitScreenMode` binds
  `fmJoystick::ControllerState` callbacks; ControllerManager JNI 0x12aa450).
- The Debug Race Selector's `SPLIT_SCREEN_MP` entry (string 0x39f6ab, used at
  0xd0f428).
- Which screen is live: `PartyPlayLocalScreen` (opened by name by the mod) or
  `PartyPlayLocalScreenNew`, and which one the main-menu button opens.
- Whether the 32-bit lib in `Party_Play.apk` carries the same 4-byte change.
- Whether the Apple TV phone-as-controller code is reachable on Android.
