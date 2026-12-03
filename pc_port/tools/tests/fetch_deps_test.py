#!/usr/bin/env python3
"""Checks pc_port/port/fetch_deps.py (v1) offline, on made-up dependencies
(file:// URLs and a local git repo with a submodule; no network):
- a fresh fetch of an archive (zip and tar.gz, with `strip`), a git entry
  with a submodule and a `files` entry puts them in place and stamps them;
- a second fetch skips them ("current"); `verify` re-hashes them;
- a wrong archive SHA-256, a wrong file SHA-256 and a wrong git tree digest
  each fail (exit 1) and leave no finished folder behind;
- a folder made by hand is refused, and moved aside with --replace;
- an archive with "../" or a symlink is refused;
- the tree digest ignores .git and counts a symlink as its target text.

Part of Project Resurrection's work on Real Racing 3. Not affiliated with,
endorsed or supported by Electronic Arts.

Usage: python3 pc_port/tools/tests/fetch_deps_test.py
"""
import hashlib
import io
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.normpath(os.path.join(HERE, "..", "..", "port", "fetch_deps.py"))
sys.path.insert(0, os.path.dirname(TOOL))
sys.dont_write_bytecode = True
import fetch_deps  # noqa: E402

FAILS = []


def check(cond, what):
    print(("ok   " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def run(*args):
    return subprocess.run([sys.executable, TOOL] + list(args),
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def url(p):
    return pathlib.Path(p).resolve().as_uri()


def sh(cwd, *args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "protocol.file.allow=always"]
                   + list(args), cwd=cwd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def make_git(base):
    """A repo with one file and a submodule; returns (url, commit)."""
    sub = os.path.join(base, "sub")
    os.makedirs(sub)
    sh(sub, "init", "-q")
    with open(os.path.join(sub, "s.txt"), "w") as f:
        f.write("sub\n")
    sh(sub, "add", ".")
    sh(sub, "commit", "-q", "-m", "s")
    sh(sub, "config", "uploadpack.allowAnySHA1InWant", "true")
    top = os.path.join(base, "top")
    os.makedirs(top)
    sh(top, "init", "-q")
    with open(os.path.join(top, "a.txt"), "w") as f:
        f.write("line1\nline2\n")
    sh(top, "submodule", "-q", "add", url(sub), "ext/sub")
    sh(top, "add", ".")
    sh(top, "commit", "-q", "-m", "t")
    sh(top, "config", "uploadpack.allowAnySHA1InWant", "true")
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=top, stdout=subprocess.PIPE,
                            universal_newlines=True, check=True).stdout.strip()
    return url(top), commit


def main():
    os.environ["GIT_CONFIG_COUNT"] = "1"
    os.environ["GIT_CONFIG_KEY_0"] = "protocol.file.allow"
    os.environ["GIT_CONFIG_VALUE_0"] = "always"
    tmp = tempfile.mkdtemp(prefix="fetch_deps_test_")
    try:
        src = os.path.join(tmp, "src")
        os.makedirs(src)
        # zip with a top folder
        zb = io.BytesIO()
        with zipfile.ZipFile(zb, "w") as z:
            z.writestr("pkg-1.0/", "")
            z.writestr("pkg-1.0/bin/x.dll", b"DLL")
            z.writestr("pkg-1.0/include/x.h", b"// h\n")
        zpath = os.path.join(src, "pkg.zip")
        open(zpath, "wb").write(zb.getvalue())
        # tar.gz with a top folder
        tpath = os.path.join(src, "lib.tar.gz")
        with tarfile.open(tpath, "w:gz") as t:
            for name, data in (("lib-2/CMakeLists.txt", b"project(x)\n"), ("lib-2/a.c", b"int a;\n")):
                ti = tarfile.TarInfo(name)
                ti.size = len(data)
                t.addfile(ti, io.BytesIO(data))
        hpath = os.path.join(src, "one.h")
        open(hpath, "wb").write(b"// one\n")
        gurl, commit = make_git(os.path.join(tmp, "git"))

        # the git tree digest, computed by hand from what the checkout holds
        lines = sorted([("a.txt", sha(b"line1\nline2\n")),
                        (".gitmodules", sha(open(os.path.join(tmp, "git", "top", ".gitmodules"), "rb").read())),
                        ("ext/sub/s.txt", sha(b"sub\n"))])
        gdig = sha(b"".join(p.encode() + b"\0" + h.encode() + b"\n" for p, h in lines))

        deps = [
            {"name": "pkg", "kind": "archive", "url": url(zpath), "version": "1.0",
             "sha256": sha(zb.getvalue()), "strip": "pkg-1.0", "dest": "pkg",
             "files": {"bin/x.dll": sha(b"DLL")}, "license": "t"},
            {"name": "lib", "kind": "archive", "url": url(tpath), "version": "2",
             "sha256": sha(open(tpath, "rb").read()), "strip": "lib-2", "dest": "lib", "license": "t"},
            {"name": "g", "kind": "git", "url": gurl, "version": "c", "commit": commit,
             "submodules": True, "dest": "g", "tree_sha256": gdig, "license": "t"},
            {"name": "one", "kind": "files", "version": "1", "dest": "single",
             "files": {"one.h": {"url": url(hpath), "sha256": sha(b"// one\n")}}, "license": "t"},
        ]

        def write_lock(ds, name="lock.json"):
            p = os.path.join(tmp, name)
            json.dump({"schema": 1, "dependencies": ds}, open(p, "w"))
            return p

        lock = write_lock(deps)
        tp = os.path.join(tmp, "tp")
        r = run("--lock", lock, "--dir", tp)
        check(r.returncode == 0, "fresh fetch succeeds\n" + r.stdout if r.returncode else "fresh fetch succeeds")
        check(open(os.path.join(tp, "pkg", "bin", "x.dll"), "rb").read() == b"DLL", "zip unpacked with strip")
        check(os.path.isfile(os.path.join(tp, "lib", "CMakeLists.txt")), "tar.gz unpacked with strip")
        check(os.path.isfile(os.path.join(tp, "g", "ext", "sub", "s.txt")), "git submodule checked out")
        check(os.path.isfile(os.path.join(tp, "single", "one.h")), "files entry in place")
        check(all(os.path.isfile(os.path.join(tp, ".prr-pins", n + ".json")) for n in ("pkg", "lib", "g", "one")),
              "stamps written")

        r = run("--lock", lock, "--dir", tp)
        check(r.returncode == 0 and r.stdout.count("current") == 4, "second fetch skips all four")
        r = run("verify", "--lock", lock, "--dir", tp)
        check(r.returncode == 0, "verify passes")

        # tampering is caught by verify
        open(os.path.join(tp, "g", "a.txt"), "w").write("changed\n")
        r = run("verify", "--lock", lock, "--dir", tp, "--only", "g")
        check(r.returncode == 1 and "tree digest mismatch" in r.stdout, "verify catches a changed git file")

        # wrong archive hash
        bad = [dict(deps[0], sha256="0" * 64)]
        tp2 = os.path.join(tmp, "tp2")
        r = run("--lock", write_lock(bad, "bad1.json"), "--dir", tp2)
        check(r.returncode == 1 and "SHA-256 mismatch" in r.stdout and not os.path.exists(os.path.join(tp2, "pkg")),
              "wrong archive SHA-256 fails, nothing in place")
        # wrong file hash inside the archive
        bad = [dict(deps[0], files={"bin/x.dll": "1" * 64})]
        tp3 = os.path.join(tmp, "tp3")
        r = run("--lock", write_lock(bad, "bad2.json"), "--dir", tp3)
        check(r.returncode == 1 and not os.path.exists(os.path.join(tp3, "pkg"))
              and os.path.isdir(os.path.join(tp3, "pkg.partial")),
              "wrong file SHA-256 fails, left as .partial")
        # wrong git digest
        bad = [dict(deps[2], tree_sha256="2" * 64)]
        tp4 = os.path.join(tmp, "tp4")
        r = run("--lock", write_lock(bad, "bad3.json"), "--dir", tp4)
        check(r.returncode == 1 and "tree digest mismatch" in r.stdout and not os.path.exists(os.path.join(tp4, "g")),
              "wrong git tree digest fails")
        # wrong commit
        bad = [dict(deps[2], commit="3" * 40)]
        r = run("--lock", write_lock(bad, "bad4.json"), "--dir", os.path.join(tmp, "tp5"))
        check(r.returncode == 1, "unknown commit fails")

        # a folder made by hand
        tp6 = os.path.join(tmp, "tp6")
        os.makedirs(os.path.join(tp6, "pkg"))
        r = run("--lock", write_lock([deps[0]], "one.json"), "--dir", tp6)
        check(r.returncode == 1 and "--replace" in r.stdout, "hand-made folder refused")
        r = run("--lock", os.path.join(tmp, "one.json"), "--dir", tp6, "--replace")
        olds = [n for n in os.listdir(tp6) if n.startswith("pkg.old-")]
        check(r.returncode == 0 and len(olds) == 1, "--replace moves it aside and fetches")

        # unsafe archives
        for label, entries in (("../ path", [("pkg-1.0/../evil.txt", b"x")]),):
            zb2 = io.BytesIO()
            with zipfile.ZipFile(zb2, "w") as z:
                for n, d in entries:
                    z.writestr(n, d)
            p = os.path.join(src, "evil.zip")
            open(p, "wb").write(zb2.getvalue())
            ev = [dict(deps[0], url=url(p), sha256=sha(zb2.getvalue()), files={})]
            r = run("--lock", write_lock(ev, "evil.json"), "--dir", os.path.join(tmp, "tp7"))
            check(r.returncode == 1 and "unsafe path" in r.stdout, "archive with %s refused" % label)
        p = os.path.join(src, "link.tar.gz")
        with tarfile.open(p, "w:gz") as t:
            ti = tarfile.TarInfo("lib-2/l")
            ti.type = tarfile.SYMTYPE
            ti.linkname = "/etc/passwd"
            t.addfile(ti)
        ev = [dict(deps[1], url=url(p), sha256=sha(open(p, "rb").read()))]
        r = run("--lock", write_lock(ev, "link.json"), "--dir", os.path.join(tmp, "tp8"))
        check(r.returncode == 1 and "link or special file" in r.stdout, "archive with a symlink refused")

        # digest rules
        d1 = os.path.join(tmp, "d1")
        d2 = os.path.join(tmp, "d2")
        for d in (d1, d2):
            os.makedirs(os.path.join(d, "dependencies"))
            os.makedirs(os.path.join(d, ".git"))
            open(os.path.join(d, "dependencies", "f"), "w").write("f")
        open(os.path.join(d1, ".git", "junk"), "w").write("junk")
        os.symlink("dependencies/", os.path.join(d1, "subprojects"))
        open(os.path.join(d2, "subprojects"), "w").write("dependencies/")  # Windows without symlinks
        check(fetch_deps.tree_digest(d1) == fetch_deps.tree_digest(d2),
              "digest: .git ignored, symlink == file holding its target")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print("\n%d failure(s)" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
