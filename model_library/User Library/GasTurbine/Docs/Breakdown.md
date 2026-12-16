# Gas turbine: breakdown

4,198 parts are drawn with every blade shown. Levels: **1** simple shape with the right main sizes; **2** recognisable part with its main features;
**3** full detail, as far as our own estimates go.

| Section | Parts | Drawn | Level | Made with |
|---|---|---|---|---|
| Inlet | Two casing halves with bell, inner cone and 6 struts; 24 turning guide vanes with spindles, bushes, levers, nuts and turning ring | 100 | 2, vanes 3 | Revolve, loft, union |
| Compressor stage 1 | Disc with 29 dovetail slots, spacer ring, 29 blades with platform and root, 32 turning vanes with their gear | 161 | 3 | Sketch, loft, extrude, revolve, round pattern |
| Compressor stages 2 to 4 | The same roots and spacer rings; 36 turning vanes with their gear in stage 2; fixed vanes hooked into the casing in stages 3 and 4 | 371 | 3 | As stage 1 |
| Compressor stages 5 to 14 | 10 discs with one groove round the rim, 854 blades with platform and hooked root, 976 vanes hooked into casing grooves | 1,840 | 3 | As stage 1, roots by revolve |
| Rotor shafts and tie bolts | Front stub shaft, centre shaft, rear stub shaft, 12 + 12 tie bolts | 27 | 2 | Revolve, hole rings |
| Compressor and turbine casings | Four halves with split flanges, holes, vane grooves, bleed slots behind rows 5 and 9, bleed ports | 4 | 2 to 3 | Revolve, extrude, cut |
| Combustor | Casing halves, annular liner, jacket, diffuser, 16 struts, 24 burners, fuel ring and pipes | 76 | 2 | Revolve, pipe, pattern |
| Turbine stage 1 | Disc with 67 fir-tree slots, cover plates and bolts, 67 hollow blades with ribs, 34 cooling holes each and recessed tip, dampers, 36 hollow vanes, hooked shroud segments, carriers | 275 | 3 | As compressor stage 1, plus cuts with cores |
| Turbine stages 2 to 4 | 3 discs with fir-tree slots, cover plates and bolts, 169 blades (stage 2 hollow, 14 cooling holes each), dampers, 108 hooked vanes pinned to diaphragms, seals between the diaphragms and the disc arms, shroud segments, carriers | 761 | 3 | As turbine stage 1 |
| Bearings | Two journal bearings with 5 pads each, thrust bearing with 16 pads | 38 | 2 | Revolve |
| Exhaust | Casing halves with 6 struts, diffuser, tail cone, 16 thermocouples | 22 | 2 | Revolve, loft |
| Casing bolts | Split-flange studs, end-flange studs, burner studs | 504 | 2 | Own stud, pattern |
| Base frame | Long beams, cross beams, columns | 12 | 2 | Extrude, box |
| Piping | Bleed, oil and fuel pipes | 7 | 1 | Bent tube |

## Checks made

- Every blade drawn: the machine builds with no errors.
- Clashes: no two parts share more than 1 mm³. Of 18,583 pairs with overlapping boxes, 4,346 were intersected: up to 6 evenly spread ones of each kind of meeting.
- Rotor turned by 7.3° and 41°: no rotor part shares more than 1 mm³ with a standing part.
- No strength, heat, flow, vibration or life check was made beyond the figures in the specification. The roots of every stage are sized by proportion, not by stress.

## Missing

- The loading gap and the lock pieces of the groove roots (compressor stages 5 to 14) and of the vane grooves.
- Seals under the compressor vanes, whose inner ends stand free 1 mm over the rotor.
- Shaft and oil seals, oil supply inside the bearings, the cooling air's way through the rotor, and swirl passages inside the burners.
- Igniters, flame detectors, vibration probes, wiring, actuators of the turning vanes, insulation, inlet filter and enclosure.
- Tolerances, surface finish, drawings, welds and thread forms.

## What LOOM does not do well yet

- Opening every blade at once blanks the page (reported). The default view therefore draws every eighth blade and vane with the casing closed and every
  fourth with it open.
- A model may use 600,000 evaluation steps. This one uses about 575,000 with every blade, so more detail needs a higher limit or cheaper ways to build it.
- The fillet tool leaves ragged corners where an airfoil meets its platform (reported). The blade feet are lofted instead.
- Joining several bodies in one step can lose one without a warning (reported). They are joined one by one.
- Standard studs stop at M20, so the large studs are our own part.
- There is no tool for airfoils, blade rows, fir-tree roots or cooling holes; they are classes in this project.
