// Sketches solved for the 3D view, each text once. A refused sketch is remembered as refused: it was forgotten and asked again each time the view
// was drawn (audit HS-012: 500 failed requests while one sketch stayed open). It is asked again when its text or a size in it changes. Only a
// request the server never answered is tried again, and not sooner than `wait` ms after it failed.
export function solveOnce(ask, { most = 200, wait = 10000, now = Date.now } = {}) {
  const answers = new Map();      // the request's text -> { answer: promise (null when refused), lost: when the server did not answer }
  return body => {
    const kept = answers.get(body);
    if (kept && !(kept.lost !== undefined && now() - kept.lost >= wait)) return kept.answer;
    if (!kept && answers.size >= most) answers.delete(answers.keys().next().value);
    const entry = {};
    entry.answer = Promise.resolve().then(() => ask(body)).catch(failure => { if (failure instanceof TypeError) entry.lost = now(); return null; });      // fetch fails with a TypeError when nothing answers
    answers.set(body, entry);
    return entry.answer;
  };
}

// The last shape of the sketch that met its relations, for a drag to a place where they cannot be met (SK-093: a corner dragged onto the origin gave
// "cannot all be met" and a broken drawing). put(model): remember it. keep(model): the remembered one when `model` has the same shapes, rules and
// sizes (only places differ), else null: after any other change the old shape says nothing about the new sketch.
export function lastGoodShape() {
  const sameAs = model => JSON.stringify([model.items.map(item => item.t === 'point' ? { ...item, u: 0, v: 0 } : item.t === 'circle' ? { ...item, r: 0 } : item), model.dims, model.angles]);
  let good = null;
  return { put(model) { good = { model, key: sameAs(model) }; }, keep(model) { return good && good.key === sameAs(model) ? good.model : null; } };
}
