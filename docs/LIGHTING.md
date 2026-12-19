# Experimental lighting work for [#14](https://github.com/zexrox/vehicle-forge/issues/14)

Vehicle → Lighting opens the Lighting page. Select surfaces in the
viewport or tree, expand a primitive for individual connected islands, and
Ctrl-select for batch edits. Filter by function or search by material.
Choose role, tint, intensity and mask, then **Apply to selection** and save.
**Exclude** prevents automatic assignment without erasing original emission.
**Restore auto** removes the manual edit. Assignments are source-bound;
review them when replacing geometry. Preview colors are selection aids.

**XYZ anchors** opens a source-space preview. Select a group, drag an axis
or the yaw ring, assign a role or include a mesh/material primitive. Mirror
requires one counterpart. Undo and redo apply inside the dialog. Saving the
project persists preview overrides. Night darkens the scene and colored rays
show intended directions. These guides do not simulate photometric output.
Auto Configure reports candidates and compilation independently analyzes
the current source. For matched groups the compiler fits lamp anchors
using the vehicle placement matrix and converts to native X, -Z, Y.
Enable **Compile manual XYZ** to use adjusted source coordinates. A
manual displacement may not exceed 0.5 m after fitting. A matched
emitter takes priority over its cover. Unmatched regions cannot move a
joint. Role and yaw edits inside the XYZ dialog are preview-only.

The joint translation is computed relative to the donor parent. Local,
inverse bind and available world transforms move together, including the
glass child. This moves the rig anchor. Native captures still show an
offset between the light point and mesh on Kestrel. Do not rely on XYZ
to aim or move a projected beam.

## What is written

The compiler resolves node instances in the configured orientation (front
is negative Z), partitions disconnected triangles by side and end within
a primitive, and looks for unique matching joints by name. Ambiguous regions
keep their previous binding. Existing wheel and window paths take precedence.
Lamp sections retain source triangles across LODs to avoid collapsing thin
surfaces. Preflight compares active joint sets across levels and checks the
glass shader and parent for covers. A matching joint does not prove a
functioning emitter. Missing groups are allowed on existing projects.

## Native evidence, build 1.0.2.1

The local Phoenix primary drawable was inspected via its active level/model
tables, material slots and per-vertex joint IDs (stream descriptor slot 8).
High and medium group headlight, high beam, brake, tail, reverse and
indicator joints under shader 03b27476. Their glass children use 389206d1.
Base combines lamp and body geometry under 476ac73a and retains a subset
of covers. The general glTF emission shader 5a693bbe is absent from base.
It is not a verified state-driven headlamp shader. The inspected high
lamp declaration contains channels 0, 4, 9, 20, 24–26, 28–31 and 33.
Their state and texture-mask semantics are unresolved. Do not copy arbitrary
vertices or replace shader IDs in isolation.

Vise Forge exposes group commands in plugins/vise-menu/src/scarlett_runtime.hpp.
Those commands alone do not describe the vehicle's emitter layout. No
projector, damage map, or dynamic material transition is authored here.
Compare against an unmodified donor at night, including off, low, high,
brake, reverse, indicators and hazards. Check road illumination separately
from lens brightness, then repeat at each viewing distance and after damage.
Do not infer any of these results from model validity.

## Shared diffuse atlases

When no white emitter is identified, eligible bilateral front regions can
use neutral diffuse highlights to select connected islands. Do not sample
the highlight threshold again as an emission texture. The Audi test source
had no emission channel, and only 242 of over 7,500 sampled vertices per
side survived the old mask. A split-side native test on two imports showed
visible white strips on the geometry-masked side but not on the side with
the old mask and an adjusted cover. Final night captures showed both sides
on both imports. This tests static appearance, not switching or beam aim.
The original diffuse atlas is retained. The distant base shader has no
equivalent emission slot. Inspect false positives and use manual assignments
for ambiguous geometry.

## Rear surfaces (experimental)

The compiler and Lighting page evaluate rear islands in oriented vehicle
space. Color factors and UV samples inform the red classification. An
uncolored strip behind an assembly with red glass is a weaker indication,
so inspect these suggestions before relying on them. Expand a combined
mesh to inspect individual assignments. Exclude a false positive, or use
Restore auto to remove an override. A high center strip is a brake
candidate, not proof of a separate third brake circuit.

Automatic tail materials emit statically where supported. Automatic brake
candidates retain source appearance and may bind a unique brake joint.
Preview braking is a Studio simulation. A manual Brake assignment with
intensity, tint and mask writes static emission, not a brake switch.
Do not infer two independent gains from one shared surface.

A split-side test using local native rear shader and joint data on
imported geometry showed individual points changing during braking,
without reliable illumination across the selected surface. That diagnostic
binding is not used in the compiler. Shared-surface switching, third brake
activation, lights-off behavior and distant emission remain unverified.

### Rear atlas and binding checks

For neutral rear lamp atlases with red lens evidence, the compiler uses
the front LED UV coverage test instead of an individual width cutoff.
Dark backing strips can be wider than every bright vertical segment.
Selected islands keep the source diffuse texture and a separate emission
slot. The rear lens heuristic is not proof of function. Check white reverse
segments on shared atlases, especially where there are no role labels.

In the 1.0.2.1 reference, left stop and position groups under 03b27476
each had 501 vertices. The vertex-value multisets matched for every
stream except position, joint and auxiliary slot 17. This does not
establish a shader switch. A comparison of imported surfaces with
5a693bbe showed suppressed emission on the tail joint and persistent
emission on the brake joint after release. Automatic position emitters
therefore retain the ordinary body binding independently of the rig
anchors. No extra light sources or brake-intensity override are generated.
Manual assignments retain the existing joint behavior.
