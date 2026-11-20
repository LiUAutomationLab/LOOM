MT RibConstructor {
  descriptor { role Interface; }
  naturalLanguage { summary "Construct one named solid rib from the actual supplied wing at a section frame. Chord sizes optional features; thickness is the distance between the two slicing planes."; }
  contract {
    interface Method rib {
      input String instanceName;
      input Solid wing;
      input PlanarFrame section;
      input Length chord;
      input Length thickness;
      output Solid solid;
    }
  }
}
