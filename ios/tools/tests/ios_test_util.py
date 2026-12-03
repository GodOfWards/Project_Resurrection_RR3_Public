"""Shared helpers for the iOS tool tests (no game file needed).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import rr3_ios_common as c  # noqa: E402


def args(**kw):
    return argparse.Namespace(**kw)


def round_trip(tool, a, want):
    """Patch every part of a tool on a synthetic file: contents() == want,
    re-patching is allowed, --restore gives back the original bytes."""
    d = c.fake([tool])
    orig = bytes(d)
    assert c.contents(tool, d) == "", c.contents(tool, d)
    c.patch(tool, d, list(tool.PARTS), a)
    assert c.contents(tool, d) == want, (tool.NAME, c.contents(tool, d))
    c.patch(tool, d, list(tool.PARTS), a)          # patching a patched file is fine
    assert c.contents(tool, d) == want
    c.patch(tool, d, list(tool.PARTS), a, restore=True)
    assert bytes(d) == orig, f"{tool.NAME}: restore"
    return d


def refuses(fn, why):
    try:
        fn()
    except SystemExit:
        return
    raise AssertionError(f"accepted: {why}")


def foreign(tool):
    """A file with one site of the tool overwritten: unrecognised, refused."""
    d = c.fake([tool])
    part = next(iter(tool.PARTS.values()))
    addr = part.sites[0][0] if hasattr(part, "sites") else getattr(part, "addr", None) or tool.SITE
    c.put(d, addr, b"\x01\x02\x03\x04")
    assert c.contents(tool, d) is None, f"{tool.NAME}: unknown bytes not reported"
    refuses(lambda: c.patch(tool, d, list(tool.PARTS), args()), f"{tool.NAME}: patch over unknown bytes")


def default_sha256(tool, a):
    """sha256 of the synthetic file of every iOS tool (rr3_ios_build.TOOLS, so
    its size doesn't follow one tool's sites) with tool patched by a: the
    tests pin it so a tool's default bytes can't change unnoticed (#1366)."""
    import hashlib
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "mods"))
    import rr3_ios_build as B
    d = c.fake(B.TOOLS)
    c.patch(tool, d, list(tool.PARTS), a)
    return hashlib.sha256(d).hexdigest()


_CA_BUNDLE = None


def ca_bundle():
    """A PEM file with one made-up CA certificate, for tools that need --ca
    (rr3_ios_cc_trust.py) in overlap tests. Made once per run, in a temp folder."""
    global _CA_BUNDLE
    if _CA_BUNDLE is None:
        import datetime
        import tempfile
        from cryptography import x509
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import ec
        from cryptography.x509.oid import NameOID
        key = ec.generate_private_key(ec.SECP256R1())
        n = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Test CA")])
        t = datetime.datetime.now(datetime.timezone.utc)
        cert = (x509.CertificateBuilder().subject_name(n).issuer_name(n).public_key(key.public_key())
                .serial_number(x509.random_serial_number()).not_valid_before(t)
                .not_valid_after(t + datetime.timedelta(days=30))
                .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
                .sign(key, hashes.SHA256()))
        fd, _CA_BUNDLE = tempfile.mkstemp(suffix=".pem")
        os.write(fd, cert.public_bytes(serialization.Encoding.PEM))
        os.close(fd)
    return _CA_BUNDLE
