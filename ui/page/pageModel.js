// The parts of the web page that need no browser (tested in test-model-page.mjs).

// A shape's points in metres: 16-bit steps of its own size.
export function pointsOf(shape) {
  const raw = Uint8Array.from(atob(shape.p), c => c.charCodeAt(0)), steps = new Uint16Array(raw.buffer), out = new Float32Array(steps.length);
  for (let i = 0; i < steps.length; i++) out[i] = shape.low[i % 3] + steps[i] / 65535 * shape.span;
  return out;
}

export const matrixOf = twelve => [...twelve, 0, 0, 0, 1];

// What the slider says: the one value, or the one that tells the stops apart when a stop sets two.
export const valueText = values => Object.values(values).join(', ').replaceAll('"', '');

export const stopFor = data => Math.min(Math.max(0, data.start || 0), data.stops.length - 1);

// The model's text at one stop: the parameter lines the slider sets are hot, cut where the value is.
export function sourceLines(source, values) {
  const lines = source.replace(/\r/g, '').trimEnd().split('\n').map(text => {
    const found = text.match(/^(\s*parameter \w+ (\w+) domain \[[^\]]*\] default )([^;]+)(;.*)$/);
    if (!found || !(found[2] in values)) return { text };
    return { hot: true, before: found[1], value: values[found[2]], after: found[4] };
  });
  return { lines };
}
