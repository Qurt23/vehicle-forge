# Experimental lamp isolation notes

Historical experiments only. The [supported workflow](../docs/LIGHTING.md) does not require these diagnostics.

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

The historical diagnostic build used the ABI adapter's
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

### Brake surface follow-up on regular Vodka 0.7.2

An isolated Kestrel probe sampled the high lamp declaration across a
subdivided rear face with original slot 1 values, all four UV sets and
the auxiliary streams including slot 17. On the left brake joint, 358 of
501 vertices had slot 1 alpha 11 and slot 13 bytes FF FF FF 01. The
corresponding tail joint had the same counts. These attributes alone
cannot identify a stop lamp. With the vehicle moving at night and the
regular lights switched off, a brake capture (3277) showed dotted red
diagonals, absent after release (3333). This does not isolate reflection
from surface emission. The probe was discarded. No verified intensity
transition, central stop channel or low-detail shader mapping follows
from the observation. Regular Fortuner, Audi and Skyline captures show
environmental projection. Some visible origins remain below the optics.

In the separate regular-compiler run the Audi rear crops before, during
and after braking (2393, 2514, 2570) gave median display red 220, 210
and 222 out of 255. Sample region in normalized image coordinates:
0.64 < y < 0.78, 0.035 < abs(x - 0.51) < 0.125, R > 100 and
R > 2 max(G,B). This is a screen-space check with motion, exposure and
clipping, not a linear shader measurement. The ground lit up under braking
without a corresponding visible increase across the two LED strips.

### Isolated headlamp direction and brake instance tests, Vodka 0.7.2

In the owned light array, +0x110 matched the 32-bit joint name hash.
Low beam used headlight_l/r (observed float pair +0x0c, +0x2c =
87.5, 11500). High used headlight_hi_l/r (140, 25000) plus separate
short lights on headlight_l/r (0.5, 3000). Their local direction at
+0x20 was +Y. These observations identify states, not writable controls.

An isolated ±45 degree yaw diagnostic split the previously centered
road projection left and right at night (low frame 3016, high 3117).
The compiler trial used ±25 degrees yaw and -12 degrees pitch with
the left source raised by 0.4 oriented units (0.3932 m fitted).
The high, medium and base local +Y rows read back as
(±0.4134, 0.8865, -0.2079) on both beam types. The ground patches
moved near the front, with the left patch reaching farther on the
test field (low 2421, high 2509). Terrain limits precise distance
comparisons. No runtime record writes or cone edits were used.

Braking added brakelight_l/r instances (left hash df57adc1, right
0785fe1d, +0x2c = 205), while taillight_l/r retained values 5 and 1
in their two groups. A changing instance count cannot establish a
material transition. Neither of the generic shader parameter hashes
for emissiveMultiplier and emissiveColorMultiplier appeared among
the inspected stock high lamp shader's reflected constants.

### Cover-only negative control

The stock high and medium brake glass children had two cover sections
with shader 389206d1. The base had one. All used channels 0, 4, 9, 20,
24–26, 28–31 and 33. The public window shader check expects fa9cc069.
An isolated test checked the native cover type, bounds, stream widths
and parent instead for those sections. It was removed after testing.

With a sampled stock cover on the synthetic rear surface, mean display
red in an 8 by 32 pixel left lamp crop at 640 by 360 was 11.1 while
braking and 2.6 after release with headlights on (2424/2481), 10.5 and
0.6 with headlights off (2650/2706). The lamp remained nearly black
while the ground lit up. This is compatible with reflection and does
not prove state-dependent self-emission. Neither a cover substitution
nor a generic emission multiplier is a verified stop-light mapping.
