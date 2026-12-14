MT SheetMetalFlange {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native bent sheet-metal part: a base leg and an upright flange of constant thickness joined by a true cylindrical bend, extruded along +Y by the width. baseLength and flangeHeight are outside dimensions; bendRadius is the inside radius. Each leg must be longer than bendRadius + thickness. The flat-pattern length is baseLength + flangeHeight - 2 (bendRadius + thickness) + bend allowance, where the allowance is (bendRadius + kFactor thickness) times the bend angle (pi/2). It is a sheet-metal part like a Base flange: Edge flange, Hem, Flat pattern, the cut list and Sheet check work on it. kFactor sets where the neutral line lies (0.44 as a steel default); rule, a named shop rule, sets the thickness, bend radius, K-factor and material together (leave it empty to give them yourself). at, a click on a face of onSolid, stands the bracket on that face: its corner at the click, its base leg on the face and its flange rising along the face's outward normal (spin turns it about the normal); origin is not used for the position then."; useWhen "Use it to create a bent bracket with a base leg and upright flange of constant thickness joined by a cylindrical bend."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Point origin required;
    parameter Length thickness domain [0.00005 m,0.1 m] default 0.002 m;
    parameter Length bendRadius domain [0.00005 m,0.5 m] default 0.002 m;
    parameter Length baseLength domain [0.001 m,100 m] default 0.05 m;
    parameter Length flangeHeight domain [0.001 m,100 m] default 0.03 m;
    parameter Length width domain [0.001 m,100 m] default 0.04 m;
    parameter Real kFactor domain [0,1] default 0.44;
    parameter String rule domain specNames("sheet_rules", "optional") default "";
    parameter Solid onSolid optional;
    parameter List<Point> at default [];
    parameter Angle spin domain [-360 deg,360 deg] default 0 deg;
  }
  algorithm {
    operation sheetMetalFlange;
  }
}
