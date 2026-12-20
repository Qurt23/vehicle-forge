# Mixed-donor startup on title 1.0.2.1

This experimental path is for developers with locally built, donor-matched packages.
Studio still defaults to Phoenix. Changing a class or renaming the donor in a
manifest cannot convert a skeleton or its collision and animation data.

## Inputs

Use the normal verified Phoenix reference setup. For each additional donor, set
the following variable to the path of its local component catalog file before
starting the process that reviews or stages packages.

| Donor | Catalog variable | Handling |
| --- | --- | --- |
| phoenix | Existing reference catalog | Stock or private |
| schafter3 | VEHICLE_FORGE_SCHAFTER3_CATALOG | Private |
| italirsx | VEHICLE_FORGE_ITALIRSX_CATALOG | Private |

The catalog must match the pinned digest for that donor. Only select a donor
after preparing matching fragment tiers, vehicle info and catalog locally.
Pass the donor identifier as the keyword argument `donor` to
`research/startup_package.py`'s `build` function, supply `info` and `catalog`,
and enable `private_handling_info` in the fit settings. The paths above stay
local. Packages carry the donor ID and the matching startup component profile.

## Validation

1. Use an isolated profile and stage each package alone. Check the model ID,
   component profile and private handling dependency.
2. Stage both packages together. Compare each model's hull reference, occupant
   layout and handling row with the corresponding single-package result.
   Check that a missing or mismatched catalog fails before staging.
3. In an authorized gameplay session check stock vehicles, spawn and enter each
   add-on, then exercise steering, lights, hinges, impacts and wheel contact.
   These checks are still required for native qualification.

The merge uses a model-to-donor map. A shared catalog is read once per donor
during startup assembly. Startup storage and existing resource limits still
apply. The isolated resolver and handling tests cover three donors. Full
three-donor startup and gameplay remain unverified.

For rollback remove the extra packages from the isolated profile and restage
the Phoenix-only set before switching back to an older compiler. No change
to the session index, runner ABI or VFS interface is required.
