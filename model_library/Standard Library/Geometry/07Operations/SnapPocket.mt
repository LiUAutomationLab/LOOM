MT SnapPocket {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "The groove a snap hook latches into. Put the two parts together as they are when latched, with the catch of the hook standing in the wall: the wall gets a pocket round the catch, clearance wider on every side. It works for every hook of the part at once and follows when a hook is moved or resized."; useWhen "Use it on the part opposite a snap hook."; }
  outputs {
    output Solid solid;
    output Integer count;
  }
  parameters {
    parameter Solid solid required;
    parameter Solid hook required;
    parameter Length clearance domain [0 m,0.05 m] default 0.2 mm;
  }
  steps {
    operation snapPocket;
  }
}
