MT AssignMaterial {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Attaches a named engineering material to a solid. The material supplies density (mass, centre of gravity and bill of materials) and colour (STEP export). Built-in names: Steel, Stainless Steel, Aluminium 6061, Aluminium 7075, Titanium Ti-6Al-4V, Brass, Copper, Carbon Fibre, Rubber, Foam, Nylon, ABS Plastic, Polyethylene, Leather, Oak, Glass, Concrete, Paper. Add your own in model_library/materials.json. Booleans, fillets and transforms keep the material of their first operand. A custom card from the command: density in kg/m3 (0 keeps the material's own), colour (#rrggbb or a colour name; empty keeps the material's) and opacity (1 solid, toward 0 see-through) override the library entry for this part only. finish sets how the surface looks in the photo-real render: gloss, metallic or matte paint, satin, chrome, brushed or anodised metal, or the solid textures wood, marble and granite (empty: worked out from the material)."; useWhen "Attach a named engineering material with density to a single solid; for a list of solids use AssignMaterialItem."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter String material default "Steel";
    parameter Real density default 0;
    parameter String colour default "";
    parameter Real opacity domain [0.01,1] default 1;
    parameter String finish domain ["", "gloss paint", "metallic paint", "matte paint", "satin", "chrome", "brushed metal", "anodised", "wood", "marble", "granite"] default "";
  }
  algorithm {
    operation assignMaterial;
  }
}
