MT HexKey {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "A hex (Allen) key lying flat on the plane z = 0: a hexagon bar of the given size across flats, swept along an L-shaped path with a rounded bend (Sweep along a Rounded polyline). The long arm starts at the origin and runs along +X, the short arm turns to +Y. A flat of the hexagon lies on the plane."; }
  methodSignature {
    values configuration;
    output Solid solid source algorithm.tagged.solid;
  }
  configuration {
    parameter Length size domain [1.5 mm,19 mm] default 5 mm;
    parameter Length longArm domain [20 mm,300 mm] default 80 mm;
    parameter Length shortArm domain [8 mm,100 mm] default 28 mm;
  }
  algorithm {
    // corner radius of the hexagon, and the height of its centre when a flat lies on the plane
    let Length r = inputs.size / 2 / cos(30 deg);
    let Length zc = inputs.size / 2;
    module Geometry.Points.PointXYZ c0;
    c0.x = 0 mm;
    c0.y = r;
    c0.z = zc;
    module Geometry.Points.PointXYZ c1;
    c1.x = 0 mm;
    c1.y = r * cos(60 deg);
    c1.z = zc + r * sin(60 deg);
    module Geometry.Points.PointXYZ c2;
    c2.x = 0 mm;
    c2.y = 0 mm - r * cos(60 deg);
    c2.z = zc + r * sin(60 deg);
    module Geometry.Points.PointXYZ c3;
    c3.x = 0 mm;
    c3.y = 0 mm - r;
    c3.z = zc;
    module Geometry.Points.PointXYZ c4;
    c4.x = 0 mm;
    c4.y = 0 mm - r * cos(60 deg);
    c4.z = zc - r * sin(60 deg);
    module Geometry.Points.PointXYZ c5;
    c5.x = 0 mm;
    c5.y = r * cos(60 deg);
    c5.z = zc - r * sin(60 deg);
    module Geometry.Profiles.ClosedPolygonProfile hexagon;
    hexagon.points = [c0.point, c1.point, c2.point, c3.point, c4.point, c5.point];

    module Geometry.Points.PointXYZ start;
    start.x = 0 mm;
    start.y = 0 mm;
    start.z = zc;
    module Geometry.Points.PointXYZ corner;
    corner.x = inputs.longArm;
    corner.y = 0 mm;
    corner.z = zc;
    module Geometry.Points.PointXYZ tip;
    tip.x = inputs.longArm;
    tip.y = inputs.shortArm;
    tip.z = zc;
    module Geometry.Curves.RoundedPolyline path;
    path.points = [start.point, corner.point, tip.point];
    path.radius = 1.5 * inputs.size;
    module Geometry.Solids.Sweep bar;
    bar.profile = hexagon.profile;
    bar.path = path.curve;
    module Geometry.Operations.AssignMaterial tagged;
    tagged.solid = bar.solid;
    tagged.material = "Steel 4140 #26282b";
  }
}
