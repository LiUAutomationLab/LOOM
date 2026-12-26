# MT hardware: holes, threads and fasteners

How MT models holes, ISO threads and fasteners, how to keep a model's tree short when it has many of them, and the naming rules that keep the standard
library and user models from clashing. The classes live in `model_library/Standard Library/Geometry/15Hardware/`; the kernel is
`mtstudio/kernel/geometry_hardware.py` (hole wizard and fastener geometry, ISO/ASME dimension tables), `geometry_holes.py` (hole records and drilling
outputs), `geometry_thread.py` (ISO 261, Unified and pipe thread data, helical threads, tapped holes), `geometry_thread_forms.py` (trapezoidal, Acme and
buttress forms, multi-start threads, threads on a face), `geometry_fastener.py` (turned fasteners) and `geometry_fasteners_check.py` (fit checks).

## Classes

| Class | Makes | Use it for |
| --- | --- | --- |
| `HoleWizard` | one simple, counterbore, countersink or tapped hole at a point | a single hole |
| `IsoHoleSeries` | the same hole at every point of a list, **one module** | bolt circles, rows, grids |
| `IsoTappedHole`, `IsoTappedHoleSeries` | an ISO threaded hole (cosmetic or modeled), one or many | tapped holes |
| `IsoThreadedRod` | an ISO threaded rod along a line | studs, lead screws |
| `FastenerPart` | one screw, bolt, nut or washer (or a stack part) | the primitive behind the others |
| `IsoScrew`, `IsoHexBolt`, `IsoNut`, `IsoWasher` | the same, with a friendlier form | single fasteners |
| `IsoFastenerStack` | bolt, two washers and nut through a grip | one bolted joint |
| `IsoFastenerSeries` | the same fastener at every point of a list, a **list of parts from one module** | the fifty screws of a panel |
| `FastenerInHole` | an ISO fastener seated in a hole picked on its wall and opening | a screw in an existing hole |
| `StandardPart` | a dowel pin (ISO 2338), ball bearing (ISO 15) or other standard part that is not an ISO fastener, along an axis | pins and bearings |
| `ThreadOnFace` | a thread on an existing shaft or bore face | threading a face you already have |
| `TurnedFastener`, `TurnedFasteners`, `TurnedFastenersAt` | a rivet, collar, nut or bush from a stepped outline, one or many | fasteners that are solids of revolution |

Threads: ISO metric (ISO 261 / ISO 68-1, sizes M1.6 to M64, coarse and fine pitches; tolerance classes 6g, 6h, 6e external and 6H, 6G internal), Unified
inch (ASME B1.1 UNC/UNF, classes 1A-3A and 1B-3B), pipe G (ISO 228-1), R (ISO 7-1) and NPT (tapered threads are cosmetic only), and in
`geometry_thread_forms.py` trapezoidal, Acme and buttress forms, with multi-start threads. Fasteners and the hole wizard take the metric sizes and the inch
sizes 1/4 to 3/4 (UNC), built to ASME B18.3/B18.2.1/B18.2.2/B18.21.1 (see MT_DRILLING.md, Inch sizes). `detail` is `cosmetic` (plain at the minor diameter, the thread named in the part's `Thread` property) or `modeled` (a real helix; slower and a
heavier model, so build with cosmetic and switch to modeled for the final model).

## Keeping the tree short

A model with fifty fasteners should not have fifty lines in the Browser. Two ways, which work together:

1. **Write them as a series.** `IsoHoleSeries`, `IsoTappedHoleSeries` and `IsoFastenerSeries` take a list of points (`at`) and are one module and one
   line in the tree and in the MT source, however long the list. Each fastener is still its own solid, so each is still its own line of the bill of
   materials (`Part number`, `Thread`, `Standard` properties). Each hole is recorded in the solid's `Holes` property. See
   `User Library/CADToolsExample/Parts/Made/MachinedPlate.mt`.
2. **Let the Browser fold alike features.** The Browser's Features list folds, for display only, and never changes the source:
   - a **family**: three or more modules of one class whose names differ only by a trailing number (`deckHole0` to `deckHole7`) become one row
     `deckHole x8`;
   - a **category**: four or more remaining hole, fastener, weld or placement modules become one row (`Holes`, `Fasteners`, `Welds`, `Placements`;
     the categories are in `ui/src/classPresentation.js`);
   - a **run**: four or more remaining modules of one class in a row become one row such as `Strut x5`.

   A group opens with a click, when a module inside it is selected, and while a search or the problems filter is on; a group with a failing module shows
   the failure mark. The Browser toolbar's *Group alike features* button turns folding off and on (remembered per browser). The grouping code is
   `ui/src/browserGroups.js`. Bodies are already one row per output (a series' parts are one `screws x4` row).

Name numbered modules with a common stem (`deckHole0`, `deckHole1`) and the Browser can fold them; one-off holes keep their own names.

## Names

- **Standard hardware classes carry the `Iso` prefix** (`IsoScrew`, `IsoNut`, `IsoWasher`, `IsoThreadedRod`, ...). A user class named `Screw` or `Nut` used to
  collide with the standard ones; the prefix keeps the common words free.
- **A user class may not take the short name of a standard-library class.** `create_file` refuses it
  (`mtstudio/studio/studio_naming.py: check_new_name`), and `name_clashes` audits a library. `tests/test_naming.py` also checks the standard library has
  no repeated short names.
- **Never name an input after an MT keyword** (`class`, `module`, `method`, `value`, `output`, `input`, `parameter`, ...): the call cache's fingerprint reads
  such a name as a class reference and the evaluation fails with a `TypeError`. `tests/test_naming.py` scans the standard library for them. Use `tolerance`,
  not `class`.
- Reach a standard class by its full path in models you share (`Geometry.Hardware.IsoScrew`).

## Checks and exports

- *Threads > Fit check* (`export:fastenercheck`): every ISO screw, bolt and nut is found again from its solid and checked for clearance holes, thread match,
  engagement, the bolt standing a pitch beyond its nut and the unthreaded shank not running into the nut.
- *Threads > Thread table* (`export:threadtable`): the ISO 261 series as CSV.
- The bill of materials lists every fastener by `Part number` with `Thread` and `Standard`.
