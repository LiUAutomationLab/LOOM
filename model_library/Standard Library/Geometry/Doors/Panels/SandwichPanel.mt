MT SandwichPanel {
  descriptor { usage Template; }
  naturalLanguage { summary "Replaceable layered folding-door panel with real window/wicket cuts, glazing and simplified optional stiffening beads."; }
  methodSignature {
    implements Geometry.Doors.Interfaces.PanelConstructor {
      width source configuration.width;
      height source configuration.height;
      thickness source configuration.thickness;
      windowRows source configuration.windowRows;
      fullGlazing source configuration.fullGlazing;
      wicket source configuration.wicket;
      windowHeight source configuration.windowHeight;
      windowSill source configuration.windowSill;
      wicketWidth source configuration.wicketWidth;
      wicketHeight source configuration.wicketHeight;
      ribbed source configuration.ribbed;
      wicketRightHinged source configuration.wicketRightHinged;
      wicketAngle source configuration.wicketAngle;
      outside source algorithm.outside;
      inside source algorithm.inside;
      cores source algorithm.cores;
      trims source algorithm.trims;
      glazing source algorithm.glazing;
      wickets source algorithm.wickets;
    }
  }
  configuration {
    parameter Length width default 1 m;
    parameter Length height default 4 m;
    parameter Length thickness default 40 mm;
    parameter Integer windowRows default 0;
    parameter Boolean fullGlazing default false;
    parameter Boolean wicket default false;
    parameter Length windowHeight default 500 mm;
    parameter Length windowSill default 1100 mm;
    parameter Length wicketWidth default 750 mm;
    parameter Length wicketHeight default 2100 mm;
    parameter Boolean ribbed default true;
    parameter Boolean wicketRightHinged default true;
    parameter Angle wicketAngle default 0 deg;
  }
  algorithm {
    check inputs.thickness >= 20 mm and inputs.thickness <= 80 mm;
    module Geometry.Doors.Components.PanelOpenings openings;
    openings.width = inputs.width; openings.height = inputs.height; openings.rows = inputs.windowRows;
    openings.fullGlazing = inputs.fullGlazing; openings.wicket = inputs.wicket; openings.windowHeight = inputs.windowHeight;
    openings.windowSill = inputs.windowSill; openings.wicketWidth = inputs.wicketWidth; openings.wicketHeight = inputs.wicketHeight;
    module Geometry.Doors.Components.PerforatedLayer front;
    front.width = inputs.width; front.height = inputs.height; front.front = -inputs.thickness/2; front.back = -inputs.thickness/2+1.5 mm; front.openings = openings.rectangles;
    module Geometry.Doors.Components.PerforatedLayer rear;
    rear.width = inputs.width; rear.height = inputs.height; rear.front = inputs.thickness/2-1.5 mm; rear.back = inputs.thickness/2; rear.openings = openings.rectangles;
    module Geometry.Doors.Components.PerforatedLayer core;
    core.width = inputs.width; core.height = inputs.height; core.front = -inputs.thickness/2+1.5 mm; core.back = inputs.thickness/2-1.5 mm; core.openings = openings.rectangles;
    let List<Solid> outside = [front.solid];
    let List<Solid> inside = [rear.solid];
    let List<Solid> cores = [core.solid];
    let List<Solid> trims = [];
    let List<Solid> glazing = [];
    let List<Solid> wickets = [];
    if inputs.ribbed {
      module Geometry.Doors.Components.SheetRibs ribs;
      ribs.width = inputs.width; ribs.height = inputs.height; ribs.thickness = inputs.thickness; ribs.openings = openings.rectangles;
      for each solid in ribs.outside { append solid to outside; }
      for each solid in ribs.inside { append solid to inside; }
    }
    for each hole in openings.rectangles {
      module Geometry.Doors.Components.RectangularTrim trim;
      trim.opening = hole; trim.front = -inputs.thickness/2-4 mm; trim.depth = inputs.thickness+8 mm;
      append trim.solid to trims;
      if inputs.wicket {
        module Geometry.Doors.Components.WicketDoor pedestrian;
        pedestrian.width = inputs.wicketWidth; pedestrian.height = inputs.wicketHeight; pedestrian.thickness = inputs.thickness;
        pedestrian.rightHinged = inputs.wicketRightHinged; pedestrian.angle = inputs.wicketAngle;
        for each part in pedestrian.solids {
          module Geometry.Solids.PlaceSolidInXY insert;
          insert.solid = part; insert.origin = {coordinates:[hole[0],0 m,hole[1]]};
          append insert.solid to wickets;
        }
      } else {
        module Geometry.Solids.BoxSolid glass;
        glass.minimum = {coordinates:[hole[0]+4 mm,-3 mm,hole[1]+4 mm]};
        glass.maximum = {coordinates:[hole[2]-4 mm,3 mm,hole[3]-4 mm]};
        append glass.solid to glazing;
      }
    }
  }
}
