#!/usr/bin/env python3
"""Test for ios/tools/rr3_ios_repoint.py v1.1 (issues #1366, #1372), on a synthetic
Mach-O shaped like a PRR iOS build (every iOS tool's sites, the URL tools
and cc-trust patched with their defaults), with made-up example.org hosts:
- a full `patch` (every part): each tool reads the new host, port, CA or
  URL back; `check` lists them; no other tool's entry changes; the
  fallback host is padded to 25 with user@; the versions in the file are
  kept (community v1, login v3, ...); a gzipped EXE and OUT work;
- `--parts`: only the named parts change; https without trust is refused
  unless the file pins --cc-host already;
- the CA pin must match the sync host (#1372): cc alone to a new host on a
  file with https + trust, trust alone for another host than the file
  syncs to, and https on a file pinned for another host are refused;
  --cc-host with https alone is refused (it would be ignored); cc and
  trust together, or anything on port 80, pass;
- refusals, OUT never written: missing inputs, hosts over their limits,
  an IP or dotless --cc-host with https/trust, a 24-character fallback,
  bad --site-url (no host, ?query, too long for the tile), a file without
  a URL patch, rooms on omp-leaguecard v6, trust without debug-menu nosales,
  a file that isn't a thin arm64 Mach-O;
- warnings for plain-http login and ROOMS URLs;
- the tool holds no PRR host;
- with game/ios/RealRacing3-i09-alpha.gz (skipped without it): `check`
  reads it, and repointing the parts it has changes only their bytes.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Run: python3 ios/tools/tests/rr3_ios_repoint_test.py
"""
import argparse
import contextlib
import gzip
import io
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "mods"))
import ios_test_util as u  # noqa: E402
import rr3_ios_build as B  # noqa: E402
import rr3_ios_repoint as R  # noqa: E402

c = u.c
REPO = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
I09 = os.path.join(REPO, "game", "ios", "RealRacing3-i09-alpha.gz")
SITE = "https://rr3.example.org"
INPUTS = ["--cc-host", "cc.example.org", "--cdn-host", "cdn.example.org", "--mp-host", "mp.example.org",
          "--site-url", SITE + "/"]


def tool_args(t, argv):
    ap = argparse.ArgumentParser()
    if hasattr(t, "add_args"):
        t.add_args(ap)
    return ap.parse_args(argv)


def prr_like(community_version=2, login_version=4, leaguecard_version=7, nosales=True, trust=True, https=True,
             trust_host="old.example.net"):
    """A synthetic file with PRR's iOS patches (placeholder hosts) for every repoint part."""
    d = c.fake(B.TOOLS)
    dm = B.rr3_ios_debug_menu
    c.patch(dm, d, ["menu", "nosales"] if nosales else ["menu"], tool_args(dm, []))
    cc = R.cc
    c.patch(cc, d, ["sync", "cdn", "fallback"] + (["https"] if https else []), tool_args(cc, [
        "--host", "old.example.net", "--port", "62002", "--cdn-host", "oldcdn.example.net",
        "--fallback-host", "0123456789.oldcdn.example"]))
    c.patch(R.omp, d, ["nosocial", "host"], tool_args(R.omp, ["--mp-host", "oldmp.example.net", "--mp-port", "62000"]))
    if trust:
        c.patch(R.trust, d, ["cc-trust"], tool_args(R.trust, ["--ca", u.ca_bundle(), "--host", trust_host]))
    c.patch(R.update, d, ["update-link"], tool_args(R.update, []))
    c.patch(R.tile, d, ["prr-tile"], tool_args(R.tile, []))
    c.patch(R.community, d, ["community"], tool_args(R.community, ["--community-version", str(community_version)]))
    c.patch(R.login, d, ["prr-login"], tool_args(R.login, ["--login-version", str(login_version)]))
    c.patch(R.leaguecard, d, ["omp-leaguecard"], tool_args(R.leaguecard, ["--version", str(leaguecard_version)]))
    return d


def entries(d):
    return {t.NAME: c.contents(t, d) for t in B.TOOLS}


def run(argv, exe=None, gz=False):
    """main() on exe (bytes) -> (exit code or message, stdout, stderr, OUT bytes or None)."""
    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, "in.gz" if gz else "in")
        out = os.path.join(tmp, "out.gz" if gz else "out")
        if exe is not None:
            open(src, "wb").write(gzip.compress(bytes(exe)) if gz else bytes(exe))
        argv = [argv[0], src] + ([out] if argv[0] == "patch" else []) + argv[1:]
        so, se = io.StringIO(), io.StringIO()
        try:
            with contextlib.redirect_stdout(so), contextlib.redirect_stderr(se):
                code = R.main(argv)
        except SystemExit as e:
            code = e.code
        data = open(out, "rb").read() if os.path.exists(out) else None
        if data is not None and gz:
            data = gzip.decompress(data)
        return code, so.getvalue(), se.getvalue(), data


def full_patch():
    d = prr_like()
    before = entries(d)
    code, out, err, new = run(["patch", "--ca", u.ca_bundle()] + INPUTS, d, gz=True)
    assert code == 0 and new is not None, (code, out, err)
    new = bytearray(new)
    e = entries(new)
    fp8 = before["cc-trust"].split(",")[1]                 # the same test CA: the same fingerprint
    want = {
        "cc-local": "cc-local=sync@v2=cc.example.org:62002+cdn=cdn.example.org+fallback=rr3rr3rr3@cdn.example.org"
                    "+https",
        "omp": "omp=nosocial+host=mp.example.org:62000",
        "cc-trust": f"cc-trust=cc.example.org,{fp8}",
        "update-link": f"update-link@v1 url={SITE}/update",
        "prr-tile": f"prr-tile@v1 url={SITE}",
        "community": f"community@v2 url={SITE}",
        "prr-login": f"prr-login@v4 url={SITE}",
        "omp-leaguecard": "omp-leaguecard@v7",
    }
    for name, entry in want.items():
        assert e[name] == entry, (name, e[name])
    assert {k: v for k, v in e.items() if k not in want} == {k: v for k, v in before.items() if k not in want}
    assert R.leaguecard.url_of(new) == SITE + "/rooms"
    assert len("rr3rr3rr3@cdn.example.org") == 25
    code, out, _, _ = run(["check"], new)
    assert code == 0 and out.splitlines() == [
        "cc: cc.example.org:62002 (sync v2)", "https: on (every CC port but 80)",
        f"trust: cc.example.org,{fp8}", "cdn: cdn.example.org", "fallback: rr3rr3rr3@cdn.example.org",
        "mp: mp.example.org:62000", f"update: {SITE}/update (v1)", f"tile: {SITE} (v1)",
        f"community: {SITE} (v2)", f"login: {SITE}/prr/login (v4)", f"rooms: {SITE}/rooms (v7)"], out
    # again over itself, and back: other options
    code, out, err, again = run(["patch", "--ca", u.ca_bundle(), "--cc-port", "8443", "--mp-port", "9000",
                                 "--update-url", "https://dl.example.org/ios", "--rooms-url", "https://r.example.org/x"]
                                + INPUTS, new)
    assert code == 0, (code, err)
    e = entries(bytearray(again))
    assert e["cc-local"].startswith("cc-local=sync@v2=cc.example.org:8443+") and e["omp"].endswith(":9000")
    assert e["update-link"] == "update-link@v1 url=https://dl.example.org/ios"
    assert R.leaguecard.url_of(bytearray(again)) == "https://r.example.org/x"
    print("  full patch: every part read back, fallback padded, other tools untouched, gz in/out, check lists all")


def versions_kept():
    d = prr_like(community_version=1, login_version=3)
    code, _, err, new = run(["patch", "--parts", "community,login", "--site-url", SITE], d)
    assert code == 0, err
    e = entries(bytearray(new))
    assert e["community"] == f"community url={SITE}" and e["prr-login"] == f"prr-login@v3 url={SITE}", e
    print("  versions kept: community v1, login v3")


def parts_only():
    d = prr_like()
    before = entries(d)
    code, _, err, new = run(["patch", "--parts", "mp,tile", "--mp-host", "mp.example.org", "--site-url", SITE], d)
    assert code == 0, err
    e = entries(bytearray(new))
    changed = {k for k in e if e[k] != before[k]}
    assert changed == {"omp", "prr-tile"}, changed
    # https without trust: refused unless the file pins --cc-host already
    code, *_, new = run(["patch", "--parts", "cc,https", "--cc-host", "cc.example.org"], d)
    assert new is None and "trust" in str(code), code
    code, _, err, new = run(["patch", "--parts", "cc,https", "--cc-host", "old.example.net"], d)
    assert code == 0 and new is not None, err
    code, _, err, new = run(["patch", "--parts", "https"], d)               # the file's own CC host is pinned
    assert code == 0 and new is not None, err
    # plain http CC on port 80: no DNS name needed without https/trust
    code, _, err, new = run(["patch", "--parts", "cc", "--cc-host", "10.0.0.2", "--cc-port", "80"], d)
    assert code == 0 and entries(bytearray(new))["cc-local"].startswith("cc-local=sync@v2=10.0.0.2:80+"), err
    print("  --parts: only the named parts change; https needs trust for the same host")


def pin_matches_sync():
    """#1372: the host trust pins must be the host CC syncs to over https."""
    code, _, err, done = run(["patch", "--ca", u.ca_bundle()] + INPUTS, prr_like())   # https + trust: cc.example.org
    assert code == 0, err
    done = bytearray(done)

    def refused(argv, exe, text):
        code, _, _, new = run(["patch"] + argv, exe)
        assert new is None and text in str(code), (argv, code)

    # cc alone to a new host: the pin would stay on the old one
    refused(["--parts", "cc", "--cc-host", "new.example.org"], done, "pinned for cc.example.org")
    # trust alone for another host than the file syncs to
    refused(["--parts", "trust", "--cc-host", "other.example.net", "--ca", u.ca_bundle()], done,
            "pinned for other.example.net")
    # a file pinned for another host (no https yet): https alone is refused
    wrong = prr_like(https=False, trust_host="other.example.net")
    refused(["--parts", "https"], wrong, "pinned for other.example.net")
    # --cc-host with https but neither cc nor trust would be ignored
    refused(["--parts", "https", "--cc-host", "old.example.net"], wrong, "--cc-host is used by parts cc and trust")
    # https on a file without a repointed CC
    bare = prr_like(https=False, trust=False)
    R.cc.PARTS["sync"].plant(bare)
    refused(["--parts", "https"], bare, "isn't repointed")
    # what passes: cc and trust together; trust alone for the file's own host; the same pin; port 80
    for argv, exe in ((["--parts", "cc,trust", "--cc-host", "new.example.org", "--ca", u.ca_bundle()], done),
                      (["--parts", "trust", "--cc-host", "old.example.net", "--ca", u.ca_bundle()], wrong),
                      (["--parts", "cc", "--cc-host", "cc.example.org"], done),
                      (["--parts", "cc", "--cc-host", "new.example.org", "--cc-port", "80"], done)):
        code, _, err, new = run(["patch"] + argv, exe)
        assert code == 0 and new is not None, (argv, err)
    e = entries(bytearray(run(["patch", "--parts", "cc,trust", "--cc-host", "new.example.org", "--ca",
                               u.ca_bundle()], done)[3]))
    assert e["cc-local"].startswith("cc-local=sync@v2=new.example.org:62002+") and \
        e["cc-trust"].startswith("cc-trust=new.example.org,"), e
    print("  CA pin matches the sync host: cc alone, trust alone, https on a wrong pin refused; "
          "--cc-host with https alone refused")


def refusals():
    d = prr_like()
    full = ["--ca", u.ca_bundle()] + INPUTS

    def refused(argv, why, exe=d, text=None):
        code, _, _, new = run(["patch"] + argv, exe)
        assert new is None and code not in (0, None), (why, code)
        assert text is None or text in str(code), (why, code)

    without = lambda opt: [x for i, x in enumerate(full) if x != opt and (i == 0 or full[i - 1] != opt)]  # noqa: E731
    refused(without("--cc-host"), "no --cc-host", text="--cc-host")
    refused(without("--ca"), "no --ca", text="--ca")
    refused(without("--cdn-host"), "no --cdn-host", text="--cdn-host")
    refused(without("--mp-host"), "no --mp-host", text="--mp-host")
    refused(without("--site-url"), "no --site-url", text="--site-url")
    refused(full + ["--cc-host", "c" * 20 + ".org"], "cc host 24", text="at most 23")
    refused(full + ["--mp-host", "m" * 23 + ".org"], "mp host 27", text="at most 26")
    refused(full + ["--cdn-host", "c" * 22 + ".org"], "cdn 26")
    refused(full + ["--fallback-host", "f" * 20 + ".org"], "fallback 24", text="padded")
    refused(full + ["--cc-host", "10.0.0.2"], "IP with https", text="DNS name")
    refused(full + ["--cc-host", "rr3box"], "dotless with https", text="DNS name")
    refused(full + ["--site-url", "https://"], "no host", text="no host")
    refused(full + ["--site-url", SITE + "/?x=1"], "query", text="?query")
    refused(full + ["--site-url", "https://:443"], "port alone", text="no host")      # #1366
    refused(full + ["--site-url", "https://@/"], "user@ alone", text="no host")
    refused(full + ["--update-url", "https://u@:8443/u"], "user and port alone", text="no host")
    refused(full + ["--site-url", "https://[]/"], "empty brackets", text="no host")              # #1372
    refused(full + ["--rooms-url", "https://[]/rooms"], "rooms: empty brackets", text="no host")
    for ok in ("https://rr3.example.org:8443/x", "https://u@rr3.example.org/x", "http://10.0.0.2:80",
               "https://[::1]:8443/x"):
        assert R.U.check_url(ok, 127) == ok.encode(), ok
    refused(full + ["--site-url", "https://rr3.example.org/abcd"], "28 for the tile", text="27")
    refused(full + ["--site-url", "ftp://rr3.example.org"], "ftp")
    refused(full + ["--cc-port", "70000"], "port")
    refused(full + ["--parts", "cc,nope"], "unknown part", text="unknown part")
    bare = c.fake(B.TOOLS)
    refused(["--parts", "tile", "--site-url", SITE], "no prr-tile", bare, "isn't in this file")
    refused(["--parts", "rooms", "--site-url", SITE], "leaguecard v6", prr_like(leaguecard_version=6), "ROOMS")
    refused(["--parts", "cc,trust", "--cc-host", "cc.example.org", "--ca", u.ca_bundle()], "no nosales",
            prr_like(nosales=False, trust=False), "nosales")
    refused(["--parts", "mp", "--mp-host", "mp.example.org"], "not Mach-O", bytearray(64), "Mach-O")
    code, *_ = run(["check"], bytearray(64))
    assert "Mach-O" in str(code)
    print("  refusals: missing inputs, limits, IP/dotless https host, bad site URLs, missing patches, "
          "no nosales, not Mach-O; OUT never written")


def http_warnings():
    d = prr_like()
    code, _, err, new = run(["patch", "--parts", "login,rooms,tile", "--site-url", "http://rr3.example.org"], d)
    assert code == 0 and new is not None
    assert err.count("warning:") == 2 and "website login" in err and "ROOMS tab" in err, err
    code, _, err, _ = run(["patch", "--parts", "login,rooms", "--site-url", SITE], d)
    assert code == 0 and "warning" not in err
    print("  warnings for plain-http login and ROOMS")


def no_prr_host():
    src = open(R.__file__).read()
    for host in ("prrhost", "cloudcell.com", "akamaized"):
        assert host not in src.split('"""', 2)[2], host
    print("  no PRR host in the tool")


def real_file():
    if not os.path.exists(I09):
        print(f"  skipped: {os.path.relpath(I09, REPO)} not here (game files are private)")
        return
    d = R.load(I09)
    rep = dict(R.report(d))
    have = [p for p in R.PARTS if not rep[p].startswith("not patched") and p not in ("https", "trust")]
    argv = ["patch", "--parts", ",".join(have)] + INPUTS
    code, _, err, new = run(argv, d)
    assert code == 0, err
    new = bytearray(new)
    after = dict(R.report(new))
    for p in R.PARTS:
        assert (after[p] != rep[p]) == (p in have), (p, rep[p], after[p])
    spans = []
    for t in (R.cc, R.omp, R.update, R.tile, R.community, R.login, R.leaguecard):
        for part in t.PARTS.values():
            for a, o, _ in getattr(part, "sites", []):
                spans.append((c.off(a), c.off(a) + len(o)))
    for sp in (R.cc.FMT, R.cc.SANDBOX, R.cc.CDN, R.cc.FALLBACK, R.omp.HOST):
        spans.append((c.off(sp.addr), c.off(sp.end())))
    spans += [(c.off(a), c.off(a) + 4) for a in R.cc.PORT_SITES + [R.cc.TIME_AT]]
    spans += [(c.off(a), c.off(a) + 4) for a, _ in R.omp.PORT_SITES]
    spans.append((c.off(R.omp.TABLE), c.off(R.omp.TABLE) + 96))
    changed = [i for i in range(len(d)) if d[i] != new[i]]
    assert changed and all(any(lo <= i < hi for lo, hi in spans) for i in changed)
    print(f"  {os.path.basename(I09)}: repointed {', '.join(have)}; only their sites changed")


def main():
    full_patch()
    versions_kept()
    parts_only()
    pin_matches_sync()
    refusals()
    http_warnings()
    no_prr_host()
    real_file()
    print("rr3_ios_repoint_test: OK")


if __name__ == "__main__":
    main()
