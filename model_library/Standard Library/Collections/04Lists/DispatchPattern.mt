MT DispatchPattern<T> {
  descriptor {
    version "0.13"; usage Template;
  }
  about { summary "Explicit pattern expansion followed by strict Dispatch. Matching order and original indices are retained."; useWhen "Use it when you need to split a list by a pattern that repeats to match the item count, unlike Dispatch which requires an exact-length mask."; }
  outputs {
    output List<T> matched source steps.partitioned.matched;
    output List<T> unmatched source steps.partitioned.unmatched;
    output List<Integer> matchedIndices source steps.partitioned.matchedIndices;
    output List<Integer> unmatchedIndices source steps.partitioned.unmatchedIndices;
  }
  parameters {
    parameter List<T> items required;
    parameter List<Boolean> pattern default [true,false];
  }

  steps {
    module Collections.Lists.CountItems<T> size;
    module Collections.Lists.PatternMask expanded;
    module Collections.Lists.Dispatch<T> partitioned;

    size.items = inputs.items;
    expanded.count = steps.size.count;
    expanded.pattern = inputs.pattern;
    partitioned.items = inputs.items;
    partitioned.mask = steps.expanded.mask;
  }

}

