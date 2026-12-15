MT ReplaceFace {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Replace face: the face at names (one point on it) is swapped for another surface, a plane or a face of another solid (target, with targetAt a point on that face), and the solid is extended out to it or cut back to it (Open CASCADE BRepFeat_MakePrism up to that face, the old face as its own sketch). The sides follow the old face outline along its normal, so it suits faces whose neighbours run square to them: a box top taking the curve of another part, a flat end cut to an angle."; useWhen "Use it to swap a specific face for a plane or another solid's face, extending the body to match."; }
  outputs {
    value Solid solid source parameters.solid;
    value List<Point> at source parameters.at;
    value Plane plane source parameters.plane optional;
    value Solid target source parameters.target optional;
    value List<Point> targetAt source parameters.targetAt;
    output Solid solid;
  }
  parameters {
    parameter Solid solid required;
    parameter List<Point> at required;
    parameter Plane plane optional;
    parameter Solid target optional;
    parameter List<Point> targetAt default [];
  }
  steps {
    operation replaceFace;
  }
}
