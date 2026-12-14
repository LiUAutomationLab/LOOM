MT SectionedFuselage {
  descriptor { usage Template; }
  naturalLanguage { summary "Shared fuselage assembly: a replaceable dimension law, an interchangeable sectioned body builder, and named attachment frames."; }
  methodSignature {
    input Length length source configuration.length;
    input Length width source configuration.width;
    input Length height source configuration.height;
    input List<SplineCurve> profile source configuration.profile;
    input Length rootChord source configuration.rootChord;
    output Solid solid source algorithm.body.solid;
    output Solid innerSolid source algorithm.core.solid;
    output List<List<SplineCurve>> stringerPaths source algorithm.body.rails;
    output List<List<Real>> memberReferences source algorithm.memberReferences;
    output List<Integer> longeronIndices source algorithm.longeronIndices;
    output List<Length> frameRange source algorithm.frameRange;
    output List<PlanarFrame> engineMounts source algorithm.engineMounts;
    output String engineStyle source algorithm.engineStyle;
    output String tailStyle source algorithm.tailStyle;
    output List<PlanarFrame> wingRoots source algorithm.attachments.wingRoots;
    output PlanarFrame tailRoot source algorithm.attachments.tailRoot;
    output Boolean tailEnabled source algorithm.shape.tailEnabled;
  }
  configuration {
    parameter Length length domain [5 m, 80 m] default 24 m;
    parameter Length width domain [1 m, 12 m] default 3.5 m;
    parameter Length height domain [1 m, 10 m] default 3.4 m;
    parameter List<SplineCurve> profile default [];
    parameter Length rootChord domain [0.5 m, 20 m] default 5 m;
  }
  algorithm {
    replaceable module AircraftConfiguratorV2.library.Fuselages.RegularStations shape;
    shape.length = inputs.length; shape.width = inputs.width; shape.height = inputs.height;
    replaceable module Geometry.Solids.SplineStationBody body;
    body.positions = shape.positions; body.widths = shape.widths; body.heights = shape.heights;
    body.railSamples = shape.railSamples;
    module Geometry.Solids.ScaleSolid core;
    core.solid = body.solid; core.factors = [1 / 1, 0.94, 0.94];
    let List<Integer> longeronIndices = if count(body.rails) == 8 then [0, 2, 4, 6] else [0, 3, 6, 9];
    let List<List<Real>> memberReferences = [];
    let List<Length> frameRange = [0 m, inputs.length];
    let List<PlanarFrame> engineMounts = [];
    let String engineStyle = "underwing";
    let String tailStyle = "conventional";
    module AircraftConfiguratorV2.library.Layout.FuselageAttachments attachments;
    attachments.wingX = shape.wingX; attachments.wingHalfWidth = shape.wingHalfWidth;
    attachments.tailX = shape.tailX; attachments.tailZ = shape.tailZ;
  }
}
