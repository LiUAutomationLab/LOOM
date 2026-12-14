MT BodyAppearance {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Appearance of a whole part or component: colour (#rrggbb, a colour name, or a material name for that material's colour) and opacity (1 solid, toward 0 see-through), drawn so in the 3D view and carried into exports. The part's material, and so its density and mass, stay; Face appearance colours single faces instead. finish sets how the surface looks in the photo-real render: gloss, metallic or matte paint, satin, chrome, brushed or anodised metal, or the solid textures wood, marble and granite (empty: worked out from the material)."; useWhen "Use it to set the colour and opacity of an entire solid, unlike FaceAppearance which colours only specific faces."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter String colour default "#d23c32";
    parameter String baseColorMap default "";
    parameter String roughnessMap default "";
    parameter String metalnessMap default "";
    parameter String normalMap default "";
    parameter Real opacity domain [0.01,1] default 1;
    parameter String finish domain ["", "gloss paint", "metallic paint", "matte paint", "satin", "chrome", "brushed metal", "anodised", "wood", "marble", "granite"] default "";
  }
  algorithm {
    operation bodyAppearance;
  }
}
