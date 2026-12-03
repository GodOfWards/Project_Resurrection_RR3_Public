#!/usr/bin/env python3
"""Checks tools/rr3_cc_server.py v7.01 --site-host and the default ports of
rr3_cc_server.py v7.01 and rr3_mp_server.py v0.54 (issue #1362, part of
#1343 C2), with made-up data (no game, no network):
- site_host_refused(): a host name (an optional :port) passes; a scheme,
  a path, a space or nothing is refused with one line, also through
  start_refused() in a report mode and on the real command line (exit 1,
  nothing made);
- the site host names the site in every text that did: the login code
  popup, the room popups (chrome, ios) and the invite popups (chrome,
  ios); no text keeps site.example.org when another host is given, and
  the default stays site.example.org (the box);
- --help: CC --port defaults to 62002 and names --site-host; MP --port to
  62000 and --game-port to 62001, with the hint for a lib not repointed.
Runs with or without the plugins (rr3_attest.py, rr3_cc_update.py).

Part of Project Resurrection's work on Real Racing 3. Not affiliated with,
endorsed or supported by Electronic Arts.
"""
import os
import struct
import subprocess
import sys
import tempfile
import types

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(HERE, "..")
sys.path.insert(0, TOOLS)
import rr3_cc_server as server  # noqa: E402

DEFAULT = "site.example.org"
OTHER = "prr.example.com"


def strings(item):
    """The five strings of a popup_item (after its five u32s)."""
    out, at = [], 20
    for _ in range(5):
        n = struct.unpack_from("<I", item, at)[0]
        out.append(item[at + 4:at + 4 + n].decode())
        at += 4 + n
    return out


# --- site_host_refused ----------------------------------------------------------------
assert server.SITE_HOST[0] == DEFAULT, "the default keeps the box's site"
for ok in (DEFAULT, OTHER, "localhost", "localhost:8443", "198.51.100.4", "a"):
    assert server.site_host_refused(ok) == "", ok
for bad in ("https://prr.example.com", "http://x", "prr.example.com/", "prr.example.com/rooms",
            "", "a b", "user@host", "-x.com", "x.com:", "x.com:123456", None):
    why = server.site_host_refused(bad)
    assert why.startswith(f"--site-host {bad!r}: ") and "\n" not in why and "without http://" in why, (bad, why)

base = {m: None for m in server.ANSWER_FLAGS + server.REPORT_MODES}
base.update(answer=False, ghosts="data/ghosts", omp_results="data/rr3-omp-results.jsonl")
assert server.start_refused(types.SimpleNamespace(**dict(base, site_host=OTHER))) is None
assert "--site-host" in server.start_refused(types.SimpleNamespace(**dict(base, site_host="https://x.org")))
rep = dict(base, site_host="x.org/a", **{server.REPORT_MODES[0]: True})
assert "--site-host" in server.start_refused(types.SimpleNamespace(**rep)), "refused in a report mode too"
print("ok: site_host_refused, start_refused")

# --- the real command line: one line, exit 1, nothing made ---------------------------
d = tempfile.mkdtemp()
cc = os.path.join(TOOLS, "rr3_cc_server.py")
for bad in ("https://prr.example.com", "prr.example.com/rooms"):
    p = subprocess.run([sys.executable, cc, "--port", "0", "--site-host", bad], cwd=d,
                       capture_output=True, text=True, timeout=60)
    assert p.returncode == 1 and p.stderr.strip().startswith(f"--site-host {bad!r}: ") \
        and len(p.stderr.strip().splitlines()) == 1, (bad, p.returncode, p.stdout[-300:], p.stderr[-300:])
assert os.listdir(d) == [], os.listdir(d)
print("ok: a bad --site-host stops CC with one line")

# --- the texts ------------------------------------------------------------------------
NOW = 1_800_000_000
TEMPLATES = list(server.ROOM_JOIN_TEXT.values()) + [server.INVITE_NEWS_TEXT, server.INVITE_NEWS_TEXT_IOS,
                                                     server.INVITE_NEWS_TEXT_GAME]
assert not any("prrhost" in t for t in TEMPLATES), "no site host left in a template"


def texts(host):
    server.SITE_HOST[0] = host
    out = {}
    codes = server.LoginCodes()
    code, why = codes.request(4242, "key", "203.0.113.7", NOW)
    assert code, why
    items, _info = codes.news_items(4242, NOW + 1)
    out["code"] = strings(items[0])[4]
    e = {"laps": 3, "start": None, "notice": "", "track": 1}
    for how in ("chrome", "ios"):
        out["room " + how] = server.CustomRooms.text(None, e, how)
    inv = {"room": 123456, "created": NOW, "expires": NOW + 900, "owner": 77}
    server.OMP_INVITES[0] = types.SimpleNamespace(offers=lambda m, now, poll: [(inv, 0)])
    for ios in (False, True):
        items, _info = server.invite_news_items(4242, lambda m: "Owner", NOW, build=None, ios=ios)
        out["invite " + ("ios" if ios else "chrome")] = strings(items[0])[4]
    server.OMP_INVITES[0] = None
    return out


try:
    other, default = texts(OTHER), texts(DEFAULT)
finally:
    server.SITE_HOST[0] = DEFAULT
for k in other:
    assert OTHER in other[k] and "prrhost" not in other[k], (k, other[k])
    assert DEFAULT in default[k], (k, default[k])
    assert k == "code" or default[k].replace(DEFAULT, OTHER) == other[k], (k, default[k], other[k])
assert "Only type it on prr.example.com." in other["code"]
assert other["room chrome"].endswith("To join, open prr.example.com > Rooms and tap Join via Chrome. "
                                     "Build b62 or later joins in game.")
assert other["room ios"].endswith("To join, open prr.example.com > Rooms and tap Join.")
assert other["invite chrome"].startswith("To join, open prr.example.com > Invites and tap Join via Chrome")
assert other["invite ios"] == "To join, open prr.example.com > Invites and tap Join (15 min)"
assert default["invite ios"] == "To join, open site.example.org > Invites and tap Join (15 min)"
print("ok: --site-host in the code, room and invite popups (default unchanged)")

# --- default ports (--help) -----------------------------------------------------------
h = subprocess.run([sys.executable, cc, "--help"], capture_output=True, text=True, timeout=60).stdout
flat = " ".join(h.split())
assert "--site-host HOST" in flat and "(default 62002, the CC port rr3_repoint.py writes" in flat, flat[-2000:]
assert "(default site.example.org)" in flat
mp = subprocess.run([sys.executable, os.path.join(TOOLS, "rr3_mp_server.py"), "--help"],
                    capture_output=True, text=True, timeout=60).stdout
flat = " ".join(mp.split())
assert "(default 62000, the MP port rr3_repoint.py writes" in flat and "then pass --port 60000" in flat, flat
assert "(default 62001, as rr3_repoint.py's" in flat
sys.path.insert(0, TOOLS)
import rr3_mp_server as mps  # noqa: E402
import inspect  # noqa: E402
assert inspect.signature(mps.Server.__init__).parameters["game_port"].default == 62001
print("ok: default ports CC 62002, MP 62000 / 62001")
print("all checks passed")
