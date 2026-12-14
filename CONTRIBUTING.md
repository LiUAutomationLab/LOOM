# Contributing to MT Studio

Thank you for helping. MT Studio is a teaching and research tool, so a good change is one a student can
understand from the MT files and the tests, not only one that works.

## The one rule

**The `.mt` files are the model.** Every edit made in the 3D view, the Node modeller, a sketch or a
parameter panel must end up as MT source; geometry, meshes, thumbnails and the SQLite indexes are derived
and may be thrown away. If a feature cannot be written as MT, add the MT construct first.

## Workflow

1. Get access to the GitLab project and clone it as in the [README](README.md). Run `setup.ps1` once.
2. Make a branch for one change: `git switch -c short-description`. Do not commit to `main` directly.
3. Make the change. Keep supplied examples working; put experiments in your own `User Library` project.
4. Run the checks below and fix what you broke.
5. Commit with a message that says what changed and why, push the branch, and open a merge request. Say
   in it what you tested by hand (which model, which workspace) and what you did not test.

## Checks

From the repository folder, with the project's own Python:

```powershell
New-Item -ItemType Directory -Force .test-tmp | Out-Null
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -t .
```

### Slow tests

`tests.test_standard_library.test_all_standard_workspaces_compile_and_evaluate_without_invalid_recipes` evaluates all
~490 standard classes and takes about 12 minutes, so the normal run skips it. Run it before changing the standard
library or the evaluator, on its own:

```powershell
$env:MT_SLOW_TESTS = '1'
.\.venv\Scripts\python.exe -B -m unittest tests.test_standard_library
```

Without `MT_SLOW_TESTS` the other tests of that module (about a minute) still run.

The UI tests and the build, from `ui`:

```powershell
node run-tests.mjs                                     # unit tests, no browser
node run-tests.mjs --browser http://127.0.0.1:<port>/  # browser tests, one file at a time, against a test Studio on a scratch library
npm.cmd run build
```

A plain `node --test` starts every browser file at once against one Studio and times out; `run-tests.mjs` avoids that.

A few UI tests depend on the local environment and fail on some machines; compare with a run on `main`
before your change rather than expecting zero failures. Open the models you touched in the Studio and look
at them: a passing test does not show that a solid looks right.

## Where things go

| You are adding... | Put it in |
|---|---|
| A reusable geometry, engineering or analysis class | `model_library/Standard Library/<Domain>/<NNGroup>/Name.mt`, with a `methodSignature` and a one-line `summary` |
| An example model | Its own folder in `model_library/User Library/`, plus a row in the user guide's example table ([docs/USER_GUIDE.md](docs/USER_GUIDE.md), Examples to explore) |
| A new native kernel operation | `mtstudio/kernel/geometry_kernel.py` (contract, implementation and detail in the `KERNEL` table), an MT class that calls it, and a test in `tests/` |
| A ribbon command | `ui/src/commandMap.js` (with a `tip`), wired through `ui/src/actions.js` |
| Documentation | `docs/`, by purpose (see [docs/README.md](docs/README.md)) |

## Style

- Name things for what the user sees. Write tips and messages in plain sentences.
- Follow the code around you: Python in `mtstudio/`, React components in `ui/src/`, theme colours from the CSS
  tokens (`--sc-*`), never hard-coded per component.
- Keep generated files out of commits: `.venv`, `ui/node_modules`, `ui/dist`, `output`, `.env`, `.test-tmp`.
- Never commit credentials, API keys or personal data.

## Reporting a problem

Open an issue on GitLab, or tell your teacher, with the commit (`git rev-parse --short HEAD`), the model, the
steps that show the problem, and the error from the terminal or the browser console. A minimal MT file that
reproduces it is the most useful thing you can attach.

Working in the app on something else and hit a bug that is not yours to fix right now? Report it in 30 seconds with
`python tools/report_bug.py "what is wrong"` (see docs/bug-reports/README.md).
