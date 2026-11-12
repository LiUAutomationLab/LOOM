MT LightenedRib extends WingTutorial.WingRib {
  descriptor { usage Template; }
  naturalLanguage {
    summary "Inherits the WingRib plate, then cuts two cylindrical lightening holes through its thickness.";
    concepts { Language.Inheritance; Geometry.Solid; Engineering.WingRib; }
  }
  methodSignature {
    input Length holeRadius source configuration.holeRadius;
    redeclare output Solid solid source algorithm.secondCut.solid;
  }
  configuration {
    parameter Length holeRadius domain [0.001 m, 0.15 m] default 0.04 m;
  }
  algorithm {
    let List<Solid> cutters = [];
    for each holeFraction in [0.32, 0.57] {
      let Length holeX = leadingEdgeX + holeFraction * chord;
      module Geometry.Points.PointXYZ start;
      start.x = holeX;
      start.y = inputs.station - 0.005 m;
      module Geometry.Points.PointXYZ end;
      end.x = holeX;
      end.y = inputs.station + inputs.thickness + 0.005 m;
      module Geometry.Curves.TwoPointLine axis;
      axis.startPoint = start.point;
      axis.endPoint = end.point;
      module Geometry.Solids.Cylinder hole;
      hole.axis = axis.line;
      hole.radius = inputs.holeRadius;
      append hole.solid to cutters;
    }
    module Geometry.Boolean.BooleanDifference firstCut;
    firstCut.target = rib.solid;
    firstCut.tool = cutters[0];
    module Geometry.Boolean.BooleanDifference secondCut;
    secondCut.target = firstCut.solid;
    secondCut.tool = cutters[1];
  }
}
