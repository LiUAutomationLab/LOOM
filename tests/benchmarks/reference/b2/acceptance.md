# B2 numerical reference acceptance

**NOT_ACCEPTED_MISSING_GH_REFERENCE**

GH evidence must come from an actual execution of the pinned official definition. Local arithmetic/native tests do not substitute for it.

| Case | Runs | Length (m) | Height (m) | Radius (m) | MT invariants | Actual GH comparison |
|---|---:|---:|---:|---:|---|---|
| small | 2 | 3.0 | 0.8 | 0.03 | PASS | PENDING |
| nominal | 8 | 8.0 | 2.0 | 0.08 | PASS | PENDING |
| larger | 24 | 18.0 | 3.5 | 0.12 | PASS | PENDING |

| Criterion | Small | Nominal | Larger |
|---|---|---|---|
| MT: joint_coordinates_and_order | PASS | PASS | PASS |
| MT: beam_connectivity_and_order | PASS | PASS | PASS |
| MT: native_beam_lengths | PASS | PASS | PASS |
| MT: native_joint_measurements | PASS | PASS | PASS |
| MT: baseline_endpoints | PASS | PASS | PASS |
| MT: native_bounds | PASS | PASS | PASS |
| GH comparison: joint_coordinates_and_order | PENDING | PENDING | PENDING |
| GH comparison: beam_connectivity_and_order | PENDING | PENDING | PENDING |
| GH comparison: native_lengths | PENDING | PENDING | PENDING |
| GH comparison: native_bounds | PENDING | PENDING | PENDING |
| GH comparison: native_solid_measurements | PENDING | PENDING | PENDING |

## Evidence

- small: [MT measurements](mt/small.json), [exact MT draft](mt/small.mt); GH comparison: PENDING.
  No captured Rhino/Grasshopper execution export exists for this case.
- nominal: [MT measurements](mt/nominal.json), [exact MT draft](mt/nominal.mt); GH comparison: PENDING.
  No captured Rhino/Grasshopper execution export exists for this case.
- larger: [MT measurements](mt/larger.json), [exact MT draft](mt/larger.mt); GH comparison: PENDING.
  No captured Rhino/Grasshopper execution export exists for this case.

B3 may proceed to reference acceptance only after B2 is accepted. B1 smooth loft remains a separate geometry capability task.

This record covers numerical reference geometry; source/Node/3D regressions are verified separately.
