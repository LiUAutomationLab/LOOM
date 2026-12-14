MT PanelOpenings {
  descriptor { usage Template; }
  naturalLanguage { summary "Ordered XZ opening rectangles. A wicket replaces ordinary window rows on its panel; full glazing is incompatible with a wicket."; }
  methodSignature {
    input Length width source configuration.width;
    input Length height source configuration.height;
    input Integer rows source configuration.rows;
    input Boolean fullGlazing source configuration.fullGlazing;
    input Boolean wicket source configuration.wicket;
    input Length windowHeight source configuration.windowHeight;
    input Length windowSill source configuration.windowSill;
    input Length wicketWidth source configuration.wicketWidth;
    input Length wicketHeight source configuration.wicketHeight;
    output List<List<Length>> rectangles source algorithm.rectangles;
  }
  configuration {
    parameter Length width default 1 m;
    parameter Length height default 4 m;
    parameter Integer rows default 0;
    parameter Boolean fullGlazing default false;
    parameter Boolean wicket default false;
    parameter Length windowHeight default 500 mm;
    parameter Length windowSill default 1100 mm;
    parameter Length wicketWidth default 750 mm;
    parameter Length wicketHeight default 2100 mm;
  }
  algorithm {
    let Length rim = 70 mm;
    check inputs.width > 2*rim and inputs.height > 2*rim;
    check inputs.rows >= 0 and inputs.rows <= 4;
    check not (inputs.wicket and inputs.fullGlazing);
    let List<List<Length>> rectangles = [];
    if inputs.wicket {
      check inputs.wicketWidth > 300 mm and inputs.wicketWidth+2*rim < inputs.width;
      check inputs.wicketHeight > 1 m and inputs.wicketHeight+130 mm < inputs.height;
      append [(inputs.width-inputs.wicketWidth)/2,60 mm,(inputs.width+inputs.wicketWidth)/2,60 mm+inputs.wicketHeight] to rectangles;
    } else {
      if inputs.fullGlazing {
        append [rim,rim,inputs.width-rim,inputs.height-rim] to rectangles;
      } else {
        check inputs.windowHeight > 100 mm and inputs.windowSill > rim;
        for each row in range(inputs.rows) {
          let Length base = inputs.windowSill+row*(inputs.windowHeight+150 mm);
          check base+inputs.windowHeight < inputs.height-rim;
          append [rim,base,inputs.width-rim,base+inputs.windowHeight] to rectangles;
        }
      }
    }
  }
}
