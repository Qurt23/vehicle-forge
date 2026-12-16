# Contributing to Vehicle Forge

Start with [the local build](docs/BUILD.md) and [the architecture](docs/ARCHITECTURE.md). Choose one compiler, import or desktop change per branch. Include a small reproduction, before/after results and a test for the affected behavior. Document compatibility changes in compatibility.json. Separate offline results from authorized gameplay observations.

Use original synthetic fixtures. Cite any source you adapt, preserve its license and include only material you can submit under the applicable project terms. Keep generated binaries and game content outside Git. Report security issues through [private disclosure](SECURITY.md).

Explain the problem and expected behavior in a pull request. List the exact tests run and any unverified paths. Use respectful language and focus discussion on the implementation.

## First pull request

Start from an up-to-date main branch. Create a focused branch such as docs/offline-check. Reproduce the issue with a synthetic fixture before editing. Follow the [developer exercise](docs/DEVELOPER.md), then review git status --short and git diff --check. Stage files by name. Check git diff --cached for local paths, private configuration, binaries and extracted data.

Use the pull request template. Give the failing behavior, smallest change, expected result and exact commands with passed, skipped and failed counts. Include a rollback note for a format or ABI change. Keep screenshots synthetic and remove identifying paths. Wait for review and the Windows checks job. Never supply a game installation, local runner or private credentials to a pull request workflow.
