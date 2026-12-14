MT Cup {
  // A part of the TableAssembly: drawn standing on the origin, its axis along Z.
  descriptor { role Part; version "0.1"; usage Template; }

  naturalLanguage { summary "A glass cup: a cylinder hollowed from above, leaving a 5 mm floor and a 5 mm wall."; }

  methodSignature {
    values configuration;
    output Solid solid source algorithm.glass.solid;
  }

  configuration { }

  algorithm {
    // outside
    module Geometry.Points.PointXYZ base;
    base.x = 0 m; base.y = 0 m; base.z = 0 m;
    module Geometry.Points.PointXYZ rim;
    rim.x = 0 m; rim.y = 0 m; rim.z = 0.1 m;
    module Geometry.Curves.TwoPointLine outerAxis;
    outerAxis.startPoint = base.point; outerAxis.endPoint = rim.point;
    module Geometry.Solids.Cylinder outer;
    outer.axis = outerAxis.line; outer.radius = 0.04 m;

    // the bore, from the floor up past the rim
    module Geometry.Points.PointXYZ floor;
    floor.x = 0 m; floor.y = 0 m; floor.z = 0.005 m;
    module Geometry.Points.PointXYZ mouth;
    mouth.x = 0 m; mouth.y = 0 m; mouth.z = 0.11 m;
    module Geometry.Curves.TwoPointLine boreAxis;
    boreAxis.startPoint = floor.point; boreAxis.endPoint = mouth.point;
    module Geometry.Solids.Cylinder bore;
    bore.axis = boreAxis.line; bore.radius = 0.035 m;

    module Geometry.Boolean.BooleanDifference hollow;
    hollow.target = outer.solid; hollow.tool = bore.solid;
    module Geometry.Operations.AssignMaterial glass;
    glass.solid = hollow.solid; glass.material = "Glass";
  }
}
