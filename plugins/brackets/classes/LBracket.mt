MT LBracket {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "An L-shaped angle bracket: a flat base plate and an upright plate of the same width, joined along one edge. x, y, z is the outer corner of the base; leg is how far each plate reaches, width how wide both are along Y, thickness the plate thickness."; useWhen "Use it to fix a vertical panel to a flat one, or as a quick corner support."; }
  methodSignature {
    values configuration;
    output Solid solid source algorithm.joined.solid;
  }
  configuration {
    parameter Length x default 0 m; parameter Length y default 0 m; parameter Length z default 0 m;
    parameter Length leg domain [0.001 m,2 m] default 60 mm;
    parameter Length width domain [0.001 m,2 m] default 40 mm;
    parameter Length thickness domain [0.0005 m,0.2 m] default 5 mm;
  }
  algorithm {
    module Geometry.Points.PointXYZ corner;
    corner.x = inputs.x; corner.y = inputs.y; corner.z = inputs.z;
    module Geometry.Solids.Box base;
    base.corner = corner.point;
    base.sizeX = inputs.leg; base.sizeY = inputs.width; base.sizeZ = inputs.thickness;
    module Geometry.Solids.Box upright;
    upright.corner = corner.point;
    upright.sizeX = inputs.thickness; upright.sizeY = inputs.width; upright.sizeZ = inputs.leg;
    module Geometry.Boolean.BooleanUnion joined;
    joined.target = base.solid; joined.tool = upright.solid;
  }
}
