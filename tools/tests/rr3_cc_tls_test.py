#!/usr/bin/env python3
"""Checks https next to plain http on one port in tools/rr3_cc_server.py
v6.62 --tls-cert/--tls-key (issue #1015, analysis/cc-https.md section 3),
on 127.0.0.1 with a throwaway CA and server certificate made here with the
cryptography package (no game, no rr3_ca.py):
- an https client trusting only that CA (server name servers.example.org)
  gets /time with X-Request-Start; TLS 1.2 minimum, a 1.2-only client works;
- bytes that are neither TLS nor http get 400 (no traceback);
- a plain http client on the same port still gets /time;
- a client that connects and sends nothing, and one that stops in the
  middle of its handshake, block nobody (the peek and the handshake run in
  the connection's own thread); the silent one is closed after
  TLS_PEEK_S, and both give back their slot (release());
- a bad handshake (wrong CA on the client) is logged and closed, and the
  server keeps answering;
- 10695 (ghost slot), 10660 (cloud-save slot) and 47 (save list) answer
  https://servers.example.org:62002/... over TLS and http:// for a plain
  request (--ghost-url http://servers.example.org:62002, as on the box);
- an answer larger than the 64 KB pieces (ASSET_PIECE_S writes) goes
  through TLS whole;
- the reload: a new certificate written over the files is used for new
  connections without a restart; a broken pair keeps the old one;
- the end date is read; under 30 days gives the warning;
- the request log marks TLS requests " tls";
- main() refuses a lone --tls-cert and files that don't load.
It does not show that a phone accepts the certificate; only b62 in game does.

Usage: python3 tools/tests/rr3_cc_tls_test.py
"""
import contextlib
import datetime
import hashlib
import http.client
import io
import os
import socket
import ssl
import struct
import subprocess
import sys
import tempfile
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import rr3_cc_blob as blob  # noqa: E402
import rr3_cc_server as server  # noqa: E402
server.SAVE_DAT_KEY = bytes(range(1, 64)) + b"\0"   # #1346: a made-up key (EA's is read from the lib)

from cryptography import x509  # noqa: E402
from cryptography.hazmat.primitives import hashes, serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import ec  # noqa: E402
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID  # noqa: E402

HOST = "servers.example.org"
GHOST_URL = f"http://{HOST}:62002"
NOW = datetime.datetime.now(datetime.timezone.utc)


def name(cn):
    return x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, cn)])


def make_ca(cn):
    key = ec.generate_private_key(ec.SECP256R1())
    cert = (x509.CertificateBuilder().subject_name(name(cn)).issuer_name(name(cn))
            .public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(NOW - datetime.timedelta(days=1)).not_valid_after(NOW + datetime.timedelta(days=3650))
            .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
            .add_extension(x509.KeyUsage(digital_signature=False, content_commitment=False, key_encipherment=False,
                                         data_encipherment=False, key_agreement=False, key_cert_sign=True,
                                         crl_sign=True, encipher_only=False, decipher_only=False), critical=True)
            .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), critical=False)
            .sign(key, hashes.SHA256()))
    return key, cert


def make_server(ca_key, ca_cert, days, folder):
    """server-chain.pem (server + CA) and server.key (EC P-256), as rr3_ca.py makes them."""
    key = ec.generate_private_key(ec.SECP256R1())
    cert = (x509.CertificateBuilder().subject_name(name(HOST)).issuer_name(ca_cert.subject)
            .public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(NOW - datetime.timedelta(days=1)).not_valid_after(NOW + datetime.timedelta(days=days))
            .add_extension(x509.SubjectAlternativeName([x509.DNSName(HOST)]), critical=False)
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
            .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
            .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()), critical=False)
            .sign(ca_key, hashes.SHA256()))
    chain, keyfile = os.path.join(folder, "server-chain.pem"), os.path.join(folder, "server.key")
    tmp = chain + ".tmp"
    with open(tmp, "wb") as f:
        f.write(cert.public_bytes(serialization.Encoding.PEM) + ca_cert.public_bytes(serialization.Encoding.PEM))
    ktmp = keyfile + ".tmp"
    with open(ktmp, "wb") as f:
        f.write(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                  serialization.NoEncryption()))
    os.replace(ktmp, keyfile)
    os.replace(tmp, chain)
    return chain, keyfile, cert


# ---- made-up sync requests (as in rr3_cc_cloudsave_test.py)
def request(android_id, *subs, synergy="1234567890123"):
    h = blob.u32(34, 37, 7469, 0) + blob.string("com.ea.games.r3_row")
    h += b"".join(blob.string(s) for s in ("02:00:00:00:00:00", android_id,
                                           "11111111-2222-3333-4444-555555555555",
                                           synergy, "Android", "Phone", "14"))
    h += blob.u32(0, 5) + b"".join(blob.u32(i) + blob.string("") * 4 for i in (0, 12, 6, 3, 13))
    h += blob.u32(0xFFFFFFFF)
    body = b"".join(blob.u32(t, 0, 0, len(p)) + p for t, p in subs)
    return blob.wrap(blob.wrap(h + body, 1), 2)


def payloads(reply):
    plain_, _ = blob.unwrap(reply)
    i, res = 28, []
    while i < len(plain_):
        n = struct.unpack_from("<I", plain_, i)[0]
        res.append(plain_[i + 4:i + 4 + n])
        i += 4 + n
    return res


def slot(p):
    status = struct.unpack_from("<I", p)[0]
    k, i = server.read_string(p, 4)
    url, _ = server.read_string(p, i)
    return status, k, url


def dat(n, seed):
    """An encrypted character.2.dat the game would accept (save_check passes)."""
    body = b"".join(hashlib.sha256(seed + i.to_bytes(4, "little")).digest() for i in range(n // 32 + 1))
    dec = bytearray(struct.pack(">III", server.SAVE_DAT_MAGIC, server.SAVE_DAT_VERSION, n) + body[12:n - 1])
    x = 0
    for b in dec:
        x ^= b
    dec.append(x)
    k = server.SAVE_DAT_KEY
    return bytes(b ^ k[i % len(k)] for i, b in enumerate(dec))


def bundle(n, seed):
    files = [("character.2.dat", dat(n, seed)), ("player_profile.2.dat", b"p" * 40 + seed),
             ("nrc.bin.2.dat", b"n" * 20)]
    plain_ = blob.u32(2, len(files)) + b"".join(blob.string(nm) + blob.u32(len(b)) + b for nm, b in files)
    return blob.wrap(plain_, 1)


# ---- the throwaway CA and the first server certificate
d = tempfile.mkdtemp()
tls_dir = os.path.join(d, "tls")
os.mkdir(tls_dir)
ca_key, ca_cert = make_ca("PRR test CA")
ca_pem = os.path.join(d, "prr-ca.pem")
with open(ca_pem, "wb") as f:
    f.write(ca_cert.public_bytes(serialization.Encoding.PEM))
chain, keyfile, cert1 = make_server(ca_key, ca_cert, 397, tls_dir)

# ---- main(): a lone --tls-cert and a pair that doesn't load stop CC before it listens
script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rr3_cc_server.py")
for extra, want in ((["--tls-cert", chain], "go together"),
                    (["--tls-cert", keyfile, "--tls-key", keyfile], "can't load them")):
    p = subprocess.run([sys.executable, script, "--port", "0", *extra], capture_output=True, text=True, timeout=60)
    assert p.returncode != 0 and want in p.stderr, (extra, p.returncode, p.stderr[-500:])

# ---- the server: CappedHTTPServer (slots, release()) with ghosts and cloud saves
logs = []
log_lock = threading.Lock()


def log(*args, **kw):
    with log_lock:
        logs.append(" ".join(str(a) for a in args))


certs = server.TlsCerts(chain, keyfile, reload_s=3600, log=log)
certs.load()
assert any("valid until" in m and HOST in m for m in logs), logs
assert not any("WARNING" in m for m in logs), logs          # 397 days: no warning
server.TLS[0] = certs

key = server.load_server_key(os.path.join(d, "server.key"))
times = server.Times(os.path.join(d, "times.json"), None, "PRR", False, server_key=key,
                     members_path=os.path.join(d, "members.json"))
ghosts = server.Ghosts(os.path.join(d, "ghosts"), GHOST_URL)
saves = server.CloudSaves(os.path.join(d, "saves"), GHOST_URL)
handler = server.make_handler(None, 503, times, ghosts, saves=saves)
srv = server.CappedHTTPServer(("127.0.0.1", 0), handler, max_connections=8, local_connections=0)
threading.Thread(target=srv.serve_forever, daemon=True).start()
port = srv.server_address[1]

out = io.StringIO()     # the handler's print() lines (the request log)


def client_ctx(cafile=ca_pem):
    c = ssl.create_default_context(cafile=cafile)
    return c


def https(method, path, body=None, timeout=10, ctx=None):
    c = http.client.HTTPSConnection("127.0.0.1", port, timeout=timeout, context=ctx or client_ctx())
    # connect to 127.0.0.1, check the name servers.example.org (as the phone does through DNS)
    c._create_connection = lambda addr, t, src: socket.create_connection(("127.0.0.1", port), t)
    c.host = HOST
    c.request(method, path, body, {"Host": f"{HOST}:62002"})
    r = c.getresponse()
    data = r.read()
    c.close()
    return r.status, r.getheader("X-Request-Start"), data


def plain(method, path, body=None, timeout=10):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    c.request(method, path, body, {"Host": f"{HOST}:62002"})
    r = c.getresponse()
    data = r.read()
    c.close()
    return r.status, r.getheader("X-Request-Start"), data


def peer_cert():
    raw = socket.create_connection(("127.0.0.1", port), 10)
    with client_ctx().wrap_socket(raw, server_hostname=HOST) as s:
        return x509.load_der_x509_certificate(s.getpeercert(binary_form=True))


def wait_slots_free(timeout=20):
    t = time.monotonic() + timeout
    while time.monotonic() < t:
        if srv.busy[False] == 0 and not srv.ip_open:
            return
        time.sleep(0.05)
    raise AssertionError(f"slots not given back: busy {srv.busy}, per IP {srv.ip_open}")


with contextlib.redirect_stdout(out):
    # /time over https and plain on the same port
    before = time.time()
    st, stamp, body = https("GET", "/time")
    assert st == 200 and body == b"" and stamp and before - 1 <= float(stamp) <= time.time() + 1, (st, stamp)
    st, stamp, body = https("POST", "/time", b"")
    assert st == 200 and stamp, (st, stamp)
    st, stamp, body = plain("GET", "/time")
    assert st == 200 and stamp, (st, stamp)
    assert peer_cert().serial_number == cert1.serial_number

    # TLS 1.2 minimum (1.1 can't be offered by this OpenSSL to test a refusal); a 1.2-only client works
    assert certs.context().minimum_version == ssl.TLSVersion.TLSv1_2
    v12 = client_ctx()
    v12.maximum_version = ssl.TLSVersion.TLSv1_2
    assert https("GET", "/time", ctx=v12)[0] == 200
    with client_ctx().wrap_socket(socket.create_connection(("127.0.0.1", port), 10), server_hostname=HOST) as s:
        assert s.version() in ("TLSv1.2", "TLSv1.3"), s.version()
    # garbage that is neither TLS nor http gets 400 and no traceback (v6.62 end_headers fix)
    with socket.create_connection(("127.0.0.1", port), 10) as g:
        g.sendall(b"\x15\x03\x03\x00\x02\x02F\r\n\r\n")
        assert g.recv(64).startswith(b"HTTP/1.1 400"), "no 400"
    wait_slots_free()

    # a client trusting another CA: its handshake fails (logged, closed); the server goes on
    other_key, other_ca = make_ca("not ours")
    other_pem = os.path.join(d, "other-ca.pem")
    with open(other_pem, "wb") as f:
        f.write(other_ca.public_bytes(serialization.Encoding.PEM))
    try:
        https("GET", "/time", ctx=client_ctx(other_pem))
        raise AssertionError("a client trusting another CA got through")
    except ssl.SSLCertVerificationError:
        pass
    assert https("GET", "/time")[0] == 200
    wait_slots_free()
    assert certs.failed >= 1 and any("handshake from 127.0.0.1 failed: 1 so far" in m for m in logs), logs

    # a silent client and a half handshake block nobody; both give back their slot
    server_peek = server.TLS_PEEK_S
    server.TLS_PEEK_S = 2                       # read at accept time: shorter for the test
    silent = socket.create_connection(("127.0.0.1", port), 10)
    half = socket.create_connection(("127.0.0.1", port), 10)
    half.sendall(b"\x16\x03\x01")               # the start of a ClientHello, then nothing
    time.sleep(0.2)
    t0 = time.monotonic()
    assert https("GET", "/time")[0] == 200 and plain("GET", "/time")[0] == 200
    assert time.monotonic() - t0 < 2, "a silent client blocked the others"
    silent.settimeout(10)
    t0 = time.monotonic()
    assert silent.recv(1) == b""                # closed by the server after TLS_PEEK_S
    assert 1 <= time.monotonic() - t0 < 6, time.monotonic() - t0
    silent.close()
    half.settimeout(server.TLS_HANDSHAKE_S + 5)
    try:
        assert half.recv(1) == b""              # handshake not finished in TLS_HANDSHAKE_S: closed
    except ConnectionResetError:
        pass
    half.close()
    wait_slots_free()
    assert certs.silent == 1, certs.silent
    assert any("sent nothing in 2 s, closed: 1 so far" in m for m in logs), logs
    server.TLS_PEEK_S = server_peek

    # keep-alive over TLS: two requests on one connection
    c = http.client.HTTPSConnection("127.0.0.1", port, timeout=10, context=client_ctx())
    c._create_connection = lambda addr, t, src: socket.create_connection(("127.0.0.1", port), t)
    c.host = HOST
    for _ in range(2):
        c.request("GET", "/time")
        r = c.getresponse()
        r.read()
        assert r.status == 200
    c.close()

    # ghost and cloud-save URLs: https over TLS, http for plain
    A = "aaaaaaaaaaaaaaaa"
    G_ASK = (10695, blob.string("RR3 Time Trial Ghost"))
    S_ASK = (10660, blob.u32(0) + blob.string("Save") + blob.string("desc"))
    for send, scheme in ((https, "https"), (plain, "http")):
        st, _, reply = send("POST", "/CC_Sync.php", request(A, G_ASK, S_ASK))
        assert st == 200, st
        g, s = payloads(reply)
        _, gk, gu = slot(g)
        _, sk, su = slot(s)
        assert gu == f"{scheme}://{HOST}:62002/ghost/{gk}", gu
        assert su == f"{scheme}://{HOST}:62002/save/{sk}", su
    # the upload and its list row over TLS (PUT /save/<key>, then 47's GET URL)
    st, _, reply = https("POST", "/CC_Sync.php", request(A, S_ASK))
    _, sk, su = slot(payloads(reply)[0])
    save = bundle(200_000, b"tls")              # > WRITE_CHUNK pieces when it comes back
    assert https("PUT", "/save/" + sk, save)[0] == 200
    member = times.members[server.private_player_key(key, "a", A)]
    assert server.url_base(GHOST_URL, "x", True) == f"https://{HOST}:62002"
    assert server.url_base(None, "1.2.3.4:62002", True) == "https://1.2.3.4:62002"
    assert server.url_base(None, "1.2.3.4:62002") == "http://1.2.3.4:62002"
    assert server.url_base("https://lb.example.org/", "x") == "https://lb.example.org"
    with open(os.path.join(d, "restore.txt"), "w") as f:
        f.write(f"{member}\n")
    saves.restore = server.MemberFile(os.path.join(d, "restore.txt"))
    for tls, scheme in ((True, "https"), (False, "http")):
        r, info = saves.list_reply(member, f"{HOST}:62002", None, tls)
        assert f"{scheme}://{HOST}:62002/save/".encode() in r, (tls, r[:120], info)
    # a big answer through TLS: GET /save/<restore key> sends > 64 KB in pieces
    rkey = list(saves.restores)[-1]
    st, _, got = https("GET", "/save/" + rkey)
    assert st == 200 and got == save, (st, len(got))
    wait_slots_free()

    # the reload: a new pair written over the files is used for new connections
    assert certs.check() is False               # unchanged files: nothing to do
    chain, keyfile, cert2 = make_server(ca_key, ca_cert, 20, tls_dir)     # 20 days: the warning
    n = len(logs)
    assert certs.check() is True
    assert any("certificate reloaded" in m for m in logs[n:]), logs[n:]
    assert any("WARNING" in m and "ends in 20 days" in m for m in logs[n:]), logs[n:]
    assert peer_cert().serial_number == cert2.serial_number
    assert https("GET", "/time")[0] == 200
    # a broken pair (key of another certificate) keeps the old certificate
    with open(keyfile + ".tmp", "wb") as f:
        f.write(ec.generate_private_key(ec.SECP256R1()).private_bytes(
            serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    os.replace(keyfile + ".tmp", keyfile)
    n = len(logs)
    assert certs.check() is False
    assert any("reload" in m and "failed, keeping the old certificate" in m for m in logs[n:]), logs[n:]
    assert certs.check() is False and len([m for m in logs[n:] if "failed" in m]) == 1     # not every check
    assert peer_cert().serial_number == cert2.serial_number
    # the reload thread: --tls-reload-s picks up a new pair by itself
    chain, keyfile, cert3 = make_server(ca_key, ca_cert, 397, tls_dir)
    certs.reload_s = 0.2
    certs.start()
    t = time.monotonic() + 10
    while time.monotonic() < t and peer_cert().serial_number != cert3.serial_number:
        time.sleep(0.1)
    assert peer_cert().serial_number == cert3.serial_number
    end, cn = server.cert_end(chain)
    assert cn == HOST and abs((end - (NOW + datetime.timedelta(days=397))).total_seconds()) < 5, (end, cn)

srv.shutdown()

# the request log: TLS requests carry " tls", plain ones don't
lines = [ln for ln in out.getvalue().splitlines() if "/time ->" in ln or "/CC_Sync.php" in ln]
assert any(" tls GET /time ->" in ln for ln in lines), lines
assert any(" tls POST /CC_Sync.php" in ln for ln in lines), lines
assert any(" GET /time ->" in ln and " tls " not in ln for ln in lines), lines
assert any("POST /CC_Sync.php" in ln and " tls " not in ln for ln in lines), lines

# without TLS (TLS[0] None) nothing peeks: a plain server as before
server.TLS[0] = None
srv2 = server.CappedHTTPServer(("127.0.0.1", 0), handler, max_connections=4)
threading.Thread(target=srv2.serve_forever, daemon=True).start()
c = http.client.HTTPConnection("127.0.0.1", srv2.server_address[1], timeout=5)
with contextlib.redirect_stdout(io.StringIO()):
    c.request("GET", "/time")
    assert c.getresponse().status == 200
srv2.shutdown()
print("rr3_cc_tls_test: all checks passed")
