#!/usr/bin/env python3
"""URL slots in patched code, shared by the patch tools that open a URL
(rr3_update_link.py, rr3_prr_tile.py, rr3_community.py, rr3_prr_login.py;
issue #1354), and by their iOS twins in ios/tools/ (issue #1366). Not a patch tool: it writes nothing by itself.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

A slot is a fixed run of bytes in a tool's code that holds a URL (or a URL
format) and its terminating zero, zero-padded to the slot's end. A URL
that fills the slot exactly has no room for the zero and is refused, so a
slot of N bytes takes at most N - 1 characters. The tools build the code's
length immediates (`mov xN, #len`) with movz_x().
"""


def check_url(url, most, what="URL"):
    """url as bytes, after checking it: http:// or https://, a host, printable
    ASCII without spaces, 1..most characters. ValueError with a clear message.
    Quotes and the like stay allowed: the slots are copied, not formats."""
    raw = url.encode("ascii") if isinstance(url, str) and url.isascii() else b""
    scheme = raw.startswith((b"https://", b"http://"))
    rest = raw.split(b"://", 1)[1] if scheme else b""
    if not (scheme and all(0x21 <= c < 0x7F for c in raw)):
        raise ValueError(f"{what} must start with http:// or https:// and be printable ASCII "
                         f"without spaces: {url!r}")
    if not bare_host(host_of(raw.decode())):
        raise ValueError(f"{what} has no host after {raw[:len(raw) - len(rest)].decode()}: {url!r} "
                         "(e.g. https://rr3.example.org)")
    if len(raw) > most:
        raise ValueError(f"{what} is {len(raw)} characters; at most {most} fit: {url!r}")
    return raw


def host_of(url):
    """The host part of an http(s) URL ('' when it has none), port and user
    included: what lies between :// and the first '/', '?' or '#'."""
    rest = url.split("://", 1)[1] if "://" in url else ""
    for c in "/?#":
        rest = rest.split(c, 1)[0]
    return rest


def bare_host(host):
    """host_of()'s result without a user@ part and a :port ('' when nothing
    is left: https://:443/ and https://@/ have no host; #1366). A bracketed
    (IPv6) host keeps its brackets; an empty one, https://[]/, is no host
    (#1372)."""
    host = host.rsplit("@", 1)[-1]
    if host.startswith("["):
        return host[:host.index("]") + 1] if host.find("]") > 1 else ""
    return host[:host.index(":")] if ":" in host else host


def http_warning(url, where):
    """A warning (str) when url is plain http and opens in the in-game
    WebView (the login, the ROOMS tab), else None. Not verified in game."""
    if not url.startswith("http://"):
        return None
    return (f"warning: {where} opens {url} in the in-game WebView; the APK's network config v2 "
            "(cleartextTrafficPermitted=\"false\") most likely blocks plain http there "
            "(not verified in game): use https (docs/repoint.md)")


def slot(text, size):
    """text (bytes) + its zero, zero-padded to size bytes."""
    if len(text) >= size:
        raise ValueError(f"{len(text)} bytes don't fit a {size}-byte slot with its zero")
    return text + bytes(size - len(text))


def read(d, at, size):
    """The text in a slot (str), or None when the slot isn't text + zeros."""
    raw = bytes(d[at:at + size])
    text = raw.split(b"\0")[0]
    if not text or len(text) == size or raw[len(text):] != bytes(size - len(text)):
        return None
    if not all(0x21 <= c < 0x7F for c in text):
        return None
    return text.decode("ascii")


def movz_x(reg, imm):
    """`mov xREG, #imm` (movz, 0 <= imm < 65536)."""
    assert 0 <= imm < 0x10000 and 0 <= reg < 31
    return 0xD2800000 | imm << 5 | reg


def adr_x(reg, at, to):
    """`adr xREG, to` placed at address at (within +-1 MB). The iOS tools
    point their code at a URL with it (ios/tools/rr3_ios_*.py, #1366)."""
    d = to - at
    assert -(1 << 20) <= d < (1 << 20) and 0 <= reg < 31
    return 0x10000000 | (d & 3) << 29 | ((d >> 2) & 0x7FFFF) << 5 | reg


def words(raw):
    """bytes (length a multiple of 4) -> little-endian words."""
    import struct
    assert len(raw) % 4 == 0
    return struct.unpack(f"<{len(raw) // 4}I", raw)
