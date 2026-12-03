#!/usr/bin/env python3
"""Checks tools/rr3_mobile_net_dex.py v1 (issue #1062) on a made-up
baksmali folder whose Platform.smali holds getMobileDataType() and
isMobileDataAvailable() exactly as baksmali 2.5.2 writes them from the
develified classes2.dex (2026-11-24):
- check: neither change, contents "-";
- apply: getMobileDataType() reads getSubtype() and returns "LTE" for 19
  and 20 before the unchanged getSubtypeName() lines, joining at the
  method's own join label; isMobileDataAvailable() jumps 19 and 20 to the
  switch's "true" label right before the unchanged packed-switch; the
  rest of the file is unchanged; contents "mobilenet-dex@v1";
- apply twice changes nothing; --restore gives back the file byte for
  byte;
- after a smali/baksmali round trip (comments gone, labels renamed) the
  patch is still recognised, a second apply changes nothing and
  --restore removes it;
- only one of the two changes present reads "mobilenet-dex(incomplete)";
- a file with CRLF line ends (baksmali on Windows) is patched, keeps CRLF
  and restores byte for byte;
- refused, with nothing written: getSubtypeName() into another register,
  a switch without 15 cases, a missing Platform.smali.

Assembling is not part of the test (no smali jar here); on 2026-11-24 the
patched folder of the real dex assembled with smali 2.5.2 and its
bytecode branched as intended (docs/details/mobile-5g-details.md).

Usage: python3 tools/tests/rr3_mobile_net_dex_test.py
"""
import contextlib
import io
import os
import re
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_mobile_net_dex as T  # noqa: E402

HEAD = """.class public Lcom/firemint/realracing/Platform;
.super Ljava/lang/Object;
.source "SourceFile"


# direct methods
.method public constructor <init>()V
    .registers 1

    invoke-direct {p0}, Ljava/lang/Object;-><init>()V

    return-void
.end method

"""
NAME = """.method public static getMobileDataType()Ljava/lang/String;
    .registers 3

    .line 1711
    invoke-static {}, Lcom/firemint/realracing/AppProxy;->GetContext()Landroid/content/Context;

    move-result-object v0

    if-eqz v0, :cond_2e

    .line 1713
    invoke-static {}, Lcom/firemint/realracing/AppProxy;->GetContext()Landroid/content/Context;

    move-result-object v0

    const-string v1, "connectivity"

    invoke-virtual {v0, v1}, Landroid/content/Context;->getSystemService(Ljava/lang/String;)Ljava/lang/Object;

    move-result-object v0

    check-cast v0, Landroid/net/ConnectivityManager;

    const/4 v1, 0x0

    .line 1714
    invoke-virtual {v0, v1}, Landroid/net/ConnectivityManager;->getNetworkInfo(I)Landroid/net/NetworkInfo;

    .line 1716
    invoke-virtual {v0}, Landroid/net/ConnectivityManager;->getActiveNetworkInfo()Landroid/net/NetworkInfo;

    move-result-object v0

    if-eqz v0, :cond_2e

    .line 1717
    invoke-virtual {v0}, Landroid/net/NetworkInfo;->isConnectedOrConnecting()Z

    move-result v1

    if-eqz v1, :cond_2e

    .line 1719
    invoke-virtual {v0}, Landroid/net/NetworkInfo;->getType()I

    move-result v1

    const/4 v2, 0x6

    if-eq v1, v2, :cond_2e

    .line 1721
    invoke-virtual {v0}, Landroid/net/NetworkInfo;->getSubtypeName()Ljava/lang/String;

    move-result-object v0

    goto :goto_30

    :cond_2e
    const-string v0, ""

    .line 1726
    :goto_30
    new-instance v1, Ljava/lang/StringBuilder;

    invoke-direct {v1}, Ljava/lang/StringBuilder;-><init>()V

    const-string v2, "getMobileDataType subtype="

    invoke-virtual {v1, v2}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    invoke-virtual {v1, v0}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    return-object v0
.end method
"""
AVAIL = """.method public static isMobileDataAvailable()Z
    .registers 5

    .line 1655
    invoke-static {}, Lcom/firemint/realracing/AppProxy;->GetContext()Landroid/content/Context;

    move-result-object v0

    const/4 v1, 0x0

    if-eqz v0, :cond_38

    .line 1657
    invoke-static {}, Lcom/firemint/realracing/AppProxy;->GetContext()Landroid/content/Context;

    move-result-object v0

    const-string v2, "connectivity"

    invoke-virtual {v0, v2}, Landroid/content/Context;->getSystemService(Ljava/lang/String;)Ljava/lang/Object;

    move-result-object v0

    check-cast v0, Landroid/net/ConnectivityManager;

    .line 1658
    invoke-virtual {v0, v1}, Landroid/net/ConnectivityManager;->getNetworkInfo(I)Landroid/net/NetworkInfo;

    .line 1660
    invoke-virtual {v0}, Landroid/net/ConnectivityManager;->getActiveNetworkInfo()Landroid/net/NetworkInfo;

    move-result-object v0

    if-eqz v0, :cond_24

    .line 1661
    invoke-virtual {v0}, Landroid/net/NetworkInfo;->isConnectedOrConnecting()Z

    move-result v2

    if-eqz v2, :cond_24

    const/4 v2, 0x1

    goto :goto_25

    :cond_24
    move v2, v1

    :goto_25
    if-eqz v2, :cond_37

    .line 1665
    invoke-virtual {v0}, Landroid/net/NetworkInfo;->getType()I

    move-result v3

    const/4 v4, 0x6

    if-ne v3, v4, :cond_2f

    goto :goto_37

    .line 1675
    :cond_2f
    invoke-virtual {v0}, Landroid/net/NetworkInfo;->getSubtype()I

    move-result v0

    packed-switch v0, :pswitch_data_3a

    goto :goto_38

    :cond_37
    :goto_37
    :pswitch_37
    move v1, v2

    :cond_38
    :goto_38
    return v1

    nop

    :pswitch_data_3a
    .packed-switch 0x1
        :pswitch_37
        :pswitch_37
        :pswitch_37
        :pswitch_37
        :pswitch_37
        :pswitch_37
        :pswitch_37
        :pswitch_37
        :pswitch_37
        :pswitch_37
        :pswitch_37
        :pswitch_37
        :pswitch_37
        :pswitch_37
        :pswitch_37
    .end packed-switch
.end method
"""
ORIG = HEAD + NAME + "\n" + AVAIL

NAME_PATCHED_PART = """    .line 1721
    # Project Resurrection (issue #1062): NR (20) and LTE_CA (19) report "LTE"
    invoke-virtual {v0}, Landroid/net/NetworkInfo;->getSubtype()I

    move-result v1

    const/16 v2, 0x13

    if-lt v1, v2, :prr_mobilenet_name

    const/16 v2, 0x14

    if-gt v1, v2, :prr_mobilenet_name

    const-string v0, "LTE"

    goto :goto_30

    :prr_mobilenet_name
    invoke-virtual {v0}, Landroid/net/NetworkInfo;->getSubtypeName()Ljava/lang/String;

    move-result-object v0

    goto :goto_30
"""
AVAIL_PATCHED_PART = """    move-result v0

    # Project Resurrection (issue #1062): NR (20) and LTE_CA (19) count like 1..15
    const/16 v3, 0x13

    if-eq v0, v3, :pswitch_37

    const/16 v3, 0x14

    if-eq v0, v3, :pswitch_37

    packed-switch v0, :pswitch_data_3a
"""

FAILS = []


def ok(cond, what):
    print(("ok   " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def folder(text, crlf=False):
    d = tempfile.mkdtemp(prefix="mobilenet-")
    p = os.path.join(d, T.PLATFORM)
    os.makedirs(os.path.dirname(p))
    data = text.replace("\n", "\r\n") if crlf else text
    with open(p, "wb") as f:
        f.write(data.encode("utf-8"))
    return d, p


def read(p):
    with open(p, "rb") as f:
        return f.read().decode("utf-8")


def quiet(fn, *a, **k):
    with contextlib.redirect_stdout(io.StringIO()):
        return fn(*a, **k)


def refused(fn, *a, **k):
    try:
        quiet(fn, *a, **k)
    except SystemExit as e:
        return bool(e.code) and not isinstance(e.code, int)
    return False


def main():
    # check on the develified file
    d, p = folder(ORIG)
    ok(T.state(d) == (False, False), "check: develified has neither change")
    ok(T.dex_contents(d) == [], "contents: -")

    # apply
    quiet(T.apply, d)
    after = read(p)
    ok(T.dex_contents(d) == ["mobilenet-dex@v1"], "apply: contents mobilenet-dex@v1")
    ok(NAME_PATCHED_PART in after, "apply: getMobileDataType() block before getSubtypeName(), joins at :goto_30")
    ok(AVAIL_PATCHED_PART in after, "apply: isMobileDataAvailable() jumps 19/20 to :pswitch_37 before the switch")
    ok(after.count("const-string v0, \"LTE\"") == 1, "apply: one \"LTE\"")
    stripped = after.replace(NAME_PATCHED_PART, NAME_PATCHED_PART.split("    # Project")[0]
                             + "    invoke-virtual {v0}, Landroid/net/NetworkInfo;->getSubtypeName()Ljava/lang/String;\n\n"
                             "    move-result-object v0\n\n    goto :goto_30\n")
    stripped = stripped.replace(AVAIL_PATCHED_PART, "    move-result v0\n\n    packed-switch v0, :pswitch_data_3a\n")
    ok(stripped == ORIG, "apply: nothing else in the file changed")

    # twice, restore
    quiet(T.apply, d)
    ok(read(p) == after, "apply twice: no change")
    quiet(T.apply, d, restore=True)
    ok(read(p) == ORIG, "restore: byte for byte")
    ok(T.dex_contents(d) == [], "restore: contents -")
    quiet(T.apply, d, restore=True)
    ok(read(p) == ORIG, "restore twice: no change")
    shutil.rmtree(d)

    # round trip: no comments, labels renamed by offset
    rt = after.replace("    # Project Resurrection (issue #1062): NR (20) and LTE_CA (19) report \"LTE\"\n", "")
    rt = rt.replace("    # Project Resurrection (issue #1062): NR (20) and LTE_CA (19) count like 1..15\n", "")
    rt = rt.replace(":prr_mobilenet_name", ":cond_3d").replace(":goto_30", ":goto_3f")
    rt = rt.replace(":pswitch_37", ":pswitch_3f").replace(":pswitch_data_3a", ":pswitch_data_42")
    d, p = folder(rt)
    ok(T.dex_contents(d) == ["mobilenet-dex@v1"], "round trip: still recognised")
    quiet(T.apply, d)
    ok(read(p) == rt, "round trip: apply changes nothing")
    quiet(T.apply, d, restore=True)
    back = read(p)
    ok(T.dex_contents(d) == [] and "getSubtype()I\n\n    move-result v1" not in back
       and "const/16 v3" not in back, "round trip: restore removes both changes")
    shutil.rmtree(d)

    # half patched
    half = after.replace(AVAIL_PATCHED_PART, "    move-result v0\n\n    packed-switch v0, :pswitch_data_3a\n")
    d, p = folder(half)
    ok(T.dex_contents(d) == ["mobilenet-dex(incomplete)"], "one change only: incomplete")
    quiet(T.apply, d)
    ok(read(p) == after, "apply completes a half-patched file")
    shutil.rmtree(d)

    # CRLF
    d, p = folder(ORIG, crlf=True)
    quiet(T.apply, d)
    raw = open(p, "rb").read()
    ok(T.dex_contents(d) == ["mobilenet-dex@v1"] and b"\n" not in raw.replace(b"\r\n", b""),
       "CRLF: patched, CRLF kept")
    quiet(T.apply, d, restore=True)
    ok(open(p, "rb").read() == ORIG.replace("\n", "\r\n").encode(), "CRLF: restore byte for byte")
    shutil.rmtree(d)

    # refused, nothing written
    bad_name = ORIG.replace("getSubtypeName()Ljava/lang/String;\n\n    move-result-object v0",
                            "getSubtypeName()Ljava/lang/String;\n\n    move-result-object v1")
    d, p = folder(bad_name)
    ok(refused(T.apply, d) and read(p) == bad_name, "refused: getSubtypeName() into another register, nothing written")
    shutil.rmtree(d)
    bad_switch = re.sub(r"(\.packed-switch 0x1\n)", r"\1        :pswitch_37\n", ORIG, count=1)
    d, p = folder(bad_switch)
    ok(refused(T.apply, d) and read(p) == bad_switch, "refused: switch with 16 cases, nothing written")
    shutil.rmtree(d)
    d = tempfile.mkdtemp(prefix="mobilenet-")
    ok(refused(T.apply, d), "refused: no Platform.smali")
    shutil.rmtree(d)

    print("\n" + ("all passed" if not FAILS else f"{len(FAILS)} failed"))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
