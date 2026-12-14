MT SectionSolid {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "The face a plane cuts out of a solid: the cross-section, as a surface you can measure, sample or draw. When the plane cuts the solid in several separate pieces, the largest piece is returned. The plane must cut the solid."; useWhen "Use it to get the cross-section surface where a plane cuts a solid, for measuring or drawing."; }
  methodSignature {
    values configuration;
    output Surface surface;
  }
  configuration {
    parameter Solid solid required;
    parameter Plane plane required;
  }
  algorithm {
    operation sectionSolid;
  }
}
