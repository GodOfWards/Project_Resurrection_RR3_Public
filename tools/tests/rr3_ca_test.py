#!/usr/bin/env python3
"""Checks tools/rr3_ca.py in a temporary folder (no game files, no network):
- `ca` makes an encrypted CA key and a CA certificate, and refuses to
  overwrite them;
- `server` needs the right passphrase and makes a server key, certificate
  and chain for servers.example.org; `check` passes, and fails for another
  host name or another CA;
- a real TLS handshake on 127.0.0.1 with Python's ssl module, server side
  as CC will do it: a client that trusts only our CA connects to
  servers.example.org; it fails for another name, with another CA, and a
  client with only the system CAs refuses our certificate;
- the default server lifetime is 397 days;
- `bundle` writes the APK's CA file (main + backup CA) and refuses a
  server certificate or two CAs with the same name; a client trusting the
  bundle connects to a server signed by the backup CA.

Usage: python3 tools/tests/rr3_ca_test.py   (needs the cryptography package)
"""
import datetime
import os
import re
import socket
import ssl
import subprocess
import sys
import tempfile
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "..", "rr3_ca.py")
HOST = "servers.example.org"
PASS = "correct horse battery"


def run(*args, env_pass=PASS):
    env = dict(os.environ, PRR_CA_TEST_PASS=env_pass)
    return subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True, env=env)


def ok(cond, what):
    if not cond:
        print("FAIL:", what)
        sys.exit(1)
    print("ok:", what)


def handshake(chain, key, cafile, name):
    """Serve one TLS connection with chain/key; connect trusting cafile
    (None = system CAs) for name. Returns None or the client's error."""
    srv_ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    srv_ctx.load_cert_chain(chain, key)
    ls = socket.socket()
    ls.bind(("127.0.0.1", 0))
    ls.listen(1)
    port = ls.getsockname()[1]

    def serve():
        c, _ = ls.accept()
        try:
            with srv_ctx.wrap_socket(c, server_side=True) as s:
                s.sendall(b"hello")
        except (ssl.SSLError, OSError):
            pass
    t = threading.Thread(target=serve, daemon=True)
    t.start()
    cli = ssl.create_default_context(cafile=cafile) if cafile else ssl.create_default_context()
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=5) as raw:
            with cli.wrap_socket(raw, server_hostname=name) as s:
                return None if s.recv(5) == b"hello" else "no data"
    except (ssl.SSLError, ssl.CertificateError, OSError) as e:
        return str(e)
    finally:
        t.join(5)
        ls.close()


def main():
    with tempfile.TemporaryDirectory() as tmp:
        ca, srv = os.path.join(tmp, "ca"), os.path.join(tmp, "srv")
        r = run("ca", ca, "--passphrase-env", "PRR_CA_TEST_PASS")
        ok(r.returncode == 0, "ca: made " + r.stdout.splitlines()[0] if r.stdout else r.stderr)
        with open(os.path.join(ca, "prr-ca.key"), "rb") as f:
            ok(b"ENCRYPTED" in f.read(), "ca: key is encrypted")
        if os.name == "posix":
            ok(os.stat(os.path.join(ca, "prr-ca.key")).st_mode & 0o077 == 0, "ca: key is private (0600)")
        r = run("ca", ca, "--passphrase-env", "PRR_CA_TEST_PASS")
        ok(r.returncode != 0 and "refusing" in r.stderr, "ca: refuses to overwrite")

        r = run("server", ca, srv, "--passphrase-env", "PRR_CA_TEST_PASS", env_pass="wrong passphrase!")
        ok(r.returncode != 0 and "wrong CA passphrase" in r.stderr, "server: wrong passphrase refused")
        r = run("server", ca, srv, "--passphrase-env", "PRR_CA_TEST_PASS")
        ok(r.returncode == 0 and f"names       {HOST}" in r.stdout, "server: made for " + HOST)
        r = run("server", ca, srv, "--passphrase-env", "PRR_CA_TEST_PASS")
        ok(r.returncode != 0 and "refusing" in r.stderr, "server: refuses to overwrite")

        cap, chain = os.path.join(ca, "prr-ca.pem"), os.path.join(srv, "server-chain.pem")
        cert, key = os.path.join(srv, "server.pem"), os.path.join(srv, "server.key")
        r = run("check", cap, cert)
        ok(r.returncode == 0 and r.stdout.startswith("ok:"), "check: good pair")
        r = run("check", cap, cert, "--host", "example.org")
        ok(r.returncode == 1 and "example.org is not among" in r.stdout, "check: other host fails")
        r = run("check", cap, cap)
        ok(r.returncode == 1 and "is a CA" in r.stdout, "check: CA as server certificate fails")
        r = run("show", chain)
        ok(r.returncode == 0 and "[1]" in r.stdout and "key pin     sha256/" in r.stdout,
           "show: chain has server + CA, with pin")

        other = os.path.join(tmp, "other")
        run("ca", other, "--no-passphrase")
        r = run("check", os.path.join(other, "prr-ca.pem"), cert)
        # same CA name, other key: the signature check is what catches it
        ok(r.returncode == 1 and "signature does not verify" in r.stdout, "check: other CA (same name) fails")

        r = run("show", cert)
        m = re.search(r"valid\s+(\d{4}-\d\d-\d\d) \S+ to (\d{4}-\d\d-\d\d)", r.stdout)
        days = (datetime.date.fromisoformat(m.group(2)) - datetime.date.fromisoformat(m.group(1))).days
        ok(396 <= days <= 398, f"server: default lifetime {days} days")

        backup, bsrv = os.path.join(tmp, "backup"), os.path.join(tmp, "bsrv")
        r = run("ca", backup, "--name", "Project Resurrection CA 2", "--no-passphrase")
        ok(r.returncode == 0, "ca: backup CA with its own name")
        bundle = os.path.join(tmp, "keep_arcore.xml")
        r = run("bundle", os.path.join(tmp, "x1"), cap, os.path.join(other, "prr-ca.pem"))
        ok(r.returncode != 0 and "same name or key" in r.stderr, "bundle: two CAs with one name refused")
        r = run("bundle", os.path.join(tmp, "x2"), cap, cert)
        ok(r.returncode != 0 and "not a CA" in r.stderr, "bundle: server certificate refused")
        r = run("bundle", bundle, cap, os.path.join(backup, "prr-ca.pem"))
        ok(r.returncode == 0 and "2 CA certificate(s)" in r.stdout, "bundle: main + backup written")
        r = run("server", backup, bsrv)
        ok(r.returncode == 0, "server: signed by the backup CA")
        bchain, bkey = os.path.join(bsrv, "server-chain.pem"), os.path.join(bsrv, "server.key")
        ok(handshake(bchain, bkey, bundle, HOST) is None, "tls: bundle trusts a server from the backup CA")
        ok(handshake(chain, key, bundle, HOST) is None, "tls: bundle trusts a server from the main CA")

        ok(handshake(chain, key, cap, HOST) is None, "tls: our CA, servers.example.org connects")
        e = handshake(chain, key, cap, "example.org")
        ok(e is not None, f"tls: other name refused ({e[:60] if e else ''})")
        e = handshake(chain, key, os.path.join(other, "prr-ca.pem"), HOST)
        ok(e is not None, f"tls: other CA refused ({e[:60] if e else ''})")
        e = handshake(chain, key, None, HOST)
        ok(e is not None, f"tls: system CAs refuse our certificate ({e[:60] if e else ''})")
    print("all ok")


if __name__ == "__main__":
    main()
