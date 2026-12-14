MT JointOrigin {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Joint origin: a named frame on a part, a point and an axis that move with it, for joints to snap to (Joint at origins). at is the point (a point picked on a face carries the face's direction, which becomes the axis; otherwise nx, ny, nz). The part comes out unchanged but carrying the origin; point is the origin as a point with its direction. snap face or edge puts the origin onto what at was picked on instead of at the point itself: a flat face gives the point on it and its normal, a round face or circular edge its axis (a circle its centre), a straight edge its direction. xx, xy, xz is the X direction of the origin (made square to its axis; all 0 for none): a joint between two origins that both have one lines their X directions up too."; useWhen "Use it to define a named point and axis on a part, so joints like OriginJoint can snap to it."; }
  methodSignature {
    values configuration;
    output Solid solid;
    output Point point;
  }
  configuration {
    parameter Solid solid required;
    parameter Point at required;
    parameter String name default "origin";
    parameter Real nx default 0; parameter Real ny default 0; parameter Real nz default 1;
    parameter String snap domain ["point", "face", "edge"] default "point";
    parameter Real xx default 0; parameter Real xy default 0; parameter Real xz default 0;
  }
  algorithm {
    operation jointOrigin;
  }
}
