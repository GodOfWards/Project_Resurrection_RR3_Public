# Where race and series rewards come from (research, 2026-11-18)

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Issue #797 (Tom, 2026-11-18: rewards ×3, except VP; 2026-11-19: VP ×3 too;
2026-11-20: ×3 for VP only, then none at all: rewards stay ×1, and
`rr3_economy.py` v5 runs `rewards` only on request). Static reading of the
develified lib (md5 `0e8cc145…`) and Tom's `events.dat.nct` (`0a21c68a…`)
and `jobs.bin.nct` (`857b634f…`). Nothing tested in game. Tool:
`rr3_economy.py` v2 part `rewards` ([docs/economy.md](../docs/economy.md)).

## Short answer

| Reward | Where | ×3 by |
|---|---|---|
| Race R$, M$ and fame (XP) per finishing position | event base value × a per-position factor; the factors are three tables at the top of `events.dat` | multiplying the 525 factors (in place) |
| Series / LTS completion rewards (gold, R$, M$) | length-prefixed strings in `events.dat`, e.g. `gold:10;r$:40000;car:297;vp:2000:2024_ROUND_08:regular` | multiplying the 4,843 `gold:`/`r$:`/`mdollars:` amounts (strings grow) |
| Quest rewards (M$) | `MDOLLARS:<n>` strings in `jobs.bin` | multiplying the 235 amounts (strings grow) |
| WTT/TTC prize gold | `data/ttr.dat.nct` (7 tables, 52 bands) | multiplying the 52 gold amounts, in place (v3) |
| VP | `vp:<n>:<ROUND>` in the same strings (868 in `events.dat`, 694 in `jobs.bin`) | multiplying every amount, round and type kept (v4; Tom 2026-11-19) |

## 1. Race payout (`0xf2b508`)

The race-end payout `0xf2b508(this, …, position, …, float s0)`:
- **OMP** (game mode 0x18): `0xf7f71c` (R$) and `0xf7f840` (fame) from
  `onlinemp.dat` ([online-multiplayer.md](online-multiplayer.md)). Not
  touched here.
- **Career event** (`[this+0x10]`):
  - **cash** = `0xc6881c(event, position, …)` × `s0`;
  - **fame** = `0xc68734(event, position, …)` × `s0`, rounded to tens.
  - `s0` comes from the caller (bonuses: sales, crew; not traced).

`0xc68734` (fame) = `event+0x108` (base fame, int) × `0xc77b04(table,
position, type)`, rounded to tens, at least 10.

`0xc6881c` (cash) = `event+0x110` (base prize, obfuscated, read through
`0x991c8c`) × a factor, rounded to 50, at least 50. The factor depends on
the event's currency `event+0x128`:
- **2 (R$):** `0xc77b30`, table `+0x90`;
- **3 (M$):** `0xc77b58`, table `+0x228`;
- **0, 1 (gold), 4 or 5:** the factor stays 1.0 and a warning is logged.
  So races that pay gold are not changed by the factor tables.

The table object is `event+0x138`, set by the tier loader
(`CareerTier.cpp`, `0xc6e3b4`) to the **CareerEvents** object. Each table
is one `std::vector<float>` per event type (stride 0x18, 17 types); the
position index is clamped to the last entry.

## 2. The factor tables in `events.dat`

CareerEvents loads `data/events.dat.nct` at `0xc75020` and reads, in
order (stream reader `0x1375b70`):
- 4 single bytes (`52 52 43 45`, "RRCE");
- u32 version **0x82** (checked at `0xc750c0`, `Failed to load events due
  to version mismatch`);
- **R$ factors** → `+0x90`: for each of 17 event types, u32 count, then
  that many floats (`0xc750c8` loop);
- **M$ factors** → `+0x228` (`0xc751c4` loop);
- **fame factors** → `+0x3c0` (`0xc75278` loop);
- then the rest of the file (streams, tiers, events…).

In develified the three blocks run from file offset `0x8` to `0x908`, 525
floats in all. Examples:
- type 0: `1.0, 0.875, 0.75, 0.625, 0.495, 0.375, 0.25, 0.0` (R$ and
  fame);
- most types (8 places): `1.0, 0.9, 0.8, 0.7, 0.6, 0.51, 0.45, 0.405`
  (R$, fame) and `1.0, 0.72, 0.6, 0.48, 0.4, 0.32, 0.24, 0.16` (M$);
- types 2 (22 places) and 15 (43 places) are long fields.

The debug menu can edit the same factors ("Fame Reward Pos [0]: [1]",
"…Currency Reward Pos", `0xc69f30`). **Multiplying every factor by 3
triples race R$, M$ and fame** for every career event, before the
caller's bonuses. 4 bytes each, in place, no size change.

## 3. Completion rewards (strings)

All 5,711 `gold:`, `r$:`, `mdollars:` and `vp:` tokens in `events.dat` sit
inside 2,473 u32-length-prefixed strings in the series/LTS completion
tables (from about `0xdb16db`, #648). Named `…_REWARD`, e.g.
`LTS_FORMULA_E_SEASON_4_REWARD` → `gold:5`. Formats:

| Count | Text (digits as N) |
|---|---|
| 1,094 | `gold:N;r$:N` |
| 347 | `gold:N;mdollars:N` |
| 293 | `vp:N:N_ROUND_N:regular` |
| 272 | `gold:N;r$:N;vp:N:N_ROUND_N:regular,` |
| 96 | `gold:N;r$:N;car:N, gold:N;r$:N` |
| … | (others like these) |

A token can be followed directly by the next field's length or number
bytes. For example, `gold:10` then `32 00 00 00`, which reads as
`gold:102` if you don't stop at the string's end. So amounts must be read
inside the string's own length.

Not touched: `car:`. `vp:` amounts are multiplied since v4 (Tom,
2026-11-19); v2/v3 left them.

The loader reads the file in sequence and nothing points into it by
offset, so longer strings are accepted (inferred). PhilouFox's
`events.dat` adds about 630 KB of text the same way and plays
([philoufox-lib.md](philoufox-lib.md)).

`jobs.bin` quest rewards are only `MDOLLARS:<n>` (235 strings: 15,000 to
300,000). The 4,235 `GOLD:<n>` strings are skip costs (`quests` part), not
rewards.

## 4. WTT/TTC prize gold (`ttr.dat`, added 2026-11-19)

`data/ttr.dat.nct` (`0xc78148`; Tom's phone, `.depot/data/`, 840 bytes, md5
`db7163fb…`, now in `game/data/`). The game pays the gold of the band CC
sends (CC v5.76 sends only the band: percent and rank cutoff, no amounts).
Layout, decrypted:
- u32 version 1, u32 table count 7;
- per table: u32 length + name, u32 band count, then per band 12 bytes:
  float top-%, u32 **gold**, u32 0.

| Table | Bands: top-% → gold |
|---|---|
| `ttc_rewards_primary_600` | 0.1 → 300, 1 → 100, 5 → 50, 10 → 25, 25 → 15, 50 → 10, 75 → 5, 100 → 1 |
| `ttc_rewards_bonus_600` | 0.1 → 100, 1 → 50, 5 → 25, 10 → 15, 25 → 10, 50 → 5, 75 → 3, 100 → 1 |
| `ttc_rewards_primary_640` (WTT, CC's bands) | 0.1 → 300, 1.5 → 100, 5 → 50, 10 → 25, 25 → 18, 50 → 13, 75 → 8, 100 → 5 |
| `ttc_rewards_bonus_640` | 0.1 → 100, 1.5 → 50, 5 → 25, 10 → 15, 25 → 10, 50 → 8, 75 → 5, 100 → 3 |
| `ttc_rewards_increased_750` | 0.1 → 350, 1.5 → 150, 5 → 100, 10 → 75, 25 → 50, 50 → 25, 75 → 15, 100 → 10 |
| `ttc_rewards_decreased` | 0.1 → 100, 1 → 35, 5 → 15, 10 → 10, 25 → 6, 50 → 4, 75 → 3, 100 → 2 |
| `ttc_rewards_rookie` | 30 → 30, 50 → 20, 75 → 10, 100 → 5 |

×3 multiplies the 52 gold u32s in place (same size). The server needs no
change. The third u32 (0 everywhere) is not known.

## 5. Not covered
- **Races paying gold:** factor 1.0 by design. Their base prize
  (`event+0x110`) would have to change per event; how many events pay gold
  was not counted.
- **Other income:** OMP (`onlinemp.dat`), daily rewards, friend bonus,
  crew bonuses. The crew are multipliers on top, so they still apply.
