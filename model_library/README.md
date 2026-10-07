# Modeling Template Library

This is the readable MT class library and the writable project area. Folder paths define class namespaces; class declarations remain local names.

Example:

```mt
MT SplineCurve {
  // local declaration
}
```

Referenced from another class as:

```mt
module Geometry.Curves.SplineCurve guideCurve;
```

## Domain roots

- `01Optimization`: DOE, optimizer, visualization, and optimization examples.
- `02Engineering`: physical product classes, engineering interfaces, and examples.
- `03Geometry`: geometry interfaces, points, planes, curves, profiles, solids, operations, boolean operations, assemblies, and examples.
- `04Production`: production equipment and process models.
- `05Analysis`: FEM, CFD, and analysis workflows.
- `Sandbox`: one writable directory per design.

## Catalog rules

- Directory numbers control display order only and are omitted from qualified names.
- Catalog entries are indexed incrementally by file hash in SQLite `library_object` and `library_catalog` rows.
- Every MT file has a `naturalLanguage` block.
- Geometry primitives do not contain an `engineering` block.
- Examples compose reusable classes; input-dependent primitives need not be independently visualizable.
- MT remains backend-neutral. Three.js and CAD operation mappings live in `config/adapters`, outside the class source.
- Exact port compatibility is generated from parsed MT interface contracts and is not duplicated as hand-written RDF.
- A library class is never copied into a project merely because it is instantiated.
- Copy-on-write creates one project-local class, records its base-class lineage, and rewrites only the chosen project reference.

## Sandbox hierarchy

```text
Sandbox/<ProjectName>/
  <ProjectName>.mt
  <ProjectOwnedClass>.mt
  <ParentClass>/
    <ExpandedChildClass>.mt
```

Only recursive expansion creates a child folder. Ordinary project-owned files at one level remain flat. Stable class and instance IDs in SQLite preserve identity even when display names change.
