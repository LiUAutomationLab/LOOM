MT Map<T, R> {
  descriptor { usage Template; deprecated true; }
  naturalLanguage { summary "Compatibility name only. New models use Collections.Loop."; }
  methodSignature {
    input List<T> items source configuration.items;
    static Method<T, R> method source configuration.method;
    output List<R> results source algorithm.loop.results;
  }
  configuration {
    parameter List<T> items default [];
    parameter Method<T, R> method required;
  }
  algorithm {
    module Collections.Loop<T, R> loop;
    loop.items = inputs.items;
    loop.method = inputs.method;
  }
}
