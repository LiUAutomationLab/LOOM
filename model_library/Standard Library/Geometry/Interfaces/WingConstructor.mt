MT WingConstructor {
  descriptor { role Interface; }
  naturalLanguage { summary "A closed half-wing attached to a PlanarFrame. Semi-span is outboard distance, side is -1 left or +1 right, and sweep is leading-edge angle. The engine mount is an attachment datum supplied by the selected wing."; }
  contract {
    interface Method wing {
      input String instanceName;
      input PlanarFrame root;
      input Length semiSpan;
      input Angle sweep;
      input Length rootChord;
      input List<SplineCurve> profile;
      input Length tipChord;
      input Real side;
      input Integer ribCount;
      output Solid solid;
      output List<SplineCurve> rootSections;
      output List<SplineCurve> tipSections;
      output PlanarFrame tip;
      output PlanarFrame engineMount;
      output List<PlanarFrame> ribFrames;
      output List<Length> ribChords;
    }
  }
}
