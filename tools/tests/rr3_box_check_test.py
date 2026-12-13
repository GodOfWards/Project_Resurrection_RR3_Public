#!/usr/bin/env python3
"""Checks tools/rr3_box_check.py v1.5 (read-only box health report) on a
made-up box folder: no systemd, no Caddy, no network.

- argument parsing: cc.args / mp.args read as systemd splits them,
  flag values (with and without a value, `--x=y`), a missing file;
- a real CC (a copy of rr3_cc_server.py and its imports in a temp folder,
  started with the flags written in cc.args) is found listening, answers
  /time and /prr/api/status, and the report says its arguments match
  cc.args; the scripts section names rr3_cc_server.py with its VERSION;
- files named in the arguments: size and md5 shown, a missing one FAILs,
  a key file's md5 is hidden, build-allowlist.txt is printed whole;
- logs: last start line, a traceback and the `slots:` line found; player
  addresses, Android ids and rrsecret values masked, shown only with
  --no-redact;
- v1.1: two log lines written on one (threads' print() interleaving) are
  split again and counted; the cc.log scan counts refused minutes from
  `slots:` lines, lists the worst, and prints the `mem:` trend; the data
  folder is summed by top-level entry;
- v1.2: each refused minute says how long after a CC start it came; the
  memory trend is a least-squares slope over the lines since the last
  start (not the last hour);
- v1.3: the box's own address is not a constant: it comes from mp.args
  `--game-host` (or `--box-ip`) and stays unmasked; with none, every
  address is masked;
- v1.3 wiring in main() (#1350): the made-up box's mp.args has
  `--game-host 203.0.113.1`, which stays in the full report while the
  player address 198.51.100.7 (a different one) is masked; a run with
  `--box-ip 198.51.100.8` keeps that address instead (and masks the
  mp.args one);
- v1.4 (#1353): the made-up box holds CC's optional plugins
  (rr3_attest.py, rr3_cc_update.py) when they are next to this test's
  tools; the /prr/attest/challenge probe runs only with rr3_attest.py;
- v1.5 (#1376): the linger check asks loginctl about the user running
  the report (getpass.getuser()), with no fixed fallback name;
- the report never writes into the box folder;
- exit code 1 when any check FAILs (here: no systemd units).

Usage: python3 tools/tests/rr3_box_check_test.py
"""
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
sys.path.insert(0, TOOLS)
import rr3_box_check as bc  # noqa: E402

COPY = ["rr3_cc_server.py", "rr3_cc_blob.py", "rr3_build_policy.py", "rr3_custom_rooms.py", "rr3_clubs.py",
        "rr3_sessions.py", "rr3_member_move.py", "rr3_box_check.py"]     # rr3_sessions: CC v7.29 (#1524)
PLUGINS = [f for f in ("rr3_attest.py", "rr3_cc_update.py") if os.path.isfile(os.path.join(TOOLS, f))]
COPY += PLUGINS                 # v1.4 (#1353): CC's optional plugins, when they are here
FAILS = []


def expect(cond, what):
    print(("ok   " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def snapshot(root):
    return {os.path.relpath(os.path.join(dp, f), root): os.path.getmtime(os.path.join(dp, f))
            for dp, _, fs in os.walk(root) for f in fs}


def linger_user():
    """v1.5: loginctl is asked about the running user, whatever $USER says."""
    import getpass
    calls, real_run, real_user = [], bc.run, getpass.getuser
    bc.run = lambda cmd, timeout=15: (calls.append(cmd), (0, "Linger=yes\n"))[1]
    getpass.getuser = lambda: "someone"
    saved = os.environ.pop("USER", None)
    try:
        bc.units_section()
    finally:
        bc.run, getpass.getuser = real_run, real_user
        if saved is not None:
            os.environ["USER"] = saved
    lc = [c for c in calls if c[:2] == ["loginctl", "show-user"]]
    expect(lc == [["loginctl", "show-user", "someone", "-p", "Linger"]], f"v1.5: linger asks about the running user ({lc})")


def main():
    # --- pure helpers
    expect(bc.flag_values(["--a", "1", "--b", "--c=x", "--d", "y"]) == {"--a": "1", "--b": True, "--c": "x", "--d": "y"},
           "flag_values: value, bare flag, --x=y")
    with tempfile.TemporaryDirectory() as t:
        p = os.path.join(t, "cc.args")
        open(p, "w").write("# comment\nCC_ARGS=--port 62002 --answer\n")
        expect(bc.read_args(p, "CC_ARGS") == ["--port", "62002", "--answer"], "read_args: split on spaces")
        expect(bc.read_args(os.path.join(t, "none"), "CC_ARGS") is None, "read_args: missing file -> None")
    bc.REDACT = True
    line = "sync from 203.0.113.9 and 2001:db8:1:2::5 id 0123456789abcdef rrsecret:abcd box 203.0.113.1 local 127.0.0.1"
    r = bc.redact(line)
    expect("203.0.113.1" not in r and "127.0.0.1" in r, "redact: no box address known -> every public address masked")
    with tempfile.TemporaryDirectory() as t:
        expect(bc.box_ip_from_args(t) is None, "box_ip_from_args: no mp.args -> None")
        open(os.path.join(t, "mp.args"), "w").write("MP_ARGS=--port 62000 --game-host box.example.com\n")
        expect(bc.box_ip_from_args(t) is None, "box_ip_from_args: a host name is not an address")
        open(os.path.join(t, "mp.args"), "w").write("MP_ARGS=--port 62000 --game-host 203.0.113.1 --fill-time 30\n")
        expect(bc.box_ip_from_args(t) == "203.0.113.1", "box_ip_from_args: mp.args --game-host")
    bc.KEEP_IPS.add("203.0.113.1")
    r = bc.redact(line)
    expect("203.0.113.9" not in r and "2001:db8" not in r and "0123456789abcdef" not in r and "abcd box" not in r.replace("<hidden> box", ""),
           f"redact masks addresses, ids, secrets: {r}")
    expect("203.0.113.1" in r and "127.0.0.1" in r, "redact keeps the box's own and local addresses")
    expect("::5" not in r, "redact masks a whole IPv6 address")
    for keep in ("[0001] 12:00:01.000 GET /time", "since 2026-11-30T23:55:00Z", "port 62002:62003"):
        expect(bc.redact(keep) == keep, f"redact leaves times and ports alone: {keep}")

    # --- a made-up box
    root = tempfile.mkdtemp(prefix="boxcheck-")
    cc = None
    try:
        for f in COPY:
            shutil.copy(os.path.join(TOOLS, f), root)
        os.makedirs(os.path.join(root, "data"), mode=0o700)
        os.makedirs(os.path.join(root, "data/member-moves/x"))
        open(os.path.join(root, "data/member-moves/x/rr3-leaderboard.json"), "wb").write(b"0" * 300000)
        open(os.path.join(root, "data/build-allowlist.txt"), "w").write("PRR b62-stable\nPRR i15-beta\n")
        port = free_port()
        args = f"--port {port} --answer --build-allowlist data/build-allowlist.txt --server-vars data/missing-vars.json"
        open(os.path.join(root, "cc.args"), "w").write(f"CC_ARGS={args}\n")
        open(os.path.join(root, "mp.args"), "w").write("MP_ARGS=--port 62000 --game-port 62001 --game-host 203.0.113.1\n")
        open(os.path.join(root, "mp.log"), "w").write("rr3_mp_server.py v0.50. Listening on UDP 0.0.0.0, "
                                                      "game host 203.0.113.1\n")
        log = open(os.path.join(root, "cc.log"), "w")
        log.write("rr3_cc_server.py v6.85. Listening on http://0.0.0.0:62002/ (test)\n"
                  "[0001] 00:00:00.000 sync from 198.51.100.7 id fedcba9876543210 rrsecret:0011aabb sync failed -> 403\n"
                  "Traceback (most recent call last):\n  File \"x\", line 1\nValueError: test boom\n"
                  "[----] 00:00:01.000 slots: 2 busy of 256, top 198.51.100.8\n"
                  "[----] 00:01:00.000 slots: phone 256 busy (peak 256 of 256), local 0 (peak 1 of 64); "
                  "refused this minute: 37 phone, 0 local (since start 37, 0); 900 requests, avg 80 ms, "
                  "max 14389 ms (POST /CC_Sync.php), lock wait max 701 ms, lock held max 674 ms\n"
                  "[0002] 00:01:01.000 POST /time -> 1.0[----] 00:01:01.500 slow: PUT /save/... took 9 ms\n"
                  "[----] 00:02:00.000 slots: phone 10 busy (peak 20 of 256), local 0 (peak 1 of 64); "
                  "refused this minute: 0 phone, 0 local (since start 37, 0); 800 requests, avg 50 ms, "
                  "max 900 ms (POST /CC_Sync.php), lock wait max 5 ms, lock held max 4 ms; top 198.51.100.8\n"
                  "[----] 01:00:00.000 mem: rss 1800 MB, 1700 MB after malloc_trim (-100 MB); up 1.0 h; x\n"
                  "[----] 02:00:00.000 mem: rss 1860 MB, 1750 MB after malloc_trim (-110 MB); up 2.0 h; x\n"
                  "[----] 03:00:00.000 mem: rss 1740 MB, 1650 MB after malloc_trim (-90 MB); up 3.0 h; x\n")
        log.flush()
        cc = subprocess.Popen([sys.executable, "rr3_cc_server.py"] + args.split()[:-2], cwd=root,
                              stdout=log, stderr=subprocess.STDOUT)
        for _ in range(100):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/time", timeout=1)
                break
            except OSError:
                time.sleep(0.2)
        before = snapshot(root)
        before.pop("cc.log", None)
        p = subprocess.run([sys.executable, "-I", os.path.join(root, "rr3_box_check.py"), "--no-public", "--timeout", "2",
                            "--only", "args,scripts,files,ports,http,logs,scan,data,lists"],
                           capture_output=True, text=True, timeout=120)
        rep = p.stdout
        expect(p.returncode == 1, f"exit code 1 with a FAIL (got {p.returncode})")
        expect(f"OK   tcp {port} listening" in rep, "CC port found listening (port from cc.args)")
        expect("OK   CC /time:" in rep and "OK   CC status:" in rep, "CC /time and /prr/api/status answered")
        expect("OK   CC unknown path" in rep, "unknown path gets --status 503")
        expect(("CC attest challenge" in rep) == ("rr3_attest.py" in PLUGINS),
               "v1.4: the attest challenge is probed only with rr3_attest.py in the folder")
        expect("FAIL Caddy :8444" in rep, "no Caddy here: FAIL")
        expect("rr3_cc_server.py             v6.85" in rep or "rr3_cc_server.py             v" in rep,
               "scripts: CC with its VERSION")
        expect("--build-allowlist data/build-allowlist.txt:" in rep and "| PRR i15-beta" in rep,
               "allowlist described and printed whole")
        expect("FAIL rr3-cc --server-vars data/missing-vars.json: missing" in rep, "missing file in the arguments FAILs")
        expect("last slots: [----] 00:02:00.000 slots: phone 10 busy" in rep, "last slots line found")
        expect("ValueError: test boom" in rep and "1 traceback(s)" in rep, "traceback found and shown")
        expect("198.51.100.7" not in rep and "198.51.100.8" not in rep and "fedcba9876543210" not in rep and "0011aabb" not in rep,
               "player address, id and secret masked in the report")
        expect("game host 203.0.113.1" in rep, "the box's own address (mp.args --game-host) stays in the full report")
        expect("prr-att.key: " not in rep or "md5 hidden" in rep, "key files: md5 hidden")
        expect("data/ mode 0o700" in rep, "data folder mode read")
        expect("cc.log: 1 place(s) where two log lines were written on one" in rep, "joined log lines counted")
        expect(bc.JOINED.split("a[----] 2026-12-11 18:41:04.505 OMP positions: x") ==
               ["a", "[----] 2026-12-11 18:41:04.505 OMP positions: x"], "v1.6: joined line split at a dated [----]")
        expect(not any(l.strip().startswith("1  POST /time -> N.N[") for l in rep.splitlines()),
               "joined line split before the tally")
        expect("refused (all slots busy): 37 in 1 minute(s); peak busy 256; slowest request 14389 ms; "
               "longest lock wait 701 ms" in rep, "scan: refused minutes, peak, slowest, lock wait")
        expect("00:01:00  refused     37  (peak 256 of 256; 1 min after a CC start)" in rep,
               "scan: worst minute listed, with minutes after the start")
        expect("1 of the 1 minutes (37 refused) are within 10 min after a CC start" in rep, "scan: refusals near starts")
        expect("01:00:00    1800 / 1700" in rep and "rss 1740 to 1860 MB, trend -30 MB/h" in rep,
               "scan: memory range and trend since the start")
        expect("files  data/member-moves" in rep and "293.0 KB" in rep, "data summed by top-level entry")
        p2 = subprocess.run([sys.executable, "-I", os.path.join(root, "rr3_box_check.py"), "--no-redact", "--only", "logs"],
                            capture_output=True, text=True, timeout=60)
        expect("198.51.100.8" in p2.stdout, "--no-redact shows the address")
        p3 = subprocess.run([sys.executable, "-I", os.path.join(root, "rr3_box_check.py"), "--box-ip", "198.51.100.8",
                             "--only", "logs"], capture_output=True, text=True, timeout=60)
        expect("top 198.51.100.8" in p3.stdout and "203.0.113.1" not in p3.stdout,
               "--box-ip keeps that address and masks the mp.args one")
        expect("198.51.100.7" not in p3.stdout and "fedcba9876543210" not in p3.stdout,
               "--box-ip: the player address and id still masked")
        after = snapshot(root)
        after.pop("cc.log", None)
        new = sorted(set(after) - set(before))
        expect(not [n for n in new if not n.startswith("data/")] and "cc.args" in after,
               f"the report wrote nothing outside CC's own data (new files: {new})")
        expect(all(before[k] == after.get(k) for k in before if not k.startswith("data/")),
               "no file outside data/ changed")
    finally:
        if cc:
            cc.terminate()
            try:
                cc.wait(10)
            except subprocess.TimeoutExpired:
                cc.kill()
        shutil.rmtree(root, ignore_errors=True)
    linger_user()
    print()
    print("all passed" if not FAILS else f"{len(FAILS)} FAILED")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
