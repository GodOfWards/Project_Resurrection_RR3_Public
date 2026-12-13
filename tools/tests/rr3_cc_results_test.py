#!/usr/bin/env python3
"""Checks the OMP match store and the public results API of
tools/rr3_cc_server.py v5.47 (issue #360; spec #359) with made-up data (no
game, no network but one local HTTP round trip):
- settle: when every starter has reported ("all"); SETTLE_AFTER_S (5 min,
  v5.82) after the first report with a finished row ("timeout"; a
  quitter's report alone starts no timer, v5.82); at the latest laps x 5 min (10..60 min) after the start (cap, v5.78); by the
  timer/any request (settle_due); unreported starters are DNF with 0
  reports; a match nobody reported for is dropped;
- a player's own report sets their own status and time; otherwise the
  most common value from the phones that saw them (a tie: the first
  report's), and `reports` counts the phones that agree;
- bad times: 0, below laps x MIN_LAP_MS (v5.82: 30 s; v6.90: 15 s) and above laps x 10 min are no
  time and DNF (#143); not
  finished (status 0 or no time) is DNF; server positions;
- the record (#359): id, week, track, laps, league (v5.48: the served
  league of the room's first member, 1 by default), started, settled,
  settled_by, ranked false, players with rating_before/after null;
- FinishedMatch replies are unchanged and never wait; a report or a
  StartMatch whose own slot is not the asking member is not stored; the
  same roster's next race settles the last one; late reports are ignored;
- restart: open matches and settled records reload from their files;
  a bad line in the results file is skipped;
- v5.67 (#521): a request row is (value, status, time ms, flag); status
  1 finished, 2 left (no time), 3 disconnected and 0 nothing = dnf;
  finishers rank by time; Tom's quit races are decided by status 2; v5.51's
  time rule only for a code not in OMP_STATUS (4: left with a shorter
  time than a status-1 finisher, else finished); Tom's quit races of
  11-03 and 11-06 (the remaining phone reports ~23 s for 3 laps) are DNF
  by the v5.82 floor;
- races_finished(member) (v5.82: public rooms of >= 2 starters where
  they finished with a valid time, a solo finisher too),
  settled_on(day) (#374), paging (newest first, before=, limit 20/50);
- pid: first 12 hex of HMAC-SHA256(key, b"pid" + u32 member), stable
  across restarts; unknown and hidden pids 404;
- v5.48 (#264): GET/POST me/league need the cookie (POST also X-PRR);
  a locked league is refused (409), a bad body 400;
- public paths need no cookie; me/matches needs it and carries member,
  pid and full timestamps; public answers carry no member ids and no
  timestamps (date only); names: current name, "Guest", "Player" for
  shadowed and hidden players (no pid); players?q= (>= 2 characters, at
  most 10, duplicate names separate, hidden/shadowed left out);
- the hidden list is re-read when it changes (no restart);
- headers over HTTP: public answers max-age=30 and X-Robots-Tag noindex;
  cookie answers no-store; POST to a public path 405; per-IP limit 429;
- track names from the OMP schedule, car names from car-index.csv;
- v5.68 (#522) GET /prr/api/live: online counts a game request within
  300 s and not after (member id, else the phone's key; a phone without
  ids not counted); site API calls don't count; rooms = open matches with
  a StartMatch (none before it, gone after settling); invite and Race
  Selector rooms only private/players/minutes; minutes floored; no member
  id, pid or timestamp; public, max-age=15, rate limited; log line.
- v5.71 (#542, #374): live keeps last-seen times 1 h; racing rooms carry
  state/max, public ones names ("Guest" without a member); lobby rooms
  from MP's status file (missing, stale > 60 s or broken = none; bad
  entries and ids skipped; started rooms skipped; oldest first; a room
  whose members are racing shown once, as racing, with MP's max); names
  "Player N" for hidden and shadowed players; private rooms never names;
  no member ids, pids, seconds or timestamps; /prr/api/status (5 min, 1 h,
  today, a new UTC day, races today, MP counts or null, minutes only,
  max-age=30; v5.77: registered = member ids given out, hidden included,
  a new member counts at once, null without a Times); /prr/api/top (wins,
  podiums, races finished; public rooms
  with 2+ finishers only; ties to whoever got there first; hidden keep
  their rank as "Player N"; sorted once per change; rebuilt from the
  results file; 10 rows at most; max-age=60).
- v5.79 (#263) ratings: the Elo maths (2-6 players, unequal ratings,
  DNF / left tied last, quorum (v6.28: at least half the starters rounded
  up, so 2 of 4 and 1 of 2 are rated), a leaver without a quorum loses to every
  finisher, a dropped phone no penalty, guests at 1000, rounding); modes
  off (nothing written, 1000 / 1000, {"ranked": false}), shadow (shadow
  file + room log only, reply 1000 / 1000, record unranked, no shadow
  number served), on by --ratings-start (real table empty: everyone 1000,
  shadow never read; ranked record with rating_before / after; reply =
  stored rating, change 0; --omp-rating-test still overrides); a room is
  rated in the mode it opened in; invite / Race Selector rooms never;
  snapshot unchanged by another room settling; floor 100; restart (files
  and open snapshots reload); /prr/api/ratings (no cookie, max-age=60,
  names only, hidden / shadowed "Player" keep their place, paging, no
  member ids); --ratings-report.
- v6.26 (#263 item B): with ratings on, the OMP board (10477 word 0 = 2)
  gets the ratings table (best first, rank from 0, i88 = rating; a
  shadowed player left out for others, the asker's own row always; an
  unrated asker gets a 1000 row at the end, not stored; no player key =
  no own row); another board, shadow or off = None (answered as before);
  StartMatch sends n rows (value, stored rating or 1000, 0) in on, none
  in shadow.

- v7.40 (#1672): a Live racing card keeps only the players still racing
  in it: a starter who reported (finished or left) is off it, a guest
  stays until their own report, a member on two open matches' rosters
  shows only on the newer card, a card with nobody left is not shown
  (the match stays open), "racing" and racing_by_league count each player
  once; settling still waits for every starter.

Usage: python3 tools/tests/rr3_cc_results_test.py
"""
import hashlib
import hmac
import http.client
import json
import os
import struct
import sys
import tempfile
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import rr3_cc_server as server  # noqa: E402
import rr3_cc_blob as blob  # noqa: E402

NO = server.OMP_NO_TIME
T0 = 1_800_000_000                      # 2027-01-15 08:00:00 UTC
DAY = "2027-01-15"
LOG = []


def start(week, rows, slot=0, tail=None):
    """A StartMatch (10626) request: rows [(value, car)]; tail = (u32, 4
    floats) after the rows (v5.93), else nothing after them."""
    return (struct.pack("<8I", 7469, 0, 0, week, 0, 1, slot, len(rows))
            + b"".join(struct.pack("<2I", v, c) for v, c in rows)
            + (struct.pack("<I4f", *tail) + struct.pack("<I", 1) if tail else b""))


def finished(week, results, slot=0):
    """A FinishedMatch (10532) request: results [(value, position, ms, flag)]."""
    rows = b"".join(struct.pack("<4I", *r) for r in results)
    return (struct.pack("<8I", 7469, 0, 0, week, 0, 1, slot, 483) + struct.pack("<4f", 1, 2, 3, 4)
            + struct.pack("<I", len(results)) + rows + struct.pack("<2I", 0, 0))


def sync(android_id=""):
    """A game sync request with no subsyncs (header only)."""
    h = blob.u32(34, 37, 7469, 0) + blob.string("com.ea.games.r3_row")
    h += b"".join(blob.string(s) for s in ("02:00:00:00:00:00", android_id, "", "", "Android", "Phone", "14"))
    h += blob.u32(0, 5) + b"".join(blob.u32(i) + blob.string("") * 4 for i in (0, 12, 6, 3, 13))
    h += blob.u32(0xFFFFFFFF)
    return blob.wrap(blob.wrap(h, 1), 2)


def live_checks(times, friends, cfg, A, B, C, D):
    """v5.68 (#522): /prr/api/live."""
    server.LIVE_SEEN[0] = live = server.LiveSeen()
    store = server.OmpStore(None, None, b"k" * 32, log=LOG.append)

    def get(now, ip="7.7.7.7", limiter=None, method="GET"):
        return server.web_answer(method, "/prr/api/live", {}, {}, b"", ip, times, friends, now, store=store,
                                 limiter=limiter, track_names=server.track_names(cfg))
    # online: member phones by member id, a request within 300 s counts and not after
    t = time.time()
    server.answer_for(sync("1111111111111111"), times)
    server.answer_for(sync("1111111111111111"), times)            # the same phone twice: one player
    server.answer_for(sync("2222222222222222"), times)
    st, hdr, data, info = get(t + 1)
    assert st == 200 and data["online"] == 2 and data["window_s"] == 300, (st, data)
    assert hdr == {"Cache-Control": "max-age=15", "X-Robots-Tag": "noindex"}, hdr
    assert info == "public live: online 2, racing 0, rooms 0, lobby 0", info
    assert set(live.last) == {times.members[server.private_player_key(times.server_key, "a", a)]
                              for a in ("1111111111111111", "2222222222222222")}, live.last  # member ids
    assert get(t + 299)[2]["online"] == 2 and get(t + 301)[2]["online"] == 0
    assert live.online(t + 301, 3600) == 2 and len(live.last) == 2  # v5.71: kept 1 h (online_1h)
    assert live.online(t + 3601) == 0 and live.last == {}           # pruned
    # a phone without ids is not counted; a player key without a member is
    server.answer_for(sync(""), times)
    assert live.online(time.time()) == 0
    live.seen(None, "a:" + "f" * 32, 1000)
    live.seen(server.NO_MEMBER, "a:" + "e" * 32, 1000)
    live.seen(A, "a:" + "d" * 32, 1000)
    assert live.online(1000) == 3 and live.online(1299) == 3 and live.online(1300) == 0
    small = server.LiveSeen(keys_max=2)
    for m in (A, B, C):
        small.seen(m, None, 5)
    assert list(small.last) == [B, C]
    # site API calls don't count
    server.LIVE_SEEN[0] = live = server.LiveSeen()
    for path in ("/prr/api/live", "/prr/api/matches", "/prr/api/me"):
        server.web_answer("GET", path, {}, {}, b"", "7.7.7.7", times, friends, T0, store=store)
    assert live.last == {}
    # rooms: none before a StartMatch (a FinishedMatch alone opens a match with no cars)
    store.report(7, [(C, 1, 70000, 0), (D, 1, 71000, 0)], 31, 26, 3, T0, sender=C)
    assert len(store.open) == 1 and get(T0)[2]["rooms"] == [] and get(T0)[2]["racing"] == 0
    store.started(7, [(A, 201), (B, 202), (server.GUEST_VALUE + 1, 203)], 11, 24, 3, T0 + 10)
    store.open[store.key(7, [A, B, server.GUEST_VALUE + 1])]["league"] = 2
    data = get(T0 + 10 + 179)[2]
    assert data["racing"] == 3 and data["rooms"] == [
        {"league": 2, "track": 24, "track_name": "Bathurst", "laps": 3, "players": 3, "minutes": 2,
         "private": False, "state": "racing", "max": None, "names": ["Alice", "Bob", "Guest"]}], data
    assert get(T0 + 10 + 59)[2]["rooms"][0]["minutes"] == 0 and get(T0 + 10 + 60)[2]["rooms"][0]["minutes"] == 1
    # private (invite) rooms: only private, players, minutes; a Race Selector match opened
    # before v5.98: not shown at all (#689)
    store.started(8, [(C, 201), (D, 202)], 12, 26, 2, T0 + 20)
    store.open[store.key(8, [C, D])]["private"] = True
    store.started(9, [(A, 201), (C, 202)], 13, 72, 3, T0 + 30, selector=True)
    data = get(T0 + 100)[2]
    priv = {"private": True, "players": 2, "minutes": 1, "state": "racing", "max": None}
    assert data["racing"] == 5 and data["rooms"][1:] == [priv], data
    assert not keys_in(data) & {"member", "pid", "name", "started", "settled", "value", "id", "match", "week"}, \
        keys_in(data)
    assert str(A) not in json.dumps(data) and str(T0) not in json.dumps(data)
    assert server.live_log(store, live, T0 + 100) == "online 0, racing 5, rooms 2, lobby 0"
    # gone after settling (every starter reported)
    store.report(7, [(A, 1, 60000, 0), (B, 1, 61000, 0), (server.GUEST_VALUE + 1, 1, 62000, 0)], 11, 24, 3,
                 T0 + 200, sender=A)
    store.report(7, [(A, 1, 60000, 0), (B, 1, 61000, 0), (server.GUEST_VALUE + 1, 1, 62000, 0)], 11, 24, 3,
                 T0 + 200, sender=B)
    store.report(7, [(A, 1, 60000, 0), (B, 1, 61000, 0), (server.GUEST_VALUE + 1, 1, 62000, 0)], 11, 24, 3,
                 T0 + 200, sender=server.GUEST_VALUE + 1)
    data = get(T0 + 200)[2]
    assert data["racing"] == 2 and len(data["rooms"]) == 1 and all(r["private"] for r in data["rooms"]), data
    store.settle_due(T0 + 30 + server.settle_cap(3))                # the cap settles the rest
    assert get(T0 + 30 + server.settle_cap(3))[2]["rooms"] == []
    # public: no cookie, GET only, rate limited
    assert get(T0, method="POST")[0] == 405
    lim = server.RateLimit(n=2)
    assert [get(T0, ip="3.3.3.3", limiter=lim)[0] for _ in range(3)] == [200, 200, 429]
    assert server.PUBLIC_RE.fullmatch("live") and not server.PUBLIC_RE.fullmatch("live/x")
    server.LIVE_SEEN[0] = server.LiveSeen()
    return store


def card_roster_checks(cfg, A, B, C, D):
    """v7.40 (#1672): racing cards hold only the players still racing."""
    store = server.OmpStore(None, None, b"k" * 32, log=LOG.append)
    live = server.LiveSeen()
    G = server.GUEST_VALUE + 1
    names = server.track_names(cfg)

    def cards(now):
        data = server.live_answer(store, names, live, now)[0]
        assert data["racing"] == sum(server.racing_by_league(store).values()), data
        return data["racing"], [r["players"] for r in data["rooms"]]

    roster = [A, B, C, G]
    rows = lambda me, st: [(v, st if v == me else 0, 70000 if v == me and st == 1 else 0, 0) for v in roster]
    store.started(7, [(A, 201), (B, 202), (C, 203), (G, 204)], 11, 24, 3, T0)
    assert cards(T0 + 10) == (4, [4])
    store.report(7, rows(A, 1), 11, 24, 3, T0 + 200, sender=A)            # A finished: off the card
    assert cards(T0 + 201) == (3, [3])
    # B quits without a report and starts a newer race with D: B only on the newer card
    store.started(7, [(B, 201), (D, 202)], 12, 26, 3, T0 + 220)
    assert cards(T0 + 221) == (4, [2, 2])
    store.report(7, rows(C, 2), 11, 24, 3, T0 + 230, sender=C)            # C left: off the card
    assert cards(T0 + 231) == (3, [1, 2])                                 # the guest stays
    store.report(7, rows(G, 1), 11, 24, 3, T0 + 240, sender=G)
    assert cards(T0 + 241) == (2, [2])                                    # nobody left: card not shown
    k = store.key(7, roster)
    assert k in store.open and len(store.open[k]["reports"]) == 3         # the match still waits for B
    names_left = server.live_answer(store, names, live, T0 + 241)[0]["rooms"][0]
    assert names_left["track"] == 26 and names_left["players"] == 2, names_left
    store.settle_due(T0 + 200 + server.SETTLE_AFTER_S)                    # settled as before
    assert k not in store.open


def dashboard_checks(times, friends, cfg, names, d):
    """v5.71 (#542, #374): lobby rooms from MP's status file, names with
    the opt-out, /prr/api/top, /prr/api/status."""
    A, B, C, D, S, H, A2 = sorted(names)
    hid = os.path.join(d, "hidden-dash.txt")
    with open(hid, "w") as f:
        f.write(f"member {H}\n")
    hidden = server.HiddenList(hid, log=LOG.append)
    store = server.OmpStore(None, None, b"k" * 32, log=LOG.append)
    mpath = os.path.join(d, "mp-status.json")
    server.MP_STATUS[0] = mp = server.MpStatus(mpath)
    server.LIVE_SEEN[0] = live = server.LiveSeen()

    def get(what, now):
        mp.next_check = 0                                       # re-read the file at once
        st, hdr, data, info = server.web_answer("GET", "/prr/api/" + what, {}, {}, b"", "7.7.7.7", times, friends,
                                                now, store=store, hidden=hidden,
                                                track_names=server.track_names(cfg))
        assert st == 200, (what, st, data)
        text = json.dumps(data)
        for m in names:                                         # never a member id or a pid
            assert str(m) not in text and store.pid(m) not in text, (m, text)
        assert not keys_in(data) & {"member", "members", "pid", "started", "settled", "seconds", "id"}, data
        return data, info, hdr

    def write_mp(now, entries, **counts):
        with open(mpath, "w") as f:
            json.dump(dict({"version": "0.28", "updated": now, "rooms": len(entries), "in_rooms": 0,
                            "searching": 0, "room_list": entries}, **counts), f)

    t = T0 + 50000
    room = lambda state, members, players=None, private=False, seconds=130, league=2, mx=10: {
        "state": state, "private": private, "league": league, "players": players or len(members), "max": mx,
        "seconds": seconds, "members": members}
    # missing file: no lobby rooms, MP counts null
    data, info, _ = get("live", t)
    assert data["lobby"] == [] and data["rooms_open"] == 0 and info.endswith("lobby 0"), data
    assert get("status", t)[0]["rooms"] is None
    # lobby rooms: public with names (hidden -> Player N, shadowed -> Player N, no member -> Guest),
    # private without names, started ones skipped; oldest first
    write_mp(t - 5, [room("filling", [A, H, S], players=4, seconds=70),
                     room("locked", [B], seconds=200, league=1, mx=10),
                     room("filling", [C, D], private=True, seconds=30, league=1, mx=2),
                     room("filling", [4242], private=True, seconds=20, league=0, mx=10),  # MP v0.26-v0.31 selector
                     room("started", [A2], seconds=400)], rooms=4, in_rooms=9, searching=6)
    data, info, hdr = get("live", t)
    assert hdr["Cache-Control"] == "max-age=15"
    assert data["lobby"] == [
        {"state": "lobby", "private": False, "players": 1, "max": 10, "minutes": 3, "league": 1, "names": ["Bob"]},
        {"state": "lobby", "private": False, "players": 4, "max": 10, "minutes": 1, "league": 2,
         "names": ["Alice", "Player 2", "Player 3", "Guest"]},
        {"state": "lobby", "private": True, "players": 2, "max": 2, "minutes": 0}], data["lobby"]
    assert data["in_lobby"] == 7 and data["rooms_open"] == 3 and info.endswith("lobby 3"), (data, info)
    assert "Carol" not in json.dumps(data) and "Dave" not in json.dumps(data), "private room names leaked"
    # the same players racing (CC has their StartMatch): shown once, as racing, with MP's max
    store.started(7, [(A, 201), (H, 202), (S, 203)], 11, 24, 3, t)
    data = get("live", t + 1)[0]
    assert len(data["rooms"]) == 1 and data["rooms"][0]["state"] == "racing" and data["rooms"][0]["max"] == 10
    assert data["rooms"][0]["names"] == ["Alice", "Player 2", "Player 3"], data["rooms"][0]
    assert [r["players"] for r in data["lobby"]] == [1, 2] and data["rooms_open"] == 3, data
    # a private racing room: no names
    store.started(8, [(C, 201), (D, 202)], 12, 26, 2, t)
    store.open[store.key(8, [C, D])]["private"] = True
    data = get("live", t + 2)[0]
    assert "names" not in data["rooms"][1] and data["rooms"][1]["private"] and data["rooms"][1]["max"] == 2
    assert "Carol" not in json.dumps(data)
    # stale file (updated > 60 s ago): racing rooms only, MP counts null; a broken file the same
    assert get("live", t + 70)[0]["lobby"] == [] and len(get("live", t + 70)[0]["rooms"]) == 2
    assert get("status", t + 70)[0]["rooms"] is None
    with open(mpath, "w") as f:
        f.write("{not json")
    assert get("live", t + 3)[0]["lobby"] == []
    write_mp(t, [{"state": "filling", "players": "x"}, room("filling", [B, -5, 0x80000001], players=3)])
    assert get("live", t + 3)[0]["lobby"][0]["names"] == ["Bob", "Guest", "Guest"]   # bad entry / ids skipped
    # status (#374): online 5 min / 1 h, players today, races today, MP counts; minutes only
    write_mp(t, [room("filling", [B])], rooms=1, in_rooms=1, searching=1)
    live.since = t - 7200 + 17
    for m, at in ((C, t - 4000), (B, t - 1000), (A, t - 100)):        # requests come in time order
        live.seen(m, None, at)
    st, info, hdr = get("status", t)
    assert hdr == {"Cache-Control": "max-age=30", "X-Robots-Tag": "noindex"}, hdr
    assert st == {"online_5m": 1, "online_1h": 2, "players_today": 3, "races_today": 0, "rooms": 1, "in_rooms": 1,
                  "searching": 1, "registered": len(set(times.members.values())),
                  "since": server.utc_minute(t - 7200 + 17), "updated": server.utc_minute(t)}, st
    # v5.77: registered = member ids given out, hidden players included; a number only
    n_members = st["registered"]
    assert n_members >= len(names) and H in times.by_member              # the hidden member counts
    times.member_id("tst:new-player")
    assert get("status", t)[0]["registered"] == n_members + 1
    assert server.status_answer(store, live, t, mp)[0]["registered"] is None   # no Times: unknown
    assert len(st["since"]) == 17 and st["since"].endswith("Z"), st["since"]
    assert server.LiveSeen().players_today(t) == 0
    live.seen(D, None, t + 86400)                                   # the next UTC day starts again
    assert live.players_today(t + 86400) == 1 and live.players_today(t) == 0
    # top 10 (v5.82): races = every valid finish in a public room of 2+ starters (a solo finisher too);
    # wins / podiums only with 2+ valid finishers; ties to the first
    store = server.OmpStore(None, None, b"k" * 32, log=LOG.append)
    n = [0]

    def race(order, private=False, selector=False, dnf=(), times=None):
        n[0] += 1
        players = [dict(member=m, car=1, position=i + 1, status="dnf" if m in dnf else "finished",
                        time_ms=None if m in dnf else (times or {}).get(m, 100000 + i), reports=1,
                        rating_before=None, rating_after=None)
                   for i, m in enumerate(order)]
        rec = dict(id=900 + n[0], week=7, track=24, laps=3, league=1, started=t + n[0] * 600,
                   settled=t + n[0] * 600 + 300, settled_by="all", ranked=False, players=players)
        if private:
            rec["private"] = True
        if selector:
            rec["selector"] = True
        store.append(rec)
    race([B, A, C, D])                  # B win; A, C podium
    race([A, B, C])                     # A win: A and B both 1 win, B got there first
    race([C, D], private=True)          # invite: not counted
    race([D, C], selector=True)         # Race Selector: not counted
    race([D, A], dnf=(A,))              # one finisher (v5.82): a race for D, no win or podium
    race([H, S, 0])                     # hidden and shadowed players and a guest
    race([H, D])
    top, info, hdr = get("top", t)
    assert hdr == {"Cache-Control": "max-age=60", "X-Robots-Tag": "noindex"}, hdr
    assert top["races_counted"] == 5 and info == "public top: 5 races counted", top
    assert top["wins"] == [{"pos": 1, "name": "Player 1", "value": 2}, {"pos": 2, "name": "Bob", "value": 1},
                           {"pos": 3, "name": "Alice", "value": 1}], top["wins"]
    assert [(r["name"], r["value"]) for r in top["podiums"]] == [
        ("Bob", 2), ("Alice", 2), ("Carol", 2), ("Player 4", 2), ("Player 5", 1), ("Dave", 1)], top["podiums"]
    assert [(r["name"], r["value"]) for r in top["races"]] == [
        ("Dave", 3), ("Bob", 2), ("Alice", 2), ("Carol", 2), ("Player 5", 2), ("Player 6", 1)], top["races"]
    assert top["updated"] == server.utc_minute(t + 7 * 600 + 300)
    first = store.top()
    assert store.top() is first, "sorted once per change, not per request"
    race([A, B])
    assert store.top() is not first and store.top()["wins"][:2] == [(H, 2), (A, 2)]   # H reached 2 first
    # rebuilt from the results file at start
    res = os.path.join(d, "top-results.jsonl")
    with open(res, "w") as f:
        for rec in store.records:
            f.write(json.dumps(rec) + "\n")
    again = server.OmpStore(None, res, b"k" * 32, log=LOG.append)
    assert again.top() == store.top() and again.top_races == 6
    # v5.82: an impossible time (below laps x MIN_LAP_MS, 15 s since v6.90, e.g. a stored 0:40 for 3 laps)
    # is no finish; the other valid finisher is alone: a race, no win. (v5.82's 0:51 for 3 laps is a finish
    # since v6.90 unless the track has an --lb-floors entry, #1284.)
    odd = server.OmpStore(None, None, b"k" * 32, log=LOG.append)
    store, keep = odd, store
    race([A, B], times={A: 40000, B: 300000})
    race([C], times={C: 300000})                                     # a room of 1 starter: not counted
    assert odd.top_counts == {"wins": {}, "podiums": {}, "races": {B: [1, 0]}}, odd.top_counts
    assert odd.races_finished(A) == 0 and odd.races_finished(B) == 1 and odd.races_finished(C) == 0
    store = keep
    # top with 11+ players: 10 rows
    big = server.OmpStore(None, None, b"k" * 32, log=LOG.append)
    big.append(dict(id=1, week=7, track=24, laps=3, league=1, started=t, settled=t, settled_by="all", ranked=False,
                    players=[dict(member=1000 + i, car=1, position=i + 1, status="finished", time_ms=100000 + i,
                                  reports=1, rating_before=None, rating_after=None) for i in range(12)]))
    assert len(big.top()["races"]) == 10 and len(big.top()["wins"]) == 1
    server.MP_STATUS[0] = server.MpStatus(None)
    server.LIVE_SEEN[0] = server.LiveSeen()


def rating_math_checks():
    """v5.79 (#263): rating_changes, the pure maths."""
    ch = server.rating_changes

    def rows(*sts):
        return [dict(member=1000 + i, status=s, position=i + 1) for i, s in enumerate(sts)]

    def snap(*ratings):
        """A rating snapshot for rows(): the i-th player (member 1000 + i) at ratings[i]."""
        return {1000 + i: r for i, r in enumerate(ratings)}
    F, L, X = "finished", "left", "dnf"
    # 2 players at 1000: +16 / -16 (K 32 / (n - 1) x (1 - 0.5))
    assert ch(rows(F, F), {}) == (True, {0: 16, 1: -16})
    # 3 at 1000: +16, 0, -16
    assert ch(rows(F, F, F), {}) == (True, {0: 16, 1: 0, 2: -16})
    # 1000 beats 1200: E = 0.2403, +24; the 1200 player -24
    assert ch(rows(F, F), snap(1000, 1200)) == (True, {0: 24, 1: -24})
    assert ch(rows(F, F), snap(1200, 1000)) == (True, {0: 8, 1: -8})
    # v6.69 (#1177, Tom 2026-11-27 option A): one Elo over every starter, the
    # finishers by position, every non-finisher (left or dnf) last, K / (starters - 1);
    # non-finishers are not rated against each other (R1), so they never gain
    q, c = ch(rows(F, F, F, X, L), {})                               # 3 of 5: quorum
    assert q and c == {0: 16, 1: 8, 2: 0, 3: -12, 4: -12}, c
    assert ch(rows(F, F, L), {}) == (True, {0: 16, 1: 0, 2: -16})    # 2nd beat the quitter: 0, not -16
    q, c = ch(rows(F, F, F, F, X, X), {})                            # 4 of 6
    assert q and c == {0: 16, 1: 10, 2: 3, 3: -3, 4: -13, 5: -13}, c
    # Laguna Seca 2026-11-27 (v6.68 gave +15 / -15 / -14 / -15): 2nd of 4 gains now
    assert ch(rows(F, F, X, L), snap(1030, 1016, 984, 992)) == (
        True, {0: 15, 1: 5, 2: -9, 3: -10})
    # a quitter always loses more than the last finisher (equal ratings)
    for sts in ((F, F, L), (F, F, L, X), (F, F, F, L), (F, F, F, L, L, X), (F, F, F, F, X, X)):
        c = ch(rows(*sts), {})[1]
        last = max(i for i, s in enumerate(sts) if s == F)
        assert all(c[i] < c[last] for i, s in enumerate(sts) if s != F), (sts, c)
    # with a quorum, no forfeit and equal ratings a race is zero-sum (before rounding)
    assert abs(sum(ch(rows(F, F, F, L, L, X), {})[1].values())) <= 1
    # a low-rated quitter never gains from a high-rated one (they are not rated against each other)
    assert ch(rows(F, F, L, X), snap(1000, 1000, 800, 1500))[1][2] < 0
    assert ch(rows(F, L), snap(1000, 1200)) == (True, {1: -24})
    # v6.28 (#765, Tom 2026-11-17): quorum = at least half the starters, rounded up
    assert ch(rows(F, L), {}) == (True, {1: -16})                    # 1v1 quit: full loss (no lap data yet); 1 of 2
    assert ch(rows(F, X), {}) == (True, {1: -16})                    # a dropped phone counts as a quit (Tom 2026-11-15)
    assert ch(rows(F, F, L, X), {}) == (True, {0: 16, 1: 5, 2: -11, 3: -11})   # 2 of 4 (Suzuka 2026-11-17): rated
    q, c = ch(rows(F, F, F, L, L, X), {})                            # 3 of 6: rated
    assert q and c == {0: 16, 1: 10, 2: 3, 3: -10, 4: -10, 5: -10}, c
    # no quorum: the finishers don't change, every non-finisher loses (rated against every starter)
    assert ch(rows(F, F, L, L, X), {}) == (False, {2: -8, 3: -8, 4: -8})      # 2 of 5
    assert ch(rows(F, L, X), {}) == (False, {1: -8, 2: -8})          # 1 of 3
    assert ch(rows(F, L, L, X), {}) == (False, {1: -5, 2: -5, 3: -5})
    assert ch(rows(L, X), {}) == (False, {})                         # no finisher: nothing
    assert ch(rows(X, X, L), {}) == (False, {})
    assert ch(rows(F), {}) == (False, {})                            # alone: nothing
    # R2 (hard rule): a forfeit winner (the only finisher) never gains, any room size, left or dnf
    for sts in ((F, L), (F, X), (F, L, L), (F, X, L), (F, L, X, X), (L, F, X), (X, X, X, F)):
        q, c = ch(rows(*sts), {1000 + i: 900 + 150 * i for i in range(len(sts))})
        w = sts.index(F)
        assert w not in c and all(v < 0 for v in c.values()) and len(c) == len(sts) - 1, (sts, c)
    # v6.69 (#1177, Tom 2026-11-27): a forfeit win counts with 3+ starters when the quitter
    # who lasted longest completed 2+ laps (laps_ms from MP's lap file)
    def lapped(sts, laps):
        out = rows(*sts)
        for p, k in zip(out, laps):
            if k is not None:
                p["laps_ms"] = [60000] * k
        return out
    assert ch(lapped((F, L, X), (None, 2, 0)), {}) == (False, {0: 16, 1: -8, 2: -8})   # +16 (32/2 x 1), no quorum
    assert ch(lapped((F, L, X), (None, 1, 1)), {}) == (False, {1: -8, 2: -8})          # 1 lap: R2
    assert ch(lapped((F, L), (None, 3)), {}) == (True, {1: -16})                       # 1v1: R2 whatever the laps
    assert ch(lapped((F, L, L, X), (None, 0, 2, 5)), {})[1][0] == 16                   # the longest-lasting counts
    assert ch(rows(F, L, X), {}) == (False, {1: -8, 2: -8})                            # no lap data: R2
    assert ch(lapped((F, L, server.OMP_NOSHOW), (None, 4, None)), {}) == (True, {1: -16})              # a no-show is no starter: a 1v1
    # v6.30 (#891): a no-show (dropped by MP from the grid) is not a starter: no change, out of the quorum
    N = server.OMP_NOSHOW
    assert ch(rows(F, F, N), {}) == (True, {0: 16, 1: -16})          # as the 2-room without it
    assert ch(rows(F, L, X, N), {}) == ch(rows(F, L, X), {})           # 1 of 3 starters: no quorum
    assert ch(rows(F, F, L, N, N), {}) == (True, {0: 16, 1: 0, 2: -16})     # 2 of 3 starters: quorum
    assert ch(rows(F, N), {}) == (False, {})                         # 1v1 no-show: one starter, nothing
    assert ch(rows(N, N), {}) == (False, {})
    rec = {"players": [dict(member=1000, status=F, position=1, time_ms=100000), dict(member=1001, status=N)]}
    assert server.omp_forfeit(rec) is None and server.OmpStore.valid_finishers(rec) == []
    rec["players"].append(dict(member=900002, status=L))
    assert server.omp_forfeit(rec) is rec["players"][0] and len(server.omp_starters(rec)) == 2
    # v6.69: beating a high-rated quitter gains like beating any high-rated starter
    q, c = ch(rows(F, F, L), snap(1000, 1000, 2500))
    assert c == {0: 24, 1: 8, 2: -32}, c
    # a guest counts as an opponent at 1000; members not in the snapshot = 1000
    g = [dict(member=0, status=F, position=1), dict(member=1001, status=F, position=2)]
    assert ch(g, {1001: 1200}) == (True, {0: 24, 1: -24})
    # rounding: half away from zero
    assert [server.rating_round(x) for x in (0.5, -0.5, 1.49, -1.5, 0.0)] == [1, -1, 1, -2, 0]
    # modes and dates
    try:
        server.OmpRatings(mode="maybe")
        raise AssertionError("bad mode taken")
    except ValueError:
        pass
    try:
        server.OmpRatings(start="2027-13-01")
        raise AssertionError("bad date taken")
    except ValueError:
        pass
    r = server.OmpRatings(mode="shadow")
    assert r.mode_at(T0) == "shadow" and r.mode_at(T0 + 10 ** 8) == "shadow"   # no start: stays shadow
    r = server.OmpRatings(mode="shadow", start="2027-01-16")
    t16 = T0 + 16 * 3600                                             # 2027-01-16 00:00 UTC
    assert r.mode_at(t16 - 1) == "shadow" and r.mode_at(t16) == "on"
    assert server.OmpRatings(mode="off", start="2027-01-16").mode_at(t16) == "off"
    assert server.OmpRatings(mode="on", start="2027-01-20").mode_at(T0) == "on"


def rating_r(x):
    return server.rating_round(x)


def ratings_checks(times, friends, cfg, names, d):
    """v5.79 (#263): modes, files, snapshot, reply columns, the public API."""
    A, B, C, D, S, H, A2 = sorted(names)
    GUEST = server.GUEST_VALUE + 1
    real, shadow = os.path.join(d, "ratings.json"), os.path.join(d, "ratings-shadow.json")
    slog = os.path.join(d, "ratings-shadow.jsonl")
    t16 = T0 + 16 * 3600                                             # --ratings-start 2027-01-16
    n = [5000]
    hid = os.path.join(d, "hidden-ratings.txt")
    with open(hid, "w") as f:
        f.write(f"member {H}\n")
    hidden = server.HiddenList(hid, log=LOG.append)

    def room(store, t, results, selector=False, all_report=True):
        """Open a room at t (StartMatch), report (value, status, ms), settle."""
        n[0] += 1
        store.started(7, [(v, 1) for v, _s, _ms in results], n[0], 24, 3, t, selector=selector)
        rows = [(v, s, ms, 0) for v, s, ms in results]
        for v, _s, _ms in (results if all_report else results[:1]):
            LOG.append(store.report(7, rows, n[0], 24, 3, t + 200, v))
        store.settle_due(t + 2000)
        assert not store.open
        return store.records[-1]

    def reply_ratings(store, rows, now, slot=0):
        side = server.OmpStore(None, None, b"k" * 32, log=LOG.append, ratings=store.ratings)   # keeps store clean
        out = server.finished_match_reply(cfg, finished(7, rows, slot), now, store=side, member=rows[slot][0])[0]
        k = len(rows)
        vals = struct.unpack_from(f"<{9 + 6 * k}I", out)
        return [(vals[9 + 6 * i + 4], vals[9 + 6 * i + 5]) for i in range(k)]

    def api(store, ratings, path="/prr/api/ratings", query=None, now=T0):
        st, hdr, data, _ = server.web_answer("GET", path, query or {}, {}, b"", "8.8.8.8", times, friends, now,
                                             store=store, hidden=hidden)
        assert st == 200 and hdr == {"Cache-Control": "max-age=60", "X-Robots-Tag": "noindex"}, (st, hdr)
        return data

    # --- off: nothing rated, nothing written, 1000 / 1000 -----------------------------
    ro = server.OmpRatings(real, shadow, slog, "off", "2027-01-16", log=LOG.append)
    store = server.OmpStore(None, None, b"k" * 32, log=LOG.append, ratings=ro)
    rec = room(store, T0, [(A, 1, 60000), (B, 1, 61000)])
    assert rec["ranked"] is False and all(p["rating_before"] is None for p in rec["players"]), rec
    assert not any(os.path.exists(p) for p in (real, shadow, slog))
    assert reply_ratings(store, [(A, 1, 60000, 0), (B, 1, 61000, 0)], T0) == [(1000, 1000), (1000, 1000)]
    assert api(store, ro) == {"ranked": False, "starts": "2027-01-16"}

    # --- shadow: only the shadow files; reply 1000 / 1000; record unranked -------------
    rs = server.OmpRatings(real, shadow, slog, "shadow", "2027-01-16", log=LOG.append)
    store = server.OmpStore(None, None, b"k" * 32, log=LOG.append, ratings=rs)
    rec = room(store, T0, [(A, 1, 60000), (B, 1, 61000), (GUEST, 1, 62000)])
    assert rec["ranked"] is False and all(p["rating_before"] is None for p in rec["players"]), rec
    assert not os.path.exists(real) and os.path.exists(shadow) and os.path.exists(slog)
    assert rs.tables["shadow"][A]["rating"] == 1016 and rs.tables["shadow"][B]["rating"] == 1000
    assert rs.tables["on"] == {} and GUEST not in rs.tables["shadow"]
    assert any("rated (shadow)" in x for x in LOG), LOG[-3:]
    with open(slog) as f:
        line = json.loads(f.readlines()[-1])
    assert line == {"id": rec["id"], "settled": rec["settled"], "n": 3, "quorum": True,
                    "players": [{"member": A, "before": 1000, "after": 1016, "change": 16},
                                {"member": B, "before": 1000, "after": 1000, "change": 0}]}, line
    with open(shadow) as f:
        data = json.load(f)
    assert data["version"] == 1 and data["mode"] == "shadow" and data["players"][str(A)]["rating"] == 1016
    assert reply_ratings(store, [(A, 1, 60000, 0), (B, 1, 61000, 0)], T0 + 300) == [(1000, 1000), (1000, 1000)]
    pub = api(store, rs, now=T0 + 300)
    assert pub == {"ranked": False, "starts": "2027-01-16"} and "1016" not in json.dumps(pub)
    # a leaver with no quorum loses in shadow too (decision 2); 1 of 3 (a 1v1 has a quorum since v6.28)
    rec = room(store, T0 + 400, [(C, 1, 60000), (D, 2, 30000), (GUEST, 2, 30000)])
    assert [p["status"] for p in rec["players"]] == ["finished", "left", "left"]
    assert rs.tables["shadow"][D]["rating"] == 992 and C not in rs.tables["shadow"]     # v6.69: -8 (K / 2), was -16
    # invite and Race Selector rooms: no snapshot, never rated (decision 6)
    class Private:
        def is_private(self, members, now):
            return True
    keep = server.OMP_INVITES[0]
    server.OMP_INVITES[0] = Private()
    try:
        before = dict(rs.tables["shadow"])
        rec = room(store, T0 + 500, [(A, 1, 60000), (C, 1, 61000)])
        assert rec.get("private") and rec["ranked"] is False and rs.tables["shadow"] == before
    finally:
        server.OMP_INVITES[0] = keep
    kept = len(store.records)           # v5.98 (#689): a selector match opened before v5.98 settles to nothing
    room(store, T0 + 600, [(A, 1, 60000), (D, 1, 61000)], selector=True)
    assert len(store.records) == kept and rs.tables["shadow"] == before
    # a room that opens in shadow and settles after the start date stays shadow (unranked)
    n[0] += 1
    store.started(7, [(A, 1), (B, 2)], n[0], 24, 3, t16 - 100)
    assert store.open[store.key(7, [A, B])]["rating"]["mode"] == "shadow"
    store.report(7, [(A, 1, 60000, 0), (B, 1, 61000, 0)], n[0], 24, 3, t16 + 100, A)
    assert "rated (shadow)" in store.report(7, [(A, 1, 60000, 0), (B, 1, 61000, 0)], n[0], 24, 3, t16 + 100, B)
    rec = store.records[-1]
    assert rec["ranked"] is False and rs.tables["on"] == {} and rs.tables["shadow"][A]["rating"] > 1016

    # --- on by date: the real table starts empty (everyone 1000), the shadow is never read ---
    rec = room(store, t16 + 1000, [(A, 1, 60000), (B, 1, 61000)])
    assert rec["ranked"] is True, rec
    assert [(p["member"], p["rating_before"], p["rating_after"]) for p in rec["players"]] == [
        (A, 1000, 1016), (B, 1000, 984)], rec["players"]
    assert any(x.endswith(f"rated: {A} 1000->1016, {B} 1000->984") for x in LOG), LOG[-2:]
    with open(real) as f:
        data = json.load(f)
    assert data["mode"] == "on" and data["players"][str(A)] == {"rating": 1016, "races": 1, "finished": 1,
                                                                "updated": t16 + 1200}, data
    # the reply sends the stored rating, change 0 (A7); a guest 1000
    assert reply_ratings(store, [(A, 1, 1, 0), (B, 1, 2, 0), (GUEST, 1, 3, 0)], t16 + 3000) == [
        (1016, 1016), (984, 984), (1000, 1000)]
    # the test option still overrides
    server.OMP_RATING_TEST[0] = True
    try:
        assert reply_ratings(store, [(A, 1, 1, 0), (B, 1, 2, 0)], t16 + 3000) == [(1217, 1234), (996, 987)]
    finally:
        server.OMP_RATING_TEST[0] = False
    # snapshot: taken when the room opens; another room settled meanwhile doesn't change it
    n[0] += 1
    store.started(7, [(A, 1), (C, 2)], n[0], 24, 3, t16 + 4000)
    snap = store.open[store.key(7, [A, C])]["rating"]
    assert snap == {"mode": "on", "ratings": {str(A): 1016, str(C): 1000}}, snap
    store.started(7, [(A, 1), (D, 2)], n[0] + 1, 24, 3, t16 + 4001)
    store.report(7, [(A, 1, 60000, 0), (D, 1, 61000, 0)], n[0] + 1, 24, 3, t16 + 4100, A)
    store.report(7, [(A, 1, 60000, 0), (D, 1, 61000, 0)], n[0] + 1, 24, 3, t16 + 4100, D)
    a_now = rs.tables["on"][A]["rating"]
    assert a_now > 1016 and store.open[store.key(7, [A, C])]["rating"] == snap
    store.report(7, [(A, 1, 60000, 0), (C, 1, 61000, 0)], n[0], 24, 3, t16 + 4200, A)
    store.report(7, [(A, 1, 60000, 0), (C, 1, 61000, 0)], n[0], 24, 3, t16 + 4200, C)
    n[0] += 1
    rec = store.records[-1]
    a = rec["players"][0]
    exp = server.rating_round(32 * (1 - server.rating_expect(1016, 1000)))     # from the snapshot (1016)
    assert (a["rating_before"], a["rating_after"]) == (a_now, a_now + exp), (a, a_now, exp)
    # no quorum in on (v6.24, #765): the quitters (left and dnf) lose, the forfeit winner
    # doesn't change; the record is ranked (a rated row), so the losses show on the site
    rec = room(store, t16 + 5000, [(B, 1, 60000), (C, 2, 20000), (D, 0, NO)])
    assert rec["ranked"] is True
    assert [(p["member"], p["status"], p["rating_before"] is not None) for p in rec["players"]] == [
        (B, "finished", False), (C, "left", True), (D, "dnf", True)], rec["players"]
    assert all(p["rating_after"] < p["rating_before"] for p in rec["players"][1:]), rec["players"]
    assert any("rated, quitters only: " in x for x in LOG), LOG[-2:]
    # floor 100
    rs.tables["on"][D]["rating"] = rs.tables["on"][B]["rating"] = 105        # equal: D -16 -> 89 -> 100
    rec = room(store, t16 + 6000, [(B, 1, 60000), (D, 1, 61000)])
    assert rs.tables["on"][D]["rating"] == 100 and rec["players"][1]["rating_after"] == 100
    # the record line keeps the ratings (results file)
    assert rec["players"][0]["rating_before"] is not None

    # --- restart: the files reload; open rooms keep their snapshot -----------------
    table = {m: dict(e) for m, e in rs.tables["on"].items()}
    shadow_table = {m: dict(e) for m, e in rs.tables["shadow"].items()}
    rs2 = server.OmpRatings(real, shadow, slog, "on", "2027-01-16", log=LOG.append)
    assert rs2.tables["on"] == table and rs2.tables["shadow"] == shadow_table
    opn = os.path.join(d, "r-open.json")
    st1 = server.OmpStore(opn, None, b"k" * 32, log=LOG.append, ratings=rs2)
    st1.started(7, [(A, 1), (B, 2)], 99001, 24, 3, t16 + 7000)
    st2 = server.OmpStore(opn, None, b"k" * 32, log=LOG.append, ratings=rs2)
    assert st2.open[st2.key(7, [A, B])]["rating"]["ratings"][str(A)] == table[A]["rating"]

    # --- the public table (on): names only, hidden / shadowed = "Player", paging ------
    rs2.tables["on"][S] = {"rating": 2000, "races": 1, "finished": 1, "updated": t16}
    rs2.tables["on"][H] = {"rating": 1500, "races": 3, "finished": 3, "updated": t16}
    rs2.board = None
    store = server.OmpStore(None, None, b"k" * 32, log=LOG.append, ratings=rs2)
    pub = api(store, rs2, now=t16 + 8000)
    assert pub["ranked"] is True and pub["starts"] == "2027-01-16" and pub["next"] is None, pub
    assert pub["total"] == len(rs2.tables["on"]) == len(pub["players"])
    top = pub["players"][:2]
    assert top == [{"pos": 1, "name": "Player", "pid": None, "rating": 2000, "races": 1, "finished": 1},
                   {"pos": 2, "name": "Player", "pid": None, "rating": 1500, "races": 3, "finished": 3}], top
    assert [p["rating"] for p in pub["players"]] == sorted((p["rating"] for p in pub["players"]), reverse=True)
    row_a = next(p for p in pub["players"] if p["pid"] == store.pid(A))
    assert row_a["name"] == "Alice" and row_a["rating"] == rs2.tables["on"][A]["rating"]
    assert not keys_in(pub) & {"member", "updated", "value"} and str(A) not in json.dumps(
        [{k: v for k, v in p.items() if k != "rating"} for p in pub["players"]])
    page = api(store, rs2, query={"limit": ["2"], "offset": ["1"]}, now=t16 + 8000)
    assert [p["pos"] for p in page["players"]] == [2, 3] and page["next"] == 3, page
    assert api(store, rs2, query={"limit": ["x"], "offset": ["-5"]}, now=t16 + 8000)["players"][0]["pos"] == 1
    # v6.25 (#263): the player's rating and place on the public board (player page, My races)
    pos_a = next(p["pos"] for p in pub["players"] if p["pid"] == store.pid(A))
    assert server.rating_place(store, times, A) == {"rating": rs2.tables["on"][A]["rating"], "rating_pos": pos_a,
                                                     "rating_total": pub["total"]}
    assert server.rating_place(store, times, H)["rating_pos"] == 2           # hidden: keeps its place
    assert server.rating_place(store, times, 4242) == {"rating": None, "rating_pos": None,
                                                        "rating_total": pub["total"]}   # not rated yet
    off_store = server.OmpStore(None, None, b"k" * 32, log=LOG.append, ratings=server.OmpRatings(mode="shadow"))
    assert server.rating_place(off_store, times, A) == {}                    # not on: no keys
    mine = server.my_matches(A, times.by_member[A], {}, times, store, {}, {})
    assert (mine["rating"], mine["rating_pos"], mine["rating_total"]) == (
        rs2.tables["on"][A]["rating"], pos_a, pub["total"]), mine
    rs2.tables["on"][H]["rating"] = 999999                                   # hidden at the top, then banned
    rs2.board = None
    assert server.rating_place(store, times, H)["rating_pos"] == 1
    banned = times.member_banned
    times.member_banned = lambda m: m == H
    try:
        assert server.rating_place(store, times, H) == {"rating": None, "rating_pos": None,
                                                         "rating_total": pub["total"] - 1}
        assert server.rating_place(store, times, S)["rating_pos"] == 1
    finally:
        times.member_banned = banned
    rs2.tables["on"][H]["rating"] = 1500
    rs2.board = None

    # --- v6.25 (#263 B, option 1): the OMP card's leaderboard (10477 word 0 = 2) -------
    omp_req = struct.pack("<8I", 2, 2, 7, 0, 1, 1, 0, 0)
    now = t16 + 8000
    rows, me = server.omp_board_rows(rs2, omp_req, names[A][0], times, now)
    assert [r["i88"] for r in rows] == sorted((r["i88"] for r in rows), reverse=True), rows
    assert [r["i84"] for r in rows] == list(range(len(rows)))
    assert S not in [r["i18"] for r in rows], "a shadowed player is left out for others"
    assert rows[me]["i18"] == A and rows[me]["s1"] == "Alice" and rows[me]["i88"] == rs2.tables["on"][A]["rating"]
    assert rows[0]["i18"] == H and rows[0]["s1"] == "Hidden", "the site's hidden list is the site's only (as TT)"
    own, me_s = server.omp_board_rows(rs2, omp_req, names[S][0], times, now)
    assert own[me_s]["i18"] == S and own[me_s]["i88"] == 2000 and me_s == 0, "the asker always sees his own row"
    rs2.tables["on"].pop(D, None)
    rs2.board = None
    new, me_d = server.omp_board_rows(rs2, omp_req, names[D][0], times, now)
    assert me_d == len(new) - 1 and new[me_d]["i18"] == D and new[me_d]["i88"] == server.RATING_START, new[-1]
    assert D not in rs2.tables["on"], "an unrated asker's row is not stored"
    _, me_u = server.omp_board_rows(rs2, omp_req, "unknown", times, now)
    assert me_u == -1
    assert server.omp_board_rows(rs2, struct.pack("<8I", 0, 1, 7, 0, 1, 1, 0, 0), names[A][0], times, now) is None
    assert server.omp_board_rows(rs, omp_req, names[A][0], times, T0) is None, "shadow: answered as before"
    assert server.omp_board_rows(ro, omp_req, names[A][0], times, T0) is None, "off: answered as before"
    payload = blob.leaderboard_rows(rows, me, len(rows))
    assert struct.unpack_from("<i", payload)[0] == me
    # --- v6.25 (#263 B, option 3): StartMatch rows (key, stored rating, 0) -------------
    sm_on = server.OmpStore(None, None, b"k" * 32, log=LOG.append, ratings=rs2)
    out, info = server.start_match_reply(cfg, start(7, [(A, 1), (GUEST, 2), (D, 3)]), now, store=sm_on, member=A)
    v = struct.unpack(f"<{9 + 3 * 3}I", out)
    assert v[8] == 3 and v[9:] == (A, rs2.tables["on"][A]["rating"], 0, GUEST, 1000, 0, D, 1000, 0), v
    assert f"ratings {A} {rs2.tables['on'][A]['rating']}" in info, info
    sm_sh = server.OmpStore(None, None, b"k" * 32, log=LOG.append, ratings=rs)
    out = server.start_match_reply(cfg, start(7, [(A, 1), (B, 2)]), T0, store=sm_sh, member=A)[0]
    assert len(out) == 36 and struct.unpack("<9I", out)[8] == 0, "shadow: no rows, as before"
    # the report (shadow week check)
    text = server.ratings_report(shadow, slog, name=lambda m: names[m][1], n=2)
    assert "rated players" in text and "Alice" in text and "largest swings" in text, text
    text = server.ratings_report(shadow, slog, name=lambda m: names[m][1], n=10)     # v6.69: the quitter's -8 is not top 2
    assert "(quitter, no quorum)" in text, text


def keys_in(data):
    """Every dict key anywhere in a JSON value."""
    if isinstance(data, dict):
        return set(data) | set().union(*(keys_in(v) for v in data.values()))
    if isinstance(data, list):
        return set().union(set(), *(keys_in(v) for v in data))
    return set()


def main():
    d = tempfile.mkdtemp()
    key = b"k" * 32
    opn, res = os.path.join(d, "matches.json"), os.path.join(d, "results.jsonl")
    hid = os.path.join(d, "public-hidden.txt")
    sched = os.path.join(d, "s.json")
    with open(sched, "w") as f:
        json.dump({"week": 7, "seconds": 604800, "reward": 0, "cars": "X",
                   "races": [{"name": "Bathurst (bathurst-circuit-noon-24)", "track": 24, "laps": 3},
                             {"name": "Spa (spa-circuit-noon-26)", "track": 26, "laps": 3},
                             {"name": "Nurburgring GP (nuerburgring-gp-noon-72)", "track": 72, "laps": 3}]}, f)
    cfg = server.load_schedule(sched)
    assert server.track_names(cfg) == {24: "Bathurst", 26: "Spa", 72: "Nurburgring GP"}, server.track_names(cfg)

    times = server.Times(os.path.join(d, "t.json"), None, "PRR", False, server_key=key,
                         members_path=os.path.join(d, "m.json"), shadow_path=os.path.join(d, "sh.json"),
                         shadow_other=True)
    names = {}
    for n in ("Alice", "Bob", "Carol", "Dave", "Shady", "Hidden", "Alice"):    # two Alices (#178)
        k = f"h:{len(names):064x}"
        m = times.add_member(k)
        times.usernames[k] = n
        names[m] = (k, n)
    A, B, C, D, S, H, A2 = sorted(names)
    times.set_shadowed(names[S][0], True)
    store = server.OmpStore(opn, res, key, log=LOG.append)

    # --- the pid (R1) --------------------------------------------------------
    pid = hmac.new(key, b"pid" + struct.pack("<I", A), hashlib.sha256).hexdigest()[:12]
    assert store.pid(A) == pid and len(pid) == 12 and store.pid(B) != pid

    # --- settle: everyone reported -------------------------------------------
    sm = start(7, [(A, 201), (B, 202)], tail=(9, 0.5, 4.25, float("nan"), 1.0))
    r1, info = server.start_match_reply(cfg, sm, T0, store=store, member=A)
    assert "not stored" not in info and len(store.open) == 1, info
    server.start_match_reply(cfg, start(7, [(A, 201), (B, 202)], slot=1, tail=(8, 1, 2, 3, 4)), T0 + 1,
                             store=store, member=B)
    assert len(store.open) == 1                                      # the room's other phone
    # v5.93 (#638 S3): each phone's own car data, the room's other phone's too
    assert next(iter(store.open.values()))["sent"] == {str(A): {"start": [9, 0.5, 4.25, None, 1.0]},
                                                       str(B): {"start": [8, 1.0, 2.0, 3.0, 4.0]}}
    match = struct.unpack_from("<I", r1)[0]
    rep_a = finished(7, [(A, 1, 180000, 0), (B, 0, NO, 0)], slot=0)
    before = server.finished_match_reply(cfg, rep_a, T0 + 200, store=server.OmpStore(), member=A)[0]
    out, info = server.finished_match_reply(cfg, rep_a, T0 + 200, store=store, member=A)
    assert "report 1 of 2 kept" in info and not store.records, info
    assert struct.unpack_from("<I", out)[0] == match                  # the reply never waits
    # replies are the same with or without an open match in the store (but the id)
    assert out[4:] == before[4:], "FinishedMatch reply changed"
    out, info = server.finished_match_reply(cfg, finished(7, [(A, 1, 180000, 0), (B, 1, 185000, 0)], slot=1),
                                            T0 + 205, store=store, member=B)
    assert "settled (all)" in info and not store.open, info
    rec = store.records[0]
    assert set(rec) == {"id", "week", "track", "laps", "league", "started", "settled", "settled_by", "ranked",
                        "players"}, rec
    assert (rec["id"], rec["week"], rec["league"], rec["started"], rec["settled"], rec["settled_by"],
            rec["ranked"]) == (match, 7, 1, T0, T0 + 205, "all", False), rec
    assert rec["players"] == [
        dict(member=A, car=201, position=1, status="finished", time_ms=180000, reports=2, rating_before=None,
             rating_after=None, sent={"start": [9, 0.5, 4.25, None, 1.0], "finish": [483, 1.0, 2.0, 3.0, 4.0]}),
        dict(member=B, car=202, position=2, status="finished", time_ms=185000, reports=1, rating_before=None,
             rating_after=None, sent={"start": [8, 1.0, 2.0, 3.0, 4.0], "finish": [483, 1.0, 2.0, 3.0, 4.0]})
    ], rec["players"]
    # a late report for the settled room: same reply id, not stored
    out, info = server.finished_match_reply(cfg, rep_a, T0 + 230, store=store, member=A)
    assert struct.unpack_from("<I", out)[0] == match and "late report" in info and len(store.records) == 1, info

    # --- sender checks ---------------------------------------------------------
    _, info = server.start_match_reply(cfg, start(7, [(C, 1), (D, 2)], slot=0), T0 + 300, store=store, member=D)
    assert "not stored: sender" in info and not store.open, info
    _, info = server.finished_match_reply(cfg, finished(7, [(C, 1, 1000, 0)], slot=0), T0 + 300, store=store,
                                          member=D)
    assert "not stored: sender" in info and not store.open, info

    # --- timeout: 5 min after the first finished report (v5.82); disagreeing phones; bad times ----
    t = T0 + 1000
    server.start_match_reply(cfg, start(7, [(A, 1), (B, 2), (C, 3), (D, 4), (0x80000003, 5)], slot=0), t,
                             store=store, member=A)
    # A's phone: A finished 200 s; B 210 s; C not finished; D 0 ms (bad)
    store.report(7, [(A, 1, 200000, 0), (B, 1, 210000, 0), (C, 0, NO, 0), (D, 1, 0, 0), (0x80000003, 1, 230000, 0)],
                 None, 0, 0, t + 300, A)
    # C's phone (own report): C finished 220 s; B seen as 211 s
    store.report(7, [(A, 1, 200000, 0), (B, 1, 211000, 0), (C, 1, 220000, 0), (D, 0, NO, 0),
                     (0x80000003, 1, 230000, 0)], None, 0, 0, t + 310, C)
    # the guest's phone: B seen as 211 s again; D above the cap (3 laps x 10 min)
    store.report(7, [(A, 1, 200000, 0), (B, 1, 211000, 0), (C, 1, 220000, 0), (D, 1, 3 * 600000 + 1, 0),
                     (0x80000003, 1, 230000, 0)], None, 0, 0, t + 320, 0x80000003)
    assert store.settle_due(t + 300 + server.SETTLE_AFTER_S - 1) == 0 and store.open
    assert store.settle_due(t + 300 + server.SETTLE_AFTER_S) == 1 and not store.open
    rec = store.records[-1]
    got = [(p["member"], p["position"], p["status"], p["time_ms"], p["reports"]) for p in rec["players"]]
    assert got == [(A, 1, "finished", 200000, 3), (B, 2, "finished", 211000, 2), (C, 3, "finished", 220000, 2),
                   (0, 4, "finished", 230000, 3), (D, 5, "dnf", None, 3)], got
    assert rec["settled_by"] == "timeout" and any("settled (timeout)" in x for x in LOG), LOG
    # a tie with no own report: the first report's value wins
    m = dict(laps=3, reports={"1": [[9, 1, 95000, 0]], "2": [[9, 1, 96000, 0]]})
    assert store.resolve(m, 9) == ("finished", 95000, 1, 1)
    assert store.resolve(m, 10) == ("dnf", None, 0, 0)               # unreported
    # a quitter (Tom's races of 2026-11-03): status 2 (left) in his own report and the other's; v5.67
    # (#521): the status decides (v5.49-v5.66 read it as "position 2" and used the time rule)
    q_store = server.OmpStore(log=LOG.append)
    t, W, Q = T0 + 4000, 1000, 1001
    q_store.started(7, [(W, 201), (Q, 202)], 4242, 24, 3, t)
    q_store.report(7, [(Q, 2, 22942, 0), (W, 0, server.OMP_NO_TIME, 0)], 4242, 24, 3, t + 41, Q)
    note = q_store.report(7, [(Q, 2, 22942, 0), (W, 1, 23151, 0)], 4242, 24, 3, t + 42, W)
    got = [(p["member"], p["position"], p["status"], p["time_ms"]) for p in q_store.records[-1]["players"]]
    # v5.82: W's 23 s for 3 laps is the time the game ended W's race at Q's quit: below the floor, DNF
    assert got == [(W, 1, "dnf", None), (Q, 2, "left", None)], got    # Q decided by status 2
    assert f"{Q} 2 left (status 2)" in note, note
    # a race ended by the other quitting counts for nobody's unlocks (v5.51; v5.82: by the time floor)
    assert q_store.races_finished(W) == 0 and q_store.races_finished(Q) == 0
    # Tom's race of 2026-11-06 (match 586176931): 1000 quit, 1001 finished
    q_store.started(8, [(1000, 570), (1001, 605)], 5555, 26, 3, t + 100)
    q_store.report(8, [(1000, 2, 23759, 0), (1001, 0, server.OMP_NO_TIME, 0)], 5555, 26, 3, t + 140, 1000)
    q_store.report(8, [(1000, 2, 23759, 0), (1001, 1, 23932, 0)], 5555, 26, 3, t + 141, 1001)
    got = [(p["member"], p["position"], p["status"]) for p in q_store.records[-1]["players"]]
    assert got == [(1000, 1, "left"), (1001, 2, "dnf")], got        # v5.82: 1001's 24 s is no finish
    # 3 players, one quits (status 2): the two real finishers count, the quitter doesn't
    q_store.started(9, [(1000, 1), (1001, 2), (900002, 3)], 6666, 24, 3, t + 200)
    rows = [(1000, 1, 180000, 0), (1001, 1, 185000, 0), (900002, 2, 60000, 0)]
    for k, me in enumerate((1000, 1001, 900002)):
        q_store.report(9, rows, 6666, 24, 3, t + 400 + k, me)
    got = [(p["member"], p["position"], p["status"], p["time_ms"]) for p in q_store.records[-1]["players"]]
    assert got == [(1000, 1, "finished", 180000), (1001, 2, "finished", 185000), (900002, 3, "left", None)], got
    assert [q_store.races_finished(m) for m in (1000, 1001, 900002)] == [1, 1, 0]
    # v5.67: status 2 = left even with a longer time than the finishers (no time rule needed)
    q_store.started(11, [(2000, 1), (2001, 2)], 8881, 24, 3, t + 210)
    for me in (2000, 2001):
        q_store.report(11, [(2000, 1, 180000, 0), (2001, 2, 190000, 0)], 8881, 24, 3, t + 220, me)
    assert [(p["member"], p["status"], p["time_ms"]) for p in q_store.records[-1]["players"]] == [
        (2000, "finished", 180000), (2001, "left", None)]
    # status 3 (disconnected) and 0 (nothing): dnf
    q_store.started(12, [(2000, 1), (2001, 2), (2002, 3)], 8882, 24, 3, t + 230)
    for me in (2000,):
        q_store.report(12, [(2000, 1, 180000, 0), (2001, 3, 90000, 1), (2002, 0, NO, 0)], 8882, 24, 3, t + 240, me)
    q_store.settle_due(t + 240 + server.SETTLE_AFTER_S)
    assert [(p["member"], p["position"], p["status"]) for p in q_store.records[-1]["players"]] == [
        (2000, 1, "finished"), (2001, 2, "dnf"), (2002, 3, "dnf")], q_store.records[-1]["players"]
    # fallback (v5.51's time rule), only for a status code not in OMP_STATUS (4, not traced): a "finished"
    # code-4 player with a shorter time than a status-1 finisher is left; with a longer time stays finished
    q_store.started(13, [(2000, 1), (2001, 2), (2002, 3)], 8883, 24, 3, t + 250)
    rows = [(2000, 1, 180000, 0), (2001, 4, 120000, 0), (2002, 4, 200000, 0)]
    for me in (2000, 2001, 2002):
        note = q_store.report(13, rows, 8883, 24, 3, t + 260, me)
    got = [(p["member"], p["position"], p["status"], p["time_ms"]) for p in q_store.records[-1]["players"]]
    assert got == [(2000, 1, "finished", 180000), (2002, 2, "finished", 200000), (2001, 3, "left", None)], got
    assert "2001 3 left (time rule)" in note, note
    # a real 2-player race: last place with a longer time is no quitter
    q_store.started(10, [(1000, 1), (1001, 2)], 7777, 24, 3, t + 500)
    for me in (1000, 1001):
        q_store.report(10, [(1000, 1, 180000, 0), (1001, 1, 181000, 0)], 7777, 24, 3, t + 700, me)
    assert [p["status"] for p in q_store.records[-1]["players"]] == ["finished", "finished"]
    assert [q_store.races_finished(m) for m in (1000, 1001)] == [2, 2]
    assert server.omp_row_status(1, 0, 0, 3) == ("dnf", None)
    assert server.omp_row_status(0, 5000, 0, 3) == ("dnf", None)
    assert server.omp_row_status(1, 3 * 600000, 0, 3) == ("finished", 1800000)
    assert server.omp_row_status(1, NO, 0, 3) == ("dnf", None)
    assert server.omp_row_status(2, 5000, 0, 3) == ("left", None)                # v5.67 (#521)
    assert server.omp_row_status(3, 5000, 1, 3) == ("dnf", None)
    assert server.omp_row_status(4, 95000, 0, 3) == ("finished", 95000)         # not traced: time rule at settle
    assert server.omp_row_status(1, 44999, 0, 3) == ("dnf", None)                # v6.90 (#1284): below 3 x 15 s
    assert server.omp_row_status(1, 45000, 0, 3) == ("finished", 45000)
    assert server.omp_row_status(4, 40000, 0, 3) == ("dnf", None)
    assert server.omp_row_status(4, 51208, 0, 3) == ("finished", 51208)         # v5.82's 0:51: a finish since v6.90
    # v5.82: a quitter's report starts no settle timer; the first finished report does
    s_store = server.OmpStore(log=LOG.append)
    t = T0 + 4800
    s_store.started(7, [(3000, 1), (3001, 2), (3002, 3)], 99, 24, 3, t)
    s_store.report(7, [(3000, 2, 150000, 0), (3001, 0, NO, 0), (3002, 0, NO, 0)], 99, 24, 3, t + 150, 3000)
    assert s_store.open[next(iter(s_store.open))]["first_report"] is None
    assert s_store.settle_due(t + 150 + server.SETTLE_AFTER_S) == 0 and s_store.open    # 120 s used to settle here
    s_store.report(7, [(3000, 2, 150000, 0), (3001, 1, 424261, 0), (3002, 0, NO, 0)], 99, 24, 3, t + 430, 3001)
    assert s_store.settle_due(t + 430 + server.SETTLE_AFTER_S - 1) == 0
    s_store.report(7, [(3000, 2, 150000, 0), (3001, 1, 424261, 0), (3002, 1, 441089, 0)], 99, 24, 3, t + 445, 3002)
    got = [(p["member"], p["position"], p["status"], p["time_ms"]) for p in s_store.records[-1]["players"]]
    assert got == [(3001, 1, "finished", 424261), (3002, 2, "finished", 441089), (3000, 3, "left", None)], got
    assert s_store.records[-1]["settled_by"] == "all"
    assert server.SETTLE_AFTER_S == 300

    # --- the cap (v5.78, #86): laps x 5 min, 10..60 min; 3 laps = 15 min ----------
    assert [server.settle_cap(n) for n in (None, 0, 1, 2, 3, 4, 12, 13, 50, "x")] == [
        600, 600, 600, 600, 900, 1200, 3600, 3600, 3600, 600]
    # unreported = DNF; no reports = dropped
    t = T0 + 5000
    server.start_match_reply(cfg, start(7, [(B, 1), (C, 2)], slot=0), t, store=store, member=B)
    server.start_match_reply(cfg, start(8, [(C, 1), (D, 2)], slot=0), t, store=store, member=C)
    n = len(store.records)
    assert store.settle_due(t + 600) == 0                            # the old 10 min cap no longer applies
    store.report(8, [(C, 1, 90000, 0), (D, 0, NO, 0)], None, 0, 0, t + 850, C)
    assert store.settle_due(t + 899) == 0
    assert store.settle_due(t + 900) == 2 and not store.open
    assert len(store.records) == n + 1                               # B/C: nobody reported, dropped
    assert [(p["member"], p["status"], p["reports"]) for p in store.records[-1]["players"]] == [
        (C, "finished", 1), (D, "dnf", 1)]
    assert any("dropped: no reports" in x for x in LOG), LOG
    # a 10-lap race (cap 50 min) still open 25 min in: the reports land, then settle 2 min later
    t = T0 + 6000
    long_store = server.OmpStore(log=LOG.append)
    long_store.started(7, [(A, 1), (B, 2)], 31, 24, 10, t)
    assert long_store.settle_due(t + 1500) == 0 and long_store.open
    long_store.report(7, [(A, 1, 1490000, 0), (B, 1, 1495000, 0)], None, 0, 0, t + 1500, A)
    assert long_store.settle_due(t + 1500 + server.SETTLE_AFTER_S) == 1
    assert [(p["member"], p["status"]) for p in long_store.records[-1]["players"]] == [
        (A, "finished"), (B, "finished")]
    # the same roster's next race settles the last one
    t = T0 + 8000
    server.start_match_reply(cfg, start(7, [(A, 1), (D, 2)], slot=0), t, store=store, member=A)
    store.report(7, [(A, 1, 100000, 0), (D, 0, NO, 0)], None, 0, 0, t + 100, A)
    server.start_match_reply(cfg, start(7, [(A, 1), (D, 2)], slot=0), t + 300, store=store, member=A)
    assert len(store.open) == 1 and store.records[-1]["players"][0]["member"] == A
    store.report(7, [(A, 1, 100000, 0), (D, 1, 110000, 0)], None, 0, 0, t + 400, A)
    store.report(7, [(A, 1, 100000, 0), (D, 1, 110000, 0)], None, 0, 0, t + 401, D)
    assert not store.open

    # --- restart: both files reload ------------------------------------------
    server.start_match_reply(cfg, start(9, [(A, 7), (B, 8)], slot=0), T0 + 9000, store=store, member=A)
    store.report(9, [(A, 1, 40000, 0), (B, 0, NO, 0)], None, 0, 0, T0 + 9100, A)    # v6.90: < 3 x 15 s, DNF as before
    with open(res, "a") as f:
        f.write("{not json\n")
    n = len(store.records)
    again = server.OmpStore(opn, res, key, log=LOG.append)
    assert len(again.records) == n and again.records == store.records
    assert again.open == store.open and len(again.open) == 1
    assert any("not read, skipped" in x for x in LOG), LOG
    assert again.pid(A) == pid and again.pids[pid] == A
    again.report(9, [(A, 1, 40000, 0), (B, 1, 42000, 0)], None, 0, 0, T0 + 9150, B)
    assert not again.open and len(again.records) == n + 1
    store = server.OmpStore(opn, res, key, log=LOG.append)
    assert len(store.records) == n + 1 and not store.open

    # --- races_finished, day counts, paging --------------------------------------
    assert store.races_finished(A) == 4, store.races_finished(A)     # v5.51: 5 rooms, one with a single finisher
    assert store.races_finished(D) == 1                              # DNF twice, 1 finish
    assert store.races_finished(H) == 0
    assert store.settled_on(DAY) == len(store.records) and store.settled_on("2027-01-16") == 0
    for i in range(55):                                              # 55 more races for paging
        store.append(dict(id=10 ** 6 + i, week=7, track=24, laps=3, league=None, started=T0 + 20000 + i,
                          settled=T0 + 20100 + i, settled_by="all", ranked=False,
                          players=[dict(member=A2, car=1, position=1, status="finished", time_ms=60000 + i,
                                        reports=1, rating_before=None, rating_after=None),
                                   dict(member=H, car=2, position=2, status="finished", time_ms=70000,
                                        reports=1, rating_before=None, rating_after=None)]))
    page, nxt = store.page(None)
    assert len(page) == 20 and page[0]["id"] == 10 ** 6 + 54 and nxt == 10 ** 6 + 35, (len(page), nxt)
    page, nxt = store.page(None, nxt, 50)
    assert page[0]["id"] == 10 ** 6 + 34 and len(page) == 41 and nxt is None, (page[0]["id"], len(page), nxt)
    assert store.page(None, 424242) == ([], None)

    # --- the public API ----------------------------------------------------------
    with open(hid, "w") as f:
        f.write(f"member {H}   # asked 2027-01-10\nnonsense\n")
    hidden = server.HiddenList(hid, log=LOG.append)
    friends = server.Friends(os.path.join(d, "secrets.json"), os.path.join(d, "friends.json"))
    cars = {201: "Car A", 202: "Car B"}

    def web(path, cookie=None, method="GET", ip="9.9.9.9", limiter=None):
        u = path.split("?")
        q = {k: [v] for k, v in (kv.split("=", 1) for kv in u[1].split("&"))} if len(u) > 1 else {}
        h = {"Cookie": f"prr_session={cookie}"} if cookie else {}
        return server.web_answer(method, u[0], q, h, b"", ip, times, friends, T0 + 30000, store=store,
                                 hidden=hidden, limiter=limiter, track_names=server.track_names(cfg),
                                 car_names=cars)

    st, hdr, data, _ = web("/prr/api/matches")
    assert st == 200 and hdr == {"Cache-Control": "max-age=30", "X-Robots-Tag": "noindex"}, (st, hdr)
    assert len(data["matches"]) == 20 and data["next"] == 10 ** 6 + 35
    first = data["matches"][0]
    assert first["date"] == DAY and first["track_name"] == "Bathurst" and first["ranked"] is False
    assert first["winner"] == {"name": "Alice", "pid": store.pid(A2), "time_ms": 60054}, first
    st, _, data2, _ = web(f"/prr/api/matches?before={data['next']}&limit=500")
    assert st == 200 and len(data2["matches"]) == store.by_id[data["next"]] < 50     # all older ones
    assert len(web("/prr/api/matches?limit=500")[2]["matches"]) == 50                 # limit max 50
    st, hdr, race, _ = web(f"/prr/api/match/{match}")
    assert st == 200 and hdr["X-Robots-Tag"] == "noindex"
    assert [(p["name"], p["pid"], p["car_name"], p["status"]) for p in race["players"]] == [
        ("Alice", pid, "Car A", "finished"), ("Bob", store.pid(B), "Car B", "finished")], race
    assert web("/prr/api/match/123")[0] == 404
    # guest and hidden names; no member ids or timestamps in any public answer
    guest_race = next(r for r in store.records if any(p["member"] == 0 for p in r["players"]))
    names_in = [p["name"] for p in web(f"/prr/api/match/{guest_race['id']}")[2]["players"]]
    assert "Guest" in names_in, names_in
    hid_race = web(f"/prr/api/match/{10 ** 6}")[2]
    assert hid_race["players"][1] == dict(hid_race["players"][1], name="Player", pid=None), hid_race
    for st, _h, body, _i in (web("/prr/api/matches"), web(f"/prr/api/match/{match}"),
                             web(f"/prr/api/player/{pid}/matches"), web("/prr/api/players?q=al")):
        ks = keys_in(body)
        assert st == 200 and not ks & {"member", "started", "settled", "value", "sent"}, ks
    # shadowed: "Player", no player page, not in search
    sh_rec = dict(id=777, week=7, track=26, laps=3, league=None, started=T0 + 40000, settled=T0 + 40100,
                  settled_by="all", ranked=False,
                  players=[dict(member=S, car=1, position=1, status="finished", time_ms=1000, reports=1,
                                rating_before=None, rating_after=None),
                           dict(member=C, car=2, position=2, status="dnf", time_ms=None, reports=1,
                                rating_before=None, rating_after=None)])
    store.append(sh_rec)
    assert web("/prr/api/match/777")[2]["players"][0]["name"] == "Player"
    assert web("/prr/api/matches")[2]["matches"][0]["winner"]["pid"] is None
    assert web(f"/prr/api/player/{store.pid(S)}/matches")[0] == 404
    assert web(f"/prr/api/player/{store.pid(H)}/matches")[0] == 404           # hidden (R6)
    assert web("/prr/api/player/0123456789ab/matches")[0] == 404             # unknown
    assert web("/prr/api/players?q=shady")[2] == {"players": []}
    assert web("/prr/api/players?q=hidden")[2] == {"players": []}
    # player page
    st, _, pl, _ = web(f"/prr/api/player/{pid}/matches?limit=2")
    assert st == 200 and pl["name"] == "Alice" and pl["pid"] == pid and len(pl["matches"]) == 2, pl
    assert pl["matches"][0]["position"] is not None and pl["next"] is not None
    # players?q=: at least 2 characters, duplicates separate, at most 10
    assert web("/prr/api/players?q=a")[2] == {"players": []}
    found = web("/prr/api/players?q=ALI")[2]["players"]
    assert sorted(p["pid"] for p in found) == sorted([pid, store.pid(A2)]) and all(
        p["name"] == "Alice" for p in found), found
    for i in range(15):
        k = f"h:{1000 + i:064x}"
        m = times.add_member(k)
        times.usernames[k] = f"Zed{i}"
        store.append(dict(sh_rec, id=900 + i, players=[dict(sh_rec["players"][0], member=m)]))
    assert len(web("/prr/api/players?q=zed")[2]["players"]) == server.PLAYERS_MAX
    # the hidden list is re-read when it changes
    with open(hid, "w") as f:
        f.write("# nobody\n")
    os.utime(hid, ns=(time.time_ns(), time.time_ns() + 10 ** 9))
    hidden.next_check = 0
    assert web(f"/prr/api/player/{store.pid(H)}/matches")[0] == 200
    assert any("line 2 not understood" in x for x in LOG), LOG
    with open(hid, "w") as f:
        f.write(f"member {A}\n")
    hidden.next_check = 0
    assert web(f"/prr/api/player/{pid}/matches")[0] == 404
    assert web(f"/prr/api/match/{match}")[2]["players"][0]["name"] == "Player"
    # me/matches: cookie only, and works for a hidden player
    assert web("/prr/api/me/matches")[0] == 401
    tok = friends.new_session(names[A][0], T0 + 30000)
    st, hdr, me, _ = web("/prr/api/me/matches?limit=3", cookie=tok)
    assert st == 200 and "Cache-Control" not in hdr and me["member"] == A and me["pid"] == pid, (st, me)
    assert me["name"] == "Alice" and len(me["matches"]) == 3 and me["races_finished"] == 4
    assert me["matches"][0]["started"] and me["matches"][0]["settled"], me["matches"][0]
    # v5.48 (#264): me/league, cookie only; A has 4 finished races (v5.51; league 1 only)
    server.OMP_LEAGUES[0] = server.OmpLeagues()
    assert web("/prr/api/me/league")[0] == 401
    st, _h, lg, _ = web("/prr/api/me/league", cookie=tok)
    assert st == 200 and (lg["league"], lg["pick"], lg["unlocked"], lg["races_finished"],
                          lg["next_unlock_at"]) == (1, 0, 1, 4, 10), lg

    def pick(body, xprr=True):
        h = {"Cookie": f"prr_session={tok}"}
        if xprr:
            h["X-PRR"] = "1"
        return server.web_answer("POST", "/prr/api/me/league", {}, h, body, "9.9.9.9", times, friends,
                                 T0 + 30000, store=store)
    assert pick(b'{"league": 2}')[0] == 409, "locked league accepted"
    assert pick(b'{"league": 1}', xprr=False)[0] == 403
    assert pick(b'{"league": "1"}')[0] == 400 and pick(b"nope")[0] == 400 and pick(b'{"league": 7}')[0] == 409
    st, _h, lg, _ = pick(b'{"league": 1}')
    assert st == 200 and lg["pick"] == 1 and lg["league"] == 1, (st, lg)
    assert server.OMP_LEAGUES[0].pick(A) == 1
    server.OMP_LEAGUES[0] = server.OmpLeagues()
    # method and rate limit
    assert web("/prr/api/matches", method="POST")[0] == 405
    lim = server.RateLimit(n=3)
    assert [web("/prr/api/matches", limiter=lim, ip="1.2.3.4")[0] for _ in range(4)] == [200, 200, 200, 429]
    assert web("/prr/api/matches", limiter=lim, ip="5.6.7.8")[0] == 200
    # without a store (no --answer data), the paths are cookie paths as before
    assert server.web_answer("GET", "/prr/api/matches", {}, {}, b"", "1.1.1.1", times, friends, T0)[0] == 401

    # --- v5.68 (#522): live ----------------------------------------------------------
    live_checks(times, friends, cfg, A, B, C, D)

    # --- v7.40 (#1672): racing cards hold only the players still racing ------------------
    card_roster_checks(cfg, A, B, C, D)

    # --- v5.71 (#542, #374): lobby rooms, names, top, status --------------------------
    dashboard_checks(times, friends, cfg, names, d)

    # --- v5.79 (#263): ratings -----------------------------------------------------------
    rating_math_checks()
    floor, server.MIN_LAP_MS = server.MIN_LAP_MS, 0     # v5.82: these cases use short made-up times
    try:
        ratings_checks(times, friends, cfg, names, d)
    finally:
        server.MIN_LAP_MS = floor

    # --- headers over HTTP ---------------------------------------------------------
    srv = server.CappedHTTPServer(("127.0.0.1", 0), server.make_handler(
        None, 503, times, None, cfg, None, friends, results=store, hidden=hidden, car_names=cars))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    conn = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=10)
    conn.request("GET", "/prr/api/matches?limit=1")
    r = conn.getresponse()
    body = json.loads(r.read())
    assert r.status == 200 and len(body["matches"]) == 1, r.status
    assert r.getheader("Cache-Control") == "max-age=30" and r.getheader("X-Robots-Tag") == "noindex"
    assert r.getheader("X-Frame-Options") == "DENY"
    conn.request("GET", "/prr/api/me/matches", headers={"Cookie": f"prr_session={friends.new_session(names[B][0])}"})
    r = conn.getresponse()
    me = json.loads(r.read())
    assert r.status == 200 and r.getheader("Cache-Control") == "no-store" and r.getheader("X-Robots-Tag") is None
    assert me["member"] == B, me
    conn.request("GET", "/prr/api/live")
    r = conn.getresponse()
    live = json.loads(r.read())
    assert r.status == 200 and set(live) == {"online", "racing", "rooms", "window_s", "lobby", "in_lobby",
                                             "rooms_open"}, live
    assert r.getheader("Cache-Control") == "max-age=15" and r.getheader("X-Robots-Tag") == "noindex"
    for path, age in (("/prr/api/top", "max-age=60"), ("/prr/api/status", "max-age=30")):
        conn.request("GET", path)
        r = conn.getresponse()
        r.read()
        assert r.status == 200 and r.getheader("Cache-Control") == age, (path, r.status)
        assert r.getheader("X-Robots-Tag") == "noindex"
    srv.shutdown()
    print("all checks passed")


if __name__ == "__main__":
    main()
