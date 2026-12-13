#!/usr/bin/env python3
"""Checks the site's WTT board in tools/rr3_cc_server.py v6.15 (issue
#362, docs/community-leaderboard-server.md "WTT board on the site") with
made-up data (no game, no HTTP):
- /prr/api/wtt: the live week (track and cars from --wtt-plan, start,
  end, drivers, 8 reward bands, top 10) and last week's winner; null
  without a week;
- the rows are the in-game board for a stranger: a held time shows as its
  previous best (or not at all), testers, banned and shadowed players are
  left out, ranks count visible rows only; members on the public hidden
  list are "Player" with no pid; a pid only for players with a player
  page; date = the UTC day the time was set, null for an old time;
- /prr/api/wtt/weeks: started weeks with times (or live), newest first;
  a future week is not listed;
- /prr/api/wtt/<event>: paging (20 by default, 100 at most, any offset),
  404 for an event not in the prize table or not started yet;
- headers max-age=300 (v6.42) and noindex; no member ids anywhere; the rows are
  cached 300 s (v6.42; was 60) and rebuilt after;
- load_wtt_plan reads tables/wtt-plan.csv (track, cars, a "(...)" remark
  dropped).

Usage: python3 tools/tests/rr3_cc_wtt_site_test.py
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_cc_server as server  # noqa: E402

DAY = 86400
T0 = 1_800_000_000                      # 2027-01-15 08:00 UTC
LIVE, PREV, OLD, NEXT = 83510, 74842, 82870, 36728
CAR = 194


def main():
    d = tempfile.mkdtemp()
    # the prize table: OLD (no times), PREV (ended), LIVE (now), NEXT (future)
    prizes = os.path.join(d, "prize-events.csv")
    with open(prizes, "w") as f:
        f.write("event_id,start,end,start_utc,end_utc,lts_index\n")
        for ev, st in ((OLD, T0 - 15 * DAY), (PREV, T0 - 8 * DAY), (LIVE, T0 - DAY), (NEXT, T0 + 6 * DAY)):
            f.write(f"{ev},{st},{st + 7 * DAY},,,\n")
    server.PRIZES[0] = server.PrizeList(prizes, os.path.join(d, "sent.json"))
    plan = os.path.join(d, "plan.csv")
    with open(plan, "w") as f:
        f.write('week,event_id,race,note\n'
                f'2027-01-14,{LIVE},x,"Catalunya GP; Lotus Type 125, Ferrari 412T2 (same week as y)"\n'
                f'2027-01-07,{PREV},x,Laguna Seca\n')
    server.WTT_PLAN[0] = server.load_wtt_plan(plan)
    assert server.WTT_PLAN[0][LIVE] == {"track": "Catalunya GP", "cars": ["Lotus Type 125", "Ferrari 412T2"]}
    assert server.WTT_PLAN[0][PREV] == {"track": "Laguna Seca", "cars": []}
    server.EVENT_TRACKS[0] = {PREV: "Laguna Seca (index)", NEXT: "Hockenheim GP"}
    real = server.load_wtt_plan(os.path.join(HERE, "..", "..", "tables", "wtt-plan.csv"))
    assert real[74842]["track"] == "Laguna Seca" and len(real[74842]["cars"]) == 3, real[74842]
    assert real[79349]["cars"][-1] == "Ferrari F14T", real[79349]

    # players: k1..k30 on the live week; specials
    keys = [f"a:{i:04x}" for i in range(1, 31)]
    members = {k: 1000 + i for i, k in enumerate(keys, 1)}
    with open(os.path.join(d, "m.json"), "w") as f:
        json.dump({"next": 2000, "members": members}, f)
    with open(os.path.join(d, "u.json"), "w") as f:
        json.dump({k: f"Driver{i}" for i, k in enumerate(keys, 1)}, f)
    times = server.Times(os.path.join(d, "t.json"), None, "PRR", True, server_key=b"k" * 32,
                         members_path=os.path.join(d, "m.json"), usernames_path=os.path.join(d, "u.json"),
                         shadow_path=os.path.join(d, "sh.json"), shadow_other=True)

    def entry(ms, t=None, **kw):
        e = {"name": "x", "time_ms": ms, "car": CAR, "pr": 51.2}
        if t is not None:
            e["t"] = t
        e.update(kw)
        return e
    live = {k: entry(60000 + i * 100, T0 - 3600) for i, k in enumerate(keys)}
    live[keys[0]] = entry(60000)                                       # no t: an old time, no date
    live[keys[1]] = entry(59000, T0 - 60, held=["t2"],                 # held: shows its previous best
                          prev={"name": "x", "time_ms": 60150, "car": CAR, "pr": 51.2, "t": T0 - 7200})
    live[keys[2]] = entry(58000, T0 - 60, held=["t2"])                 # held, no previous best: not listed
    times.data = {str(LIVE): live,
                  str(PREV): {keys[5]: entry(70000, T0 - 5 * DAY), keys[6]: entry(71000, T0 - 5 * DAY)},
                  str(NEXT): {keys[7]: entry(1000, T0)}}
    times.testers = frozenset({members[keys[3]]})
    times.lb_banned = frozenset({members[keys[4]]})
    times.shadowed = {keys[8]}
    hidden = {members[keys[9]]}                                        # public hidden list (R6)
    store = server.OmpStore(None, None, b"k" * 32)
    store.pids[store.pid(members[keys[10]])] = members[keys[10]]       # has a player page
    friends = server.Friends(os.path.join(d, "s.json"), os.path.join(d, "f.json"))
    car_names = {CAR: "Lamborghini Gallardo"}

    def get(path, query=None, now=T0):
        return server.web_answer("GET", "/prr/api/" + path, query or {}, {}, b"", "9.9.9.9", times, friends, now,
                                 store=store, hidden=hidden, car_names=car_names)

    server.WTT_CACHE.clear()
    st, hdr, data, info = get("wtt")
    assert st == 200 and hdr == {"Cache-Control": "max-age=300", "X-Robots-Tag": "noindex"}, (st, hdr)
    lv, pv = data["live"], data["previous"]
    assert (lv["event"], lv["track"], lv["cars"], lv["live"]) == (
        LIVE, "Catalunya GP", ["Lotus Type 125", "Ferrari 412T2"], True), lv
    assert lv["start"] == T0 - DAY and lv["end"] == T0 + 6 * DAY, lv
    # 30 keys - held without prev - tester - banned - shadowed = 26
    assert lv["drivers"] == 26, lv["drivers"]
    assert len(lv["top"]) == 10 and len(lv["bands"]) == 8, lv
    assert lv["bands"][0] == {"name": "TOP 0.1%", "rank": 1, "time_ms": 60000}, lv["bands"][0]
    assert lv["bands"][-1]["rank"] == 26, lv["bands"][-1]
    top = lv["top"]
    assert [r["rank"] for r in top] == list(range(1, 11)), top
    assert top[0]["name"] == "Driver1" and top[0]["date"] is None and top[0]["time_ms"] == 60000, top[0]
    assert top[0]["car_name"] == "Lamborghini Gallardo" and top[0]["car"] == CAR, top[0]
    assert top[1]["name"] == "Driver2" and top[1]["time_ms"] == 60150, top[1]      # held: its previous best
    assert top[2]["name"] == "Driver6" and top[2]["date"] == "2027-01-15", top[2]
    names = [r["name"] for r in top]
    for gone in ("Driver3", "Driver4", "Driver5", "Driver9"):         # held w/o prev, tester, banned, shadowed
        assert gone not in names, (gone, names)
    held = next(r for r in server.wtt_rows(LIVE, times, store, hidden, car_names, T0) if r["name"] == "Driver2")
    assert held["time_ms"] == 60150 and held["date"] == "2027-01-15", held
    hid = [r for r in top if r["name"] == "Player"]
    assert len(hid) == 1 and hid[0]["pid"] is None, top
    linked = [r for r in top if r["pid"]]
    assert [r["name"] for r in linked] == ["Driver11"] and linked[0]["pid"] == store.pid(members[keys[10]]), linked
    assert (pv["event"], pv["track"], pv["drivers"], pv["live"]) == (PREV, "Laguna Seca", 2, False), pv
    assert pv["winner"]["name"] == "Driver6" and pv["winner"]["time_ms"] == 70000, pv
    blob = json.dumps(data)
    for m in members.values():
        assert str(m) not in blob, m

    # weeks: newest first, the future week and the week without times left out
    st, _h, data, _i = get("wtt/weeks")
    assert st == 200 and [w["event"] for w in data["weeks"]] == [LIVE, PREV], data
    assert data["weeks"][1]["track"] == "Laguna Seca", data

    # one board, paging
    st, _h, b, _i = get(f"wtt/{LIVE}")
    assert st == 200 and len(b["rows"]) == 20 and b["next"] == 20 and b["drivers"] == 26, b
    st, _h, b, _i = get(f"wtt/{LIVE}", {"offset": ["20"], "limit": ["500"]})
    assert len(b["rows"]) == 6 and b["rows"][0]["rank"] == 21 and b["next"] is None, b
    st, _h, b, _i = get(f"wtt/{LIVE}", {"limit": ["0"]})
    assert len(b["rows"]) == 1, b
    st, _h, b, _i = get(f"wtt/{PREV}")
    assert st == 200 and [r["name"] for r in b["rows"]] == ["Driver6", "Driver7"] and not b["live"], b
    assert get(f"wtt/{NEXT}")[0] == 404                               # not started: not walkable
    assert get("wtt/3642")[0] == 404                                  # not a WTT
    assert get("wtt/abc")[0] == 401                                   # not a public path
    assert get("wtt/weeks", {}, T0)[0] == 200

    # cache: a new time shows after 300 s (v6.42), not before
    times.data[str(LIVE)][keys[11]] = entry(50000, T0 + 10)
    times.save([LIVE])      # CC v7.41 (#1413 F11): a stored time drops the event's cached board (add_history does)
    assert get("wtt", now=T0 + 290)[2]["live"]["top"][0]["time_ms"] == 60000
    first = get("wtt", now=T0 + 301)[2]["live"]["top"][0]
    assert first["time_ms"] == 50000 and first["name"] == "Driver12", first

    # no prize table: nothing live, nothing listed
    server.PRIZES[0] = None
    server.WTT_CACHE.clear()
    st, _h, data, _i = get("wtt")
    assert st == 200 and data == {"live": None, "previous": None}, data
    assert get(f"wtt/{LIVE}")[0] == 404
    print("rr3_cc_wtt_site_test: ok")


if __name__ == "__main__":
    main()
