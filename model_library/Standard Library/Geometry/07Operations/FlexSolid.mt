MT FlexSolid {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Flex: deforms a whole solid along an axis line, as Flex in other CAD programs does. mode bend wraps the stretch of the solid between the axis line's start and end round an arc of angle (its centre line keeps its length), bending toward the direction nx, ny, nz (square to the axis; with one along the axis, any square direction is used); twist turns it about the axis, from 0 at the start to angle at the end; taper scales its cross-section about the axis, from 1 at the start to factor at the end; stretch scales it along the axis by factor. Before the start the solid is left as it is, and past the end it is carried on as the end of the zone left it. Every face keeps its edges, so the result is a closed solid that can be cut, filleted and shelled; material is kept."; useWhen "Use it to bend a bar or a handle, twist a blade or a bar, taper a post or a leg, or stretch part of a body along a line, keeping the rest of the solid as it is."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter String mode domain ["bend", "twist", "taper", "stretch"] default "bend";
    parameter Line axis required;
    parameter Angle angle domain [-360 deg,360 deg] default 90 deg;
    parameter Real factor domain [0.01,100] default 1.5;
    parameter Real nx default 0;
    parameter Real ny default 0;
    parameter Real nz default 1;
  }
  algorithm {
    operation flexSolid;
  }
}
