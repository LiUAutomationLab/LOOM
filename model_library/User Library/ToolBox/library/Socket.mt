MT Socket {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "A 3/8 inch drive socket standing on the plane z = 0 with its axis on the Z axis, the nut end up. The body is turned from one section (Revolve of a polygon whose points follow the size): a 17 mm drive end, a shoulder, and the working end, as wide as the nut size needs, with chamfered rims. The nut end is a 12-point opening (two hexagons cut 30 degrees apart) and the drive end has the square hole for the ratchet."; }
  methodSignature {
    values configuration;
    output Solid solid source algorithm.tagged.solid;
  }
  configuration {
    parameter Length size domain [6 mm,24 mm] default 13 mm;
    parameter Length height domain [22 mm,80 mm] default 28 mm;
  }
  algorithm {
    let Length rDrive = 8.5 mm;
    let Length rNut = inputs.size * 0.66 + 1.3 mm;
    let Length h = inputs.height;
    // turned section in the plane y = 0: x is the radius
    module Geometry.Points.PointXYZ s0;
    s0.x = 0 mm;
    s0.y = 0 mm;
    s0.z = 0 mm;
    module Geometry.Points.PointXYZ s1;
    s1.x = rDrive - 0.8 mm;
    s1.y = 0 mm;
    s1.z = 0 mm;
    module Geometry.Points.PointXYZ s2;
    s2.x = rDrive;
    s2.y = 0 mm;
    s2.z = 0.8 mm;
    module Geometry.Points.PointXYZ s3;
    s3.x = rDrive;
    s3.y = 0 mm;
    s3.z = 10.5 mm;
    module Geometry.Points.PointXYZ s4;
    s4.x = rNut;
    s4.y = 0 mm;
    s4.z = 13 mm;
    module Geometry.Points.PointXYZ s5;
    s5.x = rNut;
    s5.y = 0 mm;
    s5.z = h - 0.8 mm;
    module Geometry.Points.PointXYZ s6;
    s6.x = rNut - 0.8 mm;
    s6.y = 0 mm;
    s6.z = h;
    module Geometry.Points.PointXYZ s7;
    s7.x = 0 mm;
    s7.y = 0 mm;
    s7.z = h;
    module Geometry.Profiles.ClosedPolygonProfile section;
    section.points = [s0.point, s1.point, s2.point, s3.point, s4.point, s5.point, s6.point, s7.point];
    module Geometry.Curves.TwoPointLine spin;
    spin.startPoint = s0.point;
    spin.endPoint = s7.point;
    module Geometry.Solids.RevolveProfile turned;
    turned.profile = section.profile;
    turned.axis = spin.line;

    // 12-point opening: two hexagon prisms, 30 degrees apart, cut from the top
    let Length r = inputs.size / 2 / cos(30 deg);
    module Geometry.Points.PointXYZ top;
    top.x = 0 mm;
    top.y = 0 mm;
    top.z = h + 1 mm;
    module Geometry.Planes.PlaneThroughPointNormal topPlane;
    topPlane.point = top.point;
    topPlane.nx = 0; topPlane.ny = 0; topPlane.nz = -1;
    let List<Point> hexA = [];
    let List<Point> hexB = [];
    for each i in range(6) {
      module Geometry.Points.PointXYZ a;
      a.x = r * cos(i * 60 deg);
      a.y = r * sin(i * 60 deg);
      a.z = h + 1 mm;
      append a.point to hexA;
      module Geometry.Points.PointXYZ b;
      b.x = r * cos(i * 60 deg + 30 deg);
      b.y = r * sin(i * 60 deg + 30 deg);
      b.z = h + 1 mm;
      append b.point to hexB;
    }
    module Geometry.Profiles.ClosedPolygonProfile outlineA;
    outlineA.points = hexA;
    module Geometry.Profiles.ClosedPolygonProfile outlineB;
    outlineB.points = hexB;
    module Geometry.Solids.ExtrudeClosedProfile prismA;
    prismA.profile = outlineA.profile; prismA.plane = topPlane.plane; prismA.distance = h - 11 mm;
    module Geometry.Solids.ExtrudeClosedProfile prismB;
    prismB.profile = outlineB.profile; prismB.plane = topPlane.plane; prismB.distance = h - 11 mm;
    module Geometry.Boolean.BooleanDifference cutA;
    cutA.target = turned.solid; cutA.tool = prismA.solid;
    module Geometry.Boolean.BooleanDifference cutB;
    cutB.target = cutA.solid; cutB.tool = prismB.solid;

    // square drive hole from below
    module ToolBox.library.TbBlock square;
    square.x = -4.8 mm; square.y = -4.8 mm; square.z = -1 mm;
    square.sizeX = 9.6 mm; square.sizeY = 9.6 mm; square.sizeZ = 11 mm;
    module Geometry.Boolean.BooleanDifference driven;
    driven.target = cutB.solid; driven.tool = square.solid;
    module Geometry.Operations.AssignMaterial tagged;
    tagged.solid = driven.solid;
    tagged.material = "Steel 4140 #c9cdd2";
  }
}
