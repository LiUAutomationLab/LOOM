MT AutoPlane {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A reference plane worked out from whatever you pick on the solid, 1 to 3 picks (at): a flat face gives the plane on it at the pick; a round face the plane touching it at the pick; two flat faces the plane halfway between them (halving their angle when they meet); two straight edges the plane through both; a straight edge and a corner the plane through them; a flat face and a corner the plane parallel to the face through the corner; three corners the plane through them. A pick on (or very near) a corner or an edge names that, otherwise the face under it. method says which construction was used. constraints, one word per pick in the order picked (auto, coincident, parallel, perpendicular, angle, offset, mid), say how the plane relates to each pick instead, as SolidWorks' Plane: coincident passes through it (a flat face: lies on it), parallel keeps its direction, perpendicular stands square to it, offset is parallel to a flat face at distance, angle turns from a flat face by angle about a picked straight edge, mid (two faces or two corners) halves them. count makes that many planes, each one more distance along the normal (offset) or one more angle about the edge (angle); planes lists them, plane is the first."; useWhen "Pick it to get a plane from one to three points on a solid, handling flat or round faces automatically."; }
  methodSignature {
    values configuration;
    output Plane plane;
    output List<Plane> planes;
    output String method;
  }
  configuration {
    parameter Solid solid required;
    parameter List<Point> at required;
    parameter List<String> constraints default [];
    parameter Length distance domain [-1000 m,1000 m] default 0 m;
    parameter Angle angle domain [-360 deg,360 deg] default 0 deg;
    parameter Integer count domain [1, 32] default 1;
  }
  algorithm {
    operation autoPlane;
  }
}
