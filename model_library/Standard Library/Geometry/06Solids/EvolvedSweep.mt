MT EvolvedSweep {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Evolved sweep (Open CASCADE BRepOffsetAPI_MakeEvolved): a profile carried round a closed outline in one plane, every corner worked out by offsetting the outline: inside corners stay sharp, outside corners come out rounded. points is the outline, going anticlockwise seen from the side the profile rises toward (it is closed for you). profile is a closed outline in the section: x is how far out from the outline (negative is inward), z how far up; y is not used. outline (a closed sketch: its outer outline) and section (a closed sketch on the front plane, XZ: x out from the outline, z up) stand in for the two point lists. A picture-frame moulding, a rail or lip round a panel, a gutter or kerb round a roof or plot."; useWhen "Use it to sweep a profile around a closed planar outline, where corners are offset to keep inside corners sharp."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter List<Point> points default [];
    parameter List<Point> profile default [];
    parameter Curve outline optional;
    parameter Curve section optional;
  }
  algorithm {
    operation evolvedSweep;
  }
}
