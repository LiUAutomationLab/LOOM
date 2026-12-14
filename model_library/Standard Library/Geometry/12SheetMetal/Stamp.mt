MT Stamp {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native sheet-metal stamp: a punch solid of your own (standing up from the bottom face of the sheet) pressed into the base flange, a wall of one sheet thickness round it. The blank is the sheet as it was. Left as drawn when at is empty; with points in at the tool is pressed at each of them: its insertionPoint (the middle of its box when empty) goes on the point, moved in the sheet's plane only, after turning it rotation about the sheet's normal. As a SolidWorks forming tool: stopAt (optional) is a point on the tool's stopping face, a flat face square to the sheet's normal; the tool is moved along the normal so that face lies on the bottom face of the sheet (where the punch stands up from). remove (optional) are points on flat faces of the tool to leave open: the wall over each is cut away, the walls beside it stopping at its plane, as a louver's mouth or an open-topped boss. flip turns the tool over (Tab while placing, as SolidWorks): it hangs from the top face and the form is pressed out of the bottom. While the at row is being clicked, Tab flips and the left and right arrow keys turn the tool by 90 deg."; useWhen "Use it to press a custom solid punch into the base flange, creating a wall of one sheet thickness around the impression."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid sheet required;
    parameter Solid tool required;
    parameter List<Point> at default [];
    parameter Point insertionPoint optional;
    parameter Angle rotation domain [-360 deg,360 deg] default 0 deg;
    parameter Point stopAt optional;
    parameter List<Point> remove default [];
    parameter Boolean flip default false;
  }
  algorithm {
    operation sheetStamp;
  }
}
