MT FuselageConstructor {
  descriptor { role Interface; }
  naturalLanguage { summary "A body on aircraft axes (+X aft, +Y right, +Z up), with explicit wing/tail attachment frames. Width is the cabin/body width control; implementations declare their own footprint law."; }
  contract {
    interface Method fuselage {
      input Length length;
      input Length width;
      input Length height;
      input Length rootChord;
      input List<SplineCurve> profile;
      output Solid solid;
      output Solid innerSolid;
      output List<List<SplineCurve>> stringerPaths;
      output List<List<Real>> memberReferences;
      output List<Length> frameRange;
      output List<Integer> longeronIndices;
      output List<PlanarFrame> engineMounts;
      output String engineStyle;
      output String tailStyle;
      output List<PlanarFrame> wingRoots;
      output PlanarFrame tailRoot;
      output Boolean tailEnabled;
    }
  }
}
