MT FormingToolCatalogue {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native sheet-metal forming tool from the catalogue of named tools, as SolidWorks' Design Library forming tools: embosses: Dimple 8, Round emboss 10, Round emboss 20, Square emboss 10, Drafted rectangular emboss 30 x 15, Counter-sink emboss M3, Counter-sink emboss M4, Counter-sink emboss M5, Counter-sink emboss M6; extruded flanges: Extruded hole M3, Extruded hole M4, Extruded hole M5, Extruded hole M6; lances: Lance 18 x 7, Bridge lance 24 x 8, Card guide 50 x 6; louvres: Louvre 24 x 8, Louvre 40 x 10; ribs: Rib 30 x 6, Rib 80 x 8. The tool is pressed into the base flange at a point and turned about it by rotation; each is one of the sheet's own forming features (louver, bridge, lance, punch, flanged or dished hole, rib) with its sizes fixed, so the flat pattern and the cut list see it as that feature. Add your own named tools in model_library/forming_tools.json."; useWhen "Use it to press a standard named tool, such as an M4 extruded hole, a counter-sink emboss or a louvre, without entering its sizes."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid sheet required;
    parameter Point at required;
    parameter String tool domain ["Dimple 8", "Round emboss 10", "Round emboss 20", "Square emboss 10", "Drafted rectangular emboss 30 x 15", "Counter-sink emboss M3", "Counter-sink emboss M4", "Counter-sink emboss M5", "Counter-sink emboss M6", "Extruded hole M3", "Extruded hole M4", "Extruded hole M5", "Extruded hole M6", "Lance 18 x 7", "Bridge lance 24 x 8", "Card guide 50 x 6", "Louvre 24 x 8", "Louvre 40 x 10", "Rib 30 x 6", "Rib 80 x 8"] default "Louvre 24 x 8";
    parameter Angle rotation default 0 deg;
  }
  algorithm {
    operation sheetCatalogueTool;
  }
}
