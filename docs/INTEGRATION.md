# Windows source preview · integration checks

[Quick Start](QUICK_START.md) · [Compatibility](RUNNER_PROFILES.md) · [Roadmap](../ROADMAP.md) · [Progress](progress/report.md)

## Local evidence

The integration run used a separate library, approved local inputs and the included Windows encoder. Only the project fixtures and examples are in the source tree. No additional application, compiler toolchain or diagnostic plugin is required by these changes.

| Check | Result | Boundary |
|---|---|---|
| Inputs | Legacy ZIP, Enhanced OPEN RPF and GLB projects, 1,044 to 975,025 source triangles, 6 to 55 materials | A separate converted variant was inspected without installing a duplicate. Missing same-edition shared maps were reported for one Enhanced input. |
| Geometry | Seven packages, three resource tiers per package, 28 populated internal levels across Phoenix and Deviant | Source sections, shader slots, steering where bound and independent wheel owners were checked. Retained donor windows were counted separately. |
| Wheels | The same coupe was built with donor and imported assemblies. Imported discs and wheels used the rotating joint. Calipers had separate owners. | Joint ownership cannot demonstrate motion, brake fit under load or tyre contact. |
| Library | Seven distinct IDs, 38 staged files, 327 original identities. Four removal and reinstallation cycles and an update reproduced the startup index. | These are prepared resources. A new play session remains necessary. |
| Capacity | The mixed-donor metadata allocator accepted 18 synthetic entries and rejected 67 at a fixed pool. | Entry count alone cannot predict available space. Neither set was played. |
| Editor | 50 project changes with real Windows OpenGL frames. Only the active source buffer, part list and sampled vertex array remained reachable between cycles. | A short run cannot exclude long-session leaks. Immediate draw timing is independent of native game frame time. |

## How to reproduce

1. Preserve a baseline using the same machine, input hashes, project settings, donor files and encoder. Record discovery, conversion, import analysis, build stages and peak working set independently.
2. Open several projects in succession. Compare **Source** with fitted views. Include mirrored instances, disconnected trim, missing maps and partial wheel families. Check both steering and suspension anchors on every compiled tier.
3. Compare the package manifest, per-tier conversion report, native compatibility output and the generated files. For unchanged input, check for byte differences after performance changes. Keep project paths and reports private.
4. Install, replace, remove and reinstall in a dedicated library. Verify identities, duplicate protection, staged file hashes and stock metadata. Repeat with a warm cache. Use synthetic fixtures for invalid links, interrupted writes, locked files and damaged cache entries.
5. For gameplay, use an approved adapted host and record the precise component set and route. Compare equivalent scenes with identical settings and warm caches. Check entry and exit, wheel direction, suspension, steering, lamp states, contacts, damage, glass and LOD transitions. Record frame times and memory separately with one and several active vehicles.

## Interpretation

On one Windows host, the median time to decode the large Enhanced geometry streams fell from 626 to 335 ms over three samples per state. One Legacy build took roughly 27 seconds in both runs. Its complete native output was byte-identical. Fitted previews now do more work to keep connected geometry and use a background task. These observations are local measurements. They establish neither a universal speedup nor in-game performance.

The stock collision envelope is still inherited. No new donor category, dynamic deformation, visual acceptance or unrestricted redistribution is implied. [Architecture](ARCHITECTURE.md) explains the static checks.
