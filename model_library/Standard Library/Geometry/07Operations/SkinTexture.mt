MT SkinTexture {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Grip texture on any skin: dots or ribs laid out over the skin itself, so they stay evenly spaced on a lofted or free form. The patch is length along the rows and width across them, round at, oval or square. Bumps near a sharp edge or the end of the skin are left out. It makes real shapes, up to 1500."; useWhen "Use it for a grip patch on a handle, a mouse or a bottle. For a whole round shaft use Knurl."; }
  outputs {
    output Solid solid;
  }
  parameters {
    parameter Solid solid required;
    parameter Point at required;
    parameter String style domain ["dots", "ribs"] default "dots";
    parameter String side domain ["raised", "cut"] default "raised";
    parameter Length pitch domain [0.0005 m,0.1 m] default 4 mm;
    parameter Length size domain [0.0002 m,0.1 m] default 2 mm;
    parameter Length height domain [0.00005 m,0.02 m] default 0.5 mm;
    parameter Length width domain [0.001 m,2 m] default 20 mm;
    parameter Length length domain [0.001 m,2 m] default 30 mm;
    parameter String patch domain ["round", "square"] default "round";
    parameter Real dx domain [-1000,1000] default 1;
    parameter Real dy domain [-1000,1000] default 0;
    parameter Real dz domain [-1000,1000] default 0;
  }
  steps {
    operation skinTexture;
  }
}
