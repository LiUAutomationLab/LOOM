MT SubmarineStations {
  descriptor { usage Template; }
  naturalLanguage { summary "Station law of a conceptual submarine hull: rounded bow, cylindrical mid-body and tapered stern, with equal width and height."; }
  methodSignature {
    implements AircraftConfiguratorV2.library.Interfaces.FuselageStationsConstructor {
      length source configuration.length;
      width source configuration.width;
      height source configuration.height;
      positions source algorithm.positions;
      widths source algorithm.widths;
      heights source algorithm.heights;
      wingX source algorithm.wingX;
      wingHalfWidth source algorithm.wingHalfWidth;
      tailX source algorithm.tailX;
      tailZ source algorithm.tailZ;
      tailEnabled source algorithm.tailEnabled;
      railSamples source algorithm.railSamples;
    }
  }
  configuration {
    parameter Length length domain [20 m, 120 m] default 60 m;
    parameter Length width domain [3 m, 12 m] default 7 m;
    parameter Length height domain [3 m, 12 m] default 7 m;
  }
  algorithm {
    let List<Length> positions = [f * inputs.length for f in [0 / 1, 0.01, 0.04, 0.08, 0.13, 0.20, 0.70, 0.80, 0.90, 0.97, 1 / 1]];
    let List<Length> widths = [f * inputs.width for f in [0.006, 0.35, 0.62, 0.82, 0.95, 1 / 1, 1 / 1, 0.92, 0.65, 0.30, 0.008]];
    let List<Length> heights = [f * inputs.height for f in [0.006, 0.35, 0.62, 0.82, 0.95, 1 / 1, 1 / 1, 0.92, 0.65, 0.30, 0.008]];
    let Length wingX = 0.40 * inputs.length;
    let Length wingHalfWidth = 0.45 * inputs.width;
    let Length tailX = 0.85 * inputs.length;
    let Length tailZ = 0.22 * inputs.height;
    let Boolean tailEnabled = false;
    let Integer railSamples = 3;
  }
}
