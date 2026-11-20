MT WingSegmentRibConstructor {
  descriptor { role Interface; }
  naturalLanguage { summary "Construct a solid rib from a selected wing at a supplied section frame. The frame origin is at the local leading edge and thickness is measured along local Y."; }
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
