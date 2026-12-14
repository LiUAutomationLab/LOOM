MT HO_08 {
  descriptor { version "0.1"; usage Instance; }
  naturalLanguage { summary "A held-out practice part for the step agent (docs/harness/20)."; }
  methodSignature {
    output Solid solid source algorithm.pulley.solid;
  }
  configuration { }
  algorithm {
    module Geometry.Points.PointXYZ axisA; axisA.x = 0 mm; axisA.y = 0 mm; axisA.z = 0 mm;
    module Geometry.Points.PointXYZ axisB; axisB.x = 0 mm; axisB.y = 0 mm; axisB.z = 20 mm;
    module Geometry.Curves.TwoPointLine axis; axis.startPoint = axisA.point; axis.endPoint = axisB.point;
    module Geometry.Points.PointXYZ r1; r1.x = 6 mm; r1.y = 0 mm; r1.z = 0 mm;
    module Geometry.Points.PointXYZ r2; r2.x = 40 mm; r2.y = 0 mm; r2.z = 0 mm;
    module Geometry.Points.PointXYZ r3; r3.x = 40 mm; r3.y = 0 mm; r3.z = 6 mm;
    module Geometry.Points.PointXYZ r4; r4.x = 32 mm; r4.y = 0 mm; r4.z = 10 mm;
    module Geometry.Points.PointXYZ r5; r5.x = 40 mm; r5.y = 0 mm; r5.z = 14 mm;
    module Geometry.Points.PointXYZ r6; r6.x = 40 mm; r6.y = 0 mm; r6.z = 20 mm;
    module Geometry.Points.PointXYZ r7; r7.x = 6 mm; r7.y = 0 mm; r7.z = 20 mm;
    module Geometry.Profiles.ClosedPolygonProfile section;
    section.points = [r1.point, r2.point, r3.point, r4.point, r5.point, r6.point, r7.point];
    module Geometry.Solids.RevolveProfile pulley;
    pulley.profile = section.profile;
    pulley.axis = axis.line;
    pulley.angle = 360 deg;
  }
}
