// expected volume: 53941.3 mm3
// Volume = plate 80*60*8 + rib 60*6*40 + the bead round the foot 4*4/2 * 2*(60+6) + its four corners 4 * 4^3/3 = 38400 + 14400 + 1056 + 85.3 = 53941.3 mm3.
MT WeldedRib {
  descriptor { role Assembly; usage Template; }
  about { summary "Skill example (weldment): a rib welded on a base plate. Each is a part of its own (a Component): one mate puts the rib on the plate, one weld line holds it there and lays the bead round its foot."; }
  outputs {
    output List<Solid> plate source steps.platePart.parts;
    output List<Solid> rib source steps.ribPart.parts;
    output List<Solid> beads source steps.ribWeld.beads;
  }
  parameters {
    parameter Length weldSize domain [2 mm,6 mm] default 4 mm;
  }
  steps {
    // the base part: the plate, drawn where it stays, named and grounded
    module Geometry.Planes.StandardPlane ground;
    ground.orientation = "XY";
    module Geometry.Sketches.Sketch plateOutline;
    plateOutline.plane = ground.plane;
    plateOutline.entities = ["rectangle edge centre O 80mm 60mm"];
    module Geometry.Solids.ExtrudeClosedProfile plateBody;
    plateBody.profile = plateOutline.profile; plateBody.plane = plateOutline.plane; plateBody.distance = 8 mm;
    module Geometry.Operations.AssignMaterial plateMetal;
    plateMetal.solid = plateBody.solid; plateMetal.material = "Steel";
    module Geometry.Assembly.Component platePart;
    platePart.solids = [plateMetal.solid]; platePart.name = "Plate"; platePart.grounded = true;

    // the rib, drawn at its own origin: its foot at z = 0
    module Geometry.Sketches.Sketch ribOutline;
    ribOutline.plane = ground.plane;
    ribOutline.entities = ["rectangle edge centre O 60mm 6mm"];
    module Geometry.Solids.ExtrudeClosedProfile ribBody;
    ribBody.profile = ribOutline.profile; ribBody.plane = ribOutline.plane; ribBody.distance = 40 mm;
    module Geometry.Operations.AssignMaterial ribMetal;
    ribMetal.solid = ribBody.solid; ribMetal.material = "Steel";
    module Geometry.Assembly.Component ribPart;
    ribPart.solids = [ribMetal.solid]; ribPart.name = "Rib";

    // the mate puts the rib in place; the weld holds it there and lays the bead where the two touch
    fix ribPart.bottom on platePart.top;
    weld ribPart to platePart size inputs.weldSize as ribWeld;
  }
}
