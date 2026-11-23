MT Riser {
  descriptor { usage Template; }
  naturalLanguage { summary "Vertical pedestal sized from the actual arm elevation; no independent stale height parameter."; }
  methodSignature {
    input Point top source configuration.top;
    input Length baseTop source configuration.baseTop;
    output Solid solid source algorithm.column.solid;
  }
  configuration {
    parameter Point top required;
    parameter Length baseTop default 30 mm;
  }
  algorithm {
    let List<Length> p = inputs.top.coordinates;
    check p[2] > inputs.baseTop + 50 mm;
    module Geometry.Solids.BoxSolid column;
    column.minimum = {coordinates: [p[0] - 22 mm,p[1] - 22 mm,inputs.baseTop + 12 mm]};
    column.maximum = {coordinates: [p[0] + 22 mm,p[1] + 22 mm,p[2] + 12 mm]};
  }
}
