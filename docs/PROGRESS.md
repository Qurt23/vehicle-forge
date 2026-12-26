# Development progress methodology

The [feature registry](progress.json) is a reviewed inventory of acceptance criteria. One criterion is one unit of progress within its category. The implementation percentage is 100 × fulfilled criteria ÷ all listed criteria, rounded to the nearest whole percent (half up). Criteria are deliberately scoped to observable behavior and may be refined as research establishes new requirements. A percentage is **implementation coverage of that category's listed criteria**, rather than a prediction of release readiness, effort or elapsed time. The overall figure is calculated from the sum of fulfilled criteria divided by the sum of all criteria. Each criterion has equal weight. Counts are more precise than an average of rounded category percentages. A local preview identifies its public base revision. It uses relative evidence links until CI has the final public commit.

| Recorded state | Counts as fulfilled? | Evidence |
| --- | --- | --- |
| Not implemented | No | Documented goal without a working implementation |
| In development | No | Partial work, unverified contract or open acceptance |
| Implemented | Yes | Specific working implementation and documented scope |
| Automated test validated | Yes | Named regression tests and documented scope |
| Native gameplay validated | Yes | Explicit documented native gameplay observation, including its limitations |

Native coverage is shown separately as the number of criteria recorded as native gameplay validated divided by the number marked `native_required`. Offline UI, structural resource checks and serialization are not native validation. Native evidence is historical and scoped to the documented model, runner, title, source revision and scenario. It does not imply support for all models, all versions or every native state. A closed issue, an existing function or a green CI run alone does not establish a fulfilled criterion.

Original runner gameplay, previous adapted profiles and acceptance of a fresh source extraction have separate evidence. A dashboard snapshot in a local candidate uses the last reviewed public revision for its links. Local tests do not represent a public CI run.

The generated [category list](progress/report.md#category-totals) and criteria are readable as wrapping text on small screens. The SVG is a compact overview.

## Updating the registry

- Select an existing category or create one with a unique lowercase ID, descriptive title, group and nonempty list of criteria.
- Give each criterion a stable ID, an observable acceptance statement, a recorded state and a Boolean `native_required`. Set it to false for exclusively offline/structural criteria.
- Include a short evidence summary and repository-relative file references. Specify known constraints or missing validation. For automated validation include the exact regression method as `tests/test_example.py::test_behavior` or `studio/test_example.py::test_behavior`. Each method must exist and be unique within its source file.
- Reference an issue or PR as `#14`, `vehicle-forge#27` or `vise-forge#5`. Link a specific result comment by appending its GitHub fragment, for example `#15#issuecomment-7825782611`. The GitHub issue endpoint resolves both issues and PRs. Do not copy private logs or extracted game resources into the repository.
- For native validation, add `evidence.native_scope` and link published documentation with the tested title/runner, model/donor scope, source revision where known, observed behavior, and exclusions. Change the state only after explicit, reviewed native confirmation. Leave unverified portions as separate criteria.
- Review the registry when a feature regresses, a test is renamed or acceptance criteria evolve. Maintain the audited revision when performing a comprehensive evidence review.

## Generate and review locally

From the repository root using the prepared Studio Python environment:

```powershell
$revision = git rev-parse HEAD
python tools/regression.py --progress-results build/progress-results/local/results.json
python tools/progress.py --revision $revision --results build/progress-results --runs local --ci passed
```

If regression tests fail, use `--ci failed` instead. For documentation-only generation omit the results options and CI status. This produces [dashboard.svg](progress/dashboard.svg) and [report.md](progress/report.md). The checked-in files are an initial reviewed snapshot and local preview; the current published assets are maintained on the generated `progress-assets` branch. The current source revision, last green public CI revision (when known), and individual test references are recorded in the generated report. The generator is deterministic for the same registry, source revision and results.

## Automatic publication

The existing Windows checks run the same regression suite with per-test JSON outcomes on every supported Python version and the final Windows checks job. A separate main-push-only job downloads those outcomes, validates the registry and issue/PR reference existence, and publishes two generated files to the dedicated `progress-assets` branch. It also runs when a validation job fails so that the dashboard can show that failure. Only this publishing job has repository-content write permission. It never writes to main and uses a normal fast-forward push, with a stale-source check and serialized asset updates. The generated branch is excluded as a push trigger. The README links the live branch assets separately from the checked-in snapshot. Refresh the snapshot alongside reviewed registry changes. No contributor PR code runs in the write-enabled job before review and merge.

The CI counters are cumulative test executions across the four Python-version jobs and the final Windows checks job. For example, 394 passed per run yields 1,970 passed executions across five runs, not 1,970 distinct regression tests.

Each linked test must pass in all expected runs to show current automated evidence. A failed linked test makes the affected fulfilled criterion unfulfilled in the generated assessment until passing results return or the registry is reviewed. Skipped/missing linked tests remove the automated-validation classification from the current assessment but retain the documented implementation; native historical results remain distinguishable unless a linked regression fails. Unrelated failing tests change the regression status, not individual criterion states. Missing evidence files or test methods, invalid IDs or invalid GitHub issue/PR references stop publication and fail the publishing job; correct the references in a reviewed change. A temporary GitHub API outage also fails closed. Existing assets remain available and visibly identify their last source revision.

The dashboard does not contact the game, download proprietary resources or change runner pairing. It does not derive acceptance from issue closure or automatically promote criteria because CI succeeds.
