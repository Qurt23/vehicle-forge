# Roadmap

Vehicle Forge owns Studio, the compiler and package preparation. Vise Forge owns the host adapter and in-game workflow. Coordinate changes to the package and startup contracts in both projects. [Vise Forge roadmap](https://github.com/zexrox/vise-forge/blob/vise-forge/ROADMAP.md) · [Contributor guide](CONTRIBUTING.md)

[Open issues](https://github.com/zexrox/vehicle-forge/issues) · [Open P0 issues](https://github.com/zexrox/vehicle-forge/issues?q=is%3Aissue%20is%3Aopen%20label%3A%22priority%3A%20P0%22)

## Available today

Studio imports GLB/glTF, provides offline editing, prepares verified local title 1.0.2.1 resources, and compiles and installs native packages. The Phoenix-based compiler supports independent add-on identities and five editable handling values. The public-source Kestrel acceptance verified registration, spawning, entry and driving on VODKA 0.7.2 ABI-1. The current Kiri ’86 example passed registration, spawning and driving on VODKA 0.8.1. The current preview ships as source. [Acceptance and test limits](docs/RELEASE.md)

## P0 — Native vehicle functionality

**First milestone:** A GLB-built independent add-on behaves like a stock GTA VI vehicle in the essential scenarios below. Check the same vehicle in an authorized offline session and retain a stock vehicle as a control. Report fixture coverage, compilation, native entry and observable behavior separately.

| Work | Native acceptance |
| --- | --- |
| [Skeleton, articulation and seating](https://github.com/zexrox/vehicle-forge/issues/13) | Doors, hood and trunk open and close correctly. Normal entry and exit animations use the intended seat and entry markers. Component and bone mappings stay consistent across LODs. |
| [Lamps and emissive states](https://github.com/zexrox/vehicle-forge/issues/14) | Headlights, high beams, tail lamps, brake lamps, indicators, hazards and reverse lights synchronize illumination and emissive materials with the native vehicle state. |
| [Steering, wheel animation and suspension](https://github.com/zexrox/vehicle-forge/issues/15) | The steering wheel and road wheels move correctly, and the suspension compresses and rebounds over a repeatable obstacle. |
| [Material and texture recognition](https://github.com/zexrox/vehicle-forge/issues/11) | Classification and manual overrides remain stable. Paint, glass transparency, reflections and texture bindings render correctly through lighting and LOD changes. |
| [Collision fit](https://github.com/zexrox/vehicle-forge/issues/16) | Check contact, ground clearance and entry clearance. Report incompatible geometry before installation. |
| [Additional donor support](https://github.com/zexrox/vehicle-forge/issues/17) | Verify one additional non-Phoenix passenger-car donor while its original vehicle and the Phoenix-based path remain usable. |
| [Spawn, entry and retirement](https://github.com/zexrox/vise-forge/issues/5) | Spawn and drive the add-on, exit, confirm the tracked entity disappears after removal and spawn it again. Occupied and unrelated vehicles remain protected. |

## P0 — General compatibility and stability

- Qualify newer runner revisions and title builds with Vise Forge. Keep shared integration compatible with upstream VISE where possible, and document exact tested combinations and safe rejection of unknown ones. [Host qualification](https://github.com/zexrox/vise-forge/issues/9) · [Studio readiness](https://github.com/zexrox/vehicle-forge/issues/7)
- Detect incompatible models, incomplete components, duplicate model IDs and resource conflicts before build or installation. Improve compilation and staging reliability, streaming, memory use, crash diagnostics and recovery. Preserve original vehicles, original resources and existing packages. [Package preflight](https://github.com/zexrox/vehicle-forge/issues/4) · [Cache recovery](https://github.com/zexrox/vehicle-forge/issues/5) · [Staging rollback](https://github.com/zexrox/vehicle-forge/issues/6)
- Add automated regressions for reproducible builds, updates and failure paths. Exercise stock-provider fallback with Vise Forge. [Build regression](https://github.com/zexrox/vehicle-forge/issues/8) · [VFS fallback](https://github.com/zexrox/vise-forge/issues/6)

## P0 — End-user accessibility

- Guide first-time setup, detect dependencies and runners automatically, and give a next action for unsupported inputs. Provide ready-to-use builds in the future where distribution permits. [Setup](https://github.com/zexrox/vehicle-forge/issues/1) · [Prerequisite detection](https://github.com/zexrox/vehicle-forge/issues/2) · [First-run guide](https://github.com/zexrox/vehicle-forge/issues/9)
- Work toward one-click install and removal, a lightweight player mod manager, automatic compatibility checks, and safe updates with backups and rollback. Finished add-ons should eventually be usable without the full SDK, compiler or terminal. [Package status](https://github.com/zexrox/vehicle-forge/issues/3) · [Player-only workflow](https://github.com/zexrox/vehicle-forge/issues/18) · [Vise Forge diagnostics](https://github.com/zexrox/vise-forge/issues/4)

## P1 — Complete vehicle integration

- Add independent engine audio, working dashboard instruments, native damage and deformation, breakable windows and detachable components.
- Expand handling and physics beyond the verified fields. Improve automatic component mapping, visual skeleton, material, component and collision editing, interior configuration, and LOD generation and optimization.
- Expand vehicle classes and templates to motorcycles, trucks, buses and specialized vehicles. Explore safe editing and replacement of existing vehicles.
- Improve multiple-add-on management, standardize the versioned package and session-index formats, stabilize SDK and runtime interfaces, and shorten the in-game iteration loop. [Session-index contract](https://github.com/zexrox/vise-forge/issues/7)

## P2 — Extended import and customization

- Explore [GTA V YFT/YTD import](https://github.com/zexrox/vehicle-forge/issues/12), [OBJ](https://github.com/zexrox/vehicle-forge/issues/10), FBX, DAE, Blender integration, dedicated exporters and batch importing. GLB/glTF is sufficient for the P0 reference milestone.
- Explore tuning and upgrade parts, custom liveries and advanced paint, extras and special abilities, specialized components, richer interactive previews, particle effects and advanced drivetrain customization.

## P3 — Long-term modding ecosystem

Explore a community mod browser and distribution platform, plugins and extensions, a scripting API, community vehicle and material libraries, and multilingual support. Research compatibility with a future official PC release and native add-ons beyond vehicles when appropriate inputs and interfaces are available.

Contributors can work on lower-priority issues in parallel. P0 gets the most review and validation attention. Use `research` for unsettled native contracts and keep build results separate from in-game evidence.
