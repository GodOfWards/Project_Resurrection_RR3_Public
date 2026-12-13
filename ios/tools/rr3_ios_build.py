#!/usr/bin/env python3
"""Tell which patched iOS build a RealRacing3 executable is, and keep the iOS
build table (ios/tables/builds.csv). The iOS twin of tools/rr3_build.py.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Every iOS build has a number (i00, i01, ...) and a row, keyed by the md5 of
the executable `Payload/RealRacing3.app/RealRacing3` (not of an IPA: signing
and zipping change that). i00 is the clean decrypted 14.0.1 executable.

  rr3_ios_build.py id FILE...      FILE = a RealRacing3 executable or an .ipa
  rr3_ios_build.py list
  rr3_ios_build.py patches FILE    what it contains, read from its bytes
  rr3_ios_build.py add FILE --name NAME --base iNN
                   [--status ...] [--pr N] [--file TEXT] [--notes TEXT]

`patches` asks every iOS patch tool (TOOLS below, one per feature, as on
Android) what it finds (its `contents()`) and prints the `patches` column,
e.g. "cc-local=sync=servers.example.org:62002+cdn=...; debug-menu=menu+race;
store; build-tag=PRR i01-alpha; tt-laps=best@v2". Bytes a tool doesn't
recognise are reported, never guessed. Mod tools (mods/, someone else's
mod re-made by us) are asked too, after the others. Combinations that
crash (a tool's `problems()`, e.g. debug-menu trim v14 without
vp-listener) are printed as warnings to stderr by `patches` and `add`. `add` gives the file the next free number and appends its
row with that column; a file already in the table is refused. Guide:
docs/builds.md ("iOS builds").
"""
import argparse
import csv
import datetime
import hashlib
import os
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "mods"))
import rr3_ios_common as common  # noqa: E402
import rr3_ios_cc_local  # noqa: E402
import rr3_ios_debug_menu  # noqa: E402
import rr3_ios_mtx  # noqa: E402
import rr3_ios_build_tag  # noqa: E402
import rr3_ios_drive_cost  # noqa: E402
import rr3_ios_tt_laps  # noqa: E402
import rr3_ios_login_popup  # noqa: E402
import rr3_ios_username  # noqa: E402
import rr3_ios_omp  # noqa: E402
import rr3_ios_noinject  # noqa: E402
import rr3_ios_discount_popup  # noqa: E402
import rr3_ios_race_laps  # noqa: E402
import rr3_ios_friends_mail  # noqa: E402
import rr3_ios_selector_times  # noqa: E402
import rr3_ios_prr_secret  # noqa: E402
import rr3_ios_prr_login  # noqa: E402
import rr3_ios_prr_social  # noqa: E402
import rr3_ios_wtt  # noqa: E402
import rr3_ios_comp_ghost  # noqa: E402
import rr3_ios_no_gplay  # noqa: E402
import rr3_ios_skip_tutorial  # noqa: E402
import rr3_ios_community  # noqa: E402
import rr3_ios_selector_p2p  # noqa: E402
import rr3_ios_browser_links  # noqa: E402
import rr3_ios_offline  # noqa: E402
import rr3_ios_lts_filter  # noqa: E402
import rr3_ios_graphics  # noqa: E402
import rr3_ios_lb_tab  # noqa: E402
import rr3_ios_vinyl_limit  # noqa: E402
import rr3_ios_wtt_winner_popup  # noqa: E402
import rr3_ios_omp_contact  # noqa: E402
import rr3_ios_clear_time  # noqa: E402
import rr3_ios_omp_classpos  # noqa: E402
import rr3_ios_update_link  # noqa: E402
import rr3_ios_rrtv_link  # noqa: E402
import rr3_ios_asset_path  # noqa: E402
import rr3_ios_champ_claim  # noqa: E402
import rr3_ios_omp_league  # noqa: E402
import rr3_ios_omp_leaguecard  # noqa: E402
import rr3_ios_cloud_sync  # noqa: E402
import rr3_ios_prr_tile  # noqa: E402
import rr3_ios_cc_trust  # noqa: E402
import rr3_ios_news_poll  # noqa: E402
import rr3_ios_vip_always  # noqa: E402  (mods/)
import rr3_ios_vp_listener  # noqa: E402  (mods/)
import rr3_ios_gearbox  # noqa: E402  (mods/)

# every iOS patch tool, in the order of the `patches` column (as Android's)
TOOLS = [rr3_ios_tt_laps, rr3_ios_mtx, rr3_ios_drive_cost, rr3_ios_debug_menu, rr3_ios_cc_local,
         rr3_ios_login_popup, rr3_ios_omp, rr3_ios_username, rr3_ios_noinject, rr3_ios_build_tag,
         rr3_ios_discount_popup, rr3_ios_race_laps, rr3_ios_friends_mail,
         rr3_ios_selector_times, rr3_ios_prr_secret, rr3_ios_prr_login, rr3_ios_community, rr3_ios_prr_social,
         rr3_ios_wtt, rr3_ios_comp_ghost, rr3_ios_no_gplay, rr3_ios_skip_tutorial,
         rr3_ios_selector_p2p, rr3_ios_browser_links, rr3_ios_offline, rr3_ios_lts_filter, rr3_ios_graphics,
         rr3_ios_lb_tab, rr3_ios_vinyl_limit, rr3_ios_wtt_winner_popup, rr3_ios_omp_contact,
         rr3_ios_clear_time, rr3_ios_omp_classpos, rr3_ios_update_link,
         rr3_ios_rrtv_link, rr3_ios_asset_path, rr3_ios_champ_claim, rr3_ios_omp_league,
         rr3_ios_omp_leaguecard, rr3_ios_cloud_sync, rr3_ios_prr_tile, rr3_ios_cc_trust,
         rr3_ios_news_poll,
         rr3_ios_vip_always, rr3_ios_vp_listener, rr3_ios_gearbox]               # mods/ (someone else's mod, re-made by us)

TABLE = os.path.join(HERE, "..", "tables", "builds.csv")
FIELDS = ["build", "exe_md5", "name", "base", "patches", "status", "date", "pull_request", "file", "notes"]
STATUSES = ("untested", "testing", "confirmed", "broken", "superseded", "base")


def load(path):
    """The executable's bytes, from the file itself or from an .ipa."""
    if zipfile.is_zipfile(path):
        z = zipfile.ZipFile(path)
        names = [n for n in z.namelist() if n.count("/") == 2 and n.endswith(".app/RealRacing3")]
        if len(names) != 1:
            raise SystemExit(f"{path}: no Payload/*.app/RealRacing3 in the IPA")
        return bytearray(z.read(names[0]))
    return bytearray(open(path, "rb").read())


def read_table(path=TABLE):
    if not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def patches_of(d):
    """The `patches` column for these bytes; '' for the clean base."""
    if not common.is_target(d):
        raise SystemExit("not a thin arm64 Mach-O")
    out = []
    for t in TOOLS:
        c = t.contents(d)
        if c is None:
            bad = [p for p, (st, _) in common.states(t, d).items() if st not in ("original", "patched")]
            raise SystemExit(f"unrecognised bytes in {t.NAME} part(s): {', '.join(bad)} (not guessed)")
        if c:
            out.append(c)
    return "; ".join(out)


def problems_of(d):
    """Warnings from every tool's problems() (combinations that crash the game)."""
    return [w for t in TOOLS if hasattr(t, "problems") for w in t.problems(d)]


def warn(d):
    for w in problems_of(d):
        print(f"warning: {w}", file=sys.stderr)


def next_number(rows):
    nums = [int(r["build"][1:]) for r in rows if r["build"][1:].isdigit()]
    return f"i{(max(nums) + 1 if nums else 0):02d}"


def cmd_id(a):
    rows = {r["exe_md5"]: r for r in read_table(a.table)}
    for path in a.files:
        md5 = hashlib.md5(load(path)).hexdigest()
        r = rows.get(md5)
        print(f"{path}: {md5} " + (f"{r['build']} {r['name']} ({r['status']})" if r else "not in the table"))


def cmd_list(a):
    for r in read_table(a.table):
        print(f"{r['build']:4} {r['name']:8} {r['status']:10} {r['exe_md5']}  {r['patches'] or '(clean)'}")


def cmd_patches(a):
    d = load(a.file)
    print(patches_of(d) or "(clean 14.0.1)")
    warn(d)


def cmd_add(a):
    d = load(a.file)
    rows = read_table(a.table)
    md5 = hashlib.md5(d).hexdigest()
    for r in rows:
        if r["exe_md5"] == md5:
            raise SystemExit(f"already in the table as {r['build']}")
    if a.base and a.base not in {r["build"] for r in rows}:
        raise SystemExit(f"--base {a.base} is not in the table")
    row = dict(build=next_number(rows), exe_md5=md5, name=a.name, base=a.base or "",
               patches=patches_of(d), status=a.status, date=a.date or datetime.date.today().isoformat(),
               pull_request=a.pr or "", file=a.file_note or "", notes=a.notes or "")
    new = not os.path.exists(a.table)
    with open(a.table, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        if new:
            w.writeheader()
        w.writerow(row)
    print(f"{row['build']} {md5}  {row['patches'] or '(clean)'}")
    warn(d)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--table", default=TABLE, help=argparse.SUPPRESS)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("id")
    p.add_argument("files", nargs="+")
    sub.add_parser("list")
    p = sub.add_parser("patches")
    p.add_argument("file")
    p = sub.add_parser("add")
    p.add_argument("file")
    p.add_argument("--name", required=True)
    p.add_argument("--base")
    p.add_argument("--status", default="untested", choices=STATUSES)
    p.add_argument("--date")
    p.add_argument("--pr")
    p.add_argument("--file", dest="file_note", help="where the file is (not in the repo)")
    p.add_argument("--notes")
    a = ap.parse_args(argv)
    {"id": cmd_id, "list": cmd_list, "patches": cmd_patches, "add": cmd_add}[a.cmd](a)
    return 0


if __name__ == "__main__":
    sys.exit(main())
