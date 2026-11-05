MT WingSpanMembers {
  descriptor { usage Template; }
  naturalLanguage { summary "Connect the root and tip points of the ordered front and rear spar rows. Build a half-radius hinge tube when the wing has control ribs."; }
  methodSignature {
    input List<List<Point>> sparRows source configuration.sparRows;
    input List<List<Point>> hingeRows source configuration.hingeRows;
    input Length sparRadius source configuration.sparRadius;
    output List<Solid> spars source algorithm.tubes.solids;
    output List<Solid> hinge source algorithm.hinge;
  }
  configuration {
    parameter List<List<Point>> sparRows required;
    parameter List<List<Point>> hingeRows required;
    parameter Length sparRadius required;
  }
  algorithm {
    let List<Line> axes = [];
    for each row in inputs.sparRows {
      check count(row) >= 2;
      module Geometry.Curves.TwoPointLine axis;
      axis.startPoint = row[0];
      axis.endPoint = row[count(row) - 1];
      append axis.line to axes;
    }
    module Geometry.Solids.CylindersAlongLines tubes;
    tubes.axes = algorithm.axes;
    tubes.radius = inputs.sparRadius;

    module Collections.Lists.Flatten<Point> hingePoints;
    hingePoints.rows = inputs.hingeRows;
    let List<Solid> hinge = [];
    if count(hingePoints.items) > 0 {
      check count(hingePoints.items) >= 2;
      module Geometry.Curves.TwoPointLine hingeAxis;
      hingeAxis.startPoint = hingePoints.items[0];
      hingeAxis.endPoint = hingePoints.items[count(hingePoints.items) - 1];
      module Geometry.Solids.Cylinder hingeTube;
      hingeTube.axis = hingeAxis.line;
      hingeTube.radius = inputs.sparRadius / 2;
      append hingeTube.solid to hinge;
    }
  }
}
