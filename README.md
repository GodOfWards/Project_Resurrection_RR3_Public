# Project Resurrection: Real Racing 3

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Notes, tables and tools for understanding and modifying Real Racing 3
(Android v14.0.1, with iOS and PC port work), and for running your own
servers for it.

This repository holds only Project Resurrection's own work. It has none of
EA's files: no game library, no dex, no game data, no saves, no keys. The
tools read what they need from your own copy of the game (your APK, your
`libRealRacing3.so`, your files).

This tree is made by an export from the project's working repository, so
it is replaced as a whole at each release.

## Host your own server

Want to play with your friends on a server you run yourself? Start with
the quick start in [docs/self-host.md](docs/self-host.md#quick-start):
one Linux PC, Tailscale, and your own build of the game, made from our
latest APK. You need your own copy of the game: nothing from EA is in
this repository.

## Where to start

- [docs/README.md](docs/README.md): one guide per feature (summary + details).
- [tools/README.md](tools/README.md): the scripts. Run them from the repo root
  (`python3 tools/NAME.py ...`); their tests are in `tools/tests/`.
- [docs/repoint.md](docs/repoint.md): point a patched lib at your own servers.
- Host your own server: [docs/self-host.md](docs/self-host.md) (Tailscale for
  friends, a public server or LAN only), step by step.
- [analysis/](analysis/): research notes. [tables/](tables/): data tables.
- [ios/](ios/README.md) and [pc_port/](pc_port/README.md).

Hosts in this tree are placeholders (`*.example.org`); a self-hosted build
always uses your own names.

## Structure

```
docs/       Guides, one summary + one detailed doc per feature
tools/      Python tools that make the edits and patches, and the servers
tables/     Lookup tables built from game data
analysis/   Research notes
ios/        iOS work
pc_port/    PC port work (GPL-3.0)
```

## License

Copyright (C) 2026 the Project Resurrection contributors.

The tools and documentation in this repository are free software: you can
redistribute them and/or modify them under the terms of the GNU General
Public License as published by the Free Software Foundation, either
version 3 of the License, or (at your option) any later version. See
[LICENSE](LICENSE) for the full text.

They are distributed in the hope that they will be useful, but WITHOUT ANY
WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS
FOR A PARTICULAR PURPOSE.

This license covers only Project Resurrection's own work. Real Racing 3,
its game files, data, artwork and trademarks belong to Electronic Arts and
are not covered by it, and none of them are included here. Project
Resurrection is not affiliated with, endorsed or supported by Electronic
Arts.
