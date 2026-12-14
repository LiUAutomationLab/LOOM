MT GlueParts {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Joins parts that touch into one solid with Open CASCADE's glue option: faces that lie on each other are shared instead of being intersected, which is faster and steadier than a plain union for stacked plates, a lid on a case or bricks side by side. glue shift is for parts whose faces touch (they may slide along each other); full is for faces that coincide exactly. Parts that really overlap need Boolean union."; useWhen "Use it to join stacked parts into one solid where faces lie on each other, for a block on a face use GlueSolids."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid target required;
    parameter List<Solid> tools required;
    parameter String glue domain ["shift", "full"] default "shift";
  }
  algorithm {
    operation glueParts;
  }
}
