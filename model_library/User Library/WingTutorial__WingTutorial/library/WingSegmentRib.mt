MT WingSegmentRib {
  descriptor { usage Template; }
  naturalLanguage { summary "Slice a solid rib from the selected wing using two parallel planes at the section frame."; }
  methodSignature {
    implements WingTutorial.library.WingSegmentRibConstructor {
      instanceName source configuration.instanceName;
      wing source configuration.wing;
      section source configuration.section;
      chord source configuration.chord;
      thickness source configuration.thickness;
      solid source algorithm.namedSolid;
    }
  }
  configuration {
    parameter String instanceName default "rib";
    parameter Solid wing required;
    parameter PlanarFrame section required;
    parameter Length chord domain [0.2 m, 20 m] default 2 m;
    parameter Length thickness domain [0.001 m, 0.2 m] default 0.04 m;
  }
  algorithm {
    let Real nx = -sin(inputs.section.heading);
    let Real ny = cos(inputs.section.heading);
    let Length half = inputs.thickness / 2;
    module Geometry.Points.PointOffset firstPoint;
    firstPoint.referencePoint = inputs.section.origin;
    firstPoint.dx = -nx * half;
    firstPoint.dy = -ny * half;
    module Geometry.Points.PointOffset secondPoint;
    secondPoint.referencePoint = inputs.section.origin;
    secondPoint.dx = nx * half;
    secondPoint.dy = ny * half;
    module Geometry.Planes.PlaneThroughPointNormal firstPlane;
    firstPlane.point = firstPoint.point;
    firstPlane.nx = nx;
    firstPlane.ny = ny;
    firstPlane.nz = 0;
    module Geometry.Planes.PlaneThroughPointNormal secondPlane;
    secondPlane.point = secondPoint.point;
    secondPlane.nx = -nx;
    secondPlane.ny = -ny;
    secondPlane.nz = 0;
    module Geometry.Solids.SolidBetweenPlanes slice;
    slice.solid = inputs.wing;
    slice.firstPlane = firstPlane.plane;
    slice.secondPlane = secondPlane.plane;
    let Solid namedSolid = labelGeometry(slice.solid, inputs.instanceName);
  }
}
