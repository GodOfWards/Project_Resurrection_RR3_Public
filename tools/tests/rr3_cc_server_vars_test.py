#!/usr/bin/env python3
"""Checks rr3_cc_server.py v6.40 --server-vars (#838 step 1): the game's
server variables subsync 10712.
- the example file loads and gives OMP_DamagePenaltyThreshold and
  MDOLLARS_MaxDailyEarn (no daily M$ cap, docs/mdollar-daily-cap.md)
  1000000000;
- the 10712 reply reads back as the game's reader 0x13c20f4 does: u32
  count, then per variable a string key and a string value
  (analysis/community-screen.md); "_" keys are comments; numbers and
  true/false are sent as text;
- refused: not an object, a list value, an empty or non-ASCII key, a
  value over 1024 bytes, more than 500 variables; a bad file keeps the
  last good copy; with none, 10712 is not answered (count 0 would clear
  the phone's map);
- re-read when the file changes;
- through answer_for: without the option 10712 is not answered (as
  before); with it, the reply carries the variables, other subsyncs
  unchanged.
It does not show what the game does with the answer; the in-game check
is in #259.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Usage: python3 tools/tests/rr3_cc_server_vars_test.py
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

EXAMPLE = os.path.join(HERE, "..", "rr3-server-vars.example.json")
EXAMPLE_VARS = {"OMP_DamagePenaltyThreshold": "1000000000",
                "MDOLLARS_MaxDailyEarn": "1000000000"}      # no daily M$ cap (2026-11-26)


def read_vars(r):
    """Read a 10712 reply as 0x13c20f4 does."""
    n = struct.unpack_from("<I", r, 0)[0]
    i, out = 4, {}
    for _ in range(n):
        kl = struct.unpack_from("<I", r, i)[0]
        k = r[i + 4:i + 4 + kl].decode()
        i += 4 + kl
        vl = struct.unpack_from("<I", r, i)[0]
        out[k] = r[i + 4:i + 4 + vl].decode()
        i += 4 + vl
    assert i == len(r), (i, len(r))
    return out


def request(*subs):
    h = blob.u32(34, 37, 7469, 0) + blob.string("com.ea.games.r3_row")
    h += b"".join(blob.string(s) for s in ("02:00:00:00:00:00", "aaaaaaaaaaaaaab2",
                                           "11111111-2222-3333-4444-555555555555",
                                           "1234567890123", "Android", "Phone", "14"))
    h += blob.u32(0, 5) + b"".join(blob.u32(i) + blob.string("") * 4 for i in (0, 12, 6, 3, 13))
    h += blob.u32(0xFFFFFFFF)
    body = b"".join(blob.u32(t, t2, 0, len(p)) + p for t, t2, p in subs)
    return blob.wrap(blob.wrap(h + body, 1), 2)


def payloads(reply):
    plain, _ = blob.unwrap(reply)
    i, out = 28, []                         # status, time, 5 u32 auth block
    while i < len(plain):
        n = struct.unpack_from("<I", plain, i)[0]
        out.append(plain[i + 4:i + 4 + n])
        i += 4 + n
    return out


def main():
    ex = server.ServerVars.parse(json.load(open(EXAMPLE)))
    assert ex == EXAMPLE_VARS, ex

    for bad, why in (([], "not a JSON object"), ({"A": [1]}, "must be text"),
                     ({"": "x"}, "printable ASCII"), ({"Ä": "x"}, "printable ASCII"),
                     ({"A": "x" * 1025}, "at most 1024"),
                     ({f"K{i}": "1" for i in range(501)}, "at most 500")):
        try:
            server.ServerVars.parse(bad)
            raise AssertionError(f"accepted {str(bad)[:40]}")
        except ValueError as e:
            assert why in str(e), (why, e)
    assert server.ServerVars.parse({"_c": "x", "A": 1, "B": 2.5, "C": True, "D": "t"}) == \
        {"A": "1", "B": "2.5", "C": "true", "D": "t"}
    print("ok: file format")

    with tempfile.TemporaryDirectory() as d:
        f = os.path.join(d, "vars.json")
        logs = []
        sv = server.ServerVars(f, log=logs.append)
        sv.refresh(force=True)
        assert sv.reply() == (None, "server vars: none, not answered") and "not answered" in logs[-1], logs
        json.dump(json.load(open(EXAMPLE)), open(f, "w"))
        sv.refresh(force=True)
        r, info = sv.reply()
        assert read_vars(r) == EXAMPLE_VARS and info == "server vars: 2", info
        json.dump({"OMP_DamagePenaltyThreshold": "5", "X": "y"}, open(f, "w"))
        os.utime(f, ns=(1, 10**9))
        sv.refresh(force=True)
        assert read_vars(sv.reply()[0]) == {"OMP_DamagePenaltyThreshold": "5", "X": "y"}
        open(f, "w").write("{not json")
        sv.refresh(force=True)
        assert "keeping the last good copy" in logs[-1], logs
        assert read_vars(sv.reply()[0])["X"] == "y"
        print("ok: reply, re-read, last good copy kept")

        key = server.load_server_key(os.path.join(d, "server.key"))
        times = server.Times(os.path.join(d, "times.json"), None, "PRR", False, server_key=key,
                             members_path=os.path.join(d, "members.json"),
                             usernames_path=os.path.join(d, "usernames.json"))
        server.answer_for(request((10459, 1603, blob.u32(0))), times)      # gets a member id
        sync = request((10712, 4373, blob.u32(0)))
        saved = server.SERVER_VARS[0]
        try:
            server.SERVER_VARS[0] = None
            reply, info = server.answer_for(sync, times)
            assert reply is None and "server vars" not in info, info      # option off: as before
            json.dump(json.load(open(EXAMPLE)), open(f, "w"))
            server.SERVER_VARS[0] = server.ServerVars(f, log=logs.append)
            server.SERVER_VARS[0].refresh(force=True)
            reply, info = server.answer_for(sync, times)
            assert reply is not None and "(server vars: 2)" in info, info
            assert read_vars(payloads(reply)[0]) == EXAMPLE_VARS
            reply, info = server.answer_for(request((10712, 4373, blob.u32(0)), (10739, 4188, blob.u32(0))),
                                            times)
            p = payloads(reply)
            assert read_vars(p[0]) == EXAMPLE_VARS and len(p) == 2, p
        finally:
            server.SERVER_VARS[0] = saved
        print("ok: answer_for answers 10712 only with --server-vars")
    print("all checks passed")


if __name__ == "__main__":
    main()
