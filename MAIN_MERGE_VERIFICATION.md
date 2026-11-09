# Experimental branch merge into main — 2026-11-09

Merged source: `TMKU01-Experiment-Branch` at `d5c3128`.
Main before merge: `3d6539a`. Main application version: `0.2.0`.

## Conflict resolution

- Preserve main's removal of the legacy aircraft configurators, SaddleRoof and
  archived examples. Do not reintroduce partial project folders from conflicting
  experimental modifications or additions.
- Include the new SplineWing, SimpleFuselage, FuselageTutorial, WingTour and
  WingTutorial projects and all current experimental application/teaching work.
- Retain the current `setup.ps1`, `start-studio.ps1` and forwarding
  `setup2 2.ps1`. The README uses those working entry points and lists current
  projects. These restore the experimental installation and local-AI features.
- Synchronize `VERSION`, `ui/package.json` and the lockfile at `0.2.0`, satisfying
  main's plain-version policy. No release tag was created or moved.
- Regenerate the library inventory: 231 MT files, comprising 182 Standard Library
  and 49 User Library files. No catalogue, structure or unresolved dependency
  issues were reported.
- Leave the untracked `tutorials/01_how_mt_studio_draws_3d.ipynb` outside this
  merge. Its SHA-256 remains
  `5DC0FD4A4B2A92F2AE08411C3ABC8B7E1271D47328056DB85724A8C4D776CFDD`.

## Windows source-edit correction

A fresh Windows checkout exposed an experimental renderer assumption that an
algorithm header ended with LF and that the algorithm was the final section.
CRLF input was rejected as having no algorithm block. Structured edits now use
the existing parsed section spans, preserve LF/CRLF, and locate methodSignature
and algorithm boundaries independently from trailing annotations. A regression
checks new modules and outputs while keeping configuration and annotations
unchanged. The annotated teaching source-reference offsets were refreshed.

## Validation

- 22 release-version, Ollama-model and model-connection checks passed.
- All 10 active B1–B5 migration/geometry checks passed, including native previews,
  changed parameters, source/graph save/reopen and missing-backend rejection.
- The library inventory/dependency consistency check passed.
- All six model-edit checks passed after the Windows correction, including
  scripted-model repair, the external copy/paste route, and LF/CRLF annotations.
  In total these are 39 distinct passing backend checks; the initial combined
  run had one renderer failure, fixed and rechecked with the full edit module.
- 59 pure frontend checks passed across the agent activity, body connections,
  popout layout, instance graph, collections, source editor, scene geometry and
  geometry-selection test files.
- All 12 isolated PowerShell setup fixtures passed. Those fixtures simulate
  installation and inference; no model downloads were performed by the tests.
- Production UI build, version-file check, annotated source-reference check and
  README local-link checks passed. The existing large-bundle warning remains.

The full historical regression suite, fresh browser end-to-end acceptance and
live external model quality were not revalidated. Earlier historical tests may
still refer to projects intentionally removed from main. These results do not
establish Rhino/Grasshopper numerical equivalence or engineering suitability.
