MT SetProperty {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Attaches a named text property to a solid: a part number, stock size, finish, weld size or supplier. It is not geometry: the solid is unchanged, and booleans, fillets and transforms keep the properties of their first operand, as they keep a material. Properties are listed with the part in the bill of materials and cut lists. Set several by chaining SetProperty. when false sets nothing (the solid passes through unchanged); skipEmpty true leaves an empty value unset instead of writing it."; useWhen "Use it to attach a named text property, like a part number or mass, to a solid."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter String name default "Part number";
    parameter String value default "";
    parameter Boolean when default true;
    parameter Boolean skipEmpty default false;
  }
  algorithm {
    operation setProperty;
  }
}
