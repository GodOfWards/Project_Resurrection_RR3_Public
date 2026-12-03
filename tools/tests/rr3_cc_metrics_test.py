#!/usr/bin/env python3
"""Checks --metrics of tools/rr3_cc_server.py v6.05 and
tools/rr3_metrics_backfill.py v1 (issue #739) with made-up data (no game,
no network):
- a 5-minute line is written when the UTC 5-minute boundary passes, into
  5m-YYYY-MM.jsonl: online / racing / rooms / lobby are the highest
  per-minute sample, races / results / new members / connection refusals
  are deltas, syncs and refusals by reason are counted, builds = distinct
  players per label; the first interval after a start is "partial";
- no member id or player key appears in any file; day.json holds 16-hex
  hashes that differ from one day to the next for the same player;
- a restart in the middle of the day reloads day.json: the same player
  isn't counted twice, counts and peak carry on;
- the UTC day roll writes daily.jsonl (players seen, peak and when, races
  from the OMP store, racers, top builds, refusals) and starts a new day;
  a start after a missed roll writes the old day's line from day.json;
- /prr/api/stats: ranges 24h / 7d (5-minute points), 30d / 90d (hourly),
  all (days only); a bad range is 400; public answers have no syncs,
  refused or builds; backfill days show "backfill", a daily line wins
  over a backfill line; heatmap is 7 x 24; through web_answer: 200,
  max-age=60, rate limited like the other public answers;
- /prr/api/admin/stats: 401 without a login, 403 for a non-admin, 200 with
  syncs, refused and builds for an --lb-admins member;
- a bad line in a metrics file is skipped and logged;
- v6.99 (#1353): refusal reasons are CC's (blocked, build, size,
  connections) plus a plugin's, added with add_metrics_reasons() after
  build (the attestation plugin's "attestation", as v6.98 had it); the
  admin answer lists them ("refused_reasons") for the site's columns;
- rr3_metrics_backfill: races / racers per day from omp-results,
  results / uploaders from race-history, today left out, bad lines
  skipped, the inputs unchanged, no member ids in the output.

Usage: python3 tools/tests/rr3_cc_metrics_test.py
"""
import datetime
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_cc_server as server  # noqa: E402
import rr3_metrics_backfill as backfill  # noqa: E402

assert server.METRICS_REASONS == ["blocked", "build", "size", "connections"], server.METRICS_REASONS
server.add_metrics_reasons(("attestation",))    # v6.99 (#1353): as the attestation plugin does at start
server.add_metrics_reasons(("attestation",))    # once only
assert server.METRICS_REASONS == ["blocked", "build", "attestation", "size", "connections"], server.METRICS_REASONS

LOG = []
DAY0 = int(datetime.datetime(2026, 11, 20, tzinfo=datetime.timezone.utc).timestamp())
KEY_A, KEY_B = "h:" + "a" * 64, "h:" + "b" * 64


class Conn:
    refused = local_refused = ip_refused = 0


class FakeTimes:
    def __init__(self):
        self.next_member, self.by_member = 1010, {i: f"k{i}" for i in range(1001, 1010)}


def files_text(d):
    out = ""
    for n in os.listdir(d):
        with open(os.path.join(d, n), encoding="utf-8") as f:
            out += f.read()
    return out


def live(online, racing=0, rooms=0, lobby=0):
    return {"online": online, "racing": racing, "rooms": [{}] * rooms, "lobby": [{}] * lobby}


def record(rid, t, *members):
    return {"id": rid, "settled": t, "started": t - 300, "players": [{"member": m} for m in members]}


def main():
    d = tempfile.mkdtemp()
    mdir = os.path.join(d, "metrics")
    key = os.urandom(32)
    store = server.OmpStore()
    times, conn = FakeTimes(), Conn()
    server.RACE_HISTORY[0] = server.RaceHistory()

    m = server.Metrics(mdir, key, LOG.append, now=DAY0 + 10)
    m.store, m.conn = store, conn
    server.METRICS[0] = m
    t = DAY0 + 10
    assert m.tick(t, times) is None and m.cur["partial"]       # starts counting
    m.seen(1001, t)
    m.seen(KEY_A, t)                                           # a phone without a member
    m.sync(1001, "PRR b57", t)
    m.sync(2001, "PRR b57", t + 1)
    m.sync(2002, None, t + 2)
    m.sync(1001, "PRR b57", t + 3)                             # same player again: one player
    m.refused("attestation")
    m.refused("attestation")
    m.refused("build")
    m.sample(t + 60, live(5, 2, 1, 0))
    m.sample(t + 120, live(9, 4, 2, 1))
    m.sample(t + 180, live(7, 0, 0, 3))
    store.index(record(1, t + 100, 1001, 2001, 0))
    server.RACE_HISTORY[0].lines += 3
    times.next_member += 2
    conn.refused += 4
    line = m.tick(DAY0 + 300, times)
    assert line is not None, "a line at the boundary"
    assert line["t"] == DAY0 and line["partial"] is True, line
    assert (line["online"], line["racing"], line["rooms"], line["lobby"]) == (9, 4, 2, 3), line
    assert (line["races"], line["results"], line["new_members"], line["members"]) == (1, 3, 2, 9), line
    assert line["syncs"] == 4, line
    assert line["refused"] == {"attestation": 2, "build": 1, "connections": 4}, line
    assert line["builds"] == {"PRR b57": 2, "unknown": 1}, line
    month = os.path.join(mdir, "5m-2026-11.jsonl")
    assert json.loads(open(month).read().splitlines()[-1]) == line
    assert m.tick(DAY0 + 400, times) is None                   # not due yet
    line2 = m.tick(DAY0 + 600, times)
    assert "partial" not in line2 and line2["syncs"] == 0 and line2["races"] == 0, line2

    # no ids in the files; day.json has hashes
    text = files_text(mdir)
    for bad in ("1001", "2001", "2002", KEY_A, "a" * 16):
        assert bad not in text.replace('"members":9', ""), bad
    day = json.load(open(os.path.join(mdir, "day.json")))
    assert day["day"] == "2026-11-20" and len(day["seen"]) == 4, day       # 1001, 2001, 2002, KEY_A
    assert all(len(h) == 16 and int(h, 16) >= 0 for h in day["seen"]), day
    assert sorted(day["seen"].values()) == ["", "PRR b57", "PRR b57", "unknown"], day

    # restart in the day: the same player isn't counted twice
    m2 = server.Metrics(mdir, key, LOG.append, now=DAY0 + 700)
    m2.store, m2.conn = store, conn
    m2.seen(1001, DAY0 + 700)
    m2.seen(1004, DAY0 + 700)
    assert len(m2.day_seen) == 5, m2.day_seen
    assert m2.day_counts.get("syncs") == 4 and m2.day_peak[0] == 9, (m2.day_counts, m2.day_peak)
    assert len(m2.recent) == 2 and m2.recent[0]["t"] == DAY0
    server.METRICS[0] = m
    m = m2
    m.tick(DAY0 + 700, times)
    m.sample(DAY0 + 3600 * 18, live(14))                       # the day's peak at 18:00
    m.sync(2003, "PRR b56", DAY0 + 3600 * 18)
    store.index(record(2, DAY0 + 3600 * 19, 2002, 1004))
    old_hash = m.hashed(1001)

    # the day roll
    m.tick(DAY0 + 86400 + 5, times)
    daily = [json.loads(x) for x in open(os.path.join(mdir, "daily.jsonl"))]
    assert len(daily) == 1, daily
    dl = daily[0]
    assert dl["day"] == "2026-11-20" and dl["active"] == 6, dl
    assert dl["peak_online"] == 14 and dl["peak_at"] == "18:00Z", dl
    assert dl["races"] == 2 and dl["racers"] == 4, dl
    assert dl["builds"] == {"PRR b57": 2, "PRR b56": 1, "unknown": 1}, dl
    assert dl["refused"]["attestation"] == 2 and dl["syncs"] == 5, dl
    assert m.day == "2026-11-21" and not m.day_seen
    m.seen(1001, DAY0 + 86400 + 6)
    assert m.hashed(1001) != old_hash, "hashes change with the day"

    # a missed roll: CC down over midnight, day.json of an old day
    m.save_day()
    m3 = server.Metrics(mdir, key, LOG.append, now=DAY0 + 2 * 86400 + 100)
    daily = [json.loads(x) for x in open(os.path.join(mdir, "daily.jsonl"))]
    assert [x["day"] for x in daily] == ["2026-11-20", "2026-11-21"] and daily[1]["active"] == 1, daily
    assert len(m3.daily) == 2

    # a bad line is skipped
    with open(month, "a") as f:
        f.write("{not json\n")
    LOG.clear()
    m4 = server.Metrics(mdir, key, LOG.append, now=DAY0 + 2 * 86400 + 100)
    assert any("not read, skipped" in x for x in LOG), LOG
    assert len(m4.recent) == 3 and len(m4.hourly) == 1   # three 5-minute lines, all in 00:00 UTC

    # answers
    with open(os.path.join(mdir, "backfill.jsonl"), "w") as f:
        f.write(json.dumps({"day": "2026-11-19", "races": 7, "racers": 5, "results": 9, "uploaders": 3,
                            "backfill": True}) + "\n")
        f.write(json.dumps({"day": "2026-11-20", "races": 99, "backfill": True}) + "\n")
    m5 = server.Metrics(mdir, key, LOG.append, now=DAY0 + 86400 + 100)
    m5.store = store
    now = DAY0 + 86400 + 100
    code, data, _i = m5.answer({"range": ["7d"]}, now)
    assert code == 200 and data["step_s"] == 300 and len(data["points"]) == 3, data
    assert "syncs" not in data["fields"] and "builds" not in data["fields"], data["fields"]
    days = {x["day"]: x for x in data["days"]}
    assert days["2026-11-19"]["backfill"] is True and days["2026-11-19"]["uploaders"] == 3, days
    assert days["2026-11-20"]["races"] == 2 and "backfill" not in days["2026-11-20"], days
    assert all(k not in x for x in data["days"] for k in ("syncs", "refused", "builds")), data["days"]
    assert all(k not in data["today"] for k in ("syncs", "refused", "builds")), data["today"]
    assert len(data["heatmap"]) == 7 and all(len(r) == 24 for r in data["heatmap"]), data["heatmap"]
    fri = datetime.datetime.fromtimestamp(DAY0, datetime.timezone.utc).weekday()
    assert data["heatmap"][fri][0] is not None and data["heatmap_days"] == 1, data["heatmap"]
    code, data, _i = m5.answer({"range": ["90d"]}, now)
    assert code == 200 and data["step_s"] == 3600 and data["fields"][:3] == ["t", "online_avg", "online"], data
    code, data, _i = m5.answer({"range": ["all"]}, now)
    assert code == 200 and "points" not in data and len(data["days"]) == 3, data
    code, data, _i = m5.answer({"range": ["1y"]}, now)
    assert code == 400, data
    code, data, _i = m5.answer({"range": ["24h"]}, now, admin=True)
    assert code == 200 and data["fields"][-3:] == ["syncs", "refused", "builds"], data["fields"]
    assert data["refused_reasons"] == ["blocked", "build", "attestation", "size", "connections"], data
    assert data["today"].get("builds") is not None

    # through web_answer: public, then admin
    server.METRICS[0] = m5
    limiter = server.RateLimit(2)
    code, hdr, data, info = server.web_answer("GET", server.WEB_PREFIX + "api/stats", {"range": ["30d"]}, {},
                                              b"", "1.2.3.4", None, None, now=now, store=store,
                                              limiter=limiter)
    assert code == 200 and hdr["Cache-Control"] == "max-age=60" and data["range"] == "30d", (code, info)
    code, _h, _d, info = server.web_answer("GET", server.WEB_PREFIX + "api/stats", {}, {}, b"", "1.2.3.4",
                                           None, None, now=now, store=store)
    assert code == 200 and "7d" in info, info
    for _n in range(2):
        code, _h, _d, info = server.web_answer("GET", server.WEB_PREFIX + "api/stats", {}, {}, b"", "1.2.3.4",
                                               None, None, now=now, store=store, limiter=limiter)
    assert code == 429, (code, info)

    td = tempfile.mkdtemp()
    tkey = server.load_server_key(os.path.join(td, "server.key"))
    t = server.Times(os.path.join(td, "times.json"), None, "PRR", False, server_key=tkey,
                     members_path=os.path.join(td, "members.json"),
                     usernames_path=os.path.join(td, "usernames.json"),
                     mail=server.Mail(os.path.join(td, "mail.json")))
    friends = server.Friends(os.path.join(td, "secrets.json"), os.path.join(td, "friends.json"))
    mA, mB = t.add_member("h:" + "c" * 64), t.add_member("h:" + "d" * 64)
    afile = os.path.join(td, "lb-admins.txt")
    with open(afile, "w") as f:
        f.write(f"member {mA}\n")
    t.admins = server.HiddenList(afile, log=LOG.append, label="lb-admins")
    tokA, tokB = friends.new_session("h:" + "c" * 64, now), friends.new_session("h:" + "d" * 64, now)

    def admin(token):
        hdr = {"Cookie": f"{server.COOKIE}={token}"} if token else {}
        return server.web_answer("GET", server.WEB_PREFIX + "api/admin/stats", {"range": ["24h"]}, hdr, b"",
                                 "1.2.3.4", t, friends, now=now, store=store)
    assert admin(None)[0] == 401
    assert admin(tokB)[0] == 403
    code, hdr, data, info = admin(tokA)
    assert code == 200 and "syncs" in data["fields"] and hdr.get("Cache-Control") == "no-store", (code, info)

    # the backfill tool
    bd = tempfile.mkdtemp()
    omp, hist = os.path.join(bd, "omp.jsonl"), os.path.join(bd, "hist.jsonl")
    with open(omp, "w") as f:
        f.write(json.dumps(record(1, DAY0 + 10, 1001, 2001)) + "\n")
        f.write(json.dumps(record(2, DAY0 + 20, 2001, None)) + "\n")
        f.write("\n")
        f.write(json.dumps(record(3, DAY0 + 86400 + 5, 2002)) + "\n")      # "today": left out
    with open(hist, "w") as f:
        f.write(json.dumps({"t": DAY0 - 86400 + 5, "member": 1007}) + "\n")
        f.write(json.dumps({"t": DAY0 - 86400 + 6, "member": 1007}) + "\n")
        f.write("garbage\n")
        f.write(json.dumps({"t": DAY0 + 30, "member": 1008}) + "\n")
    before = open(omp).read() + open(hist).read()
    out = os.path.join(bd, "metrics", "backfill.jsonl")
    assert backfill.main(["--omp-results", omp, "--race-history", hist, "--out", out, "--until", "2026-11-21"]) == 0
    lines = {x["day"]: x for x in map(json.loads, open(out))}
    assert sorted(lines) == ["2026-11-19", "2026-11-20"], lines
    assert lines["2026-11-19"] == {"day": "2026-11-19", "races": 0, "racers": 0, "results": 2, "uploaders": 1,
                                   "backfill": True}, lines
    assert lines["2026-11-20"] == {"day": "2026-11-20", "races": 2, "racers": 2, "results": 1, "uploaders": 1,
                                   "backfill": True}, lines
    assert open(omp).read() + open(hist).read() == before, "inputs unchanged"
    assert "1001" not in open(out).read() and "1007" not in open(out).read()
    print("rr3_cc_metrics_test: all checks passed")


if __name__ == "__main__":
    main()
