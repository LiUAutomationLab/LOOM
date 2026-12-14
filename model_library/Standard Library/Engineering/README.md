# Engineering MT Classes

Recommended structure:

```text
01Interfaces/
02Aircraft/
03Furniture/
```

Engineering MT classes describe bounded physical assemblies and components: parameters, constraints, quantities, hierarchy, physical ports, and physical relationships. They can exist without geometry.

Engineering interfaces express physical intent such as attachment, containment, alignment, or adjacency. They do not pretend to solve geometric coincidence. When an Engineering class includes Geometry MT instances, their geometric interfaces are exposed separately and remain visible as distinct ports. The engineering connection and geometry connection are both explicit.

Engineering may reference Geometry classes for realization; Geometry must never reference Engineering classes. This keeps the geometric library reusable for aircraft, furniture, houses, submarines, and unknown future products.

Examples are normal MT classes intended for learning and experimentation. Project-specific classes belong in `User Library`, not here.

The aircraft, table, and bookshelf examples that used to live in
`User Library/Examples/Engineering` were removed; they are kept only as test
fixtures in `tests/fixtures/removed_models`.

