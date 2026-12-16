# Kestrel workspace tour

The screenshots come from the synthetic example running in the editor. They depict the source viewport and local diagnostics. No gameplay capture is included.

## Open, import and inspect

Open examples/kestrel/kestrel.vehicle or select the sample during Local setup. To author a new vehicle, start with Auto Import Vehicle. Use glTF 2.0 surfaces with valid position accessors. For external glTF keep the single buffer and supported textures beneath the project root. Export uncompressed triangles when the source depends on unavailable extensions. Retain the source separately before repair.

Drag in the viewport to orbit, scroll to zoom and use Reset view to recover framing. Use the hierarchy to isolate body parts. Check forward direction using wheel labels and the measured axles. An automatic correction requires sufficient evidence. If labels disagree, assign corners and review the result. Inspect the dimensions in source units before interpreting physical size.

![Kestrel editor](screens/editor.png)

## Inspect import diagnostics and geometry

Use Import diagnostics to review severity and confidence. Repair only understood findings. Compatibility Mode prioritizes a compatible native hierarchy. It cannot supply missing source geometry or prove that a new skeleton works. Return to the original project to compare changes. Blocking findings prevent compilation. In Model & Geometry inspect normals, scale and orientation. Check all three native tiers in LODs, including visible transitions in an authorized session.

## Materials and components

Choose Materials and inspect assignments for paint, reflective accents, glass, rubber, interior and lights. Check the underlying texture and UVs before overriding a classification. The source viewport approximates shading. Validate final reflections and night lighting separately.

![Materials](screens/materials.png)

Open Components to check inherited parts and dependencies. Keep a compatible primary skeleton and inspect wheel, brake and seat anchors relative to the body. Removing a visible part can remove a required association. Use Wheels & Suspension, Skeleton and Seats & Occupants for inspection. Independent seat rotation, arbitrary native wheel transformations and animated doors need separate verification.

![Components](screens/components.png)

## Identity and handling

Use Overview to set manufacturer, display name, model, optional year, author, license and version. The internal ID controls model identity. Use a unique lowercase identifier. A descriptive class label does not change physics. Save a duplicate before changing identity. A native collision check requires the prepared stock index.

Enable independent handling only for a compatible template. The following raw ranges are the current compiler guards in compiler/handling_catalog.py. The center column is the template reference. These are not universal physical limits.

| Raw field | Reference | Allowed range |
| --- | ---: | ---: |
| fMass | 1660 | 1200–2100 |
| fBrakeForce | 0.375 | 0.1875–0.75 |
| fSteeringLock | 0.725 | 0.35–0.725 |
| fEngineInertia | 0.165 | 0.165–1 |
| fSuspensionRaise | 0.02 | 0–0.05 |

Engine inertia is not a top-speed setting. Do not infer units from the labels. Compare one parameter at a time using a repeated route, initial speed, braking point and vehicle state. Retain a baseline run, record motion and check the unchanged template.

![Handling controls](screens/handling.png)

## Build and install

Validate project first. Build & Install shows source diagnostics and compiler output. Compile produces a local build. Compile and install also needs complete startup inputs. Keep the runner stopped during library changes. After an update or removal, rebuild startup and verify the resulting list in a fresh session. Restore the backed-up profile if any component fails to validate.

![Source validation](screens/diagnostics.png)

In Runner profiles choose the matching executable and isolated copy. The unconfigured state below is expected offline. A successful host fingerprint check is independent of package registration.

![Unconfigured Runner Manager](screens/runner.png)

## Share a minimal report

Use Vehicle Forge → Preview support report. Review the JSON before saving a new file. Only known host labels, adapter state, issue levels and fixed event categories can appear. Custom names, raw messages, paths, credentials and model data are omitted. Classification by keyword can be approximate. Add the precise synthetic reproduction steps by hand. Raw build logs remain private.

For setup and recovery see [resource preparation](RESOURCES.md) and [release notes](RELEASE.md).
