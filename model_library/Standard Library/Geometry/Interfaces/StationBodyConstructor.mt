MT StationBodyConstructor {
  descriptor { role Interface; }
  naturalLanguage { summary "Build one closed body from equally ordered X positions, widths and heights. The section topology is chosen by the implementation."; }
  contract {
    interface Method body {
      input List<Length> positions;
      input List<Length> widths;
      input List<Length> heights;
      input Integer railSamples;
      output Solid solid;
      output List<List<SplineCurve>> sections;
      output List<List<SplineCurve>> rails;
    }
  }
}
