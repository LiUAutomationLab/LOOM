MT Saddle {
  // A part of the RoadBike: drawn with the rail clamp point (under the rails) on the origin, x forward, z up.
  descriptor { role Part; version "0.2"; usage Template; }

  about { summary "A road saddle, 285 mm long and 140 mm wide: a shell with its cover, arched across so its sides turn down, narrow at the nose; on two bent 7 mm titanium rails 43 mm apart (the 7 x 7 mm round-rail standard) that run level under it for 110 mm at the clamp and rise into sockets in the shell at the nose and the tail. The shell is its outline seen from above (a spline), crowned to a 110 mm radius across and hollowed to a 6 mm skin. Bodies, in order: shell, left rail, right rail."; }

  outputs {
    output List<Solid> solids source steps.bodies;
  }

  parameters { }

  steps {
    // ---- rails: bent rods from the tail down under the clamp and up into the nose
    let List<Solid> rails = [];
    for each s in [-1, 1] {
      module Geometry.Points.PointXYZ tail;
      tail.x = -0.105 m; tail.y = s * 0.03 m; tail.z = 0.04 m;
      module Geometry.Points.PointXYZ rearBend;
      rearBend.x = -0.06 m; rearBend.y = s * 0.0215 m; rearBend.z = 0.0035 m;
      module Geometry.Points.PointXYZ frontBend;
      frontBend.x = 0.05 m; frontBend.y = s * 0.0215 m; frontBend.z = 0.0035 m;
      module Geometry.Points.PointXYZ nose;
      nose.x = 0.112 m; nose.y = s * 0.01 m; nose.z = 0.04 m;
      module Geometry.Weldments.BentTube rod;
      rod.points = [tail.point, rearBend.point, frontBend.point, nose.point];
      rod.diameter = 0.007 m; rod.wall = 0 m; rod.radius = 0.02 m; rod.material = "Titanium Ti-6Al-4V"; rod.colour = "#8f9298";
      module Geometry.Operations.SetProperty rail;
      rail.solid = rod.solid; rail.name = "Name"; rail.value = "Saddle rail 7 mm";
      append rail.solid to rails;
    }

    // ---- shell: the outline seen from above (nose forward), extruded 24 mm deep, crowned across and hollowed to a 6 mm
    //      skin: flat-ish at the nose, its sides turned down toward the wide tail. The rails' ends are let into it.
    module Geometry.Planes.StandardPlane top;
    top.orientation = "XY";
    module Geometry.Sketches.Sketch shellOutline;
    shellOutline.plane = top.plane;
    shellOutline.entities = [
      "point n 145mm 0mm", "point n1 118mm 20mm", "point m1 20mm 31mm", "point r1 -70mm 64mm", "point t1 -125mm 68mm",
      "point t -141mm 0mm", "point t2 -125mm -68mm", "point r2 -70mm -64mm", "point m2 20mm -31mm", "point n2 118mm -20mm",
      "spline edge n n1 m1 r1 t1 t t2 r2 m2 n2 n"
    ];
    module Geometry.Solids.ExtrudeClosedProfile form;
    form.profile = shellOutline.profile; form.plane = top.plane;
    form.startOffset = 0.024 m; form.distance = 0.024 m;    // the crown: a 110 mm radius across the saddle (its axis along the saddle, 110 mm under the top) keeps what is inside it;
    // the same radius 6 mm smaller takes away what is under the skin
    module Geometry.Points.PointXYZ crownBase;
    crownBase.x = -0.2 m; crownBase.y = 0 m; crownBase.z = -0.062 m;
    module Geometry.Solids.CylinderAt crown;
    crown.base = crownBase.point; crown.direction = "X"; crown.height = 0.4 m; crown.radius = 0.11 m;
    module Geometry.Boolean.BooleanIntersection crowned;
    crowned.target = form.solid; crowned.tool = crown.solid;
    module Geometry.Solids.CylinderAt under;
    under.base = crownBase.point; under.direction = "X"; under.height = 0.4 m; under.radius = 0.104 m;
    let List<Solid> cutters = [rails[0], rails[1]];
    module Geometry.Boolean.BooleanDifference skin;
    skin.target = crowned.solid; skin.tool = under.solid; skin.tools = cutters;
    module Geometry.Operations.AssignMaterial cover;
    cover.solid = skin.solid; cover.material = "Nylon"; cover.colour = "#4a2f20"; cover.finish = "satin";
    module Geometry.Operations.SetProperty shell;
    shell.solid = cover.solid; shell.name = "Name"; shell.value = "Saddle shell and cover";

    let List<Solid> bodies = [shell.solid, rails[0], rails[1]];
  }
}
