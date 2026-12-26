MT SectionCurve {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "The exact line a plane cuts on the skin of a solid or on a surface (give one of the two; Open CASCADE section): curve is the longest loop, length is the length of all loops together (a cut length or a perimeter) and loops is how many there are; a tube cut across gives two, its outside and its bore. Use it for split lines, cut contours and the perimeter of a section. The plane must cut it."; useWhen "Use it to find the exact cut line where a plane slices a solid or a surface, for a smooth fit on a faceted body use FitSectionCurve."; }
  outputs {
    output Curve curve;
    output Length length;
    output Integer loops;
  }
  parameters {
    parameter Solid solid optional;
    parameter Surface surface optional;
    parameter Plane plane required;
  }
  steps {
    operation sectionCurve;
  }
}
