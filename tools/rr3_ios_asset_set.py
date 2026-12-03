#!/usr/bin/env python3
"""Build the iPhones' asset update folder (CC's --asset-update-ios DIR)
from Android's (CC's --asset-update DIR, `assets/` on the box), so an i15
iPhone gets what Android b61/b62 get. Guide: docs/ios-asset-set.md; every
rule and file: docs/details/ios-asset-set-details.md.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Only iOS builds with `asset-path` (rr3_ios_asset_path.py, #401; i15 on)
can install an asset update; older ones never fetch it.

Set v1 (2026-11-26), the rules, in order:
  1. Every file of the Android set is copied, except Android's GPU texture
     variants (*.etc.dds[.z], *.atc.dds[.z], *.dxt.dds[.z]): an iPhone's
     atlases and texture lookups name only .ptc.pvr (and .rgb.pvr), so it
     never asks for them (today: 159 of the 212 flag-vinyl images; their
     .ptc.pvr.z twins stay). Everything else is the same file for iOS,
     events.dat included (i09+ builds skip LTS without iOS art in the lib,
     `lts-filter`).
  2. Our files (OURS, md5s below) are added, or replace the Android set's
     copy: the OMP league card data v10 (PRR_OMPLeagueCard.gui, the ROOMS
     tab bar PRR_OMPTopBar.gui, EA's 2018 OMP atlas at 960x640;
     rr3_omp_leaguecard_data.py v10; i15's omp-leaguecard@v7), the PRR
     tile's six common/maintainance files (rr3_prr_tile_data.py v4;
     prr-tile@v1) and the gearbox's DisplayMenu.gui (mods/rr3_gearbox.py
     gui; gearbox@v2).
  3. Every sprites.android.atlas without a sprites.ios.atlas beside it
     gets one: rr3_ios_packs.py's rule (texture_formats ".ptc.pvr .atc.dds
     .dxt.dds .etc.dds" -> ".ptc.pvr"); an index that says ".rgb.pvr" is
     the same bytes. Any other index is refused.
  4. Required (from the Android set, not in the repo): the old soundtrack
     (debug-menu settings v12 on i15): the 13 audio/music/2013/*.mp3,
     audio/music/LoadingScreen_EA.mp3 and #207's Menu_Music.mp3 and
     LoadingScreen.mp3, each with the md5 in MUSIC. Missing or different:
     refused (--allow-missing builds anyway and says so).

Usage:
  rr3_ios_asset_set.py ours OUT
      write only our files (needs the repo's game/ data, cairosvg) and
      check them against OURS; for a box without the repo
  rr3_ios_asset_set.py build ANDROID_DIR OUT [--ours DIR] [--allow-missing]
                                             [--manifest FILE]
      OUT must not exist (or be empty). --ours: take our files from DIR
      (made by `ours`, md5-checked) instead of building them
  rr3_ios_asset_set.py check OUT [--android ANDROID_DIR]
      the rules on OUT; with --android, OUT must be exactly what `build`
      would write from it
  rr3_ios_asset_set.py plan ANDROID_DIR
      what `build` would do with each file, nothing written

Each command prints the set's files with md5s and the list md5 CC will
log as "asset update ios <md5>" (the same list CC builds: FMASZ1 + zlib
level 9; another zlib version may give another list md5, the file md5s
stay). Nothing is written inside OUT besides the set: CC serves every
file in it.
"""
import argparse
import hashlib
import os
import shutil
import sys
import tempfile
import zlib

VERSION = 1
VERSIONS = (1,)

HERE = os.path.dirname(os.path.abspath(__file__))

# Rule 1: Android-only GPU texture variants (asset-download.md 9.2; iOS: ios-binary.md).
ANDROID_ONLY_EXT = tuple(f".{g}.dds{z}" for g in ("etc", "atc", "dxt") for z in (".z", ""))

# Rule 2: our files, game path -> (md5, source). Set v1's.
CARD = "rr3_omp_leaguecard_data.py v10"
TILE = "rr3_prr_tile_data.py v4"
GEAR = "mods/rr3_gearbox.py gui (v1 file)"
OURS = {
    "gui/processed/online_multiplayer/PRR_OMPLeagueCard.gui": ("8ecc6989fee6e7ffe3c1f30de2bae225", CARD),
    "gui/processed/online_multiplayer/PRR_OMPTopBar.gui": ("9e9c41e51144c8f175af1e94aa7c3b4f", CARD),
    "gui_assets/960x640/online_multiplayer/sprites.android.atlas": ("dedb5b4ca0f099ba0d9fdd7b8a130ef5", CARD),
    "gui_assets/960x640/online_multiplayer/sprites_0.rgb.pvr.z": ("1175f29515064166060c726af36031b9", CARD),
    "gui_assets/960x640/common/maintainance/sprites_0.rgb.pvr.z": ("2c6d048f00c821429f98649291c7c371", TILE),
    "gui_assets/960x640/common/maintainance/sprites.android.atlas": ("e85ca8af20942af1d1986cb2ff5fb7be", TILE),
    "gui_assets/960x640/common/maintainance/sprites.ios.atlas": ("e85ca8af20942af1d1986cb2ff5fb7be", TILE),
    "gui_assets/2048x1536/common/maintainance/sprites_0.rgb.pvr.z": ("cea12fc78bc53f88247e6da0488c123e", TILE),
    "gui_assets/2048x1536/common/maintainance/sprites.android.atlas": ("5adb9f4a17bc1fea48fb00306e4d168f", TILE),
    "gui_assets/2048x1536/common/maintainance/sprites.ios.atlas": ("5adb9f4a17bc1fea48fb00306e4d168f", TILE),
    "gui/processed/DisplayMenu.gui": ("71c4ff842a19708d8c0bd2c34e8c5544", GEAR),
}

# Rule 3 (= ios/tools/rr3_ios_packs.py to_ios_atlas; the test checks they agree).
ATLAS_ANDROID = b'texture_formats=".ptc.pvr .atc.dds .dxt.dds .etc.dds"'
ATLAS_IOS = b'texture_formats=".ptc.pvr"'
ATLAS_RGB = b'texture_formats=".rgb.pvr"'
ANDROID_ATLAS = "sprites.android.atlas"
IOS_ATLAS = "sprites.ios.atlas"

# Rule 4: analysis/music-switch.md 6.1 / 6.3 (#1030) and #207.
MUSIC = {
    "audio/music/2013/Cern_Insignificance.mp3": "31717c8042a5b0e8ef2291870a033a98",
    "audio/music/2013/Cut_Copy_Take_Me_Over_Mylo_Remix.mp3": "e8e96ad870852cfd620ef7b342d296e5",
    "audio/music/2013/HxdB_3rdeye_Transpacific.mp3": "25dc9c2bdf4a063acf1582b34f4c4945",
    "audio/music/2013/Joelistics_Modern_World_Inst.mp3": "7bbe20a54b5bb4c84f9fe8ee5d338bcb",
    "audio/music/2013/Johnathan_Boulet_Youre_A_Animal_Inst.mp3": "0bddda4dff3737d8405621c9eef7a843",
    "audio/music/2013/Midnight_Juggernauts_Road_To_Recovery_Inst.mp3": "189c728bfc65ee8a04cf22cc7ce8b6ab",
    "audio/music/2013/Oplympic_Ayers_Lose_You_Inst.mp3": "a887101761fc2a47be660511a3faa7c9",
    "audio/music/2013/Rusko_Everyday_Netsky_Remix.mp3": "abbea0f9aac7c7305b8d44fbf9336d18",
    "audio/music/2013/Strange_Talk_Eskimo_Boy_Inst.mp3": "598e422dabb92ac276215d4b2888d04e",
    "audio/music/2013/Triage_and_Chewie_Tesseract.mp3": "2f26c264da3fe0e659ca226e54447592",
    "audio/music/2013/Van_She_Strangers_Inst.mp3": "609c503390cd932341d587120cd2cd9c",
    "audio/music/2013/Worlds_End_Press_Second_Day_Uptown_Inst.mp3": "e0030495433b758ddd202e5119bc09ff",
    "audio/music/2013/IntroCinematic.mp3": "a0031fbb70b403a42d449aeae4035c21",
    "audio/music/LoadingScreen_EA.mp3": "d093effbf49aff78d89691650bcc90da",
    "audio/music/Menu_Music.mp3": "ee31377d4fdefaa290bd193e27c08aef",
    "audio/music/LoadingScreen.mp3": "c77e6fed42fd70793a2fe70c2681a510",
}


class SetError(Exception):
    pass


def md5(data):
    return hashlib.md5(data).hexdigest()


def read_tree(root):
    """{game path ('a/b.c', no leading /): bytes} of every file under root."""
    out = {}
    for d, _dirs, names in os.walk(root):
        for n in names:
            full = os.path.join(d, n)
            out[os.path.relpath(full, root).replace(os.sep, "/")] = open(full, "rb").read()
    return out


def ios_atlas(android):
    """Rule 3: the iOS index of an Android one."""
    if ATLAS_ANDROID in android:
        return android.replace(ATLAS_ANDROID, ATLAS_IOS)
    if ATLAS_RGB in android:
        return android
    raise SetError("unexpected texture_formats (neither Android's four nor .rgb.pvr)")


def build_ours():
    """Rule 2's files, built with the repo's tools (game/ data needed)."""
    sys.path.insert(0, HERE)
    sys.path.insert(0, os.path.join(HERE, "mods"))
    import rr3_nct
    import rr3_omp_leaguecard_data as card
    import rr3_prr_tile_data as tile
    import rr3_gearbox as gear
    files = {}
    cfiles, _layout = card.outputs(rr3_nct.read_lib(card.DEVELIFIED), 10)
    files.update(cfiles)
    tfiles, _images = tile.outputs(4)
    files.update(tfiles)
    with tempfile.TemporaryDirectory() as t:
        dst = gear.build_gui(t)
        files[gear.GUI_PATH + gear.GUI_NAME] = open(dst, "rb").read()
    return {k.replace(os.sep, "/"): v for k, v in files.items()}


def check_ours(files, where):
    """Our files must be exactly OURS."""
    bad = []
    for p, (m, src) in OURS.items():
        if p not in files:
            bad.append(f"{p}: missing ({src})")
        elif md5(files[p]) != m:
            bad.append(f"{p}: md5 {md5(files[p])}, set v{VERSION} has {m} ({src})")
    extra = sorted(set(files) - set(OURS))
    bad += [f"{p}: not one of our files" for p in extra]
    if bad:
        raise SetError(f"{where}: not set v{VERSION}'s own files:\n  " + "\n  ".join(bad))


def plan(android, ours):
    """(ios files {path: bytes}, actions [(path, action)], problems [text])."""
    out, actions, problems = {}, [], []
    for p in sorted(android):
        if p.endswith(ANDROID_ONLY_EXT):
            actions.append((p, "dropped (Android GPU variant)"))
        elif p in ours:
            same = md5(android[p]) == md5(ours[p])
            actions.append((p, "same (= ours)" if same else "replaced (ours)"))
        else:
            out[p] = android[p]
            actions.append((p, "same"))
    for p in sorted(ours):
        out[p] = ours[p]
        if p not in android:
            actions.append((p, "added (ours)"))
    for p in sorted(out):
        if p.split("/")[-1] != ANDROID_ATLAS:
            continue
        twin = p[: -len(ANDROID_ATLAS)] + IOS_ATLAS
        if twin in out:
            continue
        try:
            out[twin] = ios_atlas(out[p])
            actions.append((twin, "added (iOS index of " + p.split("/", 1)[1] + ")"))
        except SetError as e:
            problems.append(f"{p}: {e}")
    for p, m in MUSIC.items():
        if p not in out:
            problems.append(f"{p}: missing (old soundtrack)")
        elif md5(out[p]) != m:
            problems.append(f"{p}: md5 {md5(out[p])}, expected {m} (old soundtrack)")
    return out, sorted(actions), problems


def rules(files):
    """Problems of a set as it is (no Android set needed)."""
    problems = []
    for p in sorted(files):
        if p.endswith(ANDROID_ONLY_EXT):
            problems.append(f"{p}: Android GPU variant in the iOS set")
        if p.split("/")[-1] == ANDROID_ATLAS:
            twin = p[: -len(ANDROID_ATLAS)] + IOS_ATLAS
            if twin not in files:
                problems.append(f"{twin}: missing (iPhones read the .ios.atlas)")
            else:
                try:
                    if files[twin] != ios_atlas(files[p]):
                        problems.append(f"{twin}: not the iOS index of {p}")
                except SetError as e:
                    problems.append(f"{p}: {e}")
    for p, (m, src) in OURS.items():
        if p not in files:
            problems.append(f"{p}: missing ({src})")
        elif md5(files[p]) != m:
            problems.append(f"{p}: md5 {md5(files[p])}, set v{VERSION} has {m} ({src})")
    for p, m in MUSIC.items():
        if p not in files:
            problems.append(f"{p}: missing (old soundtrack)")
        elif md5(files[p]) != m:
            problems.append(f"{p}: md5 {md5(files[p])}, expected {m} (old soundtrack)")
    return problems


def list_md5(files):
    """The md5 of the list CC builds for this folder (rr3_cc_server.AssetUpdate)."""
    lines = []
    for p in sorted("/" + q for q in files):
        data = files[p[1:]]
        body = b"FMASZ1" + zlib.compress(data, 9)
        lines.append(f"{p}\t{md5(body)}\t{len(body)}\t{len(data)}\n")
    return md5("".join(lines).encode()) if lines else "", sum(len(v) for v in files.values())


def report(files, actions=None):
    lines = []
    if actions is not None:
        for p, a in actions:
            lines.append(f"{a:<48} {p}")
        lines.append("")
    for p in sorted(files):
        lines.append(f"{md5(files[p])}  {len(files[p]):>10}  {p}")
    lm, total = list_md5(files)
    lines.append(f"ios asset set v{VERSION}: {len(files)} file(s), {total:,} bytes, CC list {lm or '-'}")
    return "\n".join(lines) + "\n"


def summary(actions):
    counts = {}
    for _p, a in actions:
        k = a.split(" (")[0] if not a.startswith("added (iOS") else "added (iOS index)"
        counts[k] = counts.get(k, 0) + 1
    return ", ".join(f"{k} {n}" for k, n in sorted(counts.items()))


def inside(path, root):
    path, root = os.path.realpath(path), os.path.realpath(root)
    return path == root or path.startswith(root + os.sep)


def write_tree(out, files):
    if os.path.exists(out) and (not os.path.isdir(out) or os.listdir(out)):
        raise SetError(f"{out}: exists and is not an empty folder (build into a new one, then swap)")
    for p, data in files.items():
        dst = os.path.join(out, *p.split("/"))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, "wb") as f:
            f.write(data)


def load_ours(path):
    if path:
        files = read_tree(path)
        check_ours(files, path)
    else:
        files = build_ours()
        check_ours(files, "built")
    return files


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    o = sub.add_parser("ours")
    o.add_argument("out")
    b = sub.add_parser("build")
    b.add_argument("android")
    b.add_argument("out")
    b.add_argument("--ours", help="our files from `ours` (default: build them here; needs the repo)")
    b.add_argument("--allow-missing", action="store_true", help="build even if the old soundtrack is missing")
    b.add_argument("--manifest", help="also write the report to FILE (not inside OUT)")
    c = sub.add_parser("check")
    c.add_argument("out")
    c.add_argument("--android", help="the Android set OUT was built from: OUT must match it exactly")
    c.add_argument("--ours", help="with --android: our files from `ours` (default: OURS's md5s only)")
    p = sub.add_parser("plan")
    p.add_argument("android")
    p.add_argument("--ours", help="our files from `ours` (default: build them here)")
    for q in (o, b, c, p):
        q.add_argument("--version", type=int, choices=VERSIONS, default=VERSION, help="set version (default %(default)s)")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "ours":
            files = load_ours(None)
            write_tree(a.out, files)
            sys.stdout.write("".join(f"{md5(files[k])}  {k}\n" for k in sorted(files)))
            print(f"ios asset set v{VERSION}: our {len(files)} file(s) written to {a.out}")
            return 0
        if a.cmd in ("build", "plan"):
            android = read_tree(a.android)
            if not android:
                raise SetError(f"{a.android}: no files (not the Android set?)")
            files, actions, problems = plan(android, load_ours(a.ours))
            text = report(files, actions)
            sys.stdout.write(text)
            print(f"from {len(android)} Android file(s): {summary(actions)}")
            for x in problems:
                print(f"PROBLEM {x}")
            if a.cmd == "plan":
                return 1 if problems else 0
            if problems and not (a.allow_missing and all("old soundtrack" in x for x in problems)):
                raise SetError("not written (see PROBLEM lines)")
            if a.manifest and inside(a.manifest, a.out):
                raise SetError("--manifest must not be inside OUT (CC would serve it)")
            write_tree(a.out, files)
            if a.manifest:
                with open(a.manifest, "w") as f:
                    f.write(text)
            print(f"written to {a.out}" + (" (old soundtrack incomplete: --allow-missing)" if problems else ""))
            return 0
        files = read_tree(a.out)
        problems = rules(files)
        if a.android:
            ours = load_ours(a.ours) if a.ours else None
            if ours is None:
                ours = {k: files[k] for k in OURS if k in files and md5(files[k]) == OURS[k][0]}
            want, _actions, _p = plan(read_tree(a.android), ours)
            for k in sorted(set(want) | set(files)):
                if k not in files:
                    problems.append(f"{k}: missing (in the Android set)")
                elif k not in want:
                    problems.append(f"{k}: not from the Android set or ours")
                elif files[k] != want[k]:
                    problems.append(f"{k}: differs from the Android set's")
        sys.stdout.write(report(files))
        for x in problems:
            print(f"BAD {x}")
        print("ok" if not problems else f"{len(problems)} problem(s)")
        return 1 if problems else 0
    except SetError as e:
        print(f"ios asset set: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
