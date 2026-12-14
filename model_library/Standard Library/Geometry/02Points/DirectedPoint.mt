MT DirectedPoint {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A point that also carries a direction: where a face or an edge was picked in the 3D view, and which way the face's normal or the edge's tangent pointed there. Used as an entry of the at list of Fillet, Chamfer, Press pull, Delete face and Draft: the pick then names the face or edge that points that way near the point, so it keeps naming the same one when the model changes a little, and says so when it cannot. The direction need not be of unit length."; useWhen "Use it to place a point at specific coordinates with a defined direction, such as aligning a feature to a calculated tangent."; }
  methodSignature {
    values configuration;
    output Point point;
  }
  configuration {
    parameter Length x domain [-1000 m, 1000 m] default 0 m;
    parameter Length y domain [-1000 m, 1000 m] default 0 m;
    parameter Length z domain [-1000 m, 1000 m] default 0 m;
    parameter Real dx domain [-1000,1000] default 0;
    parameter Real dy domain [-1000,1000] default 0;
    parameter Real dz domain [-1000,1000] default 1;
  }
  algorithm {
    operation directedPoint;
  }
}
