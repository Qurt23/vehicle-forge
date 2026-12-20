# Changelog

## Unreleased · Studio storage and runner selection

- Choose a single [workspace](docs/WORKSPACE.md#workspace-location) for projects, builds, installed packages, references and recovery data. Optional migration verifies copies before switching and retains the originals.
- Studio remembers the manual runner target and shows conflicts with the selected executable. Missing runner and isolated game bindings now have specific recovery instructions.
- [Runner compatibility](docs/RUNNER_PROFILES.md) covers VODKA 0.7.2 through 0.8.1 and experimental PascalVODKA. Gameplay was validated on 0.7.2 and 0.8.1. Other revisions have narrower evidence.
- Startup staging detects changed package stores. A cross-drive switch keeps the live VFS swap on the runner volume.

## v0.1.0-dev.1 · Developer Preview

Desktop import, automatic wheel detection, material tools, three detail tiers, local package installation and per-vehicle handling.

Separated compilation from startup XML validation. Added a previewable support report and binary origin checks. Removed the unused image codec dependency. See [version scope, installation and recovery](docs/RELEASE.md).
