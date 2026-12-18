# Experimental lighting work for [#14](https://github.com/zexrox/vehicle-forge/issues/14)

Vehicle → Lighting opens a source-space preview. Select a group, drag an axis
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
joint. Role and yaw changes are preview-only.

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
