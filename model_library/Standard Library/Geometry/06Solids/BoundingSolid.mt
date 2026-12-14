MT BoundingSolid {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  naturalLanguage { summary "The smallest box round a solid: kind aligned lines it up with the model axes, oriented turns it to fit the part as tightly as Open CASCADE Bnd_OBB can (the stock a turned or angled part is cut from). margin grows it on every side. length, width and thickness are its sizes, largest first, and the box carries them as its Stock property for the cost and cut lists. solids are more bodies the box goes round as well (all of them in one box); margins, six lengths (-x, +x, -y, +y, -z, +z along the box axes), add a margin of its own to each side."; useWhen "Use it to wrap a solid in the smallest box, aligned to axes or oriented to fit the part tightly."; }
  methodSignature {
    values configuration;
    output Solid solid;
    output Length length;
    output Length width;
    output Length thickness;
  }
  configuration {
    parameter Solid solid required;
    parameter String kind domain ["aligned", "oriented"] default "aligned";
    parameter Length margin domain [0 m,10 m] default 0 m;
    parameter List<Solid> solids default [];
    parameter List<Length> margins default [];
  }
  algorithm {
    operation boundingSolid;
  }
}
