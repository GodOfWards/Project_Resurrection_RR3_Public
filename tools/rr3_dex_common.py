#!/usr/bin/env python3
"""Helpers shared by the classes2.dex tools (log-dex, attest-dex, updater-dex).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Each of those tools adds a hook to GetDeviceMacAddress() in the
baksmali'd classes2.dex (GETINFO) and checks its own smali class by md5.
These were rr3_attest_dex.py's (v1..v5); since issue #1353 they live here
so rr3_log_dex.py works without rr3_attest_dex.py. rr3_attest_dex.py
imports them from here (same names, same behaviour).

v1 (issue #1353): GETINFO, HTTPTHREAD, METHOD_RE, md5(), method(), from
rr3_attest_dex.py v5 unchanged.
"""
import hashlib
import os
import re

VERSION = 1
GETINFO = os.path.join("com", "firemonkeys", "cloudcellapi", "util", "GetInfo.smali")
HTTPTHREAD = os.path.join("com", "firemonkeys", "cloudcellapi", "HttpThread.smali")
METHOD_RE = re.compile(r"^\.method public static GetDeviceMacAddress\(\)Ljava/lang/String;\n.*?^\.end method\n",
                       re.M | re.S)


def md5(path):
    """md5 of the file with CRLF read as LF: baksmali on Windows writes CRLF,
    and the class is the same (seen 2026-11-05, Tom's PC)."""
    with open(path, "rb") as f:
        return hashlib.md5(f.read().replace(b"\r\n", b"\n")).hexdigest()


def method(text):
    """The GetDeviceMacAddress() method of GETINFO's text (exactly one)."""
    m = METHOD_RE.findall(text)
    if len(m) != 1:
        raise SystemExit(f"GetDeviceMacAddress() found {len(m)} times in {GETINFO} (expected 1)")
    return m[0]
