# Student release verification

Verified 2026-11-02 on Windows, Python 3.12.14 (64-bit), Node.js 24.19.0 and
npm 11.17.0. This is a development release with known regression failures.
The implementation snapshot is commit `969f1ed`; merge `50c3c7b` preserves
GitLab's original main history. Subsequent release-record changes are documentation
and evidence only.

## Installation and current examples

A separate source-only folder was populated from the Git release candidates,
without `.env`, an existing virtual environment, node_modules or built assets.
The documented setup script installed the declared Python/native geometry
packages, ran `npm ci`, and built the UI successfully. The verification host has
no installed system Python; its bundled Python 3.12 was supplied through the
script's `-Python` argument. Students should install Python as described in README.

The documented `start-studio.ps1` launched that copy on a free localhost port.
HTTP checks served the frontend and loaded source-backed graphs plus native
geometry for every model below. These checks establish server/startup/geometry
availability, not a new manual visual inspection of the browser.

| Model | Native preview meshes |
|---|---:|
| B1VariableThicknessPipe | 1 |
| B2SimpleTruss | 17 |
| B3SlopedRoof | 85 |
| B4DiagonalPanels | 12 |
| B5WovenCurves | 1 |
| SaddleRoof | 133 |
| SaddleDiagrid | 30 |

A separate coursework smoke check used the actual UI starter source and the
server's project/file/configuration/save services. It created a student project
and MT file, changed length from 1 m to 2 m in an unsaved draft, verified that
the file was unchanged until Save, and reopened the persisted source successfully.
The temporary projects exist only in the ignored verification copy.

## Checks that passed

- 138 selected backend checks passed within the full run: active benchmark
  migration (10), B1 geometry (24), B2 reference tooling (18), B2 truss (15),
  B3–B5 (13), saddle demonstrations (18), parameter controls (9), library
  language (9), Standard Library migration (8), unified algorithm (9), and
  selective updates (5).
- 88 pure frontend unit checks passed across 14 test files.
- Collections/Geometry language audit: 154 MT files, zero errors.
- Clean dependency installation and production UI build passed. Existing
  large-bundle warnings remain.
- Compatible dependency patches moved Vite to 7.3.7 and source-map-js to 1.2.2;
  the subsequent npm audit reported zero known vulnerabilities.
- All local README links resolved. Release candidates excluded local `.env`,
  runtime output, virtual environments and node_modules. A basic credential
  pattern scan found no matches; this is not a comprehensive secret audit.

## Unresolved regression coverage

The complete backend command was:

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
```

It ran **485 tests in 544 seconds, with 10 failures and 63 errors**. The complete
suite is therefore **not green**. The 138 selected passing checks above are a
subset of this run, not an additional run or a claim of full acceptance.

Observed problems include older tests using paths/namespaces that moved into
`User Library/old`, knowledge/chat/replacement tests querying projects no longer
enabled by default, retired furniture/example identities, and archive tests
assuming the visible project list predates the aircraft configurators. Some
historical tests also depend on ignored local `output` artifacts and need
portable fixtures before a fresh clone can reproduce them. HTTP 400 responses,
missing `source` keys and selection/group expectations remain unresolved in
those workflows. They must be investigated, not assumed to be harmless.

A broader frontend/browser attempt ran 100 checks: the same 88 pure checks
passed and 12 browser integration checks failed. That attempt ran in the
restricted environment and included retired fixture paths; it does not establish
current browser coverage for pop-outs, chat layouts, group creation or dragging.

The [machine-readable record](tests/releases/student_release_2026_11_02.json)
contains the selected module counts, smoke results, exact pure UI test command,
and all 73 unresolved backend records with their reported messages.

## Remaining acceptance work

Use B2 and the current examples for the first teaching exercises. The immediate
quality task is to repair the archived-fixture/project-scope regression tests and
rerun the affected workflows against supported current projects. Browser
integration checks also need a reproducible fixture/launch setup.

Actual Rhino/Grasshopper reference captures are still unavailable; none of the
local checks above constitutes numerical GH acceptance. Follow the existing
[B2 reference acceptance process](B2_REFERENCE_ACCEPTANCE.md) when Rhino is
available. The [student README](README.md) documents installation, updates,
coursework backups and current capability limits.
