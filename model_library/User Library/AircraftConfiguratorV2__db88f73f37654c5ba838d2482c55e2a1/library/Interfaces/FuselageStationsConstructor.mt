MT FuselageStationsConstructor {
  descriptor { role Interface; }
  naturalLanguage { summary "Dimension laws and attachment coordinates for an interchangeable fuselage family."; }
  contract {
    interface Method shape {
      input Length length;
      input Length width;
      input Length height;
      output List<Length> positions;
      output List<Length> widths;
      output List<Length> heights;
      output Length wingX;
      output Length wingHalfWidth;
      output Length tailX;
      output Length tailZ;
      output Boolean tailEnabled;
      output Integer railSamples;
    }
  }
}
