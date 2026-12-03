# Cloud sync: every step, every byte

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../cloud-sync.md](../cloud-sync.md). Tool:
`tools/rr3_cloud_sync.py` v1; cave source `tools/asm/rr3_cloud_sync.s`;
test `tools/tests/rr3_cloud_sync_test.py`. Issue #1097 (part 1 of #979,
D3, D4, D14). Research: [analysis/member-link.md](../../analysis/member-link.md)
sections 2 and 4. Lib: develified `libRealRacing3.so` (md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`); every address below was checked
against it on 2026-11-25.

## Changed bytes

Words are little-endian in the file (`09189552` in the file is the word
`0x52951809`).

| Part | Address | Develified | Patched |
|---|---|---|---|
| timer | 0x1ce849c | `09189552` `mov w9, #0xa8c0` (43,200) | `09088752` `mov w9, #0x3840` (14,400) |
| startcheck | 0xccef94 | `e2771794` `bl 0x12acf1c` | `20008052` `mov w0, #1` |
| pause | 0x12ad1e0 | `682e40f9` `ldr x8, [x19, #0x58]` | `ed6adb17` `b 0x987d94` |
| pause | 0x987d94..0x987e38 | 164 zero bytes (padding before `.text`) | the cave below (41 words) |

The cave is in `tables/lib-code-caves.csv`'s zero padding
0x9876c4..0x988000 (requires nothing, so `REQUIRES = []`), right after
rrtv-link@v2 (0x987cd4..0x987d94). `tools/rr3_patch_sites.py` lists the
three sites and the cave (`cloud-sync-timer`, `cloud-sync-startcheck`,
`cloud-sync-pause`).

## Part `timer` (D3)

`GameSaveManager::Upload` (vtable +0x38, 0x1ce842c):

```
0x1ce8480  adrp/ldr x26 = GOT 0x1f6d5d0      ; the Cloudcell global
0x1ce8488  ldr  x0, [x26]
0x1ce8490  ldr  x8, [x8, #0x168] ; blr x8    ; d0 = now
0x1ce8498  ldr  w8, [x19, #0x180]            ; last upload (u32 s)
0x1ce849c  mov  w9, #0xa8c0                  ; <- #0x3840
0x1ce84a0  add  w8, w8, w9
0x1ce84a4  ucvtf d1, w8
0x1ce84a8  fcmp d0, d1
0x1ce84ac  b.pl 0x1ce84d0                    ; interval passed: upload
0x1ce84b0  tbnz w22, #0, 0x1ce84d0           ; force
0x1ce84b4  tbnz w20, #0, 0x1ce84d0           ; corrupt
0x1ce84b8  mov  w19, wzr                     ; refused, returns 0
```

`[GSM+0x180]` is set to "now" when the 10660 is queued (0x1ce87ac). The
automatic call is GSM's OnEvent on event 1, which `ManagerV34::SendSync`
fires before each sync (0x1d03224): `Upload(0, 0, 0, 1)`. A 0 interval
would make every sync upload again, which sends a sync, in a loop.
14,400 fits a `movz` (`0x52800009 | 0x3840 << 5`).

## Part `startcheck` (D4)

After a save load (0xccef08 reads `m_bPromptToDownloadCloudSave` into
`[x19]`):

```
0xccef8c  ldr  w8, [x20, #0x8]               ; load status
0xccef90  cbnz w8, 0xccefa4                  ; failed load: leave it
0xccef94  bl   0x12acf1c                     ; <- mov w0, #1
0xccef98  tbz  w0, #0, 0xccefa4
0xccef9c  mov  w8, #1
0xccefa0  strb w8, [x19]                     ; prompt flag = 1
```

0x12acf1c returns the Android TV global (`ldrb w0, [[GOT 0x1f78e88]]`,
set by JNI `SetRunningOnAndroidTv`). With `mov w0, #1` every phone sets
the flag on every save load, as Android TV does, so the career map's
check (`CloudSaveListAsynchronous::Check`, 0xccda7c) sends a 47 after
every start. Any ok 47 reply clears the flag again (0xccd404). The
prompt itself depends on CC's reply (A = 0, meta `EventComp` and the save
id, `analysis/member-link.md` 2.3).

## Part `pause` (D3, D14)

### The site

"SUSPEND SYSTEM" (0x12ad14c) runs on the GL thread from
`MainActivity.onPause`'s PauseRunnable, after `onPauseJNI`. While the
game is running (`[[app+0x58]+0xa]`):

```
0x12ad1d8  ldr  x0, [x8]
0x12ad1dc  bl   0x1405348                    ; RequestSave + Update: character.2.dat written
0x12ad1e0  ldr  x8, [x19, #0x58]             ; <- b 0x987d94
0x12ad1e4  ldr  x0, [x8]
0x12ad1e8  bl   0x1405728
```

x19 (the app), x20, x21 are callee-saved and live after the site; x30
was saved by 0x12ad14c's prologue (restored by its `ldp x29, x30`), so
the cave may call functions. When the game isn't running, the
`cbz w9, 0x12ad1ec` at 0x12ad1b0 skips the site and the cave.

### The cave (0x987d94, tools/asm/rr3_cloud_sync.s)

```
0x987d94  sub   sp, sp, #0x40
0x987d98  stp   x22, x23, [sp, #0x30]
0x987d9c  adrp  x8, 0x1f6d000
0x987da0  ldr   x8, [x8, #0x5d0]             ; GOT -> the Cloudcell global
0x987da4  ldr   x22, [x8]                    ; cc
0x987da8  cbz   x22, done
0x987dac  ldr   x8, [x22] ; ldr x8, [x8, #0x50] ; mov x0, x22 ; blr x8
                                             ; gsm = cc->vfunc 0x50() = [cc+0x248]
0x987dbc  cbz   x0, done
0x987dc0  mov   x23, x0
0x987dc4  ldr   x8, [x22] ; ldr x8, [x8, #0x168] ; mov x0, x22 ; blr x8
                                             ; d0 = now (Upload's clock)
0x987dd4  ldr   w8, [x23, #0x180]            ; last upload
0x987dd8  add   w8, w8, #300
0x987ddc  ucvtf d1, w8
0x987de0  fcmp  d0, d1
0x987de4  b.mi  done                         ; now < last + 300: skip (D14)
0x987de8  str   xzr, [sp, #0x20]             ; empty std::function at sp
0x987dec  ldr   x8, [x23] ; ldr x8, [x8, #0x38] ; mov x0, x23
0x987df8  mov   w1, #1 ; mov w2, #1 ; mov w3, wzr ; mov w4, #1 ; mov x5, sp
0x987e0c  blr   x8                           ; Upload(1, 1, 0, 1, &f)
0x987e10  tbz   w0, #0, done                 ; refused: no sync
0x987e14  ldr   x0, [x22, #0x210]            ; sync manager wrapper
0x987e18  cbz   x0, done
0x987e1c  ldr   x8, [x0] ; ldr x8, [x8, #0x20] ; blr x8
                                             ; SendSync
done:
0x987e28  ldp   x22, x23, [sp, #0x30]
0x987e2c  add   sp, sp, #0x40
0x987e30  ldr   x8, [x19, #0x58]             ; the replaced instruction
0x987e34  b     0x12ad1e4
```

Words (`CAVE_V1` in the tool):
`d10103ff a9035ff6 d000af28 f942e908 f9400116 b4000416 f94002c8 f9402908
aa1603e0 d63f0100 b4000360 aa0003f7 f94002c8 f940b508 aa1603e0 d63f0100
b94182e8 1104b108 1e630101 1e612000 54000224 f90013ff f94002e8 f9401d08
aa1703e0 52800021 52800022 2a1f03e3 52800024 910003e5 d63f0100 360000c0
f9410ac0 b4000080 f9400008 f9401108 d63f0100 a9435ff6 910103ff f9402e68
142494ec`.

### Where each call comes from

- **Cloudcell and the GameSaveManager:** the Settings button
  (0xe986b0..0xe98708) and the corrupt-save report (0x13a4c04..0x13a4c38)
  both load `[[GOT 0x1f6d5d0]]` and call its vfunc 0x50. Cloudcell's
  vtable starts at 0x1f63b58 (Update = +0x120 = 0x1cbf3d0, Suspend =
  +0x108 = 0x1cbf258); +0x50 is 0x1cbfa9c `ldr x0, [x0, #0x248]`, +0x168
  is 0x1cbfb7c (the clock at +0x4b0). GSM's vtable starts at 0x1f65378
  (+0x38 = Upload 0x1ce842c).
- **Upload's arguments:** `(force, flag2, corrupt, flag4, &callback)`.
  The Settings button passes `(1, 1, 0, 1)` with a callback; the
  corrupt-save report `(1, 1, 1, 1)` with an empty one (pointer at +0x20
  zero, `str xzr, [sp, #0x80]` for a function at sp+0x60). The cave uses
  the button's flags and the report's empty callback. Afterwards the
  callers destroy the function only if its pointer is set; the cave's
  stays zero, so there is nothing to destroy. force = 1 skips the 4 h
  interval; the 5-minute check is the cave's own. Upload returns 0
  without queuing when GSM vfunc 0x48 is false (0x1ce847c; not traced
  further).
- **SendSync:** `[cc+0x210]` is a 0x18-byte wrapper made at 0x1cbe2dc
  (constructor 0x1d0247c, vtable 0x1f66b70) around `ManagerV34`
  (`[wrapper+0x10]`, vtable 0x1f66c70). Wrapper vfunc 0x20 (0x1d026e8)
  forwards to `ManagerV34::SendSync` (0x1d0307c). Cloudcell's resume
  (0x1cbf200) calls the same wrapper vfunc 0x20 with no gate. SendSync
  returns at once when not logged in (0x1d030d0), when a sync is already
  in flight (`[+0x30] != [+0x38]`) or when nothing is queued
  (`[+0x18] == [+0x20]`), behind a short spinlock on `[+0x10]` that only
  the sync code holds.
- **No loop:** SendSync fires event 1 (0x1d03224); GSM's OnEvent then
  calls `Upload(0, 0, 0, 1)`, which the interval refuses, because the
  cave's Upload just set `[GSM+0x180]` to now.
- **No waiting:** nothing in the cave waits for the network. The 10660
  reply and the PUT are handled on the Java HttpThread
  (`analysis/member-link.md` 2.2).

## Test (`tools/tests/rr3_cloud_sync_test.py`)

- The cave words are rebuilt from `tools/asm/rr3_cloud_sync.s` (llvm-mc,
  ld.lld at 0x987d94) and compared.
- `patch` changes only the three sites and the cave; each part alone
  only its own words; `--restore` gives develified back byte for byte.
- Emulator (unicorn): the timer compare goes ahead at 14,400 s and not at
  14,399 (develified: 43,200 / 43,199); the start check sets the flag on
  a phone (develified leaves it), never after a failed load; the cave,
  with a fake Cloudcell, GSM and wrapper: 299 s or less since the last
  upload → no Upload; 300 s or more → `Upload(gsm, 1, 1, 0, 1, &f)` with
  an empty f, then SendSync; Upload refused → no sync; no Cloudcell,
  GSM or wrapper → the calls that need it are skipped; always back at
  0x12ad1e4 with x8 = `[x19+0x58]`, sp and x19..x29 kept although the
  stubs clobber x0..x18.

## Not tested

In game: nothing yet (pending in #259 once a build has it). The
assumptions are in the summary.
