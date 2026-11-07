# Wing tutorials 0–3: instructor notes

Open `http://127.0.0.1:3031/tutorials/loom-wing/` after starting the current LOOM
backend and building its UI. These handouts and their relative source links are
served locally; no external fonts, CDN or live model is needed for the core work.

The checkpoints live here, outside the indexed model library. Import exactly one
`WingTutorial` snapshot into the chosen User Library. Back up existing coursework
first. Keep reusable classes in `WingTutorial/library`, since chat's project
template selector uses that folder. A normal new project is enabled for KG
indexing; WingTutorial is also explicitly enabled as a demonstration on fresh indexes.

| Lesson | Entry file | Public result | Minimum acceptance evidence |
|---|---|---|---|
| 0 | TutorialWing.mt | Finished reference wing | Student identifies actual route, source snapshot and zero model calls for the Inspect button. |
| 1 | TutorialSection.mt | Two SplineCurve outputs | Shared endpoints, controllable chord and independent strengths; unit mismatch rejected. |
| 2 | TutorialWing.mt | Four Surface faces and section list; no Solid | Tip Y = -5 m, leading-edge setback 2.886751 m at defaults; bad cap orientation rejected. |
| 3 | TutorialWing.mt | One closed Solid, hidden intermediate geometry | Reviewed MT diff, actual module/wires, positive native volume, saved source and successful reopen. |

Default wing inputs: span 10 m, sweep 30 deg, root chord 3 m, tip chord 2 m,
upper strength 0.5, lower strength 0.35. The wing is a geometric teaching model,
not an aerodynamic airfoil specification. Full-span convention means the modelled
left half reaches -5 m. Reference volume is 2.5346527777777776 m³, area
26.861062308805348 m², with four faces. Use tolerances; preview triangle counts
are backend/tessellation dependent.

## Teaching the agent accurately

- The graph has two nodes, supervisor and skills. Skills dispatches several
  deterministic tools; this is not a collection of independent autonomous agents.
- Explicit Inspect/Find buttons and recognized construction requests have
  deterministic routes. Ordinary inspection questions can invoke a configured
  model. The new activity view reports actual invocation count and chronological
  node events, not merely whether a model is configured.
- Source context can compile/evaluate the existing draft. Read-only chat means
  no MT rewriting, not no computation.
- A producer contract is a candidate, not a geometry proof. Native preview,
  reviewed draft insertion and Save are separate actions outside the graph.
- The construction log records observed draft application and actual successful
  Save responses. Save can add diagram annotations, so its content hash can
  differ from the reviewed proposed hash. `exact_reviewed_draft` compares the
  draft supplied to Save with the applied proposal, before those annotations.
- Session construction events clear on reload; students download that log before
  reloading. Agent-turn activity is persisted in file-scoped chat history.
- The activity UI displays bounded evidence and redacts credential-like fields
  and BREP payloads. Old conversations do not gain invented routing/timing.
- A failed external model connection currently reports a generic error rather
  than persisting a completed activity turn. No provider credentials are displayed.

The optional LLM exercise requires an instructor-configured reachable model. We
test dispatch with a stub supervisor; these tests do not establish live model
answer quality. Do not present the deterministic construction demonstration as
an LLM inventing a wing or executing arbitrary new MT classes.

## Boundaries of this release

Lessons 1–2 use guided source edits with KG/chat inspection and discovery.
Lesson 3 uses the supported generic Surface-output → ClosedSurfaceSolid
composition. Automatic class generation, arbitrary subgraph extraction,
rib/Loop construction through chat and a read-only native-error diagnostics tool
remain subsequent work. Existing fuselage tutorials and student projects are
not migrated or replaced by this series.

## Reproduce the checks

From the repository root:

```powershell
.venv\Scripts\python.exe tools\verify_wing_tutorial.py
.venv\Scripts\python.exe -m unittest tests.test_wing_tutorial tests.test_wing_chat_composition -v
cd ui
node --test test-agent-activity.mjs test-body-connections.mjs test-mt-instance-graph.mjs test-body-popout-layout.mjs
npm run build
```

The capture script evaluates each independent checkpoint in a temporary library,
records actual native measurements and a no-model inspection trace, and creates
ZIPs containing exactly that checkpoint's MT files. It never rewrites a student's
project. The test suite checks hashes, archive contents, handout links, scope,
model/deterministic routing, native errors, composition, graph presence,
parameter changes, source persistence and the tutorial HTTP path boundary.

Browser checks use an isolated temporary User Library: inspect activity,
preview the solid, apply its MT draft and save. The captured real UI screenshot
is `shared/img/wing-agent-activity.png`.

Verified on 2026-11-06: 17 backend integration tests, 36 frontend checks and the
production UI build passed. Browser checks confirmed loaded checkpoint source,
the chronological graph events, a valid activity JSON download, native wing
preview, draft application and a successful Save receipt with
`exact_reviewed_draft: true`. The usual localhost app serves the new handouts.

The next teaching release should extend the same evidence cycle to one rib,
then repeated ribs in both Collections.Loop and scripted forms. First pilot
lesson 3 with a student and confirm they can explain the difference between
the graph turn, preview execution and saving without instructor intervention.
