#!/usr/bin/env python3
"""Let 5G (NR) and LTE_CA mobile data count as 4G (issue #1062).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

On mobile data the game asks Android for the network's subtype name and
lets the player into Online Multiplayer only if that name is in the
device profile's MOBILE_INTERNET_4G_NAME_LIST, which is "LTE" alone
(analysis/mobile-4g-check.md). Standalone 5G reports "NR" (subtype 20)
and carrier-aggregated LTE "LTE_CA" (19), so both get "You are on a 3G
connection".

Works on a baksmali'd classes2.dex (the folder `baksmali d -o DIR
classes2.dex` makes), with or without the signature label, attest-dex,
updater-dex and log-dex (they edit other files). It changes only
com/firemint/realracing/Platform.smali:

1. getMobileDataType(): before getSubtypeName(), reads getSubtype(); 19 or
   20 returns "LTE", anything else the name as before:

       invoke-virtual {v0}, Landroid/net/NetworkInfo;->getSubtype()I
       move-result v1
       const/16 v2, 0x13
       if-lt v1, v2, :prr_mobilenet_name
       const/16 v2, 0x14
       if-gt v1, v2, :prr_mobilenet_name
       const-string v0, "LTE"
       goto :goto_30
       :prr_mobilenet_name
       invoke-virtual {v0}, Landroid/net/NetworkInfo;->getSubtypeName()...

   v1 and v2 are free there (v1 is set again right after the join).

2. isMobileDataAvailable(): before the packed-switch on getSubtype() (true
   for 1..15), 19 and 20 jump to the same "true" label:

       const/16 v3, 0x13
       if-eq v0, v3, :pswitch_37
       const/16 v3, 0x14
       if-eq v0, v3, :pswitch_37
       packed-switch v0, :pswitch_data_3a

   v3 (the getType() value) is not used after the switch. 0 and 16..18
   still return false.

Label names are read from the method (baksmali names them by offset), so
another baksmali version still matches; register names must be the ones
above or nothing is written. No new class, no lib, data or manifest
change.

Our lines are recognised by their instructions (comments and label names
may be gone after a smali/baksmali round trip), so check, a second apply
and --restore also work on a re-disassembled patched dex.

Then assemble the folder again (`smali a DIR -o classes2.dex`), put
classes2.dex into the APK, zipalign and sign (devel signs every APK we
hand out). docs/mobile-5g.md.

Versions (dex_contents() reports "mobilenet-dex@vN"; like the other dex
tools this patches classes2.dex, not the lib, so rr3_build.py patches
can't see it and a build's builds.csv row names it by hand):
  v1  (issue #1062): first version.

Usage:
  rr3_mobile_net_dex.py check DIR
  rr3_mobile_net_dex.py apply DIR
  rr3_mobile_net_dex.py apply DIR --restore
"""
import argparse
import os
import re
import sys

VERSION = 1
PLATFORM = os.path.join("com", "firemint", "realracing", "Platform.smali")
TAG = "mobilenet-dex"

NAME_RE = re.compile(r"\.method public static getMobileDataType\(\)Ljava/lang/String;\n.*?\.end method\n", re.S)
AVAIL_RE = re.compile(r"\.method public static isMobileDataAvailable\(\)Z\n.*?\.end method\n", re.S)

# getMobileDataType(): the develified lines and our block in front of them.
NAME_OLD_RE = re.compile(
    r"(    invoke-virtual \{v0\}, Landroid/net/NetworkInfo;->getSubtypeName\(\)Ljava/lang/String;\n"
    r"\n"
    r"    move-result-object v0\n"
    r"\n"
    r"    goto :(\w+)\n)")
NAME_HOOK = """    # Project Resurrection (issue #1062): NR (20) and LTE_CA (19) report "LTE"
    invoke-virtual {{v0}}, Landroid/net/NetworkInfo;->getSubtype()I

    move-result v1

    const/16 v2, 0x13

    if-lt v1, v2, :prr_mobilenet_name

    const/16 v2, 0x14

    if-gt v1, v2, :prr_mobilenet_name

    const-string v0, "LTE"

    goto :{join}

    :prr_mobilenet_name
"""

# isMobileDataAvailable(): the switch on getSubtype() and our two jumps.
SWITCH_RE = re.compile(
    r"(    invoke-virtual \{v0\}, Landroid/net/NetworkInfo;->getSubtype\(\)I\n"
    r"\n"
    r"    move-result v0\n"
    r"\n)"
    r"(    packed-switch v0, :(\w+)\n)")
AVAIL_HOOK = """    # Project Resurrection (issue #1062): NR (20) and LTE_CA (19) count like 1..15
    const/16 v3, 0x13

    if-eq v0, v3, :{true}

    const/16 v3, 0x14

    if-eq v0, v3, :{true}

"""
NAME_MARK = "# Project Resurrection (issue #1062): NR (20) and LTE_CA (19) report \"LTE\""
AVAIL_MARK = "# Project Resurrection (issue #1062): NR (20) and LTE_CA (19) count like 1..15"
# Our lines as code, comment optional and any label name, so a patched
# folder is still recognised (and restored) after a smali/baksmali round trip.
NAME_DONE_RE = re.compile(
    r"(?:    " + re.escape(NAME_MARK) + r"\n)?"
    r"    invoke-virtual \{v0\}, Landroid/net/NetworkInfo;->getSubtype\(\)I\n\n"
    r"    move-result v1\n\n"
    r"    const/16 v2, 0x13\n\n"
    r"    if-lt v1, v2, :(\w+)\n\n"
    r"    const/16 v2, 0x14\n\n"
    r"    if-gt v1, v2, :\1\n\n"
    r"    const-string v0, \"LTE\"\n\n"
    r"    goto :\w+\n\n"
    r"    :\1\n")
AVAIL_DONE_RE = re.compile(
    r"(?:    " + re.escape(AVAIL_MARK) + r"\n)?"
    r"    const/16 v3, 0x13\n\n"
    r"    if-eq v0, v3, :(\w+)\n\n"
    r"    const/16 v3, 0x14\n\n"
    r"    if-eq v0, v3, :\1\n\n"
    r"(?=    packed-switch v0, )")


def _read(d):
    p = os.path.join(d, PLATFORM)
    if not os.path.isfile(p):
        raise SystemExit(f"{p} not found: is {d} a baksmali'd classes2.dex?")
    with open(p, "rb") as f:
        raw = f.read()
    crlf = b"\r\n" in raw
    return p, raw.decode("utf-8").replace("\r\n", "\n"), crlf


def _write(p, text, crlf):
    data = text.replace("\n", "\r\n") if crlf else text
    with open(p, "wb") as f:
        f.write(data.encode("utf-8"))


def _one(rx, text, name):
    m = rx.findall(text)
    if len(m) != 1:
        raise SystemExit(f"{name}() found {len(m)} times in {PLATFORM} (expected 1)")
    return m[0]


def _true_label(method, data_label):
    """First target of the packed-switch table (the 'return true' label)."""
    m = re.search(r":" + re.escape(data_label) + r"\n    \.packed-switch 0x1\n        :(\w+)\n", method)
    if not m:
        raise SystemExit("isMobileDataAvailable(): packed-switch table not as expected; not changed")
    n = len(re.findall(r"^        :", method[m.start():method.index(".end packed-switch", m.start())], re.M))
    if n != 15:
        raise SystemExit(f"isMobileDataAvailable(): switch has {n} cases (expected 15 for 1..15); not changed")
    return m.group(1)


def _methods(text):
    return _one(NAME_RE, text, "getMobileDataType"), _one(AVAIL_RE, text, "isMobileDataAvailable")


def state(d):
    """(name, avail): True if each method has our lines."""
    _p, text, _c = _read(d)
    name, avail = _methods(text)
    return bool(NAME_DONE_RE.search(name)), bool(AVAIL_DONE_RE.search(avail))


def dex_contents(d):
    name, avail = state(d)
    if name and avail:
        return [f"{TAG}@v{VERSION}"]
    if name or avail:
        return [f"{TAG}(incomplete)"]
    return []


def check(d):
    name, avail = state(d)
    print(f"getMobileDataType: NR/LTE_CA -> \"LTE\": {'yes' if name else 'no'}")
    print(f"isMobileDataAvailable: NR/LTE_CA available: {'yes' if avail else 'no'}")
    print("contents: " + (", ".join(dex_contents(d)) or "-"))
    return 0


def _patch_name(m):
    if NAME_DONE_RE.search(m):
        return m
    old = NAME_OLD_RE.search(m)
    if not old:
        raise SystemExit("getMobileDataType(): getSubtypeName() lines not as expected; not changed")
    return m[:old.start()] + NAME_HOOK.format(join=old.group(2)) + m[old.start():]


def _patch_avail(m):
    if AVAIL_DONE_RE.search(m):
        return m
    sw = SWITCH_RE.search(m)
    if not sw:
        raise SystemExit("isMobileDataAvailable(): getSubtype() switch not as expected; not changed")
    true = _true_label(m, sw.group(3))
    return m[:sw.start(2)] + AVAIL_HOOK.format(true=true) + m[sw.start(2):]


def _unpatch_name(m):
    return NAME_DONE_RE.sub("", m, count=1)


def _unpatch_avail(m):
    return AVAIL_DONE_RE.sub("", m, count=1)


def apply(d, restore=False):
    p, text, crlf = _read(d)
    name, avail = _methods(text)
    if restore:
        new_name, new_avail = _unpatch_name(name), _unpatch_avail(avail)
    else:
        new_name, new_avail = _patch_name(name), _patch_avail(avail)
    text = text.replace(name, new_name, 1).replace(avail, new_avail, 1)
    _write(p, text, crlf)
    print(("restored: " if restore else "applied: ") + (", ".join(dex_contents(d)) or "-"))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="what DIR (a baksmali'd classes2.dex) has")
    c.add_argument("dir")
    a = sub.add_parser("apply", help="add (or with --restore remove) the two changes")
    a.add_argument("dir")
    a.add_argument("--restore", action="store_true")
    args = ap.parse_args(argv)
    if args.cmd == "check":
        return check(args.dir)
    return apply(args.dir, args.restore)


if __name__ == "__main__":
    sys.exit(main())
