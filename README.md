# MT Studio

MT Studio is a file-backed editor for MT models. The Node modeller, MT source
editor, and 3D point/line preview all operate on files in `model_library`.
There is no database or AI service required to run the application.

## Library

The GUI and Windows folder hierarchy use the same two roots:

```text
model_library/
  Standard Library/
    Geometry/
    Engineering/
    Analysis/
    Optimization/
    Production/
  User Library/
    aircraft/
    house/
    <NewProject>/
      <ProjectModel>.mt
      library/
        <ReusableGroup>.mt
```

Numbered subfolders inside each domain are shown without their prefixes and are
omitted from MT class names. For example, `Standard Library/Geometry/02Points/PointXYZ.mt`
is still referenced as `Geometry.Points.PointXYZ`. A class in
`User Library/house/Components/RibFrame.mt` is referenced as
`house.Components.RibFrame`.

**New project** creates a unique folder and its `library` subfolder under
`User Library`. **New MT file** and **Import CPACS** create a matching project
folder by default and store the MT file at its root. Their Destination selector
can instead place a file in an existing project. Existing files remain editable in the source editor.
Extracted classes and groups are stored in that project's `library` folder.
User Library MT files can be deleted from the file toolbar or by right-clicking
their tree entry. Deletion requires confirmation and is blocked when another
MT file references the class. Standard Library files cannot be deleted in the UI.
User Library folders can be deleted from their tree menu, including project
folders and their contents. The dialog requires the folder name and lists its
contents; deletion is blocked if an outside MT file references a class inside.
In the 3D view, Ctrl-click multiple objects and right-click to create a
reusable MT group. That action writes a new class file and updates and saves
the originating project MT file without changing its wireframe.

## CPACS Import

**Import CPACS** accepts a local CPACS XML file and writes a new parametric MT
file into a new project by default, or an explicitly selected existing project.
It imports aircraft **wing and fuselage skeletons**:
two points per section (leading and trailing), one chord line per section, and
leading/trailing connectors for wing segments. It reads airfoil x coordinates
only to determine chord extent. The resulting MT contains only point and line
methods, one local frame, and editable parameters for wing offsets, section
offsets, chord lengths, positioning distances, sweep angles, and dihedral angles.
For fuselages it creates section center and top/bottom/left/right points, section
connectors, and longitudinal rails. Section positions and profile scales are
editable MT parameters. Standard superellipses and rectangles contribute their
cardinal points; for a point-list profile the cardinal extrema are used.
The preview shows the authored side, without mirroring symmetry.

This is a deliberately limited wireframe translator, not a full CPACS geometry
implementation. Nacelles, rotors, control surfaces, full profile curves,
surfaces, solids, and internal structure are omitted. Rotated component, section, or
element transformations and negative scales are rejected rather than
silently approximated. Only `absLocal` translations are supported. A wing needs airfoil `pointList/x` data; positioning
references must point to earlier sections. Imported source XML is not stored; the generated MT
file is the editable project artifact. The positioning vector follows the
[CPACS positioning definition](https://www.cpacs.de/documentation/CPACS_3_4_0_Docs/html/078d005d-1551-0839-b03a-0677c404a45a.htm).

## Run

Python 3.10+ and Node.js are needed. The Python backend requires no pip
packages.

```powershell
Push-Location .\ui
npm ci
npm run build
Pop-Location
.\start-studio.ps1
```

Open http://127.0.0.1:3031/. Source and node edits share an in-memory undo/redo
session. Saving writes the MT file and preserves a backup; reloading begins a
new undo/redo session.
