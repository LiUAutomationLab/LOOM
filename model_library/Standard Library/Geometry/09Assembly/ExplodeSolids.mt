MT ExplodeSolids {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "Exploded view of a list of parts, each moved with ExplodeSolid away from the same centre by the same factor. Give it an assembly's output lists (the frame members, the parts of a sub-assembly) and drive factor to open and close the view: 0 is the assembly as designed. direction radial moves every part straight away from the centre; x, y or z moves them along that axis only. step and progress put the whole list in one step of an ordered explosion (see ExplodeSolid)."; useWhen "Use it to move a list of parts away from a common centre by the same factor, for a single part use ExplodeSolid."; }
  methodSignature {
    values configuration;
    output List<Solid> exploded source algorithm.exploded;
  }
  configuration {
    parameter List<Solid> solids required;
    parameter Point centre required;
    parameter Real factor domain [-10,10] default 0.5;
    parameter String direction domain ["radial", "x", "y", "z"] default "radial";
    parameter Boolean shown default true;
    parameter Boolean trail default true;
    parameter Integer step default 0;
    parameter Real progress default 1000;
  }
  algorithm {
    let List<Solid> exploded = [];
    for each item in inputs.solids {
      module Geometry.Assembly.ExplodeSolid copy;
      copy.solid = item;
      copy.centre = inputs.centre;
      copy.factor = inputs.factor;
      copy.direction = inputs.direction;
      copy.step = inputs.step;
      copy.progress = inputs.progress;
      copy.shown = inputs.shown;
      copy.trail = inputs.trail;
      append copy.solid to exploded;
    }
  }
}
