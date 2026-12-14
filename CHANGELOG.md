# Changelog

## [Unreleased]

- Add an MT-authored IndustrialDoor configurator with nine folding layouts,
  finite-thickness hinge poses, three frame sections, true glazing/wicket cuts,
  separate skins/core, optional equipment envelopes and four saved examples.
  Keep the reusable construction in Standard Library/Geometry/Doors. Add generic
  MT-authored Configure groups/choices and native-solid colour/opacity metadata,
  plus scene-size/distance clipping for thin layered solids. Verify native
  separation, source persistence, KG discovery, graph dragging and live previews.

- Rename the expanded LOOM name to Lab for Object-Oriented Modeling in the
  application branding, logo, page metadata, README and fuselage tutorial.

- Extend AircraftConfiguratorV2 frames over the full fuselage interval and use
  full longitudinal rails clipped to the selected body. Orient BWB member
  flanges inward and reduce its rail-end clearance from 15% to 0.5% of curve
  parameter. Preserve disconnected aft-bay frame pieces with generic native
  BooleanIntersectionParts/BooleanDifferenceParts and native SolidBounds MTs.
  Reuse bounded native Boolean-piece results during unchanged Studio updates.
  Retry incomplete native preview meshing at finer deflections without changing
  B-reps or dropping faces, including thin aft frames with NACA BWB shoulders.

## [0.3.0-experiment.4] - 2026-11-23

- Add MT-authored BIW floor, body-side and rail fixture examples with a shared
  Standard Library/Geometry/Fixtures toolbox, dimension-driven contact frames,
  real locator/mounting holes, pivoting clamps, typed replacement factories and
  independent source-persisted unit overrides. Add native topology/contact/
  endpoint-interference and save/reopen tests plus browser capture coverage.
- Apply explicit interface filters to standalone typed Method configuration
  selectors as well as record fields; reject incompatible annotated selections.

- Add UniversalRobot with UR8 Long, UR15, UR18, UR20 and UR30 nominal DH presets,
  per-joint preset/explicit actuator choices, independent pose/length settings,
  round and offset hollow links, and published external base/tool patterns.
  Keep approximate joint envelopes explicitly labelled and all modelling in MT.
- Retain native union faces instead of optional same-domain simplification,
  which damaged curved junction topology and later tessellation. Keep strict
  closed-solid, positive-volume and mesh validation.
- Shorten unique class names in configuration selectors and split camel-case
  Inspector labels into words; save the fully qualified references in MT.
  Preserve project display names when library search hides their folder rows.

## [0.3.0-experiment.3] - 2026-11-20

- Move Robotics into Standard Library/Geometry/Robotics, update qualified MT
  references and preserve all 17 relocated class IDs.
- Begin UR Series preparation with optional method-selection overrides and
  typed joint/specification records. UR presets, joint envelopes and tubular
  link geometry are not implemented in this snapshot.
- Add an MT-authored 4–7-axis modular robot configurator with named per-joint
  actuator, link, length and angle settings. Add three Harmonic Drive drawing
  envelopes, adaptive receiving housings/output flanges, hollow/offset links,
  explicit forward kinematics and native clearance cuts in the Standard Library.
- Support interface-constrained typed Method fields in configuration records
  and per-instance Inspector selectors; persist choices in the same MT draft.
  Test all axis counts, both adjacent adapters, native topology/clearances,
  matrix-reference kinematics, invalid inputs and save/reopen behaviour.
- Store active projects in namespace-and-project-ID directories while keeping
  logical MT references, source bytes and filenames unchanged. Back up legacy
  projects before migration, preserve SQL identities and chat history, retain
  old application-path aliases, and create new projects with ID-suffixed paths.
- Give 3D outputs distinct inspection colours and temporary Only/Show all
  controls without geometry evaluation, source edits or saved visibility changes.
- Add four heavier L-section fuselage longerons alongside the remaining smaller
  stringers, and reuse wing-panel rib/I-spar builders for horizontal tails and
  vertical fins. Intersect spar flanges with the actual selected panel solid.
- Add an explicit replaceable airfoil contract with tangent, symmetric tangent
  and sampled NACA spline implementations. Reuse the existing MT NACA equations;
  pass the selected profile through wings, structure and BWB shoulder sections.
- Add generic native spline interpolation, evaluation, transform and trimming,
  smooth section lofting, rigid 3D solid placement and BooleanIntersection.
  Hoist shared MT loft weights to reduce evaluation work without raising limits.
- Refine the aircraft configurator with 777-inspired, business-jet and BWB
  presets sharing one assembly. Build smooth native body patches from explicit
  MT control nets; replace broad frame plates with open perimeter frames, add
  swept L-section stringers, and construct wing I-spars from webs and flanges.
- Add generic Bezier curve/surface, section-sweep and solid-scaling primitives;
  execute the existing BooleanUnion MT against the native backend. Keep all
  aircraft contours, structural layouts and mounting policies in MT.
- Add Aircraft Configurator V2 as an independent layered MT project with eight
  main controls, tangent-spline profiles, and explicit replaceable fuselage,
  wing and rib contracts. Add shared Standard Library compositions for sectioned
  bodies, closed ruled lofts, frame stations, slicing and through-holes.
- Preserve native extrusion topology so generic extruded solids can be placed
  and reused in subsequent native operations. Check aircraft replacement
  combinations, real rib cuts, source persistence and browser previews.
- Use project/class identity consistently in compiler method IDs, full and scoped
  catalogues, drafts, runtime traces, and recipe lookup. Keep existing MT files,
  logical references and filesystem names unchanged.
- Preserve unambiguous legacy recipe/annotation IDs, reject ambiguous IDs and
  duplicate durable identities, and invalidate compiler caches when project
  identity metadata changes.
- Keep same-named MT classes in different projects distinct in the method
  catalogue, recipes, and runtime. Restore the wing, tail, pylon, blended-wing
  body, and aircraft configurator previews without renaming their MT classes.
- Check every active User Library MT outside `old`, including declared caller
  inputs, native geometry, configuration variants, and repaired 3D/node views.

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
