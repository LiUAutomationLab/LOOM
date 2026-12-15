# Fit limits and general tolerances

Read with `skill_read tolerances-and-fits` and `reference=fits`. Deviations in micrometres (um) from the nominal size, upper/lower,
from ISO 286-2. A size on a band edge belongs to the lower band (6 mm is "over 3 to 6"). Check a size outside these bands in the
standard or the maker's table; never guess a deviation.

## Holes

| Hole | over 3 to 6 | over 6 to 10 | over 10 to 18 | over 18 to 30 | over 30 to 50 |
|---|---|---|---|---|---|
| H7 | +12/0 | +15/0 | +18/0 | +21/0 | +25/0 |
| H8 | +18/0 | +22/0 | +27/0 | +33/0 | +39/0 |

H7, H8 and H9 are the reamed fits of MT's hole wizard (Specs/hole_fits.json, the same bands), built at the middle of the band.

## Shafts

| Shaft | over 3 to 6 | over 6 to 10 | over 10 to 18 | over 18 to 30 | over 30 to 50 |
|---|---|---|---|---|---|
| f7 | -10/-22 | -13/-28 | -16/-34 | -20/-41 | -25/-50 |
| g6 | -4/-12 | -5/-14 | -6/-17 | -7/-20 | -9/-25 |
| h6 | 0/-8 | 0/-9 | 0/-11 | 0/-13 | 0/-16 |
| k6 | +9/+1 | +10/+1 | +12/+1 | +15/+2 | +18/+2 |
| m6 | +12/+4 | +15/+6 | +18/+7 | +21/+8 | +25/+9 |
| n6 | +16/+8 | +19/+10 | +23/+12 | +28/+15 | +33/+17 |
| p6 | +20/+12 | +24/+15 | +29/+18 | +35/+22 | +42/+26 |
| s6 | +27/+19 | +32/+23 | +39/+28 | +48/+35 | +59/+43 |

## Working a fit

Clearance at its largest = hole upper - shaft lower; at its smallest = hole lower - shaft upper. A negative clearance is interference.

| Fit at 20 mm | Hole | Shaft | Clearance (+) or interference (-) | Kind |
|---|---|---|---|---|
| H7/g6 | 0/+21 | -7/-20 | +7 to +41 | clearance |
| H7/h6 | 0/+21 | 0/-13 | 0 to +34 | clearance (locating) |
| H7/k6 | 0/+21 | +2/+15 | -15 to +19 | transition |
| H7/p6 | 0/+21 | +22/+35 | -35 to -1 | interference |
| H8/f7 | 0/+33 | -20/-41 | +20 to +74 | clearance (running) |

A dowel pin 6 m6 (+4/+12) in a 6 H7 hole (0/+12): -12 to +8 um, a transition fit that holds the pin; its other end goes in a
clearance hole (or a second H7 hole only when the pin must locate both parts).

## General tolerances, ISO 2768-1 (linear sizes, mm)

| Class | 0.5 to 3 | over 3 to 6 | over 6 to 30 | over 30 to 120 | over 120 to 400 | over 400 to 1000 |
|---|---|---|---|---|---|---|
| f (fine) | +/-0.05 | +/-0.05 | +/-0.1 | +/-0.15 | +/-0.2 | +/-0.3 |
| m (medium) | +/-0.1 | +/-0.1 | +/-0.2 | +/-0.3 | +/-0.5 | +/-0.8 |
| c (coarse) | +/-0.2 | +/-0.3 | +/-0.5 | +/-0.8 | +/-1.2 | +/-2 |

A size that needs less than its general tolerance gives it gets its own; one that can take more does not need a looser note.

## Recording a fit MT has no field for

The shaft example below keeps its seat a parameter at nominal and carries the fit as a property the bill of materials lists. No check
reads the property: say so in the reply. Volume: pi x 4^2 x 30 = 1508.0 mm3.

```mt
// expected volume: 1508.0 mm3
MT BearingPin {
  descriptor { usage Template; }
  about { summary "Tolerances reference example: an 8 mm pin for a bearing bore, modelled at nominal, its k6 fit carried as a part property."; }
  outputs {
    output Solid solid source steps.fitNote.solid;
  }
  parameters {
    // bearingSeat: 8 k6 (+0.010/+0.001), ISO 286, for the inner ring of a 608 bearing; modelled at nominal
    parameter Length bearingSeat domain [0.002 m,0.1 m] default 8 mm;
    parameter Length length domain [0.005 m,0.5 m] default 30 mm;
  }
  steps {
    module Geometry.Planes.StandardPlane base;
    base.orientation = "XY";
    module Geometry.Sketches.Sketch section;
    section.plane = base.plane;
    section.entities = ["circle seat O 4mm", "dim diameter seat #0"];
    section.dimensions = [inputs.bearingSeat];
    module Geometry.Solids.ExtrudeClosedProfile pin;
    pin.profile = section.profile; pin.plane = section.plane; pin.distance = inputs.length;
    module Geometry.Operations.AssignMaterial steel;
    steel.solid = pin.solid; steel.material = "Steel";
    module Geometry.Operations.SetProperty fitNote;
    fitNote.solid = steel.solid; fitNote.name = "Fit"; fitNote.value = "8 k6 bearing seat (ISO 286), general ISO 2768-m";
  }
}
```
