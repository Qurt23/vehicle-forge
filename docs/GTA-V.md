# Experimental GTA V vehicle import

Use only trusted mods you have permission to convert. The generated GLB contains
model and texture data. Keep it, the project and any packages private unless
their licenses explicitly allow sharing. No game installation, keys or online
service are used to read OPEN mod DLCs.

## Local reader setup

Start with the normal [Windows source setup](BUILD.md). Install the .NET 8 SDK
and runtime. Use Windows tar with RAR support, or unpack the mod yourself.
Build the optional helper from the Vehicle Forge repository root with a separate
local checkout of [CodeWalker by dexyfex](https://github.com/dexyfex/CodeWalker).

```powershell
git clone https://github.com/dexyfex/CodeWalker.git ../CodeWalker
git -C ../CodeWalker checkout --detach 485d56bec00262ed7fa472261cce7bbc6202b96e
dotnet build tools/gta5/Read.csproj -c Release "-p:CodeWalkerRoot=$(Resolve-Path ../CodeWalker)"
```

This builds the local reader against CodeWalker.Core and its SharpDX dependencies.
Keep upstream notices and observe their terms. No upstream code or compiled
dependencies are included here. Do not redistribute the helper build output.
The existing GLB path needs no .NET or CodeWalker installation.

The pinned [upstream notice](https://github.com/dexyfex/CodeWalker/blob/485d56bec00262ed7fa472261cce7bbc6202b96e/Notice.txt)
credits dexyfex and third-party authors. Its individual MIT and GPL notices
do not establish a blanket redistribution license for CodeWalker.Core.
Keep that checkout separate. This repository contains only the helper source.
Use the upstream project reference with SharpDX and SharpDX.Mathematics 4.2.0
restored by NuGet. No prebuilt DLL, game key or mod asset is needed from a
Vehicle Forge maintainer.

## Lighting compatibility

Reimport GTA V models converted by earlier Studio versions if their original
lamp IDs or colors are missing. Some early converted GLBs contain only neutral
emissive factors, even when the YFT defines red or amber lights. Studio warns
when it detects this old representation. The current reader preserves the
source's normalized diffuse/emission tint, scalar emissive multiplier and light
channel. GLB compilation shares the UV-local neutral-light qualification and
native shader calibration with the GTA V workflow. No separate lighting
compiler or model-specific color assignment is required. See [lighting](LIGHTING.md)
for current native validation and remaining dynamic-light limitations.

## Shared dictionaries

The selected DLC's model dictionary, declared TXD parents and resident
dictionary take precedence over additional dictionaries. Embedded fragment
textures are read first. For external shared resources, set this environment
variable in the PowerShell session that starts Studio.

```powershell
$env:VEHICLE_FORGE_GTAV_TEXTURES = 'D:\ModInputs\Shared;D:\ModInputs\Common.rpf'
.\tools\Start-Studio.ps1
```

Use dedicated authorized folders, YTD files or readable mod packages.
Do not point at an entire game installation. Discovery observes the same
archive limits as mod import and caps selected reader inputs at 1 GiB.
Keep same-name dictionaries unambiguous. Additional dictionaries must
match the selected resource generation. The first matching texture wins.
If a name remains unresolved, check the import log, add its supplying
dictionary, restart Studio and import again. Recompiling an existing GLB
cannot restore absent texture bytes. Runtime display textures may lack a
static equivalent.

## Import

Use **Archive or DLC package** for ZIP, RAR or OPEN RPF inputs. Discovery
also examines nested archives. For loose YFT/YTD files choose **Extracted
mod folder**. A DLC add-on can provide its own metadata and texture links.
A replacement mod may assume stock dictionaries, handling and names that
are absent from the package. Check these dependencies and give the project
a new identifier. Neither input mode installs a replacement over a stock model.


1. Choose **File > Import GTA V Vehicle (Experimental)** or drop a RAR, ZIP, OPEN dlc.rpf or extracted mod folder onto Studio. **Auto Import Vehicle** also accepts supported archives.
2. Studio opens a unique match directly. A matching high-detail fragment belongs to its base vehicle.
   Identical replacement fragments with matching dictionaries can be grouped with the add-on.
   Matching DLC editions prefer the more complete set and then Enhanced. Different handling or
   variation records can require a choice. Use the **Advanced** archive or folder option in
   **File > Import GTA V Vehicle** to choose a variant yourself. The list uses YFT resource versions.
   For ambiguous duplicates select an individual DLC. Keep vehicles.meta,
   handling.meta and associated YTDs together. Optional shared textures must
   come from authorized local inputs.
3. Open the converted project from the vehicle library using its **GTA V** filter. **Material Preview** uses the converted GLB, including any missing-map fallbacks. Use **Texture log** for warnings. It approximates native rendering. See [shared dictionaries](#shared-dictionaries) for recovery.
   Review the project under the local VehicleForge Projects directory. Replace
   game label tokens with display names and enter authorship and license details.
   Review the Build log for missing textures. Inspect wheel anchors, materials,
   lights, seats and model identity before compiling. Save any adjustments.
4. In **Wheels & Suspension > Wheel Source**, choose **Use imported wheels** for four
   separate wheel roots or **Use donor wheels** for the native wheel assemblies. The latter
   hides imported wheels. Enable source guides to see hub positions and estimated dimensions.
   Final donor rims are supplied in-game. Compatibility recovery requires donor wheels.
   Reimport older conversions to recover missing source geometry.
5. Use the standard native prerequisites and Compile + Install. Choose distinct
   identifiers if installing both editions of one model. Stock ID checks still apply.

## What to verify in-game

Compare both wheel modes on the same vehicle. Check for extra rims on both sides, front and
rear axle fit, tyre contact, steering at both locks, reverse rotation and suspension over a bump.
Move the camera back through the LOD transitions. Check paint, glass and lights in daylight
and at night. A passing build verifies rigid wheel bindings, not runtime attachment choices.

## Conversion limits

- Selects the highest available drawable in the preferred high fragment. Studio
  generates three new LODs. Source lower tiers are not reproduced exactly.
- The GLB represents the bind pose, hierarchy and joint pivots. Skinned triangles
  are grouped by dominant joints. This is a rigid approximation. Wheels can use
  shared left/right drawables and separate axle meshes. Check the preview and
  select native wheels if necessary. A single shared wheel can serve the other axle only
  with matching front and rear scales and matching physics disc dimensions. Separate
  front and rear meshes keep their own geometry. The experimental Deviant profile still
  requires native wheels.
- Diffuse and bump images use the top mip. UV sets 0 and 1 are retained.
  Paint, glass and lamp shaders are approximated with glTF materials and the
  existing SDK classifiers. Missing shared textures, tint channels, decals and
  complex shaders can change appearance. Check lighting manually.
  Ordered palette indices, shader controls, source vertex masks and collision bounds are
  retained as source metadata. A palette index does not specify a display colour without
  its matching palette. General dynamic paint, clear coat and per-channel masks still
  lack a verified native mapping. Specular falloff is converted to approximate roughness.
- The texture helper now handles the seventh 4 KiB tail level in portrait BC3 and BC5
  textures. It checks the last compressed block after packing alongside the earlier
  levels. Rebuild the encoder when updating an older development checkout.
- Seat joints are preview hints. The compiler retains its existing steering,
  seat, animation, lighting, glass and collision limitations. GTA V collision,
  damage, door scripts and skinning are not copied into the game.
- Independent handling uses the SDK donor. Only mass within the compiler's
  bounds is imported automatically. Other source values remain reference data.
  Only recognized class symbols are mapped.
- No encrypted archives, arbitrary scripts or mod installers are executed.
  Archive limits are 512 MiB per member, 2 GiB cumulative expanded input
  and eight nesting levels. Select a smaller extracted folder if needed.
  The external binary parser is not sandboxed. Never import untrusted files.

## Lighting and migration

The converter splits emissive triangles using the GTA V light-function byte
in vertex color alpha. It preserves diffuse UVs and colored maps. Neutral
headlight and front auxiliary masks get separate grayscale emission images,
including when they share an atlas with indicators. The existing Lighting
tab and material overrides still take precedence. Ambiguous channels,
unassigned brake lights and runtime intensity changes need visual review.
This does not implement a dynamic brake-light shader.

Reimport older GTA V sources into a new project for channel data and texture
resolution. Preserve the old project and transfer custom edits deliberately.
Existing GLB projects do not require migration.

## Initial local validation

Both Legacy and Enhanced resources from two independent mod archives converted
to GLB. The native run used the Legacy Urus SE and Enhanced Fortuner together
with the existing GLB Kestrel on Vodka 0.7.2 ABI-1. All 330 models passed the
registry check. Both imports spawned, were entered and drove. Contact with props
and another vehicle did not crash the session. This is a smoke test only.

The tested builds used the default donor class before the class-symbol mapping
was added. Both had private handling records, one with an in-range mass.
The game labels were edited for the test. Some shared textures were absent.
The Urus showed a purple tint on some lamps, and neither model had unambiguous
breakable window matches. Exact wheel fit, articulated panels, independent
per-light transitions, physics parity and sustained crash resistance remain
unverified. Do not infer native coverage of the other editions from GLB conversion.

### Follow-up on Vodka 0.7.2 ABI-1

A fresh conversion of a Legacy SUV, an Enhanced SUV and a previously unseen
Skyline R33 ZIP ran alongside the GLB Kestrel. The Skyline package had both
FiveM and DLC layouts. The DLC import needed no model edits. The registry
reported all 327 original models and four add-ons valid across a restart.
All four spawned, were entered and moved. The earlier purple Urus tint was
absent in the sampled views. These checks do not certify every light state,
seat or wheel alignment. Missing shared dictionaries still affect appearance.

**Collision stability is unresolved.** The Skyline drove after vehicle contact.
One session stopped rendering on a subsequent teleport. A separate session
ended with an access violation at title RVA `0x1C3A4DE` after reversing
Kestrel into the Skyline. Timing alone does not identify a faulty asset or
establish that the impact caused the exception. Damage physics, breakable
glass and panel articulation remain experimental.

A third session repeated Kestrel reversing into the Skyline without a return
teleport. Kestrel rolled over and the session continued. This did not reproduce
the fault or explain the previous crash.

### Collision comparison

The isolated access violation at `0x1C3A4DE` was not reproducible in the
follow-up runs. For the control, the public compiler at `7db6274` consumed
the same intermediate GLBs and project settings as `daa3b96`. The control
also survived Kestrel reversing into the Skyline. Handling and vehicle-info
files matched for all four vehicles. Kestrel fragments matched byte for byte.
Skyline differences across the three tiers were confined to rear lamp joint
transforms. Neither a fix nor a pre-existing runtime fault has been established.

Track [import compatibility](https://github.com/zexrox/vehicle-forge/issues/12),
[collision fit](https://github.com/zexrox/vehicle-forge/issues/16) and
[damage and detachment](https://github.com/zexrox/vehicle-forge/issues/24)
separately. These links do not attribute the crash to either subsystem.
