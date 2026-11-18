# Changelog

## [Unreleased]

## [0.3.0-experiment.2] — 2026-11-18

- Keep nodes visible while dragging in both Holistic and Implementation views,
  preserving their measured dimensions and the current viewport.
- Run Inspect model through local library tools independently of the selected
  LLM. Refresh Assistant readiness when reopening chat or switching projects.
- Show loading, validation, and project-access blockers beside the chat actions,
  including in detached windows, and recover when valid MT context is available.
- Reuse loaded application styles in detached windows so they can finish opening
  without waiting for a cloned stylesheet link.
- Add regression checks for new saved and unsaved MTs, offline inspection,
  detached chat recovery, and dragging nodes in both views.

## [0.3.0-experiment.1] — 2026-11-17

- Add Gemini, Groq, and OpenAI model settings beside the Assistant's new
  conversation button. Switch between configured cloud models, Ollama, and
  library tools in the same picker.
- Test Gemini credentials and tool schemas from Model settings. Give specific
  feedback for rejected keys, model access, rate limits, and temporary outages.
- Reduce the context Gemini receives during tool calls, return verified drafts
  without another model call, and retry eligible temporary failures.
- Verify structured MT edits on Windows line endings and let proposals rebind
  an existing output while keeping its name and type.
- Inspect generated instances by loop in Configure and 3D. Set each wing's
  span, sweep, rib count, and default rib thickness in its own entry. Edit
  individual ribs under their parent wing and save the settings in MT.
- Review stable and experimental application changes from the Release history
  button in LOOM.
- Define reusable MT interfaces, declare implementations with autocomplete,
  and choose explicitly compatible replacement classes in Configure.
- Declare replaceable modules by naming their default class. LOOM uses the
  interface declared by that class and lets you name each instance.
- Preview an interface change across its dependent models, recheck manual
  drafts, and create a new interface version alongside the original.
- Show inheritance and replacement relationships in the Knowledge Graph.
  Open the base class from the Node modeller and inspect inherited ports.
- Give projects and MT classes stable IDs so display names can be duplicated
  or renamed while keeping model references and chat history associated.
- Keep MT source errors below the editor in a fixed area. Load replacement
  choices in the background and share them between Configure and 3D.
- Let Chat inspect class contracts, propose structured MT edits, and revise
  them using compiler and geometry feedback. Copy the modelling context to an
  external model and bring the proposed edit back for review.
- Add Knowledge Graph based rib pattern previews and expand the wing tutorials.

## [0.2.0] — 2026-11-09

- Merge `TMKU01-Experiment-Branch` into main, including the current MT libraries,
  native wing/rib and fuselage geometry, source editor, node modeller fixes,
  Agent Activity and bundled teaching material.
- Add model-proposed structured MT edits, compile/geometry feedback and repair,
  external-model copy/paste context, and explicit preview/apply/save stages.
- Include Ollama model selection and setup, with limits of eight class contracts
  per call, twenty tool calls per message and eight agent rounds.
- Preserve main's legacy-project cleanup. Retain the current setup/start scripts
  and the compatibility setup entry point so documented installation works.
- Use the main version `0.2.0`; experimental tags and branch history are unchanged.
- Fix structured edits of Windows CRLF MT source and preserve sections following
  the algorithm, including diagram annotations, using parsed section boundaries.

## [0.2.0-experiment.2] — 2026-11-08

- Choose an installed Ollama model in Chat, refresh the list, and remember the
  browser's selection. Switching models preserves the conversation; each reply
  records its model. Validate installed models and tool support before use.
- Prepare local Ollama and Qwen during Windows setup, reusing installed weights,
  restoring the chat alias, checking download checksums and testing inference.
  Start the installed runtime automatically when launching LOOM on Windows.
- Give actionable local connection errors and preserve existing provider settings.
- Include the eight FuselageTutorial models and reusable frame methods added
  after the previous experimental snapshot.
- Verify model selection with nine backend tests, browser checks and real local
  inference. Test the Windows setup helper through PowerShell fixtures; native
  Windows installation has not yet been verified on Windows.

## [0.2.0-experiment.1] — 2026-11-07

- Establish `TMKU01-Experiment-Branch` from experimental commit `54df62b`.
- Include the existing loop/rib/source-editor work, current MT libraries,
  geometry fixes, agent activity and teaching tutorials from that branch.
- Introduce synchronized application versions, visible release identity,
  annotated release tags, a release helper, and GitLab version checks.

## [0.1.0] — 2026-11-07

- Establish version tracking on the existing main implementation at `3b8cd1d`.
- Add the shared versioning mechanism without promoting experimental features.
