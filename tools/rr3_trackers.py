#!/usr/bin/env python3
"""Switch off EA's leftover SDK trackers (issue #1193).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Every SDK EA shipped is still in the APK (analysis/apk-trackers.md). This
tool leaves the code in place and stops what it collects or sends, in two
places: the binary AndroidManifest.xml and a baksmali'd classes2.dex.
docs/trackers.md; every changed line in docs/details/trackers-details.md.

classes2.dex (`apply DIR`): only com/firemint/realracing/MainActivity.smali,
which no other dex tool changes (attest-dex, updater-dex, log-dex and
mobilenet-dex edit other classes), so it works before or after them.
Three parts (`--parts`, all by default):

  collect        `const/16 R, 0x0` before every call in MainActivity to
                 FirebaseCrashlytics.setCrashlyticsCollectionEnabled(Z),
                 FirebaseAnalytics.setAnalyticsCollectionEnabled(Z) and
                 FirebasePerformance.setPerformanceCollectionEnabled(Z)
                 (develified: 5 calls, in CheckInitialiseCrashlytics,
                 onCreate and OnLegalOptOutChanged). EA passes the lib's
                 isLegalUsageEnabled(), which overrides the manifest's
                 "collection_enabled=false"; now it is always false.
  remoteconfig   onCreate: FirebaseRemoteConfig.fetchAndActivate() is
                 replaced by Tasks.forException(new
                 UnsupportedOperationException()). The listener
                 (MainActivity$7) gets a failed task and calls
                 onFirebaseRemoteConfigFetched(false), the same as when
                 EA's Firebase project doesn't answer. No request to
                 firebaseremoteconfig.googleapis.com.
  installations  onCreate: FirebaseInstallations.getToken(true) is replaced
                 by Tasks.forException(new IllegalStateException()). The
                 listener (MainActivity$8) calls onFirebaseAuthTokenFetched("")
                 as on any failure. No request to
                 firebaseinstallations.googleapis.com from this call.

  The replaced call is kept in a "# was:" comment, so --restore puts it
  back. After a smali/baksmali round trip (comments gone) check and a
  second apply still recognise the patch by its instructions, but
  --restore can't rebuild the call: start again from the develified
  classes2.dex. collect restores after a round trip too.

AndroidManifest.xml (`manifest IN OUT`, IN a binary manifest or an APK):
  removes   <uses-permission> com.google.android.gms.permission.AD_ID and
            android.permission.ACCESS_ADSERVICES_AD_ID / _ATTRIBUTION /
            _TOPICS; the <meta-data> com.unity3d.services.core.
            configuration.AdsSdkInitializer inside androidx.startup's
            InitializationProvider (Unity Ads' start-up initializer).
  adds      <application> <meta-data> (boolean, copied from EA's own
            firebase_analytics_collection_enabled entry, after the last
            firebase_* entry):
              firebase_analytics_collection_deactivated      true
              firebase_performance_collection_deactivated    true
              google_analytics_adid_collection_enabled       false
              firebase_messaging_auto_init_enabled           false
              com.facebook.sdk.AdvertiserIDCollectionEnabled false
            An entry already there with another boolean value is set in
            place. New names are appended to the string pool (after the
            resource-mapped part). Works before or after
            rr3_updater_dex.py manifest and rr3_app_category.py apply.
  There is no manifest --restore: keep the original file.

Then assemble the dex folder (`smali a DIR -o classes2.dex`), put
classes2.dex and AndroidManifest.xml into the APK, zipalign and sign
(devel signs every APK we hand out). docs/build-pc.md.

Versions (dex_contents() reports "trackers-dex@vN=PARTS", manifest_contents()
"trackers-manifest@vN"; neither is in the lib, so rr3_build.py patches
can't see them and a build's builds.csv row names them by hand):
  v1  (issue #1193): first version.

Usage:
  rr3_trackers.py check DIR
  rr3_trackers.py apply DIR [--parts collect,remoteconfig,installations]
  rr3_trackers.py apply DIR --restore [--parts ...]
  rr3_trackers.py manifest-check MANIFEST|APK
  rr3_trackers.py manifest IN OUT
"""
import argparse
import hashlib
import os
import re
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rr3_axml as U  # noqa: E402  (binary XML helpers, #1376)

VERSION = 1
TAG_DEX = "trackers-dex"
TAG_MANIFEST = "trackers-manifest"
MAIN = os.path.join("com", "firemint", "realracing", "MainActivity.smali")
PARTS = ("collect", "remoteconfig", "installations")

# ---------- classes2.dex (smali) ----------

MARK = "# Project Resurrection (issue #1193)"
SETTERS = (
    "Lcom/google/firebase/crashlytics/FirebaseCrashlytics;->setCrashlyticsCollectionEnabled(Z)V",
    "Lcom/google/firebase/analytics/FirebaseAnalytics;->setAnalyticsCollectionEnabled(Z)V",
    "Lcom/google/firebase/perf/FirebasePerformance;->setPerformanceCollectionEnabled(Z)V",
)
_SET = "|".join(re.escape(s) for s in SETTERS)
SET_RE = re.compile(r"^    invoke-virtual \{(\w+), (\w+)\}, (?:" + _SET + r")\n", re.M)
COLLECT_HOOK = "    " + MARK + ": collection off\n    const/16 {reg}, 0x0\n\n"
COLLECT_DONE_RE = re.compile(
    r"^(?:    " + re.escape(MARK) + r"[^\n]*\n)?"
    r"    const/16 (\w+), 0x0\n\n"
    r"(    invoke-virtual \{\w+, \1\}, (?:" + _SET + r")\n)", re.M)

TASK = "Lcom/google/android/gms/tasks/Task;"
FAILED = """    {mark}: {what}; the listener gets a failed task
    # was: {was}
    new-instance {r}, {exc}

    invoke-direct {{{r}}}, {exc}-><init>()V

    invoke-static {{{r}}}, Lcom/google/android/gms/tasks/Tasks;->forException(Ljava/lang/Exception;){task}

    move-result-object {r}
"""
CALLS = {
    "remoteconfig": dict(
        what="no Remote Config fetch",
        exc="Ljava/lang/UnsupportedOperationException;",
        orig=re.compile(
            r"^    (invoke-virtual \{\w+\}, Lcom/google/firebase/remoteconfig/FirebaseRemoteConfig;"
            r"->fetchAndActivate\(\)" + re.escape(TASK) + r")\n\n"
            r"    move-result-object (\w+)\n", re.M)),
    "installations": dict(
        what="no Installations token request",
        exc="Ljava/lang/IllegalStateException;",
        orig=re.compile(
            r"^    (invoke-virtual \{\w+, \w+\}, Lcom/google/firebase/installations/FirebaseInstallations;"
            r"->getToken\(Z\)" + re.escape(TASK) + r")\n\n"
            r"    move-result-object (\w+)\n", re.M)),
}


def _done_re(exc):
    e = re.escape(exc)
    return re.compile(
        r"^(?:    " + re.escape(MARK) + r"[^\n]*\n)?"
        r"(?:    # was: ([^\n]*)\n)?"
        r"    new-instance (\w+), " + e + r"\n\n"
        r"    invoke-direct \{\2\}, " + e + r"-><init>\(\)V\n\n"
        r"    invoke-static \{\2\}, Lcom/google/android/gms/tasks/Tasks;->forException\(Ljava/lang/Exception;\)"
        + re.escape(TASK) + r"\n\n"
        r"    move-result-object \2\n", re.M)


for _c in CALLS.values():
    _c["done"] = _done_re(_c["exc"])


def _read(d):
    p = os.path.join(d, MAIN)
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


def _collect_state(text):
    """(patched, unpatched) setter calls."""
    done = len(COLLECT_DONE_RE.findall(text))
    return done, len(SET_RE.findall(text)) - done


def _call_state(text, part):
    c = CALLS[part]
    return len(c["done"].findall(text)), len(c["orig"].findall(text))


def state(d):
    """{part: (patched, unpatched)} for MainActivity.smali in DIR."""
    _p, text, _c = _read(d)
    out = {"collect": _collect_state(text)}
    for part in CALLS:
        out[part] = _call_state(text, part)
    return out


def _contents(st):
    have = [p for p in PARTS if st[p][0] and not st[p][1]]
    out = [f"{TAG_DEX}@v{VERSION}=" + "+".join(have)] if have else []
    if any(st[p][0] and st[p][1] for p in PARTS):
        out.append(f"{TAG_DEX}(incomplete)")
    return out


def dex_contents(d):
    return _contents(state(d))


def check(d):
    st = state(d)
    done, todo = st["collect"]
    print(f"collect: {done} of {done + todo} collection switches forced off")
    for part in CALLS:
        done, todo = st[part]
        print(f"{part}: " + ("replaced by a failed task" if done and not todo else
                             "original call" if todo and not done else
                             "not found" if not done and not todo else f"mixed ({done} replaced, {todo} not)"))
    print("contents: " + (", ".join(_contents(st)) or "-"))
    return 0


def _apply_collect(text):
    out, last = [], 0
    for m in SET_RE.finditer(text):
        if text.endswith(f"    const/16 {m.group(2)}, 0x0\n\n", 0, m.start()):
            continue                                    # already forced off
        out.append(text[last:m.start()] + COLLECT_HOOK.format(reg=m.group(2)))
        last = m.start()
    return "".join(out) + text[last:]


def _apply_call(text, part):
    c = CALLS[part]
    m = list(c["orig"].finditer(text))
    if len(m) > 1:
        raise SystemExit(f"{part}: the call is in {MAIN} {len(m)} times (expected 1); not changed")
    if not m:
        return text
    m = m[0]
    block = FAILED.format(mark=MARK, what=c["what"], was=m.group(1), r=m.group(2), exc=c["exc"], task=TASK)
    return text[:m.start()] + block + text[m.end():]


def _restore_call(text, part):
    c = CALLS[part]
    m = list(c["done"].finditer(text))
    if not m:
        return text
    m = m[0]
    was = m.group(1)
    if not was or not c["orig"].fullmatch(f"    {was}\n\n    move-result-object {m.group(2)}\n"):
        raise SystemExit(f"{part}: the replaced call isn't in a '# was:' comment (smali/baksmali round trip?); "
                         "start again from the develified classes2.dex; not changed")
    return text[:m.start()] + f"    {was}\n\n    move-result-object {m.group(2)}\n" + text[m.end():]


def apply(d, parts=PARTS, restore=False):
    p, text, crlf = _read(d)
    st = {"collect": _collect_state(text), **{k: _call_state(text, k) for k in CALLS}}
    for part in parts:
        if not any(st[part]):
            raise SystemExit(f"{part}: nothing to change in {MAIN} (not the develified MainActivity?); not changed")
    new = text
    for part in parts:
        if part == "collect":
            new = COLLECT_DONE_RE.sub(r"\2", new) if restore else _apply_collect(new)
        else:
            new = _restore_call(new, part) if restore else _apply_call(new, part)
    after = {"collect": _collect_state(new), **{k: _call_state(new, k) for k in CALLS}}
    for part in parts:
        if (after[part][0] if restore else after[part][1]):
            raise SystemExit(f"{part}: not fully {'restored' if restore else 'applied'}; not changed")
    if new != text:
        _write(p, new, crlf)
    print(("restored: " if restore else "applied: ") + (", ".join(_contents(after)) or "-"))
    return 0


# ---------- AndroidManifest.xml (binary XML) ----------

T_POOL, T_XML, T_START, T_END = U.T_POOL, U.T_XML, U.T_START, U.T_END
T_STRING, T_BOOL = 0x03, 0x12
REMOVE_PERMISSIONS = (
    "com.google.android.gms.permission.AD_ID",
    "android.permission.ACCESS_ADSERVICES_AD_ID",
    "android.permission.ACCESS_ADSERVICES_ATTRIBUTION",
    "android.permission.ACCESS_ADSERVICES_TOPICS",
)
STARTUP_PROVIDER = "androidx.startup.InitializationProvider"
REMOVE_INITIALIZERS = ("com.unity3d.services.core.configuration.AdsSdkInitializer",)
FLAGS = (
    ("firebase_analytics_collection_deactivated", True),
    ("firebase_performance_collection_deactivated", True),
    ("google_analytics_adid_collection_enabled", False),
    ("firebase_messaging_auto_init_enabled", False),
    ("com.facebook.sdk.AdvertiserIDCollectionEnabled", False),
)
TEMPLATE = "firebase_analytics_collection_enabled"


def attrs(d, o, strings):
    """[(offset, name, raw, type, data)] of the start tag at o."""
    ast, asz, cnt = struct.unpack_from("<HHH", d, o + 24)
    out = []
    for k in range(cnt):
        p = o + 16 + ast + k * asz
        _ns, an, raw, _vs, _z, vt, vd = struct.unpack_from("<iiiHBBI", d, p)
        out.append((p, strings[an] if 0 <= an < len(strings) else None, raw, vt, vd))
    return out


def attr(d, o, strings, name):
    a = [x for x in attrs(d, o, strings) if x[1] == name]
    return a[0] if len(a) == 1 else None


def android_name(d, o, strings):
    a = attr(d, o, strings, "name")
    return strings[a[4]] if a and a[3] == T_STRING and 0 <= a[4] < len(strings) else None


def tree(d):
    """(chunks, strings, elements); an element is a dict with tag, name,
    start/end chunk index, parent element and child count."""
    cs = U.chunks(d)
    if not cs or cs[0][0] != T_POOL or cs[0][1] != 8:
        raise SystemExit("expected the string pool right after the header; not changed")
    strings, _ = U.read_strings(d, 8)
    elems, stack = [], []
    for i, (t, o, _s) in enumerate(cs):
        if t == T_START:
            e = dict(i=i, o=o, tag=U.element_name(d, o, strings), name=android_name(d, o, strings),
                     parent=stack[-1] if stack else None, end=None, kids=0)
            if stack:
                stack[-1]["kids"] += 1
            elems.append(e)
            stack.append(e)
        elif t == T_END:
            if not stack:
                raise SystemExit("unbalanced end tag; not changed")
            stack.pop()["end"] = i
    if stack:
        raise SystemExit("unbalanced start tag; not changed")
    return cs, strings, elems


def _application(elems):
    apps = [e for e in elems if e["tag"] == "application" and e["parent"] and e["parent"]["tag"] == "manifest"]
    if len(apps) != 1:
        raise SystemExit(f"{len(apps)} <application> elements (expected 1); not changed")
    return apps[0]


def _flag_value(d, e, strings):
    a = attr(d, e["o"], strings, "value")
    if not a or a[3] != T_BOOL:
        return "?"
    return a[4] != 0


def manifest_state(d):
    """{'permissions': [present ones], 'initializers': [present ones],
    'flags': {name: True/False/None (absent)/'?' (not a boolean)}}."""
    _cs, strings, elems = tree(d)
    app = _application(elems)
    perms = [e["name"] for e in elems if e["tag"] == "uses-permission" and e["name"] in REMOVE_PERMISSIONS]
    inits = [e["name"] for e in elems if e["tag"] == "meta-data" and e["name"] in REMOVE_INITIALIZERS
             and e["parent"] and e["parent"]["tag"] == "provider" and e["parent"]["name"] == STARTUP_PROVIDER]
    flags = {}
    for name, _v in FLAGS:
        hit = [e for e in elems if e["tag"] == "meta-data" and e["parent"] is app and e["name"] == name]
        flags[name] = _flag_value(d, hit[0], strings) if hit else None
    return dict(permissions=perms, initializers=inits, flags=flags)


def _manifest_items(st):
    """(done, total) of the manifest's changes."""
    items = [p not in st["permissions"] for p in REMOVE_PERMISSIONS]
    items += [i not in st["initializers"] for i in REMOVE_INITIALIZERS]
    items += [st["flags"][n] is v for n, v in FLAGS]
    return sum(items), len(items)


def manifest_contents(d):
    st = manifest_state(d)
    done, total = _manifest_items(st)
    if done == total:
        return [f"{TAG_MANIFEST}@v{VERSION}"]
    added = sum(st["flags"][n] is v for n, v in FLAGS)
    return [f"{TAG_MANIFEST}(incomplete)"] if added else []


def manifest_apply(d):
    """The binary manifest d with the permissions and initializer removed and
    the flags set; returns (new manifest, list of what changed)."""
    cs, strings, elems = tree(d)
    app = _application(elems)
    drop, notes = set(), []
    for e in elems:
        perm = e["tag"] == "uses-permission" and e["parent"] and e["parent"]["tag"] == "manifest" \
            and e["name"] in REMOVE_PERMISSIONS
        init = e["tag"] == "meta-data" and e["name"] in REMOVE_INITIALIZERS and e["parent"] \
            and e["parent"]["tag"] == "provider" and e["parent"]["name"] == STARTUP_PROVIDER
        if perm or init:
            if e["kids"] or e["end"] != e["i"] + 1:
                raise SystemExit(f"<{e['tag']}> {e['name']} has children; not changed")
            drop.update((e["i"], e["end"]))
            notes.append(f"removed <{e['tag']}> {e['name']}")
    # boolean <meta-data> under <application> to copy
    kids = [e for e in elems if e["tag"] == "meta-data" and e["parent"] is app]

    def plain_bool(e):
        a = attrs(d, e["o"], strings)
        return (e["end"] == e["i"] + 1 and len(a) == 2 and a[0][1] == "name" and a[0][3] == T_STRING
                and a[1][1] == "value" and a[1][3] == T_BOOL)
    tmpl = [e for e in kids if e["name"] == TEMPLATE and plain_bool(e)] or [e for e in kids if plain_bool(e)]
    patch, add = {}, []
    for name, val in FLAGS:
        hit = [e for e in kids if e["name"] == name]
        if len(hit) > 1:
            raise SystemExit(f"<meta-data> {name} is there {len(hit)} times; not changed")
        if hit:
            if not plain_bool(hit[0]):
                raise SystemExit(f"<meta-data> {name} is there but not a plain boolean; not changed")
            if _flag_value(d, hit[0], strings) is not val:
                patch[hit[0]["i"]] = val
                notes.append(f"set <meta-data> {name} = {str(val).lower()}")
        else:
            add.append((name, val))
    if add and not tmpl:
        raise SystemExit("no boolean <meta-data> under <application> to copy; not changed")
    new_strings = [n for n, _v in add if n not in strings]
    index = {s: i for i, s in enumerate(strings)}
    for k, s in enumerate(new_strings):
        index[s] = len(strings) + k
    added = b""
    if add:
        t = tmpl[0]
        start = bytearray(d[t["o"]:t["o"] + cs[t["i"]][2]])
        end = d[cs[t["end"]][1]:cs[t["end"]][1] + cs[t["end"]][2]]
        name_p, value_p = (a[0] - t["o"] for a in attrs(d, t["o"], strings))
        for name, val in add:
            struct.pack_into("<i", start, name_p + 8, index[name])        # raw value
            struct.pack_into("<I", start, name_p + 16, index[name])       # typed value data
            struct.pack_into("<I", start, value_p + 16, 0xFFFFFFFF if val else 0)
            added += bytes(start) + end
            notes.append(f"added <meta-data> {name} = {str(val).lower()}")
        fb = [e for e in kids if e["name"] and e["name"].startswith("firebase_") and e["end"] == e["i"] + 1]
        after = (fb[-1] if fb else t)["end"]
    else:
        after = None
    if not notes:
        return d, []
    body = b""
    for i, (ty, o, s) in enumerate(cs):
        if i == 0:
            body += U.pool_add(d, o, s, new_strings) if new_strings else d[o:o + s]
            continue
        if i in drop:
            continue
        chunk = bytearray(d[o:o + s])
        if i in patch:
            vp = attr(d, o, strings, "value")[0] - o
            struct.pack_into("<I", chunk, vp + 16, 0xFFFFFFFF if patch[i] else 0)
        body += bytes(chunk)
        if i == after:
            body += added
    out = struct.pack("<HHI", T_XML, 8, 8 + len(body)) + body
    # read back: every change there, every other element kept
    done, total = _manifest_items(manifest_state(out))
    if done != total:
        raise SystemExit("the written manifest doesn't read back with every change; not written")
    _c2, s2, e2 = tree(out)
    if len(e2) != len(elems) - len(drop) // 2 + len(add):
        raise SystemExit("element count after the change is wrong; not written")
    if s2[:len(strings)] != strings:
        raise SystemExit("existing strings changed; not written")
    return out, notes


def manifest_check(path):
    d = U.read_manifest(path)
    st = manifest_state(d)
    for p in REMOVE_PERMISSIONS:
        print(f"uses-permission {p}: " + ("present" if p in st["permissions"] else "removed"))
    for i in REMOVE_INITIALIZERS:
        print(f"startup initializer {i}: " + ("present" if i in st["initializers"] else "removed"))
    for n, v in FLAGS:
        have = st["flags"][n]
        shown = "absent" if have is None else "not a boolean" if have == "?" else str(have).lower()
        print(f"meta-data {n}: {shown}" + ("" if have is v else f" (want {str(v).lower()})"))
    print("contents: " + (", ".join(manifest_contents(d)) or "-"))
    print(f"md5 {hashlib.md5(d).hexdigest()}")
    done, total = _manifest_items(st)
    return 0 if done == total else 1


def manifest(src, dst):
    d = U.read_manifest(src)
    out, notes = manifest_apply(d)
    with open(dst, "wb") as f:
        f.write(out)
    print("\n".join(notes) if notes else "every change already there; written unchanged")
    print(f"wrote {dst} ({len(out)} bytes, md5 {hashlib.md5(out).hexdigest()})")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="what DIR (a baksmali'd classes2.dex) has")
    c.add_argument("dir")
    a = sub.add_parser("apply", help="change (or with --restore put back) MainActivity in DIR")
    a.add_argument("dir")
    a.add_argument("--parts", default=",".join(PARTS), help="comma list of " + ", ".join(PARTS))
    a.add_argument("--restore", action="store_true")
    mc = sub.add_parser("manifest-check", help="what a binary AndroidManifest.xml (or an APK's) has")
    mc.add_argument("file")
    m = sub.add_parser("manifest", help="write OUT: IN's manifest with the trackers switched off")
    m.add_argument("src")
    m.add_argument("dst")
    args = ap.parse_args(argv)
    if args.cmd == "check":
        return check(args.dir)
    if args.cmd == "apply":
        parts = [p.strip() for p in args.parts.split(",") if p.strip()]
        bad = [p for p in parts if p not in PARTS]
        if bad or not parts:
            raise SystemExit(f"unknown part(s) {', '.join(bad) or '(none)'}; parts: {', '.join(PARTS)}")
        return apply(args.dir, parts, args.restore)
    if args.cmd == "manifest-check":
        return manifest_check(args.file)
    return manifest(args.src, args.dst)


if __name__ == "__main__":
    sys.exit(main())
