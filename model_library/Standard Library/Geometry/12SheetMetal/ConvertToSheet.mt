MT ConvertToSheet {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native sheet-metal conversion: makes a solid that is sheet metal in shape into a sheet-metal part. A flat plate (a profile extruded by one thickness) gets the rules bendRadius (inside) and kFactor; its normal points up (toward +z, or +x or +y for plates standing on edge). A bent part (flat panels of one thickness joined by round bends) or a shelled solid (panels meeting at sharp corners, such as a box shelled to a tray) keeps its exact geometry: its panels and bends are read from the faces, the biggest panel becomes the base, each bend keeps its own radius (a sharp corner is a bend of radius 0) and kFactor sets where the neutral line lies; bendRadius is the radius of flanges added later. Where shelled walls meet each other the corner is ripped, so the flat pattern leaves the corner column out. Then Edge flange, Hem, Vent, Tab, the flat pattern, bend table and DXF work on it. A plate too thick to be sheet metal, or a solid with curved skins, is refused with the reason. fixed, a point on a panel (pick it in the 3D view), makes that panel the base that stays put instead of the biggest one: the flat pattern is laid out from it. bends (picks near the edges or corners between panels) chooses which joints become bends; every other joint is a rip (a seam), so a wall can hang from its neighbour instead of from the base. Empty: the bends are found for you. The thickness is measured from the solid (the Sheet cut list shows it); thickness, when given, is the thickness the part should have: a solid that measures within 2 % of it takes that exact value (a STEP part 1.996 mm thick becomes 2 mm), and one of another thickness is refused with the thickness it measures."; useWhen "Use it when you have a solid that looks like sheet metal but is not a sheet-metal part, to make it one."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter Length bendRadius domain [0.00005 m,0.5 m] default 0.002 m;
    parameter Real kFactor domain [0,1] default 0.44;
    parameter List<Point> fixed default [];
    parameter List<Point> bends default [];
    parameter Length thickness domain [0.00005 m,0.1 m] optional;
  }
  algorithm {
    operation sheetConvertAny;
  }
}
