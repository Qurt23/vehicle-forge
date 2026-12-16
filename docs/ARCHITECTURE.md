# Data flow

GLB/glTF → project → validation → material and geometry compiler → native compatibility preflight → local installation → startup assembly.

The editor launches a background worker with a job-specific output directory. Commands use a Windows job object and integrated logging. The source exchange format is a ZIP with vehicle.json and relative files under assets/. The importer checks member paths, type, count, duplicate names and total size. It accepts a maximum of 4096 members, 1 GiB uncompressed and 4 MiB of project JSON.

The local reference reader validates the title and stream hashes. It reconstructs a parent-ordered skeleton, wheel anchors and material bindings. Rigid geometry requires 144 bytes of mask per section. The bit for each joint must match the palette on every tier. The runtime validates component links and allocates separate handling records before startup. The five exposed settings are mass, brake force, steering lock, suspension raise and engine inertia. Limits describe measured input ranges.

Read [compatibility.json](../compatibility.json) before pairing builds. Unsupported fingerprints block native launch. Retain the previous local profile and package backup for rollback.
