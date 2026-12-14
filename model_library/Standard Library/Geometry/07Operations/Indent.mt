MT Indent {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Indent, as in other CAD programs: the shape of the tool body pressed into the target. mode cut leaves a pocket shaped like the tool grown by clearance; form also adds a wall thickness thick round that pocket where the tool pushed in, so a thin plate or shell gets a raised dent (or a bump on its far side) instead of a hole. The target keeps its material; the tool is not kept."; useWhen "Use it to form a recess, a dent or a seat for another part into a plate, a cover or a moulded shell, shaped by that part."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid target required;
    parameter Solid tool required;
    parameter String mode domain ["cut", "form"] default "form";
    parameter Length thickness domain [0 m,1 m] default 1 mm;
    parameter Length clearance domain [0 m,1 m] default 0 m;
  }
  algorithm {
    operation indent;
  }
}
