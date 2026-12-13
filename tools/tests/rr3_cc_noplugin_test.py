#!/usr/bin/env python3
"""Checks tools/rr3_cc_server.py v6.99 (issue #1353, part of #1343; v7.0: #1357) without its
optional plugins (rr3_attest.py, rr3_cc_update.py), on a copy of CC and its
own modules in a temp folder (no game, no network):

- --help lists no attestation or updater flag (--no-attest,
  --attest-enforce, --attest-ios-exempt, --asset-gate-enforce,
  --asset-gate-grace, --att-token-key, --attest-state, --attest-status,
  --update-rules, --update-testers, --update-signer) and no attestation
  paragraph; it lists --admin-key (alias --att-admin-key);
- a plugin flag is refused as unknown (argparse, exit 2);
- CC starts with --answer while `import cryptography` fails (the package
  is blocked for the CC process): no attestation step, no attestation or
  asset gate note in the start line;
- /prr/attest/challenge, /prr/attest, /prr/api/att/check, /prr-gate/asset,
  /prr/update and /prr/update/report answer 404 (GET and POST);
- the admin key: made on first start (0600) at --admin-key; with it,
  POST /prr/api/member/move, /prr/api/member/link and
  /prr/api/member/unlink answer (a dry run, not 503); a wrong X-PRR-Admin
  gets 401; --att-admin-key FILE is accepted as the same flag;
- a plugin module that requires one that is missing stops CC with a clear
  message (rr3_cc_update.py without rr3_attest.py); v7.0 (#1357): only a
  start that serves; --help, --held-report and --ratings-report run;
- v7.0 (#1357): a plugin file of another version (rr3_attest.py v1.8
  without CC_PLUGIN["api"], v1.7 without CC_PLUGIN) stops CC, --help too,
  with one line naming the file and the version it needs, no traceback.

Part of Project Resurrection's work on Real Racing 3. Not affiliated with,
endorsed or supported by Electronic Arts.

Usage: python3 tools/tests/rr3_cc_noplugin_test.py
"""
import base64
import http.client
import json
import os
import shutil
import socket
import stat
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(HERE, "..")
COPY = ("rr3_cc_server.py", "rr3_cc_blob.py", "rr3_build_policy.py", "rr3_custom_rooms.py", "rr3_clubs.py",
        "rr3_sessions.py", "rr3_member_move.py")     # rr3_sessions: CC v7.29 (#1524)
PLUGIN_FLAGS = ("--no-attest", "--attest-enforce", "--attest-ios-exempt", "--asset-gate-enforce",
                "--asset-gate-grace", "--att-token-key", "--attest-state", "--attest-status",
                "--update-rules", "--update-testers", "--update-signer")
PLUGIN_PATHS = ("/prr/attest/challenge", "/prr/attest", "/prr/api/att/check", "/prr-gate/asset",
                "/prr/update", "/prr/update/report")
# Runs CC as __main__ with `cryptography` unimportable (CC must not need it without TLS).
NO_CRYPTO = ("import importlib.abc, runpy, sys\n"
             "class Block(importlib.abc.MetaPathFinder):\n"
             "    def find_spec(self, name, path=None, target=None):\n"
             "        if name == 'cryptography' or name.startswith('cryptography.'):\n"
             "            raise ImportError('blocked by rr3_cc_noplugin_test')\n"
             "sys.meta_path.insert(0, Block())\n"
             "sys.argv = sys.argv[1:]\n"
             "runpy.run_path(sys.argv[0], run_name='__main__')\n")
FAILS = []


def check(what, ok):
    print(("ok   " if ok else "FAIL ") + what)
    if not ok:
        FAILS.append(what)


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def folder(extra=()):
    d = tempfile.mkdtemp(prefix="cc-noplugin-")
    for f in COPY + tuple(extra):
        shutil.copy(os.path.join(TOOLS, f), d)
    return d


def cc(d, *args, timeout=60):
    return subprocess.run([sys.executable, "-c", NO_CRYPTO, os.path.join(d, "rr3_cc_server.py")] + list(args),
                          cwd=d, capture_output=True, text=True, timeout=timeout)


def call(port, method, path, body=b"", headers=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    c.request(method, path, body if method == "POST" else None, headers or {})
    r = c.getresponse()
    data = r.read()
    c.close()
    return r.status, data


def main():
    d = folder()
    check("the copy holds no plugin file", not any(os.path.exists(os.path.join(d, f))
                                                   for f in ("rr3_attest.py", "rr3_cc_update.py")))

    # --help
    p = cc(d, "--help")
    check("--help works without the plugins", p.returncode == 0)
    flags = {w.strip("[],") for w in p.stdout.split() if w.startswith(("--", "[--"))}
    check("--help: no attestation or updater flag", not flags & set(PLUGIN_FLAGS))
    check("--help: no attestation paragraph", "Key attestation (v5.38" not in p.stdout
          and "Attestation tokens (v5.58" not in p.stdout)
    check("--help: --admin-key, alias --att-admin-key", "--admin-key, --att-admin-key FILE" in p.stdout)
    p = cc(d, "--answer", "--attest-enforce", "--port", "0")
    check("a plugin flag is unknown (exit 2)", p.returncode == 2 and "unrecognized arguments: --attest-enforce"
          in p.stderr)

    # a real start, cryptography blocked
    port = free_port()
    log = open(os.path.join(d, "cc.log"), "w")
    proc = subprocess.Popen([sys.executable, "-u", "-c", NO_CRYPTO, os.path.join(d, "rr3_cc_server.py"),
                             "--answer", "--port", str(port), "--admin-key", "data/admin.key"],
                            cwd=d, stdout=log, stderr=subprocess.STDOUT)
    try:
        for _ in range(300):
            if "Listening on" in open(os.path.join(d, "cc.log")).read() or proc.poll() is not None:
                break
            time.sleep(0.2)
        text = open(os.path.join(d, "cc.log")).read()
        start = next((x for x in text.splitlines() if "Listening on" in x), "")
        check("CC starts with --answer and no cryptography", bool(start) and proc.poll() is None)
        if not start:
            print(text[-3000:])
            return
        check("no attestation step", " start attestation: " not in text)
        check("start line: no attestation or asset gate note",
              "attestation" not in start and "asset gate" not in start and "tokens" not in start)
        key_path = os.path.join(d, "data", "admin.key")
        check("--admin-key made on first start, 0600", os.path.isfile(key_path)
              and stat.S_IMODE(os.stat(key_path).st_mode) == 0o600)

        for path in PLUGIN_PATHS:
            for method in ("GET", "POST"):
                st, _b = call(port, method, path, b"{}")
                check(f"{method} {path}: 404", st == 404)

        key = open(key_path).read().strip()
        assert len(base64.b64decode(key)) == 32
        good = {"X-PRR-Admin": key, "Content-Type": "application/json"}
        for path, body in (("/prr/api/member/move", {"from": 1001, "to": 2001}),
                           ("/prr/api/member/link", {"from": 1001, "to": 2001}),
                           ("/prr/api/member/unlink", {"member": 1001})):
            st, data = call(port, "POST", path, json.dumps(body).encode(), good)
            answer = json.loads(data) if data else {}
            check(f"{path} with --admin-key: answered ({st}), not 503 or 404",
                  st not in (401, 404, 503) and "ok" in answer)
            st, _d = call(port, "POST", path, json.dumps(body).encode(), {"X-PRR-Admin": "AAAA"})
            check(f"{path}: wrong X-PRR-Admin -> 401", st == 401)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            proc.kill()
        log.close()

    # --att-admin-key: the same flag (the live start line has it)
    port = free_port()
    proc = subprocess.Popen([sys.executable, "-u", "-c", NO_CRYPTO, os.path.join(d, "rr3_cc_server.py"),
                             "--answer", "--port", str(port), "--att-admin-key", "data/admin.key"],
                            cwd=d, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        ok = False
        for line in proc.stdout:
            if "Listening on" in line:
                ok = True
                break
        if ok:
            st, _d = call(port, "POST", "/prr/api/member/unlink", json.dumps({"member": 1001}).encode(),
                          {"X-PRR-Admin": key})
            ok = st not in (401, 404, 503)
        check("--att-admin-key FILE: accepted, the same key", ok)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            proc.kill()

    # a plugin that needs a missing one: v7.0 (#1357) refuses only a start that serves
    if os.path.isfile(os.path.join(TOOLS, "rr3_cc_update.py")):
        d2 = folder(("rr3_cc_update.py",))
        need = "rr3_cc_update.py is a plugin that needs rr3_attest.py"
        p = cc(d2, "--answer", "--port", "0")
        check("rr3_cc_update.py without rr3_attest.py: CC refuses to serve, naming it",
              p.returncode == 1 and need in p.stderr and "Traceback" not in p.stderr)
        p = cc(d2, "--help")
        check("rr3_cc_update.py without rr3_attest.py: --help still works",
              p.returncode == 0 and "--update-rules" in p.stdout and need not in p.stderr)
        p = cc(d2, "--held-report")
        check("rr3_cc_update.py without rr3_attest.py: --held-report still works",
              p.returncode == 0 and "held report" in p.stdout and need not in p.stderr)
        p = cc(d2, "--answer", "--ratings-report", "2026-W48")      # runs after the plugins' set-up
        check("rr3_cc_update.py without rr3_attest.py: --ratings-report still works (plugin skipped)",
              p.returncode == 0 and "rated players" in p.stdout and need not in p.stderr)
    else:
        print("     (rr3_cc_update.py not here: its requires check left out)")

    # v7.0 (#1357): a plugin file of another version (a partial deploy) stops CC with one line
    if os.path.isfile(os.path.join(TOOLS, "rr3_attest.py")):
        src = open(os.path.join(TOOLS, "rr3_attest.py")).read()
        assert src.count('"api": 1, ') == 1, "rr3_attest.py: CC_PLUGIN's api"
        old = {"rr3_attest v1.8 (CC_PLUGIN without api)":
               src.replace('"api": 1, ', "").replace('\nVERSION = "', '\nVERSION = "1.8"  # was "', 1),
               "rr3_attest v1.7 (no CC_PLUGIN)": 'VERSION = "1.7"\n\ndef load_key_file(path):\n    pass\n'}
        for what, text in old.items():
            d3 = folder()
            with open(os.path.join(d3, "rr3_attest.py"), "w") as f:
                f.write(text)
            for argv in (("--help",), ("--answer", "--port", "0")):
                p = cc(d3, *argv)
                lines = p.stderr.strip().splitlines()
                check(f"{what}, {argv[0]}: one clear line, no traceback",
                      p.returncode == 1 and len(lines) == 1 and "Traceback" not in p.stderr
                      and lines[0].startswith("rr3_attest.py v1.") and "not a plugin for rr3_cc_server.py v"
                      in lines[0] and "rr3_attest.py v1.9" in lines[0])
    else:
        print("     (rr3_attest.py not here: the version check left out)")

if __name__ == "__main__":
    main()
    print(f"\n{len(FAILS)} failed" if FAILS else "\nrr3_cc_noplugin_test: all checks passed")
    sys.exit(1 if FAILS else 0)
