MT FlexSolid {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Flex: deforms a whole solid along an axis line, as Flex in other CAD programs does. mode bend wraps the stretch of the solid between the axis line's start and end round an arc of angle (its centre line keeps its length), bending toward the direction nx, ny, nz (square to the axis; with one along the axis, any square direction is used); twist turns it about the axis, from 0 at the start to angle at the end; taper scales its cross-section about the axis, from 1 at the start to factor at the end; stretch scales it along the axis by factor; push moves the skin out of the body by distance (negative: in) at each place at, fading smoothly to nothing at reach, with no axis needed; along lays the body, drawn straight along the axis line, along the curve path instead (what lay a distance along the line lies that far along the curve, turned with it, and past the curve's ends it runs on straight). Before the start the solid is left as it is, and past the end it is carried on as the end of the zone left it. Every face keeps its edges, so the result is a closed solid that can be cut, filleted and shelled; material is kept."; useWhen "Use it to bend a bar or a handle, twist a blade or a bar, taper a post or a leg, or stretch part of a body along a line, keeping the rest of the solid as it is; late in a design, push a finished body fuller or flatter at a place (5 mm fuller here), or bend a straight handle, rail or strip to a curve after it is made."; }
  outputs {
    output Solid solid;
  }
  parameters {
    parameter Solid solid required;
    parameter String mode domain ["bend", "twist", "taper", "stretch", "push", "along"] default "bend";
    parameter Line axis optional;
    parameter Angle angle domain [-360 deg,360 deg] default 90 deg;
    parameter Real factor domain [0.01,100] default 1.5;
    parameter Real nx default 0;
    parameter Real ny default 0;
    parameter Real nz default 1;
    parameter List<Point> at optional;
    parameter Length distance domain [-0.5 m,0.5 m] default 2 mm;
    parameter Length reach domain [0.001 m,5 m] default 30 mm;
    parameter Curve path optional;
  }
  steps {
    operation flexSolid;
  }
}
