"""Skip a test cleanly when files from game/ are missing (#1346).

game/ holds EA's files (the lib, game data) and is not published. A test
that needs one calls need(path, ...) before using it; when a file is
missing the test prints why and exits 0 (skipped), instead of failing.
A test guards on every game/ file it reads, not only the lib (#1350), so
someone with only their own lib gets skips, not failures. The CC save tests
use a made-up save key, so there is no helper for EA's key.
"""
import os
import sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))


def skip(why):
    print(f"SKIP {os.path.basename(sys.argv[0])}: {why}")
    sys.exit(0)


def need(*paths):
    for p in paths:
        if not os.path.exists(p):
            rel = os.path.relpath(os.path.normpath(p), ROOT)
            skip(f"needs {rel}; supply your own lib / game files there")


def need_game(*rel):
    """need() for paths relative to game/, e.g. need_game("develified-libRealRacing3.so.gz")."""
    need(*(os.path.join(ROOT, "game", r) for r in rel))
