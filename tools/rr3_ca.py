#!/usr/bin/env python3
"""Our own certificate authority (CA) for https between the game and CC.

Part of Project Resurrection's work on Real Racing 3. Not affiliated with,
endorsed or supported by Electronic Arts.

Plan: analysis/cc-https.md, issue #1015 (Tom, 2026-11-25: our own CA, no
Let's Encrypt). The APK trusts only this CA for servers.example.org (its
certificate goes into res/raw/keep_arcore.xml, rr3_cleartext.py v2), and CC
serves a server certificate signed by it on port 62002.

Run it offline, on a PC. The CA key never goes on the box or in the repo:
whoever has it can stand in for our server on every installed build.

  ca DIR            make the CA: DIR/prr-ca.key (encrypted with a
                    passphrase) and DIR/prr-ca.pem (the certificate that
                    goes into the APK). Refuses to overwrite.
  server CADIR OUT  make a server key and certificate signed by the CA:
                    OUT/server.key (not encrypted: CC reads it),
                    OUT/server.pem and OUT/server-chain.pem (server + CA,
                    what CC loads). Refuses to overwrite.
  bundle OUT CA...  write the file that goes into the APK
                    (res/raw/keep_arcore.xml): the CA certificates,
                    main first then backup, as PEM. Each must be a CA,
                    with its own name and key.
  show FILE         a certificate's subject, issuer, dates, names,
                    SHA-256 fingerprint and SHA-256 key pin.
  check CA CERT     CERT is signed by CA, valid now, for --host, and a
                    server certificate; CA is a CA. Exit 1 if not.

Options:
  --host NAME       server name (default servers.example.org)
  --days N          lifetime: CA default 3650 (10 years), server 397
                    (13 months). Android doesn't check whether one of our
                    certificates was withdrawn, so a stolen server key
                    works until its certificate ends: keep it short.
  --name NAME       CA name (default "Project Resurrection CA"); a backup
                    CA needs another one, e.g. "Project Resurrection CA 2"

  --passphrase-env VAR  read the CA passphrase from environment variable
                    VAR instead of asking (for tests and scripts)
  --no-passphrase   CA key not encrypted (tests only)

Keys are EC P-256, signatures ECDSA with SHA-256 (Android 5 and later).
Needs the cryptography package (pip install cryptography), like
rr3_attest.py.

Usage:
  rr3_ca.py ca DIR [--name NAME] [--days 3650] [--passphrase-env VAR | --no-passphrase]
  rr3_ca.py server CADIR OUT [--host servers.example.org] [--days 397]
                     [--passphrase-env VAR]
  rr3_ca.py bundle OUT CA.pem [BACKUP-CA.pem ...]
  rr3_ca.py show FILE
  rr3_ca.py check CA CERT [--host servers.example.org]
"""
import argparse
import base64
import datetime
import getpass
import os
import sys

try:
    from cryptography import x509
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID
except ImportError:
    sys.exit("rr3_ca.py needs the cryptography package: pip install cryptography")

VERSION = "1"
HOST = "servers.example.org"
CA_DAYS = 3650
SERVER_DAYS = 397                       # 13 months: a leaked server key is trusted until it ends
CA_NAME = "Project Resurrection CA"
ORG = "Project Resurrection"
CA_KEY, CA_CERT = "prr-ca.key", "prr-ca.pem"
SRV_KEY, SRV_CERT, SRV_CHAIN = "server.key", "server.pem", "server-chain.pem"
BACKDATE = datetime.timedelta(hours=1)      # a phone's clock a little behind still accepts it


def now():
    return datetime.datetime.now(datetime.timezone.utc)


def write_new(path, data, private=False):
    """Write a file that must not exist yet; private files get mode 0600."""
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    fd = os.open(path, flags, 0o600 if private else 0o644)
    with os.fdopen(fd, "wb") as f:
        f.write(data)


def passphrase(args, confirm):
    if args.passphrase_env:
        p = os.environ.get(args.passphrase_env)
        if not p:
            sys.exit(f"environment variable {args.passphrase_env} is empty or not set")
        return p.encode()
    p = getpass.getpass("CA passphrase: ")
    if confirm and getpass.getpass("again: ") != p:
        sys.exit("passphrases differ")
    if len(p) < 12:
        sys.exit("use a passphrase of at least 12 characters")
    return p.encode()


def name(cn):
    return x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, cn),
                      x509.NameAttribute(NameOID.ORGANIZATION_NAME, ORG)])


def make_ca(args):
    os.makedirs(args.dir, exist_ok=True)
    kp, cp = os.path.join(args.dir, CA_KEY), os.path.join(args.dir, CA_CERT)
    for p in (kp, cp):
        if os.path.exists(p):
            sys.exit(f"{p} exists: a new CA means a new APK for everyone; refusing")
    enc = serialization.NoEncryption() if args.no_passphrase else \
        serialization.BestAvailableEncryption(passphrase(args, confirm=True))
    key = ec.generate_private_key(ec.SECP256R1())
    t = now()
    cert = (x509.CertificateBuilder()
            .subject_name(name(args.name)).issuer_name(name(args.name))
            .public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(t - BACKDATE)
            .not_valid_after(t + datetime.timedelta(days=args.days or CA_DAYS))
            .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
            .add_extension(x509.KeyUsage(digital_signature=False, content_commitment=False,
                                         key_encipherment=False, data_encipherment=False,
                                         key_agreement=False, key_cert_sign=True, crl_sign=True,
                                         encipher_only=False, decipher_only=False), critical=True)
            .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), critical=False)
            .sign(key, hashes.SHA256()))
    write_new(kp, key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, enc),
              private=True)
    write_new(cp, cert.public_bytes(serialization.Encoding.PEM))
    print(f"{kp} (keep offline{', not encrypted' if args.no_passphrase else ''})")
    print(f"{cp} (goes into the APK)")
    describe(cert)


def load_ca(cadir, args):
    with open(os.path.join(cadir, CA_CERT), "rb") as f:
        cert = x509.load_pem_x509_certificate(f.read())
    with open(os.path.join(cadir, CA_KEY), "rb") as f:
        data = f.read()
    pw = None if b"ENCRYPTED" not in data else passphrase(args, confirm=False)
    try:
        key = serialization.load_pem_private_key(data, pw)
    except ValueError:
        sys.exit("wrong CA passphrase")
    if cert.public_key().public_numbers() != key.public_key().public_numbers():
        sys.exit("prr-ca.key does not belong to prr-ca.pem")
    return cert, key


def make_server(args):
    ca, ca_key = load_ca(args.cadir, args)
    os.makedirs(args.out, exist_ok=True)
    paths = [os.path.join(args.out, n) for n in (SRV_KEY, SRV_CERT, SRV_CHAIN)]
    for p in paths:
        if os.path.exists(p):
            sys.exit(f"{p} exists; refusing (move the old files away first)")
    days = args.days or SERVER_DAYS
    t = now()
    end = min(t + datetime.timedelta(days=days), ca.not_valid_after_utc)
    key = ec.generate_private_key(ec.SECP256R1())
    cert = (x509.CertificateBuilder()
            .subject_name(name(args.host)).issuer_name(ca.subject)
            .public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(t - BACKDATE).not_valid_after(end)
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
            .add_extension(x509.KeyUsage(digital_signature=True, content_commitment=False,
                                         key_encipherment=False, data_encipherment=False,
                                         key_agreement=False, key_cert_sign=False, crl_sign=False,
                                         encipher_only=False, decipher_only=False), critical=True)
            .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
            .add_extension(x509.SubjectAlternativeName([x509.DNSName(args.host)]), critical=False)
            .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), critical=False)
            .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(ca.public_key()),
                           critical=False)
            .sign(ca_key, hashes.SHA256()))
    pem = cert.public_bytes(serialization.Encoding.PEM)
    write_new(paths[0], key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                          serialization.NoEncryption()), private=True)
    write_new(paths[1], pem)
    write_new(paths[2], pem + ca.public_bytes(serialization.Encoding.PEM))
    for p in paths:
        print(p)
    if end < t + datetime.timedelta(days=days):
        print(f"note: cut to the CA's end, {end:%Y-%m-%d}")
    describe(cert)


def spki_pin(cert):
    spki = cert.public_key().public_bytes(serialization.Encoding.DER,
                                          serialization.PublicFormat.SubjectPublicKeyInfo)
    h = hashes.Hash(hashes.SHA256())
    h.update(spki)
    return base64.b64encode(h.finalize()).decode()


def names(cert):
    try:
        return cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value \
            .get_values_for_type(x509.DNSName)
    except x509.ExtensionNotFound:
        return []


def is_ca(cert):
    try:
        return cert.extensions.get_extension_for_class(x509.BasicConstraints).value.ca
    except x509.ExtensionNotFound:
        return False


def describe(cert):
    print(f"  subject     {cert.subject.rfc4514_string()}")
    print(f"  issuer      {cert.issuer.rfc4514_string()}")
    print(f"  valid       {cert.not_valid_before_utc:%Y-%m-%d %H:%M} to "
          f"{cert.not_valid_after_utc:%Y-%m-%d %H:%M} UTC")
    print(f"  CA          {'yes' if is_ca(cert) else 'no'}")
    n = names(cert)
    if n:
        print(f"  names       {', '.join(n)}")
    print(f"  sha256      {cert.fingerprint(hashes.SHA256()).hex()}")
    print(f"  key pin     sha256/{spki_pin(cert)}")


def load_certs(path):
    with open(path, "rb") as f:
        data = f.read()
    if b"-----BEGIN" in data:
        return x509.load_pem_x509_certificates(data)
    return [x509.load_der_x509_certificate(data)]


def bundle(args):
    """The APK's CA file: every CA certificate, PEM, in the order given."""
    if os.path.exists(args.out):
        sys.exit(f"{args.out} exists; refusing")
    certs, seen_names, seen_keys = [], set(), set()
    for path in args.cas:
        c = load_certs(path)
        if len(c) != 1:
            sys.exit(f"{path}: expected one certificate, found {len(c)}")
        c = c[0]
        if not is_ca(c):
            sys.exit(f"{path}: not a CA certificate")
        key = c.public_key().public_bytes(serialization.Encoding.DER,
                                          serialization.PublicFormat.SubjectPublicKeyInfo)
        if c.subject in seen_names or key in seen_keys:
            sys.exit(f"{path}: same name or key as an earlier CA; a backup CA needs its own (--name)")
        seen_names.add(c.subject)
        seen_keys.add(key)
        certs.append(c)
    write_new(args.out, b"".join(c.public_bytes(serialization.Encoding.PEM) for c in certs))
    print(f"{args.out}: {len(certs)} CA certificate(s), for res/raw/keep_arcore.xml")
    for c in certs:
        describe(c)


def show(args):
    for i, c in enumerate(load_certs(args.file)):
        print(f"{args.file} [{i}]")
        describe(c)


def check_pair(ca, cert, host, when=None):
    """Problems with cert as a server certificate of ca for host (empty = good)."""
    t = when or now()
    bad = []
    if not is_ca(ca):
        bad.append("CA certificate is not a CA")
    if cert.issuer != ca.subject:
        bad.append("not issued by this CA (issuer differs)")
    else:
        try:
            cert.verify_directly_issued_by(ca)
        except (ValueError, TypeError, InvalidSignature) as e:
            bad.append(f"signature does not verify with the CA ({e or 'bad signature'})")
    for c, what in ((ca, "CA"), (cert, "certificate")):
        if not c.not_valid_before_utc <= t <= c.not_valid_after_utc:
            bad.append(f"{what} not valid now ({c.not_valid_before_utc:%Y-%m-%d} "
                       f"to {c.not_valid_after_utc:%Y-%m-%d})")
    if is_ca(cert):
        bad.append("certificate is a CA, not a server certificate")
    if host not in names(cert):
        bad.append(f"{host} is not among its names {names(cert)}")
    try:
        eku = cert.extensions.get_extension_for_class(x509.ExtendedKeyUsage).value
        if ExtendedKeyUsageOID.SERVER_AUTH not in eku:
            bad.append("not marked for server use (extended key usage)")
    except x509.ExtensionNotFound:
        pass
    return bad


def check(args):
    ca = load_certs(args.ca)[0]
    cert = load_certs(args.cert)[0]
    bad = check_pair(ca, cert, args.host)
    if bad:
        for b in bad:
            print("BAD:", b)
        sys.exit(1)
    left = (cert.not_valid_after_utc - now()).days
    print(f"ok: {args.cert} is a server certificate for {args.host} from {args.ca}, "
          f"{left} days left")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--version", action="version", version=f"rr3_ca.py v{VERSION}")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("ca")
    p.add_argument("dir")
    p.add_argument("--days", type=int)
    p.add_argument("--passphrase-env")
    p.add_argument("--no-passphrase", action="store_true")
    p.add_argument("--name", default=CA_NAME)
    p.set_defaults(fn=make_ca)
    p = sub.add_parser("bundle")
    p.add_argument("out")
    p.add_argument("cas", nargs="+")
    p.set_defaults(fn=bundle)
    p = sub.add_parser("server")
    p.add_argument("cadir")
    p.add_argument("out")
    p.add_argument("--host", default=HOST)
    p.add_argument("--days", type=int)
    p.add_argument("--passphrase-env")
    p.set_defaults(fn=make_server)
    p = sub.add_parser("show")
    p.add_argument("file")
    p.set_defaults(fn=show)
    p = sub.add_parser("check")
    p.add_argument("ca")
    p.add_argument("cert")
    p.add_argument("--host", default=HOST)
    p.set_defaults(fn=check)
    args = ap.parse_args()
    if getattr(args, "days", None) is not None and args.days < 1:
        ap.error("--days must be at least 1")
    args.fn(args)


if __name__ == "__main__":
    main()
