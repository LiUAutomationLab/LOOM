MT PointOnFace {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A point lying on a face of a solid: at names the face (a point on it, picked in the 3D view) and u and v, each from 0 to 1, slide the point across the face along its own two directions (0.5, 0.5 is the middle of a flat face's parameter range). normal is the face's outward normal there. The point stays on the face when the part changes."; useWhen "Place a point on a face using u and v parameters, for a point defined by distances from edges use PointFromEdges."; }
  methodSignature {
    values configuration;
    output Point point;
    output List<Real> normal;
  }
  configuration {
    parameter Solid solid required;
    parameter List<Point> at required;
    parameter Real u domain [0,1] default 0.5;
    parameter Real v domain [0,1] default 0.5;
  }
  algorithm {
    operation pointOnFace;
  }
}
