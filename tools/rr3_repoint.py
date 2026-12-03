#!/usr/bin/env python3
"""Point a Project Resurrection lib at your own servers, in one step
(libRealRacing3.so v14.0.1, arm64, a PRR build of the develified lib).
Issue #1354 (open source, workstream C1 of #1343). Guide: docs/repoint.md.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

It has no hosts of its own: every host and URL is an input, and a part
whose input is missing must be left out with --parts. It runs each part
through the patch tool that owns it, in this process:

  part       tool (function)                      input
  cc         rr3_cc_local.py part sync, v2        --cc-host (<=23), --cc-port (default 62002)
  https      rr3_cc_local.py part https           (https on every CC port but 80)
  cdn        rr3_cc_local.py part cdn             --cdn-host (padded to 25 with user@)
  fallback   rr3_cc_local.py part fallback        --fallback-host (default --cdn-host, padded)
  mp         rr3_omp.py part host                 --mp-host (<=26), --mp-port (default 62000),
                                                  --mp-host2 (<=22, optional)
  update     rr3_update_link.py --url             --update-url (default SITE/update, <=31)
  tile       rr3_prr_tile.py --url                --site-url (<=27)
  community  rr3_community.py --site-url          --site-url (<=27)
  login      rr3_prr_login.py --url-base          --site-url (<=30; SITE/prr/login?...)
  rooms      rr3_omp_leaguecard.py --rooms-url    --rooms-url (default SITE/rooms, <=127)

SITE is --site-url without a trailing '/'; it needs a host and takes no
?query or #fragment (the paths are added after it). Every URL needs a
host (v1.2, #1372: the rooms URL too; https://[]/ has none). Plain http:// is
allowed, with a warning for the login and the ROOMS tab: they open in
the in-game WebView, which the APK's network config v2 most likely
keeps to https (not verified in game). The URL parts keep the
version the lib has and change only its URL; a lib without that patch
(develified there) is refused for the part: leave it out with --parts.
Everything is checked before anything is written; on any error OUT is
not written.

CDN host: the game copies exactly 25 characters and asks https on 443.
A shorter host gets a user name in front, `rr3@cdn.example.com` style
(the user part is ignored by the server), so it is 25 long; 24 can't take
one (no room for a user and '@') and is refused, as is anything over 25.

The APK side (network config with your CA, your certificates) is not in
the lib: `apk-config` prints the rr3_ca.py and rr3_cleartext.py commands
for --cc-host; it runs nothing. https needs a DNS name: rr3_ca.py puts no
IP address in certificates, so with part https `patch` and `apk-config`
refuse an IPv4 address or a name without a dot for --cc-host, unless
--cc-port is 80 (plain http there). With --cc-port 80 or without part
https, `apk-config` allows plain http to the host (rr3_cleartext.py
--http-host).

Part cc always writes sync v2 (a lib with sync v1 is upgraded).

Usage:
  rr3_repoint.py patch LIB OUT [--parts LIST] [inputs]
  rr3_repoint.py check LIB
  rr3_repoint.py apk-config --cc-host HOST [--cc-port PORT] [--parts LIST]
LIB may be gzipped; OUT is written uncompressed (or gzipped if it ends in .gz).
"""
import argparse
import gzip
import re
import sys

import rr3_cc_local as cc
import rr3_community as community
import rr3_omp as omp
import rr3_omp_leaguecard as leaguecard
import rr3_prr_login as login
import rr3_prr_tile as tile
import rr3_update_link as update
import rr3_url_slot as U

VERSION = "1.2"                            # 1.2 (#1372), 1.1 (#1358): input checks and messages only
CC_PORT, MP_PORT = 62002, 62000            # #1343 decision 7
PARTS = ("cc", "https", "cdn", "fallback", "mp", "update", "tile", "community", "login", "rooms")
CDN_LEN = cc.CDN_LEN                       # 25
HOST_RE = r"[A-Za-z0-9.-]+"
IPV4_RE = r"[0-9]+(\.[0-9]+){3}"


def pad_cdn(host, opt="--cdn-host"):
    """host padded to exactly 25 characters with a user name in front."""
    if not re.fullmatch(HOST_RE, host or ""):
        raise ValueError(f"{opt} {host!r}: a host name (letters, digits, '.', '-'; no port, no user)")
    n = len(host)
    if n == CDN_LEN:
        return host
    if n > CDN_LEN or n == CDN_LEN - 1:
        raise ValueError(f"{opt} {host!r} is {n} characters: the game takes exactly {CDN_LEN}, and a host "
                         f"of {CDN_LEN - 1} or more than {CDN_LEN} can't be padded (user@host needs 2 more)")
    user = ("rr3" * CDN_LEN)[:CDN_LEN - 1 - n]
    return f"{user}@{host}"


def check_host(host, opt, most):
    if not re.fullmatch(HOST_RE, host or ""):
        raise ValueError(f"{opt} {host!r}: a host name or IPv4 address (letters, digits, '.', '-')")
    if len(host) > most:
        raise ValueError(f"{opt} {host!r} is {len(host)} characters: at most {most}")
    return host


def https_host(host, port, parts, opt="--cc-host"):
    """ValueError when CC would be https on a host a certificate can't name."""
    if "https" in parts and port != 80 and (re.fullmatch(IPV4_RE, host) or "." not in host):
        raise ValueError(f"{opt} {host!r}: https needs a DNS name (rr3_ca.py puts no IP address in "
                         "certificates); give the name the phones resolve, or leave https out with "
                         "--parts (or use --cc-port 80) for plain http")
    return host


def site_of(url, opt="--site-url"):
    """url without its trailing '/'s, after checking it has a host and no
    ?query or #fragment (ValueError)."""
    if url is None:
        return None
    if "://" in url and not U.host_of(url):
        raise ValueError(f"{opt} {url!r} has no host: give the whole address, e.g. https://rr3.example.org")
    if "?" in url or "#" in url:
        raise ValueError(f"{opt} {url!r}: no ?query or #fragment (the tool adds paths after it)")
    return url.rstrip("/")


def parts_of(text):
    parts = [x for x in text.split(",") if x]
    for p in parts:
        if p not in PARTS:
            raise ValueError(f"unknown part {p}: choose from {', '.join(PARTS)}")
    if not parts:
        raise ValueError("--parts is empty")
    return parts


def check_port(port, opt):
    if not 1 <= port <= 0xFFFF:
        raise ValueError(f"{opt} {port}: 1 to 65535")
    return port


def plan(a):
    """{part: input} for the chosen parts, every input checked (ValueError)."""
    parts = parts_of(a.parts)

    def need(opt, value, part):
        if value is None:
            raise ValueError(f"part {part} needs {opt} (or leave the part out with --parts)")
        return value

    site = site_of(a.site_url)
    out = {}
    if "cc" in parts:
        host = check_host(need("--cc-host", a.cc_host, "cc"), "--cc-host", cc.HOST_MAX)
        out["cc"] = (https_host(host, a.cc_port, parts), check_port(a.cc_port, "--cc-port"))
    if "https" in parts:
        out["https"] = True
    if "cdn" in parts:
        out["cdn"] = cc.cdn_bytes(pad_cdn(need("--cdn-host", a.cdn_host, "cdn"))).decode()
    if "fallback" in parts:
        fb = a.fallback_host or need("--fallback-host or --cdn-host", a.cdn_host, "fallback")
        out["fallback"] = cc.fallback_bytes(pad_cdn(fb, "--fallback-host" if a.fallback_host else "--cdn-host")).decode()
    if "mp" in parts:
        out["mp"] = (check_host(need("--mp-host", a.mp_host, "mp"), "--mp-host", omp.HOST_MAX),
                     check_host(a.mp_host2, "--mp-host2", omp.HOST2_MAX) if a.mp_host2 else None,
                     check_port(a.mp_port, "--mp-port"))
    if "update" in parts:
        url = a.update_url or need("--site-url or --update-url", site, "update") + "/update"
        U.check_url(url, update.URL_MAX, "--update-url" if a.update_url else "--site-url + /update "
                    "(give a shorter --update-url)")
        out["update"] = url
    if "tile" in parts:
        url = need("--site-url", site, "tile")
        U.check_url(url, tile.URL_MAX, "--site-url (tile)")
        out["tile"] = url
    if "community" in parts:
        url = need("--site-url", site, "community")
        U.check_url(url, community.WEB_URL_MAX, "--site-url (community)")
        out["community"] = url
    if "login" in parts:
        base = need("--site-url", site, "login")
        login.check_base(base, "--site-url (login)")
        out["login"] = base
    if "rooms" in parts:
        url = a.rooms_url or need("--site-url or --rooms-url", site, "rooms") + "/rooms"
        leaguecard.url_slot(url)
        out["rooms"] = url
    return out


def apply(d, todo):
    """Write each planned part into d (a copy: the caller saves it only when
    this returns). ValueError when the lib can't take a part."""
    if "cc" in todo:
        if cc.state(d) is None:
            raise ValueError("part cc: unexpected bytes at the sync sites (not a v14.0.1 develified-based lib?)")
        host, port = todo["cc"]
        cc.write_sync(d, argparse.Namespace(restore=False, host=host, port=port, sync_version=cc.SYNC_LATEST))
    if "https" in todo:
        if cc.https_state(d) is None:
            raise ValueError("part https: unexpected bytes at the https sites")
        cc.write_https(d, True)
    if "cdn" in todo:
        if cc.cdn_state(d) is None:
            raise ValueError("part cdn: unexpected bytes at the cdn site")
        cc.write_cdn(d, todo["cdn"])
    if "fallback" in todo:
        if cc.fallback_state(d) is None:
            raise ValueError("part fallback: unexpected bytes at the fallback site")
        cc.write_fallback(d, todo["fallback"])
    if "mp" in todo:
        if omp.host_state(d) is None:
            raise ValueError("part mp: unexpected bytes at the master server sites")
        omp.write_host(d, *todo["mp"])
    if "update" in todo:
        v = update.version_of(d)
        if not v:
            raise ValueError("part update: " + ("rr3_update_link.py isn't in this lib" if v == 0 else
                                                "unexpected bytes at rr3_update_link.py's sites"))
        update.write(d, v, todo["update"])
    if "tile" in todo:
        v = tile.version_of(d)
        if not v:
            raise ValueError("part tile: " + ("rr3_prr_tile.py isn't in this lib" if v == 0 else
                                              "unexpected bytes at rr3_prr_tile.py's sites"))
        tile.write(d, v, todo["tile"])
    if "community" in todo:
        v = community.version(d)
        if not v:
            raise ValueError("part community: " + ("rr3_community.py isn't in this lib" if v == 0 else
                                                   "unexpected bytes in the Community handler"))
        community.write(d, v, todo["community"])
    if "login" in todo:
        v = login.version(d)
        if not v:
            raise ValueError("part login: " + ("rr3_prr_login.py isn't in this lib" if v == 0 else
                                               "unexpected bytes at rr3_prr_login.py's sites"))
        login.write(d, v, todo["login"])
    if "rooms" in todo:
        v = leaguecard.version_of(d)
        if v is None or v < 7:
            raise ValueError("part rooms: " + ("unexpected bytes at rr3_omp_leaguecard.py's sites" if v is None else
                                               f"rr3_omp_leaguecard.py v{v} has no ROOMS tab (v7 or later has)"))
        leaguecard.write(d, v, todo["rooms"])


def report(d):
    """[(part, text)] for check: each part's host or URL as the lib has it."""
    s, hs = cc.state(d), cc.https_state(d)
    cdn, fb, mp = cc.cdn_state(d), cc.fallback_state(d), omp.host_state(d)
    m = re.search(r"(\w+://[^/]+)/", s) if s and s.startswith("patched") else None

    def url_part(v, url, tool):
        return ("unrecognised" if v is None else f"develified ({tool} isn't in this lib)" if v == 0
                else f"{url} (v{v})")
    lv = leaguecard.version_of(d)
    return [
        ("cc", "unrecognised" if s is None else m.group(1) + (" (sync v2)" if s.startswith("patched v2") else " (sync v1)")
         if m else "develified (Cloudcell)"),
        ("https", "unrecognised" if hs is None else "on (every CC port but 80)" if hs else "develified (443 only)"),
        ("cdn", "unrecognised" if cdn is None else cdn or "develified"),
        ("fallback", "unrecognised" if fb is None else fb or "develified"),
        ("mp", "unrecognised" if mp is None else "develified" if mp == "" else
         f"{mp[0]}:{mp[2]}" + (f" (second host {mp[1]})" if mp[1] else "")),
        ("update", url_part(update.version_of(d), update.url_of(d), "rr3_update_link.py")),
        ("tile", url_part(tile.version_of(d), tile.url_of(d), "rr3_prr_tile.py")),
        ("community", url_part(community.version(d), community.web_url(d), "rr3_community.py")),
        ("login", url_part(login.version(d), f"{login.base_of(d)}/prr/login", "rr3_prr_login.py")),
        ("rooms", "unrecognised" if lv is None else f"no ROOMS tab (rr3_omp_leaguecard.py v{lv})" if lv < 7
         else f"{leaguecard.url_of(d)} (v{lv})"),
    ]


def warnings(todo):
    """Warnings (str) for planned URLs that open in the in-game WebView over http."""
    out = []
    if "login" in todo:
        out.append(U.http_warning(todo["login"] + "/prr/login", "the website login"))
    if "rooms" in todo:
        out.append(U.http_warning(todo["rooms"], "the ROOMS tab"))
    return [w for w in out if w]


def apk_config(host, port=CC_PORT, parts=PARTS):
    """The commands for the APK side, as text (nothing is run). With
    https (part https, port not 80) the host needs a DNS name; otherwise
    the network config allows plain http to it."""
    check_host(host, "--cc-host", cc.HOST_MAX)
    check_port(port, "--cc-port")
    if "https" in parts and port != 80:
        https_host(host, port, parts)
    else:
        return "\n".join([
            "# CC is plain http (--cc-port 80, or no part https): no server certificate.",
            "# Your own CA (once; keep ca/ off the server and out of any repo); the network",
            "# config needs a CA bundle even so:",
            'python3 tools/rr3_ca.py ca ca/ --name "My RR3 server CA"',
            "python3 tools/rr3_ca.py bundle ca-bundle.pem ca/prr-ca.pem",
            "# The APK's network config (plain http allowed to this host only):",
            f"python3 tools/rr3_cleartext.py make apk-res/ --ca ca-bundle.pem --host {host} --http-host {host}",
            "# Then put apk-res/res/... into the APK, zipalign and sign it with your key (docs/repoint.md).",
        ])
    return "\n".join([
        "# Your own CA (once; keep ca/ off the server and out of any repo):",
        'python3 tools/rr3_ca.py ca ca/ --name "My RR3 server CA"',
        "# The server certificate CC serves (renew before it ends):",
        f"python3 tools/rr3_ca.py server ca/ server/ --host {host}",
        f"python3 tools/rr3_ca.py check ca/prr-ca.pem server/server.pem --host {host}",
        "# The CA file that goes into the APK:",
        "python3 tools/rr3_ca.py bundle ca-bundle.pem ca/prr-ca.pem",
        "# The APK's network config (only your CA for this host, no plain http):",
        f"python3 tools/rr3_cleartext.py make apk-res/ --ca ca-bundle.pem --host {host}",
        "# Then put apk-res/res/... into the APK, zipalign and sign it with your key (docs/repoint.md).",
    ])


def load(path):
    data = open(path, "rb").read()
    return bytearray(gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check").add_argument("lib")
    p = sub.add_parser("patch")
    p.add_argument("lib")
    p.add_argument("out")
    p.add_argument("--parts", default=",".join(PARTS), help="comma-separated: " + ", ".join(PARTS) + " (default all)")
    p.add_argument("--cc-host", help=f"part cc: CC's host name (at most {cc.HOST_MAX} characters)")
    p.add_argument("--cc-port", type=int, default=CC_PORT, help=f"part cc: CC's port (default {CC_PORT})")
    p.add_argument("--cdn-host", help=f"parts cdn and fallback: asset host, padded to {CDN_LEN} with user@")
    p.add_argument("--fallback-host", help="part fallback: asset fallback host (default --cdn-host)")
    p.add_argument("--mp-host", help=f"part mp: MP master server (at most {omp.HOST_MAX} characters)")
    p.add_argument("--mp-host2", help=f"part mp: second master server, debug menu MP Server (at most {omp.HOST2_MAX})")
    p.add_argument("--mp-port", type=int, default=MP_PORT, help=f"part mp: master server UDP port (default {MP_PORT})")
    p.add_argument("--site-url", help="parts update, tile, community, login, rooms: your site, e.g. https://rr3.example.org")
    p.add_argument("--update-url", help=f"part update: the page (default SITE/update; at most {update.URL_MAX} characters)")
    p.add_argument("--rooms-url", help="part rooms: the ROOMS tab's page (default SITE/rooms)")
    c = sub.add_parser("apk-config")
    c.add_argument("--cc-host", required=True)
    c.add_argument("--cc-port", type=int, default=CC_PORT, help=f"CC's port (default {CC_PORT}; 80 = plain http)")
    c.add_argument("--parts", default=",".join(PARTS), help="the parts you patch (without https: plain http)")
    a = ap.parse_args()

    try:
        if a.cmd == "apk-config":
            print(apk_config(a.cc_host, a.cc_port, parts_of(a.parts)))
            return
        if a.cmd == "check":
            for part, text in report(load(a.lib)):
                print(f"{part}: {text}")
            return
        todo = plan(a)
        d = load(a.lib)
        apply(d, todo)
    except ValueError as e:
        sys.exit(str(e))
    open(a.out, "wb").write(gzip.compress(bytes(d)) if a.out.endswith(".gz") else bytes(d))
    print(f"{a.out}: repointed {', '.join(todo)}")
    for w in warnings(todo):
        print(w, file=sys.stderr)
    for part, text in report(d):
        if part in todo:
            print(f"  {part}: {text}")


if __name__ == "__main__":
    main()
