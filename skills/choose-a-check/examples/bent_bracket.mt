// expected volume: 23486.2 mm3
// A bracket bent from 4 mm plate and drawn as a plain solid. model.fitting_checks says: looks like a bent sheet, 4 mm plate with 1 bend and 2 round holes.
MT BentBracket {
  descriptor { version "1.0"; role Part; usage Template; }
  about { summary "An L bracket bent from 4 mm plate, drawn as an extruded outline."; }
  outputs {
    output Solid solid source steps.finished.solid;
  }
  parameters { }
  steps {
    module Geometry.Points.PointXYZ p1;
    p1.x = 0 mm;
    p1.y = 0 mm;
    p1.z = 0 mm;
    module Geometry.Points.PointXYZ p2;
    p2.x = 50 mm;
    p2.y = 0 mm;
    p2.z = 0 mm;
    module Geometry.Points.PointXYZ p3;
    p3.x = 54 mm;
    p3.y = 0 mm;
    p3.z = 1.072 mm;
    module Geometry.Points.PointXYZ p4;
    p4.x = 56.928 mm;
    p4.y = 0 mm;
    p4.z = 4 mm;
    module Geometry.Points.PointXYZ p5;
    p5.x = 58 mm;
    p5.y = 0 mm;
    p5.z = 8 mm;
    module Geometry.Points.PointXYZ p6;
    p6.x = 58 mm;
    p6.y = 0 mm;
    p6.z = 48 mm;
    module Geometry.Points.PointXYZ p7;
    p7.x = 54 mm;
    p7.y = 0 mm;
    p7.z = 48 mm;
    module Geometry.Points.PointXYZ p8;
    p8.x = 54 mm;
    p8.y = 0 mm;
    p8.z = 8 mm;
    module Geometry.Points.PointXYZ p9;
    p9.x = 53.464 mm;
    p9.y = 0 mm;
    p9.z = 6 mm;
    module Geometry.Points.PointXYZ p10;
    p10.x = 52 mm;
    p10.y = 0 mm;
    p10.z = 4.536 mm;
    module Geometry.Points.PointXYZ p11;
    p11.x = 50 mm;
    p11.y = 0 mm;
    p11.z = 4 mm;
    module Geometry.Points.PointXYZ p12;
    p12.x = 0 mm;
    p12.y = 0 mm;
    p12.z = 4 mm;
    module Geometry.Profiles.ClosedPolygonProfile outline;
    outline.points = [p1.point, p2.point, p3.point, p4.point, p5.point, p6.point, p7.point, p8.point, p9.point, p10.point, p11.point, p12.point];
    module Geometry.Planes.PlaneThroughPointNormal start;
    start.point = p1.point;
    start.nx = 0;
    start.ny = 1;
    start.nz = 0;
    module Geometry.Solids.ExtrudeClosedProfile plate;
    plate.profile = outline.profile;
    plate.plane = start.plane;
    plate.distance = 60 mm;
    module Geometry.Points.PointXYZ holeAAt;
    holeAAt.x = 20 mm;
    holeAAt.y = 15 mm;
    holeAAt.z = 0 mm;
    module Geometry.Solids.CylinderAt holeA;
    holeA.base = holeAAt.point;
    holeA.diameter = 6.6 mm;
    holeA.height = 4 mm;
    holeA.operation = "cut";
    holeA.targets = [plate.solid];
    module Geometry.Points.PointXYZ holeBAt;
    holeBAt.x = 20 mm;
    holeBAt.y = 45 mm;
    holeBAt.z = 0 mm;
    module Geometry.Solids.CylinderAt holeB;
    holeB.base = holeBAt.point;
    holeB.diameter = 6.6 mm;
    holeB.height = 4 mm;
    holeB.operation = "cut";
    holeB.targets = [holeA.solid];
    module Geometry.Operations.AssignMaterial finished;
    finished.solid = holeB.solid;
    finished.material = "Steel S355";
  }
}
