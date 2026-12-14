MT HollowTube {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "Straight hollow tube between two coordinates: an outer cylinder with a coaxial bore (wall thickness) cut through its full length. Frame tubes, seatposts, steerers and pipes are hollow in practice, so use this instead of a solid cylinder when mass matters. The wall must be smaller than the radius."; useWhen "Use it to create a straight hollow tube between two coordinates, specifying outer radius and wall thickness."; }
  methodSignature {
    value Length x1 source configuration.x1; value Length y1 source configuration.y1; value Length z1 source configuration.z1;
    value Length x2 source configuration.x2; value Length y2 source configuration.y2; value Length z2 source configuration.z2;
    value Length radius source configuration.radius;
    value Length wall source configuration.wall;
    value String material source configuration.material;
    value String colour source configuration.colour;
    output Solid solid source algorithm.hollow.solid;
  }
  configuration {
    parameter Length x1 default 0 m; parameter Length y1 default 0 m; parameter Length z1 default 0 m;
    parameter Length x2 default 1 m; parameter Length y2 default 0 m; parameter Length z2 default 0 m;
    parameter Length radius domain [0.0002 m,10 m] default 0.016 m;
    parameter Length wall domain [0.00005 m,5 m] default 0.0015 m;
    parameter String material default "Aluminium 6061";
    parameter String colour default "";
  }
  algorithm {
    check inputs.wall < inputs.radius;
    module Geometry.Points.PointXYZ a; module Geometry.Points.PointXYZ b;
    module Geometry.Points.PointXYZ ia; module Geometry.Points.PointXYZ ib;
    module Geometry.Curves.TwoPointLine outerAxis; module Geometry.Curves.TwoPointLine innerAxis;
    module Geometry.Solids.Cylinder outer; module Geometry.Solids.Cylinder inner;
    module Geometry.Boolean.BooleanDifference cut;
    module Geometry.Operations.AssignMaterial hollow;
    a.x = inputs.x1; a.y = inputs.y1; a.z = inputs.z1;
    b.x = inputs.x2; b.y = inputs.y2; b.z = inputs.z2;
    // the bore overshoots each end by 1% of the length so no coplanar faces remain
    ia.x = inputs.x1 + (inputs.x1 - inputs.x2) * 0.01;
    ia.y = inputs.y1 + (inputs.y1 - inputs.y2) * 0.01;
    ia.z = inputs.z1 + (inputs.z1 - inputs.z2) * 0.01;
    ib.x = inputs.x2 + (inputs.x2 - inputs.x1) * 0.01;
    ib.y = inputs.y2 + (inputs.y2 - inputs.y1) * 0.01;
    ib.z = inputs.z2 + (inputs.z2 - inputs.z1) * 0.01;
    outerAxis.startPoint = a.point; outerAxis.endPoint = b.point;
    innerAxis.startPoint = ia.point; innerAxis.endPoint = ib.point;
    outer.axis = outerAxis.line; outer.radius = inputs.radius;
    inner.axis = innerAxis.line; inner.radius = inputs.radius - inputs.wall;
    cut.target = outer.solid; cut.tool = inner.solid;
    hollow.solid = cut.solid; hollow.material = inputs.material; hollow.colour = inputs.colour;
  }
}
