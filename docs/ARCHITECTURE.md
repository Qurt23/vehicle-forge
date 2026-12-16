# Data flow

GLB/glTF → project → validation → material and geometry compiler → native compatibility preflight → local installation → startup assembly.

The editor launches a background worker with a job-specific output directory. Commands use a Windows job object and integrated logging. The source exchange format is a ZIP with vehicle.json and relative files under assets/. The importer checks member paths, type, count, duplicate names and total size. It accepts a maximum of 4096 members, 1 GiB uncompressed and 4 MiB of project JSON.

The local reference reader validates the title and stream hashes. It reconstructs a parent-ordered skeleton, wheel anchors and material bindings. Rigid geometry requires 144 bytes of mask per section. The bit for each joint must match the palette on every tier. The runtime validates component links and allocates separate handling records before startup. The five exposed settings are mass, brake force, steering lock, suspension raise and engine inertia. Limits describe measured input ranges.

Read [compatibility.json](../compatibility.json) before pairing builds. Unsupported fingerprints block native launch. Retain the previous local profile and package backup for rollback.

## Trust boundaries

![Ownership across components](../assets/branding/architecture.svg)

A project can contain untrusted names, URIs and material data. Only explicitly authorized source assets belong in an exchange. Package indexes, title fingerprints and generated native outputs stay in the local profile. Neither a matching filename nor an installed menu grants title access.

![One session from host checks to retirement](../assets/branding/lifecycle.svg)

Use an isolated host with no active game session when changing a package. Resolve profile and adapter versions before startup. A synchronous callback supplies ordering only within its documented window. It does not prove that native readers have stopped. An acquired provider may outlive lookup, and a stream may outlive its opener. Stop new operations and await native completion before releasing the owning module. If these conditions cannot be established, leave startup unavailable.

The session index is read once by the menu. Registration depends separately on successful native resource processing. Test missing packages, rejected hosts and restart after removal. Capture model validity, distinct entity handles and measured motion separately. An additional spawn does not prove the old handle was destroyed.
