MT NewModel {
  // What this file is: an assembly others can use with their own sizes.
  descriptor { role Assembly; usage Template; }

  // What the assembly is and what it is for, as the library shows it.
  about { summary "A new assembly: bring in the parts, ground one, connect the rest."; }

  // Every part in the assembly, one output each. Another assembly that
  // inserts this one gets them together, as its `parts`.
  outputs {
    output List<Solid> parts source steps.parts;   // empty for now: the first part you insert takes its place
  }

  // Values you can change, such as: parameter Angle open default 0 deg;
  parameters { }

  // How it goes together: the parts, one grounded, the rest joined to it.
  steps {
    let List<Solid> parts = [];
  }
}
