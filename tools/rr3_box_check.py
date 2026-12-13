#!/usr/bin/env python3
"""Read-only health check of the server box (CC and MP), one text report.

Part of Project Resurrection's work on Real Racing 3. Not affiliated with,
endorsed or supported by Electronic Arts.

Run on the box as `user`, from the folder the servers run in:

    cd ~/rr3 && python3 rr3_box_check.py > ~/box-check.txt

It changes nothing: it reads files, /proc, `systemctl --user`, `journalctl
--user`, and sends a few GET requests to CC, Caddy and the public names
(each one is a normal request line in cc.log). It never prints the contents
of key, secret or save files.

Sections: host, units, processes, arguments, scripts, data files, ports,
http probes, TLS, MP status, logs, journal, data folder, admin lists,
Caddy, backups. Each check line starts with OK, WARN, FAIL or INFO; the
summary at the end counts them.

Player addresses, Android ids and secrets in log lines are masked by
default (`--no-redact` shows them; keep that output off GitHub).

Options:
  --root DIR        servers' folder (default: the folder this script is in)
  --cc-port N       CC port (default: from cc.args, else 62002)
  --log-tail-mb N   how much of the end of cc.log / mp.log to read (default 16)
  --scan-mb N       how much of the end of cc.log to scan for `slots:` and
                    `mem:` lines (default 3072; 0 = off)
  --no-public       skip the requests to the public names
  --no-redact       don't mask addresses and ids
  --box-ip IP       the box's own public address, left unmasked (default:
                    `--game-host` in mp.args, when it is an IPv4 address)
  --timeout S       per request (default 6)

v1.4 (#1353): CC's attestation is an optional plugin (rr3_attest.py next
to rr3_cc_server.py): the venv cryptography check and the
/prr/attest/challenge probe run only when rr3_attest.py is in the folder.
v1.5 (#1376): the linger check asks loginctl about the user running the
report (getpass.getuser()); it no longer falls back to a fixed name.
v1.6 (#1638): joined log lines are also split at a "[----]" with a date
("[----] 2026-12-11 18:41:04.505", MP v0.71's stamp).

docs/server.md is the index of what the box runs; docs/server-box.md the
deploy record.
"""
import argparse
import getpass
import hashlib
import json
import os
import re
import shlex
import shutil
import socket
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.request

VERSION = "1.6"

# What the box is expected to run (docs/server.md, docs/server-box.md).
CC_UNIT, MP_UNIT = "rr3-cc", "rr3-mp"
EXPECTED_PORTS = [  # (proto, port, who)
    ("tcp", 62002, "CC (http + TLS)"),
    ("udp", 62000, "MP master"),
    ("udp", 62001, "MP game server"),
    ("tcp", 80, "Caddy"),
    ("tcp", 8444, "Caddy (prr3 site)"),
    ("tcp", 60205, "Caddy (assets, devel's server)"),
    ("tcp", 4000, "jekyll (prr3 site)"),
    ("tcp", 9080, "devel's private_server"),
    ("tcp", 9081, "devel's asset server"),
]
PUBLIC_PROBES = [  # (name, url, expected status codes)
    ("site status", "https://site.example.org/prr/api/status", (200,)),
    ("site dashboard", "https://site.example.org/dashboard/", (200,)),
    ("CC direct /time", "http://servers.example.org:62002/time", (200,)),
]
# Files whose contents may be printed whole (lists of build labels or flags).
SHOW_WHOLE = {"build-allowlist.txt", "asset-testers.txt", "rr3-server-vars.json"}
# Never printed, only size / mode / mtime.
SECRET_HINTS = ("key", "secret", "session", "cert", "pem", "token")

results = {"OK": 0, "WARN": 0, "FAIL": 0, "INFO": 0}
REDACT = True

IPV4 = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
IPV6 = re.compile(r"(?<![\w:])[0-9a-fA-F]{0,4}(?::[0-9a-fA-F]{0,4}){2,7}(?![\w:])")
HEX16 = re.compile(r"\b[0-9a-fA-F]{16}\b")
SECRETS = re.compile(r"(rrsecret:|rrclear:|X-PRR-Att:\s*|prr_session=)\S+", re.I)
KEEP_IPS = {"127.0.0.1", "0.0.0.0"}  # main() adds the box's own address


def redact(text):
    if not REDACT:
        return text
    text = SECRETS.sub(lambda m: m.group(1) + "<hidden>", text)
    text = IPV4.sub(lambda m: m.group(0) if m.group(0) in KEEP_IPS else "<ip>", text)
    # an address has "::" or a 3-4 digit group; a time like 12:00:01 has neither
    text = IPV6.sub(lambda m: "<ip6>" if "::" in m.group(0) or re.search(r"[0-9a-fA-F]{3}", m.group(0))
                    else m.group(0), text)
    return HEX16.sub("<id>", text)


def out(line=""):
    print(redact(line), flush=True)


def check(level, text):
    results[level] += 1
    out(f"{level:4} {text}")


def section(title):
    out()
    out(f"== {title} " + "=" * max(0, 66 - len(title)))


def run(cmd, timeout=15):
    env = dict(os.environ)
    env.setdefault("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env)
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except (OSError, subprocess.TimeoutExpired) as e:
        return None, str(e)


def md5(path, limit=512 * 1024 * 1024):
    try:
        if os.path.getsize(path) > limit:
            return "(too big)"
        h = hashlib.md5()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest()
    except OSError as e:
        return f"(unreadable: {e.strerror})"


def human(n):
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024


def age(ts):
    s = time.time() - ts
    if s < 120:
        return f"{s:.0f} s ago"
    if s < 7200:
        return f"{s / 60:.0f} min ago"
    if s < 172800:
        return f"{s / 3600:.1f} h ago"
    return f"{s / 86400:.1f} d ago"


def stamp(ts):
    return time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime(ts))


def read_args(path, var):
    """cc.args / mp.args: one line `VAR=...`, split on spaces (as systemd)."""
    try:
        with open(path) as f:
            for line in f:
                line = line.strip()
                if line.startswith(var + "="):
                    return line[len(var) + 1:].split()
    except OSError:
        return None
    return []


def box_ip_from_args(root):
    """The box's public address: mp.args `--game-host` if it is an IPv4
    address (v1.3; v1.2 had it as a constant), else None."""
    host = flag_values(read_args(os.path.join(root, "mp.args"), "MP_ARGS") or []).get("--game-host")
    return host if isinstance(host, str) and IPV4.fullmatch(host) else None


def flag_values(args):
    """{flag: value or True}, last one wins."""
    vals, i = {}, 0
    while i < len(args):
        a = args[i]
        if a.startswith("--"):
            if "=" in a:
                k, v = a.split("=", 1)
                vals[k] = v
            elif i + 1 < len(args) and not args[i + 1].startswith("--"):
                vals[a] = args[i + 1]
                i += 1
            else:
                vals[a] = True
        i += 1
    return vals


# ---------------------------------------------------------------- sections

def host_section(root):
    section("host")
    out(f"INFO rr3_box_check.py v{VERSION}, {stamp(time.time())}, host {socket.gethostname()}")
    try:
        up = float(open("/proc/uptime").read().split()[0])
        load = open("/proc/loadavg").read().split()[:3]
        out(f"INFO uptime {up / 86400:.1f} d, load {' '.join(load)}, {os.cpu_count()} CPUs")
    except OSError:
        pass
    mem = {}
    try:
        for line in open("/proc/meminfo"):
            k, v = line.split(":", 1)
            mem[k] = int(v.split()[0]) * 1024
        avail, total = mem.get("MemAvailable", 0), mem.get("MemTotal", 1)
        level = "OK" if avail / total > 0.15 else "WARN"
        check(level, f"memory: {human(avail)} available of {human(total)}"
              f"; swap used {human(mem.get('SwapTotal', 0) - mem.get('SwapFree', 0))}")
    except (OSError, ValueError):
        pass
    for where in (root, os.path.expanduser("~")):
        du = shutil.disk_usage(where)
        free = du.free / du.total
        check("OK" if free > 0.10 else ("WARN" if free > 0.03 else "FAIL"),
              f"disk at {where}: {human(du.free)} free of {human(du.total)} ({free:.0%})")
    for py in ("/usr/bin/python3", os.path.join(root, "venv/bin/python3")):
        rc, txt = run([py, "--version"])
        check("OK" if rc == 0 else "FAIL", f"{py}: {txt.strip()}")
    if has_attest(root):        # v1.4 (#1353): only CC's attestation plugin needs it
        rc, txt = run([os.path.join(root, "venv/bin/python3"), "-c", "import cryptography; print(cryptography.__version__)"])
        check("OK" if rc == 0 else "WARN",
              f"venv cryptography (key attestation): {txt.strip().splitlines()[-1] if txt.strip() else '?'}")


def units_section():
    section("systemd units (user user)")
    pids = {}
    for unit in (CC_UNIT, MP_UNIT):
        rc, txt = run(["systemctl", "--user", "show", unit, "-p",
                       "ActiveState,SubState,MainPID,NRestarts,ExecMainStartTimestamp,Result,UnitFileState"])
        if rc is None or "ActiveState" not in txt:
            check("FAIL", f"{unit}: systemctl --user show failed: {txt.strip()[:200]}")
            continue
        p = dict(l.split("=", 1) for l in txt.splitlines() if "=" in l)
        pids[unit] = int(p.get("MainPID") or 0)
        ok = p.get("ActiveState") == "active" and p.get("SubState") == "running"
        check("OK" if ok else "FAIL",
              f"{unit}: {p.get('ActiveState')}/{p.get('SubState')}, pid {p.get('MainPID')}, "
              f"since {p.get('ExecMainStartTimestamp') or '?'}, enabled: {p.get('UnitFileState')}")
        n = int(p.get("NRestarts") or 0)
        check("OK" if n == 0 else "WARN", f"{unit}: {n} automatic restart(s) since the unit was last started by hand")
    rc, txt = run(["loginctl", "show-user", getpass.getuser(), "-p", "Linger"])
    check("OK" if "Linger=yes" in txt else "WARN", f"linger: {txt.strip() or '?'} (units start at boot only with yes)")
    for unit in (CC_UNIT, MP_UNIT):
        path = os.path.expanduser(f"~/.config/systemd/user/{unit}.service")
        if os.path.exists(path):
            out(f"INFO {unit}.service md5 {md5(path)} (repo: tools/systemd/{unit}.service)")
        else:
            check("WARN", f"{path} missing")
    return pids


def proc_info(pid):
    info = {}
    try:
        info["cmdline"] = open(f"/proc/{pid}/cmdline", "rb").read().split(b"\0")
        info["cmdline"] = [a.decode(errors="replace") for a in info["cmdline"] if a]
        for line in open(f"/proc/{pid}/status"):
            if line.startswith(("VmRSS", "VmHWM", "Threads")):
                k, v = line.split(":", 1)
                info[k] = v.strip()
        info["fds"] = len(os.listdir(f"/proc/{pid}/fd"))
        for line in open(f"/proc/{pid}/limits"):
            if line.startswith("Max open files"):
                info["nofile"] = line.split()[3]
        info["started"] = os.stat(f"/proc/{pid}").st_mtime
    except OSError as e:
        info["error"] = e.strerror
    return info


def processes_section(pids, root):
    section("processes")
    running = {}
    for unit, pid in pids.items():
        if not pid:
            continue
        info = proc_info(pid)
        if "error" in info:
            check("FAIL", f"{unit} pid {pid}: {info['error']}")
            continue
        running[unit] = info["cmdline"]
        out(f"INFO {unit} pid {pid}: RSS {info.get('VmRSS')}, peak {info.get('VmHWM')}, "
            f"{info.get('Threads')} threads, {info.get('fds')} open files (limit {info.get('nofile')})")
        out(f"INFO {unit} command: {' '.join(shlex.quote(a) for a in info['cmdline'])}")
        try:
            if info.get("nofile") and info["fds"] > 0.8 * int(info["nofile"]):
                check("WARN", f"{unit}: open files near the limit")
        except ValueError:
            pass
    rc, txt = run(["pgrep", "-fa", "rr3_(cc|mp)_server"])
    lines = [l for l in txt.splitlines() if "rr3_box_check" not in l]
    extra = [l for l in lines if int(l.split()[0]) not in pids.values()]
    check("OK" if not extra else "WARN",
          f"{len(lines)} server process(es) of this user; outside the units: {len(extra)}")
    for l in extra:
        out(f"     {l}")
    return running


def arguments_section(root, running):
    section("arguments (cc.args / mp.args vs the running command)")
    parsed = {}
    for unit, fname, var in ((CC_UNIT, "cc.args", "CC_ARGS"), (MP_UNIT, "mp.args", "MP_ARGS")):
        path = os.path.join(root, fname)
        args = read_args(path, var)
        if args is None:
            check("FAIL", f"{fname} not found")
            continue
        st = os.stat(path)
        out(f"INFO {fname} ({len(args)} words, changed {stamp(st.st_mtime)}, mode {oct(st.st_mode & 0o777)}):")
        out("     " + " ".join(args))
        parsed[unit] = flag_values(args)
        cmd = running.get(unit)
        if cmd:
            live = cmd[2:] if len(cmd) > 2 else []
            if live == args:
                check("OK", f"{unit} runs with {fname} as it is now")
            else:
                added = sorted(set(live) - set(args))
                gone = sorted(set(args) - set(live))
                check("WARN", f"{unit} runs with other arguments than {fname} "
                              f"(edited since the last restart?): only running {added}, only in file {gone}")
    return parsed


def scripts_section(root):
    section("scripts and versions")
    for name in sorted(os.listdir(root)):
        if not (name.startswith("rr3") and name.endswith(".py")):
            continue
        path = os.path.join(root, name)
        ver = "-"
        try:
            with open(path, errors="replace") as f:
                for line in f:
                    m = re.match(r'^VERSION\s*=\s*"([^"]+)"', line)
                    if m:
                        ver = m.group(1)
                        break
        except OSError:
            pass
        st = os.stat(path)
        out(f"INFO {name:28} v{ver:6} md5 {md5(path)} {stamp(st.st_mtime)}")


def describe_path(path):
    if not os.path.exists(path):
        return None
    st = os.stat(path)
    base = os.path.basename(path).lower()
    if os.path.isdir(path):
        n, size = 0, 0
        for dp, _, files in os.walk(path):
            for f in files:
                try:
                    size += os.path.getsize(os.path.join(dp, f))
                    n += 1
                except OSError:
                    pass
        return f"dir, {n} files, {human(size)}, mode {oct(st.st_mode & 0o777)}"
    secret = any(h in base for h in SECRET_HINTS)
    digest = "md5 hidden (secret)" if secret else f"md5 {md5(path)}"
    return f"{human(st.st_size)}, {digest}, changed {stamp(st.st_mtime)}, mode {oct(st.st_mode & 0o777)}"


def datafiles_section(root, parsed):
    section("files named in the arguments")
    for unit, vals in parsed.items():
        for flag, val in sorted(vals.items()):
            if val is True or val.startswith(("http", "/dev")) or re.fullmatch(r"[\d.,:-]+", val):
                continue
            path = val if os.path.isabs(val) else os.path.join(root, val)
            if not ("/" in val or "." in val):
                continue
            d = describe_path(path)
            if d is None:
                check("FAIL" if flag not in ("--out",) else "WARN", f"{unit} {flag} {val}: missing")
            else:
                out(f"OK   {unit} {flag} {val}: {d}")
                results["OK"] += 1
                if os.path.basename(path) in SHOW_WHOLE and os.path.isfile(path) and os.path.getsize(path) < 8192:
                    for line in open(path, errors="replace"):
                        out(f"       | {line.rstrip()}")


def listening():
    found = set()
    for proto, fname in (("tcp", "tcp"), ("tcp", "tcp6"), ("udp", "udp"), ("udp", "udp6")):
        try:
            with open(f"/proc/net/{fname}") as f:
                next(f)
                for line in f:
                    parts = line.split()
                    port = int(parts[1].rsplit(":", 1)[1], 16)
                    state = parts[3]
                    if proto == "tcp" and state != "0A":  # LISTEN
                        continue
                    if proto == "udp" and state != "07":
                        continue
                    found.add((proto, port, fname.endswith("6")))
        except OSError:
            pass
    return found


def tcp_states(port):
    names = {"01": "ESTABLISHED", "06": "TIME_WAIT", "08": "CLOSE_WAIT", "03": "SYN_RECV"}
    counts = {}
    for fname in ("tcp", "tcp6"):
        try:
            with open(f"/proc/net/{fname}") as f:
                next(f)
                for line in f:
                    parts = line.split()
                    if int(parts[1].rsplit(":", 1)[1], 16) == port:
                        s = names.get(parts[3])
                        if s:
                            counts[s] = counts.get(s, 0) + 1
        except OSError:
            pass
    return counts


def ports_section(cc_port):
    section("ports")
    found = listening()
    for proto, port, who in EXPECTED_PORTS:
        if proto == "tcp" and port == 62002:
            port = cc_port
        v4 = (proto, port, False) in found
        v6 = (proto, port, True) in found
        ours = port in (cc_port, 62000, 62001)
        if v4 or v6:
            check("OK", f"{proto} {port} listening ({'v4' if v4 else ''}{' v6' if v6 else ''}): {who}")
        else:
            check("FAIL" if ours else "WARN", f"{proto} {port} not listening: {who}")
    st = tcp_states(cc_port)
    level = "WARN" if st.get("CLOSE_WAIT", 0) > 50 or st.get("SYN_RECV", 0) > 50 else "OK"
    check(level, f"CC connections on {cc_port}: {st or 'none'}")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def fetch(url, timeout, method="GET", insecure=False, cafile=None):
    """(status, headers, body bytes, ms) without following redirects."""
    ctx = None
    if url.startswith("https"):
        ctx = ssl.create_default_context(cafile=cafile)
        if insecure:
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
    opener = urllib.request.build_opener(NoRedirect, urllib.request.HTTPSHandler(context=ctx))
    req = urllib.request.Request(url, method=method, headers={"User-Agent": f"rr3_box_check/{VERSION}"})
    t = time.monotonic()
    try:
        with opener.open(req, timeout=timeout) as r:
            return r.status, r.headers, r.read(65536), (time.monotonic() - t) * 1000
    except urllib.error.HTTPError as e:
        return e.code, e.headers, e.read(4096) if e.fp else b"", (time.monotonic() - t) * 1000
    except (urllib.error.URLError, OSError, ssl.SSLError) as e:
        return None, None, str(getattr(e, "reason", e)).encode(), (time.monotonic() - t) * 1000


def probe(name, url, expect, timeout, insecure=False, want_location=None, show_json=False, cafile=None):
    status, headers, body, ms = fetch(url, timeout, insecure=insecure, cafile=cafile)
    if status is None:
        check("FAIL", f"{name}: {url} -> no answer ({body.decode(errors='replace')[:120]}) in {ms:.0f} ms")
        return None
    loc = headers.get("Location", "") if headers else ""
    good = status in expect and (want_location is None or want_location in loc)
    extra = f" -> {loc}" if loc else ""
    level = "OK" if good else "FAIL"
    if good and ms > 2000:
        level = "WARN"
    check(level, f"{name}: {url} -> {status}{extra} in {ms:.0f} ms")
    if show_json and body:
        try:
            out("       " + json.dumps(json.loads(body))[:400])
        except ValueError:
            out("       " + body[:200].decode(errors="replace"))
    return status, headers, body


def has_attest(root):
    """v1.4 (#1353): attestation is an optional CC plugin (rr3_attest.py
    next to rr3_cc_server.py); without it CC needs no cryptography and has
    no /prr/attest endpoints."""
    return os.path.isfile(os.path.join(root, "rr3_attest.py"))


def http_section(cc_port, timeout, public, root):
    section("http probes (local)")
    base = f"http://127.0.0.1:{cc_port}"
    r = probe("CC /time", f"{base}/time", (200,), timeout)
    if r and r[1] is not None:
        try:
            skew = float(r[1].get("X-Request-Start", "0")) - time.time()
            check("OK" if abs(skew) < 5 else "WARN", f"CC clock vs this script: {skew:+.1f} s")
        except ValueError:
            pass
    probe("CC status", f"{base}/prr/api/status", (200,), timeout, show_json=True)
    probe("CC live", f"{base}/prr/api/live", (200,), timeout, show_json=True)
    probe("CC stats", f"{base}/prr/api/stats", (200,), timeout)
    probe("CC wtt", f"{base}/prr/api/wtt", (200,), timeout)
    probe("CC rooms", f"{base}/prr/api/rooms", (200,), timeout)
    if has_attest(root):        # v1.4 (#1353): CC's attestation plugin is here
        probe("CC attest challenge", f"{base}/prr/attest/challenge", (200,), timeout)
    probe("CC unknown path (expect --status, 503)", f"{base}/rr3_box_check", (503,), timeout)
    probe("Caddy :8444 -> CC api", "http://127.0.0.1:8444/prr/api/status", (200,), timeout)
    probe("Caddy :8444 /prr/ -> dashboard", "http://127.0.0.1:8444/prr/", (301, 302, 308), timeout,
          want_location="/dashboard/")
    probe("Caddy :8444 /update", "http://127.0.0.1:8444/update", (301, 302, 308), timeout,
          want_location="getting_started")
    probe("Caddy :8444 site", "http://127.0.0.1:8444/", (200,), timeout)
    probe("Caddy :80 /prr/login -> prr3", "http://127.0.0.1/prr/login", (301, 302, 308), timeout,
          want_location="site.example.org")
    probe("Caddy :60205 packs -> rr3-assets", "http://127.0.0.1:60205/rr3/live/rr3_box_check", (301, 302, 307, 308),
          timeout, want_location="rr3-assets.example.org")
    if public:
        section("http probes (public names, through Cloudflare or direct)")
        for name, url, expect in PUBLIC_PROBES:
            probe(name, url, expect, timeout)


def tls_section(cc_port, parsed, root, timeout, public):
    section("TLS on the CC port")
    vals = parsed.get(CC_UNIT, {})
    cert = vals.get("--tls-cert")
    if not cert:
        check("INFO", "CC runs without --tls-cert: no https on the CC port")
        return
    path = cert if os.path.isabs(cert) else os.path.join(root, cert)
    if shutil.which("openssl") and os.path.exists(path):
        rc, txt = run(["openssl", "x509", "-noout", "-subject", "-issuer", "-enddate", "-ext", "subjectAltName",
                       "-in", path])
        out("INFO " + " | ".join(l.strip() for l in txt.splitlines() if l.strip()))
        m = re.search(r"notAfter=(.+)", txt)
        if m:
            try:
                end = time.mktime(time.strptime(m.group(1).strip(), "%b %d %H:%M:%S %Y %Z"))
                days = (end - time.time()) / 86400
                check("OK" if days > 30 else ("WARN" if days > 0 else "FAIL"), f"certificate ends in {days:.0f} days")
            except ValueError:
                pass
    try:
        with socket.create_connection(("127.0.0.1", cc_port), timeout=timeout) as s:
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            with ctx.wrap_socket(s, server_hostname="servers.example.org") as t:
                check("OK", f"TLS handshake on 127.0.0.1:{cc_port}: {t.version()}, {t.cipher()[0]}")
    except (OSError, ssl.SSLError) as e:
        check("FAIL", f"TLS handshake on 127.0.0.1:{cc_port}: {e}")
    probe("CC /time over TLS (cert not checked)", f"https://127.0.0.1:{cc_port}/time", (200,), timeout, insecure=True)
    if public and os.path.exists(path):
        # Our own CA is not in the system store: check against the chain file, which carries it.
        try:
            probe("CC /time over TLS, public name, checked against our CA",
                  f"https://servers.example.org:{cc_port}/time", (200,), timeout, cafile=path)
        except (OSError, ssl.SSLError) as e:
            check("WARN", f"could not load {cert} as a CA file: {e}")


def mp_section(root):
    section("MP status file")
    path = os.path.join(root, "data/mp-status.json")
    if not os.path.exists(path):
        check("WARN", "data/mp-status.json missing")
        return
    st = os.stat(path)
    check("OK" if time.time() - st.st_mtime < 300 else "WARN", f"data/mp-status.json written {age(st.st_mtime)}")
    try:
        data = json.load(open(path))
        summary = {k: (len(v) if isinstance(v, (list, dict)) else v) for k, v in data.items()}
        out("       " + json.dumps(summary)[:500])
    except (OSError, ValueError) as e:
        check("WARN", f"data/mp-status.json unreadable: {e}")


# CC prints from many threads; print() writes the text and its newline
# separately, so two log lines can end up on one (seen on the box,
# 2026-12-01). Split them again at the next "[NNNN] HH:MM:SS" / "[----]".
# v1.6: "[----] YYYY-MM-DD HH:MM:SS" too (MP v0.71).
JOINED = re.compile(r"(?<=\S)(?=\[(?:\d{4}|----)\] (?:(?:\d{4}-\d\d-\d\d )?\d\d:\d\d:\d\d|[a-z]))")


def tail_lines(path, mb):
    """(lines, joined): the end of a log, with joined lines split again."""
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        f.seek(max(0, size - int(mb * 1024 * 1024)))
        data = f.read()
    raw = data.decode(errors="replace").splitlines()
    if size > mb * 1024 * 1024:
        raw = raw[1:]
    lines, joined = [], 0
    for l in raw:
        parts = JOINED.split(l)
        joined += len(parts) - 1
        lines.extend(parts)
    return lines, joined


LOG_MARKS = {
    "cc.log": [
        ("start", re.compile(r"rr3_cc_server\.py v[\d.]+\. Listening")),
        ("ready", re.compile(r"start: ready in")),
        ("mem", re.compile(r"^\[[^\]]*\] [\d:.]+ mem: ")),
        ("slots", re.compile(r"^\[[^\]]*\] [\d:.]+ slots: ")),
        ("live", re.compile(r"^\[[^\]]*\] [\d:.]+ live: ")),
    ],
    "mp.log": [
        ("start", re.compile(r"rr3_mp_server\.py v[\d.]+\. Listening")),
    ],
}
PROBLEM = re.compile(r"Traceback|Error\b|Exception|WARNING|slots busy|slow:|failed", re.I)
START = re.compile(r"rr3_(cc|mp)_server\.py v[\d.]+\. Listening")


def logs_section(root, mb):
    section(f"logs (last {mb} MB of each)")
    for name in ("cc.log", "mp.log"):
        path = os.path.join(root, name)
        if not os.path.exists(path):
            check("FAIL", f"{name} missing")
            continue
        st = os.stat(path)
        check("OK" if time.time() - st.st_mtime < 600 else "WARN",
              f"{name}: {human(st.st_size)}, last write {age(st.st_mtime)}")
        if st.st_size > 5 * 1024 ** 3:
            check("WARN", f"{name} is over 5 GB (no rotation)")
        lines, joined = tail_lines(path, mb)
        out(f"INFO {name}: {len(lines)} lines read")
        if joined:
            check("WARN", f"{name}: {joined} place(s) where two log lines were written on one "
                          "(threads' print() interleaving; split again for this report)")
        for label, rx in LOG_MARKS[name]:
            last = next((l for l in reversed(lines) if rx.search(l)), None)
            out(f"     last {label}: {last[:700] if last else '(none in the part read)'}")
        tracebacks = sum(1 for l in lines if "Traceback" in l)
        check("OK" if tracebacks == 0 else "WARN", f"{name}: {tracebacks} traceback(s) in the part read")
        kinds = {}
        for l in lines:
            if PROBLEM.search(l) and not START.search(l):
                key = re.sub(r"^\[[^\]]*\]\s*[\d:.]+\s*", "", redact(l))
                key = re.sub(r"\d+", "N", key)[:90]
                kinds[key] = kinds.get(key, 0) + 1
        top = sorted(kinds.items(), key=lambda kv: -kv[1])[:15]
        if top:
            out(f"     most frequent problem-looking lines (digits as N):")
            for k, n in top:
                out(f"     {n:7}  {k}")
        if tracebacks:
            idx = max(i for i, l in enumerate(lines) if "Traceback" in l)
            out("     last traceback:")
            for j, l in enumerate(lines[idx:idx + 40]):
                if j and l.startswith("["):
                    break
                out("       " + l[:300])


SLOTS_RX = re.compile(r"(\d\d:\d\d:\d\d)\.\d+ slots: phone (\d+) busy \(peak (\d+) of (\d+)\).*?"
                      r"refused this minute: (\d+) phone.*?max (\d+) ms.*?lock wait max (\d+) ms")
MEM_RX = re.compile(r"(\d\d:\d\d:\d\d)\.\d+ mem: rss (\d+) MB, (\d+) MB after malloc_trim.*?up ([\d.]+) h")
START_RX = re.compile(r"rr3_cc_server\.py v([\d.]+)\. Listening")


def scan_section(root, mb):
    """Only the `slots:`, `mem:` and start lines of a long stretch of cc.log."""
    section(f"cc.log history (last {mb:.0f} MB: slots, memory, starts)")
    path = os.path.join(root, "cc.log")
    if not os.path.exists(path) or mb <= 0:
        out("INFO skipped")
        return
    size = os.path.getsize(path)
    start = max(0, size - int(mb * 1024 * 1024))
    t0 = time.monotonic()
    minutes, refused_minutes, worst, mem, starts = 0, [], [], [], []
    since_start = None          # slots minutes since the last start line read
    peak_busy, max_ms, max_lock = 0, 0, 0
    with open(path, "rb") as f:
        f.seek(start)
        if start:
            f.readline()
        for raw in f:
            if b"slots: phone" in raw:
                m = SLOTS_RX.search(raw.decode(errors="replace"))
                if m:
                    minutes += 1
                    if since_start is not None:
                        since_start += 1
                    t, busy, peak, cap, refused, ms, lock = m.groups()
                    peak_busy = max(peak_busy, int(peak))
                    max_ms, max_lock = max(max_ms, int(ms)), max(max_lock, int(lock))
                    if int(refused):
                        refused_minutes.append((int(refused), t, int(peak), int(cap), since_start))
            elif b" mem: rss" in raw:
                m = MEM_RX.search(raw.decode(errors="replace"))
                if m:
                    mem.append(m.groups())
            if b"Listening" in raw:
                m = START_RX.search(raw.decode(errors="replace"))
                if m:
                    starts.append(m.group(1))
                    since_start = 0
    out(f"INFO read {human(size - start)} in {time.monotonic() - t0:.0f} s: {minutes} minutes of slots lines, "
        f"{len(starts)} start(s) ({', '.join('v' + v for v in starts[-6:]) or 'none'})")
    total = sum(r[0] for r in refused_minutes)
    check("OK" if not refused_minutes else "WARN",
          f"phone connections refused (all slots busy): {total} in {len(refused_minutes)} minute(s); "
          f"peak busy {peak_busy}; slowest request {max_ms} ms; longest lock wait {max_lock} ms")
    def after(n):
        return "start not in the part read" if n is None else f"{n} min after a CC start"

    for r, t, peak, cap, n in sorted(refused_minutes, key=lambda x: -x[0])[:8]:
        out(f"     {t}  refused {r:6}  (peak {peak} of {cap}; {after(n)})")
    if refused_minutes:
        near = [r for r in refused_minutes if r[4] is not None and r[4] <= 10]
        out(f"     {len(near)} of the {len(refused_minutes)} minutes ({sum(r[0] for r in near)} refused) are within "
            f"10 min after a CC start; the last at {refused_minutes[-1][1]} ({after(refused_minutes[-1][4])})")
    if mem:
        out("INFO memory (mem: lines, hourly): time  rss MB / after trim  uptime h")
        for t, rss, trim, up in mem[-14:]:
            out(f"     {t}  {rss:>6} / {trim:<6}  {up}")
        # Since the last start: uptime only grows within one run.
        run_ = [mem[-1]]
        for row in reversed(mem[:-1]):
            if float(row[3]) >= float(run_[-1][3]):
                break
            run_.append(row)
        run_.reverse()
        rss = [int(r[1]) for r in run_]
        if len(run_) >= 3:
            xs = [float(r[3]) for r in run_]
            mx, my = sum(xs) / len(xs), sum(rss) / len(rss)
            var = sum((x - mx) ** 2 for x in xs)
            slope = sum((x - mx) * (y - my) for x, y in zip(xs, rss)) / var if var else 0
            out(f"     since the last start ({run_[-1][3]} h): rss {min(rss)} to {max(rss)} MB, "
                f"trend {slope:+.0f} MB/h (least squares over {len(run_)} lines)")


def journal_section():
    section("journal (last 7 days)")
    for unit in (CC_UNIT, MP_UNIT):
        rc, txt = run(["journalctl", "--user", "-u", unit, "--since", "-7d", "--no-pager", "-o", "short-iso"], 30)
        if rc is None or rc != 0:
            check("WARN", f"{unit}: journalctl failed: {txt.strip()[:160]}")
            continue
        lines = txt.splitlines()
        starts = [l for l in lines if "Started" in l]
        fails = [l for l in lines if re.search(r"Main process exited|Failed with result|start-limit|Scheduled restart", l)]
        check("OK" if not fails else "WARN", f"{unit}: {len(starts)} start(s), {len(fails)} failure line(s)")
        for l in (fails or starts)[-6:]:
            out("     " + l[:240])


def data_section(root):
    section("data folder")
    data = os.path.join(root, "data")
    if not os.path.isdir(data):
        check("FAIL", "data/ missing")
        return
    mode = os.stat(data).st_mode & 0o777
    check("OK" if mode & 0o077 == 0 else "WARN", f"data/ mode {oct(mode)} (expected 0700)")
    sizes, total, n, per_top = [], 0, 0, {}
    for dp, _, files in os.walk(data):
        for f in files:
            p = os.path.join(dp, f)
            try:
                s = os.lstat(p).st_size
            except OSError:
                continue
            total += s
            n += 1
            sizes.append((s, os.path.relpath(p, root)))
            top = os.path.relpath(p, data).split(os.sep)[0]
            c = per_top.setdefault(top, [0, 0])
            c[0] += s
            c[1] += 1
    out(f"INFO data/: {n} files, {human(total)}; by top-level entry:")
    for top, (s, k) in sorted(per_top.items(), key=lambda kv: -kv[1][0])[:15]:
        out(f"     {human(s):>10}  {k:7} files  data/{top}")
    out("INFO largest single files:")
    for s, p in sorted(sizes, reverse=True)[:8]:
        out(f"     {human(s):>10}  {p}")
    for sub in ("ghosts", "metrics", "asset-packs", "cloud-saves", "liveries"):
        p = os.path.join(data, sub)
        if os.path.isdir(p):
            out(f"INFO data/{sub}: {describe_path(p)}")
    for name in ("logs", "logs-mp"):
        p = os.path.join(root, name)
        if os.path.isdir(p) and os.listdir(p):
            check("WARN", f"{name}/ holds {describe_path(p)} (request copies: phone ids, private; --save should be off)")


def lists_section(root):
    section("admin lists (counts only)")
    for rel in ("data/blocklist.txt", "data/lb-banned.txt", "data/lb-admins.txt", "data/lb-testers.txt",
                "data/rr3-secret-resets.txt", "data/asset-testers.txt", "data/build-allowlist.txt"):
        p = os.path.join(root, rel)
        if not os.path.exists(p):
            out(f"INFO {rel}: not there")
            continue
        entries = [l for l in open(p, errors="replace") if l.strip() and not l.lstrip().startswith("#")]
        out(f"INFO {rel}: {len(entries)} entr{'y' if len(entries) == 1 else 'ies'}, changed {stamp(os.path.getmtime(p))}")


def caddy_section():
    section("Caddy")
    path = "/etc/caddy/Caddyfile"
    if os.access(path, os.R_OK):
        out(f"INFO {path}: md5 {md5(path)}, changed {stamp(os.path.getmtime(path))}")
    else:
        out(f"INFO {path}: not readable as this user")
    rc, txt = run(["systemctl", "is-active", "caddy"])
    check("OK" if txt.strip() == "active" else "WARN", f"caddy service: {txt.strip()}")


def backups_section():
    section("backups")
    b = os.path.expanduser("~/backups")
    if not os.path.isdir(b):
        check("WARN", "~/backups missing")
        return
    dirs = sorted((os.path.getmtime(os.path.join(b, d)), d) for d in os.listdir(b))
    out(f"INFO ~/backups: {len(dirs)} entries; newest:")
    for t, d in dirs[-5:]:
        out(f"     {stamp(t)}  {d}")


def main():
    global REDACT
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=os.path.dirname(os.path.abspath(__file__)))
    ap.add_argument("--cc-port", type=int)
    ap.add_argument("--log-tail-mb", type=float, default=16)
    ap.add_argument("--scan-mb", type=float, default=3072)
    ap.add_argument("--no-public", action="store_true")
    ap.add_argument("--no-redact", action="store_true")
    ap.add_argument("--box-ip", help="the box's public address, left unmasked (default: mp.args --game-host)")
    ap.add_argument("--timeout", type=float, default=6)
    ap.add_argument("--only", help="comma list of sections (host,units,args,scripts,files,ports,http,tls,mp,logs,"
                                   "scan,journal,data,lists,caddy,backups); default all")
    a = ap.parse_args()
    REDACT = not a.no_redact
    root = os.path.abspath(a.root)
    box_ip = a.box_ip or box_ip_from_args(root)
    if box_ip:
        KEEP_IPS.add(box_ip)
    only = set(a.only.split(",")) if a.only else None

    def want(s):
        return only is None or s in only

    if want("host"):
        host_section(root)
    pids = units_section() if want("units") else {}
    running = processes_section(pids, root) if want("units") else {}
    parsed = arguments_section(root, running) if want("args") or want("files") or want("tls") else {}
    cc_port = a.cc_port
    if cc_port is None:
        try:
            cc_port = int(parsed.get(CC_UNIT, {}).get("--port", 62002))
        except (TypeError, ValueError):
            cc_port = 62002
    if want("scripts"):
        scripts_section(root)
    if want("files"):
        datafiles_section(root, parsed)
    if want("ports"):
        ports_section(cc_port)
    if want("http"):
        http_section(cc_port, a.timeout, not a.no_public, root)
    if want("tls"):
        tls_section(cc_port, parsed, root, a.timeout, not a.no_public)
    if want("mp"):
        mp_section(root)
    if want("logs"):
        logs_section(root, a.log_tail_mb)
    if want("scan"):
        scan_section(root, a.scan_mb)
    if want("journal"):
        journal_section()
    if want("data"):
        data_section(root)
    if want("lists"):
        lists_section(root)
    if want("caddy"):
        caddy_section()
    if want("backups"):
        backups_section()
    section("summary")
    out(f"{results['OK']} OK, {results['WARN']} WARN, {results['FAIL']} FAIL")
    return 1 if results["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main())
