> **Superseded (2026-11-08, issue #126).** Party Play opens from the
> Community screen's Instagram button instead (#145; Tom, 2026-11-05). This
> patch is the same 4 bytes as the community `Party_Play.apk`
> (file offsets 0xf1d69c/0xf1d6a0; Ghidra adds 0x100000). It has no tool and
> no build has it. Current notes: [party-play.md](party-play.md).
>
> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

**RR3 — Party Play Redirect Patch**

_Technical documentation — libRealRacing3.so (ARM64)_

# **1\. Summary**

The Community button in the profile/social toolbar normally opens CommunityScreen, a page that links out to the game's social channels. This patch changes that button to open PartyPlayLocalScreen instead. Party Play is a screen that is already compiled into the game and registered with the screen manager, but is not reachable from the normal UI. No logic was added. One string pointer was changed.

| **Item**            | **Value**                                                                                                                 |
| ------------------- | ------------------------------------------------------------------------------------------------------------------------- |
| `Target binary`     | libRealRacing3.so (lib/arm64-v8a)                                                                                         |
| `Patched function`  | FUN_0101d2d4 (toolbar button event handler)                                                                               |
| `Patched addresses` | 0x0101d69c and 0x0101d6a0 (two instructions)                                                                              |
| `Tool`              | Ghidra, Patch Instruction, then Export Program                                                                            |
| `Status`            | Patch applied and verified in the Ghidra decompiler. In-game test result not yet reported to the author of this document. |

# **2\. Background**

A contributor reported that the Community button's handler pushes a screen by name through the screen manager, and that routing the same call to a different registered screen name opens that screen. A separate modder is also known to have gotten Party Play working on the latest version, which shows the screen's code is present but dormant. The handler was located by searching the string table.

# **3\. Investigation**

## **3.1 Both screens exist in the binary**

| **String**           | **Address** | **Referenced from**                                                                           |
| -------------------- | ----------- | --------------------------------------------------------------------------------------------- |
| CommunityScreen      | `005175e4`  | FUN_0101d2d4 @ 0101d6a0; FUN_015bfb0c @ 015bfc48                                              |
| PartyPlayLocalScreen | `00504c10`  | FUN_00b43ac4, FUN_00e4fbbc, FUN_00e51d7c, FUN_00f18bd8, FUN_00f56aa4, FUN_015bfb0c @ 015bfe30 |

PartyPlayLocalScreen has six references, so other code in the game also opens or uses it. Those functions have not been read.

## **3.2 FUN_015bfb0c is the screen registration table, not the button handler**

Both strings appear in FUN_015bfb0c, which calls FUN_015a6158(manager, slot, "ScreenName") once for every screen the game has. It registers CommunityScreen at manager+0x1530 and PartyPlayLocalScreen at manager+0x4c80. This confirms Party Play is a live, registered screen. It is not the redirect point.

```
FUN_015a6158(param_1, param_1 + 0x1530, "CommunityScreen");
FUN_015a6158(param_1, param_1 + 0x4c80, "PartyPlayLocalScreen");
```

## **3.3 FUN_0101d2d4 is the button handler**

The second reference to CommunityScreen is in FUN_0101d2d4, an event handler. It casts the incoming event (param_3) with \__dynamic_cast, requires param_2 == 1, and then compares the event's string ID against known button names. A match calls FUN_015a7f90, which takes the screen manager and a screen name. FUN_015a7f90 is treated as the push-screen function (inferred from behavior; its code was not read). The branches seen:

| **Branch**                                             | **Screen pushed**                                |
| ------------------------------------------------------ | ------------------------------------------------ |
| String of length 0x10                                  | AchievementScreen                                |
| String of length 0x1c, matched to constant at 0x58d52e | CommunityScreen                                  |
| String of length 0x0b                                  | ProfileMenu                                      |
| String of length 8                                     | MailScreen (after a permission check)            |
| Event 0x55d55b91                                       | ProfileLoadSaveScreen (after a permission check) |
| Event 0x5a67c2af                                       | EventMapScreen update                            |

The Community branch in the decompiler:

```
if (iVar4 == 0) {
  FUN_015a7f90(*(undefined8 *)(param_1 + 0x158), "CommunityScreen");
  goto LAB_0101d45c;
}
```

# **4\. The patch**

The compiler built the string pointer from two instructions: adrp loads the 4 KB page that holds the string, and add adds the offset within that page. To point at a different string, both values change.

## **4.1 Before**

```
0101d698  ldr   x0,[x19,#0x158]      ; screen manager
0101d69c  adrp  x1,0x517000           ; c1 a7 ff d0
0101d6a0  add   x1,x1,#0x5e4          ; 21 90 17 91  -> "CommunityScreen" (005175e4)
0101d6a4  bl    FUN_015a7f90
```

## **4.2 After**

```
0101d698  ldr   x0,[x19,#0x158]      ; unchanged
0101d69c  adrp  x1,0x504000           ; 21 a7 ff f0
0101d6a0  add   x1,x1,#0xc10          ; 21 40 30 91  -> "PartyPlayLocalScreen" (00504c10)
0101d6a4  bl    FUN_015a7f90         ; unchanged
```

| **Address** | **Original bytes** | **Original**       | **Patched bytes** | **Patched**        |
| ----------- | ------------------ | ------------------ | ----------------- | ------------------ |
| `0101d69c`  | `c1 a7 ff d0`      | `adrp x1,0x517000` | `21 a7 ff f0`     | `adrp x1,0x504000` |
| `0101d6a0`  | `21 90 17 91`      | `add x1,x1,#0x5e4` | `21 40 30 91`     | `add x1,x1,#0xc10` |

The original adrp bytes were checked against the standard encoding before computing the new ones, so the patched bytes can be used for a hex edit as well as for Ghidra's assembler. The target address splits as page 0x504000 plus offset 0xc10 = 0x00504c10.

After patching, the decompiler shows the handler calling FUN_015a7f90 with "PartyPlayLocalScreen". Nothing else in the function changed.

# **5\. How it works**

- The handler's detection of the button press is untouched. Only the screen name it passes changes.
- FUN_015a7f90 resolves the name against the screen table built by FUN_015bfb0c. PartyPlayLocalScreen is in that table, so the lookup succeeds.
- Because the Community button now opens Party Play, the original Community page is no longer reachable from this button.

# **6\. Applying and testing**

1. Patch both instructions in Ghidra (Patch Instruction) and confirm the decompiler output.
2. Export the program as ELF and replace lib/arm64-v8a/libRealRacing3.so in the decoded APK project.
3. Rebuild with APKTool, sign, uninstall the original app, install the patched APK.
4. Open the profile or social toolbar and tap the Community button.

Expected result: Party Play opens. Test result: not yet reported. Record it here once known.

# **7\. Risks and unknowns**

- The screen may expect state that normally comes from another entry point (a lobby, a mode flag, a network session). The six other references to PartyPlayLocalScreen are where to look for how the game opens it.
- Party Play may depend on services that no longer exist. If the screen opens but its features do nothing, that is a separate problem from this patch.
- A crash on tap would point to the screen's initialization needing a precondition. Capture a logcat from the device when testing.
- FUN_015a7f90 was never decompiled. Its role as the push-screen function is inferred.
- The 32-bit build has not been patched. The addresses and instructions above apply only to arm64-v8a.

# **8\. Related findings: Party Play debug entries**

The game's debug menu strings include ten Party Play entries, which is further evidence the feature has real support code. Whether the debug menu can be opened in this build is unknown.

| **Label**                                           | **Likely purpose (inferred)** |
| --------------------------------------------------- | ----------------------------- |
| Party Play\|Force 1 / 2 / 3 / 4 Players             | Fixes the player count        |
| Party Play\|Force Max Players                       | Uses the maximum count        |
| Party Play\|Force Num Players                       | Value-entry variant           |
| Party Play\|Force Zero Players                      | Zero-player case              |
| Party Play\|Enable AI Opponents / AI Opponent Count | AI opponents                  |
| Party Play\|Force AI Drivers                        | AI drivers                    |