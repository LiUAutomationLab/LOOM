MT FillPattern {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Fill pattern, as in other CAD programs: copies of solid fill a region (a closed profile, such as a sketch outline on a face) on a square or staggered grid at spacing, kept margin in from the region's edge. base is the point of the body that lands on each grid point. feature (the result of a cut, hole or boss) fills the region with the feature instead of copies of a solid: it is made again at every place, moved from base, on the feature's own body, which is solid (and the one item of solids); solid is not needed then. Without feature, solid (the output) is the first copy."; useWhen "Use it for perforations, vent holes, a grid of bosses or studs, or any regular fill of an area."; }
  methodSignature {
    values configuration;
    output List<Solid> solids;
    output Solid solid;
  }
  configuration {
    parameter Solid solid optional;
    parameter ClosedProfile region required;
    parameter Length spacing domain [0.000001 m,10 m] default 10 mm;
    parameter String layout domain ["square", "staggered"] default "square";
    parameter Length margin domain [0 m,10 m] default 0 m;
    parameter Point base optional;
    parameter Solid feature optional;
  }
  algorithm {
    operation fillPattern;
  }
}
