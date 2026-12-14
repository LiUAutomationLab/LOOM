MT BaseFlange {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native sheet-metal base flange: a closed profile (a sketch or a polygon) on a plane, thickened along the plane normal into a flat plate that is a sheet-metal part. It carries the sheet rules every later feature on it shares: thickness, inside bend radius and K-factor (where the neutral line lies, as a fraction of the thickness from the inside; 0.44 is typical for steel, 0.5 for soft aluminium). rule picks a named shop rule (material, thickness, radius and K-factor together, for example Mild steel 2.0 mm; Sheet > Rules > Sheet metal rules shows, edits and adds them) and overrides those three and assigns the material; leave it empty to give them yourself. bendMethod chooses how a bend's flat length is found: k-factor uses the neutral radius, allowance takes bendValue as the bend allowance of a 90 degree bend (scaled for other angles), deduction takes bendValue as the 90 degree bend deduction, table reads the shop bend table named by bendTable (a CSV or Excel (.xlsx, .xls) file in Specs/bend_tables, the example Mild steel DIN 6935 example ships with MT Studio, User Library first: thickness, radius, angle and allowance or deduction per row, interpolated between rows; Edge flange, Miter flange, Hem and Jog can each name their own). Add Edge flanges and Hems to it, cut holes in it, and get its flat pattern with FlatPattern; Sheet check lists manufacturability warnings. For an open sketch (lines that do not close), use Path flange with that sketch as its path: a strip along the lines with a bend at every corner."; useWhen "Use it to start a sheet-metal part by thickening a closed profile on a plane into the initial flat plate."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter ClosedProfile profile required;
    parameter Plane plane required;
    parameter Length thickness domain [0.00005 m,0.1 m] default 0.002 m;
    parameter Length bendRadius domain [0.00005 m,0.5 m] default 0.002 m;
    parameter Real kFactor domain [0,1] default 0.44;
    parameter String rule domain specNames("sheet_rules", "optional") default "";
    parameter String bendMethod domain ["k-factor", "allowance", "deduction", "table"] default "k-factor";
    parameter Length bendValue domain [0 m,0.1 m] default 0 m;
    parameter String bendTable default "";
  }
  algorithm {
    operation sheetBase;
  }
}
