MT SectionCurve {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "The exact line a plane cuts on the skin of a solid (Open CASCADE section): curve is the longest loop, length is the length of all loops together (a cut length or a perimeter) and loops is how many there are; a tube cut across gives two, its outside and its bore. Use it for split lines, cut contours and the perimeter of a section. The plane must cut the solid."; useWhen "Use it to find the exact cut line where a plane slices a solid, for a smooth fit on a faceted body use FitSectionCurve."; }
  methodSignature {
    values configuration;
    output Curve curve;
    output Length length;
    output Integer loops;
  }
  configuration {
    parameter Solid solid required;
    parameter Plane plane required;
  }
  algorithm {
    operation sectionCurve;
  }
}
