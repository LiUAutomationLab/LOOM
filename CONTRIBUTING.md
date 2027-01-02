# Contributing to LOOM

Thank you for helping. Small things count: a bug report with a short MT file, a clearer sentence in the guide, or an example model.

## The one rule

**The `.mt` files are the model.** Every edit made in the 3D view, the node modeller, a sketch or a panel must end up as MT source.
Geometry, meshes, pictures and the SQLite indexes are derived and may be thrown away. If a feature cannot be written as MT, add the MT
construct first.

## Report a problem or an idea

Open an [issue](https://github.com/LiUAutomationLab/LOOM/issues). For a bug, the most useful thing is a small MT file that shows it.
For a security problem, see [SECURITY.md](SECURITY.md).

## Change something

1. For anything larger than a fix, open an issue first, so nobody builds the same thing twice.
2. Fork the repository, clone your fork and run setup as in the [README](README.md#try-it).
3. Make a branch for one change: `git switch -c short-description`.
4. Make the change and run the checks below.
5. Open a pull request. Say what you changed, what you tried by hand (which model), and what you did not try.

LOOM is developed in a separate repository and brought here in larger updates. An accepted pull request is merged here, keeps your name, and
is carried back by the maintainers. The Python test suite is not published yet, so the maintainers run it on your change.

By contributing you agree that your contribution is under the project's [licence](LICENSE). Only send work that is yours to give:
no models or drawings copied from books, courses, standards or other CAD programs.

## Checks

Use the project's own Python (`.venv`); the system one has no Open CASCADE. On macOS and Linux it is `.venv/bin/python`.

```powershell
.\.venv\Scripts\python.exe -B tools/check_models.py                                           # builds a few example models
.\.venv\Scripts\python.exe -B tools/check_models.py "User Library/ChessSet/ChessSet.mt"       # or the ones you touched
cd ui
node run-tests.mjs                                                                            # interface tests, no browser
npm.cmd run build
```

Then open the models you touched and look at them. A passing check does not show that a solid looks right.

## Where things go

| You are adding... | Put it in |
|---|---|
| A reusable geometry, engineering or analysis class | `model_library/Standard Library/<Domain>/<NNGroup>/Name.mt`, with `outputs` and a one-line `summary` |
| An example model | Its own folder in `model_library/User Library/`, with a row in that folder's README |
| A kernel operation | `mtstudio/kernel/geometry_kernel.py`, and an MT class that calls it |
| A ribbon command | `ui/src/commandMap.js` (with a `tip`), wired through `ui/src/actions.js` |
| A skill for agents | `skills/`, see [skills/README.md](skills/README.md) |
| An interface language | One row in `ui/src/i18n/languages.js` and a file with its words, see [ui/src/i18n](ui/src/i18n/README.md) |
| Buttons and classes without code | a plugin, see [plugins/brackets](plugins/brackets/README.md) |

## Style

- Name things for what the user sees. Write tips and messages in plain sentences.
- Follow the code around you. Colours come from the CSS tokens (`--sc-*`), never hard-coded per component.
- Keep generated files out of commits: `.venv`, `ui/node_modules`, `ui/dist`, `output`, `.env`.
- Never commit credentials, API keys or personal data.

Everyone here follows the [code of conduct](CODE_OF_CONDUCT.md).
