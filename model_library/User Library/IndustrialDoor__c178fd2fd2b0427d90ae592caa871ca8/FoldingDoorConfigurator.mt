MT FoldingDoorConfigurator {
  descriptor { classId "1af3b56ee31749d4a00089ca57c12096"; usage Template; }
  naturalLanguage { summary "Independent folding-door demonstration inspired by observed public configurator behaviour; not supplier CAD or a production-qualified door."; }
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
    output List<Solid> frame source algorithm.door.frame;
    output List<Solid> outside source algorithm.door.outside;
    output List<Solid> inside source algorithm.door.inside;
    output List<Solid> cores source algorithm.door.cores;
    output List<Solid> trims source algorithm.door.trims;
    output List<Solid> glazing source algorithm.door.glazing;
    output List<Solid> wickets source algorithm.door.wickets;
    output List<Solid> hinges source algorithm.door.hinges;
    output List<Solid> operators source algorithm.door.operators;
    output List<Point> hingePoints source algorithm.door.hingePoints;
    output List<Angle> headings source algorithm.door.headings;
    output Length panelWidth source algorithm.door.panelWidth;
    output Integer panelCount source algorithm.door.panelCount;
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
    module Geometry.Doors.FoldingDoor door;
    door.width = inputs.width;
    door.height = inputs.height;
    door.layout = inputs.layout;
    door.openingAngle = inputs.openingAngle;
    door.openingDirection = inputs.openingDirection;
    door.thickness = inputs.thickness;
    door.windowRows = inputs.windowRows;
    door.fullGlazing = inputs.fullGlazing;
    door.wicketPanel = inputs.wicketPanel;
    door.windowHeight = inputs.windowHeight;
    door.windowSill = inputs.windowSill;
    door.wicketWidth = inputs.wicketWidth;
    door.wicketHeight = inputs.wicketHeight;
    door.ribbed = inputs.ribbed;
    door.includeFrame = inputs.includeFrame;
    door.frameWidth = inputs.frameWidth;
    door.frameDepth = inputs.frameDepth;
    door.frameGauge = inputs.frameGauge;
    door.motorized = inputs.motorized;
    door.electrical = inputs.electrical;
    door.outsideFinish = inputs.outsideFinish;
    door.insideFinish = inputs.insideFinish;
    door.frameProfile = inputs.frameProfile;
    door.wicketRightHinged = inputs.wicketRightHinged;
    door.wicketAngle = inputs.wicketAngle;
  }
  annotation {
    parameterGroup "Opening and layout" includes [width,height,layout,openingAngle,openingDirection];
    parameterGroup "Panels and glazing" includes [thickness,ribbed,windowRows,fullGlazing,windowHeight,windowSill];
    parameterGroup "Pedestrian door" includes [wicketPanel,wicketWidth,wicketHeight,wicketRightHinged,wicketAngle];
    parameterGroup "Frame and equipment" includes [includeFrame,frameProfile,frameWidth,frameDepth,frameGauge,motorized,electrical];
    parameterGroup "Finishes" includes [outsideFinish,insideFinish];
    parameterChoices layout values ["0+2","2+0","1+2","2+1","2+2","2+3","3+2","3+3","4+4"];
    parameterChoices openingDirection values ["Inward","Outward"];
    parameterChoices frameProfile values ["Angle","Channel","Tube"];
    parameterChoices windowRows values [0,1,2,3,4];
    parameterChoices outsideFinish values ["RAL9006","RAL9010","RAL7016","RAL3000","RAL5010"];
    parameterChoices insideFinish values ["RAL9006","RAL9010","RAL7016","RAL3000","RAL5010"];
  }
}
