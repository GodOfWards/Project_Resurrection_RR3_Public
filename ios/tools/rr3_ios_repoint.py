#!/usr/bin/env python3
"""Point a Project Resurrection iOS executable at your own servers, in one
step (the decrypted Payload/RealRacing3.app/RealRacing3 of the 14.0.1 IPA,
thin arm64 Mach-O, with PRR's iOS patches). The iOS twin of
tools/rr3_repoint.py v1.2. Issue #1366 (open source, workstream C3 of
#1343). Guide: docs/repoint.md, section "iOS".

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Version 1.1 (2026-12-02; 1.0 the same day): the CA pin must match the
sync host (#1372). It has no hosts of its own: every host, URL and
CA is an input, and a part whose input is missing must be left out with
--parts. It runs each part through the iOS tool that owns it, in this
process:

  part       tool (part)                               input
  cc         rr3_ios_cc_local.py sync, v2              --cc-host (<=23), --cc-port (default 62002)
  https      rr3_ios_cc_local.py https                 (https on every CC port but 80)
  trust      rr3_ios_cc_trust.py                       --ca (your CA bundle), pinned for --cc-host
                                                       (<=63); needs debug-menu nosales in EXE
  cdn        rr3_ios_cc_local.py cdn                   --cdn-host (<=25; iOS reads it with strlen)
  fallback   rr3_ios_cc_local.py fallback              --fallback-host (default --cdn-host),
                                                       padded to exactly 25 with user@
  mp         rr3_ios_omp.py host                       --mp-host (<=26), --mp-port (default 62000)
  update     rr3_ios_update_link.py --url              --update-url (default SITE/update, <=207)
  tile       rr3_ios_prr_tile.py --url                 --site-url (<=27)
  community  rr3_ios_community.py --site-url           --site-url (<=47)
  login      rr3_ios_prr_login.py --url-base           --site-url (<=65; SITE/prr/login?...)
  rooms      rr3_ios_omp_leaguecard.py --rooms-url     --rooms-url (default SITE/rooms, <=127)

SITE is --site-url without a trailing '/'; it needs a host and takes no
?query or #fragment (the paths are added after it). The same SITE fits
Android's tools only up to 27 characters (tile, community): use one SITE
for both if you build both. Plain http:// is allowed, with a warning for
the login and the ROOMS tab (they open in the in-game browser; https is
recommended). The URL parts keep the version EXE has and change only its
URL; a file without that patch is refused for the part: leave it out with
--parts. Everything is checked before anything is written; on any error
OUT is not written.

https needs a DNS name: rr3_ca.py puts no IP address in certificates, so
with part https or trust `patch` refuses an IPv4 address or a name without
a dot for --cc-host, unless --cc-port is 80 (plain http there; the 14.0.1
IPA allows plain http, NSAllowsArbitraryLoads). Part cc always writes
sync v2.

The CA pin must match the sync host (v1.1, #1372): when the result syncs
over https (part https in EXE or in the run, CC port not 80) and the run
has part cc, trust or https, the host trust pins (--cc-host with part
trust, else EXE's own) must be the host CC syncs to (--cc-host with part
cc, else EXE's own). Otherwise the run is refused: iOS would not trust
your CA for that host and every sync would fail. So on a file already
pinned, repoint cc and trust together. --cc-host with part https but
neither cc nor trust is refused (it would be ignored).

After patching: put the executable back in the IPA and re-sign it (this
tool signs nothing; docs/repoint.md "iOS").

Usage:
  rr3_ios_repoint.py patch EXE OUT [--parts LIST] [inputs]
  rr3_ios_repoint.py check EXE
EXE may be gzipped; OUT is written uncompressed (or gzipped if it ends in .gz).
"""
import argparse
import gzip
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.append(os.path.join(HERE, "..", "..", "tools"))
import rr3_ios_common as c  # noqa: E402
import rr3_ios_cc_local as cc  # noqa: E402
import rr3_ios_cc_trust as trust  # noqa: E402
import rr3_ios_community as community  # noqa: E402
import rr3_ios_omp as omp  # noqa: E402
import rr3_ios_omp_leaguecard as leaguecard  # noqa: E402
import rr3_ios_prr_login as login  # noqa: E402
import rr3_ios_prr_tile as tile  # noqa: E402
import rr3_ios_update_link as update  # noqa: E402
import rr3_url_slot as U  # noqa: E402  (tools/: the URL checks shared with Android)

VERSION = "1.1"                            # 1.1 (#1372): the CA pin must match the sync host
CC_PORT, MP_PORT = 62002, 62000            # #1343 decision 7
PARTS = ("cc", "https", "trust", "cdn", "fallback", "mp", "update", "tile", "community", "login", "rooms")
CC_HOST_MAX, MP_HOST_MAX, CDN_MAX = cc.FMT.maxlen, omp.HOST.maxlen, cc.CDN.maxlen    # 23, 26, 25
FALLBACK_LEN = cc.FALLBACK.maxlen          # 25, exactly
HOST_RE = r"[A-Za-z0-9.-]+"
IPV4_RE = r"[0-9]+(\.[0-9]+){3}"


class Refused(Exception):
    """An input or the file can't take a part (nothing is written)."""


def guard(fn, *a, **kw):
    """fn(*a, **kw), with the iOS tools' SystemExit (and ValueError) as Refused."""
    try:
        return fn(*a, **kw)
    except (SystemExit, ValueError) as e:
        raise Refused(str(e))


def check_host(host, opt, most):
    if not re.fullmatch(HOST_RE, host or ""):
        raise Refused(f"{opt} {host!r}: a host name or IPv4 address (letters, digits, '.', '-')")
    if len(host) > most:
        raise Refused(f"{opt} {host!r} is {len(host)} characters: at most {most}")
    return host


def pad_fallback(host, opt):
    """host padded to exactly 25 characters with a user name in front."""
    if not re.fullmatch(HOST_RE, host or ""):
        raise Refused(f"{opt} {host!r}: a host name (letters, digits, '.', '-'; no port, no user)")
    n = len(host)
    if n == FALLBACK_LEN:
        return host
    if n > FALLBACK_LEN or n == FALLBACK_LEN - 1:
        raise Refused(f"{opt} {host!r} is {n} characters: the fallback takes exactly {FALLBACK_LEN}, and a "
                      f"host of {FALLBACK_LEN - 1} or more than {FALLBACK_LEN} can't be padded "
                      "(user@host needs 2 more)")
    return ("rr3" * FALLBACK_LEN)[:FALLBACK_LEN - 1 - n] + "@" + host


def https_host(host, port, parts, opt="--cc-host"):
    if ("https" in parts or "trust" in parts) and port != 80 and (re.fullmatch(IPV4_RE, host) or "." not in host):
        raise Refused(f"{opt} {host!r}: https needs a DNS name (rr3_ca.py puts no IP address in "
                      "certificates); give the name the phones resolve, or leave https and trust out with "
                      "--parts (or use --cc-port 80) for plain http")
    return host


def site_of(url, opt="--site-url"):
    """url without its trailing '/'s, after checking it has a host and no
    ?query or #fragment."""
    if url is None:
        return None
    if "://" in url and not U.host_of(url):
        raise Refused(f"{opt} {url!r} has no host: give the whole address, e.g. https://rr3.example.org")
    if "?" in url or "#" in url:
        raise Refused(f"{opt} {url!r}: no ?query or #fragment (the tool adds paths after it)")
    return url.rstrip("/")


def parts_of(text):
    parts = [x for x in text.split(",") if x]
    for p in parts:
        if p not in PARTS:
            raise Refused(f"unknown part {p}: choose from {', '.join(PARTS)}")
    if not parts:
        raise Refused("--parts is empty")
    return parts


def check_port(port, opt):
    if not 1 <= port <= 0xFFFF:
        raise Refused(f"{opt} {port}: 1 to 65535")
    return port


def plan(a):
    """{part: input} for the chosen parts, every input checked (Refused)."""
    parts = parts_of(a.parts)

    def need(opt, value, part):
        if value is None:
            raise Refused(f"part {part} needs {opt} (or leave the part out with --parts)")
        return value

    site = site_of(a.site_url)
    if "https" in parts and a.cc_host is not None and not {"cc", "trust"} & set(parts):
        raise Refused("--cc-host is used by parts cc and trust only; part https alone checks the file's own CC "
                      "and pinned hosts: add cc and trust, or drop --cc-host")
    out = {}
    if "cc" in parts or "trust" in parts:
        host = check_host(need("--cc-host", a.cc_host, "cc" if "cc" in parts else "trust"), "--cc-host",
                          CC_HOST_MAX if "cc" in parts else trust.HOST_MAX)
        https_host(host, a.cc_port, parts)
        if "cc" in parts:
            out["cc"] = (host, check_port(a.cc_port, "--cc-port"))
    if "https" in parts:
        out["https"] = True
    if "trust" in parts:
        out["trust"] = (a.cc_host, guard(trust.ca_fingerprints, need("--ca", a.ca, "trust")))
    if "cdn" in parts:
        out["cdn"] = check_host(need("--cdn-host", a.cdn_host, "cdn"), "--cdn-host", CDN_MAX)
    if "fallback" in parts:
        fb = a.fallback_host or need("--fallback-host or --cdn-host", a.cdn_host, "fallback")
        out["fallback"] = pad_fallback(fb, "--fallback-host" if a.fallback_host else "--cdn-host")
    if "mp" in parts:
        out["mp"] = (check_host(need("--mp-host", a.mp_host, "mp"), "--mp-host", MP_HOST_MAX),
                     check_port(a.mp_port, "--mp-port"))
    if "update" in parts:
        url = a.update_url or need("--site-url or --update-url", site, "update") + "/update"
        guard(update.check_url, url)
        out["update"] = url
    if "tile" in parts:
        out["tile"] = need("--site-url", site, "tile")
        guard(tile.check_url, out["tile"])
    if "community" in parts:
        out["community"] = need("--site-url", site, "community")
        guard(community.check_url, out["community"])
    if "login" in parts:
        out["login"] = need("--site-url", site, "login")
        guard(login.check_base, out["login"])
    if "rooms" in parts:
        url = a.rooms_url or need("--site-url or --rooms-url", site, "rooms") + "/rooms"
        guard(leaguecard.url_slot, url)
        out["rooms"] = url
    return out


def version(det, default=1):
    """The revision in a `check` detail ('@v4 url=..' -> 4; none -> default)."""
    m = re.match(r"@v(\d+)", det or "")
    return int(m.group(1)) if m else default


def patched(tool, part, d, what):
    """The (state, detail) of a URL part that must already be in the file."""
    st, det = tool.PARTS[part].state(d)
    if st == "original":
        raise Refused(f"part {what}: {tool.__name__}.py isn't in this file (leave the part out with --parts)")
    if st != "patched":
        raise Refused(f"part {what}: unexpected bytes at {tool.__name__}.py's sites")
    return det


def apply(d, todo):
    """Write each planned part into d (a copy: the caller saves it only when
    this returns). Refused when the file can't take a part."""
    if not c.is_target(d):
        raise Refused("not a thin arm64 Mach-O (give the decrypted RealRacing3 executable)")
    check_pin(d, todo)
    run = []
    if "cc" in todo:
        host, port = todo["cc"]
        run.append((cc, ["sync"], argparse.Namespace(host=host, port=port, sync_version=cc.SYNC_LATEST)))
    if "https" in todo:
        run.append((cc, ["https"], argparse.Namespace()))
    if "trust" in todo:
        run.append((trust, ["cc-trust"], None))
    if "cdn" in todo:
        run.append((cc, ["cdn"], argparse.Namespace(cdn_host=todo["cdn"])))
    if "fallback" in todo:
        run.append((cc, ["fallback"], argparse.Namespace(fallback_host=todo["fallback"])))
    if "mp" in todo:
        host, port = todo["mp"]
        run.append((omp, ["host"], argparse.Namespace(mp_host=host, mp_port=port)))
    if "update" in todo:
        patched(update, "update-link", d, "update")
        run.append((update, ["update-link"], argparse.Namespace(url=todo["update"])))
    if "tile" in todo:
        patched(tile, "prr-tile", d, "tile")
        run.append((tile, ["prr-tile"], argparse.Namespace(url=todo["tile"])))
    if "community" in todo:
        v = version(patched(community, "community", d, "community"))
        run.append((community, ["community"], argparse.Namespace(community_version=v, site_url=todo["community"])))
    if "login" in todo:
        v = version(patched(login, "prr-login", d, "login"))
        run.append((login, ["prr-login"], argparse.Namespace(login_version=v, url_base=todo["login"])))
    if "rooms" in todo:
        v = version(patched(leaguecard, "omp-leaguecard", d, "rooms"))
        if v < 7:
            raise Refused(f"part rooms: rr3_ios_omp_leaguecard.py v{v} has no ROOMS tab (v7 has)")
        run.append((leaguecard, ["omp-leaguecard"], argparse.Namespace(version=v, rooms_url=todo["rooms"])))
    for tool, parts, ns in run:
        if tool is trust:
            host, fps = todo["trust"]
            write_trust(d, host, fps)
        else:
            guard(c.patch, tool, d, parts, ns)


def sync_of(d):
    """(host, port) the file syncs to, or (None, None) when part sync isn't in it."""
    st, det = cc.PARTS["sync"].state(d)
    if st != "patched":
        return None, None
    host, port = det.split("=", 1)[-1].rsplit(":", 1)
    return host, int(port)


def check_pin(d, todo):
    """Refused when the result syncs over https (part https in the file or in
    this run, CC port not 80) and a run with cc, trust or https leaves the CA
    pinned for another host than the one CC syncs to: every sync would fail
    TLS (#1372). The sync host is --cc-host when part cc runs, else the
    file's own; the pinned host is --cc-host when part trust runs, else the
    file's own."""
    if not {"cc", "trust", "https"} & set(todo):
        return
    host, port = todo["cc"] if "cc" in todo else sync_of(d)
    https = "https" in todo or cc.PARTS["https"].state(d)[0] == "patched"
    if not https or port == 80:
        return
    if "trust" in todo:
        pinned = todo["trust"][0]
    else:
        st, det = trust.PARTS["cc-trust"].state(d)
        pinned = det.split(",")[0] if st == "patched" else None
    if host is None:
        raise Refused("CC would sync over https, but this file's CC host isn't repointed (rr3_ios_cc_local.py "
                      "part sync): add part cc and --cc-host")
    if pinned is None:
        raise Refused(f"CC would sync to {host} over https, but no CA is pinned for it: iOS wouldn't trust your "
                      "CA and every sync would fail (add part trust and --ca, or leave https out)")
    if pinned != host:
        raise Refused(f"CC would sync to {host} over https, but the CA is pinned for {pinned}: every sync would "
                      f"fail TLS (run parts cc and trust together with one --cc-host, or pin {host})")


def write_trust(d, host, fps):
    """rr3_ios_cc_trust.py's patch with fingerprints already read from --ca."""
    st, _ = trust.PARTS["cc-trust"].state(d)
    if st not in ("original", "patched"):
        raise Refused("part trust: unexpected bytes at rr3_ios_cc_trust.py's sites")
    if not trust.nosales(d):
        raise Refused("part trust: rr3_ios_cc_trust.py needs rr3_ios_debug_menu.py part nosales in this file "
                      "(its code goes in SetupSaleCheats, dead only then)")
    c.put(d, trust.CAVE, trust.CODE + guard(trust.data_image, host, fps))
    c.put(d, trust.SITE, trust.HOOK)


def report(d):
    """[(part, text)] for check: each part's host or URL as the file has it."""
    def show(tool, part, fmt):
        st, det = tool.PARTS[part].state(d)
        if st == "original":
            return f"not patched ({tool.__name__}.py)"
        return fmt(det) if st == "patched" else "unrecognised"

    def sync(det):
        host = det.split("=", 1)[1] if det.startswith("@v2=") else det
        return f"{host} (sync {'v2' if det.startswith('@v2=') else 'v1'})"

    def url(get):
        return lambda det: f"{get()} (v{version(det)})"
    return [
        ("cc", show(cc, "sync", sync)),
        ("https", show(cc, "https", lambda _: "on (every CC port but 80)")),
        ("trust", show(trust, "cc-trust", lambda det: det)),
        ("cdn", show(cc, "cdn", lambda det: det)),
        ("fallback", show(cc, "fallback", lambda det: det)),
        ("mp", show(omp, "host", lambda det: det)),
        ("update", show(update, "update-link", url(lambda: update.Link()._url(d)))),
        ("tile", show(tile, "prr-tile", url(lambda: tile.url_of(d)))),
        ("community", show(community, "community", url(lambda: community.web_url(d)))),
        ("login", show(login, "prr-login", url(lambda: f"{login.base_of(d)}/prr/login"))),
        ("rooms", show(leaguecard, "omp-leaguecard",
                       lambda det: f"{leaguecard.url_of(d)} (v7)" if version(det) >= 7
                       else f"no ROOMS tab (v{version(det)})")),
    ]


def warnings(todo):
    """Warnings (str) for planned URLs that open in the in-game browser over http."""
    out = []
    for part, where, url in (("login", "the website login", (todo.get("login") or "") + "/prr/login"),
                             ("rooms", "the ROOMS tab", todo.get("rooms") or "")):
        if part in todo and url.startswith("http://"):
            out.append(f"warning: {where} opens {url} in the in-game browser; plain http there is not "
                       "tested on iOS (the IPA allows it, NSAllowsArbitraryLoads): use https (docs/repoint.md)")
    return out


def load(path):
    data = open(path, "rb").read()
    return bytearray(gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check").add_argument("exe")
    p = sub.add_parser("patch")
    p.add_argument("exe")
    p.add_argument("out")
    p.add_argument("--parts", default=",".join(PARTS), help="comma-separated: " + ", ".join(PARTS) + " (default all)")
    p.add_argument("--cc-host", help=f"parts cc, trust: CC's host name (at most {CC_HOST_MAX} characters)")
    p.add_argument("--cc-port", type=int, default=CC_PORT, help=f"part cc: CC's port (default {CC_PORT})")
    p.add_argument("--ca", help="part trust: your CA bundle (PEM, from tools/rr3_ca.py bundle)")
    p.add_argument("--cdn-host", help=f"parts cdn and fallback: asset host (at most {CDN_MAX} characters)")
    p.add_argument("--fallback-host", help=f"part fallback: asset fallback host (default --cdn-host), "
                                           f"padded to {FALLBACK_LEN} with user@")
    p.add_argument("--mp-host", help=f"part mp: MP master server (at most {MP_HOST_MAX} characters)")
    p.add_argument("--mp-port", type=int, default=MP_PORT, help=f"part mp: master server UDP port (default {MP_PORT})")
    p.add_argument("--site-url", help="parts update, tile, community, login, rooms: your site, e.g. https://rr3.example.org")
    p.add_argument("--update-url", help=f"part update: the page (default SITE/update; at most {update.MAX_URL} characters)")
    p.add_argument("--rooms-url", help="part rooms: the ROOMS tab's page (default SITE/rooms)")
    a = ap.parse_args(argv)

    try:
        if a.cmd == "check":
            d = load(a.exe)
            if not c.is_target(d):
                raise Refused("not a thin arm64 Mach-O (give the decrypted RealRacing3 executable)")
            for part, text in report(d):
                print(f"{part}: {text}")
            return 0
        todo = plan(a)
        d = load(a.exe)
        apply(d, todo)
    except (Refused, OSError) as e:
        sys.exit(str(e))
    open(a.out, "wb").write(gzip.compress(bytes(d)) if a.out.endswith(".gz") else bytes(d))
    print(f"{a.out}: repointed {', '.join(todo)}")
    for w in warnings(todo):
        print(w, file=sys.stderr)
    for part, text in report(d):
        if part in todo:
            print(f"  {part}: {text}")
    print("Put it back in the IPA and re-sign it before installing (docs/repoint.md, iOS).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
