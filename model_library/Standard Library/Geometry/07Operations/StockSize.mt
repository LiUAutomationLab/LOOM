MT StockSize {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Records the stock a part is cut from as its properties: Stock size (length x width x thickness of its smallest bounding box, oriented with the part or along the axes, plus margin on every side) and Stock thickness. The bill of materials lists them, the cost estimate shows the stock, and Nest packs parts that carry a Stock size as plates of that size. The solid is unchanged."; useWhen "Record the stock size and margin for a solid part to define its material block."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter String kind domain ["oriented", "axis"] default "oriented";
    parameter Length margin domain [0 m,10 m] default 0 mm;
  }
  algorithm {
    operation stockSize;
  }
}
