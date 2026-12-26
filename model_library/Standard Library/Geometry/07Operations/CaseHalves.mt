MT CaseHalves {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A closed form made into the two halves of a case in one step: hollowed to wall, and parted along surface, a sheet of any shape that reaches past the form all round, or along the plane when no surface is given. The plane's normal is the way the halves come apart: upper is the half it points to. lip stands that high on the lower half along the inside edge of its wall, lipWidth wide (0 takes 0.4 of the wall), and the upper half gets the groove for it with clearance on every side. seam is an even gap left to see along the parting line, seamDepth deep (0 takes 0.4 of the wall). lip 0 and seam 0 leave a plain joint. For a moulded part take the line with Draft curve and the sheet with Parting surface (across true)."; useWhen "Use it for a hand-held or curved product in two shells. For halves that exist already use Lip and groove pair."; }
  outputs {
    output Solid lower;
    output Solid upper;
  }
  parameters {
    parameter Solid solid required;
    parameter Plane plane required;
    parameter Surface surface optional;
    parameter Length wall domain [0.1 mm,0.1 m] default 2 mm;
    parameter Length lip domain [0 m,0.1 m] default 2 mm;
    parameter Length lipWidth domain [0 m,0.1 m] default 0 mm;
    parameter Length clearance domain [0 m,0.01 m] default 0.1 mm;
    parameter Length seam domain [0 m,0.01 m] default 0 mm;
    parameter Length seamDepth domain [0 m,0.1 m] default 0 mm;
  }
  steps {
    operation caseHalves;
  }
}
