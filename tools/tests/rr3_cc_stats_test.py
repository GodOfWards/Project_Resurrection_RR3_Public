#!/usr/bin/env python3
"""Checks subsync 68 (StatManager game sessions) in tools/rr3_cc_server.py
v5.24 and the build gate on it, end to end over HTTP (issue #242), with
made-up requests (no game):
- a request holding only 68 is answered (no longer --status 503), and its
  68 payload is u32 1 (status != 0: the game drops the sessions it sent,
  analysis/stat-manager-sync.md); 68 next to another answered type gets u32 1
  too;
- with --build-allowlist: a 68 whose version line names an allowed build
  is answered (200) and logged with that build; an unlisted build gets 403;
  a 68 with no label gets 403; a later request without 68 from the same
  player passes as "(cached)"; another player without 68 gets 403;
- the label is read at zlib offset 4 and 12 (b47's extra 8-byte header);
- --build-admit-file (v5.23) records the client IP of an allowed sync;
- v5.28 (#272): the User-Agent tag comes first and wins over 68 (an
  allowed UA with a refused 68 passes, logged "(ua) (68 said ...)"); a
  refused UA tag gets 403 even with an allowed 68; a UA-only request (no 68)
  passes and is remembered, so a later request with neither passes as
  "(cached)"; without a UA tag the 68 rule applies ("(68)"); a UA with two
  tags counts as none; user_agent_tag() reads the lib's header.
- v5.46 (#299): an iPhone header (count + typed entries, type 1 = IDFV, as
  the iOS header writer 0x10170c600 builds it) gives the IDFV and a real
  player key and member id (not "unknown" / member 1); its syncs without
  a 68 pass as "(cached)" after an allowed 68; the IDFV never shows in
  the log; a request without type 1 stays "unknown".

Usage: python3 tools/tests/rr3_cc_stats_test.py
"""
import contextlib
import http.client
import http.server
import io
import json
import os
import struct
import sys
import tempfile
import threading
import zlib

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import rr3_build_policy as policy  # noqa: E402
import rr3_cc_blob as blob  # noqa: E402
import rr3_cc_server as server  # noqa: E402


def request(android_id, *subs):
    """A made-up request (header as in rr3_cc_omp_test.py)."""
    h = blob.u32(34, 37, 7469, 0) + blob.string("com.ea.games.r3_row")
    h += b"".join(blob.string(s) for s in ("02:00:00:00:00:00", android_id,
                                           "11111111-2222-3333-4444-555555555555",
                                           "1234567890123", "Android", "Phone", "14"))
    h += blob.u32(0, 5) + b"".join(blob.u32(i) + blob.string("") * 4 for i in (0, 12, 6, 3, 13))
    h += blob.u32(0xFFFFFFFF)
    body = b"".join(blob.u32(t, 0, 0, len(p)) + p for t, p in subs)
    return blob.wrap(blob.wrap(h + body, 1), 2)


IDFV = "1e2d3c4b-0000-4000-8000-0123456789ab"


def ios_request(idfv, *subs):
    """A made-up iPhone request: header as the iOS writer builds it (a count
    and u32 type + string entries, then platform, model, iOS version)."""
    h = blob.u32(34, 37, 7469, 0) + blob.string("com.ea.realracing3.inc")
    entries = [(1, idfv), (3, "00000000-0000-0000-0000-000000000000"), (6, ""), (5, ""),
               (4, "abc"), (2, "")]
    entries = [e for e in entries if e[1] is not None]
    h += blob.u32(len(entries)) + b"".join(blob.u32(t) + blob.string(v) for t, v in entries)
    h += b"".join(blob.string(x) for x in ("iOS", "iPhone17,1", "26.0.1")) + blob.u32(0xFFFFFFFF)
    body = b"".join(blob.u32(t, 0, 0, len(p)) + p for t, p in subs)
    return blob.wrap(blob.wrap(h + body, 1), 2)


def stats(label, extra=False):
    """A type-68 payload: framing, then zlib of the version line and times."""
    line = b"RealRacing3/14.0.1" + (f" [{label}]".encode() if label else b" [a527]")
    z = zlib.compress(line + struct.pack("<II", 1793440052, 1793440122) + b"\0" * 300)
    return struct.pack("<I", 400) + (b"\0" * 8 if extra else b"") + z


def payloads(reply):
    plain, _ = blob.unwrap(reply)
    i, out = 28, []
    while i < len(plain):
        n = struct.unpack_from("<I", plain, i)[0]
        out.append(plain[i + 4:i + 4 + n])
        i += 4 + n
    return out


def main():
    assert tuple(map(int, server.VERSION.split("."))) >= (5, 46), server.VERSION
    # v5.46 (#299): the iPhone's typed header entries
    hi = blob.header(blob.unwrap(ios_request(IDFV))[0])
    assert hi["idfv"] == IDFV.upper() and "3:uuid0" in hi["shapes"] and "4:hex3" in hi["shapes"], hi
    assert blob.header(blob.unwrap(ios_request(None))[0])["idfv"] == ""
    assert blob.header(blob.unwrap(ios_request("00000000-0000-0000-0000-000000000000"))[0])["idfv"] == ""
    ha = blob.header(blob.unwrap(request("0123456789abcdef"))[0])
    assert ha["android_id"] == "0123456789abcdef" and ha["idfv"] == "", ha
    UA = "RealRacing3/14.0.1 [{}] Dalvik/2.1.0 (Linux; U; Android 11; Phone)"
    assert server.user_agent_tag(UA.format("PRR b48-alpha")) == "PRR b48-alpha"
    assert server.user_agent_tag(UA.format("a527")) is None and server.user_agent_tag(None) is None
    assert server.user_agent_tag("x [PRR b48-alpha] [PRR b50-alpha]") is None, "two tags"
    assert blob.build_tag(blob.unwrap(request("a" * 16, (68, stats("PRR b48-alpha", True))))[0]) \
        == "PRR b48-alpha", "offset 12"
    assert blob.build_tag(blob.unwrap(request("a" * 16, (68, stats("PRR b48-alpha"))))[0]) \
        == "PRR b48-alpha", "offset 4"
    assert blob.build_tag(blob.unwrap(request("a" * 16, (68, stats("PRR i01-alpha"))))[0]) \
        == "PRR i01-alpha", "iOS label (#299)"
    assert server.user_agent_tag(UA.format("PRR i01-alpha")) == "PRR i01-alpha"
    # v5.41 (#299): the printable start of a 68 report, for denied syncs
    head = blob.report_head(blob.unwrap(request("a" * 16, (68, stats("PRR i03-alpha"))))[0])
    assert "RealRacing3/14.0.1 [PRR i03-alpha]" in head, head
    assert blob.report_head(blob.unwrap(request("a" * 16, (10451, blob.u32(0))))[0]) == ""
    # v5.34 (#299): id shapes, never values
    assert [blob.id_shape(x) for x in ("1E2D3C4B-0000-4000-8000-0123456789AB",
            "00000000-0000-0000-0000-000000000000", "0123456789abcdef", "12345",
            "ABCDEF12", "iPhone14,2")] == ["uuid", "uuid0", "16hex", "digits5", "hex8", "text10"]
    with tempfile.TemporaryDirectory() as d:
        times = server.Times(os.path.join(d, "t.json"), None, "PRR", False,
                             server_key=b"k" * 32, members_path=os.path.join(d, "m.json"))
        # answer_for: 68 alone, and 68 next to 10536
        # v5.34 (#299): a request without Android id and Synergy id logs id shapes only
        h = blob.u32(34, 37, 7469, 0) + blob.string("com.ea.games.r3_row")
        h += b"".join(blob.string(x) for x in ("02:00:00:00:00:00", "1E2D3C4B-0000-4000-8000-0123456789AB",
                                               "iOS", "iPhone14,2"))
        h += blob.u32(0xFFFFFFFF)
        _, ios_info = server.answer_for(blob.wrap(blob.wrap(h, 1), 2), times)
        assert "player unknown (ids text19 text17 uuid text3 text10)" in ios_info, ios_info
        assert "1E2D3C4B" not in ios_info, "an id value in the log"
        # v5.46: an iPhone gets a real key and member id
        _, info = server.answer_for(ios_request(IDFV, (68, stats("PRR i03-alpha"))), times)
        assert "player unknown" not in info and " member 1:" not in info and "player " in info, info
        assert IDFV.upper()[:8] not in info and IDFV[:8] not in info, "an id value in the log"
        _, again = server.answer_for(ios_request(IDFV.upper(), (10451, blob.u32(0))), times)
        assert info.split(" member ")[1].split(":")[0] == again.split(" member ")[1].split(":")[0], (info, again)
        _, other = server.answer_for(ios_request("2e2d3c4b-0000-4000-8000-0123456789ab"), times)
        assert other.split(" member ")[1].split(":")[0] != info.split(" member ")[1].split(":")[0]
        _, noid = server.answer_for(ios_request(None), times)
        assert "player unknown (ids text22 3:uuid0 4:hex3 text3 text10 text6)" in noid, noid
        reply, info = server.answer_for(request("0123456789abcdef", (68, stats("PRR b48-alpha"))), times)
        assert reply is not None and payloads(reply) == [blob.u32(1)], (info, reply)
        reply, _ = server.answer_for(request("0123456789abcdef", (68, stats(None)), (10451, blob.u32(0))), times)
        assert payloads(reply)[0] == blob.u32(1)

        # end to end with the gate
        allow = os.path.join(d, "allow.txt")
        open(allow, "w").write("PRR b48-alpha\nPRR i03-alpha\n")
        admit = os.path.join(d, "admit.json")
        gate = policy.BuildGate(policy.BuildAllowlist(allow, log=lambda m: None),
                                admit_file=policy.AdmitFile(admit, log=lambda m: None))
        httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0),
                                                server.make_handler(None, 503, times, build_policy=gate))
        threading.Thread(target=httpd.serve_forever, daemon=True).start()

        def post(body, ua=None, raw_ua=None):
            c = http.client.HTTPConnection("127.0.0.1", httpd.server_address[1], timeout=10)
            hdrs = {"User-Agent": raw_ua} if raw_ua else {"User-Agent": UA.format(ua)} if ua else {}
            c.request("POST", "/CC_Sync.php", body, hdrs)
            r = c.getresponse()
            return r.status, r.read()

        with contextlib.redirect_stdout(io.StringIO()) as log:
            st, body = post(request("1111111111111111", (68, stats("PRR b48-alpha", True))))
            assert st == 200 and payloads(body) == [blob.u32(1)], st
            assert post(request("2222222222222222", (68, stats("PRR b47-beta"))))[0] == 403
            assert post(request("3333333333333333", (68, stats(None))))[0] == 403
            assert post(request("1111111111111111", (10451, blob.u32(0))))[0] == 200, "cached"
            assert post(request("4444444444444444", (10451, blob.u32(0))))[0] == 403, "no label, no cache"
            # v5.28: the User-Agent first
            assert post(request("5555555555555555", (68, stats("PRR b47-beta"))), "PRR b48-alpha")[0] == 200, "UA wins"
            assert post(request("6666666666666666", (68, stats("PRR b48-alpha"))), "PRR b47-beta")[0] == 403, "UA refused"
            assert post(request("7777777777777777", (10451, blob.u32(0))), "PRR b48-alpha")[0] == 200, "UA only"
            assert post(request("7777777777777777", (10451, blob.u32(0))))[0] == 200, "UA label cached"
            assert post(request("8888888888888888", (68, stats("PRR b48-alpha"))), "a527")[0] == 200, "no UA tag: 68"
            # v5.42: an iPhone (system User-Agent, tag only in its 68), then a sync without 68
            ios_ua = "RealRacing3/14.0.1 CFNetwork/3896.100.1.2.1 Darwin/27.0.0"
            assert post(ios_request(IDFV, (68, stats("PRR i03-alpha"))), raw_ua=ios_ua)[0] == 200, "iPhone 68"
            assert post(ios_request(IDFV, (10451, blob.u32(0))), raw_ua=ios_ua)[0] == 200, "iPhone cached"
            assert post(ios_request(None, (10451, blob.u32(0))), raw_ua=ios_ua)[0] == 403, "no IDFV: no cache"
        httpd.shutdown()
        text = log.getvalue()
        assert "build PRR b48-alpha (68) subsyncs" in text and "build PRR b47-beta (68) denied" in text, text
        assert "build PRR b48-alpha (ua) (68 said PRR b47-beta) subsyncs" in text, text
        assert "build PRR b47-beta (ua) (68 said PRR b48-alpha) denied" in text, text
        assert "build PRR b48-alpha (ua) subsyncs" in text, text
        assert "build PRR b48-alpha (cached)" in text and "build unknown denied" in text, text
        # v5.41 (#299): a denied untagged sync says what it carried (UA, subsyncs, 68 head, id shapes)
        assert "build unknown denied (ua -; subsyncs 68; 68 " in text, text
        assert "RealRacing3/14.0.1 [a527]" in text and "; ids " in text, text
        assert "3333333333333333" not in text, "no id value in the log"
        assert "build PRR i03-alpha (68) subsyncs" in text and "build PRR i03-alpha (cached)" in text, text
        assert IDFV[:8] not in text and IDFV.upper()[:8] not in text, "no IDFV in the log"
        keys = json.load(open(admit))["keys"]
        assert list(keys) == ["ip:127.0.0.1"] and keys["ip:127.0.0.1"][0] == "PRR i03-alpha", keys  # the last allowed sync
    print("rr3_cc_stats_test: all checks passed")


if __name__ == "__main__":
    main()
