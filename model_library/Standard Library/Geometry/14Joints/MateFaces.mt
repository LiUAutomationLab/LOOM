MT MateFaces {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Mate two flat faces picked by a point on each. fromPoint is a point on the part's face and toPoint a point on the parent's face (both as the solids are drawn now; the faces nearest the points are used, so click near them). kind mate puts the part's face against the parent's, their outward normals opposed, with the picked points brought together; kind align makes the faces flush (normals the same way), the part sitting in the parent's plane. offset is the gap between the faces for mate, or how far the part's face stands out of the parent's for align (negative sinks it in). angle spins the part about the face normal through the picked point, counter-clockwise seen from outside the parent's face. The part moves as a whole and keeps its material, properties and sheet-metal data. Chain mates for a part placed on two faces."; useWhen "Use it to align two flat faces by picking a point on each, for a joint that allows rotation about the normal."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter Point fromPoint required;
    parameter Solid parent required;
    parameter Point toPoint required;
    parameter String kind domain ["mate", "align"] default "mate";
    parameter Length offset default 0 m;
    parameter Angle angle domain [-360 deg,360 deg] default 0 deg;
  }
  algorithm {
    operation mateFaces;
  }
}
