# No daily M$ earning cap (detailed)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../mdollar-daily-cap.md](../mdollar-daily-cap.md). Research:
[../../analysis/mdollar-daily-cap.md](../../analysis/mdollar-daily-cap.md).
Addresses are file offsets in the develified `libRealRacing3.so` (md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`); add `0x100000` for Ghidra.

## Where the game reads the cap

The M$ wallet's limits are read in one function, `0x9ef7d4`. The wallet
calls it the first time it needs the limits (a flag byte at the wallet's
start, `0x9ef774`..`0x9ef780`), so the values hold for the rest of the
session.

| Step | Address | What |
|---|---|---|
| key `"MDOLLARS_MaxDailyEarn"` | string `0x3da8e4`, loaded at `0x9ef7ec` | |
| default 180,000 | `0x9ef804` `mov w1, #0xbf20` + `0x9ef818` `movk w1, #0x2, lsl #16` | `0x2BF20` |
| read | `0x9ef834` `bl 0x9a2530` | integer server variable (`atoi`), default when not sent |
| stored | `0x9ef848` `ldursw x21` … `0x9ef898` `str x23, [x19, #0x330]` | kept obfuscated (`0x9d0924`) |
| key `"MDOLLARS_MaxWalletBalance"` | string `0x4694dc`, default `0x3D0900` = 4,000,000 (`0x9ef8c4`, `0x9ef8e0`) | stored at `+0x368` |

`0x9a2530` is the integer form of the server-variable getter: it and the
float form `0xc371c8` (used for `OMP_DamagePenaltyThreshold`) both look the
key up through `0x13c2654` (ServerVariableService). `0x9a2530` has 134
callers.

How the earn code applies the stored cap is not traced. The debug menu's
`Character › Wallet › [wallet] › Earn Capped / Reset Daily Earn` entries
work on the same wallet.

## The change

`tools/rr3-server-vars.example.json` gains:

```json
"_MDOLLARS_MaxDailyEarn": "<comment>",
"MDOLLARS_MaxDailyEarn": "1000000000"
```

CC (`--server-vars`, v6.40) sends it as text in its subsync 10712 reply;
the game turns it into an int with `atoi`. 1000000000 fits a signed
32-bit int, as `OMP_DamagePenaltyThreshold` does. No CC code changes, so
no CC version bump.

Test: `tools/tests/rr3_cc_server_vars_test.py` checks the example file
gives both variables and that the 10712 reply carries both.

## Not changed

- `MDOLLARS_MaxWalletBalance` (4,000,000): left at the game's default.
- No lib change. A lib patch of the default (`0x9ef804`/`0x9ef818`) would
  need a build, and a value the server sends wins over it anyway.

## Not tested

- In game: that M$ keeps coming after 180,000 in a day with the key sent
  (#259).
- What EA's server used to send for this key: no copy of a phone's
  `vars.dat` from before 2026-11-23 is in the repo.
