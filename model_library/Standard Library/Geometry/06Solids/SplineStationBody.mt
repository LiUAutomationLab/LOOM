MT SplineStationBody {
  descriptor { usage Template; }
  naturalLanguage { summary "A reusable capped body from parallel X stations. MT instantiates the replaceable section at each station, then connects the ordered boundaries."; }
  methodSignature {
    implements Geometry.Interfaces.StationBodyConstructor {
      positions source configuration.positions; widths source configuration.widths; heights source configuration.heights;
      railSamples source configuration.railSamples;
      solid source algorithm.body.solid;
      sections source algorithm.sections;
      rails source algorithm.body.rails;
    }
  }
  configuration {
    parameter List<Length> positions required;
    parameter List<Length> widths required;
    parameter List<Length> heights required;
    parameter Integer railSamples domain [0, 4] default 0;
  }
  algorithm {
    check count(inputs.positions) >= 2;
    check count(inputs.positions) == count(inputs.widths) and count(inputs.positions) == count(inputs.heights);
    let List<List<SplineCurve>> sections = [];
    for each i in range(count(inputs.positions)) {
      check i == 0 or inputs.positions[i] > inputs.positions[i - 1];
      replaceable module Geometry.Profiles.TangentOvalSection section;
      section.x = inputs.positions[i]; section.width = inputs.widths[i]; section.height = inputs.heights[i];
      append section.curves to sections;
    }
    module Geometry.Solids.SmoothSplineLoft body;
    body.parameters = inputs.positions;
    body.railSamples = inputs.railSamples;
    body.sections = sections;
    body.reversed = [false for curve in sections[0]];
  }
}
