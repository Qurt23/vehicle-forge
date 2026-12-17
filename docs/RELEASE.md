# Developer review 0.1.0-dev.1

| Runner | Historical private gameplay | Developer Preview status | Current source build evidence |
| --- | --- | --- | --- |
| LARP City | PASS | Experimental | Current pairing not tested in gameplay |
| Vodka 0.7.2 | PASS | Validated reference for the workflow below | Fresh ABI-1 pairing spawned and seated the driver in Kestrel. Driving was confirmed in the isolated game session. All 327 stock models and Kestrel were valid after restart and again after spawning. |
| Vodka 0.7.7 development | Not tested | Experimental | Patch applicability checked on commit `6a4f304` |

The historical console reference profile identifies LARP City. Existing profile keys and user labels stay valid. A family name alone does not grant startup capabilities. Check the exact host fingerprint, adapter ABI 1, title build 1.0.2.1 and component fingerprints. The recognized stock Vodka executable lacks synchronous notification. Its adapter-enabled variant is part of the same family.

## Local preparation

Select an authorized local title build 1.0.2.1 with the matching `levels.rpf` and `packs.rpf`. Independent handling also requires the matching `data.rpf`. The compiler prepares the verified component catalog prefix. Compile + Install and startup assembly also require the original startup XML from an authorized export. SixNG is optional. Its indexed output can be selected with `VEHICLE_FORGE_SIXNG_OUTPUT`. A verified loose XML can be selected under **Advanced**. Prepare the external VISE headers and profiles for the local native build and use a separate game copy for runner testing. See [resource preparation](RESOURCES.md).

## Contributor checks

Use a fresh checkout and an empty local configuration. Record the commit, tool versions, passed and skipped tests and the exact offline or native scope. Test missing inputs and an incompatible executable before reporting startup support. Keep generated caches, full logs with local paths, private packages and game inputs out of contributions.

This Developer Preview is source only. The initial reference target is Vodka 0.7.2 with startup ABI 1 on title build 1.0.2.1. Vodka 0.7.7 and LARP City remain experimental and are outside the initial gameplay acceptance scope.

The fresh local build used the Vehicle Forge workflow at `a0ac8ff` and Vise Forge at `171772a`. Kestrel's independent handling key `285556f0` was verified in the staged catalog and startup binding. The native startup log confirmed registration of the add-on handling resource. The serialized engine-inertia value was 0.30 for Kestrel and remained 0.165 for Phoenix. This validates the independent-handling package and its use in the driving session. Live numeric parameter readback and comparative driving measurements remain outside this acceptance.

## Installation, verification and recovery

Start with the [Windows build](BUILD.md) and [first steps](GETTING_STARTED.md). Keep a separate clean checkout and install directory for each candidate. There is no approved installer. Back up local projects, settings, package library and runner configuration separately before upgrading. Keep prior binaries and their manifests together. Never merge DLL directories across versions.

The offline path covers synthetic fixtures. The existing private reference covers five individual adjustments on Vodka 0.7.2 only, namely mass, braking force, steering lock, engine inertia and suspension raise. No public comparative measurements are certified. Other handling fields, dynamic unloading, complete entity deletion and rendering parity across arbitrary imports remain outside verified coverage.

If a profile is unavailable, compare exact build and component fingerprints and prepare the local profiles again. If the installed list is stale, stop the host and rebuild the session before retrying. Do not copy game inputs out of another developer's cache. To roll back, stop the session and restore the whole prior matched set using the runner backup. Retain user data unless deliberately retiring it.

Contributors can start with an offline test, a keyboard accessibility check or a reproducible synthetic compatibility case. Use [the contribution guide](../CONTRIBUTING.md) and specify whether the result was an offline check or gameplay.
