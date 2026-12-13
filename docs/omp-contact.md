# OMP car contact, switched on by the server (summary)

In online multiplayer (OMP), opponents are ghosted: you drive through them.
That is EA's design since the 2018 relaunch, not a fault of our servers.
This library patch lets the server turn **car contact** on for chosen
races, first for the NASCAR week. Without the server's switch, nothing
changes: opponents stay ghosted. v1 written 2026-11-13 (issue #471), in
b57. **In game (b57, 2026-11-15): v1 gives no collisions.** The OMP race's
anti-griefing rule set ghosts opponents (collision mode 6, every frame),
which v1 does not change. **v2** (2026-11-16) changes that mode; not
tested in game yet. **v3** (2026-12-09, #1524) is v2 that listens to bit 0
of the switch only, so the other bits (slipstream, session runs) don't turn
contact on; not tested in game. Research:
[../analysis/omp-contact.md](../analysis/omp-contact.md). Detailed version:
[details/omp-contact-details.md](details/omp-contact-details.md) (every detailed doc is in [`details/`](details/)).

> **One APK for every GPU.** Made on the `libRealRacing3.so` of the latest
> `develified.apk` in the
> [Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997).
> The tool checks the bytes it changes and refuses a library where they
> don't match (it doesn't check the md5).

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

What changes for the player:

- **Only in OMP races where the server turns contact on.** The server
  answers every race start (StartMatch) and can set a value the game never
  used (field 6). Bit 0 clear = ghosted, as today; bit 0 set = contact
  (v3; v2 took any non-zero value as contact). Bit 1 is slipstream
  ([omp-slipstream.md](omp-slipstream.md)), bit 2 a session run
  ([omp-session.md](omp-session.md)). It is set per week
  (Tom, 2026-11-13), or (CC v6.17, #821) per car group: NASCAR rooms
  always collide (`contact_groups`). There is no in-game setting.
- **Your car hits the other players' cars, and they are drawn solid**
  (v2). Hits use the force scale from the server's `onlinemp.dat`
  (`car_collision_force_percentage`, 45% in ours).
- **A lagging player stays ghosted** (drawn half see-through, no contact),
  as in today's OMP (Tom, 2026-11-16). So are players who left and
  opponents with a ghost penalty.
- **Contact is one-sided.** Each phone moves only its own car. Other cars
  are shown where they were a moment ago (their positions arrive about 5
  times a second), so a hit one player feels may not happen on the other
  phone, and a car that has already moved can still be hit. A pushed
  opponent snaps back to where its owner says it is.
- Race Selector P2P and LAN races stay ghosted.
- A phone without v2 ignores the switch (v1 in b57 does nothing useful
  with it). The server should turn contact on only when every phone in the
  room has v2 (Tom, 2026-11-13): set `--omp-contact-build` to the first
  build with v2.
- Races with contact don't count for ratings (#263; Tom, 2026-11-13).

## How to apply

```
python3 tools/rr3_omp_contact.py check libRealRacing3.so
python3 tools/rr3_omp_contact.py patch libRealRacing3.so libRealRacing3.patched.so
python3 tools/rr3_omp_contact.py patch libRealRacing3.patched.so back.so --restore
```

`patch` writes v3; `--version 2` writes v2, `--version 1` v1 (b57's), for
testing. A v1 or v2 library can be patched to v3 directly. Session runs
(`rr3_omp_session.py`) need v3.

The input may be gzipped. Emulator check:
`python3 tools/tests/rr3_omp_contact_test.py` (needs unicorn).

## Server side (`rr3_cc_server.py` v6.04)

- Mark a week for contact with `"contact": true` on the event in the
  `--omp` schedule file (the whole file, or one entry of `events`):

  ```json
  {"events": [{"name": "NASCAR", "cars": "PRR_NASCAR_NEXTGEN", "contact": true, ...}]}
  ```

- **By car group (CC v6.17, #821):** `contact_groups` is a list of
  car-group keys or patterns (shell style, `*` and `?`), for the whole
  file or one entry of `events`. A room whose car group matches gets
  contact as if the week had `"contact": true`; other weeks keep the
  week flag.

  ```json
  {"contact_groups": ["PRR_NASCAR_*"], "events": [...]}
  ```

  The room's group is the event's `cars`, or with `leagues` the group of
  the league the starters were served (rooms are split by league). If the
  starters are in different leagues, the group rule doesn't apply unless
  all three leagues have the same group. The iPhone group (`ios_leagues`)
  is not used. The log says `contact on (group PRR_NASCAR_NEXTGEN)`.
- CC answers that week's (or group's) StartMatch with field 6 = 1 only when **every
  starter** is a member whose latest build label is `PRR bNN-...` with NN
  at least `--omp-contact-build` (default 58, the first build with v2;
  57 before CC v7.21, the v1 build), or (CC v6.11) `PRR iNN-...`
  (iPhone, `ios/tools/rr3_ios_omp_contact.py`) with NN at least
  `--omp-contact-ios-build` (default 15, the first iNN with
  `omp-contact@v2`, `rr3_ios_omp_contact.py` v1.1; 0 before CC v7.21,
  which let no iPhone count; i13 has v1, which gives no contact, as on
  Android). So b58+ and i15+ phones get contact. The box has run with
  `--omp-contact-ios-build 15` since 2026-11-29 ~15:00 UTC
  (server-box.md), untested in game. A guest, a member CC hasn't seen with a
  label since its start, or one on an older build turns contact off for
  the whole room. The log line says why (`contact on` /
  `contact off: member N on b56` / `... on i12`).
- Race Selector P2P and other detached rooms never get contact.
- **Slipstream bit (CC v6.82, #1254):** with `slipstream_groups` on the
  event (car-group patterns, like `contact_groups`) and
  `--omp-slipstream-build N` (the first build with
  `rr3_omp_slipstream.py`, [omp-slipstream.md](omp-slipstream.md); 0 by
  default = none), a room whose group matches, with contact on and every
  starter an Android member on bNN >= N, gets field 6 = 3 (bit 0 contact,
  bit 1 slipstream). Bit 1 is never sent without bit 0 (v2 reads any
  non-zero value as contact). iPhones, custom rooms and Race Selector
  rooms never get it. Log: `slipstream on (group G)` or
  `slipstream off: member N on b62`.
- The room's record keeps `"contact": true` and is never rated (#263).
- Check: `python3 tools/tests/rr3_cc_omp_contact_test.py`.
