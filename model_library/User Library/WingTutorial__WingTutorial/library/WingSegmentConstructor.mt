MT WingSegmentConstructor {
  descriptor { role Interface; }
  naturalLanguage { summary "Build a closed wing segment from a root attachment frame and return the frame at the next segment's root. The frame holds a world origin and heading about +Z. Local +X is chordwise and local -Y is outboard."; }
  contract {
    interface Method segment {
      input String instanceName;
      input PlanarFrame root;
      input Length length;
      input Angle sweep;
      input Length rootChord;
      input Length tipChord;
      output Solid solid;
      output PlanarFrame tip;
    }
  }
}
