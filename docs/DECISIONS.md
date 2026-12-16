# Architecture decisions

## Separate applications and runner support

Project editing belongs in Vehicle Forge. Vise Forge consumes installed identities at runtime. Separation keeps game dependencies out of the editor. ABI v1 makes startup cooperation optional. A compatible build and a synchronized host event are both necessary for early registration. Unknown hosts must decline startup participation.

## Native registration and local inputs

Add-on identities enter the native factory to preserve stock vehicle behavior. A package can be installed before it is registered. Runtime checks must therefore distinguish installation, resource loading, entry and actual driving. Build-dependent reference data stays local to avoid distributing game resources. A missing original component catalog or startup configuration blocks native compilation.

## Import and recovery

Automatic fitting uses source geometry and wheel evidence. When input is ambiguous, review the detected anchors before accepting a new fit. Compatibility Mode prioritizes native wheels and uniform fitting. Preflight checks serialized geometry, including the 144-byte transformation mask per section. This helps detect structural defects before launch but does not establish correct handling or gameplay.

## Handling ownership

Independent handling uses separate profile identities to keep the shared donor unchanged. Change one supported parameter at a time and verify motion with telemetry. Unsupported fields remain outside the verified contract. Registration by itself does not establish a physics result.
