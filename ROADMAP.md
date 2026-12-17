# Roadmap

Vehicle Forge leads Studio setup, imports, compilation and package management. Coordinate runtime and menu changes with Vise Forge. See the [companion roadmap](https://github.com/zexrox/vise-forge) and [contributor guide](CONTRIBUTING.md).

[Open issues](https://github.com/zexrox/vehicle-forge/issues) · [P0 issues](https://github.com/zexrox/vehicle-forge/issues?q=is%3Aissue%20is%3Aopen%20label%3A%22priority%3A%20P0%22) · [Good first issues](https://github.com/zexrox/vehicle-forge/issues?q=is%3Aissue%20is%3Aopen%20label%3A%22good%20first%20issue%22)

## Available today

Studio imports GLB/glTF, provides offline editing, prepares verified local 1.0.2.1 resources using the integrated SixNG reader, and compiles and installs native vehicle packages. The Vodka 0.7.2 ABI-1 reference passed registration, spawning and driving. The current preview ships as source.

## P0 — Accessibility, compatibility and stability

P0 is the immediate development focus. Work on later priorities can proceed in parallel when it does not disrupt P0.

- Make both tools usable by non-technical users with a guided setup wizard, ready-to-use builds and installers, automated dependency detection and installation, and straightforward updates.
- Build on the local package workflow with one-click installation and removal, a lightweight mod manager, automatic package compatibility checks, backups and rollback.
- Improve automatic title and runner detection, qualify newer runners and title builds, standardize runtime integration and reduce runner-specific dependencies.
- Improve crash prevention, recovery, diagnostics, actionable errors, resource preparation and cache management. Pursue safe installation that leaves original game files untouched.
- Strengthen reproducible local builds and automated regressions. Use synthetic fixtures for portable checks and clearly separate native validation.

## P1 — Vehicle importing and asset processing

- Support direct GTA V vehicle conversion from YFT and YTD for both add-on and replacement sources. Expand format support across FBX, OBJ, glTF and DAE, including more Blender and Sketchfab exports.
- Improve material and texture classification and assignment, native shader conversion, and recognition of paint, glass, chrome, rubber, plastic and emissive surfaces. Improve transparency, reflections and material rendering. Recognize normal, roughness, metallic and other texture maps.
- Detect wheels, skeletons and components more reliably. Improve automatic scale, orientation and pivot correction, mesh validation, repair and optimization, and generated LODs.
- Improve texture compression and optimization, multiple UV channels, batch imports, visual material and component editing, and complex or high-detail model support.

## P1 — Core modding infrastructure

- Version the vehicle add-on format and dependency model. Improve model ID and resource conflict checks, large-library support, stable SDK and runtime APIs, native metadata generation, and compilation, streaming and resource reliability.
- Expand vehicle templates to motorcycles, trucks, buses, boats and specialized vehicles. Improve handling and vehicle property editing, skeleton and seating configuration, identity and localization, and workflows for editing or replacing existing vehicles.
- Explore independent custom vehicle audio and collision and damage authoring. Improve live debugging and iteration. Dynamic registration and removal without restarting require native lifecycle research.

## P2 — Advanced vehicle customization

- Explore tuning and upgrade parts, custom engine, exhaust and horn sounds, lights and indicators, dashboard instruments, animated components, liveries and paint.
- Expand suspension, wheels, tires, steering-wheel and seating adjustments, armor and bulletproofing, doors, trunks and hoods, convertible roofs and trailers.
- Investigate improved interiors, particles, advanced physics and drivetrain editing, vehicle extras and special abilities. Develop interactive 3D previews, visual collision and skeleton editors, and performance profiling as the relevant contracts are verified.

## P3 — Ecosystem and community

- Explore a community mod browser and distribution platform, easier vehicle package sharing, reusable vehicle and material templates, and a community-maintained runner compatibility database.
- Explore plugins, scripting, Blender integration and dedicated export tools. Improve tutorials, shared reverse-engineering notes, contributor onboarding, community compatibility testing and multilingual support.
- Research compatibility with a future official PC version when it can be tested. Research native add-ons beyond vehicles, including objects, weapons, clothing, characters and map assets.

Ready-to-use distribution, additional asset formats and advanced native authoring are goals. Support depends on verified implementation, authorized inputs and applicable distribution rights. See the [release notes](docs/RELEASE.md) for validated configurations. GitHub Issues tracks current tasks and priorities.
