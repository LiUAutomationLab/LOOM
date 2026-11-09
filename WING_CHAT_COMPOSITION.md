# Build a solid wing through chat

This is a bounded construction workflow, using existing MT classes. It works
through the deterministic chat tools without a configured language model too.
The LangGraph supervisor calls the same read-only construction planner when a
model is configured. The separate Preview button compiles and evaluates the MT;
chat replies never save files.

## Classroom exercise

1. Restart the backend after updating the code and rebuild the frontend with
   `npm run build` in `ui` (or use the usual development launcher).
2. Open **User Library → SplineWing → WingChatExample**. This file initially
   contains one `HalfWing` instance and four public surfaces. It has no solid.
3. Open **Chat** and send: **Build a left wing solid using HalfWing.**
4. In **Surface provider**, select **Reuse algorithm.left**. Leave upperSkin,
   lowerSkin, rootCap and tipCap selected. Review the instance and output names.
5. Click **Preview solid composition**. Expect a valid closed native solid,
   positive volume, four faces, a nonempty preview mesh and the exact MT diff.
6. Click **Add verified composition to MT draft**. Inspect **MT source**:

   ```mt
   methodSignature {
     // Existing signature retained.
     output Solid chatSolid source algorithm.chatVolume.solid;
   }
   algorithm {
     // Existing HalfWing and skin declarations retained.
     module Geometry.Solids.ClosedSurfaceSolid chatVolume;
     chatVolume.surfaces = [left.upperSkin, left.lowerSkin, left.rootCap, left.tipCap];
   }
   ```

7. Inspect **Node modeller**: a real `ClosedSurfaceSolid` MT instance is connected
   to the existing `HalfWing` and the public output. Inspect **3D**. Existing skin
   surfaces remain visible; hide them through the normal visibility controls if
   you want to view the solid alone.
8. **Save the MT file**, reload it and confirm the solid remains. Change span,
   sweep, chord or strength in Configure and confirm the saved MT composition
   drives the updated geometry.

The initial surfaces and the finished solid have the same exterior shape.
The native closure/volume checks and the new MT operation distinguish the solid;
the appearance alone does not establish that it is solid.

## Additional checks

- Deselect tipCap and preview: the open shell must be rejected, without changing
  the current draft or any MT file. Restore all four faces and preview again.
- Choose **Create a new instance** instead: review the typed input expressions.
  Existing instance bindings, matching host inputs and MT configuration defaults
  supply suggestions. Empty required bindings must be supplied before preview.
  The diff must include a new `HalfWing`, explicit input assignments and the solid
  module. It adds a separate wing; it does not replace the current one.
- After preview, change an input field: the old preview is cleared. After changing
  the source or library, request another plan. Earlier snapshots cannot be applied.
- Ask **Find methods producing Solid.**, or choose Solid in the chat tools. Check
  the reported contracts and runtime requirements rather than assuming every
  declared method is executable.

## Scope and implementation

- The KG now attaches `outputs.name.visibility` to the declared public output
  port, including names shared with an input. Instance visibility remains attached
  to its instance. Index version v22 rebuilds previous facts.
- SplineWing is enabled as a demonstration project on a fresh knowledge index.
- Modern `algorithm.*` selections are recognized by chat.
- The planner reads scoped MT signatures and bindings. This first composition
  connects individually declared `Surface` outputs to the existing
  `Geometry.Solids.ClosedSurfaceSolid` contract. Users select the faces; type
  compatibility alone never proves a closed shell.
- The preview endpoint preserves existing source and annotations, inserts actual
  MT module declarations and a public output, checks types and dependency scope,
  runs the normal CAD backend, checks closure, validity, volume and preview mesh,
  and indexes the proposed draft. It rejects stale source/library snapshots,
  collisions, invalid bindings, missing caps and recursive self-instantiation.
- No Python wing-shape implementation or separate canvas model was added.
- The preview checks the current configured values. Automated tests exercise
  small, nominal and larger cases; this is not a proof for every possible input.
- General reusable-class extraction, arbitrary multi-file creation and automatic
  rib/Loop construction through chat are subsequent tasks. This workflow does
  not claim those capabilities.

Relevant files: `mt_solid_composition.py`, `studio_chat_construction.py`,
`mt_index_extract.py`, `studio_chat.py`, `ui/src/SolidCompositionEvidence.jsx`,
and `tests/test_wing_chat_composition.py`.

Run the regression checks with:

```powershell
.venv\Scripts\python.exe -m unittest tests.test_wing_chat_composition -v
```

Verified on 2026-11-06: all nine integration tests pass both in the working
checkout and in an export of the staged branch files. These include the HTTP
preview endpoint, deterministic and model-tool routing (with a stub supervisor),
KG visibility, three parameter sizes, existing-instance reuse, save/reload,
preservation of existing geometry and rejection cases. The staged frontend also
builds successfully. Browser checks confirmed the source diff, applying to an
unsaved draft, the new module and wires in Node modeller, and the native solid
in 3D. No live external-model response or unrestricted class generation was
claimed or tested.
