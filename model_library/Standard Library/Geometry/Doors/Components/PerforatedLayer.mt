MT PerforatedLayer {
  descriptor { usage Template; }
  naturalLanguage { summary "A real solid layer with ordered through-cuts. Openings are supplied by MT; no opaque drawing or texture substitutes for a hole."; }
  methodSignature {
    input Length width source configuration.width;
    input Length height source configuration.height;
    input Length front source configuration.front;
    input Length back source configuration.back;
    input List<List<Length>> openings source configuration.openings;
    output Solid solid source algorithm.result;
  }
  configuration {
    parameter Length width default 1 m;
    parameter Length height default 4 m;
    parameter Length front default 0 m;
    parameter Length back default 1 mm;
    parameter List<List<Length>> openings default [];
  }
  algorithm {
    module Geometry.Solids.BoxSolid slab;
    slab.minimum = {coordinates:[0 m,inputs.front,0 m]}; slab.maximum = {coordinates:[inputs.width,inputs.back,inputs.height]};
    let List<Solid> stages = [slab.solid];
    for each opening in inputs.openings {
      module Geometry.Solids.BoxSolid cutter;
      cutter.minimum = {coordinates:[opening[0],inputs.front-1 mm,opening[1]]};
      cutter.maximum = {coordinates:[opening[2],inputs.back+1 mm,opening[3]]};
      let Solid previous = stages[count(stages)-1];
      module Geometry.Boolean.BooleanDifference cut;
      cut.target = previous; cut.tool = cutter.solid;
      append cut.solid to stages;
    }
    let Solid result = stages[count(stages)-1];
  }
}
