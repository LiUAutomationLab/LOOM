MT NewModel {
  // This file's kind (role) and whether it is reusable (Template).
  descriptor { role Assembly; usage Template; }

  // One plain sentence for the library. Rewrite it for your assembly.
  naturalLanguage { summary "A new assembly: bring in the parts, ground one, connect the rest."; }

  // Each part you insert becomes an output; this empty list then goes. The Assembly role also gives the file a `parts` port
  // (every part output, in order), so another assembly can insert this one as a single sub-assembly. Until a part is in, this
  // empty list is that port: a file needs one output.
  methodSignature {
    output List<Solid> parts source algorithm.parts;
  }

  // Changeable inputs, e.g.  parameter Angle open default 0 deg;
  configuration { }

  // Steps: add parts, ground one, connect the rest with joints or mates.
  algorithm {
    let List<Solid> parts = [];
  }
}
