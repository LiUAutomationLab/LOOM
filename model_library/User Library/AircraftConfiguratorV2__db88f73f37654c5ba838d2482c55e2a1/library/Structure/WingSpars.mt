MT WingSpars {
  descriptor { usage Template; }
  naturalLanguage { summary "Front and rear I-section spars follow sampled upper/lower curves of the actual selected wing sections. Webs and flanges reuse the standard tapered-beam builder."; }
  methodSignature {
    input List<SplineCurve> rootSections source configuration.rootSections;
    input List<SplineCurve> tipSections source configuration.tipSections;
    input PlanarFrame root source configuration.root;
    input Length tipChord source configuration.tipChord;
    input Real side source configuration.side;
    output List<Solid> solids source algorithm.solids;
  }
  configuration {
    parameter List<SplineCurve> rootSections required;
    parameter List<SplineCurve> tipSections required;
    parameter PlanarFrame root required;
    parameter Length tipChord default 1.7 m;
    parameter Real side default -1;
  }
  algorithm {
    let List<Solid> solids = [];
    for each fraction in [0.30, 0.65] {
      let List<Point> corners = [];
      let List<Length> depths = [];
      for each row in [inputs.rootSections, inputs.tipSections] {
        module Geometry.Points.CurvePoint upper;
        upper.curve = row[0]; upper.parameter = fraction;
        module Geometry.Points.CurvePoint lower;
        lower.curve = row[1]; lower.parameter = fraction;
        let Length depth = upper.point.coordinates[2] - lower.point.coordinates[2];
        check depth > 0 m;
        append depth to depths;
        append {coordinates: [lower.point.coordinates[0], lower.point.coordinates[1], lower.point.coordinates[2] + 0.2 * depth]} to corners;
        append {coordinates: [upper.point.coordinates[0], upper.point.coordinates[1], upper.point.coordinates[2] - 0.2 * depth]} to corners;
      }
      module Geometry.Solids.TaperedIBeam spar;
      spar.corners = if inputs.side < 0 then [corners[0], corners[1], corners[3], corners[2]] else [corners[2], corners[3], corners[1], corners[0]];
      spar.webThickness = 0.08 * depths[1];
      spar.flangeWidth = 0.025 * inputs.tipChord;
      spar.flangeThickness = 0.10 * depths[1];
      module Geometry.Solids.PlaceSolidInXY placed;
      placed.solid = spar.solid; placed.origin = inputs.root.origin; placed.heading = inputs.root.heading;
      append placed.solid to solids;
    }
  }
}
