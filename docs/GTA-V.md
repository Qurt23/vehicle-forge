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

## Import

1. Choose **File → Import GTA V Vehicle**, then a RAR, ZIP, OPEN dlc.rpf or mod directory.
2. Select the model and edition. The list uses YFT resource versions, not folder labels.
   For ambiguous duplicates select an individual DLC. Keep vehicles.meta,
   handling.meta and associated YTDs together. Optional shared textures must
   come from authorized local inputs.
3. Review the project under the local VehicleForge Projects directory. Replace
   game label tokens with display names and enter authorship and license details.
   Review the Build log for missing textures. Inspect wheel anchors, materials,
   lights, seats and model identity before compiling. Save any adjustments.
4. Use the standard native prerequisites and Compile + Install. Choose distinct
   identifiers if installing both editions of one model. Stock ID checks still apply.

## Conversion limits

- Selects the highest available drawable in the preferred high fragment. Studio
  generates three new LODs. Source lower tiers are not reproduced exactly.
- The GLB represents the bind pose, hierarchy and joint pivots. Skinned triangles
  are grouped by dominant joints. This is a rigid approximation. Wheels can use
  shared left/right drawables and separate axle meshes. Check the preview and
  select native wheels if necessary.
- Diffuse and bump images use the top mip. UV sets 0 and 1 are retained.
  Paint, glass and lamp shaders are approximated with glTF materials and the
  existing SDK classifiers. Missing shared textures, tint channels, decals and
  complex shaders can change appearance. Check lighting manually.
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
