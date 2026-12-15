# Rules of thumb a shop applies

Read with `skill_read manufacturability-review` and `reference=rules`. These are starting points that most shops accept, not limits
from a standard: the shop that makes the part has the last word, and a process skill (machined-part, sheet-metal-part, moulded-part,
weldment, turned-part) may hold tighter numbers for MT's own classes. Quote the rule and the measured value in a finding.

## Machined (milled, drilled)

| What | Rule of thumb | Why |
|---|---|---|
| Inside corner of a pocket | radius at least the cutter radius, and about 1/3 of the pocket depth or more | a sharp inside corner needs EDM or a tiny cutter |
| Pocket depth | up to about 4 x the cutter diameter (3 x is cheaper) | long cutters chatter and break |
| Drilled hole depth | up to about 5 x the diameter; deeper needs peck or gun drilling | chip clearing |
| Hole sizes | standard drill and reamer sizes; clearance holes from the ISO 273 series (the hole wizard table) | no special tool |
| Thin wall | metal 1 mm or more, machined plastic 1.5 mm or more | it vibrates and bends under the cutter |
| Setups | every face a tool must come from is a setup; keep features on as few faces as possible | each setup is handling time and a new datum |
| Stock | finished size inside a stock size you can buy, with about 1-2 mm on machined faces | plate, bar and block come in fixed sizes |

## Sheet metal (laser or punch, press brake)

| What | Rule of thumb |
|---|---|
| Inside bend radius | at least the thickness for mild steel and soft aluminium; harder alloys (6061-T6, stainless) more |
| Flange length | at least about 4 x the thickness, so it sits on the die |
| Hole near a bend | hole edge at least 2.5 x thickness + bend radius from the bend, or it stretches |
| Hole size and edge distance | hole diameter at least the thickness; hole edge at least the thickness (2 x is better) from the sheet edge |
| Bend relief | where a bend ends at an edge: relief at least the thickness wide and past the bend radius |
| Thickness | a stock gauge: 0.5, 0.8, 1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6 mm |
| Nesting | flat parts that nest well on a stock sheet (`nesting.yield`); a part longer than the brake needs another shop |

## Moulded and cast

| What | Rule of thumb |
|---|---|
| Wall | even; injection-moulded plastics about 1-3.5 mm; changes in wall gradual (3:1 taper) |
| Draft | at least 0.5-1 deg per side on faces along the pull, more for texture; die casting 1-2 deg, sand casting 2-3 deg |
| Ribs | about 50-60 % of the wall they stand on, up to 3 x the wall high |
| Bosses | outside about 2 x the hole; tied to a wall by a rib, not standing alone |
| Corners | inside radius at least half the wall, outside = inside + wall |
| Undercuts | each one is a side action or a hand-loaded insert: avoid or move to the parting line |

## Welded (weldment)

| What | Rule of thumb |
|---|---|
| Access | the torch reaches every bead at about 45 deg; no bead inside a closed box |
| Size | a fillet weld leg no larger than the thinner member |
| Sections | stock tube and angle sizes, as few different ones as possible (cut list) |
| Distortion | welds balanced about the part; long runs stitched; machine after welding where a size matters |
| Every joint welded | `weld.coverage` finds members that touch with no bead |

## Turned

| What | Rule of thumb |
|---|---|
| Slender parts | free length up to about 4 x the diameter, longer needs a tailstock or steady |
| Shoulders | an undercut (relief groove) where a thread or a ground diameter meets a shoulder |
| Inside corners | the tool's nose radius (0.4 or 0.8 mm), not sharp |
| Bar | a stock bar diameter just above the largest diameter |

## Printed (FDM, prototype quantities)

Overhangs up to about 45 deg without supports, walls 1 mm or more (two perimeters), holes print undersize: drill or ream to size.

## Process by quantity (rough)

| Quantity | Usual processes |
|---|---|
| 1-10 | machined from stock, fabricated (laser, bend, weld), printed |
| 10-1,000 | laser and bend, CNC, investment or sand casting near the top |
| 1,000 and up | injection moulding, die casting, stamping, extrusion |

The break-even of a tooled process is the tooling cost over the saving per part: a mould at 15,000 USD that makes a part for 0.80 USD
instead of 12.00 USD machined pays off after 15,000 / (12.00 - 0.80) = about 1,340 parts. Say this sum when suggesting a switch.
