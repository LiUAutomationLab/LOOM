MT LightenedWingSegmentRib extends WingTutorial.library.WingSegmentRib {
  descriptor { usage Template; }
  naturalLanguage { summary "Cut a circular through-hole in the sliced wing rib. Its center is at 40% chord and its axis follows the section normal."; }
  methodSignature {
    implements WingTutorial.library.WingSegmentRibConstructor {
      instanceName source configuration.instanceName;
      wing source configuration.wing;
      section source configuration.section;
      chord source configuration.chord;
      thickness source configuration.thickness;
      solid source algorithm.namedLightenedSolid;
    }
  }
  algorithm {
    let Length holeOffset = 0.4 * inputs.chord;
    let Real c = cos(inputs.section.heading);
    let Real s = sin(inputs.section.heading);
    module Geometry.Points.PointOffset holeStart;
    holeStart.referencePoint = inputs.section.origin;
    holeStart.dx = holeOffset * c + inputs.thickness * s;
    holeStart.dy = holeOffset * s - inputs.thickness * c;
    module Geometry.Points.PointOffset holeEnd;
    holeEnd.referencePoint = inputs.section.origin;
    holeEnd.dx = holeOffset * c - inputs.thickness * s;
    holeEnd.dy = holeOffset * s + inputs.thickness * c;
    module Geometry.Curves.TwoPointLine axis;
    axis.startPoint = holeStart.point;
    axis.endPoint = holeEnd.point;
    module Geometry.Solids.Cylinder hole;
    hole.axis = axis.line;
    hole.radius = 0.02 * inputs.chord;
    module Geometry.Boolean.BooleanDifference lightened;
    lightened.target = slice.solid;
    lightened.tool = hole.solid;
    let Solid namedLightenedSolid = labelGeometry(lightened.solid, inputs.instanceName);
  }
}
