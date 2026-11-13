# Release versioning

`VERSION` is the application version. `release_version.py` synchronizes it with
the root package metadata in `ui/package.json` and `ui/package-lock.json`.
Dependency versions and MT file versions are separate and are not renumbered.

| Branch | Release line | Initial tag |
| --- | --- | --- |
| `main` | Main releases: `X.Y.Z` | `v0.1.0` |
| `TMKU01-Experiment-Branch` | Experimental releases: `X.Y.Z-experiment.N` | `v0.2.0-experiment.1` |

The experimental branch starts from the LOOM source-editor/loop-ribs work at
`54df62b`. Main starts from its existing `3b8cd1d` implementation. Introducing
versioning does not merge the experimental features into main.

Numbers follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html).
The experimental counter starts at 1. For example, the next experimental
snapshot is `0.2.0-experiment.2`; a main bug-fix release could be `0.1.1`.
Versions remain `0.x` during initial development. The versioning baseline does
not change the known verification limitations documented by the project.

The application header displays the version/channel. Its tooltip includes the
branch and short Git commit when running from a checkout. `GET /api/version`
provides the same identity. A source archive still reports its declared version
when Git metadata is unavailable.

**Release history** in the LOOM header shows the application changes from
`CHANGELOG.md`, including stable, experimental, and unreleased entries. The
app reads the bundled history locally. Keep prior entries from both channels
when preparing or promoting a release.

## Preparing a release

On the experimental branch, for example:

```sh
python release_version.py set 0.2.0-experiment.2
python release_version.py check
```

Record application changes under `## [Unreleased]` as they land. When preparing
a release, move its notes into a dated heading such as
`## [0.2.0-experiment.2] — 2026-11-08`. Use one bullet per change. Keep the
Unreleased section for subsequent work. Check the implementation and build
the UI, then commit the release files and code together:

```sh
git add VERSION ui/package.json ui/package-lock.json CHANGELOG.md
# Stage the intended implementation changes explicitly as well.
git commit -m "Release 0.2.0-experiment.2"
python release_version.py tag
git push --atomic origin TMKU01-Experiment-Branch v0.2.0-experiment.2
```

Use `.venv/bin/python` on macOS/Linux or `.venv\Scripts\python.exe` on Windows
when working in the project environment. The helper uses Git on PATH, supports
the bundled development runtime, or accepts an explicit executable in `LOOM_GIT`.

On `main`, use the same procedure with a version such as `0.1.1` and push
`main v0.1.1`. The helper rejects experimental versions on main, unlabelled
versions on experimental branches, decreasing versions, tracked uncommitted
changes at tag time, and duplicate tags. It does not publish anything itself.
Untracked user projects are not included in the tagged source snapshot.

The tag command and tagged CI builds require a dated changelog entry for the
release version. Tags are annotated, immutable snapshots. Never move an existing release
tag; make a new version. Ordinary commits can be made between releases and are
identified by their Git hashes. GitLab CI checks version-file consistency,
branch/channel rules and matching tag names using only standard-library tests.

## Promoting experimental work

Review and merge the intended changes into `main` through the normal GitLab
workflow. Set main to the plain target version (`0.2.0` in this example), update
the changelog, validate, commit, and tag `v0.2.0`. Resolve the `VERSION` and root
package-version differences deliberately during the merge. Then start the next
experimental target (for example `0.3.0-experiment.1`). Promotion is a separate
decision; creating an experimental snapshot does not update main's features.
