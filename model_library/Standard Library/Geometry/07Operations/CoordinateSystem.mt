MT CoordinateSystem {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Coordinate system: a named origin with X, Y and Z axes kept on a part, so it moves with it. at is the origin (the world origin when not given; a point picked on a face gives the face's outward normal as Z); otherwise Z is zx, zy, zz. X is xx, xy, xz, made square to Z; Y follows (right hand). The part comes out unchanged but carrying the frame; point is the origin with its Z and X. Mass properties and Measure give their numbers in it when it is chosen under Relative to, and Export can write the part as seen from it."; useWhen "Use it when numbers must be read from a datum other than the world origin: centre of mass and inertia about a mounting point, distances along a part's own axes, or a STEP file whose origin is the part's base."; }
  methodSignature {
    values configuration;
    output Solid solid;
    output Point point;
  }
  configuration {
    parameter Solid solid required;
    parameter Point at optional;
    parameter String name default "csys1";
    parameter Real zx default 0; parameter Real zy default 0; parameter Real zz default 1;
    parameter Real xx default 1; parameter Real xy default 0; parameter Real xz default 0;
  }
  algorithm {
    operation coordinateSystem;
  }
}
