MT LipGroovePair {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A lip on one half of a case and its groove in the other, from one set of sizes. Give the two halves as they stand when closed: the lip follows the edge of the wall where they touch, whatever its outline. wall and height are the lip; the groove is clearance wider on each side and gap deeper. side inside puts the lip along the inside edge of the wall, outside along its outside edge. Refused when the wall is too thin for the lip and its room. The lip has no draft."; useWhen "Use it for a lid and a case that must line up. For a lip or a groove alone use Lip, Groove or Lip on rim."; }
  outputs {
    output Solid lip;
    output Solid groove;
  }
  parameters {
    parameter Solid lipPart required;
    parameter Solid groovePart required;
    parameter Length wall domain [0.05 mm,0.1 m] default 1 mm;
    parameter Length height domain [0.05 mm,0.1 m] default 1.5 mm;
    parameter Length clearance domain [0 m,0.01 m] default 0.1 mm;
    parameter Length gap domain [0 m,0.01 m] default 0.2 mm;
    parameter String side domain ["inside", "outside"] default "inside";
  }
  steps {
    operation lipGroovePair;
  }
}
