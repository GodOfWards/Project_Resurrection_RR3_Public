#!/usr/bin/env python3
"""Checks tools/rr3_repoint.py (issue #1354) on a PRR-style lib made here
from the develified lib with the tools it repoints (rr3_update_link.py,
rr3_prr_tile.py, rr3_community.py, rr3_prr_login.py v5,
rr3_omp_leaguecard.py v9), with made-up hosts only (example.org):
- a full `patch` (every part) gives exactly what the owning tools give
  when run one by one with the same hosts, URLs and ports (cc_local sync
  v2 + https + cdn + fallback, omp host, update --url, tile --url,
  community --site-url, prr_login --url-base, leaguecard --rooms-url), and
  each tool's `check` reads it back; the default ports are 62002 and 62000;
- `check` lists each part with its host or URL, before and after;
- the CDN host is padded to 25 characters with a user name in front (a
  25-character host is kept, 24 and over 25 are refused); the fallback
  defaults to the CDN host;
- --parts: only the parts given change bytes; a part whose input is
  missing, an unknown part, an over-long host or URL, a bad port, a site
  URL too long for SITE/update, and a lib without a URL patch are all
  refused before anything is written (OUT not created);
- --update-url / --rooms-url override the URLs derived from --site-url;
- `apk-config` prints the rr3_ca.py and rr3_cleartext.py commands for the
  host and refuses an IP address;
- the tool holds no PRR host (prrhost);
- #1358: with part https an IPv4 or dotless --cc-host is refused (unless
  --cc-port 80 or https is left out), and apk-config then prints
  rr3_cleartext.py --http-host; --site-url needs a host (https://,
  http:///) and takes no ?query or #fragment; '{', '}', '%' are refused
  in a login base; quotes are kept in a copied slot; an http:// site warns
  that the login and the ROOMS tab open in the WebView; the URL parts'
  contents() carry ' url=...' for a custom URL and keep PRR's strings
  exactly (has_login_rooms and no_gplay's has_update_link still match);
  part cc upgrades a sync v1 lib to sync v2;
- #1372: --rooms-url needs a host (https:///rooms, https://u@:8443/rooms
  and https://[]/rooms are refused), as does --site-url https://[]/.

Usage: python3 tools/tests/rr3_repoint_test.py
"""
import os as _os, sys as _sys  # noqa: E401  (#1346: skip cleanly without game/)
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from needs_game import need_game  # noqa: E402
need_game("develified-libRealRacing3.so.gz")
import gzip  # noqa: E402
import os  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402
import tempfile  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(HERE, "..")
sys.path.insert(0, TOOLS)
import rr3_repoint as R  # noqa: E402

LIB = os.path.join(HERE, "..", "..", "game", "develified-libRealRacing3.so.gz")
D = tempfile.mkdtemp() + "/"


def tool(name, *args, ok=True):
    r = subprocess.run([sys.executable, os.path.join(TOOLS, name), *args], capture_output=True, text=True)
    assert (r.returncode == 0) == ok, (name, args, r.stdout + r.stderr)
    return r


def read(path):
    return open(path, "rb").read()


# A PRR-style lib: the URL patches at their defaults (PRR's own URLs).
prr = D + "prr.so"
tool("rr3_update_link.py", "patch", LIB, prr)
for name in ("rr3_prr_tile.py", "rr3_community.py", "rr3_prr_login.py", "rr3_omp_leaguecard.py"):
    tool(name, "patch", prr, prr)
develified = gzip.open(LIB).read()

before = dict(line.split(": ", 1) for line in tool("rr3_repoint.py", "check", prr).stdout.splitlines())
assert list(before) == list(R.PARTS)
assert before["cc"] == "develified (Cloudcell)" and before["mp"] == "develified"
assert before["update"] == "https://site.example.org/update (v1)" and before["rooms"].endswith("(v9)")
plain = dict(line.split(": ", 1) for line in tool("rr3_repoint.py", "check", LIB).stdout.splitlines())
assert plain["update"].startswith("develified") and plain["rooms"].startswith("no ROOMS tab")

# Full patch with made-up hosts.
CC, CDN, MP, MP2, SITE = "rr3.example.org", "cdn.example.org", "mp.example.org", "mp2.example.org", \
    "https://rr3.example.org"
out = D + "out.so"
r = tool("rr3_repoint.py", "patch", prr, out, "--cc-host", CC, "--cdn-host", CDN, "--mp-host", MP,
         "--mp-host2", MP2, "--site-url", SITE + "/")
assert "repointed " + ", ".join(R.PARTS) in r.stdout
PADDED = "rr3rr3rr3@cdn.example.org"
assert R.pad_cdn(CDN) == PADDED and len(PADDED) == 25

# The same by hand, tool by tool.
ref = D + "ref.so"
tool("rr3_cc_local.py", "patch", prr, ref, "--parts", "sync,https,cdn,fallback", "--host", CC, "--port", "62002",
     "--cdn-host", PADDED, "--fallback-host", PADDED)
tool("rr3_omp.py", "patch", ref, ref, "--parts", "host", "--mp-host", MP, "--mp-host2", MP2, "--mp-port", "62000")
tool("rr3_update_link.py", "patch", ref, ref, "--url", SITE + "/update")
tool("rr3_prr_tile.py", "patch", ref, ref, "--url", SITE)
tool("rr3_community.py", "patch", ref, ref, "--site-url", SITE)
tool("rr3_prr_login.py", "patch", ref, ref, "--url-base", SITE)
tool("rr3_omp_leaguecard.py", "patch", ref, ref, "--rooms-url", SITE + "/rooms")
assert read(out) == read(ref), "repoint differs from the tools run one by one"

after = dict(line.split(": ", 1) for line in tool("rr3_repoint.py", "check", out).stdout.splitlines())
assert after == {
    "cc": "https://rr3.example.org:62002 (sync v2)",
    "https": "on (every CC port but 80)",
    "cdn": PADDED,
    "fallback": PADDED,
    "mp": "mp.example.org:62000 (second host mp2.example.org)",
    "update": "https://rr3.example.org/update (v1)",
    "tile": "https://rr3.example.org (v1)",
    "community": "https://rr3.example.org (v2)",
    "login": "https://rr3.example.org/prr/login (v5)",
    "rooms": "https://rr3.example.org/rooms (v9)",
}, after
assert "Live and Sandbox syncs go to https://rr3.example.org:62002/" in tool("rr3_cc_local.py", "check", out).stdout
assert "patched, mp.example.org:62000" in tool("rr3_omp.py", "check", out).stdout
assert "login URL https://rr3.example.org/prr/login" in tool("rr3_prr_login.py", "check", out).stdout
assert "https://rr3.example.org/rooms" in tool("rr3_omp_leaguecard.py", "check", out).stdout
# contents() (#1358): PRR's URLs keep their exact strings, custom ones carry url=
import rr3_community as COM, rr3_no_gplay as NG, rr3_omp_leaguecard as LC  # noqa: E401,E402
import rr3_prr_login as LOGIN, rr3_prr_tile as TILE, rr3_update_link as UPD  # noqa: E401,E402
p_, o_ = bytearray(read(prr)), bytearray(read(out))
assert [m.contents(p_) for m in (UPD, TILE, COM, LOGIN)] == ["update-link@v1", "prr-tile@v1", "community@v2",
                                                             "prr-login@v5"]
assert [m.contents(o_) for m in (UPD, TILE, COM, LOGIN)] == [
    "update-link@v1 url=https://rr3.example.org/update", "prr-tile@v1 url=https://rr3.example.org",
    "community@v2 url=https://rr3.example.org", "prr-login@v5 url=https://rr3.example.org"]
assert LC.has_login_rooms(p_) and LC.has_login_rooms(o_) and NG.has_update_link(p_) and NG.has_update_link(o_)
# repointing again (another site) works on a repointed lib; plain http warns about the WebView (#1358)
r = tool("rr3_repoint.py", "patch", out, D + "again.so", "--parts", "update,tile,community,login,rooms",
         "--site-url", "http://b.example.org")
assert r.stderr.count("in-game WebView") == 2 and "the website login" in r.stderr and "the ROOMS tab" in r.stderr
assert "warning" not in tool("rr3_repoint.py", "patch", out, D + "x.so", "--parts", "tile,login,rooms",
                             "--site-url", SITE).stderr
again = dict(line.split(": ", 1) for line in tool("rr3_repoint.py", "check", D + "again.so").stdout.splitlines())
assert again["tile"] == "http://b.example.org (v1)" and again["cc"] == after["cc"]

# --parts: only those parts' bytes change.
one = D + "one.so"
tool("rr3_repoint.py", "patch", prr, one, "--parts", "mp", "--mp-host", MP, "--mp-port", "62001")
p, o = read(prr), read(one)
import rr3_omp as OMP  # noqa: E402
mp_bytes = {e + 16 + i for e, _ in OMP.RELA for i in range(8)} | set(range(OMP.HOST_AT, OMP.HOST_AT + 27)) | \
    set(range(OMP.HOST2_AT, OMP.HOST2_AT + 23)) | {s + i for s, _ in OMP.PORT_SITES for i in range(4)}
assert {i for i in range(len(p)) if p[i] != o[i]} <= mp_bytes
assert OMP.host_state(o) == (MP, None, 62001)
tool("rr3_repoint.py", "patch", prr, D + "gz.so.gz", "--parts", "mp", "--mp-host", MP, "--mp-port", "62001")
assert gzip.decompress(read(D + "gz.so.gz")) == o

# --update-url / --rooms-url, a 25-character CDN host kept, the fallback host on its own.
LONG_SITE = "https://rr3.tail1234.ts.net"                    # 27: too long for SITE/update (34)
tool("rr3_repoint.py", "patch", prr, D + "long.so", "--parts", "update,tile,community,login,rooms",
     "--site-url", LONG_SITE, ok=False)
tool("rr3_repoint.py", "patch", prr, D + "long.so", "--parts", "update,tile,community,login,rooms,cdn,fallback",
     "--site-url", LONG_SITE, "--update-url", "https://u.example.org/update", "--rooms-url",
     "https://r.example.org/rooms/list", "--cdn-host", "assets.cdn-12.example.org",
     "--fallback-host", "fb.example.org")
lng = dict(line.split(": ", 1) for line in tool("rr3_repoint.py", "check", D + "long.so").stdout.splitlines())
assert lng["update"] == "https://u.example.org/update (v1)" and lng["tile"] == LONG_SITE + " (v1)"
assert lng["rooms"] == "https://r.example.org/rooms/list (v9)" and lng["login"] == LONG_SITE + "/prr/login (v5)"
assert lng["cdn"] == "assets.cdn-12.example.org" and lng["fallback"] == "rr3rr3rr3r@fb.example.org"

# Padding.
assert R.pad_cdn("a.io") == "rr3rr3rr3rr3rr3rr3rr@a.io"
assert R.pad_cdn("x" * 23) == "r@" + "x" * 23 and R.pad_cdn("x" * 25) == "x" * 25
for bad in ("x" * 24, "x" * 26, "cdn.example.org:443", "u@cdn.example.org", ""):
    try:
        R.pad_cdn(bad)
        raise AssertionError(bad)
    except ValueError:
        pass

# Validation: nothing written on any error.
no = D + "no.so"
FULL = ["--cc-host", CC, "--cdn-host", CDN, "--mp-host", MP, "--site-url", SITE]
for args, msg in (
        ([], "needs --cc-host"),
        (["--parts", "cc"], "needs --cc-host"),
        (["--parts", "cdn"], "needs --cdn-host"),
        (["--parts", "fallback"], "needs --fallback-host or --cdn-host"),
        (["--parts", "mp"], "needs --mp-host"),
        (["--parts", "tile"], "needs --site-url"),
        (["--parts", "cc,dns", "--cc-host", CC], "unknown part dns"),
        (["--parts", ","], "--parts is empty"),
        (FULL[:1] + ["h" * 24] + FULL[2:], "at most 23"),
        (FULL + ["--cc-port", "70000"], "--cc-port 70000"),
        (FULL + ["--mp-port", "0"], "--mp-port 0"),
        (FULL[:4] + ["--mp-host", "m" * 27] + FULL[6:], "at most 26"),
        (FULL + ["--mp-host2", "m" * 23], "at most 22"),
        (FULL[:5] + ["mp.example.org;rm"] + FULL[6:], "--mp-host"),
        (FULL[:6] + ["--site-url", "https://rr3.example.org/x"], "give a shorter --update-url"),
        (FULL[:6] + ["--site-url", "https://rr3x.example.org/abcd", "--update-url", "https://u.example.org"],
         "--site-url (tile)"),
        (FULL[:6] + ["--site-url", "rr3.example.org"], "http:// or https://"),
        (FULL[:6] + ["--site-url", "https://rr3.example.org/%s", "--parts", "login"], "can't hold '%'"),
        # #1358
        (FULL[:6] + ["--site-url", "https://rr3.example.org/{x}", "--parts", "login"], "can't hold '%', '{'"),
        (FULL[:6] + ["--site-url", "https://"], "has no host"),
        (FULL[:6] + ["--site-url", "http:///"], "has no host"),
        (FULL[:6] + ["--site-url", "https://rr3.example.org/?a=1"], "no ?query or #fragment"),
        (FULL[:6] + ["--site-url", "https://rr3.example.org#top"], "no ?query or #fragment"),
        (FULL[:6] + ["--update-url", "http:///update"], "has no host"),
        # #1366: a port or user@ alone is no host
        (FULL[:6] + ["--update-url", "https://:443/update"], "has no host"),
        (FULL[:6] + ["--site-url", "https://@/"], "has no host"),
        (["--cc-host", "203.0.113.5"] + FULL[2:], "https needs a DNS name"),
        (["--cc-host", "rr3box"] + FULL[2:], "https needs a DNS name"),
        (["--parts", "cc,https", "--cc-host", "203.0.113.5", "--cc-port", "443"], "https needs a DNS name"),
        (FULL + ["--rooms-url", "https://r.example.org/" + "x" * 110], "at most 127 fit"),
        # #1372: the rooms URL needs a host too (rr3_omp_leaguecard.py url_slot -> rr3_url_slot.check_url)
        (FULL + ["--rooms-url", "https:///rooms"], "--rooms-url has no host"),
        (FULL + ["--rooms-url", "https://u@:8443/rooms"], "--rooms-url has no host"),
        (FULL + ["--rooms-url", "https://[]/rooms"], "--rooms-url has no host"),
        (FULL[:6] + ["--site-url", "https://[]/"], "has no host"),
        (FULL[:2] + ["--cdn-host", "c" * 24] + FULL[4:], "can't be padded")):
    r = tool("rr3_repoint.py", "patch", prr, no, *args, ok=False)
    assert msg in r.stderr and not os.path.exists(no), (args, r.stderr)
# a lib without the URL patches: refused per part, nothing written
for part, msg in (("update", "rr3_update_link.py isn't in this lib"), ("tile", "rr3_prr_tile.py isn't"),
                  ("community", "rr3_community.py isn't"), ("login", "rr3_prr_login.py isn't"),
                  ("rooms", "has no ROOMS tab")):
    r = tool("rr3_repoint.py", "patch", LIB, no, "--parts", part, "--site-url", SITE, ok=False)
    assert msg in r.stderr and not os.path.exists(no), (part, r.stderr)
# but the host parts work on the develified lib itself
tool("rr3_repoint.py", "patch", LIB, no, "--parts", "cc,https,cdn,fallback,mp", *FULL)
assert os.path.exists(no)
os.remove(no)

# apk-config
r = tool("rr3_repoint.py", "apk-config", "--cc-host", CC)
assert f"rr3_ca.py server ca/ server/ --host {CC}" in r.stdout
assert f"rr3_cleartext.py make apk-res/ --ca ca-bundle.pem --host {CC}" in r.stdout
assert "--http-host" not in r.stdout
for bad in ("203.0.113.5", "localhost"):
    r = tool("rr3_repoint.py", "apk-config", "--cc-host", bad, ok=False)
    assert "needs a DNS name" in r.stderr
# #1358: plain http to CC (port 80, or no part https): IP allowed, --http-host printed, no server certificate
for extra in (["--cc-port", "80"], ["--parts", "cc,cdn,mp"]):
    for host in ("203.0.113.5", CC):
        r = tool("rr3_repoint.py", "apk-config", "--cc-host", host, *extra)
        assert f"rr3_cleartext.py make apk-res/ --ca ca-bundle.pem --host {host} --http-host {host}" in r.stdout
        assert "rr3_ca.py server" not in r.stdout, r.stdout
assert "unknown part x" in tool("rr3_repoint.py", "apk-config", "--cc-host", CC, "--parts", "x", ok=False).stderr
# ... and patch takes an IP or dotless CC host then
for args in (["--parts", "cc,https", "--cc-port", "80"], ["--parts", "cc"]):
    for host in ("203.0.113.5", "rr3box"):
        tool("rr3_repoint.py", "patch", LIB, no, "--cc-host", host, *args)
        assert os.path.exists(no)
        os.remove(no)
# quotes stay allowed in the URL slots and the login base (only % { } ? # are refused there)
tool("rr3_repoint.py", "patch", prr, no, "--parts", "tile,login", "--site-url", 'https://a.io/"q\'')
assert TILE.url_of(read(no)) == 'https://a.io/"q\'' and LOGIN.base_of(read(no)) == 'https://a.io/"q\''
os.remove(no)

# part cc always writes sync v2: a sync v1 lib is upgraded (#1358, docs/repoint.md)
v1 = D + "sync1.so"
tool("rr3_cc_local.py", "patch", LIB, v1, "--parts", "sync", "--sync-version", "1", "--host", CC, "--port", "62002")
assert "(sync v1)" in tool("rr3_repoint.py", "check", v1).stdout
tool("rr3_repoint.py", "patch", v1, no, "--parts", "cc", "--cc-host", CC)
assert "cc: http://rr3.example.org:62002 (sync v2)" in tool("rr3_repoint.py", "check", no).stdout
os.remove(no)

# no PRR host in the tool
assert "prrhost" not in open(os.path.join(TOOLS, "rr3_repoint.py")).read()
print("all checks passed")
