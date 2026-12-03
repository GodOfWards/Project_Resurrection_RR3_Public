# Round Hub LTS progress reset (research, 2026-11-20, #996)

Part of Project Resurrection's work on Real Racing 3. Not affiliated with,
endorsed or supported by Electronic Arts.

Support ticket: the Ferrari SF-23 LTS (Round Hub, Season 3 Round 2) drops
from 25-26% to 0 two days in a row. Only Tier 1 shows unlocked, its 3
events grayed as done, and tapping an event opens Tier 4. Motorsports does
not show the progress. Static research on the develified lib only; nothing
tested in game. **Cause not found yet**: this note lists what was ruled
out and what to trace next.

## 1. The series

- LTS index 1242, series 1346 (`LTS_1170_2023_F1_SF23`), 45 events,
  round `2023_ROUND_02`, field 5 = 1 (always live), end 0
  ([lts-schedule.csv](lts-schedule.csv)). Not moved by `rr3_wtt.py` or
  `rr3_wtt_dates.py` (the F1 2023 team series are left as they are).
- Stream in `championships.bin` round `2023_ROUND_02` with a 7-day
  duration ([championship-rounds.csv](championship-rounds.csv)).
- On the served `championships.bin` (v2 shift, `61718060…`)
  `2023_ROUND_02` starts about 2029-08-19, so the round itself is not
  live. The series is reachable anyway through field 5
  ([limited-time-series.md](limited-time-series.md) §9).

## 2. Ruled out (static)

| Suspect | Finding |
|---|---|
| Round LTS activation time reset | `RoundState::ActivateLTS` 0x9b4e80 sets it once (`already activated` guard, log at 0x9b4fa8). The only erase, 0x9b4d4c (map at RoundState `+0xc8`), is called from 0xe50110 alone, in `MainMenuCheatScreen::SetupLTSCheats` (debug menu). The other ActivateLTS callers: 0xa1fb98 (Round Hub bar `EnterEvent`), 0x9ad6d8 (ImGui "Start LTS Now"), 0xe50158 (cheats). |
| Career progress discarded on load | 0x9bf39c discards the whole career progress block on a version mismatch (`Serialiser version does not match … Discarding old save data`). That would take the results too, and it isn't daily. |
| b57 login-key replacement ("once a day") | Replaces `prr_secret.dat` only after a CC refusal; does not touch the save ([social-login.md](social-login.md)). |
| Cloud save restore | Restore only by hand ("Restore To Device"), with a prompt ([cloud-save.md](cloud-save.md)). |
| Two copies of the event | Round Hub and Motorsports open the same stream (series 1346), so both read the same results. |

## 3. Where the state lives (traced)

Career progress serialiser (0x9be900 / 0x9bf39c, per player), keys in order:
`m_mEventProgress` (`EVTID:[id]`, `PROGRESS:[id]`), `m_mStreamProgressData`,
`m_mStreamUnlocked`, `m_mStreamVisible`, `m_mStreamProgress`,
`m_nLastPlayedStreamIds`, `m_mStreamSkipTierCount`,
`m_StreamHasReceivedRecPack`, **`m_TierID2UnlockedTime`** (object `+0x50`;
older `tierProgressV2` / `m_TierUnlocks` with `m_vTierUnlockedTime`,
`m_vTierUnlockedTrophyRestrictionTime`, `m_vLegacyTierUnlockedTime`),
`m_LegacyUnlockedTier` (`+0x140`), `m_nSeenEvents`, `m_nSeenTiers`,
`m_nSeenSeries`.

So event results and tier unlocks are saved in the **same block**. The
ticket's picture (events kept, tiers back to Tier 1, 0%) means either the
tier unlock entries for this stream are removed while the results stay,
or the Round Hub draws tiers and % from somewhere else. Neither is traced.

Round Hub code worth reading next:
- `RoundSpecialEventCard` (0xa29xxx-0xa2bxxx): card states, logs
  `LTS %d is in InProgress State, but it is not started` (0xa2bf64),
  `RoundEventExpiry`, `LTS Expired` (0xaab058);
- `RoundHubBarUIManager` (0xa1df60, reads the activation time at 0xa1e24c
  and 0xa1e3e0);
- the live round check 0xc427a0 (`LTS %d is not started, but found
  startTime in championship Round %s`).

## 4. Hypotheses left

1. **Round not live:** with `2023_ROUND_02` in 2029, the Round Hub card may
   treat the series as "not started" or "expired" and draw it fresh
   (Tier 1, 0%), while the event map still finds the next race (Tier 4).
   Fits everything except "daily": it would show at once.
2. **Tier unlocks removed:** some check drops `m_TierID2UnlockedTime`
   entries (time-based, e.g. older than the activation or a restriction
   time). Fits "daily" if the check compares with a time that moves.
3. **Older save loaded:** something loads an older copy of the save. The
   Tier 4 jump argues against it.

## 5. What settles it

Cheaper than more blind tracing:
- the player's build, and whether the reset follows a restart, a fixed
  time, or nothing in particular;
- whether a Tier 4 event finished today is still done tomorrow (if yes,
  results survive and only the view resets: hypothesis 1 or 2);
- a save backup before and after a reset: diff `m_TierID2UnlockedTime`
  and the `lts` block for stream 1242 / series 1346;
- a game log ([game-log-file.md](game-log-file.md)) around the Round Hub
  opening, for the messages in §3.
