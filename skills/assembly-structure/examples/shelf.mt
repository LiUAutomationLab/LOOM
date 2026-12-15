// expected volume: 2880000.0 mm3
// Volume = top 400*250*18 + 4 legs 30*30*300 = 1800000 + 1080000 = 2880000 mm3.
// expected box: -200 -125 -300 200 125 18 mm
MT Shelf {
  descriptor { role Assembly; usage Template; }
  about { summary "Skill example (assembly-structure): a shelf as an assembly. Each part is drawn at its own origin and named as a component (Top, Leg); the top is the grounded base and gives one frame per leg; one leg is drawn once and mated onto each frame in a loop, so the parts list says Leg x4 and the legs follow the top."; }
  outputs {
    output List<Solid> top source steps.top.parts;
    output List<Solid> legs source steps.legs;
  }
  parameters {
    parameter Length length domain [200 mm,1200 mm] default 400 mm;
    parameter Length depth domain [150 mm,600 mm] default 250 mm;
    parameter Length height domain [100 mm,900 mm] default 300 mm;
    parameter Length legInset domain [10 mm,100 mm] default 30 mm;
  }
  steps {
    // the base part: the top, drawn with its underside at the origin, grounded
    module Geometry.Planes.StandardPlane ground;
    ground.orientation = "XY";
    module Geometry.Sketches.Sketch topOutline;
    topOutline.plane = ground.plane;
    topOutline.entities = ["rectangle edge centre O #0 #1"];
    topOutline.dimensions = [inputs.length, inputs.depth];
    module Geometry.Solids.ExtrudeClosedProfile topBody;
    topBody.profile = topOutline.profile; topBody.plane = topOutline.plane; topBody.distance = 18 mm;
    module Geometry.Operations.AssignMaterial topWood;
    topWood.solid = topBody.solid; topWood.material = "Oak";
    module Geometry.Assembly.Component top;
    top.solids = [topWood.solid]; top.name = "Top"; top.grounded = true;

    // the leg, drawn once at its own origin: its foot at 0, its top (the face that meets the top) at the height, framed there
    module Geometry.Sketches.Sketch legOutline;
    legOutline.plane = ground.plane;
    legOutline.entities = ["rectangle edge centre O 30mm 30mm"];
    module Geometry.Solids.ExtrudeClosedProfile legBody;
    legBody.profile = legOutline.profile; legBody.plane = legOutline.plane; legBody.distance = inputs.height;
    module Geometry.Operations.AssignMaterial legSteel;
    legSteel.solid = legBody.solid; legSteel.material = "Steel";
    module Geometry.Operations.BodyAppearance legPaint;   // painted: a colour over the material, once, so all four legs have it
    legPaint.solid = legSteel.solid; legPaint.colour = "#2b2f33"; legPaint.finish = "satin";
    module Geometry.Points.PointXYZ legTopCentre;
    legTopCentre.x = 0 mm; legTopCentre.y = 0 mm; legTopCentre.z = inputs.height;
    module Geometry.Joints.JointOrigin legShape;
    legShape.solid = legPaint.solid; legShape.at = legTopCentre.point; legShape.name = "top"; legShape.nz = -1;

    // four legs: the top gives a frame at each corner (inset from its edges), and a leg is mated under each
    let List<Solid> legs = [];
    for each i in range(4) {
      module Geometry.Points.PointXYZ corner;
      corner.x = if i % 2 == 0 then -(inputs.length / 2 - inputs.legInset) else inputs.length / 2 - inputs.legInset;
      corner.y = if i < 2 then -(inputs.depth / 2 - inputs.legInset) else inputs.depth / 2 - inputs.legInset;
      corner.z = 0 mm;
      module Geometry.Joints.JointOrigin legSeat;
      legSeat.solid = top.parts[0]; legSeat.at = corner.point; legSeat.name = "legSeat";
      module Geometry.Assembly.Component leg;
      leg.solids = [legShape.solid]; leg.name = "Leg";
      module Geometry.Joints.OriginJoint legUnderTop;
      legUnderTop.solid = leg.parts[0]; legUnderTop.origin = "top"; legUnderTop.parent = legSeat.solid; legUnderTop.parentOrigin = "legSeat"; legUnderTop.flip = true;
      append legUnderTop.solid to legs;
    }
  }
}
