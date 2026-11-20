MT DoubleBubbleStations {
  descriptor { usage Template; }
  naturalLanguage { summary "The explicit MT nose, barrel and tail station laws for a conventional fuselage."; }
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
    parameter Length length domain [5 m, 80 m] default 24 m;
    parameter Length width domain [1 m, 12 m] default 3.5 m;
    parameter Length height domain [1 m, 10 m] default 3.4 m;
  }
  algorithm {
    let List<Length> positions = [f * inputs.length for f in [0 / 1, 0.02, 0.08, 0.2, 0.70, 0.86, 0.96, 1 / 1]];
    let List<Length> widths = [f * inputs.width for f in [0.006, 0.3, 0.8, 1 / 1, 1 / 1, 0.78, 0.26, 0.008]];
    let List<Length> heights = [f * inputs.height for f in [0.006, 0.3, 0.8, 1 / 1, 1 / 1, 0.78, 0.26, 0.008]];
    let Length wingX = 0.40 * inputs.length;
    let Length wingHalfWidth = 0.45 * inputs.width;
    let Length tailX = 0.85 * inputs.length;
    let Length tailZ = 0.22 * inputs.height;
    let Boolean tailEnabled = true;
    let Integer railSamples = 1;
  }
}
