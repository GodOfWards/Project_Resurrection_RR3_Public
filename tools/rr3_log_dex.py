#!/usr/bin/env python3
"""Put the game log (issue #904) into classes2.dex.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Works on a baksmali'd classes2.dex (the folder `baksmali d -o DIR
classes2.dex` makes) with or without the signature label, attest-dex and
updater-dex. It:

1. copies tools/log-dex/PrrLog.smali (compiled from
   tools/log-dex/src/com/prr/PrrLog.java) to DIR/com/prr/;
2. adds one guarded call at the top of GetDeviceMacAddress(), next to
   attest-dex's and updater-dex's own:

       :prr_log_try_start
       invoke-static {}, Lcom/prr/PrrLog;->start()V
       :prr_log_try_end
       .catchall {:prr_log_try_start .. :prr_log_try_end} :prr_log_catch
       :prr_log_after
       ... the method's code, unchanged ...
       :prr_log_catch
       goto :prr_log_after

   start() only starts a background thread (once per game start) and
   returns. The try/catch keeps the method's value even if the class were
   missing.

The thread (docs/game-log.md):
- writes this session's log, `logcat --pid` of the game's own process,
  masked, to Android/media/com.ea.games.r3_row/prr-log/rr3-log.txt (cut off
  at 2 MB; the last 3 sessions kept);
- at start, writes a crash zip for each abnormal exit not reported yet
  (Android 11+ ApplicationExitInfo: reason, the dead process's last logcat
  lines, the tombstone .pb on Android 12+; tools/rr3_tombstone.py reads it),
  and copies it to Download/RR3/ on Android 10+.
No permission, so no manifest change; no lib change.

--restore only finds the hook in a folder this tool patched (before a
smali/baksmali round trip, which drops our comment and label names); on a
re-disassembled dex it removes the class and reports "incomplete". The
call left behind is harmless (it sits in its own try/catch).

Then assemble the folder again (`smali a DIR -o classes2.dex`), put
classes2.dex into the APK, zipalign and sign (devel signs every APK we
hand out). docs/game-log.md.

Versions (dex_contents() reports "log-dex@vN"; like attest-dex this patches
classes2.dex, not the lib, so rr3_build.py patches can't see it and a
build's builds.csv row names it by hand):
  v1  (issue #904): first version.
  v2  (issue #904): masking checks only the message of a threadtime line
      (after "TAG: "), so a line with nothing to mask skips the patterns
      (v1 ran them on every line: the prefix's time always held ':' and '.').
      And the debug menu's PRR > Log (rr3_debug_menu.py settings v7,
      files/doc/debug_menu_settings.dat flags bit 2) turns the live log
      off from the next start: no rr3-log.txt and no rotation; crash
      reports as before. No file or an older one means ON.
      Same hook; only the class changes.

Usage:
  rr3_log_dex.py check DIR
  rr3_log_dex.py apply DIR
  rr3_log_dex.py apply DIR --version 1   (v1, for testing)
  rr3_log_dex.py apply DIR --restore
"""
import argparse
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rr3_dex_common as common  # noqa: E402  (#1353: was rr3_attest_dex's helpers)

VERSION = 2
CLASS_SMALI = os.path.join(HERE, "log-dex", "PrrLog.smali")
CLASS_MD5 = "469f218848ac7d5c0140e29360d1912b"      # PrrLog.smali, version 2
CLASSES = {                                         # version -> (file, md5)
    1: (os.path.join(HERE, "log-dex", "PrrLog-v1.smali"), "1e9e5dcd962c04bf88a6a1b7253e70e7"),
    2: (CLASS_SMALI, CLASS_MD5),
}
GETINFO = common.GETINFO
TARGET = os.path.join("com", "prr", "PrrLog.smali")
CALL = "Lcom/prr/PrrLog;->start()V"
HOOK_START = """
    # Project Resurrection (issue #904): the game log in a background thread
    :prr_log_try_start
    invoke-static {}, Lcom/prr/PrrLog;->start()V
    :prr_log_try_end
    .catchall {:prr_log_try_start .. :prr_log_try_end} :prr_log_catch

    :prr_log_after
"""
HOOK_END = """
    :prr_log_catch
    goto :prr_log_after
"""


def _method(d):
    p = os.path.join(d, GETINFO)
    if not os.path.isfile(p):
        raise SystemExit(f"{p} not found: is {d} a baksmali'd classes2.dex?")
    with open(p, encoding="utf-8") as f:
        text = f.read()
    return p, text, common.method(text)


def state(d):
    """(hook, class): hook True if our start() call is in
    GetDeviceMacAddress(); class = the version of com/prr/PrrLog.smali
    (None if missing, 0 if unknown)."""
    _p, _t, m = _method(d)
    c = os.path.join(d, TARGET)
    cls = None
    if os.path.isfile(c):
        cls = next((v for v, (_f, h) in CLASSES.items() if common.md5(c) == h), 0)
    return CALL in m, cls


def dex_contents(d):
    hook, cls = state(d)
    if hook and cls:
        return [f"log-dex@v{cls}"]
    if hook or cls is not None:
        return ["log-dex(incomplete)"]
    return []


def _others(d):
    """What attest-dex and updater-dex report (both optional here: #1353,
    their tools are read only when their files are next to this one)."""
    parts = []
    try:
        import rr3_attest_dex as attest
        parts += attest.dex_contents(d)
        import rr3_updater_dex as updater
        parts += updater.dex_contents(d)
    except (ImportError, SystemExit):
        pass
    return parts


def check(d):
    hook, cls = state(d)
    print("other dex patches: " + (", ".join(_others(d)) or "-"))
    print(f"start() call in GetDeviceMacAddress: {'yes' if hook else 'no'}")
    print("com/prr/PrrLog.smali: " + ("missing" if cls is None else f"version {cls}" if cls
                                      else "present but not a known version"))
    print("contents: " + (", ".join(_others(d) + dex_contents(d)) or "-"))
    return 0


def apply(d, restore=False, version=VERSION):
    if version not in CLASSES:
        raise SystemExit(f"no version {version}; known: {sorted(CLASSES)}")
    src, want = CLASSES[version]
    if common.md5(src) != want:
        raise SystemExit(f"{src} is not version {version} (md5 {common.md5(src)}); "
                         "update CLASSES with a new version")
    p, text, m = _method(d)
    hook = CALL in m
    if restore:
        new = m.replace(HOOK_START, "", 1).replace(HOOK_END, "", 1) if hook else m
        c = os.path.join(d, TARGET)
        if os.path.exists(c):
            os.remove(c)
    else:
        new = m
        if not hook:
            head = re.match(r"\.method[^\n]*\n\s*\.(?:registers|locals) \d+\n", m)
            if not head or not m.endswith(".end method\n"):
                raise SystemExit("unexpected method layout; not changed")
            body = m[head.end():-len(".end method\n")]
            new = head.group(0) + HOOK_START + body.rstrip("\n") + "\n" + HOOK_END + ".end method\n"
        os.makedirs(os.path.dirname(os.path.join(d, TARGET)), exist_ok=True)
        with open(src, "rb") as fs, open(os.path.join(d, TARGET), "wb") as dst:
            dst.write(fs.read())
    with open(p, "w", encoding="utf-8") as f:
        f.write(text.replace(m, new, 1))
    print(("restored: " if restore else "applied: ") + (", ".join(_others(d) + dex_contents(d)) or "-"))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="what DIR (a baksmali'd classes2.dex) has")
    c.add_argument("dir")
    a = sub.add_parser("apply", help="add (or with --restore remove) the class and the call")
    a.add_argument("dir")
    a.add_argument("--restore", action="store_true")
    a.add_argument("--version", type=int, default=VERSION, help=f"write this version (default {VERSION})")
    args = ap.parse_args(argv)
    if args.cmd == "check":
        return check(args.dir)
    return apply(args.dir, args.restore, args.version)


if __name__ == "__main__":
    sys.exit(main())
