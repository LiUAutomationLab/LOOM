# Node modeller connector cleanup — 2026-11-06

The custom orthogonal routing and dependency header attachment points have been
removed at the user's request. Both views use React Flow's original curved
Bezier connectors and normal fit/drag behavior again. Implementation wires
attach to the original input/output port handles.

The remaining changes are visual cleanup:

- Long script labels no longer cover the canvas; selecting a wire shows its
  binding, source ports and script paths in the connection inspector.
- Repeated script paths are combined only when their source and target ports
  are identical. Different ports keep separate wires. In the SimpleFuselage
  regression fixture, 48 paths become 42 curves; all 48 paths remain inspectable.
- Selecting a node or wire fades unrelated connections.
- Script dependencies are thinner and lighter by default, with full contrast
  on hover or selection. Ordinary curves render behind the node boxes.
- Modelling view retains its earlier one-connector-per-node-pair overview.
- Public output labels show their actual MT source mappings.

There are no routing lanes, obstacle grids, custom edge components or extra
dependency handles. Source, geometry and saved node coordinates are not changed
by this cleanup. The previous routing module and its tests were removed.

Verification:

```powershell
cd ui
node --test test-body-connections.mjs test-mt-instance-graph.mjs test-body-popout-layout.mjs
npm run build
```

The connection tests verify original port identities, distinct-port separation,
retention of every dependency path, source-backed deletion targets, stable edge
IDs, selection highlighting and graph immutability. The other tests cover
dragged/saved positions, docking state and typed connection validation.

Refresh LOOM to load the rebuilt UI. Select a node to focus its connections,
or select a curved wire to inspect details. Old screenshots and routing
measurements in `output/` describe superseded experiments.
