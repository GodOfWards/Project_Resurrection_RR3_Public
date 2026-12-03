#!/usr/bin/env python3
"""Admin member move for rr3_cc_server.py (docs/member-move.md): give the
phone now known as member FROM (its new player key) the member id TO (its
old player key), merging FROM's data into TO. For a player whose phone got
a new player key (new Android id: an APK signed with another key, or a
lost phone) and who has proved they own TO (see docs/member-move.md).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

v2 (#275 Part A): the merge is a module. rr3_cc_server.py v5.91 imports
it and runs the move itself, on what it holds in memory, at
POST /prr/api/member/move (no stop, no restart). This CLI is kept for an
offline move with CC STOPPED, run next to rr3_cc_server.py (its data/):
    python3 rr3_member_move.py 1025 1001            # dry run: prints what would change
    python3 rr3_member_move.py 1025 1001 --apply    # writes the files (backup first)
    [--data DIR]  the server's data folder (default: data/ in the current folder)
    [--saves DIR] the cloud saves folder (--cloud-save-dir; default: DIR/saves)
    [--no-running-check]  skip the "server running" check (tests only)

After: the FROM phone's key holds member TO; TO's old key is retired; FROM's
id is left unused. Best times, ghosts: the faster one wins. Username: TO's
if it has one. Username claims (v2): TO's claim (or name shown with a
suffix) kept, else FROM's goes to TO; FROM's freed. Secret: the FROM
phone's (current) one. Friends, mail, shadowed: the old key replaced by the
new one. Pending ghost uploads of both keys are dropped. OMP (v2): league
TO's if it has one, else FROM's; open matches and invites holding FROM or
TO dropped; settled results unchanged. Race history (v3, #638): FROM's
lines in data/rr3-race-history.jsonl are relabelled to TO (the file is
rewritten, tmp + rename; other lines byte for byte). Prints counts only
(no keys, no ids beyond the two).

Cloud saves (v1.1, #501/#530): TO's versions stay as they are, so the game
keeps offering TO's career (usually the one the player wants back after a
new phone key). FROM's versions (and corrupt reports) move into
saves/TO/moved-from-FROM/: kept, never offered or rotated; an admin can
bring one back with rr3_cloud_preset.py promote. pins.json: FROM's pin
dropped, TO's kept. site.json: TO's entry kept, opted in if either was,
both members' preset picks count; FROM's base and preset marks dropped
(their files moved). Open upload slots and restore keys of both dropped.

Backup (v2): before writing, every file the move rewrites and every ghost
.bin it moves, replaces or deletes is copied to
data/member-moves/<UTC time>-<FROM>-<TO>/ (paths as under data/, plus
files.json: backup path -> original path); one row per move in
data/rr3-member-moves.jsonl. Undo: docs/member-move.md.
"""
import copy
import datetime
import json
import os
import shutil
import sys

# v1.0 (2026-11-03, first used for Tom's A32: 1025 -> 1001).
# v1.1 (2026-11-09, #530): cloud saves (data/saves) moved too.
# v2   (2026-11-12, #275 Part A): a module CC imports (merge on in-memory
#      data), username claims and OMP rules, backup folder and log row.
# v3   (2026-11-12, #638 S2, CC v5.93): FROM's race history lines go to TO.
# v4   (2026-11-25, #1098 / #979 D6): merge() split into per-store helpers
#      (STORES) with a non-retiring mode, merge(..., link=True), for linking
#      two members (analysis/member-link.md 3.7). The move is unchanged.
VERSION = "4"

# The data files a move may rewrite: state name -> file name under data/
# (the CLI's paths; CC passes its own). Cloud saves files live in saves/.
FILES = {
    "members": "rr3-members.json",
    "times": "rr3-leaderboard.json",
    "usernames": "rr3-usernames.json",
    "claims": "rr3-username-claims.json",
    "mail": "rr3-mail.json",
    "friends": "rr3-friends.json",
    "secrets": "rr3-secrets.json",
    "shadowed": "rr3-shadowed.json",
    "ghosts": os.path.join("ghosts", "index.json"),
    "omp_leagues": "rr3-omp-leagues.json",
    "omp_matches": "rr3-omp-matches.json",
    "omp_invites": "rr3-omp-invites.json",
}
SAVES_FILES = {"pins": "pins.json", "site": "site.json", "slots": "slots.json"}
PRIVATE = ("secrets", "omp_invites")        # written 0600
BACKUP_DIR = "member-moves"
LOG_FILE = "rr3-member-moves.jsonl"
HISTORY_FILE = "rr3-race-history.jsonl"     # v3: CC's --race-history (#638 S2)


class Refused(Exception):
    """The move can't be done; nothing was written. .reason: a short code."""

    def __init__(self, reason, text):
        super().__init__(text)
        self.reason = reason


def keys_of(state, src, dst):
    """(old key = TO's, new key = FROM's) from state["members"]."""
    by = {v: k for k, v in state["members"]["members"].items()}
    return by.get(dst), by.get(src)


def check(state, src, dst, saves_dir=None, link=False):
    """The refusals that need no live status (#275 A5). Raises Refused.
    link (v4): no saves folder is moved, so moved-from-FROM isn't checked."""
    if src == dst:
        raise Refused("same", "FROM and TO are the same member")
    old, new = keys_of(state, src, dst)
    if not new or not old:
        raise Refused("unknown", f"member {src if not new else dst} not found (unknown or already moved)")
    if saves_dir and not link:
        target = os.path.join(saves_dir, str(dst), f"moved-from-{src}")
        if os.path.isdir(os.path.join(saves_dir, str(src))) and os.path.exists(target):
            raise Refused("moved-from-exists", f"saves/{dst}/moved-from-{src} already exists: move it away by hand first")


def match_members(m):
    """Member ids in an open OMP match (key, starters, reports)."""
    ids = set()
    _week, _, vals = str(m.get("_key", "")).partition(":")
    for v in vals.split(","):
        if v.strip().isdigit():
            ids.add(int(v))
    for s in m.get("starters") or []:
        if s and isinstance(s[0], int):
            ids.add(s[0])
    for sender, rows in (m.get("reports") or {}).items():
        if str(sender).isdigit():
            ids.add(int(sender))
        for r in rows or []:
            if r and isinstance(r[0], int):
                ids.add(r[0])
    return ids


def history_lines(path, member):
    """v3: how many lines of the race history file belong to member."""
    n = 0
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                try:
                    n += json.loads(line).get("member") == member
                except (ValueError, AttributeError):
                    pass
    except FileNotFoundError:
        pass
    return n


def relabel_history(path, src, dst):
    """v3: rewrite the race history file with src's lines as dst's (tmp +
    rename); every other line, a bad one too, is kept byte for byte."""
    tmp = path + ".tmp"
    with open(path, encoding="utf-8") as f, open(tmp, "w", encoding="utf-8") as out:
        for line in f:
            try:
                rec = json.loads(line)
            except ValueError:
                rec = None
            if isinstance(rec, dict) and rec.get("member") == src:
                rec["member"] = dst
                line = json.dumps(rec, separators=(",", ":")) + "\n"
            out.write(line)
    os.replace(tmp, path)


class Ctx:
    """v4: who merges into whom. src/dst: FROM/TO member ids; keep: TO's
    key (its values win ties), other: FROM's key; into: the key that holds
    the merged record (move: FROM's key, which now holds TO; link: TO's own
    key); retired: the key whose data entries go away (move: TO's old key;
    link: FROM's key, which stays in members); link: the non-retiring mode."""

    def __init__(self, state, src, dst, link=False):
        self.src, self.dst, self.link = src, dst, link
        self.keep, self.other = keys_of(state, src, dst)
        self.into = self.keep if link else self.other
        self.retired = self.other if link else self.keep

    def sw(self, k):
        return self.into if k == self.retired else k


def merge_members(state, x, c, ops, ctx):
    """Move: FROM's key now holds TO; TO's old key retired; "next" kept.
    Link: nothing (both members keep their keys and ids)."""
    if ctx.link:
        return
    m = state["members"]
    del m["members"][ctx.keep]
    m["members"][ctx.other] = ctx.dst


def merge_times(state, x, c, ops, ctx):
    """Best times: the faster (equal: TO's) under `into`. Link: FROM's
    times where TO has none move too (times_from_only)."""
    took_old = took_new = only = 0
    for ev in (state.get("times") or {}).values():
        o = ev.get(ctx.keep) if ctx.keep == ctx.into else ev.pop(ctx.keep, None)
        n = ev.get(ctx.other) if ctx.other == ctx.into else ev.pop(ctx.other, None)
        if o is None:
            if n is not None and ctx.other != ctx.into:
                ev[ctx.into] = n
                only += 1
            continue
        if n is None or o["time_ms"] <= n["time_ms"]:
            ev[ctx.into] = o
            took_old += 1
        else:
            ev[ctx.into] = n
            took_new += 1
    c["times_kept"], c["times_from_faster"] = took_old, took_new
    if ctx.link:
        c["times_from_only"] = only


def merge_usernames(state, x, c, ops, ctx):
    """Usernames: TO's if it has one, else FROM's, under `into`."""
    u = state.get("usernames")
    if u is None:
        return
    if ctx.keep in u:
        name = u[ctx.keep]
    elif ctx.other in u:
        name = u[ctx.other]
    else:
        c["username"] = None
        return
    u.pop(ctx.retired, None)
    u[ctx.into] = name
    c["username"] = u.get(ctx.into)


def merge_claims(state, x, c, ops, ctx):
    """Username claims (v2, #178): TO's claim or suffix kept, else FROM's
    goes to TO (by member id: the same in both modes)."""
    cl = state.get("claims")
    if cl is None:
        return
    src, dst = ctx.src, ctx.dst
    claims, taken = cl.setdefault("claims", {}), cl.setdefault("taken", {})
    to_claim = [n for n, v in claims.items() if v.get("member") == dst]
    from_claim = [n for n, v in claims.items() if v.get("member") == src]
    to_has = bool(to_claim) or str(dst) in taken
    if to_has:
        for n in from_claim:
            del claims[n]
        taken.pop(str(src), None)
        c["claim"] = "to kept"
    else:
        for n in from_claim:
            claims[n]["member"] = dst
        if str(src) in taken:
            taken[str(dst)] = taken.pop(str(src))
        c["claim"] = "from moved" if from_claim or str(dst) in taken else "none"


def merge_mail(state, x, c, ops, ctx):
    """Mail: one box under `into`, one per event (the latest); senders
    with the retired key renamed."""
    mail = state.get("mail")
    if mail is None:
        return
    box = mail.pop(ctx.keep, []) + mail.pop(ctx.other, [])
    if box:
        latest = {}
        for m in sorted(box, key=lambda m: -m["time"]):
            latest.setdefault(m["event"], m)
        mail[ctx.into] = sorted(latest.values(), key=lambda m: -m["time"])
    n_sender = 0
    for lst in mail.values():
        for m in lst:
            if m.get("sender") == ctx.retired:
                m["sender"] = ctx.into
                n_sender += 1
    c["mail"], c["mail_senders"] = len(mail.get(ctx.into, [])), n_sender


def merge_friends(state, x, c, ops, ctx):
    """Friends and requests: the retired key replaced by `into`; a pair of
    the two members with each other is dropped."""
    fr = state.get("friends")
    if fr is None:
        return
    sw = ctx.sw
    pairs = {}
    for a, b, ts in fr.get("friends", []):
        a, b = sw(a), sw(b)
        if a != b:
            p = tuple(sorted((a, b)))
            pairs[p] = min(ts, pairs.get(p, ts))
    reqs = {}
    for a, b, ts in fr.get("requests", []):
        a, b = sw(a), sw(b)
        if a != b and tuple(sorted((a, b))) not in pairs:
            reqs[(a, b)] = min(ts, reqs.get((a, b), ts))
    fr.clear()
    fr.update(friends=sorted([*p, ts] for p, ts in pairs.items()),
              requests=sorted([a, b, ts] for (a, b), ts in reqs.items()))
    c["friends"] = sum(ctx.into in p for p in pairs)
    c["requests"] = sum(ctx.into in r for r in reqs)


def merge_secrets(state, x, c, ops, ctx):
    """Move: the phone's current secret kept, TO's old one dropped. Link:
    nothing (identity stays per member)."""
    s = state.get("secrets")
    if s is None or ctx.link:
        return
    s.pop(ctx.keep, None)
    c["secret"] = ctx.other in s


def merge_shadowed(state, x, c, ops, ctx):
    """Move: TO's old key replaced by the new one. Link: nothing (the list
    stays by key; the group rule belongs to CC, #979 D17)."""
    h = state.get("shadowed")
    if h is None or ctx.link:
        return
    h2 = sorted({ctx.sw(k) for k in h})
    h[:] = h2
    c["shadowed"] = ctx.into in h2


def merge_ghosts(state, x, c, ops, ctx):
    """Ghosts: the faster per event under TO's id. Move: pending uploads of
    both keys dropped; link: kept."""
    g = state.get("ghosts")
    if g is None:
        return
    src, dst = ctx.src, ctx.dst
    slots, ghosts = g.setdefault("slots", {}), g.setdefault("ghosts", {})
    dropped = [] if ctx.link else [
        k for k, v in slots.items() if v.get("player") in (ctx.keep, ctx.other) or v.get("member") in (src, dst)]
    for k in dropped:
        del slots[k]
        ops.append(("delete", "ghosts", f"upload_{k}.bin"))
    moved = kept = 0
    for name in [n for n in ghosts if n.startswith(f"{src}_")]:
        ev = name.split("_", 1)[1]
        to = f"{dst}_{ev}"
        mine, theirs = ghosts.pop(name), ghosts.get(to)
        if theirs is None or mine["lap_ms"] <= theirs["lap_ms"]:
            ghosts[to] = mine
            ops.append(("move", "ghosts", name + ".bin", to + ".bin"))
            moved += 1
        else:
            ops.append(("delete", "ghosts", name + ".bin"))
            kept += 1
    c["ghosts_moved"], c["ghosts_dropped"] = moved, kept
    if not ctx.link:
        c["ghost_uploads_dropped"] = len(dropped)


def merge_saves(state, x, c, ops, ctx):
    """Cloud saves (v1.1). Move: FROM's folder into TO/moved-from-FROM/,
    FROM's pin and both members' open keys dropped, FROM's site entry
    merged into TO's and removed. Link (v4): every folder, pin and key
    kept; TO's site entry gets optin (either) and both members' preset
    picks; FROM's entry keeps its base and preset marks (its files stay)."""
    sv = state.get("saves")
    if sv is None:
        return
    src, dst, saves_dir = ctx.src, ctx.dst, x["saves_dir"]
    site = sv.get("site")
    merged = False
    if ctx.link:
        if site is not None:
            ms = site.setdefault("members", {})
            a = ms.get(str(src))
            if a is not None:
                b = ms.setdefault(str(dst), {})
                b["optin"] = bool(a.get("optin") or b.get("optin"))
                b["picks"] = sorted(set(a.pop("picks", [])) | set(b.get("picks", [])))
                merged = True
        c["save_site_merged"] = merged
        return
    files = 0
    s_src = os.path.join(saves_dir, str(src)) if saves_dir else None
    if s_src and os.path.isdir(s_src):
        for _root, _dirs, names in os.walk(s_src):
            files += sum(1 for n in names if not n.startswith("."))
        ops.append(("rename", "saves", str(src), os.path.join(str(dst), f"moved-from-{src}")))
    pins = sv.get("pins")
    c["save_pin_dropped"] = pins is not None and pins.pop(str(src), None) is not None
    if site is not None:
        ms = site.setdefault("members", {})
        a = ms.pop(str(src), None)
        if a is not None:
            b = ms.setdefault(str(dst), {})
            b["optin"] = bool(a.get("optin") or b.get("optin"))
            b["picks"] = sorted(set(a.get("picks", [])) | set(b.get("picks", [])))
            merged = True
    n_keys = 0
    keys = sv.get("slots")
    if keys is not None:
        for part in ("slots", "restores"):
            for k in [k for k, v in keys.get(part, {}).items() if v.get("member") in (src, dst)]:
                del keys[part][k]
                n_keys += 1
    c["save_files_moved"], c["save_site_merged"], c["save_keys_dropped"] = files, merged, n_keys


def merge_omp(state, x, c, ops, ctx):
    """OMP (v2): league TO's if it has one, else FROM's. Move: open matches
    and invites holding FROM or TO dropped; link: kept (a link is refused
    while either member is in a room or match, #979 D6). Settled results
    unchanged."""
    src, dst = ctx.src, ctx.dst
    lg = state.get("omp_leagues")
    if lg is not None:
        a = lg.pop(str(src), None)
        if str(dst) in lg:
            c["league"] = "to kept" if a is None else "to kept, from dropped"
        elif a is not None:
            lg[str(dst)] = a
            c["league"] = "from moved"
        else:
            c["league"] = "none"
    if ctx.link:
        return
    om = state.get("omp_matches")
    if om is not None:
        gone = [k for k, m in om.items() if {src, dst} & match_members(dict(m, _key=k))]
        for k in gone:
            del om[k]
        c["omp_matches_dropped"] = len(gone)
    oi = state.get("omp_invites")
    if oi is not None:
        gone = [k for k, v in oi.items()
                if v.get("owner") in (src, dst) or {src, dst} & set(v.get("members") or [])]
        for k in gone:
            del oi[k]
        c["omp_invites_dropped"] = len(gone)


def merge_history(state, x, c, ops, ctx):
    """Race history (v3, #638 S2): move: FROM's lines relabelled to TO.
    Link: unchanged (results stay under the member that raced)."""
    history = x["history"]
    if history is None or ctx.link:
        return
    c["history_moved"] = history_lines(history, ctx.src)
    if c["history_moved"]:
        ops.append(("relabel", "history", ctx.src, ctx.dst))


# v4: the stores in the order merge() runs them (the order of v3's merge()).
STORES = (merge_members, merge_times, merge_usernames, merge_claims, merge_mail, merge_friends,
          merge_secrets, merge_shadowed, merge_ghosts, merge_saves, merge_omp, merge_history)


def merge(state, src, dst, saves_dir=None, history=None, link=False):
    """Merge member src (FROM) into dst (TO) in state, in place.

    state: the data as in the files, by name (FILES, plus "saves" =
    {"pins", "site", "slots"}); a name missing or None is skipped (no file,
    or the feature is off). saves_dir: the cloud saves folder, only read
    (FROM's files are counted, not moved). history (v3): the race history
    file (CC's --race-history), only read; None = off. Call check() first.

    link (v4, #979 D6, analysis/member-link.md 3.7): the non-retiring mode
    for linking two members. Both keep their keys, ids, secrets, sessions,
    saves folders, pins and open keys; the shared data (times, username,
    claims, mail, friends, ghosts, league, site picks) goes under TO's own
    key and id. Shadowed list, open OMP matches and invites, race history:
    unchanged. link=False is the move, unchanged since v3.

    -> (counts, ops): counts = numbers only (and the username), ops = the
    file operations still to do (apply_ops)."""
    ctx = Ctx(state, src, dst, link)
    c, ops = {"from": src, "to": dst}, []
    if link:
        c["mode"] = "link"
    x = {"saves_dir": saves_dir, "history": history}
    for store in STORES:
        store(state, x, c, ops, ctx)
    return c, ops


def to_after(state, dst):
    """What TO holds after the move (counts only)."""
    key = {v: k for k, v in state["members"]["members"].items()}.get(dst)
    return {
        "times": sum(key in ev for ev in (state.get("times") or {}).values()),
        "ghosts": sum(1 for n in (state.get("ghosts") or {}).get("ghosts", {}) if n.startswith(f"{dst}_")),
        "mail": len((state.get("mail") or {}).get(key, [])),
        "friends": sum(key in p[:2] for p in (state.get("friends") or {}).get("friends", [])),
        "username": (state.get("usernames") or {}).get(key),
    }


def describe(c):
    """The counts as lines (as v1.1 printed them)."""
    src, dst = c["from"], c["to"]
    link = c.get("mode") == "link"
    out = [f"members: {src} and {dst} both kept (link); shared data under {dst}" if link else
           f"members: key of {dst} retired, {src}'s key now {dst}; {src} unused",
           f"times: {c['times_kept']} from {dst} kept, {c['times_from_faster']} events where {src} was faster"
           + (f", {c['times_from_only']} only {src} had" if link else "")]
    if "username" in c:
        out.append(f"username: {c['username']!r}")
    if "claim" in c:
        out.append(f"username claim: {c['claim']}")
    if "mail" in c:
        out.append(f"mail: {c['mail']} in the box, {c['mail_senders']} sender(s) renamed")
    if "friends" in c:
        out.append(f"friends: {c['friends']} friend(s), {c['requests']} request(s) for the moved player")
    if "secret" in c:
        out.append(f"secret: current phone's kept ({'yes' if c['secret'] else 'none stored yet'})")
    if "shadowed" in c:
        out.append(f"shadowed: {'moved player listed' if c['shadowed'] else 'not listed'}")
    if "ghosts_moved" in c:
        out.append(f"ghosts: {c['ghosts_moved']} of {src}'s moved to {dst}, {c['ghosts_dropped']} slower dropped"
                   + (f", {c['ghost_uploads_dropped']} pending upload(s) dropped" if "ghost_uploads_dropped" in c
                      else ""))
    if link and "save_site_merged" in c:
        out.append(f"cloud saves: each member's versions, pin and keys kept; site state "
                   f"{'merged into ' + str(dst) if c['save_site_merged'] else 'unchanged'}")
    elif "save_files_moved" in c:
        out.append(f"cloud saves: {dst}'s versions kept (offered); {c['save_files_moved']} file(s) of {src} "
                   f"into {dst}/moved-from-{src}/ (kept, not offered); {src}'s pin "
                   f"{'dropped' if c['save_pin_dropped'] else 'none'}; site state "
                   f"{'merged' if c['save_site_merged'] else 'unchanged'}; {c['save_keys_dropped']} open key(s) dropped")
    else:
        out.append("cloud saves: none (no saves folder)")
    if "league" in c:
        out.append(f"omp league: {c['league']}")
    if "omp_matches_dropped" in c:
        out.append(f"omp open matches: {c['omp_matches_dropped']} dropped")
    if "omp_invites_dropped" in c:
        out.append(f"omp invites: {c['omp_invites_dropped']} dropped")
    if "history_moved" in c:
        out.append(f"race history: {c['history_moved']} line(s) of {src} now {dst}")
    return out


def op_paths(ops, dirs):
    """The existing files the ops move, replace, delete or rewrite (to back
    up). dirs: {"ghosts": folder, "saves": folder, "history": file (v3)}."""
    out = []
    for op in ops:
        if op[0] == "relabel" and dirs.get(op[1]):
            out.append(dirs[op[1]])
        elif op[0] == "delete":
            out.append(os.path.join(dirs[op[1]], op[2]))
        elif op[0] == "move":
            out += [os.path.join(dirs[op[1]], op[2]), os.path.join(dirs[op[1]], op[3])]
    return [p for p in out if os.path.isfile(p)]


def backup(folder, paths, base):
    """Copy each existing path into folder, keeping its path under base
    (others go under _other/); files.json maps each copy to its original.
    -> number of files copied."""
    os.makedirs(folder, exist_ok=True)
    manifest, base = {}, os.path.abspath(base)
    for p in paths:
        p = os.path.abspath(p)
        if not os.path.isfile(p) or p in manifest.values():
            continue
        rel = os.path.relpath(p, base)
        if rel.startswith(".."):
            rel = os.path.join("_other", p.lstrip(os.sep))
        os.makedirs(os.path.dirname(os.path.join(folder, rel)), exist_ok=True)
        shutil.copy2(p, os.path.join(folder, rel))
        manifest[rel] = p
    with open(os.path.join(folder, "files.json"), "w") as f:
        json.dump(manifest, f, indent=1, sort_keys=True)
    return len(manifest)


def apply_ops(ops, dirs):
    """Do the file operations of merge() (after the JSON files are written)."""
    for op in ops:
        d = dirs.get(op[1])
        if d is None:
            continue
        if op[0] == "delete":
            try:
                os.remove(os.path.join(d, op[2]))
            except FileNotFoundError:
                pass
        elif op[0] == "move":
            if os.path.exists(os.path.join(d, op[2])):
                os.replace(os.path.join(d, op[2]), os.path.join(d, op[3]))
        elif op[0] == "rename":
            target = os.path.join(d, op[3])
            os.makedirs(os.path.dirname(target), exist_ok=True)
            os.replace(os.path.join(d, op[2]), target)
        elif op[0] == "relabel":            # v3: d is the race history file
            relabel_history(d, op[2], op[3])


def stamp(now=None):
    t = datetime.datetime.fromtimestamp(now, datetime.timezone.utc) if now else \
        datetime.datetime.now(datetime.timezone.utc)
    return t.strftime("%Y%m%dT%H%M%SZ")


def backup_folder(root, src, dst, now=None):
    """data/member-moves/<UTC time>-<FROM>-<TO>/, a new name if taken."""
    base = os.path.join(root, f"{stamp(now)}-{src}-{dst}")
    p, n = base, 2
    while os.path.exists(p):
        p, n = f"{base}-{n}", n + 1
    return p


def log_row(path, c, folder, how, now=None):
    """One JSON line per move: time, FROM, TO, counts, backup folder."""
    row = dict(time=stamp(now), version=VERSION, how=how, backup=folder,
               counts={k: v for k, v in c.items() if k not in ("from", "to", "username")},
               **{"from": c["from"], "to": c["to"]})
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "a") as f:
        f.write(json.dumps(row, sort_keys=True) + "\n")
    return row


# --- CLI (offline, CC stopped) ----------------------------------------------

def load(path, default):
    try:
        return json.load(open(path))
    except FileNotFoundError:
        return default


def save(path, data, mode=None):
    tmp = path + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode or 0o644)
    with os.fdopen(fd, "w") as f:
        json.dump(data, f, indent=1, sort_keys=True)
    if mode:
        os.chmod(tmp, mode)
    os.replace(tmp, path)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    d = "data"
    if "--data" in argv:
        i = argv.index("--data")
        d = argv[i + 1]
        del argv[i:i + 2]
    saves_dir = None
    if "--saves" in argv:
        i = argv.index("--saves")
        saves_dir = argv[i + 1]
        del argv[i:i + 2]
    saves_dir = saves_dir or os.path.join(d, "saves")
    a = [x for x in argv if not x.startswith("--")]
    apply = "--apply" in argv
    if len(a) != 2 or not all(x.isdigit() for x in a):
        sys.exit(__doc__)
    src, dst = int(a[0]), int(a[1])
    paths = {k: os.path.join(d, v) for k, v in FILES.items()}
    if not os.path.exists(paths["members"]):
        sys.exit(f"no {paths['members']}: run in the rr3 folder or give --data")
    if "--no-running-check" not in argv and os.system('pgrep -f "rr3_cc_[s]erver.py" >/dev/null') == 0:
        sys.exit("rr3_cc_server.py is running: use POST /prr/api/member/move, or stop it first "
                 "(it would overwrite these files)")
    defaults = {"members": None, "times": {}, "usernames": {}, "mail": {},
                "friends": {"friends": [], "requests": []}, "secrets": {}, "ghosts": {"slots": {}, "ghosts": {}}}
    state = {k: load(p, defaults.get(k)) for k, p in paths.items()}
    have_saves = os.path.isdir(saves_dir)
    if have_saves:
        state["saves"] = {k: load(os.path.join(saves_dir, v), None) for k, v in SAVES_FILES.items()}
        if state["saves"]["site"] is None:
            state["saves"]["site"] = {"members": {}}
    try:
        check(state, src, dst, saves_dir if have_saves else None)
    except Refused as e:
        sys.exit(f"{e} (nothing written)")
    before = copy.deepcopy(state)
    history = os.path.join(d, HISTORY_FILE)
    c, ops = merge(state, src, dst, saves_dir if have_saves else None,
                   history if os.path.isfile(history) else None)
    print(f"rr3_member_move.py v{VERSION} " + ("APPLY" if apply else "DRY RUN") + f": member {src} -> {dst}")
    for line in describe(c):
        print(line)
    if not apply:
        print("nothing written (add --apply)")
        return 0
    dirs = {"ghosts": os.path.join(d, "ghosts"), "saves": saves_dir, "history": history}
    changed = [k for k in FILES if state.get(k) is not None and state[k] != before.get(k)]
    s_changed = [k for k in SAVES_FILES if have_saves and state["saves"].get(k) is not None
                 and state["saves"][k] != before["saves"][k]]
    files = [paths[k] for k in changed] + [os.path.join(saves_dir, SAVES_FILES[k]) for k in s_changed]
    folder = backup_folder(os.path.join(d, BACKUP_DIR), src, dst)
    n = backup(folder, files + op_paths(ops, dirs), d)
    for k in changed:
        save(paths[k], state[k], 0o600 if k in PRIVATE else None)
    for k in s_changed:
        save(os.path.join(saves_dir, SAVES_FILES[k]), state["saves"][k])
    apply_ops(ops, dirs)
    log_row(os.path.join(d, LOG_FILE), c, folder, "cli")
    print(f"backup: {n} file(s) in {folder}")
    print("done")
    return 0


if __name__ == "__main__":
    sys.exit(main())
