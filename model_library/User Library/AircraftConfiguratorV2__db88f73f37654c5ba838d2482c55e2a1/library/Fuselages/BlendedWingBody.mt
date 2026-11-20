MT BlendedWingBody {
  descriptor { usage Template; }
  naturalLanguage { summary "X-48-inspired lifting centre-body: spanwise tangent-airfoil sections form a broad swept planform with a rounded centre nose and thin outboard shoulders. No flattened fuselage proxy is used."; }
  methodSignature {
    implements Geometry.Interfaces.FuselageConstructor {
      length source configuration.length; width source configuration.width; height source configuration.height;
      rootChord source configuration.rootChord;
      profile source configuration.profile;
      solid source algorithm.body.solid; innerSolid source algorithm.core.solid;
      stringerPaths source algorithm.stringerPaths; frameRange source algorithm.frameRange;
      longeronIndices source algorithm.longeronIndices;
      wingRoots source algorithm.wingRoots; tailRoot source algorithm.tailRoot; tailEnabled source algorithm.tailEnabled;
      engineMounts source algorithm.engineMounts; engineStyle source algorithm.engineStyle; tailStyle source algorithm.tailStyle;
    }
  }
  configuration {
    parameter Length length domain [5 m, 80 m] default 24 m;
    parameter Length width domain [1 m, 12 m] default 5 m;
    parameter Length height domain [1 m, 10 m] default 3.2 m;
    parameter List<SplineCurve> profile default [];
    parameter Length rootChord domain [0.5 m, 20 m] default 13.2 m;
  }
  algorithm {
    let List<SplineCurve> selected = [];
    if count(inputs.profile) == 0 {
      module Geometry.Profiles.TangentAirfoilSection fallback;
      append fallback.upper to selected; append fallback.lower to selected;
    } else { for each curve in inputs.profile { append curve to selected; } }
    let Length halfWidth = 1.4 * inputs.width;
    let List<Real> fractions = [-1 / 1, -0.85, -0.6, -0.3, -0.1, 0 / 1, 0.1, 0.3, 0.6, 0.85, 1 / 1];
    let List<Real> leading = [0.32, 0.275, 0.18, 0.07, 0.015, 0 / 1, 0.015, 0.07, 0.18, 0.275, 0.32];
    let List<Real> blend = [1 / 1, 0.95, 0.78, 0.45, 0.15, 0 / 1, 0.15, 0.45, 0.78, 0.95, 1 / 1];
    let List<List<SplineCurve>> sections = [];
    let List<List<SplineCurve>> stringerPaths = [];
    let List<Length> parameters = [];
    for each i in range(count(fractions)) {
      let Length chord = inputs.length + blend[i] * (inputs.rootChord - inputs.length);
      let Length height = inputs.height + blend[i] * (4 / 27 * 0.85 * inputs.rootChord - inputs.height);
      module Geometry.Profiles.TangentAirfoilProfile section;
      section.chord = chord; section.leadingEdgeX = leading[i] * inputs.length; section.station = fractions[i] * halfWidth;
      section.upperStrength = height * (0.5 / 0.85) / (4 / 27 * chord);
      section.lowerStrength = height * (0.35 / 0.85) / (4 / 27 * chord);
      module Geometry.Profiles.PlacedAirfoilSection shoulder;
      shoulder.profile = selected; shoulder.chord = chord; shoulder.leadingEdgeX = leading[i] * inputs.length; shoulder.station = fractions[i] * halfWidth;
      module Geometry.Profiles.BlendedAirfoilSection blended;
      blended.first = [section.upper, section.lower]; blended.second = [shoulder.upper, shoulder.lower]; blended.weight = blend[i];
      let List<SplineCurve> row = blended.curves;
      append row to sections; append fractions[i] * halfWidth to parameters;
      for each curve in row {
        module Geometry.Curves.TrimSpline rail;
        rail.curve = curve; rail.start = 0.15; rail.end = 0.85;
        append [rail.spline] to stringerPaths;
      }
    }
    module Geometry.Solids.NativeSectionLoft body;
    body.sections = sections; body.reversed = [false, true];
    module Geometry.Solids.ScaleSolid core;
    core.solid = body.solid; core.factors = [1 / 1, 0.94, 0.94];
    // Ring frames stay ahead of the shortest shoulder trailing edge.
    // Farther aft the BWB has separate wing-like bays, rather than one annular section.
    let Length shoulderLimit = 0.32 * inputs.length + 0.6 * inputs.rootChord;
    let Length frameEnd = if shoulderLimit < 0.72 * inputs.length then shoulderLimit else 0.72 * inputs.length;
    check frameEnd > 0.38 * inputs.length;
    let List<Integer> longeronIndices = [6, 7, 14, 15];
    let List<Length> frameRange = [0.38 * inputs.length, frameEnd];
    let List<PlanarFrame> wingRoots = [{origin: {coordinates: [0.32 * inputs.length, -halfWidth, 0 m]}, heading: 0 deg}, {origin: {coordinates: [0.32 * inputs.length, halfWidth, 0 m]}, heading: 0 deg}];
    let PlanarFrame tailRoot = {origin: {coordinates: [inputs.length, 0 m, 0 m]}, heading: 0 deg};
    let Boolean tailEnabled = false;
    let List<PlanarFrame> engineMounts = [{origin: {coordinates: [0.65 * inputs.length, -0.36 * halfWidth, 0.22 * inputs.height]}, heading: 0 deg}, {origin: {coordinates: [0.65 * inputs.length, 0.36 * halfWidth, 0.22 * inputs.height]}, heading: 0 deg}];
    let String engineStyle = "dorsal";
    let String tailStyle = "none";
  }
}
