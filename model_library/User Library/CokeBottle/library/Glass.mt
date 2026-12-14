MT Glass {
  // The base part of the CokeBottle assembly: the bottle's axis is Z, its foot on the ground. It also gives what the other parts
  // are made from or mate to: its inside (the cola is made from it) and two frames on the axis, the inside floor and the lip.
  descriptor { role Part; version "0.1"; usage Template; }

  naturalLanguage { summary "The fluted Georgia green glass of an 8 oz contour bottle: a revolved section cut by a wavy column for the flutes, then hollowed by the bore. It gives its inside (for the cola) and the floor and lip frames the other parts mate to."; }

  methodSignature {
    values configuration;
    output Solid solid source algorithm.glass.solid;
    output Solid inside source algorithm.boreTurned.solid;
    output Point floor source algorithm.insideFloor.point;
    output Point lip source algorithm.lipCentre.point;
  }

  configuration {
    parameter Length lowerBulgeRadius domain [26.5 mm,30 mm] default 28 mm;
    parameter Length waistRadius domain [20.5 mm,24 mm] default 21.8 mm;
    parameter Length upperBulgeRadius domain [25.5 mm,28.5 mm] default 27.5 mm;
    parameter Length wall domain [1.5 mm,3.5 mm] default 2.5 mm;
  }

  algorithm {
    module Geometry.Planes.StandardPlane front;
    front.orientation = "XZ";
    module Geometry.Planes.StandardPlane ground;
    ground.orientation = "XY";
    // glass: the revolved outside, cut by a wavy column for the flutes, then hollowed
    module Geometry.Sketches.Sketch glassSection;
    glassSection.plane = front.plane;
    glassSection.entities = [
      "point p1 25mm 0mm",
      "point p2 26.6mm 1.8mm",
      "point p3 27.6mm 7mm",
      "point lowerBulge 28mm 20mm",
      "point p5 27.8mm 38mm",
      "point p6 26.2mm 60mm",
      "point p7 23.8mm 82mm",
      "point waist 21.8mm 96mm",
      "point p9 22.4mm 106mm",
      "point p10 25.6mm 118mm",
      "point upperBulge 27.5mm 128mm",
      "point p12 27.2mm 136mm",
      "point p13 24.5mm 146mm",
      "point p14 20.5mm 156mm",
      "point p15 16mm 166mm",
      "point p16 13.2mm 174mm",
      "point p17 12.1mm 179mm",
      "point p18 12.1mm 180.8mm",
      "point p19 13mm 182.6mm",
      "point p20 13mm 185.2mm",
      "point p21 12.2mm 186.9mm",
      "point p22 0mm 2.5mm",
      "point p23 12mm 2.2mm",
      "point p24 20mm 1mm",
      "point p25 23.5mm 0mm",
      "point top 0mm 186.9mm",
      "spline underside p22 p23 p24 p25",
      "line seat p25 p1",
      "spline side p1 p2 p3 lowerBulge p5 p6 p7 waist p9 p10 upperBulge p12 p13 p14 p15 p16 p17 p18 p19 p20 p21",
      "line mouth p21 top",
      "line centre top p22",
      "axis spin p22 top",
      "dim dx O lowerBulge #0",
      "dim dx O waist #1",
      "dim dx O upperBulge #2"
    ];
    glassSection.dimensions = [inputs.lowerBulgeRadius, inputs.waistRadius, inputs.upperBulgeRadius];
    module Geometry.Solids.RevolveProfile glassTurned;
    glassTurned.profile = glassSection.profile;
    glassTurned.axis = glassSection.axis;
    module Geometry.Sketches.Sketch fluteOutline;
    fluteOutline.plane = ground.plane;
    fluteOutline.entities = [
      "point p1 29mm 0mm",
      "point p2 24.127mm 4.799mm",
      "point p3 26.793mm 11.098mm",
      "point p4 20.454mm 13.667mm",
      "point p5 20.506mm 20.506mm",
      "point p6 13.667mm 20.454mm",
      "point p7 11.098mm 26.793mm",
      "point p8 4.799mm 24.127mm",
      "point p9 0mm 29mm",
      "point p10 -4.799mm 24.127mm",
      "point p11 -11.098mm 26.793mm",
      "point p12 -13.667mm 20.454mm",
      "point p13 -20.506mm 20.506mm",
      "point p14 -20.454mm 13.667mm",
      "point p15 -26.793mm 11.098mm",
      "point p16 -24.127mm 4.799mm",
      "point p17 -29mm 0mm",
      "point p18 -24.127mm -4.799mm",
      "point p19 -26.793mm -11.098mm",
      "point p20 -20.454mm -13.667mm",
      "point p21 -20.506mm -20.506mm",
      "point p22 -13.667mm -20.454mm",
      "point p23 -11.098mm -26.793mm",
      "point p24 -4.799mm -24.127mm",
      "point p25 0mm -29mm",
      "point p26 4.799mm -24.127mm",
      "point p27 11.098mm -26.793mm",
      "point p28 13.667mm -20.454mm",
      "point p29 20.506mm -20.506mm",
      "point p30 20.454mm -13.667mm",
      "point p31 26.793mm -11.098mm",
      "point p32 24.127mm -4.799mm",
      "spline wave p1 p2 p3 p4 p5 p6 p7 p8 p9 p10 p11 p12 p13 p14 p15 p16 p17 p18 p19 p20 p21 p22 p23 p24 p25 p26 p27 p28 p29 p30 p31 p32 p1"
    ];
    module Geometry.Solids.ExtrudeClosedProfile fluteColumn;
    fluteColumn.profile = fluteOutline.profile;
    fluteColumn.plane = fluteOutline.plane;
    fluteColumn.distance = 0.19 m;
    module Geometry.Boolean.BooleanIntersection glassFluted;
    glassFluted.target = glassTurned.solid;
    glassFluted.tool = fluteColumn.solid;
    module Geometry.Sketches.Sketch bore;
    bore.plane = front.plane;
    bore.entities = [
      "point floor 0mm 5mm",
      "point p2 14mm 5.2mm",
      "point p3 21mm 7.5mm",
      "point p4 22.2mm 14mm",
      "point p5 22.2mm 30mm",
      "point p6 22mm 45mm",
      "point p7 21.5mm 60mm",
      "point p8 20.8mm 82mm",
      "point waistIn 19.3mm 96mm",
      "point p10 19.8mm 106mm",
      "point p11 22mm 122mm",
      "point p12 22.2mm 130mm",
      "point p13 21.5mm 140mm",
      "point p14 20.5mm 148mm",
      "point p15 18mm 156mm",
      "point p16 14mm 166mm",
      "point p17 10.5mm 174mm",
      "point p18 8.5mm 179mm",
      "point p19 8mm 182mm",
      "point p20 8mm 188.9mm",
      "point ceiling 0mm 188.9mm",
      "spline wall floor p2 p3 p4 p5 p6 p7 p8 waistIn p10 p11 p12 p13 p14 p15 p16 p17 p18 p19",
      "line riser p19 p20",
      "line lid p20 ceiling",
      "line centre ceiling floor",
      "axis spin floor ceiling",
      "dim dx O waistIn #0"
    ];
    bore.dimensions = [inputs.waistRadius - inputs.wall];
    module Geometry.Solids.RevolveProfile boreTurned;
    boreTurned.profile = bore.profile;
    boreTurned.axis = bore.axis;
    module Geometry.Boolean.BooleanDifference glassHollow;
    glassHollow.target = glassFluted.solid;
    glassHollow.tool = boreTurned.solid;
    module Geometry.Operations.AssignMaterial glass;
    glass.solid = glassHollow.solid;
    glass.material = "Glass #a9d6c16b";

    // frames on the axis for the assembly: the inside floor (where the bore starts) and the centre of the lip
    module Geometry.Points.PointXYZ insideFloor;
    insideFloor.x = 0 mm; insideFloor.y = 0 mm; insideFloor.z = 5 mm;
    module Geometry.Points.PointXYZ lipCentre;
    lipCentre.x = 0 mm; lipCentre.y = 0 mm; lipCentre.z = 186.9 mm;
  }
}
