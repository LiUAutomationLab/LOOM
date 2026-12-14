MT FoldingDoor {
  descriptor { usage Template; }
  naturalLanguage { summary "Independent industrial folding-door configurator. All dimensions, finite-thickness folding, openings, repetitions, coatings and choices are authored in MT."; }
  methodSignature {
    input Length width source configuration.width;
    input Length height source configuration.height;
    input String layout source configuration.layout;
    input Angle openingAngle source configuration.openingAngle;
    input String openingDirection source configuration.openingDirection;
    input Length thickness source configuration.thickness;
    input Integer windowRows source configuration.windowRows;
    input Boolean fullGlazing source configuration.fullGlazing;
    input Integer wicketPanel source configuration.wicketPanel;
    input Length windowHeight source configuration.windowHeight;
    input Length windowSill source configuration.windowSill;
    input Length wicketWidth source configuration.wicketWidth;
    input Length wicketHeight source configuration.wicketHeight;
    input Boolean ribbed source configuration.ribbed;
    input Boolean includeFrame source configuration.includeFrame;
    input Length frameWidth source configuration.frameWidth;
    input Length frameDepth source configuration.frameDepth;
    input Length frameGauge source configuration.frameGauge;
    input Boolean motorized source configuration.motorized;
    input Boolean electrical source configuration.electrical;
    input String outsideFinish source configuration.outsideFinish;
    input String insideFinish source configuration.insideFinish;
    input String frameProfile source configuration.frameProfile;
    input Boolean wicketRightHinged source configuration.wicketRightHinged;
    input Angle wicketAngle source configuration.wicketAngle;
    output List<Solid> frame source algorithm.frame;
    output List<Solid> outside source algorithm.outside;
    output List<Solid> inside source algorithm.inside;
    output List<Solid> cores source algorithm.cores;
    output List<Solid> trims source algorithm.trims;
    output List<Solid> glazing source algorithm.glazing;
    output List<Solid> wickets source algorithm.wickets;
    output List<Solid> hinges source algorithm.hinges;
    output List<Solid> operators source algorithm.operators;
    output List<Point> hingePoints source algorithm.hingePoints;
    output List<Angle> headings source algorithm.headings;
    output Length panelWidth source algorithm.panelWidth;
    output Integer panelCount source algorithm.total;
  }
  configuration {
    parameter Length width default 4 m;
    parameter Length height default 4 m;
    parameter String layout default "2+2";
    parameter Angle openingAngle default 0 deg;
    parameter String openingDirection default "Inward";
    parameter Length thickness default 40 mm;
    parameter Integer windowRows default 0;
    parameter Boolean fullGlazing default false;
    parameter Integer wicketPanel default 0;
    parameter Length windowHeight default 500 mm;
    parameter Length windowSill default 1100 mm;
    parameter Length wicketWidth default 750 mm;
    parameter Length wicketHeight default 2100 mm;
    parameter Boolean ribbed default true;
    parameter Boolean includeFrame default true;
    parameter Length frameWidth default 140 mm;
    parameter Length frameDepth default 90 mm;
    parameter Length frameGauge default 5 mm;
    parameter Boolean motorized default false;
    parameter Boolean electrical default false;
    parameter String outsideFinish default "RAL9006";
    parameter String insideFinish default "RAL9010";
    parameter String frameProfile default "Angle";
    parameter Boolean wicketRightHinged default true;
    parameter Angle wicketAngle default 0 deg;
  }
  algorithm {
    check inputs.width >= 1200 mm and inputs.width <= 12 m and inputs.height >= 2 m and inputs.height <= 6 m;
    check inputs.layout == "0+2" or inputs.layout == "2+0" or inputs.layout == "1+2" or inputs.layout == "2+1" or inputs.layout == "2+2" or inputs.layout == "2+3" or inputs.layout == "3+2" or inputs.layout == "3+3" or inputs.layout == "4+4";
    check inputs.openingDirection == "Inward" or inputs.openingDirection == "Outward";
    check inputs.wicketAngle == 0 deg or (inputs.wicketPanel > 0 and inputs.openingAngle == 0 deg);
    let Integer leftCount = if inputs.layout == "0+2" then 0 else if inputs.layout == "1+2" then 1 else if inputs.layout == "3+2" or inputs.layout == "3+3" then 3 else if inputs.layout == "4+4" then 4 else 2;
    let Integer rightCount = if inputs.layout == "2+0" then 0 else if inputs.layout == "2+1" then 1 else if inputs.layout == "2+3" or inputs.layout == "3+3" then 3 else if inputs.layout == "4+4" then 4 else 2;
    let Integer total = leftCount+rightCount;
    let Length gap = 8 mm;
    // Reserve the transverse hinge offsets even at their maximum X reach.
    module Collections.Math.SquareRootReal pitchRoot;
    pitchRoot.value = (inputs.width/(total*1 m))*(inputs.width/(total*1 m))-((inputs.thickness+gap)/1 m)*((inputs.thickness+gap)/1 m);
    let Length pitch = pitchRoot.root*1 m;
    let Length panelWidth = pitch-gap;
    check panelWidth > 250 mm and inputs.wicketPanel >= 0 and inputs.wicketPanel <= total;
    let Integer direction = if inputs.openingDirection == "Inward" then 1 else -1;
    let List<Solid> frame = [];
    let List<Solid> outside = [];
    let List<Solid> inside = [];
    let List<Solid> cores = [];
    let List<Solid> trims = [];
    let List<Solid> glazing = [];
    let List<Solid> wickets = [];
    let List<Solid> hinges = [];
    let List<Point> hingePoints = [];
    let List<Angle> headings = [];
    if inputs.includeFrame {
      module Geometry.Doors.Components.FrameAssembly surround;
      surround.profile = inputs.frameProfile;
      surround.width = inputs.width; surround.height = inputs.height; surround.faceWidth = inputs.frameWidth; surround.depth = inputs.frameDepth; surround.gauge = inputs.frameGauge;
      for each solid in surround.solids { append solid to frame; }
    }
    for each side in range(2) {
      let Integer countOnSide = if side == 0 then leftCount else rightCount;
      for each i in range(countOnSide) {
        let Integer number = if side == 0 then i+1 else total-i;
        replaceable module Geometry.Doors.Panels.SandwichPanel panel;
        panel.width = panelWidth; panel.height = inputs.height; panel.thickness = inputs.thickness;
        panel.windowRows = inputs.windowRows; panel.fullGlazing = inputs.fullGlazing; panel.wicket = inputs.wicketPanel == number;
        panel.windowHeight = inputs.windowHeight; panel.windowSill = inputs.windowSill; panel.wicketWidth = inputs.wicketWidth; panel.wicketHeight = inputs.wicketHeight; panel.ribbed = inputs.ribbed;
        panel.wicketRightHinged = inputs.wicketRightHinged; panel.wicketAngle = inputs.wicketAngle;
        module Geometry.Doors.Components.PanelPose pose;
        pose.openingWidth = inputs.width; pose.pitch = pitch; pose.thickness = inputs.thickness; pose.gap = gap;
        pose.mount = inputs.frameDepth/2+inputs.thickness+gap; pose.index = i; pose.right = side == 1; pose.angle = inputs.openingAngle; pose.direction = direction;
        append pose.hinge to hingePoints; append pose.heading to headings;
        let List<List<Solid>> groups = [panel.outside,panel.inside,panel.cores,panel.trims,panel.glazing,panel.wickets];
        for each group in range(count(groups)) {
          for each j in range(count(groups[group])) {
            module Geometry.Solids.PlaceSolidInXY placed;
            placed.solid = groups[group][j]; placed.origin = pose.origin; placed.heading = pose.heading;
            let Solid named = labelGeometry(placed.solid,indexedName("panel_",number)+"/"+indexedName("part_",j+1));
            if group == 0 { append named to outside; }
            if group == 1 { append named to inside; }
            if group == 2 { append named to cores; }
            if group == 3 { append named to trims; }
            if group == 4 { append named to glazing; }
            if group == 5 { append named to wickets; }
          }
        }
        module Geometry.Doors.Components.VerticalHinges joint;
        joint.joint = pose.hinge; joint.height = inputs.height;
        for each pin in joint.solids { append pin to hinges; }
      }
    }
    module Geometry.Doors.Components.OperatorPack equipment;
    equipment.width = inputs.width; equipment.height = inputs.height; equipment.motorized = inputs.motorized; equipment.electrical = inputs.electrical;
    let List<Solid> operators = equipment.solids;
    module Geometry.Doors.Components.FinishColor exteriorColor;
    exteriorColor.code = inputs.outsideFinish;
    module Geometry.Doors.Components.FinishColor interiorColor;
    interiorColor.code = inputs.insideFinish;
    outputs.outside.color = exteriorColor.hex;
    outputs.inside.color = interiorColor.hex;
    outputs.cores.color = "#d2ba86";
    outputs.frame.color = "#5c6872";
    outputs.trims.color = "#34434b";
    outputs.glazing.color = "#9ad3e6";
    outputs.glazing.opacity = 0.35;
    outputs.wickets.color = exteriorColor.hex;
    outputs.hinges.color = "#777d83";
    outputs.operators.color = "#34434b";
    outputs.hingePoints.visibility = false;
  }
}
