MT ImportStep {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Reads one solid from a STEP file kept inside the model library, for example User Library/Parts/bracket.step. The result is a plain body: the original program's features and history are not restored, so use it as a base to modify with fillets, holes, shells and Boolean operations. By default the file must hold exactly one solid; set bodies to all to keep every solid in it together as one multi-body part (the fasteners of an assembly). unit file (the default) trusts the unit the file declares, so a file from any CAD program, in millimetres, inches or metres, and a file from MT Studio, comes in at its true size; m, mm, cm, in or ft say what the numbers are whatever the file declares, for a file that declares its unit wrongly; upAxis y turns a file drawn Y-up (as many mesh and game tools write it) so its Y becomes Z. Absolute paths and paths outside the library are refused."; useWhen "Use it to read one solid from a STEP file in the library; for many copies of shared solids use ImportStepCopies."; }
  methodSignature {
    value String path source configuration.path;
    value String unit source configuration.unit;
    value String bodies source configuration.bodies;
    value String upAxis source configuration.upAxis;
    output Solid solid;
  }
  configuration {
    parameter String path required;
    parameter String unit domain ["file", "m", "mm", "cm", "in", "ft"] default "file";
    parameter String bodies domain ["one", "all"] default "one";
    parameter String upAxis domain ["z", "y"] default "z";
  }
  algorithm {
    operation importStep;
  }
}
