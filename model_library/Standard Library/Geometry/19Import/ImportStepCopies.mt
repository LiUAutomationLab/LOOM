MT ImportStepCopies {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Reads many copies of a few shared solids from a STEP file inside the model library, for example the fasteners of an assembly. The STEP file holds each distinct solid once; the JSON file with the same name next to it lists every copy with the solid it is and where it goes. The result is one multi-body part, and loading it costs one solid per distinct shape, not one per copy. Set type to a number to get just that one distinct solid (where the file keeps it), the part a fastener class is made of; -1 gives every copy. Made by tools/step_fasteners.py or by Import STEP."; useWhen "Use it to read many copies of shared solids, like fasteners, from a STEP file in the library."; }
  methodSignature {
    value String path source configuration.path;
    value Integer type source configuration.type;
    output Solid solid;
  }
  configuration {
    parameter String path required;
    parameter Integer type domain [-1,100000] default -1;
  }
  algorithm {
    operation importStepCopies;
  }
}
