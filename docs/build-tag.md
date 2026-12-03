# Build tag in game: `14.0.1 [PRR b43-alpha]` (summary)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

The Settings screen shows `Real Racing 3 14.0.1 [a527]`. `tools/rr3_build_tag.py`
replaces the part in brackets, the game's own build number, with our build
tag, so you can see which build is installed:

```
Real Racing 3 14.0.1 [PRR b43-alpha]
```

RR3's own version, `14.0.1`, stays as it is. The same text goes to the
Cloudcell server in almost every sync (subsync 68,
`RealRacing3/14.0.1 [PRR b43-alpha]`), so the server log can show each
player's build. The tag is a label, not protection: anyone who edits the
library can change it.

## The tag

`PRR bNN-CHANNEL`: `bNN` is the build's own number in
`tables/builds.csv`, and `CHANNEL` is one of the
channels below. iOS builds use `i` instead of `b` (`PRR i01-alpha`,
`ios/tools/rr3_ios_build_tag.py`, confirmed on an iPhone 2026-11-04; the servers accept it from
`rr3_build_policy.py` v1.2 / CC v5.33 / MP v0.20, issue #299). Channels:

| Channel | Who gets it | Where |
|---|---|---|
| `alpha` | dev team only | quick test builds, off GitHub (Discord, PCs) |
| `beta` | open testing | devel's site (`content.example.org` or `rr3-assets.example.org`) while the repo is private |
| `stable` | everyone | devel's site while the repo is private; confirmed in game, no open bug issue against it |
| `support` | selected support players | distributed directly to those players |

The tag is part of the library, so a new channel means a new md5 and a new
build number: the same code goes b43-alpha, then b44-beta, then
b45-stable. Each has its own `builds.csv` row. Build numbers replace the
old `MAJOR.MINOR.PATCH` versions ([builds.md](builds.md)).

## Use

Run it as the last step of a build, before `rr3_build.py add`:

```sh
python3 tools/rr3_build_tag.py patch in.so out.so --channel alpha
python3 tools/rr3_build_tag.py check out.so          # patched (build tag [PRR b43-alpha])
```

`--build` defaults to the next free number in `builds.csv`, the number
`rr3_build.py add` will give the library. `--build b43` sets it by hand.
To move a build to another channel, re-tag its library (a new build).
`--restore` puts the game's own build number back.

**Status:** in every build since b43; **confirmed in game** (Settings shows
the tag on b48 and b50, the server logs it: `tables/builds.csv`, #202
closed). [Details](details/build-tag-details.md).
