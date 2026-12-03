#!/usr/bin/env python3
"""Checks tools/rr3_omp_leaguecard_data.py (issue #961 stage 2):
- `build` writes the three files in --asset-update layout, `check` passes
  on them and fails after one byte changes;
- the .gui decrypts (tools/rr3_nct.py) to the --xml output, which parses;
- the layout keeps EA's three rows (FRAME_LEAGUE_1..3, ONLINE_MP_LEAGUE_BTN_1..3,
  LEAGUE_RACING_COUNT_n_1..4, LEAGUE_UNLOCK_FRAME/TEXT_2..3, LEAGUE_LEFT_TITLE_n
  = C / B / A from the top), the header and the footer;
- no GuiCarLabel is left; the 18 LEAGUE_CAR_NAME_n_m are GuiLabel type 11,
  EuroFont, anchor 2, empty text, with EA's ids, still nested 1 -> 6;
- LBL_CURR_ELO / LBL_CURR_REWARD carry today's CURRENT_RATING_LABEL /
  CURRENT_REWARD_LABEL ids; today's whole card is in the zero-size clip
  PRR_TODAY_CARD_HIDDEN (drawn first) with every other id of today's card;
  no id appears twice;
- header: no FRAME_HEADER_PRIZE / PRIZE_*; the rating and reward titles
  (today's keys) and the Gold icon added in FRAME_HEADER_GOLD_ONLY with ids
  1700000001..3, the value labels moved under them; the timer text empty;
  the lock texts are GAMETEXT_OMP_LEAGUE_LOCKED; no CALLOUT_* and no
  FRAME_LEADERBOARD remain;
- v2 (default; v1 with --version 1, checked too): root 740x385 with
  screen_scaled (today's card's size); no FRAME_FOOTER, no EVENT SELECT /
  LEADERBOARD buttons and no black title bar; FRAME_HEADER 0.15 high,
  FRAME_LEAGUE from 0.15 to the bottom; each row's car-name chain is in the
  row's clip rect right after LEAGUE_IMAGE_n (not inside the photo);
  today's RATING_PENDING / RATING_SYNCING are in FRAME_HEADER_GOLD_ONLY,
  not in the hidden copy; v1's build is unchanged byte for byte (md5);
- v3 (default): A on top (FRAME_LEAGUE_3 y 0.0188), C at the bottom
  (FRAME_LEAGUE_1 y 0.677); each row's six names are siblings in its clip
  rect after the photo, two columns of three (x 0.33 / 0.66), anchor 4,
  max_pt 20, inside the clip with a right margin and no two overlapping;
  today's TRACK_INFORMATION (with CURRENT_TRACK_LABEL, TRACK_VARIANT,
  NEXT_TRACK_DETAILS, NEW_TRACK_IN_TIME_LABEL, NEXT_TRACK_LABEL,
  NEXT_TRACK_VARIANT and today's ids) is the root's last child, a strip at
  the bottom (height 0.11), without AutoLayout or white bar, not in the
  hidden copy; header 0.13, FRAME_LEAGUE from 0.13, height 0.76; v2's build
  is unchanged byte for byte (md5);
- v4 (default): the track strip's first child after its transform is the
  black GuiFillRect PRR_TRACK_BG (alpha 0.55, full size); every label and
  time label in the strip has bestFit true, max_pt 18 and no alpha below 1;
  today's PRE_RACE (with its id) is in FRAME_HEADER_GOLD_ONLY, not in the
  hidden copy; v3's build is unchanged byte for byte (md5);
- v5 (default): today's RACED_CURRENT_STATS (its id) is in
  FRAME_HEADER_GOLD_ONLY, full size, before RATING_PENDING / RATING_SYNCING /
  PRE_RACE, and holds exactly the two titles, the Gold icon and the two
  values; today's own children of it (NEXT_REWARD_AT_LABEL, ...) stay in
  the hidden copy; v4's build is unchanged byte for byte (md5);
- v6 (default): every car name has anchor 6 (middle-right); names 1-3 end
  at 0.97 of the clip rect, names 4-6 sit left of them and right of the
  CURRENTLY RACING title, no two name boxes overlap; LEAGUE_UNLOCK_FRAME_2/3
  are in the row's clip rect after its six names, below names 1-3 and right
  of the counter, ending inside the clip; v5's build is unchanged byte for
  byte (md5);
- v7: the six names form one right-aligned column: every box
  from x 0.30 to 0.97, rows top to bottom without overlap, max_pt 16, all
  above the lock banner; v6's build is unchanged byte for byte (md5);
- v8 (default): label 1 (title) x 0.30-0.97, y 0.02, h 0.24, max_pt 20;
  labels 2-4 (tracks) the same box size and max_pt 15 in every row, one
  under the other, below the title and above the lock banner (0.72);
  labels 5-6 zero-size; TRACK_INFORMATION (with today's id) is in the
  hidden copy, not at the root's end; no PRR_TRACK_BG; FRAME_LEAGUE from
  0.13, height 0.87; v7's build is unchanged byte for byte (md5);
- v9 (default): today's INVITE_FRIEND (today's id, with
  INVITE_FRIEND_BUTTON and its two labels, ids kept) is FRAME_HEADER's last
  child at x 0.81, y 0.08, w 0.18, h 0.84, right of every other header item
  (all end at or before 0.73) and inside the header; not in the hidden
  copy; v8's build is unchanged byte for byte (md5);
- v10: the card is v9's byte for byte (md5); a new
  PRR_OMPTopBar.gui decrypts to EA's OnlineMultiplayerTopBarButton (root id
  and CONTENT_FRAME unchanged) with three tabs in FRAME_HEADER, a third of
  the width each, left to right: MAIN_BTN (EA's id, tab_but_*_lhs),
  LEADERBOARD_BTN (EA's id, bot_tab_but_dwn_copy OFF, bot_tab_but_up DOWN
  and DISABLED), PRR_ROOMS_BTN (id 1700000030, tab_but_*_rhs, one label
  GAMETEXT_ROOM, no icon); every id once; every image in the shipped
  atlas; EA's own file is unchanged on disk (md5); `check` reports the
  three tabs, and fails on a top bar with two tabs or a moved tab, and when
  a byte changes; versions before 10 write no top bar; v10's top bar is
  unchanged byte for byte (md5);
- v11 (default): v10 with the ROOMS label's text the literal "ROOMS"
  (not a GAMETEXT_ key), the rest of the top bar as v10's (the two files
  differ only in that text); the card is v9's (md5); `check --version 10`
  fails on v11's top bar and `check` on v10's;
- v12 (default): v11's top bar (md5) and v9's card (md5), plus
  PRR_OMPRooms.gui: root PRR_OMPRooms 740x385 screen_scaled, id 1700000100;
  five rows ROOM_ROW_1..5 at the root, top to bottom without overlap and
  inside the panel, each with ROOM_NAME_n, ROOM_INFO_n, ROOM_PLAYERS_n
  (empty labels) and the button ROOM_JOIN_n (id 1700000100 + n, label
  GAMETEXT_JOIN, a key the game has); ROOMS_EMPTY ("No open rooms") and the
  button ROOMS_SITE (1700000106, "OPEN SITE") below the rows; every id
  once and ours (1700000100 and up); every element the lib looks up by name
  (the strings in tools/asm/rr3_omp_leaguecard_rooms_panel.s) is there;
  `check` reports the panel and fails when it loses a row or a JOIN id
  changes; versions before 12 write no panel;
- every online_multiplayer/*.png the layout uses is in the new atlas index;
- the atlas index has 38 images, each with ver="0" (as 14.0.1's has), and
  every image of today's atlas; the texture is EA's 2018 file byte for byte.

Usage: python3 tools/tests/rr3_omp_leaguecard_data_test.py
"""
import os as _os, sys as _sys  # noqa: E401  (#1346: skip cleanly without game/)
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from needs_game import need_game  # noqa: E402
need_game("gui/omp-2018",
          "text/decrypted/gametext.txt")  # #1350: every game/ file it reads
import hashlib
import os
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_nct  # noqa: E402
import rr3_omp_leaguecard_data as T  # noqa: E402

TOOL = os.path.join(HERE, "..", "rr3_omp_leaguecard_data.py")
TODAY_ATLAS = os.path.join(T.SRC, "phone-14.0.1", "gui_assets-960x640", "online_multiplayer", "sprites.android.atlas")


def run(*args):
    r = subprocess.run([sys.executable, TOOL] + list(args), capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


V1_GUI_MD5 = "5c049a2cc8850cd48f4b37cdeb8bcbd6"     # b60-alpha's first test (data v1)
V2_GUI_MD5 = "12229226efce660fd249029144b6d922"     # b60-alpha's second test (data v2)
V3_GUI_MD5 = "5cfedcec1e372579aef6dd51a48434ca"     # b61-stable (data v3)
V4_GUI_MD5 = "d393c25b5b4f5d4c07836cd11591bb4e"     # b61-stable (data v4)
V5_GUI_MD5 = "9d86b58767f94e5900a768605c3ed339"     # the v5 build's first test (data v5)
V6_GUI_MD5 = "c1cb28a93360196431819435ab09b395"     # the v5 build's second test (data v6)
V7_GUI_MD5 = "a3d42d30c2b3d68e38bb4a86610f6da8"     # testers' set 2026-11-24 (data v7)
V8_GUI_MD5 = "2a2db995b51dcaca990f3e8131f6b2a0"     # testers' set since 2026-11-25 (data v8)
V9_GUI_MD5 = "8ecc6989fee6e7ffe3c1f30de2bae225"     # the card of v9, v10, v11 and v12
V10_TOPBAR_MD5 = "9e9c41e51144c8f175af1e94aa7c3b4f"  # v10's top bar (ROOMS label GAMETEXT_ROOM)
V11_TOPBAR_MD5 = "14dc84df1c1a2160b7ae4e99a2adf295"  # v11's (and v12's) top bar (literal ROOMS)
GAMETEXT_KEYS = os.path.join(HERE, "..", "..", "game", "text", "decrypted", "gametext.txt")
PANEL_ASM = os.path.join(HERE, "..", "asm", "rr3_omp_leaguecard_rooms_panel.s")


def check_rooms_panel(out):
    """v12's PRR_OMPRooms (see the docstring)."""
    lib = rr3_nct.read_lib(T.DEVELIFIED)
    path = os.path.join(out, T.OUT_ROOMS)
    xml = rr3_nct.crypt(open(path, "rb").read(), lib)
    assert xml == open(path[:-4] + ".xml", "rb").read() and not T.check_rooms(xml)
    assert hashlib.md5(open(os.path.join(out, T.OUT_TOPBAR), "rb").read()).hexdigest() == V11_TOPBAR_MD5
    root = ET.fromstring(xml)
    assert root.tag == "PRR_OMPRooms" and root.get("id") == "1700000100"
    t = root.find("GuiTransform")
    assert (t.get("width"), t.get("height"), t.get("screen_scaled")) == ("740", "385", "true")
    ids = [e.get("id") for e in root.iter() if e.get("id")]
    assert len(ids) == len(set(ids)) and all(int(i) >= 1700000100 for i in ids), "ids"
    by = {e.get("id_string"): e for e in root.iter() if e.get("id_string")}
    rect = lambda e: tuple(float(e.find("GuiTransform").get(k)) for k in ("x", "y", "width", "height"))  # noqa: E731
    bottom = 0
    for n in range(1, 6):
        row = by[f"ROOM_ROW_{n}"]
        assert row in list(root)
        x, y, w, h = rect(row)
        assert y >= bottom and 0 <= x and x + w <= 1 and y + h <= 1, (n, x, y, w, h)
        bottom = y + h
        for k in ("ROOM_NAME", "ROOM_INFO", "ROOM_PLAYERS"):
            e = by[f"{k}_{n}"]
            assert e.tag == "GuiLabel" and e.get("text") == "" and e in list(row), (k, n)
        j = by[f"ROOM_JOIN_{n}"]
        assert j.tag == "GuiButton" and j.get("id") == str(1700000100 + n) and j in list(row)
        assert [x.get("text") for x in j.iter("GuiLabel")] == ["GAMETEXT_JOIN"]
    assert by["ROOMS_EMPTY"].get("text") == "No open rooms"
    site = by["ROOMS_SITE"]
    assert site.tag == "GuiButton" and site.get("id") == "1700000106" and rect(site)[1] >= bottom
    assert [x.get("text") for x in site.iter("GuiLabel")] == ["OPEN SITE"]
    keys = set(open(GAMETEXT_KEYS, encoding="utf-8-sig").read().split())
    assert "GAMETEXT_JOIN" in keys
    for tmpl in re.findall(r'\.asciz "((?:ROOM|ROOMS)_[A-Z_#]+)"', open(PANEL_ASM).read()):
        for n in (range(1, 6) if "#" in tmpl else [0]):
            assert tmpl.replace("#", str(n)) in by, tmpl
    for broken in ("row", "id"):                 # check fails on a broken panel
        r = ET.fromstring(xml)
        if broken == "row":
            r.remove(next(e for e in r if e.get("id_string") == "ROOM_ROW_5"))
        else:
            next(e for e in r.iter() if e.get("id_string") == "ROOM_JOIN_2").set("id", "1700000199")
        bad = b'<?xml version="1.0"?>\n' + ET.tostring(r, encoding="utf-8")
        assert T.check_rooms(bad), broken
        good = open(path, "rb").read()
        open(path, "wb").write(rr3_nct.crypt(bad, lib))
        rc, msg = run("check", out)
        assert rc != 0 and "BAD gui/processed/online_multiplayer/PRR_OMPRooms.gui" in msg \
            and "BAD rooms panel" in msg, msg
        open(path, "wb").write(good)


def check_topbar(out, version):
    """v10+'s PRR_OMPTopBar (see the docstring)."""
    lib = rr3_nct.read_lib(T.DEVELIFIED)
    path = os.path.join(out, T.OUT_TOPBAR)
    xml = rr3_nct.crypt(open(path, "rb").read(), lib)
    assert xml == open(path[:-4] + ".xml", "rb").read()
    root, ea = ET.fromstring(xml), ET.parse(T.EA_TOPBAR).getroot()
    assert root.tag == ea.tag == "OnlineMultiplayerTopBarButton" and root.get("id") == ea.get("id")
    frame = [e for e in root if e.get("id_string") == "CONTENT_FRAME"]
    assert len(frame) == 1 and ET.tostring(frame[0]).strip() == ET.tostring(
        next(e for e in ea if e.get("id_string") == "CONTENT_FRAME")).strip()
    ids = [e.get("id") for e in root.iter() if e.get("id")]
    assert len(ids) == len(set(ids)), "duplicate id"
    header = next(e for e in root if e.get("id_string") == "FRAME_HEADER")
    tabs = [w for w in header if w.tag == "GuiComponent"]
    assert [(w.find("GuiButton").get("id_string"), w.find("GuiButton").get("id")) for w in tabs] == [
        ("MAIN_BTN", "1529892844"), ("LEADERBOARD_BTN", "1529892854"), ("PRR_ROOMS_BTN", "1700000030")]
    end = 0.0
    for w, (off, on) in zip(tabs, (("tab_but_dwn_lhs", "tab_but_up_lhs"), ("bot_tab_but_dwn_copy", "bot_tab_but_up"),
                                   ("tab_but_dwn_rhs", "tab_but_up_rhs"))):
        t = w.find("GuiTransform")
        x, width = float(t.get("x")), float(t.get("width"))
        assert abs(x - end) < 1e-5 and abs(width - 1 / 3) < 1e-5, (x, width)
        end = x + width
        b = w.find("GuiButton")
        got = [b.find(f"GuiButton_{p}").find("GuiImageWithColor").get("image") for p in ("OFF", "DOWN", "DISABLED")]
        assert got == [f"online_multiplayer/{off}.png"] + [f"online_multiplayer/{on}.png"] * 2, got
    assert abs(end - 1) < 1e-5
    rooms = tabs[2]
    assert [e.get("text") for e in rooms.iter("GuiLabel")] == ["ROOMS" if version >= 11 else "GAMETEXT_ROOM"]
    if version == 10:
        assert hashlib.md5(open(path, "rb").read()).hexdigest() == V10_TOPBAR_MD5
    else:                                        # v11: only the label text differs from v10
        v10 = T.build_topbar(10)
        assert xml.replace(b'text="ROOMS"', b'text="GAMETEXT_ROOM"') == v10 and xml.count(b'text="ROOMS"') == 1
        assert not T.check_topbar(xml, 11) and T.check_topbar(xml, 10) and T.check_topbar(v10, 11)
        rc, msg = run("check", out, "--version", "10")
        assert rc != 0 and "BAD three tabs" in msg, msg
    assert not [e for e in rooms.iter("GuiImageWithColor") if "icon" in (e.get("image") or "")]
    names = re.findall(r'<image name="([^"]+)"', open(os.path.join(out, T.OUT_ATLAS, "sprites.android.atlas")).read())
    for img in re.findall(r'image="online_multiplayer/([^"]+)"', xml.decode()):
        assert img in names, img
    # check fails on a broken bar: two tabs, or a tab moved
    for broken in ("two", "moved"):
        r = ET.fromstring(xml)
        h = next(e for e in r if e.get("id_string") == "FRAME_HEADER")
        if broken == "two":
            h.remove([w for w in h if w.tag == "GuiComponent"][2])
        else:
            [w for w in h if w.tag == "GuiComponent"][2].find("GuiTransform").set("x", "0.6")
        bad = rr3_nct.crypt(b'<?xml version="1.0"?>\n' + ET.tostring(r, encoding="utf-8"), lib)
        assert T.check_topbar(rr3_nct.crypt(bad, lib), version), broken
        good = open(path, "rb").read()
        open(path, "wb").write(bad)
        rc, msg = run("check", out, "--version", str(version))
        assert rc != 0 and "BAD gui/processed/online_multiplayer/PRR_OMPTopBar.gui" in msg \
            and "BAD three tabs" in msg, msg
        open(path, "wb").write(good)


def main():
    ea_md5 = hashlib.md5(open(T.EA_TOPBAR, "rb").read()).hexdigest()
    for version in T.VERSIONS:
        check(version)
    assert hashlib.md5(open(T.EA_TOPBAR, "rb").read()).hexdigest() == ea_md5, "EA's tab bar changed"
    print("ok")


def check(version):
    v2, v3, v4, v5, v6, v7, v8, v9, v10 = (version >= k for k in (2, 3, 4, 5, 6, 7, 8, 9, 10))
    with tempfile.TemporaryDirectory() as out:
        rc, msg = run("build", out, "--xml", "--version", str(version))
        assert rc == 0, msg
        rc, msg = run("check", out, "--version", str(version))
        v12 = version >= 12
        assert rc == 0 and msg.count("ok ") == (7 if v12 else 5 if v10 else 3), msg
        assert os.path.exists(os.path.join(out, T.OUT_TOPBAR)) == v10
        assert os.path.exists(os.path.join(out, T.OUT_ROOMS)) == v12
        if v10:
            assert "ok  three tabs" in msg, msg
            check_topbar(out, version)
        if v12:
            assert "ok  rooms panel" in msg, msg
            check_rooms_panel(out)
        gui = os.path.join(out, T.OUT_CARD)
        assert hashlib.md5(open(gui, "rb").read()).hexdigest() == \
            (V1_GUI_MD5, V2_GUI_MD5, V3_GUI_MD5, V4_GUI_MD5, V5_GUI_MD5, V6_GUI_MD5, V7_GUI_MD5,
             V8_GUI_MD5, V9_GUI_MD5, V9_GUI_MD5, V9_GUI_MD5, V9_GUI_MD5)[version - 1]
        xml = open(gui[:-4] + ".xml", "rb").read()
        lib = rr3_nct.read_lib(T.DEVELIFIED)
        assert rr3_nct.crypt(open(gui, "rb").read(), lib) == xml
        root = ET.fromstring(xml)
        by = {e.get("id_string"): e for e in root.iter() if e.get("id_string")}

        for n, letter in ((1, "C"), (2, "B"), (3, "A")):
            for k in (f"FRAME_LEAGUE_{n}", f"ONLINE_MP_LEAGUE_BTN_{n}", f"LEAGUE_IMAGE_{n}",
                      f"LEAGUE_CURRENTLY_RACING_{n}"):
                assert k in by, k
            assert by[f"LEAGUE_LEFT_TITLE_{n}"].get("text") == letter
            for d in range(1, 5):
                assert by[f"LEAGUE_RACING_COUNT_{n}_{d}"].get("image") == "online_multiplayer/spinner_0.png"
            for m in range(1, 7):
                e = by[f"LEAGUE_CAR_NAME_{n}_{m}"]
                assert e.tag == "GuiLabel" and e.get("type") == "11" and e.get("font") == "EuroFont"
                assert e.get("anchor") == ("6" if v6 else "4" if v3 else "2") and e.get("text") == ""
                if m < 6 and not v3:
                    assert by[f"LEAGUE_CAR_NAME_{n}_{m + 1}"] in list(e), (n, m)
            image, chain = by[f"LEAGUE_IMAGE_{n}"], by[f"LEAGUE_CAR_NAME_{n}_1"]
            if v3:                                       # six siblings after the photo, two columns of three
                clip = next(p for p in root.iter() if image in list(p))
                kids = list(clip)
                names = [by[f"LEAGUE_CAR_NAME_{n}_{m}"] for m in range(1, 7)]
                assert kids[kids.index(image) + 1:kids.index(image) + 7] == names, n
                box = lambda e: tuple(float(e.find("GuiTransform").get(k)) for k in ("x", "y", "width", "height"))  # noqa: E731
                if v8:                                       # title + three tracks, 5-6 unused
                    assert [box(e) for e in names[:1]] == [(0.30, 0.02, 0.67, 0.24)] and names[0].get("max_pt") == "20"
                    tr = [box(e) for e in names[1:4]]
                    assert [b[1] for b in tr] == [0.27, 0.42, 0.57] and all(b[0::2] == (0.30, 0.67) and b[3] == 0.15
                                                                          for b in tr), tr
                    assert all(e.get("max_pt") == "15" for e in names[1:]), n
                    assert tr[0][1] >= 0.02 + 0.24 and all(tr[i][1] >= tr[i - 1][1] + 0.15 - 1e-9 for i in (1, 2))
                    assert all(box(e)[3] == 0 for e in names[4:]), n
                    if n > 1:
                        assert box(by[f"LEAGUE_UNLOCK_FRAME_{n}"])[1] >= 0.57 + 0.15 - 1e-9, n
                elif v6:
                    for m, e in enumerate(names, 1):
                        x, y, w, h = box(e)
                        if v7:                               # one column of six, EA's 2018 layout
                            assert abs(x - 0.30) < 1e-6 and abs(x + w - 0.97) < 1e-6 and e.get("max_pt") == "16", (n, m)
                            if m > 1:
                                assert y >= sum(box(names[m - 2])[1::2]), (n, m)       # below the previous line
                        elif m <= 3:
                            assert abs(x + w - 0.97) < 1e-6, (n, m, x + w)
                        else:
                            assert x >= 0.28 and x + w <= box(names[m - 4])[0], (n, m)   # right of CURRENTLY RACING
                    if n > 1:
                        fr = by[f"LEAGUE_UNLOCK_FRAME_{n}"]
                        assert fr in kids and kids.index(fr) == kids.index(names[-1]) + 1, n
                        fx, fy, fw, fh = box(fr)
                        assert fy >= max(box(e)[1] + box(e)[3] for e in (names if v7 else names[:3])) and fx >= 0.30, (n, fx, fy)
                        assert fx + fw <= 0.98 and fy + fh <= 1, (n, fx + fw, fy + fh)
                boxes = []
                for e in names[:4] if v8 else names:
                    t = e.find("GuiTransform")
                    assert e.get("max_pt") in (("20", "15") if v8 else ("16",) if v7 else ("20",)), n
                    assert not list(e.iter("GuiLabel"))[1:], n
                    x, y, w, h = (float(t.get(k)) for k in ("x", "y", "width", "height"))
                    assert x >= (0.28 if v6 and not v7 else 0.3) and x + w <= 0.98 and y >= 0 and y + h <= 1, (n, x, y, w, h)
                    boxes.append((x, y, x + w, y + h))
                for i, a in enumerate(boxes):
                    for b in boxes[i + 1:]:
                        e9 = 1e-9                            # 0.27 + 0.15 is 0.42000000000000004
                        assert (a[2] <= b[0] + e9 or b[2] <= a[0] + e9 or a[3] <= b[1] + e9
                                or b[3] <= a[1] + e9), (n, a, b)
            elif v2:                                     # out of the photo, into its clip rect, drawn after it
                clip = next(p for p in root.iter() if image in list(p))
                kids = list(clip)
                assert chain not in list(image) and kids.index(chain) == kids.index(image) + 1, n
            else:
                assert chain in list(image), n
        for n in (2, 3):
            assert f"LEAGUE_UNLOCK_FRAME_{n}" in by
            assert by[f"LEAGUE_UNLOCK_TEXT_{n}"].get("text") == "GAMETEXT_OMP_LEAGUE_LOCKED"
        assert not any(e.tag == "GuiCarLabel" for e in root.iter())
        assert not any(k.startswith("CALLOUT_") for k in by) and "FRAME_LEADERBOARD" not in by
        for k in ("FRAME_HEADER", "FRAME_HEADER_TIME", "FRAME_HEADER_GOLD_ONLY"):
            assert k in by, k
        for k in ("FRAME_FOOTER", "ONLINE_MP_EVENT_SELECT_BTN", "ONLINE_MP_LEADERBOARD_BTN"):
            assert (k in by) != v2, k
        rt = root.find("GuiTransform")
        assert (rt.get("width"), rt.get("height")) == (("740", "385") if v2 else ("740", "480"))
        assert (rt.get("screen_scaled") == "true") == v2
        header_ids = {e.get("id") for e in by["FRAME_HEADER"].iter()}
        assert (T.TITLE_BAR_ID in header_ids) != v2
        lt = by["FRAME_LEAGUE"].find("GuiTransform")
        if v3:
            assert by["FRAME_HEADER"].find("GuiTransform").get("height") == "0.13"
            assert (lt.get("y"), lt.get("height")) == ("0.13", "0.87" if v8 else "0.76")
            ys = {n: float(by[f"FRAME_LEAGUE_{n}"].find("GuiTransform").get("y")) for n in (1, 2, 3)}
            assert ys[3] < ys[2] < ys[1], ys                 # A on top, C at the bottom
            track = by["TRACK_INFORMATION"]
        if v8:                                           # the strip is gone: today's block stays hidden
            assert track in list(by["PRR_TODAY_CARD_HIDDEN"].iter()) and root[-1] is not track
            assert track.get("id") == T.ids_by_name(ET.parse(T.TODAY_CARD).getroot())["TRACK_INFORMATION"]
            assert "PRR_TRACK_BG" not in by
        elif v3:
            assert root[-1] is track and track.find("GuiTransform").get("height") == "0.11"
            assert not list(track.iter("AutoLayout")) and T.TRACK_BAR_ID not in {e.get("id") for e in track.iter()}
            for k in ("CURRENT_TRACK_LABEL", "TRACK_VARIANT", "NEXT_TRACK_DETAILS", "NEW_TRACK_IN_TIME_LABEL",
                      "NEXT_TRACK_LABEL", "NEXT_TRACK_VARIANT"):
                assert by[k] in list(track.iter()), k
            bg = by.get("PRR_TRACK_BG")
            assert (bg is not None) == v4
            if v4:
                assert list(track)[1] is bg and bg.tag == "GuiFillRect" and bg.get("id") == "1700000020"
                assert (bg.get("r"), bg.get("g"), bg.get("b"), bg.get("alpha")) == ("0", "0", "0", "0.55")
                bt = bg.find("GuiTransform")
                assert (bt.get("width"), bt.get("height")) == ("1", "1")
                for e in track.iter():
                    if e.tag in ("GuiLabel", "GuiTimeLabel"):
                        assert e.get("bestFit") == "true" and e.get("max_pt") == "18", e.attrib
                        assert e.get("a") in (None, "1", "255"), e.attrib
        elif v2:
            assert by["FRAME_HEADER"].find("GuiTransform").get("height") == "0.15"
            assert (lt.get("y"), lt.get("height")) == ("0.15", "0.85")
        assert "FRAME_HEADER_PRIZE" not in by and not any(k.startswith("PRIZE_") for k in by)
        assert by["HEADER_TIME_LEFT"].get("text") == ""
        gold = list(by["FRAME_HEADER_GOLD_ONLY"])
        if v5:                                           # v5: the rating items sit in RACED_CURRENT_STATS
            gold = list(by["RACED_CURRENT_STATS"])
        assert by["PRR_RATING_TITLE"] in gold and by["PRR_RATING_TITLE"].get("text") == "GAMETEXT_OMP_CURRENT_RATING"
        assert by["PRR_REWARD_TITLE"] in gold and by["PRR_REWARD_TITLE"].get("text") == "GAMETEXT_REWARD_CAPS"
        assert by["PRR_REWARD_ICON"].get("image") == "common/icon_premium_currency.png"
        assert {by[k].get("id") for k in ("PRR_RATING_TITLE", "PRR_REWARD_TITLE", "PRR_REWARD_ICON")} == \
            {"1700000001", "1700000002", "1700000003"}
        assert by["LBL_CURR_ELO"].find("GuiTransform").get("y") == "0.42"

        ea = T.ids_by_name(ET.parse(T.EA_CARD).getroot())
        today = T.ids_by_name(ET.parse(T.TODAY_CARD).getroot())
        assert by["LBL_CURR_ELO"].get("id") == today["CURRENT_RATING_LABEL"]
        assert by["LBL_CURR_REWARD"].get("id") == today["CURRENT_REWARD_LABEL"]
        hidden = by["PRR_TODAY_CARD_HIDDEN"]
        assert hidden.tag == "GuiScissorRect" and root[1] is hidden
        ht = hidden.find("GuiTransform")
        assert ht.get("width") == "0" and ht.get("height") == "0"
        hid = {e.get("id_string"): e.get("id") for e in hidden.iter() if e.get("id_string")}
        moved = (set(T.RATING_PANELS) if v2 else set()) | ({"PRE_RACE"} if v4 else set()) | (
            {"RACED_CURRENT_STATS"} if v5 else set()) | (
            {e.get("id_string") for e in by[T.INVITE].iter() if e.get("id_string")} if v9 else set()) | ({
            k for k in today if v3 and not v8 and by.get(k) is not None
            and by[k] in list(by["TRACK_INFORMATION"].iter())})
        want = {k: v for k, v in today.items()
                if k not in ("CURRENT_RATING_LABEL", "CURRENT_REWARD_LABEL") and k not in moved}
        for k in T.RATING_PANELS:
            assert (by[k] in list(by["FRAME_HEADER_GOLD_ONLY"])) == v2 and (k in hid) != v2, k
            assert by[k].get("id") == today[k]
        assert (by["PRE_RACE"] in list(by["FRAME_HEADER_GOLD_ONLY"])) == v4 and ("PRE_RACE" in hid) != v4
        assert by["PRE_RACE"].get("id") == today["PRE_RACE"]
        gold_kids = list(by["FRAME_HEADER_GOLD_ONLY"])
        items = {"PRR_RATING_TITLE", "PRR_REWARD_TITLE", "PRR_REWARD_ICON", "LBL_CURR_ELO", "LBL_CURR_REWARD"}
        if v5:
            raced = by["RACED_CURRENT_STATS"]
            assert raced in gold_kids and raced.get("id") == today["RACED_CURRENT_STATS"] and "RACED_CURRENT_STATS" not in hid
            assert all(gold_kids.index(raced) < gold_kids.index(by[k]) for k in ("RATING_PENDING", "RATING_SYNCING", "PRE_RACE"))
            rt = raced.find("GuiTransform")
            assert (rt.get("x"), rt.get("y"), rt.get("width"), rt.get("height")) == ("0", "0", "1", "1")
            assert {c.get("id_string") for c in raced if c.tag != "GuiTransform"} == items
            assert "NEXT_REWARD_AT_LABEL" in hid
        else:
            assert all(by[k] in gold_kids for k in items)
        assert {k: hid.get(k) for k in want} == want, set(want) - set(hid)   # every other id of today's card
        header = by["FRAME_HEADER"]
        assert (by[T.INVITE] in list(header)) == v9 and (T.INVITE in hid) != v9
        if v9:                                           # the invite button at the header's right end
            inv = by[T.INVITE]
            assert list(header)[-1] is inv and inv.get("id") == today[T.INVITE]
            for k in ("INVITE_FRIEND_BUTTON", "PITLANE_INVITE_LBL", "PITLANE_INVITE_DETAIL"):
                assert by[k] in list(inv.iter()) and by[k].get("id") == today[k], k
            it = inv.find("GuiTransform")
            assert tuple(float(it.get(k)) for k in ("x", "y", "width", "height")) == (0.81, 0.08, 0.18, 0.84)
            assert 0.81 + 0.18 <= 1 and 0.08 + 0.84 <= 1
            for e in by["FRAME_HEADER_GOLD_ONLY"].iter():     # every header item ends left of it
                t = e.find("GuiTransform")
                if e.get("id_string") and t is not None and e is not by["FRAME_HEADER_GOLD_ONLY"] \
                        and t.get("xRel") != "false" and e in list(by["RACED_CURRENT_STATS"]) + [
                            by[k] for k in ("RATING_PENDING", "RATING_SYNCING", "PRE_RACE")]:
                    x, w = float(t.get("x")), float(t.get("width"))
                    if t.get("widthAspect") != "true":
                        assert x + w <= 0.73 + 1e-6, (e.get("id_string"), x + w)
        ids = [e.get("id") for e in root.iter() if e.get("id") and e is not root]
        assert len(ids) == len(set(ids)), "duplicate id"
        assert by["LEAGUE_CAR_NAME_2_3"].get("id") == ea["LEAGUE_CAR_NAME_2_3"]

        atlas = open(os.path.join(out, T.OUT_ATLAS, "sprites.android.atlas")).read()
        names = re.findall(r'<image name="([^"]+)" ver="0" width=', atlas)
        assert len(names) == len(re.findall(r"<image ", atlas)) == 38, len(names)
        assert set(re.findall(r'<image name="([^"]+)"', open(TODAY_ATLAS).read())) <= set(names)
        for img in set(re.findall(r'image="online_multiplayer/([^"]+)"', xml.decode())):
            assert img in names, img
        tex = open(os.path.join(out, T.OUT_ATLAS, "sprites_0.rgb.pvr.z"), "rb").read()
        assert tex == open(os.path.join(T.ATLAS_2018, "sprites_0.rgb.pvr.z"), "rb").read()

        with open(gui, "r+b") as f:
            f.seek(100)
            b = f.read(1)
            f.seek(100)
            f.write(bytes([b[0] ^ 1]))
        rc, msg = run("check", out, "--version", str(version))
        assert rc != 0 and "BAD gui/processed" in msg, msg
    print(f"data v{version} ok")


if __name__ == "__main__":
    main()
