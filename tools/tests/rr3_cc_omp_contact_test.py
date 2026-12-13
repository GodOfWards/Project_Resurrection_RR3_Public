#!/usr/bin/env python3
"""Checks rr3_cc_server.py v6.04 / v6.11 (#471) / v6.17 (#821) / v6.82 (#1254) / v7.21 (#471): StartMatch field 6 turns car
contact on (rr3_omp_contact.py, omp-contact@v1) for an OMP event with
"contact": true, only when every starter is a member whose latest Android
build is at least --omp-contact-build; contact rooms are never rated.
- schedule: "contact" must be true or false; an event entry may set it;
- field 6 = 0 for an event without contact (as before);
- field 6 = 1 when every member is on b57+, 0 with a member on b56, a
  member never seen, an iPhone label, or a guest; the log says why;
- --omp-contact-build moves the threshold;
- v6.11: an iPhone member counts when --omp-contact-ios-build is set and
  its iNN is at least that (0, the default: never); Android + iPhone rooms;
  a member's build is forgotten on an unknown label;
- a selector / detached room never gets contact (omp_contact);
- answer_for keeps each member's latest Android build from its label;
- the open match and its settled record carry "contact": true; with
  ratings on, a contact room gets no rating snapshot and is not rated,
  a plain room still gets one.
- v7.21: the defaults are 58 and 15 (the first builds with
  omp-contact@v2); the cases below set the thresholds themselves.
- v6.17 (#821): `contact_groups` (patterns, file-wide or per event) turns
  contact on for a room whose group matches: `cars` without leagues, the
  starters' served league's group with leagues, none for starters in
  different leagues (unless all three leagues share the group); the
  starter checks still apply; a bad value is refused at load.

Usage: python3 tools/tests/rr3_cc_omp_contact_test.py
"""
import json
import os
import struct
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_cc_server as server  # noqa: E402
import rr3_cc_blob as blob  # noqa: E402

NOW = 1794160000
RACES = [{"track": 24, "laps": 3}, {"track": 21, "laps": 3}, {"track": 216, "laps": 3}]
CFG = {"week": 7, "seconds": 604800, "cars": "OMP_GT4", "period": 300, "races": RACES}


def request(android_id, *subs):
    """A made-up request (header as in rr3_cc_omp_test.py)."""
    h = blob.u32(34, 37, 7469, 0) + blob.string("com.ea.games.r3_row")
    h += b"".join(blob.string(x) for x in ("02:00:00:00:00:00", android_id,
                                           "11111111-2222-3333-4444-555555555555",
                                           "1234567890123", "Android", "Phone", "14"))
    h += blob.u32(0, 5) + b"".join(blob.u32(i) + blob.string("") * 4 for i in (0, 12, 6, 3, 13))
    h += blob.u32(0xFFFFFFFF)
    body = b"".join(blob.u32(t, 0, 0, len(p)) + p for t, p in subs)
    return blob.wrap(blob.wrap(h + body, 1), 2)


def start_match(members, week=7):
    rows = b"".join(struct.pack("<2I", m, 483) for m in members)
    return struct.pack("<8I", 7469, 0, 0, week, 0, 1, 0, len(members)) + rows + bytes(24)


def field6(cfg, members, store):
    r, info = server.start_match_reply(cfg, start_match(members), NOW, store=store)
    return struct.unpack_from("<9I", r)[5], info     # v6.26: ratings on adds rows after the 9 fields


def load(d, cfg, name="s.json"):
    path = os.path.join(d, name)
    json.dump(cfg, open(path, "w"))
    return server.load_schedule(path)


def main():
    with tempfile.TemporaryDirectory() as d:
        plain = load(d, CFG)
        on = load(d, dict(CFG, contact=True), "c.json")
        try:
            load(d, dict(CFG, contact="yes"), "bad.json")
            raise AssertionError("contact must be a bool")
        except ValueError as e:
            assert "contact must be true or false" in str(e), e
        per = load(d, dict(CFG, events=[{"name": "NASCAR", "contact": True}, {"name": "GT4"}]), "e.json")
        assert per["_events"][0]["contact"] is True and "contact" not in per["_events"][1]

        # v7.21: defaults = the first builds with omp-contact@v2
        assert server.OMP_CONTACT_BUILD == [58] and server.OMP_CONTACT_IOS_BUILD == [15], \
            (server.OMP_CONTACT_BUILD, server.OMP_CONTACT_IOS_BUILD)
        server.OMP_CONTACT_BUILD[0], server.OMP_CONTACT_IOS_BUILD[0] = 57, 0
        print("ok: defaults --omp-contact-build 58, --omp-contact-ios-build 15")

        server.MEMBER_BUILDS.clear()
        for m, label in ((101, "PRR b57-stable"), (102, "PRR b58-beta"), (103, "PRR b56-stable"),
                         (104, "PRR i12-beta")):
            server.remember_member_build(m, label)
        assert server.MEMBER_BUILDS == {101: ("b", 57), 102: ("b", 58), 103: ("b", 56),
                                        104: ("i", 12)}, server.MEMBER_BUILDS
        server.remember_member_build(102, "PRR i12-beta")       # same member now on an iPhone
        assert server.MEMBER_BUILDS[102] == ("i", 12)
        server.remember_member_build(102, "something else")     # unknown label: forgotten
        assert 102 not in server.MEMBER_BUILDS
        server.remember_member_build(102, "PRR b58-beta")

        assert field6(plain, [101, 102], server.OmpStore(log=lambda *_: None))[0] == 0
        store = server.OmpStore(ratings=server.OmpRatings(mode="on"), log=lambda *_: None)
        f, info = field6(on, [101, 102], store)
        assert f == 1 and "contact on" in info, info
        for room, why in (([101, 103], "member 103 on b56"), ([101, 104], "member 104 on i12"),
                          ([101, 105], "member 105 on no PRR build label"),
                          ([101, server.GUEST_VALUE + 1], "a guest")):
            f, info = field6(on, room, server.OmpStore(log=lambda *_: None))
            assert f == 0 and why in info, (room, info)
        server.OMP_CONTACT_BUILD[0] = 59
        assert field6(on, [101, 102], server.OmpStore(log=lambda *_: None))[0] == 0
        server.OMP_CONTACT_BUILD[0] = 57
        # v6.11: iPhones with rr3_ios_omp_contact.py
        server.remember_member_build(106, "PRR i13-alpha")
        for ios, room, want in ((0, [101, 104], 0), (0, [104, 106], 0),
                                (13, [101, 106], 1), (13, [104, 106], 0), (13, [101, 104], 0),
                                (12, [101, 102, 104, 106], 1), (12, [103, 104], 0)):
            server.OMP_CONTACT_IOS_BUILD[0] = ios
            f, info = field6(on, room, server.OmpStore(log=lambda *_: None))
            assert f == want, (ios, room, info)
        server.OMP_CONTACT_IOS_BUILD[0] = 12
        assert field6(on, [101, 103], server.OmpStore(log=lambda *_: None))[0] == 0, "Android rule unchanged"
        server.OMP_CONTACT_IOS_BUILD[0] = 0
        assert server.omp_contact({"contact": True}, [101, 102], True) == \
            (False, "contact off: not an OMP event room")
        assert server.omp_contact({}, [101, 102], False) == (False, "")
        print("ok: field 6 only for a contact week with every member on b57+ (or iNN >= --omp-contact-ios-build)")

        # the open match from the contact StartMatch above
        k = store.key(7, [101, 102])
        m = store.open[k]
        assert m.get("contact") is True and "rating" not in m, m
        rows = [(101, 1, 300000, 0), (102, 1, 301000, 0)]
        store.report(7, rows, m["match"], m["track"], 3, NOW + 400, sender=101)
        note = store.report(7, rows, m["match"], m["track"], 3, NOW + 401, sender=102)
        rec = store.records[-1]
        assert rec.get("contact") is True and not rec.get("ranked"), (rec, note)
        assert all(q["rating_before"] is None and q["rating_after"] is None for q in rec["players"]), rec
        plain_store = server.OmpStore(ratings=server.OmpRatings(mode="on"), log=lambda *_: None)
        field6(plain, [101, 102], plain_store)
        pm = plain_store.open[plain_store.key(7, [101, 102])]
        assert "contact" not in pm and "rating" in pm, pm
        print("ok: contact rooms are kept with \"contact\": true and never rated")

        # answer_for keeps the member's build from the request's label
        times = server.Times(os.path.join(d, "t.json"), None, "PRR", False,
                             server_key=b"k" * 32, members_path=os.path.join(d, "m.json"))
        server.answer_for(request("0123456789abcdef", (10536, b"")), times, schedule=on, build="PRR b57-stable")
        member = times.member_id(server.player_key(blob.unwrap(request("0123456789abcdef"))[0], times.server_key))
        assert server.MEMBER_BUILDS.get(member) == ("b", 57), (member, server.MEMBER_BUILDS)
        server.answer_for(request("0123456789abcdef", (10536, b"")), times, schedule=on, build="PRR b56-alpha")
        assert server.MEMBER_BUILDS.get(member) == ("b", 56)
        server.answer_for(request("0123456789abcdef", (10536, b"")), times, schedule=on, build="PRR i13-beta")
        assert server.MEMBER_BUILDS.get(member) == ("i", 13)
        print("ok: answer_for keeps each member's latest Android or iOS build")
        check_contact_groups(d)
        check_slipstream(d)
    print("all checks passed")


def check_slipstream(d):
    """v6.82 (#1254): field 6 bit 1 = slipstream, only with contact (bit 0),
    a matching group and every starter on --omp-slipstream-build or later."""
    try:
        load(d, dict(CFG, slipstream_groups="PRR_NASCAR_*"), "bad.json")
        raise AssertionError("slipstream_groups must be a list")
    except ValueError as e:
        assert "slipstream_groups must be a list" in str(e), e
    server.MEMBER_BUILDS.clear()
    for m, label in ((201, "PRR b63-stable"), (202, "PRR b64-beta"), (203, "PRR b62-stable"),
                     (204, "PRR b57-stable"), (205, "PRR i13-beta")):
        server.remember_member_build(m, label)
    nascar = load(d, dict(CFG, cars="PRR_NASCAR_NEXTGEN_2023", ios_cars="OMP_GT4", contact=True,
                          slipstream_groups=["PRR_NASCAR_*"]), "s.json")
    plain = load(d, dict(CFG, contact=True, slipstream_groups=["PRR_NASCAR_*"]), "s2.json")
    no_contact = load(d, dict(CFG, cars="PRR_NASCAR_NEXTGEN_2023", ios_cars="OMP_GT4",
                              slipstream_groups=["PRR_NASCAR_*"]), "s3.json")
    st = lambda: server.OmpStore(log=lambda *_: None)
    saved = server.OMP_SLIPSTREAM_BUILD[0], server.OMP_CONTACT_BUILD[0]
    try:
        server.OMP_CONTACT_BUILD[0] = 58
        f, info = field6(nascar, [201, 202], st())
        assert f == 1 and "slipstream off: no build has it" in info, info      # default 0: none
        server.OMP_SLIPSTREAM_BUILD[0] = 63
        f, info = field6(nascar, [201, 202], st())
        assert f == 3 and "contact on" in info and "slipstream on (group PRR_NASCAR_NEXTGEN_2023)" in info, info
        f, info = field6(nascar, [201, 203], st())                             # b62: contact, no slipstream
        assert f == 1 and "slipstream off: member 203 on b62" in info, info
        f, info = field6(nascar, [201, 204], st())                             # b57: no contact, so none
        assert f == 0 and "slipstream" not in info, info
        server.OMP_CONTACT_IOS_BUILD[0] = 13
        f, info = field6(nascar, [201, 205], st())                             # iPhone: contact, no slipstream
        assert f == 1 and "slipstream off: member 205 on i13" in info, info
        server.OMP_CONTACT_IOS_BUILD[0] = 0
        f, info = field6(plain, [201, 202], st())                              # OMP_GT4 doesn't match
        assert f == 1 and "slipstream" not in info, info
        f, info = field6(no_contact, [201, 202], st())                         # never bit 1 alone
        assert f == 0 and "slipstream" not in info, info
        assert server.omp_slipstream(nascar, [201, 202], False) == (False, "")
    finally:
        server.OMP_SLIPSTREAM_BUILD[0], server.OMP_CONTACT_BUILD[0] = saved
        server.OMP_CONTACT_IOS_BUILD[0] = 0
    print("ok: slipstream bit 1 only with contact, a matching group and every starter on the build (v6.82)")


def check_contact_groups(d):
    """v6.17 (#821): contact by car group."""
    for bad in ("PRR_NASCAR_*", [""], [3]):
        try:
            load(d, dict(CFG, contact_groups=bad), "bad.json")
            raise AssertionError(f"contact_groups {bad!r} accepted")
        except ValueError as e:
            assert "contact_groups must be a list" in str(e), e
    nascar = load(d, dict(CFG, cars="PRR_NASCAR_NEXTGEN", ios_cars="OMP_GT4",
                          contact_groups=["PRR_NASCAR_*"]), "n.json")
    f, info = field6(nascar, [101, 102], server.OmpStore(log=lambda *_: None))
    assert f == 1 and "contact on (group PRR_NASCAR_NEXTGEN)" in info, info
    f, info = field6(nascar, [101, 103], server.OmpStore(log=lambda *_: None))
    assert f == 0 and "member 103 on b56" in info, info          # starter checks unchanged
    other = load(d, dict(CFG, contact_groups=["PRR_NASCAR_*"]), "o.json")
    f, info = field6(other, [101, 102], server.OmpStore(log=lambda *_: None))
    assert f == 0 and "contact" not in info, info                  # OMP_GT4 doesn't match
    # the week flag still works alone
    week = load(d, dict(CFG, contact=True, contact_groups=["PRR_NASCAR_*"]), "w.json")
    f, info = field6(week, [101, 102], server.OmpStore(log=lambda *_: None))
    assert f == 1 and "contact on" in info, info
    assert "(group" not in info, info

    # leagues: League 3 is NASCAR (the 2026-11-15 test), rooms split by served league
    lg = ["OMP_L1", "OMP_L2", "PRR_NASCAR_NEXTGEN"]
    sched = load(d, dict(CFG, leagues=lg, ios_leagues=["OMP_L1", "OMP_L2", "OMP_L3"],
                         events=[{"name": "Week", "contact_groups": ["PRR_NASCAR_*"]}, {"name": "Other"}]),
                 "l.json")
    assert sched["_events"][0]["contact_groups"] == ["PRR_NASCAR_*"]
    assert "contact_groups" not in sched["_events"][1]
    ev = dict(sched["_events"][0])
    saved = server.OMP_LEAGUES[0]
    try:
        server.OMP_LEAGUES[0] = leagues = server.OmpLeagues(log=lambda *_: None)
        leagues.data = {"101": {"served": 3}, "102": {"served": 3}, "106": {"served": 1}, "107": {"served": 1}}
        server.remember_member_build(107, "PRR b57-stable")
        assert server.omp_room_group(ev, [101, 102]) == "PRR_NASCAR_NEXTGEN"
        assert server.omp_contact(ev, [101, 102], False) == (True, "contact on (group PRR_NASCAR_NEXTGEN)")
        assert server.omp_room_group(ev, [107, 101]) is None            # different leagues
        assert server.omp_contact(ev, [107, 101], False) == (False, "")
        assert server.omp_room_group(ev, [107]) == "OMP_L1"
        assert server.omp_contact(ev, [101, 107], False)[0] is False
        leagues.data["107"]["served"] = 3
        assert server.omp_contact(ev, [101, 107], False)[0] is True
        assert server.omp_contact(ev, [101, server.GUEST_VALUE + 1], False) == \
            (False, "contact off: a guest in the room")                 # guests don't pick the league
        assert server.omp_contact(ev, [101, 102], True) == (False, "contact off: not an OMP event room")
        same = dict(ev, leagues=["PRR_NASCAR_NEXTGEN"] * 3)
        leagues.data["107"]["served"] = 1
        assert server.omp_room_group(same, [101, 107]) == "PRR_NASCAR_NEXTGEN"
        assert server.omp_contact(same, [101, 107], False)[0] is True
        assert server.omp_contact(dict(ev, contact_groups=[]), [101, 102], False) == (False, "")
        assert server.omp_contact(dict(ev, contact_groups=["PRR_NASCAR_NEXTGEN_2023"]), [101, 102], False) == \
            (False, "")                                                 # an exact key matches only itself
    finally:
        server.OMP_LEAGUES[0] = saved
    print("ok: contact_groups turns contact on for a room of a matching group (v6.17, #821)")


if __name__ == "__main__":
    main()
