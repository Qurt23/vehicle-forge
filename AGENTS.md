# Studio interaction and accessibility

Apply these rules across existing and future runner profiles, projects, importers, donors and detail levels.

- Use the shared PySide6 palette, spacing, type, icons and focus states in `studio/design.py`. Prefer layouts, resizable splitters and scrollable sections to fixed screen coordinates. Supply accessible names, keyboard navigation, tooltips and text for states that also use colour.
- Keep the vehicle visible. Put frequent actions first and preserve expert operations under menus or expandable settings. Default to a clean source view. Respect explicit guide choices.
- Automate deterministic reversible steps. Require deliberate action for new trust, protected inputs, destructive changes, data loss, downloads or conflicts. Check current ownership, source identity and readiness before reusing prior results.
- Run slow work off the UI thread. Report real stages, allow safe cancellation, preserve editable work on failure and offer a next step. Keep full diagnostics local and remove sensitive details from shared copies.
- Add regression tests and exercise the real interface, including small windows and high DPI. Distinguish source preview, native package validation, clean Windows acceptance and rendered gameplay. See [the Studio developer guide](docs/DEVELOPER.md#studio-interaction-contract).

# GitHub publication approval

Publishing changes to GitHub always requires my explicit approval, even if all tests pass or a previous task included publication. Keep all work local until the user expressly authorizes the specific publication. Do not interpret ambiguous replies, prior publication approvals, or successful tests as permission to push, merge, revert, force-push, or otherwise change remote history.

# Universal import and compiler corrections

Implement vehicle fixes in the shared importer and compiler so they apply automatically on new imports and recompilation. Use source data and verified donor capabilities across GTA V Legacy, GTA V Enhanced and GLB/glTF, all compiled LODs and current or future compatible donors. Preserve the user's wheel source and unrelated working functionality. Do not rely on model names, vehicle-specific transformations, manual edits or patches to individual packages. Use named vehicles only as regression cases. Verify compiled resources and keep structural results separate from native gameplay confirmation.
