#!/usr/bin/env python3
"""Checks tools/rr3_log_dex.py v2 (issue #904, the game log) on made-up
inputs (no game files):

- the shipped PrrLog.smali is version 1 (CLASS_MD5), one class (no inner
  classes), with the Java source's version, folder and file names, the
  2 MB cut-off, the Android calls (logcat with --pid, exit reasons, trace
  stream, media dirs, MediaStore Downloads) and the SDK checks (29, 30);
- dex, on a develified-style GetDeviceMacAddress() (no label): apply puts
  the call first in its own try/catch and the class byte for byte;
  contents "log-dex@v2"; apply twice changes nothing; --restore gives the
  method back byte for byte and removes the class;
- with the signature label, attest-dex v5 and updater-dex v1 (`--version 1`:
  v2 also hooks CC_Component, which this folder lacks): apply after
  them keeps their hooks; contents "sig-label, attest-dex@v5,
  updater-dex@v1, log-dex@v2"; each tool's --restore still works with the
  others in place;
- the same with updater-dex v3 (a folder that also has CC_Component's
  staticStartActivity()), as the next build carries it, in both apply
  orders (log-dex before or after updater-dex): every hook survives the
  others, contents "sig-label, attest-dex@v5, updater-dex@v3, log-dex@v2",
  and each --restore, in either order, leaves the others and ends with
  both files as they started;
- --version 1 writes v1's class (PrrLog-v1.smali), which check reads as
  "log-dex@v1"; v2's class has messageStart (masking checks the message
  only), v1's doesn't;
- a changed class reads as "log-dex(incomplete)";
- #1353: the test needs only rr3_log_dex.py and rr3_dex_common.py (the
  helpers shared with attest-dex); the cases with attest-dex and
  updater-dex run when rr3_attest_dex.py and rr3_updater_dex.py are next
  to it (skipped otherwise, with a note);
- if javac is installed: tools/tests/log-dex/com/prr/PrrLogCheck.java runs
  PrrLog's masking and folding on the JVM (skipped otherwise, with a note).

Usage: python3 tools/tests/rr3_log_dex_test.py
"""
import contextlib
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(HERE, "..")
sys.path.insert(0, TOOLS)
import rr3_dex_common as C  # noqa: E402
import rr3_log_dex as L  # noqa: E402
if all(os.path.isfile(os.path.join(TOOLS, f)) for f in ("rr3_attest_dex.py", "rr3_updater_dex.py")):
    import importlib                                # #1353: the other dex tools are optional here
    A, U = importlib.import_module("rr3_attest_dex"), importlib.import_module("rr3_updater_dex")
else:
    A = U = None

DOC = os.path.join(TOOLS, "..", "docs", "details", "apk-signature-label-details.md")
LABEL = re.search(r"```smali\n(\.method public static GetDeviceMacAddress.*?\.end method\n)```",
                  open(DOC, encoding="utf-8").read(), re.S).group(1)
PLAIN = """.method public static GetDeviceMacAddress()Ljava/lang/String;
    .registers 1

    const-string v0, "02:00:00:00:00:00"

    return-object v0
.end method
"""
CLASS_HEAD = ".class public Lcom/firemonkeys/cloudcellapi/util/GetInfo;\n.super Ljava/lang/Object;\n\n"
CONN = """.class public Lcom/firemonkeys/cloudcellapi/HttpThread;
.super Ljava/lang/Thread;

.method public GetHttpConnection(Ljava/net/URL;)Ljava/net/HttpURLConnection;
    .registers 6

    invoke-virtual {p1}, Ljava/net/URL;->openConnection()Ljava/net/URLConnection;

    move-result-object p1

    check-cast p1, Ljava/net/HttpURLConnection;

    const-string v1, "User-Agent"

    sget-object v2, Lcom/firemonkeys/cloudcellapi/HttpRequest;->s_userAgent:Ljava/lang/String;

    invoke-virtual {p1, v1, v2}, Ljava/net/URLConnection;->addRequestProperty(Ljava/lang/String;Ljava/lang/String;)V

    return-object p1
.end method
"""


def folder(method):
    d = tempfile.mkdtemp()
    p = os.path.join(d, C.GETINFO)
    os.makedirs(os.path.dirname(p))
    with open(p, "w", encoding="utf-8") as f:
        f.write(CLASS_HEAD + method)
    with open(os.path.join(d, C.HTTPTHREAD), "w", encoding="utf-8") as f:
        f.write(CONN)
    return d, p


def run(mod, *argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        try:
            code = mod.main(list(argv))
        except SystemExit as e:
            code = e.code
    return code, out.getvalue()


def read(p):
    return open(p, encoding="utf-8").read()


# --- the shipped class ---------------------------------------------------------
SRC = os.path.join(TOOLS, "log-dex", "src", "com", "prr", "PrrLog.java")
smali = read(L.CLASS_SMALI)
java = read(SRC)
assert C.md5(L.CLASS_SMALI) == L.CLASS_MD5, "PrrLog.smali changed: new version and CLASS_MD5"
assert smali.startswith(".class public final Lcom/prr/PrrLog;\n.super Ljava/lang/Object;")
assert ".implements Ljava/lang/Runnable;" in smali
assert "Lcom/prr/PrrLog$" not in smali, "one class: rr3_log_dex.py copies one file"
assert f"public static final int VERSION = {L.VERSION};" in java and \
    f".field public static final VERSION:I = {hex(L.VERSION)}" in smali
for s in ('"prr-log"', '"rr3-log"', '"rr3-crash-"', '"Download/RR3/"', '"prr_log.dat"', '"prr_secret.dat"',
          '"prr_att.dat"', '"logcat"', '"--pid="', '"threadtime"', '"main,system,crash"', '"tombstone.pb"',
          '"anr-trace.txt"', '"report.txt"', '"session-log.txt"', '"application/zip"', '"relative_path"',
          '"is_pending"', '"android_id"', '"CRASH_NATIVE"', '"LOW_MEMORY"'):
    assert s in smali, s
assert "static final long CUT_OFF = 2L * 1024 * 1024;" in java and "0x200000" in smali, "2 MB cut-off"
for s in ("Landroid/app/ActivityManager;->getHistoricalProcessExitReasons(Ljava/lang/String;II)Ljava/util/List;",
          "Landroid/app/ApplicationExitInfo;->getTraceInputStream()Ljava/io/InputStream;",
          "Landroid/app/ApplicationExitInfo;->getReason()I",
          "->getExternalMediaDirs()[Ljava/io/File;",
          "Landroid/provider/MediaStore$Downloads;->EXTERNAL_CONTENT_URI:Landroid/net/Uri;",
          "Landroid/content/ContentResolver;->insert(Landroid/net/Uri;Landroid/content/ContentValues;)Landroid/net/Uri;",
          "Landroid/os/Process;->myPid()I",
          "Ljava/lang/Runtime;->exec([Ljava/lang/String;)Ljava/lang/Process;",
          "Lcom/firemonkeys/cloudcellapi/CC_Component;->GetActivity()Landroid/app/Activity;",
          "Ljava/util/zip/ZipOutputStream;",
          "Landroid/os/Build$VERSION;->SDK_INT:I"):
    assert s in smali, s
for n in ("0x1d", "0x1e"):                          # SDK 29 (Downloads), 30 (exit reasons) stay run-time reads
    assert re.search(r"const/16 \w+, " + n + r"\n", smali), n

# --- dex: develified-style method (no label) -------------------------------------
d, p = folder(PLAIN)
orig = read(p)
code, out = run(L, "check", d)
assert code == 0 and "contents: -" in out, out
code, out = run(L, "apply", d)
assert code == 0 and "applied: log-dex@v2" in out, out
assert open(os.path.join(d, L.TARGET), "rb").read() == open(L.CLASS_SMALI, "rb").read()
text = read(p)
m = C.method(text)
assert m.startswith(".method public static GetDeviceMacAddress()Ljava/lang/String;\n    .registers 1\n"
                    + L.HOOK_START), m
assert m.endswith(L.HOOK_END + ".end method\n"), m[-200:]
assert 'const-string v0, "02:00:00:00:00:00"' in m
assert L.dex_contents(d) == ["log-dex@v2"]
assert run(L, "apply", d)[0] == 0 and read(p) == text, "apply twice: no change"
code, out = run(L, "apply", d, "--restore")
assert code == 0 and "restored: -" in out, out
assert read(p) == orig and not os.path.exists(os.path.join(d, L.TARGET))
assert run(L, "apply", d, "--version", "9")[0] != 0

COMPONENT = """.class public Lcom/firemonkeys/cloudcellapi/CC_Component;
.super Ljava/lang/Object;


.method public static staticStartActivity(Landroid/content/Intent;)V
    .registers 4

    invoke-static {}, Lcom/firemonkeys/cloudcellapi/CC_Component;->GetActivity()Landroid/app/Activity;

    move-result-object v0

    if-eqz v0, :cond_0

    invoke-virtual {v0, p0}, Landroid/app/Activity;->startActivity(Landroid/content/Intent;)V

    :cond_0
    return-void
.end method
"""

if A is None:
    print("rr3_attest_dex.py / rr3_updater_dex.py not here: the cases with attest-dex and updater-dex skipped")
else:
    # --- dex: with the label, attest-dex v4 and updater-dex v1 ----------------------
    d, p = folder(LABEL)
    assert run(A, "apply", d)[0] == 0 and run(U, "apply", d, "--version", "1")[0] == 0
    before = read(p)
    code, out = run(L, "apply", d)
    assert code == 0 and "applied: sig-label, attest-dex@v5, updater-dex@v1, log-dex@v2" in out, out
    m = C.method(read(p))
    assert m.count(L.HOOK_START) == 1 and U.HOOK_START in m and A.HOOK_START in m
    assert m.index(L.HOOK_START) < m.index(U.HOOK_START) < m.index(A.HOOK_START), "our call first"
    code, out = run(L, "check", d)
    assert "contents: sig-label, attest-dex@v5, updater-dex@v1, log-dex@v2" in out, out
    assert run(U, "check", d)[0] == 0 and A.dex_contents(d) == ["sig-label", "attest-dex@v5"]
    # the others' restores with ours in place, then ours
    assert run(U, "apply", d, "--restore")[0] == 0 and U.dex_contents(d) == []
    assert run(A, "apply", d, "--restore")[0] == 0 and A.dex_contents(d) == ["sig-label"]
    assert L.dex_contents(d) == ["log-dex@v2"]
    assert run(L, "apply", d, "--restore")[0] == 0 and L.dex_contents(d) == []
    assert C.method(read(p)) == C.method(CLASS_HEAD + LABEL), "back to the label alone"
    # ours restored first, the others stay
    d, p = folder(LABEL)
    assert run(A, "apply", d)[0] == 0 and run(U, "apply", d, "--version", "1")[0] == 0
    before = read(p)
    assert run(L, "apply", d)[0] == 0 and run(L, "apply", d, "--restore")[0] == 0 and read(p) == before

    # --- dex: with the label, attest-dex v4 and updater-dex v2 (the next build) -----
    ALL4 = "sig-label, attest-dex@v5, updater-dex@v3, log-dex@v2"
    for log_first in (False, True):
        d, p = folder(LABEL)
        comp = os.path.join(d, U.COMPONENT)
        with open(comp, "w", encoding="utf-8") as f:
            f.write(COMPONENT)
        assert run(A, "apply", d)[0] == 0
        order = [(L, ()), (U, ())] if log_first else [(U, ()), (L, ())]
        for tool, extra in order:
            code, out = run(tool, "apply", d, *extra)
            assert code == 0, (tool.__name__, out)
        code, out = run(L, "check", d)
        assert f"contents: {ALL4}" in out, (log_first, out)
        code, out = run(U, "check", d)
        assert code == 0 and "intercept() call in staticStartActivity: yes" in out and f"contents: {ALL4.rsplit(', ', 1)[0]}" in out, out
        m = C.method(read(p))
        assert m.count(L.HOOK_START) == 1 and m.count(U.HOOK_START) == 1 and m.count(A.HOOK_START) == 1, "every hook once"
        assert m.index(U.HOOK_START) < m.index(A.HOOK_START) and m.index(L.HOOK_START) < m.index(A.HOOK_START)
        assert U.start_method(read(comp)).count(U.ICALL) == 1 and L.HOOK_START not in read(comp)
        full_get, full_comp = read(p), read(comp)
        # each tool's restore with the other two in place, in both orders; then back to the start
        for first, second in ((U, L), (L, U)):
            assert run(first, "apply", d, "--restore")[0] == 0
            left = A.dex_contents(d) + U.dex_contents(d) + L.dex_contents(d)
            gone = "updater-dex@v3" if first is U else "log-dex@v2"
            assert gone not in left and len(left) == 3, (first.__name__, left)
            assert (U.intercepted(d) is False) == (first is U), "updater's restore takes its intercept() call too"
            assert run(second, "apply", d, "--restore")[0] == 0
            assert A.dex_contents(d) == ["sig-label", "attest-dex@v5"] and U.dex_contents(d) == [] and L.dex_contents(d) == []
            assert read(comp) == COMPONENT, "staticStartActivity() back byte for byte"
            for tool, extra in order:                   # again, for the other restore order
                assert run(tool, "apply", d, *extra)[0] == 0
            assert read(p) == full_get and read(comp) == full_comp, "re-applied as before"
        assert run(A, "apply", d, "--restore")[0] == 0, "attest-dex's restore with both others in place"
        assert A.dex_contents(d) == ["sig-label"] and U.dex_contents(d) == ["updater-dex@v3"] and L.dex_contents(d) == ["log-dex@v2"]
        assert run(U, "apply", d, "--restore")[0] == 0 and run(L, "apply", d, "--restore")[0] == 0
        assert C.method(read(p)) == C.method(CLASS_HEAD + LABEL) and read(comp) == COMPONENT, "back to the label alone"

# v1 still written with --version 1 and recognised
d1, p1 = folder(PLAIN)
code, out = run(L, "apply", d1, "--version", "1")
assert code == 0 and "applied: log-dex@v1" in out, out
assert open(os.path.join(d1, L.TARGET), "rb").read() == open(L.CLASSES[1][0], "rb").read()
code, out = run(L, "apply", d1)
assert code == 0 and "applied: log-dex@v2" in out, "v2 over v1: class replaced, hook kept once"
assert C.method(read(p1)).count(L.HOOK_START) == 1
assert C.md5(L.CLASSES[1][0]) == L.CLASSES[1][1]
assert "messageStart(Ljava/lang/String;)I" in smali and "messageStart" not in read(L.CLASSES[1][0])
assert '"debug_menu_settings.dat"' in smali and "logOffFlag([B)Z" in smali, "v2 reads the debug menu's PRR > Log"
assert "debug_menu_settings" not in read(L.CLASSES[1][0])
# a class someone changed
d, p = folder(LABEL)
if A is not None:
    assert run(A, "apply", d)[0] == 0 and run(U, "apply", d, "--version", "1")[0] == 0
assert run(L, "apply", d)[0] == 0
with open(os.path.join(d, L.TARGET), "a") as f:
    f.write("# x\n")
assert L.dex_contents(d) == ["log-dex(incomplete)"]
# not a baksmali folder
code, out = run(L, "check", tempfile.mkdtemp())
assert code and "not found" in str(code), code

# --- masking on the JVM (needs javac) ---------------------------------------------
javac, java_bin = shutil.which("javac"), shutil.which("java")
if javac and java_bin:
    b = tempfile.mkdtemp()
    stubs = [os.path.join(r, f) for r, _d, fs in os.walk(os.path.join(TOOLS, "log-dex", "stubs")) for f in fs]
    check = os.path.join(HERE, "log-dex", "com", "prr", "PrrLogCheck.java")
    subprocess.run([javac, "-nowarn", "--release", "8", "-d", b] + stubs + [SRC, check],
                   check=True, capture_output=True)
    r = subprocess.run([java_bin, "-cp", b, "com.prr.PrrLogCheck"], capture_output=True, text=True)
    assert r.returncode == 0 and "PrrLogCheck: ok" in r.stdout, r.stdout + r.stderr
    print("PrrLogCheck (JVM): ok")
else:
    print("note: javac not found, PrrLog's masking not run (tools/tests/log-dex/com/prr/PrrLogCheck.java)")

print("rr3_log_dex_test: ok")
