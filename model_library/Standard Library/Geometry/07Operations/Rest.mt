MT Rest {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Rest (plastic enclosures): a ledge round the inside of a hollow part that a lid or a circuit board rests on. plane is the top of the ledge, its normal pointing up out of the ledge; the ledge runs all round the cavity outline the plane cuts, width in from the wall and depth down from the plane, and is joined to the wall. With several cavities at that height, at names the one to use (a point inside it). radius rounds the inner corners of the ledge (0: as they come). along (points near cavity walls, at the height of the plane) puts the ledge only on the straight walls nearest them, width out from each wall, instead of all round."; useWhen "Add a ledge inside a hollow part where a lid or circuit board rests."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter Plane plane required;
    parameter Length width domain [0.000001 m,1 m] default 2 mm;
    parameter Length depth domain [0.000001 m,1 m] default 2 mm;
    parameter List<Point> at default [];
    parameter Length radius domain [0 m,1 m] default 0 mm;
    parameter List<Point> along default [];
  }
  algorithm {
    operation rest;
  }
}
