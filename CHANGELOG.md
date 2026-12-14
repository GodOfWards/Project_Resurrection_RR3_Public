# Changelog (public repository)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Kept by hand, one entry per public release (each release replaces the
whole tree). Newest first.

## Unreleased

- Camera: Horizon Tilt now also works in the bonnet views (BONNET,
  BONNET_HIGH). New data tool `tools/rr3_bonnet_tilt.py` sets their
  per-car tilt flags in `carappearances.appearances.nct`, which EA
  shipped off; `--restore` undoes it. Guide: `docs/bonnet-tilt.md`
  (public issue #2).
- First public tree made by the export tool: docs, tables, analysis,
  tools (without attestation and the updater), iOS and PC port work.
  Hosts are placeholders; EA's files and keys are not included.
