MT Rib {
  descriptor { usage Template; }
  naturalLanguage { summary "A solid rib cut from the actual supplied wing by two parallel Y-station planes, centred on station and separated by thickness. Both planes point inward. No airfoil is regenerated."; }
  methodSignature {
    input Solid wing source configuration.wing;
    input Length station source configuration.station;
    input Length thickness source configuration.thickness;
    output Solid solid source algorithm.slice.solid;
    output Plane firstPlane source algorithm.firstPlane.plane;
    output Plane secondPlane source algorithm.secondPlane.plane;
  }
  configuration {
    parameter Solid wing required;
    parameter Length station default -2.5 m;
    parameter Length thickness domain [0.001 m, 1 m] default 0.04 m;
  }
  algorithm {
    module Geometry.Points.PointXYZ firstPoint;
    firstPoint.y = inputs.station - inputs.thickness / 2;
    module Geometry.Points.PointXYZ secondPoint;
    secondPoint.y = inputs.station + inputs.thickness / 2;
    module Geometry.Planes.PlaneThroughPointNormal firstPlane;
    firstPlane.point = firstPoint.point;
    firstPlane.nx = 0;
    firstPlane.ny = 1;
    firstPlane.nz = 0;
    module Geometry.Planes.PlaneThroughPointNormal secondPlane;
    secondPlane.point = secondPoint.point;
    secondPlane.nx = 0;
    secondPlane.ny = -1;
    secondPlane.nz = 0;
    module Geometry.Solids.SolidBetweenPlanes slice;
    slice.solid = inputs.wing;
    slice.firstPlane = firstPlane.plane;
    slice.secondPlane = secondPlane.plane;
  }
}
