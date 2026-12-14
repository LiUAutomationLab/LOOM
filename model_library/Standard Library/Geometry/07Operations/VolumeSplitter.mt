MT VolumeSplitter {
  descriptor { version "0.2"; usage Template; }
  naturalLanguage { summary "Split a target solid with a second solid into two solids: the part inside the tool first, then the part left outside it, built from BooleanIntersection and BooleanDifference. The tool must overlap the target but not swallow it, or one of the parts is empty and an error says so. To split with a plane use SplitSolid."; useWhen "Split a solid with another solid into the part inside and the part outside it."; }
  methodSignature {
    values configuration;
    output List<Solid> parts source algorithm.parts;
  }
  configuration {
    parameter Solid target required;
    parameter Solid tool required;
  }
  algorithm {
    let List<Solid> parts = [];
    module Geometry.Boolean.BooleanIntersection inside;
    inside.target = inputs.target;
    inside.tool = inputs.tool;
    append inside.solid to parts;
    module Geometry.Boolean.BooleanDifference outside;
    outside.target = inputs.target;
    outside.tool = inputs.tool;
    append outside.solid to parts;
  }
}
