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

### Point and surface isolation (1.0.2.1, experimental)

A private copy of the body lighting profile was used to vary the
per-bone scalar table (type 17d70f63, entries f142c048) between sides
(0.1 vs 20). Both rear points remained visible and additional points
appeared during braking. Projection was still present. This does not
identify a sprite or flare control. Do not zero those values or remove
the native light groups on the strength of this comparison.

On separate flat left and right brake surfaces with shader 03b27476,
sampling three fixed donor attribute sets per side still produced thin
red traces under braking that disappeared after release. Changing the
fourth byte of stream slot 1 from 7/11/23 to 6/10/22 did not produce
uniform emission. The traces alone cannot distinguish reflected light
from shader-driven emission. Neither experiment is a compiler preset.

### GPU diagnostics on Vodka 0.7.2

Build the upstream diagnostics feature with the ABI adapter's
VISE_STARTUP_SOURCE set. Without that build input, VISE can list the
vehicles but the startup bridge is absent. Check the live registration
results before treating any frame as add-on evidence.

In an airfield control frame without a spawned add-on, the GPU trace
recorded eight instanced four-vertex draws with VS 8157a974717876a9
and PS 3ded230430ee2590. These used additive blending (ONE, ONE),
depth testing without depth writes and two targets (formats 10 and 61).
This candidate was ruled out as the necessary source of the observed
points in the comparison below. The diagnostic cells sample only an 8 by 6 grid per draw.
An unchanged grid cannot rule out small light points between samples.

### Vehicle point isolation (Vodka 0.7.2, title 1.0.2.1)

Controlled on-demand captures in an isolated diagnostics build with the
same installed add-on packages and all 335 models valid on each run:

| Capture | Front | Rear | Observation |
| --- | --- | --- | --- |
| Audi, control | 4431 | 5218 | White LED strips plus four displaced points, red strips plus two points |
| Audi, PS 3ded230430ee2590 omitted | 2880 | 2606 | Both sets of points still visible |
| Audi, PS aa234683ca380edb omitted | 2647 | 3286 | Both sets of points gone, LED strips and illumination on grass visible |
| Revuelto, PS aa234683ca380edb omitted | 4187 | 3895 | No displaced points visible, white LED outlines and ground illumination visible |

The operation trace recorded the skipped draws in each diagnostic run.
In the first exclusion run the remaining indexed pass used VS
9453de2c1f865e27 and PS aa234683ca380edb with 24 indices in front
and 12 behind. It writes additive RGB into the HDR target with depth
testing and depth writes disabled. The vertex shader uses the low two
bits of the vertex ID for corner selection. The pixel shader samples
a texture and receives interpolated color. Together the traces and
captures isolate a sprite pass, distinct from projected illumination.
Counts can also include other visible lights. Do not select by count.

This is diagnostic evidence only. Omitting that shader affects the
whole scene and must never be used as an add-on fix. The trial does
not establish stock isolation, reflection parity, all lamp states or
a per-light control. No shader exclusion is needed for normal use.

With the diagnostic exclusion removed, the two rear points returned
on the Audi (frame 4513, indexed draw 6096, 18 indices). The same
vertex/pixel pair is used across changing counts and camera angles.
The captured vertex declaration includes position, color, UV and
normal. The captured descriptor views did not establish a binding to
an add-on identity. The trace confirms the rendering mechanism, not
which CPU-side light owns each quad.

The title's field descriptions include coronaSize, coronaIntensity and
coronaZBias. In the loaded schema 0xf54b227b (672-byte rows), size and
intensity are float fields at 0x168 and 0x174 respectively. Other field
layouts also exist. A nine-entry hash list includes the source headlight,
stop, indicator and tail archetypes. The list stores references, not
inline light parameters. No verified link from these vehicle archetypes
to the observed 672-byte records was found. These offsets must not be
used to edit a vehicle or shared light data.

### Per-instance corona experiment (issue #14, title 1.0.2.1)

A read watchpoint on a tail archetype reached RVA 0x24e865d in the
classifier at 0x24e8620. The six groups at 0x763b554/558 classify
archetypes. They are not mutable light definitions. The creation path
at 0x14ab97 packs the group into bits 22–24 of the key at light +0xa0
via 0x3d3f130. The bone identifier at +0x110 alone is ambiguous.
For example, the same rear bone occurred in groups 0 and 3.

On two simultaneous imported vehicles, the ECS handle at entity +0x9c
resolved component 0x1c (stride 0xf0). Its tagged back-pointer at +8
matched the entity, with the independent model hash at [entity +0x20]
+0x60. The component holds capacity/count at +0x78/+0x7c and a pointer
array at +0x80. The 0x130-byte light pool retains stale records after
freeing. Never identify an owner by scanning for a bone or reusing an
address from the preceding tick.

0x35cbc20 calls 0x51fcdc0 before batching. The latter rejects nonpositive
size (+0xa8) or intensity (+0xb4). In an isolated stationary night test,
setting only size to zero on the two left front instances of one vehicle
removed both corresponding points. The other side, visible LED strips
and projected cones remained. Restoring size brought both points back.
This establishes the instance control independently of GPU filtering.

### Development candidate (Vise Forge 500ac67)

The companion script tick requires a complete current session manifest
matching the installed index. It excludes catalog vehicles and resolves
live instances on every sweep, without retaining entity or lamp addresses.
A second unilateral experiment showed that group 1 also carries a front
pair. Only group 0 and 1 sprite sizes are cleared. Plate and interior
groups are left alone. No fragment rewrite, shader filter or diagnostic
runner is needed. This is a runtime dependency, not an export setting.
Unknown layouts or incomplete sessions disable the adjustment.

On ordinary ABI-1 Vodka 0.7.2, 336 models were valid (327 stock and nine
imports). All nine spawned and were entered, including a fresh Octavia
import. All 54 active primary/secondary lamp instances had zero size
together. With an Audi and Phoenix in the same scene the Audi cycled
through 0, 4 and 6 active lamps with zero size, while six Phoenix sizes
stayed at 1. Captures showed retained white LEDs, rear strips and ground
projection. Emissive geometry can stay visible with projection off.
Individual LOD transitions, all templates, reflections and hazard states
have not been independently certified.

The initial per-context scan performed poorly. The bounded version reuses
checked memory regions only within a sweep and waits at least 32 ms after
each sweep. Ten sampled runner readings on the porch were 30 FPS and
33.3 ms for both baseline and final candidate. The baseline had eight
add-ons and daylight, the candidate nine and night. These capped samples
are not a controlled GPU benchmark. With both cars present, nine readings
were 30 FPS and one was 25 FPS (39.7 ms).

Open stability finding: after a stock spawn timeout in a crowded scene,
a Phoenix request produced a native DOES_ENTITY_EXIST fault at title RVA
0x437501. A fresh session reproduced a stock spawn timeout but normal
entry worked and the Phoenix retained its lights. Causality is unresolved.
Keep this candidate experimental pending review.
