MT ComponentPattern {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Copies parts of an assembly from where they stand (after their mates): in a row, round an axis, at points, along a curve, or in every like hole of a part. The copies read the first part, so they follow its mate, its place and its sizes. count is how many there are in all, the first included; copies gives the new ones only, since the first is still shown by its own step. kind row: each copy is (dx, dy, dz) further. round: each is turned by angle (0: evenly round) about axis, about a round face or edge clicked (axisAt on axisSolid), or about the upright axis through centre. points: one at each point, moved by the way from the first point (or from) to it. holes: click the hole the first part stands in (holeAt on holeSolid), and every other hole of that size and direction gets one, also after the holes change. curve: count parts along path, spacing apart (0: evenly over the whole curve, also all round a closed one), turned with it unless turnWithCurve is off; the first part stands at the start of the curve, flip starts from its other end. skip leaves out copies by number (1 is the first copy)."; useWhen "Use it in an assembly to repeat a part or a sub-assembly that is already in place: bolts in the holes of a flange, rollers of a conveyor, seats in a row. Inside a part, use LinearPattern or CircularPattern."; }
  outputs {
    value Line axis source parameters.axis optional;
    value Solid axisSolid source parameters.axisSolid optional;
    value Point centre source parameters.centre optional;
    value Point from source parameters.from optional;
    value Solid holeSolid source parameters.holeSolid optional;
    value Curve path source parameters.path optional;
    output List<Solid> copies;
  }
  parameters {
    parameter List<Solid> solids required;
    parameter String kind domain ["row", "round", "points", "holes", "curve"] default "row";
    parameter Integer count domain [2,500] default 3;
    parameter Length dx default 0 m; parameter Length dy default 0 m; parameter Length dz default 0 m;
    parameter Angle angle domain [-360 deg,360 deg] default 0 deg;
    parameter Line axis optional;
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
    parameter Point centre optional;
    parameter List<Point> points default [];
    parameter Point from optional;
    parameter Solid holeSolid optional;
    parameter List<Point> holeAt default [];
    parameter Curve path optional;
    parameter Length spacing domain [0 m,10000 m] default 0 m;
    parameter Boolean turnWithCurve default true;
    parameter Boolean flip default false;
    parameter List<Integer> skip default [];
  }
  steps {
    operation componentPattern;
  }
}
