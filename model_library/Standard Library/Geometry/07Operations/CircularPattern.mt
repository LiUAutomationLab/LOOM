MT CircularPattern {
  descriptor { version "0.3"; usage Template; }
  naturalLanguage { summary "Circular array: count copies of a solid about an axis line, built from RotateSolid. The first copy is the original orientation. By default (angle 360 degrees) the copies are spread evenly over the full circle; a smaller angle spreads them over that arc from the first copy to the last (equal spacing: three copies over 90 degrees stand at 0, 45 and 90), and spacing step makes angle the angle between neighbouring copies instead. Use it for gear teeth, bolt circles, spokes, fins and a fan of louvres on a quarter of a lid. axisAt (a pick on axisSolid) takes the axis straight from a round face or an edge instead of an axis line. alignment left (the default) makes the original the first copy of the arc, centre the middle one, right the last; reverse turns the copies the other way. skip lists copy numbers to leave out (the original is 0 and cannot be skipped, the others are 1 to count - 1): skip [1, 3] leaves out the second and fourth places."; useWhen "Use it to place copies of a solid around an axis; for a straight row use LinearPattern, for a grid use RectangularPattern."; }
  methodSignature {
    value Solid solid source configuration.solid;
    value Line axis source configuration.axis optional;
    value Integer count source configuration.count;
    value Angle angle source configuration.angle;
    value String spacing source configuration.spacing;
    value Solid axisSolid source configuration.axisSolid optional;
    value List<Point> axisAt source configuration.axisAt;
    value String alignment source configuration.alignment;
    value Boolean reverse source configuration.reverse;
    value List<Integer> skip source configuration.skip;
    output List<Solid> solids source algorithm.solids;
  }
  configuration {
    parameter Solid solid required;
    parameter Line axis optional;
    parameter Integer count domain [1,512] default 6;
    parameter Angle angle domain [0.001 deg,360 deg] default 360 deg;
    parameter String spacing domain ["spread", "step"] default "spread";
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
    parameter String alignment domain ["left", "centre", "right"] default "left";
    parameter Boolean reverse default false;
    parameter List<Integer> skip default [];
  }
  algorithm {
    let List<Solid> solids = [];
    for each n in inputs.skip {
      check n >= 1 and n < inputs.count;
    }
    if count(inputs.axisAt) > 0 {
      module Geometry.Operations.CircularLayout layout;
      layout.solid = inputs.axisSolid;
      layout.at = inputs.axisAt;
      layout.count = inputs.count;
      layout.angle = inputs.angle;
      layout.spacing = inputs.spacing; layout.alignment = inputs.alignment; layout.reverse = inputs.reverse;
      for each i in range(inputs.count) {
        if not contains(inputs.skip, i) {
          module Geometry.Operations.RotateSolid copy;
          copy.solid = inputs.solid;
          copy.axis = layout.axis;
          copy.angle = layout.angles[i];
          append copy.solid to solids;
        }
      }
    } else {
      module Geometry.Operations.CircularLayout layout;
      layout.axis = inputs.axis; layout.count = inputs.count; layout.angle = inputs.angle;
      layout.spacing = inputs.spacing; layout.alignment = inputs.alignment; layout.reverse = inputs.reverse;
      for each i in range(inputs.count) {
        if not contains(inputs.skip, i) {
          module Geometry.Operations.RotateSolid copy;
          copy.solid = inputs.solid;
          copy.axis = layout.axis;
          copy.angle = layout.angles[i];
          append copy.solid to solids;
        }
      }
    }
  }
}
